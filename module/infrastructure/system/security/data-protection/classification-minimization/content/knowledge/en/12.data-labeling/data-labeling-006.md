# Record-level labeling: Labeling and enforcing policies at the record level

**Record-level labeling** is attaching **data classification and governance metadata to individual records**—such as an order, a customer profile, a document, or an event—rather than labeling only an entire table, database, or service. Labels help systems know **what types of information a record contains, how sensitive it is, for which purposes it is processed, and under which policy it must be evaluated**.

This lesson belongs to the **Label** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. Within classification and minimization policy design, record-level labels bridge **data inventory/data maps**, sensitivity classification, collection/sharing limitation, masking, access rights, retention, and data deletion—including copies in events, logs, backups, analytics warehouses, and test environments.

> **Core principle:** Labels are **information supporting control decisions**, not something that makes data safe by itself. Attaching `CONFIDENTIAL` to a record does not replace authorization; attaching `PERSONAL` does not create a lawful processing basis; attaching `RETENTION_EXPIRED` does not automatically delete data.

## 1. What is a record, and why label at the record level?

A **record** is a unit of data that an application identifies and manages relatively independently, typically having its own key/ID, origin, and lifecycle. A record may be a row in a relational table, a document in a document store, an object in object storage, or an event in a messaging system.

Consider the `customer_documents` table:

| Record ID | Document type | Illustrative content | Appropriate labels may differ |
| --- | --- | --- | --- |
| `doc-101` | Public guide article | Published ordering instructions | `PUBLIC` for the exact approved version |
| `doc-102` | Contract with name and address | Customer info and transaction terms | `CONFIDENTIAL`, category `PERSONAL` |
| `doc-103` | Account verification file | Identity document image | Higher protection tier per policy |
| `doc-104` | Aggregate report | Order counts by day/region | Classified after assessing identifiability risks and release rights |

All four records may reside in **the same table**. If every record gets `PUBLIC` from the table name, sensitive documents are mis-downgraded; if every record is suppressed under a single high label, sharing public guides becomes hard to operate.

**Note:** Table-level labels remain useful for recording **boundaries or defaults**; column-level labels help identify fields like `email` or `account_number`. Record-level labels add **per-row context**: whether the record is published, whether it contains specific sensitive info, which subject and purpose it belongs to, and its retention/deletion status.

### Three commonly combined labeling levels

| Labeling level | Question | Advantages | Limitations |
| --- | --- | --- | --- |
| **Dataset/table** | What type does this dataset usually belong to? | Cheap to govern, acts as default, supports inventory. | Does not distinguish records with differing contents. |
| **Field/column** | Which fields potentially hold personal or secret data? | Supports projection, masking, and schema checks. | Does not always know actual field values in every record. |
| **Record/row** | What content, permissions, and lifecycle apply to this specific record? | Fits mixed data, multi-tenant, dynamic conditions. | Requires label assignment/update, sync, and audit workflows. |

You do not need to pick exactly **one** level. Good architectures combine **dataset defaults**, **field-level rules**, and **record-level labels** when data varies.

## 2. Distinguishing labels from tags, permissions, and policies

A record can carry multiple metadata attributes, yet all of them should not be stuffed into one `label` string.

| Metadata | Purpose | Example | Do not misunderstand |
| --- | --- | --- | --- |
| **Classification level** | Sensitivity and protection level per organizational policy. | `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` (illustrative). | Not a granted access permission. |
| **Data category** | Type of information inside the record. | `PERSONAL`, `FINANCIAL`, `CONTRACTUAL`, `CREDENTIAL`. | Does not automatically determine security tier. |
| **Purpose tag** | Permitted/defined purpose during processing. | `ORDER_FULFILLMENT`, `CUSTOMER_SUPPORT`. | Does not prove lawful basis by tag name alone. |
| **Owner/tenant** | Organization, team, or customer owning/managing it. | `tenant_id`, `data_owner`. | Does not prove a reader has access. |
| **Handling flags** | Special handling conditions. | `REVIEW_REQUIRED`, `EXPORT_RESTRICTED`. | Does not replace enforcement logic. |
| **Lifecycle metadata** | Duration, end-of-need trigger, deletion state. | `retention_until`, `deletion_state`. | Not every record shares the same duration. |
| **Provenance/evidence** | Who or which rule labeled it, and which version. | `label_policy_version`, `assigned_at`. | Should not store sensitive content as evidence. |

**Policy** is the rule determining who may do what with a record in a given context. **Labels** are several input attributes to policy. For instance, policy may let an authenticated support agent **view order status for an assigned customer** while forbidding downloading `RESTRICTED` documents; the `RESTRICTED` label itself does not implement that check.

### Avoid overloading multiple meanings into one field

A value like `VIP_PERSONAL_PRIVATE_7Y` mixes data type, sensitivity level, business segment, and retention into one hard-to-maintain label. It is better to separate:

```yaml
classification: CONFIDENTIAL
data_categories: [PERSONAL, FINANCIAL]
business_segment: VIP
purposes: [ORDER_FULFILLMENT]
retention_policy_id: transaction_record_policy
```

This is an example of a **metadata model**, not a mandatory value set. Each organization must define its taxonomy, allowed values, and applicability rules.

## 3. When is record-level labeling truly useful?

Situations worth considering:

- **Tables holding mixed-sensitivity data:** storing published approved articles and editorial drafts in the same repository.
- **Records belonging to different tenants:** orders, documents, or events needing isolation by managing organization/customer.
- **Content-dependent sensitivity:** user comments may contain phone numbers, ID images, or secrets even though the schema is simply `body TEXT`.
- **Lifecycle-dependent classification:** internal drafts before release, Public after approval; other records remain Confidential.
- **Multiple processing purposes:** records used for delivery, accounting, and anti-fraud, where each purpose may keep a different subset of fields.
- **Per-record sharing rules:** only records with complete evidence and `approved_for_export` status may be sent to partners.
- **Varying retention/valid exceptions per record:** disputed records require different holds and processing restrictions than completed records.

**A label column on every row is not always needed.** If all data is genuinely uniform and lacks per-record rules, dataset-level labeling may suffice and be easier to govern. Choose granularity based on impact, record count, relabeling frequency, policy enforcement capability, and operational cost.

## 4. Designing a clear label taxonomy

A good taxonomy ensures record creators, data viewers, and policy engines share **the same meaning**.

### 4.1. Sensitivity levels

The following tier set is **illustrative only**, not a universal legal standard:

| Level | Operational meaning | Handling example |
| --- | --- | --- |
| `PUBLIC` | Information item approved for public reading. | Publish only the approved version; protect edit rights and integrity. |
| `INTERNAL` | Information for internal business needs. | Authentication, sharing controls, and appropriate auditing. |
| `CONFIDENTIAL` | Unauthorized disclosure could cause significant impact. | Task-based permissions, export limits, copy protection. |
| `RESTRICTED` | High consequences or data requiring special controls. | Restricted approvals, minimal access, monitoring, and strict handling workflows. |
| `UNCLASSIFIED_PENDING` | Insufficient evidence to conclude. | Isolate/restrict access, review per policy; do not treat as Public. |

Sensitivity tiers may be built from **confidentiality impact**, while impact on **integrity and availability** should also be assessed when applications require it. A Public guide can be availability-critical, while a financial record requires very high integrity.

### 4.2. Data category labels and handling flags

Example independent tags:

```yaml
data_categories:
  - PERSONAL
  - FINANCIAL
handling_flags:
  - EXPORT_REVIEW_REQUIRED
  - DO_NOT_LOG_CONTENT
purpose_tags:
  - PAYMENT_RECONCILIATION
```

**Do not treat `PERSONAL` as synonymous with `RESTRICTED` in every context.** Assess information type, identifiability, applicable regulations, risks, and internal classification standards. An organization's public contact email and a sensitive identity dossier do not necessarily share the same controls, even if both involve personal data.

### 4.3. Default labels and "downgrading"

When information is insufficient, do not assign `PUBLIC` to skip review. A new record can receive a default protection tier by asset type, then be specifically classified.

**Escalating** a label when new sensitive fields are detected must take effect rapidly. **Downgrading** (declassification) requires evidence that data changed/was sanitized or has a valid release decision; merely changing the string `RESTRICTED` to `PUBLIC` does not remove sensitive info from the record.

## 5. What should a record metadata model store?

A practical label record needs enough info for **querying, enforcement, review, and reconciliation**, without copying sensitive content into metadata.

| Illustrative field | Meaning | Notes |
| --- | --- | --- |
| `record_id` | Immutable or stable ID for traceability. | Do not use personal info as ID if unnecessary. |
| `tenant_id` / `owner_id` | Ownership/control scope of the record. | Must be authenticated from a trusted source. |
| `classification` | Active sensitivity tier. | Approved enum/values; reject arbitrary strings. |
| `categories` | Set of data category tags. | May be a join table if flexible search is needed. |
| `purpose_policy_ref` | Reference to assessed purposes/bases. | Does not replace lawful-basis records. |
| `label_source` | Automated rule, reviewer, or approved source. | Useful for auditing. |
| `label_policy_version` | Labeling rulebook version applied. | To re-verify when policies change. |
| `label_reason_code` | Standardized reason code without personal content. | E.g., `SENSITIVE_ATTACHMENT`. |
| `label_review_state` | `PENDING`, `APPROVED`, `REVIEW_REQUIRED`. | Separate review state from sensitivity level. |
| `record_version` | Record version for concurrency control. | Prevents stale updates from overwriting new labels. |
| `retention_policy_ref` | Duration rule by purpose/record type. | Do not default to one TTL for all data. |
| `retention_until` | Milestone if determined and policy-aligned. | May need recalculation when triggers change. |
| `updated_at` / `reviewed_at` | When the record and label were updated/approved. | Supports drift checks. |

This model can live inside the record itself or in a **linked metadata table** when separate version/history management is needed. If stored separately, design **consistency**: never expose records to lower-protection environments before metadata catches up.

### Illustrative record example

```json
{
  "record_id": "doc_8f21",
  "tenant_id": "tenant_acme",
  "document_ref": "protected://docs/doc_8f21",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL", "CONTRACTUAL"],
  "purpose_policy_ref": "customer_contract_handling",
  "label_source": "reviewed_ruleset",
  "label_policy_version": 4,
  "label_review_state": "APPROVED",
  "label_reason_code": "SIGNED_CONTRACT_HAS_CONTACT_DETAILS",
  "retention_policy_ref": "contract_records_policy",
  "record_version": 12
}
```

Values are hypothetical for learning the model; `document_ref` should be an internal identifier, **not a public URL that self-grants access**. Anyone holding the ID must still pass access control in the document system.

## 6. Labeling workflow from record creation to end of lifecycle

Record-level labeling is **a workflow**, not merely a database column.

```mermaid
flowchart TD
    A["Create/ingest record"] --> B["Verify source and purpose"]
    B --> C["Check schema, fields, and needed content"]
    C --> D["Assign safe default + rule-based label"]
    D --> E{"Confident enough to approve label?"}
    E -- "Not yet" --> F["Restrict access, isolate, or review"]
    F --> G["Authorized reviewer assesses"]
    G --> H["Record label, rationale, and version"]
    E -- "Yes" --> H
    H --> I["Store record + metadata consistently"]
    I --> J["Control read, export, copy, purpose-bound use"]
    J --> K{"Record, purpose, or policy changed?"}
    K -- "Yes" --> C
    K -- "No" --> L["Track retention, review, deletion/restriction"]
    L --> M["Process copies and derived data too"]
```

### Critical control points

1. **Create:** the app obtains tenant, owner, and purpose from trusted context; never accept client-asserted `PUBLIC` labels.
2. **Label:** use clear schemas and rules; uncertain info receives a review-required state.
3. **Approve:** only authorized roles/methods may confirm or downgrade tiers.
4. **Store:** data and metadata must remain consistent; avoid a window where an unlabeled record is accessible.
5. **Read/export:** policies check caller, action, purpose, and actual tags.
6. **Update:** when content or policies change, re-evaluate labels and permissions.
7. **Copy:** pass needed metadata or derive target labels from lineage; never assume derived copies are safe.
8. **Retain/delete:** enforce data lifecycle and track results across related copies.

## 7. Automated labeling vs. manual labeling

**Rule-based labeling** works well when schemas and conditions are clear: records with `government_id_image` are classified in the matching sensitive tier; public reports must carry `publication_approved` status.

**Manual labeling** helps when content has context hard for machines to parse, such as contract clauses, support notes, or PDFs with hidden information.

| Determination method | Advantages | Limitations to control |
| --- | --- | --- |
| By schema/column | Predictable, low cost, fast. | Arbitrary data in `description` can be missed. |
| By source/record type | Suits uniform assets and standard flows. | Source schema or purpose changes cause drift. |
| Regex/DLP scanner | Automatically detects email, account, ID patterns. | False positives/negatives, images, or context-heavy text. |
| NLP/AI-assisted classification | Helps analyze free text. | Does not prove complete accuracy; needs controls on data fed to models. |
| Data owner review | Understands purpose, context, and release rights. | Labor-intensive; needs audits and safeguards against wrong approvals. |
| Hybrid rules + review | Combines automation with human handling for edge cases. | Requires version management, SLAs, and approval authorization. |

**Do not send sensitive content to external classification services** without checking purpose, processing scope, protection terms, and recipient accountability. Labeling tools themselves can also generate logs, caches, or data copies.

### Example classification ruleset

```text
IF record contains verified credential or high-impact identity artifact:
    candidate_classification = RESTRICTED
ELSE IF record contains identifiable customer contract details:
    candidate_classification = CONFIDENTIAL
ELSE IF record is approved_public_release AND content review passed:
    candidate_classification = PUBLIC
ELSE:
    candidate_classification = UNCLASSIFIED_PENDING

Never downgrade because a scan returned "no findings" alone.
Escalate to review if signals conflict or scanner cannot inspect content.
```

This is an educational example. Real rules must consider embedded data, sensitive categories per policy, published status, usage rights, and combination risk for re-identification. **A label does not alter record content**: if sensitive data is found in a set slated for public release, fix the source or produce a stripped export before approval.

## 8. Record labels and access control: not the same thing

A note saying "record = Confidential" stops nobody from reading if the API returns the whole object. Access policies must check multiple contextual factors, such as:

- **Subject:** who is the caller, which role, which tenant/group, what authorization level?
- **Object:** which record, which label, owner, processing status, and what data?
- **Action:** view only, download original, edit, share, export, relabel, or delete?
- **Purpose:** does the current purpose fall within approved scope for this record and caller?
- **Environment:** time, channel, device, authentication strength, or other policy conditions?

This is **attribute-based access control (ABAC)** thinking. These conditions cannot be replaced by a single label comparison.

### Example decision matrix

| Caller and action | Record | Illustrative decision | Reason |
| --- | --- | --- | --- |
| Unauthenticated viewer reading published article | `PUBLIC`, status `PUBLISHED` | May allow view | Only for exact publicly approved version. |
| Support staff reading assigned order | `CONFIDENTIAL`, matching tenant | May view **certain fields** | Support handling need and policy permission. |
| Support staff downloading another tenant's contract | `CONFIDENTIAL` | Deny | Wrong tenant/owner scope despite matching label tier. |
| Analyst exporting full customer contact list | `PERSONAL`, multiple tenants | Deny or require separate approval flow | No need for granular data in aggregate reporting. |
| Editor publishing a draft | `INTERNAL`, unreviewed | Deny publish | No release decision yet for this version. |
| Data owner proposing downgrade of stripped doc | `RESTRICTED` → `PUBLIC` | Pending review/output check | Must verify real info removal, not just label edit. |

**Tenant ID is not a classification level.** Even a `PUBLIC`-labeled record may not be permitted on another tenant's endpoint without a global publishing decision. Conversely, sharing a tenant does not mean every employee may read `RESTRICTED` records.

## 9. SQL example: storing structured record-level labels

The following PostgreSQL example illustrates managing **labels in a document table** and does not represent a complete authorization system.

```sql
CREATE TABLE document_records (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    object_ref TEXT NOT NULL,
    classification TEXT NOT NULL
        CHECK (classification IN (
            'PUBLIC', 'INTERNAL', 'CONFIDENTIAL',
            'RESTRICTED', 'UNCLASSIFIED_PENDING'
        )),
    review_state TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (review_state IN ('PENDING', 'APPROVED', 'REVIEW_REQUIRED')),
    label_policy_version INTEGER NOT NULL,
    label_reason_code TEXT NOT NULL,
    record_version BIGINT NOT NULL DEFAULT 1,
    retention_policy_ref TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX document_records_tenant_class_idx
    ON document_records (tenant_id, classification);
```

- `classification` **NOT NULL** and `CHECK` prevent out-of-taxonomy values; unclassified status is explicitly represented.
- `review_state` is stored separately to distinguish *pending approval* from *confirmed sensitivity tier*.
- `tenant_id` is an ownership partition attribute requiring a trusted source and **must never default to trusting client-sent values**.
- `retention_policy_ref` only points to a policy; without deletion jobs there is no automatic lifecycle.
- Appropriate audits, write permissions, transactions, triggers, or application logic are needed; the example does not build all of these automatically.

A business query should bind **authenticated tenant** and **records the caller is authorized to view**:

```sql
-- Parameters must be supplied by a trusted authorization layer;
-- never let clients pick tenant or label lists directly.
SELECT id, object_ref, classification, review_state
FROM document_records
WHERE tenant_id = :authorized_tenant_id
  AND classification = ANY(:authorized_classifications)
  AND review_state = 'APPROVED';
```

This is a **data-filtering illustration**, insufficient as standalone protection. Being "allowed to view Confidential" does not prove permission to read all Confidential records in a tenant: **owner, purpose, record-specific ACLs, and action permissions** must still be checked. Returned fields must also be restricted; `object_ref` must not become an unchecked file-download link.

### Row-Level Security (RLS) as an additional option

Some databases like PostgreSQL support **Row-Level Security** to restrict rows a role may read/modify. RLS can help isolate tenants or enforce part of per-record conditions at the DB layer, yet:

- RLS **does not automatically infer** lawful basis, purpose, or sensitive data; clear policies must be designed.
- **Roles, bypass permissions, table owners**, default behavior, and label write/edit rights must be controlled.
- With connection pooling, tenant/subject context must be set from a trusted source within request/transaction scope and **never leak to other requests**.
- Direct queries, background jobs, exports, migrations, backup/restore, and access paths bypassing the application API must be tested.

An implementation can combine **RLS for tenant isolation**, **service-layer ABAC for actions/purposes**, and **DTO/field-level filtering** for actually returned content. A record label does not replace these layers.

## 10. Updating labels when record content changes

Labels must reflect **current content state**, not merely the state when the record was created.

For example, a support ticket starts as a general `INTERNAL` question; the customer uploads an ID photo to the ticket. Once the attachment arrives, if the ticket stays `INTERNAL`, old access rights may no longer be appropriate.

The update workflow should:

1. **Detect events** changing content, fields, attachments, sources, or release state.
2. **Re-evaluate the label** per active policy version and new components.
3. **Avoid lowering protection during uncertainty**; temporarily restrict while labels recompute.
4. **Write atomically or with clear consistency guarantees** between content and metadata; prevent sensitive records from being read mid-update.
5. **Update or invalidate** caches, search indexes, previews, and exports per new permissions/content.
6. **Record audit trails** sufficient for auditing without storing duplicate sensitive payloads in classification logs.

### Preventing "backward-in-time overwrites" under concurrency

Suppose two workers classify a record concurrently. Worker A inspects `record_version = 10`, while Worker B already added a sensitive file and escalated to `RESTRICTED` at version 11. Results from version 10 must not downgrade the newer version.

**Optimistic concurrency** can be used:

```sql
UPDATE document_records
SET classification = :new_classification,
    label_policy_version = :new_policy_version,
    label_reason_code = :reason_code,
    record_version = record_version + 1,
    updated_at = now()
WHERE id = :record_id
  AND record_version = :expected_version;
```

If zero rows update because `record_version` changed, **re-read current state, re-classify, and pass authority checks**. The SQL snippet lacks authorization/downgrade steps; those remain mandatory responsibilities of the service or authorized workflow.

## 11. Record labeling does not justify keeping every field

Suppose an order has record-level label `CONFIDENTIAL` and category `PERSONAL`. It can still contain fields **unnecessary** for a consumer. Labels indicate protection level; **data minimization** decides whether that data subset should be collected, stored, or sent.

| Purpose | Data subset to examine | More minimal design |
| --- | --- | --- |
| Create shipping label | Order ID, name/address, or contact truly needed for delivery. | DTO holding only needed delivery fields. |
| Sync order status | Order ID, status, timestamp, and event ID if needed. | Do not publish full addresses or phone numbers on general events. |
| Daily order count report | Date, count, and appropriate grouping. | Aggregate; check small groups and inference risks. |
| Error diagnostics | Correlation ID, error code, and latency. | Do not log request bodies, secrets, or full recipient details. |
| Testing | Synthetic values reflecting edge cases. | Do not copy production records by default. |
| Vouchers/reconciliation | Field subset per valid obligation or purpose. | Store separately and restrict reuse for other purposes. |

**One record may serve multiple purposes**, yet each flow needs a separate assessment of lawful basis/conditions, needed data, recipients, and retention. The `purpose_tags` field in a record is routing metadata, not a substitute for accountability records or transparency obligations under applicable law.

## 12. Propagating record labels to events, caches, indexes, and copies

Records can leave the source database via APIs, CDC, message brokers, data warehouses, file exports, or backups. Labels only work if **receivers understand and enforce appropriate policies**.

```mermaid
flowchart LR
    S[("Source record + label")] --> A["Service/ABAC"]
    A --> API["Purpose-scoped API response"]
    S --> O["Outbox / CDC event"]
    O --> Q["Broker / DLQ"]
    Q --> W[("Derived warehouse")]
    S --> C[("Cache / search index")]
    S --> B[("Backup / snapshot")]
    A --> X["Approved export"]
    X --> P["Partner / recipient"]
```

### Propagation principles

**First, preserve provenance:** events and derived datasets need IDs or lineage to show which record, version, and policy the data came from.

**Second, never assume copies are "safer":** a message containing only `order_id` can still link to an individual; warehouses merging multiple sources can **increase** inference risk.

**Third, pass metadata as needed:** labels and versions can be included in event envelopes or managed via registries/metadata stores. No need to send entire policies, PII, or detailed sensitive rationales to every consumer.

**Fourth, enforce policy at destination:** if an event carries `CONFIDENTIAL` yet the topic allows every team to read, the label does not protect content. Consumers must check permissions, scope, and handling.

**Fifth, update when record labels/permissions change:** invalidate caches, reindex, update derived datasets, and track delayed or DLQ events. Do not assume an immutable message's label remains valid forever when the source changes.

### Illustrative event envelope

```json
{
  "event_id": "evt_92a",
  "source_record_id": "doc_8f21",
  "source_record_version": 12,
  "event_type": "document_reviewed",
  "classification": "CONFIDENTIAL",
  "data_categories": ["PERSONAL", "CONTRACTUAL"],
  "label_policy_version": 4,
  "payload": {
    "document_ref": "doc_8f21",
    "review_status": "APPROVED"
  }
}
```

The example omits contract contents. In practice evaluate whether consumers even need `document_ref` and categories; if not, trim the payload further. Consumers should not **blindly trust labels declared by untrusted sources**; verify event origin and corresponding handling policy.

### Backups are a special case

Backups contain snapshots of records alongside labels at **backup time**. After a record is deleted or escalated/downgraded, old snapshots do not update automatically. On restore, reconcile against current state, apply valid post-snapshot permission/deletion changes, and prevent stale data from serving against policy.

## 13. Selecting labels on join, aggregate, or record transformation

Labels should not necessarily be copied verbatim to every derived copy. A **label inference policy** is needed based on actual content, linkability, and purpose.

| Operation | Example | Conservative rule |
| --- | --- | --- |
| Exact record copy | Copy contract document to new store. | Keep matching protection requirements; check recipients/rights/retention. |
| Field projection | Select only `order_id` and status. | Assess whether ID still links to individuals; never auto-become Public. |
| Join two sources | Orders joined with profiles and financial data. | Examine risk of **increased** sensitivity and processing purpose. |
| Aggregate | Monthly order totals. | Check re-identifiability, small groups, and inferred data. |
| Redact | Create PDF with info genuinely removed. | Downgrade only the **output** after verification; source keeps its own label. |
| Pseudonymize/tokenize | Replace names with internal codes. | While trace-back/linkage remains possible, controls are still required. |
| Partner export | Extract field set per contract. | Create separate export asset, label it, and record recipient and lifecycle. |
| Merge records | Merge two customer profiles. | Combine data categories and conditions; review label, lineage, and rights. |

The principle of **inheriting protection at least as strict as the strictest input** serves as a **conservative starting point for content-preserving copies**. However, it is **not an exact formula in every scenario**: derived copies that removed data, aggregated data, or combined data must be assessed on **actual content and risk**. Never simply take `MAX(label)` and treat it as a final legal decision.

## 14. Designing record-level retention and deletion

For assets where each record has a different deadline, lifecycle metadata helps enforce policy **on the right record**, yet must stay separate from classification level.

Examples:

| Record | Purpose and status | Lifecycle rule to define |
| --- | --- | --- |
| Active contract | Performing agreement, related processing. | Retain per obligations/purpose, appropriate start trigger. |
| Record past support need | No remaining valid support task. | Delete/trim excess support data per policy. |
| Accounting voucher to retain | Substantiated retention obligation. | Restrict purpose and access, retain only needed portions. |
| Temporary draft | Drafting/reviewing document. | Expires faster than official version once purpose ends. |
| One-time export copy | Approved sharing for specific purpose. | TTL/revocation within control scope and handling recipient copies. |

**Do not choose retention periods solely from the `CONFIDENTIAL` label.** Two records with the same sensitivity serving different obligations may have different lifespans. Records placed on `LEGAL_HOLD` also require **rationale, authority, scope, and a valid hold-release workflow**, not a flag anyone can toggle to keep data indefinitely.

Upon expiration:

1. Verify purposes, obligations, active disputes, and applicable exceptions.
2. Choose deletion, trimming, genuine anonymization, or processing restriction per policy.
3. Follow lineage to handle caches, indexes, events/datasets, exports, and recipients where feasible.
4. For immutable backups, enforce expiration and post-restore deletion re-application workflows.
5. Record **minimal** handling evidence; never copy deleted content into audit logs.

## 15. Multi-tenant, ownership, and "need to know" conditions

Record-level labels do not replace **tenant isolation**. A record may belong to Tenant A with label `INTERNAL`; Tenant B employees must not read it simply because they hold internal permissions in their own organization.

Design typically requires all of the following concurrently:

- **Tenant boundary:** isolate data, control sessions, queries, cache keys, exports, and background jobs.
- **Object ownership:** who may view/edit the **specific record**? Order owner, assigned support agent, or specialized team?
- **Classification:** what sensitivity and handling flags apply to the record?
- **Purpose and action:** which fields does the caller need to read to complete which task, or are they trying to download the entire original?
- **Time and lifecycle:** is the record pending review, published, expired, or processing-restricted?

**A `WHERE classification = 'PUBLIC'` clause is not a license to omit tenant or ownership checks.** Likewise, adding only `tenant_id` to WHERE does not prove an employee may view everyone's financial records within that tenant.

For multi-tenant systems, key tests include cross-tenant access, swapping tenant in requests, background jobs missing context, shared cache keys, unscoped exports, and restoring backups into different environments.

## 16. Auditing, drift detection, and taxonomy changes

Labels go stale when schemas, data flows, or purposes change. Signals requiring re-evaluation:

| Signal | Example | Action |
| --- | --- | --- |
| Schema change | Adding `bank_account` to profile records. | Recompute labels and permissions before serving the new field. |
| Free-text content change | Ticket gains attachment containing ID or account number. | Re-scan/review; block access via old rights if needed. |
| Adding recipients | Exporting records to BI or vendor. | Review purpose, projection, label, and target retention. |
| Purpose change | Delivery data additionally used for marketing. | Assess new processing conditions; do not treat old label as approval. |
| Policy version change | Taxonomy adds new sensitive data categories. | Plan relabeling/migration and track coverage. |
| Publish/unpublish | Document switches status published/retired. | Verify publishing permissions and CDN/cache copies. |
| Personal data deletion/rectification | Record changes content or processing scope is restricted. | Update labels and propagate deletion/rights to copies. |

### Audits must prove decisions without duplicating PII

A label-change log record may contain:

```json
{
  "record_ref": "doc_8f21",
  "previous_classification": "CONFIDENTIAL",
  "new_classification": "RESTRICTED",
  "reason_code": "NEW_SENSITIVE_ATTACHMENT",
  "policy_version": 5,
  "actor_role": "data_steward",
  "decision_ref": "review_62d1",
  "changed_at": "2026-11-30T07:00:00Z"
}
```

Do not put full ID photos or contract texts into audit logs to explain relabeling. If review evidence is needed, reference an inspection record with its own access control and retention.

### Avoiding inconsistent states

- Record is deleted while the index still displays snippets and old labels.
- Content moved to `RESTRICTED`, yet caches/APIs still serve under `INTERNAL` policy.
- A worker processing labels under `policy_version=3` overwrites a review approved at version 5.
- On external ingestion, sender-declared labels are immediately treated as verified internal labels.
- An export generated before sharing was downgraded/banned still has a public download link.

Document the **label source-of-truth**, sync states, tolerable lag, and reconciliation workflows—do not just add a label column and assume all downstream consumers comply.

## 17. Testing record-level policy enforcement

Record labeling quality must be tested **at enforcement points**, not solely in unit tests of classification functions.

| Test scenario | Outcome to confirm |
| --- | --- |
| Record lacking sufficient classification info | Not publicly exposed by default; carries pending-review state. |
| User tampers request to `classification=PUBLIC` | Server distrusts client label; checks authority and content. |
| `CONFIDENTIAL` record within same tenant | Only users authorized for that record and action can access. |
| Same-labeled record in different tenant | Cross-tenant read blocked across API, query, cache, and export. |
| Record gains sensitive attachment | Label/permissions updated before further sharing. |
| Stale classification job arrives late | Cannot downgrade newer record; handles version conflict. |
| DTO export for reporting | Only needed fields present, proper target label/metadata; no PII leaked to logs. |
| Record deleted or restricted | Caches, indexes, datasets, and derived copies handled per design. |
| Restore backup carrying old labels | Re-applies post-backup classification, deletion, and permission changes. |
| Aggregated or pseudonymized data | Does not auto-label Public if re-identification remains possible. |
| Support account downloads original file | Separate action permission checked, not inferred from summary view permission. |
| Taxonomy/policy version change | Relabeling plan, coverage check, and handling for unassessed records exist. |

**Negative tests** are critical: policies only matter when **unauthorized** cases are genuinely denied. With real data, avoid fixtures containing personal info; use synthetic records matching schema and edge cases.

## 18. Operational monitoring and effectiveness of record-level labeling

Metrics to track by asset, owner, and impact level:

| Metric | Purpose | Notes |
| --- | --- | --- |
| **Percentage of validly labeled records** | Detect uncategorized rows/out-of-taxonomy labels. | "Labeled" does not yet prove the label is accurate. |
| **Percentage of records pending review** | Assess backlog and pre-approval exposure risk. | Break down by sensitivity and backlog age. |
| **Relabeling lag after content change** | Detect windows where stale policies still apply. | Prioritize closing unprotected windows first. |
| **Count of downgrades lacking evidence** | Control invalid declassifications. | Target is zero out-of-process downgrades. |
| **Drift between source and downstream** | Measure caches/indexes/events with stale labels or missing rights. | May require reconciliation against data maps and versions. |
| **Policy denials by reason** | Detect cross-tenant, wrong-purpose, or label-blocked access. | Do not log PII or full record contents on denial. |
| **Percentage of exports using projection** | Track data reduction in sharing. | Do not count fields alone; inspect real purpose. |
| **On-time per-record deletion** | Evaluate lifecycle and copies. | Account for valid retention holds and backup limits. |

You do not need identical percentage targets for every system. A highly sensitive dataset with few unreviewed records may take higher priority than a large repository of approved public records.

## 19. Practical scenario: multi-tenant support records

**Context:** a platform serves two enterprise customers (Tenants A and B). Each support ticket has `ticket_id`, `tenant_id`, `subject`, `body`, `attachments`, `assigned_agent`, `status`, and `created_at`. Currently the system labels the entire `tickets` table `INTERNAL`, letting all support agents view and export, then syncs full records to the analytics warehouse.

Four records exist:

1. **T1, tenant A:** asks how to use the product, no attachments.
2. **T2, tenant A:** contains document image with address and bank account.
3. **T3, tenant B:** asks about a UI bug, includes filtered technical logs.
4. **T4, tenant B:** contains unpublished contract text, awaiting sensitivity verification.

### Tasks

1. Propose a taxonomy separating **classification**, **data category**, **tenant**, and **review state** for each ticket.
2. Design minimal record metadata, explaining which labels can be automated and which require review.
3. Describe conditions allowing a Tenant A agent to view T1/T2 while blocking T3/T4; within the same tenant, who can download sensitive attachments?
4. Design a minimal ticket-status notification event and a daily ticket-count analytics dataset without automatically sending `body`/attachments.
5. Propose a workflow to update labels when customers add sensitive files and prevent stale classification results from downgrading.
6. Determine how to handle indexes, caches, exports, and backups when ticket permissions change or expire.
7. List four negative tests and three key operational metrics.

### Reference solution guide

| Ticket | Candidate label | What to verify |
| --- | --- | --- |
| **T1** | `INTERNAL`, basic support category, tenant A | Whether free text unexpectedly contains PII; per-ticket staff access. |
| **T2** | `CONFIDENTIAL` or `RESTRICTED` per policy, tags `PERSONAL`, `FINANCIAL`, tenant A | Review image/attachment; restrict viewers, downloads, sharing; never log images. |
| **T3** | `INTERNAL` or appropriate tier, tenant B | How thoroughly logs were scrubbed; permissions never cross to tenant A. |
| **T4** | `UNCLASSIFIED_PENDING` with strict interim protection, tenant B | No public release or broad sharing pre-review; what sensitive data is in the contract? |

- **Tenant separation** must be enforced independently of labels. Tenant A staff cannot read Tenant B tickets merely because both carry `INTERNAL`.
- **T2 attachment** cannot be returned just because someone can view the ticket list. Download actions need separate permissions and conditions.
- **Status event** can contain only `ticket_id`, `status`, timestamp, and dedup ID/version if consumers need it; do not broadcast `body` or attachments to all subscribers.
- **Ticket count analytics** can use approved daily/channel statistics evaluated for small groups, rather than copying entire support transcripts.
- **Escalate label** immediately upon adding sensitive files; worker results from old versions are rejected. Caches/indexes must reflect updated permissions.
- **Retention and deletion** follow purpose, obligations, and copy registers; post-restore must re-apply deletions, labels, and permission changes from trusted sources.
- Negative tests include cross-tenant access, client self-setting `PUBLIC`, unauthorized attachment download, and stale worker overwriting labels. Metrics can include pending review backlog, relabeling lag, and downstream drift count.

### Advanced reflection question

If ticket T2 is turned into a **general guide article with all personal data removed**, can the guide be labeled `PUBLIC`? The answer depends on **content transformation workflows, release rights, linkability/re-identification checks, and approval of the output version**. Never downgrade T2 or permit downloading original documents simply because a derived artifact was approved for public release.

## 20. Record-level labeling implementation checklist

- [ ] Defined **record boundary**, stable ID, and content creation/edit sources.
- [ ] Separated classification level, data categories, tenant/owner, purpose, and retention.
- [ ] Have label taxonomy and policies for unclassified, conflicting, or unscannable records.
- [ ] Labels sourced from trusted rules/sources; reject client-asserted `PUBLIC`.
- [ ] New records saved with metadata in consistent state; no pre-classification exposure window.
- [ ] **Escalation/downgrade** rules have authority, rationale, and evidence; content changes trigger label review.
- [ ] Access control combines **tenant, subject, action, purpose, classification, and record-specific permissions**.
- [ ] APIs and exports use projection/field allowlists; labeling does not replace minimization.
- [ ] Caches, indexes, queues/DLQs, warehouses, logs, backups, and partners have matching copy protections.
- [ ] Derived output labels assessed by new content; do not auto-drop labels after tokenization, aggregation, or masking.
- [ ] Retention and deletion operate per record/purpose and obligations; post-restore handles permission/deletion updates.
- [ ] Protected against label overwrites from slow workers, stale versions, or stale caches.
- [ ] Audits store minimal decision metadata, never copying personal/secret payloads into logs.
- [ ] Negative tests cover cross-tenant access, unauthorized downloads, improper downgrades, and side-channel access.
- [ ] Have owners, KPIs, drift handling processes, and review triggers on schema/policy/purpose changes.

**Conclusion:** Record-level labeling accurately differentiates **individual records** inside datasets with diverse sensitivity, owners, purposes, and lifecycles. Yet protective value only materializes when labels are **reliably determined, changed under control, and used by reading, exporting, syncing, storage, and deletion systems to enforce policies**. Combining record-level labeling with data inventory, data maps, authorization, minimization, and retention governs data end-to-end instead of merely placing a label string in a database.
