# Classification Matrix Established: Verification Criteria Before Promoting a System to Production

**“Classification matrix established”** is an item in the **production checklist**, yet it may only be marked **PASS** when the organization has a **data classification matrix with sufficient scope, accurate semantics, approved sign-off, versioning, and linkage to enforced controls**. An Excel file listing `orders=CONFIDENTIAL` or a `classification` column in a catalog **is insufficient**: you must prove you have classified the data and copies actually collected/processed/shared; understand impacts on masking, IAM, DLP, retention, deletion, backups, tests, and logs; and have a way to detect new or unobservable data.

This lesson belongs to the **Production checklist** chapter of service `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. The module's objective is designing **data classification and minimization policies** from inventorying and sensitivity labeling to defining usage purposes and sharing scope; learners apply **masking, collection restriction, retention, deletion**, and protect **logs, copies, and test data** across the lifecycle. Here, the classification matrix is an **authoritative governance input** to those decisions, not a replacement for them.

> **Definition of “PASS”:** Within the declared release scope, every critical data element/copy has a **classification by category and sensitivity level**, linked to **source/field/schema, owner, and policy version**, reviewed against **purpose, recipients, and lifecycle**, with **control obligations** practically verified at data-serving boundaries. Any **UNKNOWN/PARTIAL/UNOBSERVABLE** portions must be recorded with owners, risks, interim safeguards, and remediation plans; never silently counted into completion rates.

**Learning objectives:** After this lesson, learners will be able to: distinguish the classification matrix from a data inventory, access matrix, purpose-to-field matrix, and retention schedule; design a matrix by **field/record/document/copy**, taxonomy, and inheritance; establish RACI/owners, standardize rules, check versions/conflicts/unknowns; link labels to **collection/access/export/logs/backups/deletion**; integrate into CI/CD and release gates; write YAML/JSON/SQL/Java/Spring Boot and Mermaid illustrations; operate KPIs, audits, negative tests, a case study, and a go/no-go checklist.

**Limitations:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`, and categories in examples are a **hypothetical taxonomy**, not universal regulations for every country, industry, or company. Retention durations, lawful basis, holds, and contractual transfers must come from applicable authority/policy; never infer them solely from a label. Technical examples are educational samples requiring review, hardening, testing, and integration into real stacks before production. Only **STEP_4 WRITE/readback** is completed here, without running in-depth academic Content QA belonging to STEP 6.

## 1. What does “Classification matrix established” confirm?

The production readiness question is not simply “Is there a classification table?” but rather:

1. Is there a consistent, approved **taxonomy and label definition**?
2. Is there a **sufficient inventory** of data assets, paths, categories, records, and copies **within release scope**?
3. Is classification applied at the **appropriate granularity**: field, row, document, derived object where needed?
4. Have **data owners, stewards, and authorities** signed off on each sensitive decision?
5. Are labels bound to **source provenance and schema/version/effective time**?
6. Are **mixed classifications, inheritance, conflicts, false positives/unknowns** resolved?
7. Is it linked to **purpose-to-field** to know whether a field is truly needed for a use case?
8. Are **masking, IAM, field-level projection, encryption/keys, DLP, and export scope** obligations defined?
9. Is it mapped to **retention, holds, deletion/restriction, and data copies**, without inferring TTL from sensitivity?
10. Is there **actual PEP verification** for APIs/DBs/events/exports/logs/backups/CI/SaaS?
11. Is there a **schema change / classification drift / new destination** workflow so the matrix does not go stale after deploy?
12. Are **unknown coverage, exceptions, and release blockers** reported transparently?

If only **the matrix exists without enforced controls**, it may be marked **DOCUMENTED**, never inferred as **PRODUCTION_VERIFIED**. Granting a risk exception must be kept separate from actual test status.

## 2. Distinguishing the classification matrix from four other artifacts

| Artifact | Core question | Example | What it **does not self-prove** |
| --- | --- | --- | --- |
| **Data inventory/map** | Where is data, from where, going where? | `orders.delivery_phone` → Kafka → warehouse. | Whether labels, permissions, and purposes are valid. |
| **Classification matrix** | What category, how sensitive, what protection obligations? | `delivery_phone` = `PERSONAL_CONTACT / RESTRICTED`. | Whether it is needed to collect or allowed to send to Finance. |
| **Purpose-to-field necessity matrix** | Which purpose needs which fields/records, at what granularity? | Finance only needs amount/currency/period. | Whether labels are accurate or PEP denied phone. |
| **Access/handling matrix** | Who gets VIEW_MASKED/VIEW_RAW/EXPORT/DECRYPT where? | Support MASKED, Shipping scoped RAW. | Whether retention/hold/deletion has valid basis. |
| **Retention/disposition schedule** | When to keep/delete/restrict, under what authority? | Contact past purpose, invoice still has record obligation. | Does not itself determine sensitivity/cross-tenant authz. |
| **Copy/evidence registry** | Which copies applied it, which remain unknown? | Warehouse A VERIFIED, vendor backup UNKNOWN. | Does not replace authority for classification and purpose. |

**Linking all artifacts together** makes the checklist item useful: `asset_ref` + `field_path` + `schema_version` + `classification_decision_ref` links to `purpose_ref`, `access_policy_ref`, `retention_policy_ref`, and `copy_ref`. Do not cram every decision into one enum column; each policy type has its own **owner and lifecycle**.

## 3. A production taxonomy must be unambiguous and not mix dimensions

A taxonomy may include the following sensitivity levels **purely for illustration**:

| Level | Reference meaning | Possible handling direction |
| --- | --- | --- |
| `PUBLIC` | Content approved for publication to an assessed audience. | Verify publication actually approved, integrity, retention. |
| `INTERNAL` | Internal organization use only per appropriate purpose. | Role-based AuthN/AuthZ, limit external sharing. |
| `CONFIDENTIAL` | Sensitive business data if disclosed/modified without auth. | Least privilege, protected transfers, export review. |
| `RESTRICTED` | Data requiring high restriction by impact/context. | Fine-grained fields/tenant/purpose, strict export, bounded evidence. |

**Category is not sensitivity**: `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`, `SUPPORT_FREE_TEXT`, `BUSINESS_REPORT`, `SECURITY_EVIDENCE`, `DERIVED_FEATURE` describe data types. A single field can belong to **multiple categories** (for example, support free-text containing both contact and secret). Labels like `MASKED`, `ENCRYPTED`, `KEEP`, `NO_EXTERNAL_SHARE` are usually **state/control/retention obligations**, not levels along the same axis as PUBLIC.

There must be a formal definition of **ordering/floor** if taking the higher level is desired. Two labels of different kinds such as `PCI` and `PERSONAL_CONTACT` have no obvious `max()`. Public availability does not remove the need for purpose/retention review, nor turn public data into permission to publish every related record.

## 4. What is the unit of a row in the matrix?

A row with only `database_name` and `level` is usually too coarse. Granularity should follow **enforceable control decisions**.

| Level | Example | When finer granularity is required |
| --- | --- | --- |
| Data product/dataset | `commerce_orders`. | Dataset mixes invoices and phones needing different obligations. |
| Table/collection | `orders`. | Mixed categories or views serving different roles exist. |
| Field/JSON path | `orders.delivery_phone`, `metadata.contact.phone`. | Record/tenant context makes permissions differ. |
| Record type | `invoice_record`, `shipment_record`. | Retention/hold and business lifecycles differ. |
| Document/attachment | PDF invoice, ticket attachment. | Mixed PDF pages, embedded attachments/OCR/metadata. |
| Event/message | `OrderRevenueRecorded`. | Multi-field payloads, differing consumers/purposes. |
| Copy/version | `orders_export_2026` object version, snapshot generation. | Copy has distinct recipient/region/retention. |
| Derived artifact | Search index, embedding, OCR summary. | Derived retains linkability, source data was restricted. |
| Tenant/region/recipient | Tenant A, vendor B, DR region. | Permissions and geography/contracts differ. |

**Rule:** Broad-level classification may act as a **protection floor**, but must never automatically assign one shared purpose or retention to every field. Field-level labels need identity/version and must be evaluated along concrete read/write paths; a table-level label does not protect a Restricted column when DB SELECT remains broad.

## 5. Minimum fields of an authoritative classification matrix

| Column | Example | Why needed |
| --- | --- | --- |
| `asset_ref` | `commerce_orders`. | Stable ID, avoiding free-form names. |
| `field_path / record_type_ref` | `orders.delivery_phone`. | Field-level granularity/lineage. |
| `schema_version_ref` | `orders_schema_v23`. | Field meaning can change post-migration. |
| `source_system_ref` | `order_service`. | Label origin and trust domain. |
| `data_category_refs` | `PERSONAL_CONTACT`. | Data semantics, subtype. |
| `sensitivity_ref` | `RESTRICTED`. | Handling floor. |
| `classification_basis/evidence_ref` | `steward_decision_v7`. | Explains rationale. |
| `data_owner_assignment_ref` | `logistics_data_owner_v4`. | Accountable person with right authority. |
| `steward_ref` | `commerce_steward`. | Maintains metadata, reviews. |
| `provenance_ref` | `trusted_schema_catalog`. | Self-declared vs approved labels. |
| `classification_policy_version_ref` | `data_classification_policy_v8`. | Reconciles with PEP/deployment. |
| `purpose_policy_refs` | `SHIPMENT_FULFILLMENT`. | Links to separate necessity decision. |
| `control_obligation_refs` | `MASK_FOR_SUPPORT`. | Guides handling implementation. |
| `retention_policy_ref` | `contact_retention_rule_v3`. | Links to separate authoritative source. |
| `hold/restriction_ref` | `current_record_ledger`. | Do not drop current rights on restore. |
| `recipient_scope_refs` | `assigned_shipping_processor`. | Valid external/internal recipients. |
| `copy_lineage_ref` | `contact_copy_graph_v9`. | Active stores/copies affected. |
| `effective_from/next_review` | Approved timestamps. | Prevents stale decisions, owner offboarding. |
| `approval_ref` | `review_opaque_041`. | Who signed and whether mandated. |
| `coverage_state` | `VERIFIED / PARTIAL / UNKNOWN`. | Never hides gaps. |

**Do not put raw customer phones, emails, names, or plaintext tokens into the matrix.** This is a governance metadata store; identifiers and evidence refs remain linkable and need their own ACLs/retention and controls.

## 6. Data owner, steward, and approval path in the checklist

A row with every column populated can still FAIL if the **owner is invalid**.

| Role | Decision rights | Do not confuse with |
| --- | --- | --- |
| **Business/data owner** | Accountable for business data domain, field necessity/purpose, classification signoff within mandate. | Does not automatically hold raw read/DB admin. |
| **Data steward** | Reviews categories, schemas, lineage, quality, mappings, review queues. | Cannot self-approve high-risk downgrades without authority. |
| **Security/IAM** | Defines handling controls, IAM/KMS/PEP, risk and negative tests. | Does not replace the business purpose owner. |
| **Privacy/legal/records** | Reviews lawful basis, retention, holds, cross-border/contracts when needed. | Does not self-prove actual API/DB controls. |
| **Engineering/Platform custodian** | Implements DTOs, labels, schema gates, storage, event routing, deletion. | Does not own data purpose just because of admin access. |
| **Vendor/recipient owner** | DPA/subprocessor/contract, export destinations, and offboarding. | Vendor certificate does not prove all offline copies. |
| **Independent assurance** | Reviews evidence, test scope, residuals, and authorized signoff. | Should not read raw PII if metadata suffices. |

### A valid approval record

- **Active actor/role**, a real accountable person/unit, not merely `owner_email!=null`.
- **Approval scope** covering asset/field/category/purpose/recipient/tenant/time and version.
- **No self-approval** for reclassification downgrades or high-risk raw permissions.
- **Rationale** stating semantics/impact/evidence source; may use bounded samples in an evidence store.
- **Review triggers** when source schema, data use, vendor, classification taxonomy, or retention changes.
- **Deactivated owner** transitions to pending reassignment, rather than letting old approvals authorize new purposes indefinitely.

## 7. “Has matrix” but low coverage: what to measure before production?

**Eligible population** is not just database tables. Must inventory:

1. Web/mobile/partner input schemas, hidden SDK fields, free text, file uploads.
2. Primary DB tables/JSON paths, materialized views, CDC streams.
3. Read replicas, caches, search indexes, feature stores, vectors/embeddings.
4. Kafka/queues, dead-letter queues, delayed retries/replay topics.
5. Warehouse/raw landing/data lakes, BI/report exports.
6. Object storage, PDF/Excel/CSV attachments, versioned objects, signed links.
7. Operational logs/APM/traces/metrics, DLP findings, and audit evidence.
8. CI/test fixtures, snapshots, build artifacts, screenshots/HAR, container layers.
9. Backup/DR archives/cross-region copies, restore sandboxes.
10. SaaS/vendor/subprocessor/OCR/AI inputs/outputs, offline recipient copies.
11. Legacy systems, shadow datasets, old event formats, previous schema versions.
12. Cloud accounts/projects/tenants/regions and unmanaged endpoints that may have received data.

It is not always required to **scan every byte** of every copy if sufficient policy/evidence exists; however, there must be a **coverage model**: discovered/eligible, observable, sampled, parser-supported, unobservable, plus risk/owner for gaps. Never mark an unenumerated vendor account as `no sensitive data`.

### Coverage needs at least three denominators

- **Asset coverage:** eligible assets/fields with approved classifications.
- **Data-flow coverage:** source→target/recipient paths with handling decisions and copy ownership.
- **Effective-control coverage:** PEPs/entry/egress paths tested with positive/negative cases.

A `100% asset labels` figure can coexist with `0% verified exports`; production criteria must assess them separately.

## 8. Choosing classifiers and provenance: approved ≠ predicted

Labels come from:

- **Schema/design decisions** approved by owner/steward for defined fields.
- **Trusted classification services** with policy/version and decision owner.
- **DLP pattern detectors**: matching emails/phones/tokens, carrying FP/FN and parser gaps.
- **ML/AI classifiers**: estimating categories with confidence, not authority by themselves.
- **Partner/document labels**: labels from files, SaaS systems, or users; require trust review.
- **Legacy label mappings**: source/version/field context and approved rules.
- **Inherited labels** from parent tables/buckets/files: protection floor or initial candidate.
- **Current restriction ledger**: not a classification, yet holds precedence at serving time.

Policy must distinguish **`PROPOSED` / `APPROVED` / `REVIEW_REQUIRED` / `UNKNOWN`**. A scanner spotting `PHONE_LIKE` in a synthetic fixture does not make every row real PII; no match also does not prove safety when parsers are missing, archives are encrypted, vendors block reads, or regexes miss.

### Never let untrusted sources self-grant authority

If a client sends `classification=PUBLIC` or an event header `is_internal=true`, that is only an **untrusted claim** unless validated against a trusted source/issuer. A producer must never self-label PUBLIC to bypass an export gate.

## 9. Inheritance, precedence, and conflict rules

The classification matrix must specify how multiple simultaneous labels are handled:

| Scenario | Safe handling |
| --- | --- |
| Table INTERNAL, field `delivery_phone` RESTRICTED. | Field-specific restriction wins; do not downgrade to table level. |
| File has PUBLIC content and a Restricted appendix. | Protect bundle at required level, optionally split/redact sensitive part. |
| Source label PRIVATE, scanner spots live secret. | Do not auto-declassify; review evidence/provenance. |
| Legacy tag `KEEP` and field Restricted. | `KEEP` relates to retention/hold, cannot ordinally compare with sensitivity. |
| User switches Restricted→Public in UI. | Require authority/declassification review, do not auto-permit. |
| Two approved policy rules share scope with different outcomes. | `CONFLICT_REVIEW`; never pick first-match. |
| Unknown category inside nested JSON. | Restrict/queue review, never default to Public. |
| Input copy from old snapshot carries label v1. | Interpret historical provenance, apply **current restrictions** before serving. |

If the taxonomy defines an ordering `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`, one can apply a **higher-level floor** for bundles, yet this **does not allow inferring category/purpose/retention** and does not apply to incomparable obligations.

## 10. Reconciling the matrix with purpose-to-field necessity

A properly classified field **still may not be collected or shared** if unnecessary for the purpose.

| Purpose | Necessary fields | Usually unnecessary fields | Production acceptance |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | `order_ref`, active shipment address/phone, status. | Support notes, auth tokens, full customer history. | Task-scoped raw contact only, no unrelated fields. |
| `MONTHLY_SALES_REPORTING` | `amount_minor`, `currency`, `reporting_period`. | Raw phone/address/notes. | Warehouse API/export uses approved projection/aggregate. |
| `SUPPORT_CASE_HANDLING` | Case/order status, masked contact hint, selected notes. | Every tenant's raw customer profile. | Assigned case/tenant check, network response masked. |
| `REFUND_RECONCILIATION` | Payment transaction refs, amount, status. | Shipment phone outside specific investigation. | Finance purpose and record scope, separate retention. |
| `SECURITY_INVESTIGATION` | Event refs, timestamps, case-specific evidence. | Routine full request bodies. | Restricted JIT evidence, no raw SIEM tickets. |
| `DR_RECOVERY` | Backups needed to restore approved data/state. | Uncontrolled cloned datasets for analytics/CI. | Current IAM/ledger reconciliation before serving. |
| `REGRESSION_TEST` | Synthetic fixtures meeting schema and edge cases. | Live production customers/secrets. | Provenance verified, isolated exception for prod-derived data. |

The **classification matrix** defines protection levels; the **necessity decision** defines which fields are used. Never infer “Finance service can view CONFIDENTIAL” means receiving every Financial Record and Personal Contact. Access requires **purpose × field × row/tenant × action × recipient × time**.

## 11. Mapping labels to protection obligations

To verify production, the matrix must link to **obligation IDs**, not merely color-coded cells.

| Label/category/context | Reference obligation | Enforcement and verification point |
| --- | --- | --- |
| `PERSONAL_CONTACT / RESTRICTED` | `MASK_FOR_SUPPORT`, `ASSIGNED_SHIPPING_RAW_ONLY`. | API DTO/serializer, ABAC/tenant/field tests. |
| `CREDENTIAL` | `NO_ROUTINE_LOGGING`, `NO_BULK_EXPORT`, limited keys. | Log/CI checks, KMS deny tests. |
| `FINANCIAL_RECORD` | Scoped finance read, approved retention schedule. | DB/views + record-type retention/hold checks. |
| `SUPPORT_FREE_TEXT` | Restricted content parser, attachment handling. | UI/API/file/AI prompt access, DLP coverage. |
| `PUBLIC_PRODUCT_CONTENT` | Publication approval and integrity. | Actual anonymous endpoint and hidden draft exclusion. |
| `SECURITY_EVIDENCE` | Restricted audit access, evidence integrity. | Audit vault/JIT/retention, no raw copied into tickets. |
| `DERIVED_EMBEDDING` | Preserve lineage, tenant/purpose, and deletion obligations. | Vector search/RAG auth and stale index tests. |
| `MIXED_DOCUMENT` | Highest applicable handling floor plus split/redaction. | Content-aware document output/recipient checks. |

Never assume **encryption replaces minimization**: a ciphertext copy still needs purpose, owner, keys/recipients, TTL/hold, and a deletion path. Also never use RESTRICTED to automatically set “keep forever”.

## 12. Architecture proving the classification matrix reached the data plane

```mermaid
flowchart TD
    CAT["Inventory + field/record/copy catalog"] --> MATRIX[("Versioned classification matrix")]
    TAX["Approved taxonomy and trusted provenance"] --> MATRIX
    OWN["Data owner / steward / approval registry"] --> MATRIX
    MATRIX --> DEC["Purpose, recipient and control decision"]
    PUR["Approved purpose-to-field decisions"] --> DEC
    RET["Retention, hold and current deletion ledger"] --> DEC
    DEC --> PEP["Policy enforcement at source and egress"]
    PEP --> API["HTTP/UI projection and masking"]
    PEP --> DB["DB grants, RLS and column views"]
    PEP --> EVT["Kafka/events/DLQ and consumers"]
    PEP --> EX["Exports and SaaS recipients"]
    PEP --> LOG["Telemetry / audit / CI"]
    PEP --> COP[("Cache/search/warehouse/backup/AI")]
    API --> TEST["Synthetic effective access and bytes tests"]
    DB --> TEST
    EVT --> TEST
    EX --> TEST
    LOG --> TEST
    COP --> TEST
    TEST --> GATE{"Release gate: scope and risk acceptable?"}
    GATE -- "PASS" --> SHIP["Controlled release + monitoring"]
    GATE -- "FAIL/UNKNOWN high-risk" --> FIX["Restrict / fix / independently review"]
    FIX --> MATRIX
```

**Common design failure:** Build passes because `classification-matrix.yml` exists in the repo, while producers still serialize full entities over endpoints/events; the data plane ignores the new mapping. The gate must measure **policy intent → PEP deployment → effective access/output** with metadata and appropriately scoped tests.

## 13. Sample classification matrix for an e-commerce platform

The table below uses **hypothetical data/schemas**, yet demonstrates how a production checklist must connect fields, categories, levels, purposes, and obligations. Refs are **metadata**, never raw customer records.

| Asset/field | Category | Level | Purpose/consumer | Handling and lifecycle evidence |
| --- | --- | --- | --- | --- |
| `products.published_description` | PRODUCT_CONTENT. | PUBLIC after publication approval. | Web/catalog view. | No unpublished drafts exposed; version/publish proof. |
| `orders.order_ref` | LINKABLE_IDENTIFIER. | CONFIDENTIAL per hypothetical domain policy. | Fulfillment, Support, Finance scoped. | Tenant isolation, event ref, retention by record type. |
| `orders.amount_minor`, `currency` | FINANCIAL_RECORD. | CONFIDENTIAL. | Revenue report/refund. | Approved finance projection, avoid raw profile. |
| `orders.delivery_phone` | PERSONAL_CONTACT. | RESTRICTED. | Assigned shipping only for raw. | Support masked, Finance denied, purpose expiry and deletion ledger. |
| `orders.delivery_address` | PERSONAL_CONTACT. | RESTRICTED. | Fulfillment/carrier. | Row/task/recipient scope, no broad export. |
| `orders.invoice_ref` | FINANCIAL_RECORD. | CONFIDENTIAL. | Billing/records. | Distinct retention and hold authority from contact. |
| `orders.support_note` | SUPPORT_FREE_TEXT, maybe CONTACT/CREDENTIAL. | RESTRICTED candidate. | Assigned support case. | Content scan/attachments, high-risk review, no BI. |
| `payments.transaction_ref` | FINANCIAL_TRANSACTION. | CONFIDENTIAL/RESTRICTED by actual impact. | Refund/reconciliation. | Ref-only where possible, restricted consumer. |
| `auth.debug_token` | CREDENTIAL. | RESTRICTED. | No routine business purpose. | Reject logging/export, secret/incident response. |
| `order_revenue_event.amount_minor` | FINANCIAL_RECORD. | CONFIDENTIAL. | Finance warehouse. | Exact event contract fields, no contact. |
| `support_masked_contact_hint` | DERIVED_LINKABLE. | At least handling appropriate to source/use. | Assigned Support view. | Raw source remains RESTRICTED; no reverse inference assumptions. |
| `sales_monthly_aggregate` | BUSINESS_REPORT. | Based on effective re-identification/linkability. | Finance analytics. | Verify aggregation & small-cell leakage risk. |
| `ticket_document_*.pdf` | MIXED_DOCUMENT. | Restricted floor pending content scan. | Support case. | PDF/Office/OCR/metadata coverage, attachments/versions. |
| `support_embedding_index` | DERIVED_FEATURE/LINKABLE. | Reviewed against source sensitivity. | Scoped semantic search. | Tenant ACL, RAG filters, deletion propagation. |
| `http_access_log` | SECURITY_TELEMETRY/LINKABLE. | Depends on fields and source. | Observability/SOC. | No routine raw body/token, bounded retention/ACL. |
| `orders_backup_region_b` | BACKUP_COPY of multiple categories. | Protect for highest relevant bundle. | DR recovery. | KMS/region grants, current restrictions before serve. |
| `ci_test_customer_fixture` | SYNTHETIC_TEST if verified provenance. | Based on test content. | Regression test. | Provenance attestation; prod-derived exceptions separate. |
| `saas_helpdesk_export` | SUPPORT_FREE_TEXT/PERSONAL_CONTACT. | RESTRICTED. | Approved vendor processing. | DPA/subprocessors/recipient, retention, offline copy residuals. |

**Note:** Sensitivity of derived aggregates or pseudonymous values **cannot be inferred from the name alone**. Data owners must evaluate linkability/re-identification and threat models; if genuinely anonymous under applicable criteria, that determination requires independent evidence.

### Columns hidden in the quick-read table

In a real system each row also needs `owner_assignment_ref`, `schema_version_ref`, `policy_version_ref`, `evidence_ref`, `approved_at`, `retention_policy_ref`, `copy_lineage_ref`, `coverage_state`, `last_verified_at`. A 5-column summary view should provide **drill-down** to the full registry; never sacrifice traceability for dashboard aesthetics.

## 14. Evidence of a row: from candidate label to approved decision

A **classification decision record** should specify:

1. **What:** `asset_ref`, `field_path`, schema/record type, version, and source.
2. **Category:** one or more categories, confidence/source when derived.
3. **Impact/classification:** approved sensitivity and protection floor.
4. **Why:** evaluation basis, business context, threat/impact, and linked policy.
5. **Who:** accountable active data owner, steward, independent reviewer when required.
6. **For what:** approved purpose/processing activity refs without mixing decision authority.
7. **Where to apply:** PEP/control obligation IDs, API/view/event/export/backup dependencies.
8. **When:** effective interval, next review, and change triggers.
9. **How tested:** test/evidence refs, source/recipient/tenant scopes, outcome.
10. **Residuals:** unobserved copies or field paths/missing parsers, owner, and risk.

### Illustrative JSON metadata

```json
{
  "classification_decision_ref": "class_decision_demo_004",
  "policy_ref": "commerce_classification_policy_v8",
  "asset_ref": "commerce_orders",
  "field_path": "orders.delivery_phone",
  "schema_version_ref": "orders_schema_v23",
  "source_system_ref": "order_service",
  "taxonomy_version_ref": "sensitivity_taxonomy_v5",
  "data_category_refs": ["PERSONAL_CONTACT"],
  "sensitivity_ref": "RESTRICTED",
  "provenance_ref": "approved_source_schema_metadata",
  "owner_assignment_ref": "logistics_data_owner_assignment_v4",
  "steward_ref": "commerce_data_steward",
  "approval_ref": "independent_review_demo_032",
  "purpose_policy_refs": ["SHIPMENT_FULFILLMENT"],
  "control_obligation_refs": [
    "ASSIGNED_SHIPPING_RAW_ONLY",
    "MASK_FOR_SUPPORT",
    "NO_RAW_ANALYTICS",
    "METADATA_ONLY_AUDIT"
  ],
  "retention_policy_ref": "shipping_contact_retention_v3",
  "restriction_ledger_ref": "current_record_restrictions",
  "copy_lineage_ref": "orders_contact_copy_graph_v9",
  "effective_window_ref": "approved_classification_window_v8",
  "coverage_state": "VERIFIED_IN_DECLARED_SCOPE",
  "test_evidence_refs": [
    "http_field_projection_test_demo",
    "finance_denial_test_demo",
    "restore_anti_resurrection_test_demo"
  ],
  "unknown_copy_refs": [
    "vendor_historical_archive_pending_review"
  ],
  "contains_raw_customer_values": false
}
```

If `coverage_state=VERIFIED_IN_DECLARED_SCOPE` yet `unknown_copy_refs` exists, one may only say **verified across the tested systems/PEPs**, never **globally classified and fully compliant**. An approval record also does not guarantee every PEP is running the right version in production.

## 15. Versioned YAML classification matrix with explicit default behavior

Example **intermediate policy manifest** understandable by GitOps/CI/classification services; decision codes and refs need real mappings to PEPs. Do not copy directly as an approved production file.

```yaml
classification_matrix:
  matrix_ref: commerce_classification_matrix_v8
  matrix_version: 8
  state: APPROVED
  taxonomy_ref: enterprise_sensitivity_taxonomy_v5
  policy_owner_ref: enterprise_data_governance
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  effective_window_ref: matrix_v8_approved_window

  trusted_sources:
    asset_catalog_ref: commerce_asset_registry
    owner_registry_ref: active_accountable_assignments
    purpose_registry_ref: approved_processing_purposes
    retention_and_hold_ref: records_authority_registry
    deletion_ledger_ref: current_record_restrictions
    recipient_contract_ref: approved_recipient_scopes
    lineage_registry_ref: source_to_copy_inventory

  defaults:
    unknown_sensitive_field: RESTRICT_AND_REVIEW
    missing_owner_or_approval: REVIEW_AND_DENY_NEW_RAW_SHARE
    unknown_schema_version: BLOCK_NEW_EXPORT
    unsupported_document_parser: COVERAGE_UNKNOWN
    conflicting_labels: CONFLICT_REVIEW
    unapproved_declassification: DENY
    copy_not_in_inventory: REGISTER_GAP_AND_OWNER
    missing_current_deletion_ledger_on_restore: NO_SERVING

  rows:
    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.delivery_phone
      category_refs: [PERSONAL_CONTACT]
      sensitivity: RESTRICTED
      data_owner_assignment_ref: logistics_owner_assignment_v4
      approval_ref: steward_security_review_demo_17
      purpose_policy_refs: [SHIPMENT_FULFILLMENT]
      control_refs:
        - assigned_shipping_raw_only
        - support_masked_output_only
        - finance_raw_deny
        - metadata_only_audit
      retention_policy_ref: contact_retention_v3
      source_provenance_ref: approved_order_schema
      classification_effective_ref: decision_window_v4

    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.invoice_ref
      category_refs: [FINANCIAL_RECORD]
      sensitivity: CONFIDENTIAL
      data_owner_assignment_ref: finance_records_owner_v6
      approval_ref: invoice_classification_approved_v6
      purpose_policy_refs:
        - INVOICE_RECORD_KEEPING
        - REFUND_RECONCILIATION
      control_refs:
        - finance_scoped_read
        - restricted_external_share
      retention_policy_ref: invoice_records_retention_v6
      source_provenance_ref: approved_billing_schema
      classification_effective_ref: decision_window_v6

    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.support_note
      category_refs: [SUPPORT_FREE_TEXT]
      sensitivity: RESTRICTED_CANDIDATE
      data_owner_assignment_ref: support_owner_v3
      approval_ref: pending_content_coverage_review
      purpose_policy_refs: [SUPPORT_CASE_HANDLING]
      control_refs: [assigned_support_only, block_bulk_export]
      retention_policy_ref: support_case_retention_v2
      coverage_state: REVIEW_REQUIRED

  release_requirements:
    matrix_schema_validation: REQUIRED
    owner_and_approvals_current: REQUIRED
    purpose_to_field_alignment: REQUIRED
    actual_export_and_api_field_test: REQUIRED
    database_role_and_column_test: REQUIRED
    events_and_vendor_copy_inventory: REQUIRED
    current_deletion_restrictions_on_restore: REQUIRED
    no_raw_pii_in_audit_or_ci: REQUIRED
    unknown_high_risk_coverage: BLOCK_UNLESS_AUTHORIZED_EXCEPTION
```

**Important:** `RESTRICTED_CANDIDATE` is a hypothetical review state, not a level within the four-tier taxonomy. If the target taxonomy only accepts official levels, the data model must separate `sensitivity=UNKNOWN` and `review_status=REVIEW_REQUIRED`, applying a **separate protection floor** until approved. Never use ad-hoc strings as production levels without validation.

### Who can edit the YAML?

Engineering may propose, yet **data owners/stewards + security/privacy/records reviewers** must approve fields under their mandates, and a trusted release workflow must verify integrity/versions. A PR self-editing `classification=PUBLIC`, modifying the validator, and self-publishing does not create an independent control.

## 16. PostgreSQL metadata registry: schema and basic constraints

SQL illustrates a **metadata-only** registry comprising versioned matrices, field decisions, and copy states. It does not replace production RBAC/RLS/audit/event outbox/cryptographic integrity.

```sql
CREATE TABLE classification_matrix_versions (
    matrix_version_ref TEXT PRIMARY KEY,
    matrix_family_ref TEXT NOT NULL,
    version_number BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('DRAFT','APPROVED','SUPERSEDED','REVOKED')
    ),
    taxonomy_version_ref TEXT NOT NULL,
    owner_assignment_ref TEXT NOT NULL,
    approval_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
      OR effective_until > effective_from),
    UNIQUE (matrix_family_ref, version_number)
);

CREATE TABLE governed_assets (
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','PARTIAL','UNKNOWN')
    ),
    source_lineage_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, schema_version_ref)
);

CREATE TABLE classification_field_decisions (
    decision_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    record_scope_ref TEXT NOT NULL,
    category_refs JSONB NOT NULL,
    sensitivity_ref TEXT NOT NULL,
    matrix_version_ref TEXT NOT NULL REFERENCES
      classification_matrix_versions(matrix_version_ref),
    owner_assignment_ref TEXT NOT NULL,
    source_provenance_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    necessity_decision_ref TEXT,
    control_obligation_refs JSONB NOT NULL,
    retention_policy_ref TEXT,
    decision_state TEXT NOT NULL CHECK (
      decision_state IN ('APPROVED','REVIEW_REQUIRED',
        'CONFLICT','UNKNOWN','REJECTED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (asset_ref, schema_version_ref)
      REFERENCES governed_assets(asset_ref, schema_version_ref),
    UNIQUE (asset_ref, schema_version_ref, field_path,
      record_scope_ref, matrix_version_ref)
);

CREATE TABLE classified_data_copy_states (
    copy_state_ref UUID PRIMARY KEY,
    source_decision_ref UUID NOT NULL
      REFERENCES classification_field_decisions(decision_ref),
    target_copy_ref TEXT NOT NULL,
    target_copy_version_ref TEXT NOT NULL,
    target_pep_ref TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    classification_applied_ref TEXT,
    application_state TEXT NOT NULL CHECK (
      application_state IN ('PENDING','APPLIED','VERIFIED_IN_SCOPE',
        'PARTIAL','UNKNOWN','BLOCKED')
    ),
    effective_test_evidence_ref TEXT,
    observed_at TIMESTAMPTZ,
    UNIQUE (source_decision_ref, target_copy_ref,
      target_copy_version_ref, target_pep_ref)
);

CREATE INDEX classification_by_asset
  ON classification_field_decisions(
    asset_ref, schema_version_ref, decision_state
  );

CREATE INDEX classification_copy_gaps
  ON classified_data_copy_states(
    application_state, target_pep_ref
  );
```

### A registry is not security on its own

- `approval_ref` must resolve to an **active authorized reviewer** and valid time, not just non-null text.
- `record_scope_ref` may be a tenant/type/time cohort; actual row-level enforcement does not live inside this metadata SQL.
- Unique constraints do not prevent **two decisions with different scopes from conflicting**; policy evaluators and temporal constraints are needed.
- `category_refs JSONB` and `control_obligation_refs` need schema validation and canonical enums/registries.
- Never store raw PII in `field_path` or asset refs; user-supplied filenames can contain PII.
- `classified_data_copy_states` covers only **known copies**; a separate inventory/coverage denominator is required.
- **Matrix approval** does not prove `PEP deployment` or final bytes; test/evidence tables/links are needed.
- Immutable approval history, least-privilege updates, SoD, index cardinality, and registry retention must also be designed.

## 17. SQL gap queries: fields missing approved classification

### 17.1. Fields belonging to schema without an approved decision for the version

A system needs an independent schema path registry; the decision table alone cannot count **fields never entered into the catalog**. Add the metadata table below:

```sql
CREATE TABLE declared_schema_fields (
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    field_kind TEXT NOT NULL,
    is_sensitive_candidate BOOLEAN NOT NULL DEFAULT TRUE,
    discovery_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, schema_version_ref, field_path),
    FOREIGN KEY (asset_ref, schema_version_ref)
      REFERENCES governed_assets(asset_ref, schema_version_ref)
);

SELECT
    f.asset_ref,
    f.schema_version_ref,
    f.field_path,
    f.field_kind,
    f.discovery_ref
FROM declared_schema_fields AS f
LEFT JOIN classification_field_decisions AS d
  ON d.asset_ref = f.asset_ref
 AND d.schema_version_ref = f.schema_version_ref
 AND d.field_path = f.field_path
 AND d.matrix_version_ref = :approved_matrix_version_ref
 AND d.decision_state = 'APPROVED'
WHERE d.decision_ref IS NULL
ORDER BY f.asset_ref, f.schema_version_ref, f.field_path;
```

**Proper interpretation:** Inventoried fields **lacking a matching approved decision in the registry**. The query does not prove they contain PII, were shared, or that all schema paths were discovered. For record-specific decisions, add scope logic to avoid flagging false missing items.

### 17.2. Unapproved decisions

```sql
SELECT
    d.decision_ref,
    d.asset_ref,
    d.field_path,
    d.sensitivity_ref,
    d.decision_state,
    d.owner_assignment_ref,
    d.matrix_version_ref
FROM classification_field_decisions AS d
WHERE d.matrix_version_ref = :approved_matrix_version_ref
  AND d.decision_state <> 'APPROVED'
ORDER BY d.asset_ref, d.field_path;
```

This query returns **decision candidates** needing review, which does not mean the source can be processed outside all prior policies; the release gate must check exact affected routes and existing valid protections.

### 17.3. Target copies not verified in scope

```sql
SELECT
    d.asset_ref,
    d.field_path,
    c.target_copy_ref,
    c.target_copy_version_ref,
    c.target_pep_ref,
    c.recipient_scope_ref,
    c.application_state,
    c.classification_applied_ref
FROM classification_field_decisions AS d
JOIN classified_data_copy_states AS c
  ON c.source_decision_ref = d.decision_ref
WHERE d.matrix_version_ref = :approved_matrix_version_ref
  AND c.application_state <> 'VERIFIED_IN_SCOPE'
ORDER BY d.asset_ref, c.target_copy_ref;
```

**Warning:** If `classified_data_copy_states` has no rows, an INNER JOIN returns 0 rows even if copies were never inventoried. Thus, the release gate needs the data-flow/copy registry as the **population** and uses outer joins when calculating coverage.

## 18. Real-world coverage problem: never use one query to claim 100%

Suppose the matrix has 150 field decisions, all `APPROVED`, yet:

- 10 declared fields are not yet in matrix v8.
- 4 Kafka message schemas have new nested fields.
- 1 CI artifact store contains an unscannable ZIP file.
- 2 vendor subprocessors lack APIs to enumerate copies.
- DR region B is running policy v6 due to deployment lag.
- All tests ran with an admin account, without unauthorized persona tests.

Reporting **“150/150 approved = 100% compliant”** uses the wrong denominator. Reports should separate **approved decisions / eligible declared fields**, **observable flows / discovered flows**, **PEP tests passed / required PEP tests**, **reconciled known copy targets / eligible target inventory**, and **unknown/unobservable paths**.

### Acceptance status classification

| State | Meaning |
| --- | --- |
| `DOCUMENTED` | Table/schema exists, insufficient signoff. |
| `OWNER_APPROVED` | Valid authority + decision version. |
| `CONTROL_APPLIED` | Config/PEP deployed in scope. |
| `VERIFIED_IN_SCOPE` | Effective tests/evidence pass in scope. |
| `REVIEW_REQUIRED` | Missing authority/category/conflict. |
| `PARTIAL` | Some targets/tests/coverage unfulfilled. |
| `UNKNOWN` | Unobservable/unsupported parser or missing source. |
| `BLOCKED_RELEASE` | Fails hard gate without valid exception. |
| `EXCEPTION_ACCEPTED` | Valid risk exception in scope/time, **not equal to verified**. |

A system can have an **approved matrix** and a **blocked release** because data already leaked to raw analytics/vendors or API paths remain unenforced. Separating states avoids paper-only compliance.

## 19. Spring Boot pseudocode: enforcing the matrix at the policy decision boundary

This pseudocode is **not compile-ready**, focusing on how a service references **approved classification decisions and current policies** rather than trusting a request's `label` field.

```java
ResponseEntity<?> getMonthlyRevenue(
        VerifiedWorkloadIdentity caller,
        MonthlyReportRequest request) {

    // Trusted business context, not an arbitrary purpose HTTP header.
    ApprovedPurpose purpose = purposeRegistry.findApproved(
        "MONTHLY_SALES_REPORTING", caller.workloadRef()
    );
    ApprovedDataContract contract = contracts.loadApproved(
        "monthly_sales_report_v5"
    );
    TrustedAssetVersion asset = catalog.findExact(
        "commerce_orders", "orders_schema_v23"
    );

    if (purpose == null || contract == null || asset == null) {
        return ResponseEntity.status(403).build();
    }
    if (!caller.hasApprovedScope(purpose, contract)
            || !tenantPolicy.authorized(
                caller, request.verifiedTenantScopeRef())
            || !recipientPolicy.matches(
                caller, contract.recipientScopeRef())) {
        return ResponseEntity.status(403).build();
    }

    ApprovedClassificationMatrix matrix =
        classificationRegistry.loadEffectiveApproved(
            "commerce_classification_matrix_v8"
        );

    if (matrix == null
            || !matrix.hasApprovedOwnerAndSchema(asset)
            || !matrix.allOutputFieldsCovered(
                asset, contract.outputFieldPaths())
            || !matrix.obligationsCompatibleWith(contract)
            || !policyDeployment.activeVersionMatches(matrix)) {
        audit.recordMetadataOnly("MATRIX_POLICY_NOT_READY",
            contract.reference(), request.opaqueRequestRef());
        return ResponseEntity.status(409).build();
    }

    // SQL projection must select only the allowed fields/rows.
    List<RevenueRow> rows =
        revenueRepository.queryApprovedPeriodAndTenant(
            request.approvedReportingPeriodRef(),
            request.verifiedTenantScopeRef()
        );

    CurrentRestrictions restrictions =
        restrictionsLedger.loadCurrentFor(
            asset.reference(), request.verifiedTenantScopeRef()
        );

    if (restrictions == null) {
        return ResponseEntity.status(409).build();
    }

    // Do not emit response chunks before schema/restriction checks pass.
    ApprovedRevenueReport output =
        strictSerializer.serializeApprovedProjection(rows, contract);

    if (!outputContractGate.exactlyMatches(output, contract)
            || !restrictionGate.compliant(
                output, contract, restrictions)) {
        audit.recordMetadataOnly("FIELD_OR_RESTRICTION_BLOCK",
            contract.reference(), request.opaqueRequestRef());
        return ResponseEntity.status(409).build();
    }

    audit.recordMetadataOnly("REPORT_DELIVERED_IN_SCOPE",
        contract.reference(), request.opaqueRequestRef());

    return ResponseEntity.ok(output);
}
```

### Hardening points before real usage

- `VerifiedWorkloadIdentity` must come from an **authenticated/trusted context**, not just a caller-supplied field.
- Category/classification/owner/purpose/contract decisions need **versions/effective times and integrity**, not editable text columns.
- `policyDeployment.activeVersionMatches` must check the **actual deployment**, not merely a merged YAML file.
- **Row/tenant/recipient** checks must not be skipped even when field names match.
- Reading current restrictions ledger and serializing must address **concurrent updates/races**; consistency/version fencing is needed to avoid returning restricted data mid-response.
- `exactlyMatches` should cover **nested fields, aliases, and alternate serializers/error paths**; not just comparing Java DTO annotations.
- If a streaming response emits raw bytes before authorization finishes, “deny afterward” is too late.
- Never log `rows` or the full `request` object on denial.
- An approved matrix does not make data use automatically valid; still enforce **necessity, retention, IAM, and contract/legal obligations**.
- An unavailable classification registry may have an **action-approved fallback**, yet must never default to permitting **new raw exports** without authority.

### Use-case-separated DTO projections

```java
record RevenueRow(
    String orderRef,
    long amountMinor,
    String currency,
    String reportingPeriod
) {}

record ShippingContactView(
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

Never reuse `OrderEntity` across every endpoint just because the data matrix declared `delivery_phone=RESTRICTED`. If the API still returns the phone in response JSON and the client masks it in UI, **the control has failed** even with perfect metadata.

## 20. Database access: RLS, views, column grants, and current matrix version

**A classification label does not block SQL by itself.** The data plane must combine appropriate layers:

- **RLS/tenant policies** to restrict rows per tenant/actor.
- **Column grants or approved views** so Finance cannot read phones and Support cannot read raw data outside cases.
- **Service identity + ABAC/purpose scope** to bind permissions to tasks.
- **Bounded queries** instead of `SELECT *` when only revenue aggregates are needed.
- **Separate data stores/projections** when sensitivity and retention differ significantly.
- **KMS keys and decrypt scope** for Restricted data; encryption does not reduce approved permissions.
- **Read replica and analytics grants** differ from primary; never treat production DB role tests as representative everywhere.
- **Schema change tests** to catch new fields entering `VIEW *`, ORM mappings, stored procedures, or materialized views.

### SQL example of a report-only view

```sql
CREATE VIEW finance_revenue_projection AS
SELECT
    tenant_ref,
    order_ref,
    amount_minor,
    currency,
    reporting_period
FROM orders;

-- Pseudocode for actual GRANT design:
-- REVOKE broad table permissions from finance_reporting_role.
-- GRANT scoped read to approved projection only.
-- Test role-level/tenant-level access as a non-admin actor.
```

**Warning:** The view above does not filter tenants or periods on its own; security still depends on underlying RLS, grants, and trusted session identity. Never consider this example production-complete or grant privileges without checking privilege inheritance. `tenant_ref` can be linkable metadata and should not be exposed if consumers do not need it.

### Minimum negative tests

Across synthetic tenants A/B, the Finance role must:

- Read `amount_minor` within approved scope.
- Fail to read `delivery_phone` via tables, other views, report endpoints, or exports.
- Fail to read tenant B records.
- Fail to use inherited roles/SQL functions to bypass column rules.
- Fail to decrypt Restricted backups or query search indexes holding phones.
- Emit metadata-only audits recording actual role and policy/contract version.

## 21. Event brokers and CDC: verify the matrix on both producers and consumers

Event-driven systems commonly fail when **full entities** are serialized to topics with consumers needing no raw data.

### Payload anti-pattern

```json
{
  "event_kind": "OrderUpdated",
  "event_ref": "event_demo_033",
  "order_ref": "order_demo_009",
  "amount_minor": 145000,
  "currency": "VND",
  "delivery_phone": "synthetic-phone-marker",
  "delivery_address": "synthetic-address-marker",
  "customer_note": "synthetic-note-marker"
}
```

### Minimized payload for Finance

```json
{
  "event_kind": "RevenueRecorded",
  "event_version": 3,
  "event_ref": "event_demo_033",
  "order_ref": "order_demo_009",
  "amount_minor": 145000,
  "currency": "VND",
  "reporting_period": "demo-period",
  "source_contract_ref": "revenue_event_contract_v3"
}
```

**The test matrix must verify producer, broker, consumer, retry/DLQ, and replay**:

- Does the source schema version of every emitted field have an approved classification decision?
- Does the consumer have an approved purpose/recipient contract and receive only required fields?
- Does adding a nested `customer_note` field fail the schema gate or silently emit extra data?
- Do dead-letter queues and retries have separate TTL/access/stores; do old payloads carry old labels?
- Is an old event v10 after deletion v11 rejected by the current ledger/version?
- Does cross-region topic replication enforce region/tenant contracts and key/ACL scopes?
- Do trace/error logs accidentally record full message bodies?
- Do external connectors/SaaS receive projected payloads **before egress**?

Accurate sensitivity labels do not replace **payload minimization**: sending raw phone numbers to BI and tagging them Restricted in the warehouse still creates an unnecessary copy.

## 22. Exports, object storage, and copies outside organization boundaries

The classification matrix must attach to **recipient-specific output obligations** and the data-copy inventory.

| Channel | What must be verified before production | How to verify |
| --- | --- | --- |
| **CSV/XLSX/PDF** | Fields/rows/hidden sheets/metadata/attachments per contract. | Scan **final artifact bytes** with parser coverage. |
| **S3-like object export** | ACL/public block, exact object version, key, retention. | Actual anonymous/cross-account/recipient tests. |
| **Signed URL** | Audience/purpose, TTL, object category, audit. | Link access state; track downloaded files separately. |
| **Email/chat/share link** | No pasting full reports containing raw records. | DLP egress/preview/link verification. |
| **Third-party API** | Approved recipient, schema/field allowlist, version, contract. | Test actual transmitted payload, no extra fields. |
| **Analytics SaaS** | Aggregate/filtered data matching purpose; vendor storage/logs. | Export manifests + downstream owner/evidence. |
| **Support ticket escalation** | PII/secrets in screenshots/HARs/attachments. | Redaction at source, restricted evidence ref. |
| **Cross-region DR** | Residency/approved regions, KMS and access restrictions. | Copy and restore policy tests. |

**Never equate `link expired` with `recipient copy deleted`**: the external party may have already downloaded the file. A vendor certificate must also record **scope, exclusions, backups/subprocessors**. If uninspectable directly, status is contractual evidence/UNKNOWN with an owner, never “verified globally”.

## 23. Logs, telemetry, audits, and DLP also need a classification matrix

A data flow may contain no raw PII in business DB/APIs while logging entire requests.

| Source | Common mistake | Control and evidence |
| --- | --- | --- |
| API exception | `logger.error("request={}", request)`. | Error code/ref, no raw body; canary test. |
| ORM/SQL logs | Logging bind values, whole entities, query rows. | Disabled/restricted masking, synthetic probes. |
| Traces/APM | Email/subject ID as span attributes. | Opaque scoped IDs, no high-cardinality PII. |
| Metrics | Customer phone as metric label. | Low-cardinality category/decision counters only. |
| DLP finding | Attaching full matched phone/token to incident ticket. | Count/category/opaque evidence ref, restricted vault. |
| CI/JUnit | Assertion dumping JSON with contact/token. | Synthetic test data + artifact allowlist. |
| HAR/screenshot | Auth headers/cookies/PII previews. | Sanitization and restricted diagnostic workflow. |
| Security audit | Copying raw records as “evidence”. | Governance metadata, integrity/ACL/retention by evidence type. |

Security telemetry has its **own purpose and retention**, not free license to retain all raw requests. Scanners/AI classifiers authorized to read bounded data also require owners/permissions/retention; `event_ref` values can still be linkable.

### Event proving control without putting raw data into audits

```json
{
  "event_kind": "CLASSIFICATION_POLICY_EVALUATED",
  "event_ref": "class_event_demo_061",
  "matrix_version_ref": "commerce_classification_matrix_v8",
  "asset_ref": "commerce_orders",
  "field_category_ref": "PERSONAL_CONTACT",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "actor_ref": "finance_reporting_service_demo",
  "recipient_ref": "internal_warehouse_demo",
  "action": "EXPORT",
  "expected_decision": "DENY_RAW_CONTACT",
  "observed_result": "BLOCKED_BEFORE_DELIVERY",
  "pep_version_ref": "report_gateway_v12",
  "test_evidence_ref": "synthetic_export_test_demo",
  "raw_record_values_in_event": false
}
```

**A blocked attempt differs from confirmed delivery.** A policy evaluation event cannot prove every other path was blocked; the production gate requires an inventory of PEPs/routes and negative tests across primary paths.

## 24. Retention and legal holds: the classification matrix is an input, not a deletion schedule

Sensitivity **does not solely determine retention period**. Record-type retention and hold authority can apply differently within the same row:

| Field/record | Classification | Possible differing lifecycle | Who decides |
| --- | --- | --- | --- |
| `delivery_phone` | PERSONAL_CONTACT/RESTRICTED. | Per approved fulfillment purpose and contact rule. | Logistics data owner + records/privacy authority. |
| `invoice_ref` | FINANCIAL_RECORD/CONFIDENTIAL. | Per legal/contractual recordkeeping obligation. | Finance/records authority. |
| `support_note` | SUPPORT_FREE_TEXT/RESTRICTED candidate. | Per case lifecycle and incident/legal hold if any. | Support owner + records/legal review. |
| `security_event_ref` | SECURITY_EVIDENCE. | Per incident purpose and evidence retention. | Security/records authority. |
| `backup_snapshot` | Bundle of categories. | Per DR/immutability schedule + restore restrictions. | Source owners, DR custodian, records/hold reviewer. |

**Counterexample:** A script `DELETE FROM orders WHERE delivered=true` may delete invoices that must be kept; conversely, “invoices must be kept” does not grant keeping raw `delivery_phone` forever. The matrix must **link per-field/per-record retention policies** and triggers, **never hardcoding imaginary TTLs** from labels.

### Legal hold differs from permission to serve

A legal/incident hold may require **preserving evidence** without permitting business reuse or raw export. Under a hold, cleanup must check scope/authority/currentness; once the hold expires, disposition reverts to authoritative records policy. Ownerless data never becomes an indefinite hold by default.

## 25. Deletion, restriction, and old restores: non-negotiable tests

In production, **deleting data at the primary** does not guarantee deletion across caches, search, warehouses, vendors, logs, CI, or backups. The classification matrix must connect to **copy lineage** and the **current deletion/restriction ledger**.

### Anti-resurrection scenario

```text
D0: Backup has R.delivery_phone (source version v10).
D1: Approved restriction deletes contact field (ledger v11).
D2: Recovery job restores historical D0 into isolated target.
D3: Rebuild classification/PEP from current approved policies.
D4: Reconcile deletion/restriction ledger v11 before serving.
D5: Validate Finance raw deny, Support masked, Shipping task-bound.
D6: Late Kafka CDC UPSERT v10 cannot overwrite v11 deletion.
```

```mermaid
flowchart TD
    B[("Historical backup / snapshot D0")] --> ISO["Restore in isolated no-serving state"]
    M[("Current approved classification matrix")] --> RECON["Apply classification and field/tenant policies"]
    L[("Current deletion/hold/restriction ledger")] --> RECON
    ISO --> RECON
    RECON --> CHECK{"Current controls/versions and copies reconciled?"}
    CHECK -- "No/unknown" --> STOP["Quarantine; no raw serving"]
    CHECK -- "Yes" --> TEST["Synthetic negative access and resurrection tests"]
    TEST --> DEC{"Tests pass?"}
    DEC -- "No" --> STOP
    DEC -- "Yes" --> SERVE["Permit scoped recovery serving"]
```

**Never use the policy/ledger from the same old snapshot D0 as the sole source of current authority.** If the current ledger is unavailable, keep the target non-serving/restricted per the approved recovery playbook; never default to raw. Immutable backups may still be validly retained, yet **serving after restore** must still respect **current permissions/restrictions**. Deleting immutable chains without hold/DR dependency review is equally wrong.

## 26. Test/CI, synthetic fixtures, and provenance before release

The matrix may be accurate on the production DB while CI inadvertently uploads raw data.

**CI go/no-go requires:**

- New schema field diffs → check whether categories/approved decisions exist.
- Strict input DTO allowlists; unknown hidden fields not mass-assigned.
- Synthetic test data has provenance; self-declared `synthetic=true` is insufficient if hashed production dumps remain linkable.
- Test cases include fake secrets/phone markers to verify absence from unauthorized outputs.
- Untrusted PRs lack production DB/backup decrypt/export credentials.
- CI pipelines do not wildcard-upload `build/**` containing HARs, screenshots, SQL dumps, and raw logs.
- High-privilege publishers/validators live in trusted workflows, preventing PRs from editing scripts to `exit 0` to bypass.
- Docker/OCI layers, image build contexts, test volumes, caches, and remote artifacts are all copies.
- DLP/parser coverage for ZIP/PDF/Office/binaries: unreadable means UNKNOWN, not `clean`.
- Test artifact cleanup has exact targets/versions/retention/holds/current authority and verification.
- Release evidence is metadata-only, containing no full customer rows.

### Release gate pseudo-YAML

```yaml
release_privacy_classification_gate:
  release_ref: commerce_api_release_demo_v17
  matrix_ref: commerce_classification_matrix_v8
  approved_schema_refs:
    - orders_schema_v23
    - revenue_event_contract_v3
  require:
    - all_eligible_sensitive_fields_have_approved_decisions
    - owner_acceptance_and_authority_verified
    - producer_and_export_field_contract_tests
    - unauthorized_role_tenant_recipient_tests
    - actual_pep_version_matches_matrix
    - classification_and_copy_coverage_report
    - retention_hold_deletion_restore_tests
    - telemetry_ci_artifact_no_raw_leakage
  hard_fail:
    - unapproved_new_sensitive_field
    - unauthorized_declassification
    - raw_credential_or_contact_delivered_to_unapproved_recipient
    - missing_current_deletion_ledger_on_restore
    - invalid_owner_approval_for_high_risk_export
  allow_exception_only_if:
    - independently_approved_scope
    - risk_owner_and_compensating_controls
    - expiration_and_retest_plan
```

These YAML keys are **conceptual**, not self-executing. Trusted CI needs **independent behavior and signed/approved inputs**, whose authority cannot be altered by untrusted PRs.

## 27. SaaS, third-party, AI, and derived data: how far does coverage reach?

Sources commonly omitted from the matrix:

1. **Vendor support/ticket tools** holding attachments, screenshots, OCR/extracted text.
2. **Marketing/analytics SDKs** collecting device/user IDs, telemetry, session replay, raw events.
3. **AI prompts/tool traces** carrying raw PII/secrets from source documents.
4. **Vector indexes/embeddings** capable of being linkable/inferable, not automatically anonymous.
5. **Model outputs/evaluation/fine-tuning datasets** and retention/processor contexts.
6. **SaaS subprocessor logs/backups** distinct from primary product data.
7. **Offline CSV/PDF copies** downloaded prior to link revocation.
8. **Cross-region DR copies** with data residency/KMS/recipient restrictions.
9. **Legacy archives/unmanaged shares** labeled under older taxonomies.
10. **Production-to-sandbox copies** generated during debugging/testing/pilots.

### Why classify derived assets?

An embedding or summary may look unreadable compared to the original yet still **re-identify or leak data via nearest-neighbor queries or source/tenant linkage**. Classification should assess source sensitivity, transformations, attacks/utility, and available evidence. **No-training** in an AI vendor contract differs from **no-retention/no-logging**: review separately rather than assuming data vanishes.

### External evidence

- **Direct readback** when permitted: a specific target/copy/version inspected in scope.
- **Contractual attestation:** confirmation per contract scope/period/exclusions, not global per-byte proof.
- **Unobservable/unknown:** provider does not enumerate, offline downloads, hidden processors; keep owner, follow-up, and risk.
- **Effective access test:** proves an unauthorized path is denied, without proving old copies were deleted.
- **Recipient data contract:** approved purpose/fields/region/retention with source owner signoff; a signed contract is insufficient if actual payloads carry excess fields.

## 28. Release decision: distinguishing “has matrix” from “safe enough for production”

Sample decision table:

| Condition | Verdict | Why |
| --- | --- | --- |
| Matrix file exists, missing owner/signoff. | **FAIL/REVIEW**. | Lacks authority, version/effective evidence. |
| Fields classified yet API returns raw phone to Finance. | **BLOCK**. | Data-plane violation; metadata cannot save it. |
| Matrix v8 approved, production PEP at v6. | **PARTIAL/BLOCK** per affected risk. | Deployment drift; requires retesting. |
| 1 parser cannot read encrypted ZIP containing sensitive data. | **UNKNOWN**, usually **BLOCK** if high-risk egress. | Insufficient evidence of “clean”. |
| Low-risk non-sensitive metadata lacks review yet isolated. | **REVIEW/EXCEPTION** per policy. | Not auto-PASS; needs owner/time/controls. |
| Current deletion ledger missing in DR restore. | **BLOCK SERVING**. | Risk of resurrecting restricted data. |
| All in-scope classifications approved, PEP tests pass, known copies reconciled; vendor archive unobservable. | **SCOPE-LIMITED ACCEPTANCE** if authority permits and residual governed. | Do not call globally verified. |
| Unknown new sensitive field sent to external recipient. | **BLOCK**. | Lacks approval/handling contract; suspected exposure review. |
| Tests pass yet release workflow lets PR edit validator. | **FAIL TRUST BOUNDARY**. | Green tests are not independent. |
| Owner active yet purpose unapproved. | **FAIL new processing**. | Ownership does not replace necessity. |

**Go/no-go need not have one universal percentage threshold.** Blocking conditions by category/recipient/action/impact must be approved by policy/risk authority; 99.9% coverage can still fail if the 0.1% exposes live credentials publicly. Conversely, an unservable UNKNOWN copy can be accepted as a governed residual with owner/time/compensating controls under a valid decision, yet **UNKNOWN must never be turned into PASS**.

## 29. Phased go-live: shadow, canary, rollout, and rollback

When rolling out a classification matrix initially or upgrading taxonomy v7→v8, avoid **flipping all decisions simultaneously** if APIs/consumers still rely on old labels.

### Phase 0 — Pre-deployment preparation

- Approve **taxonomy semantics, field category matrix, source owners, and purpose-to-field mappings**.
- Define release scope: services, assets, schemas, tenants, regions, PEPs, recipients, backup/restore paths.
- Baseline current IAM/DB grants, data-plane output contracts, DLP/retention outcomes, and coverage.
- Choose hard blockers (external raw credentials, unapproved downgrades, missing ledger on restore...) with authority.
- Design stop conditions, rollback rules, continuity/degraded behavior, and owner responsibilities.
- Create synthetic role/tenant/copy fixtures so tests never touch raw customer data.

### Phase 1 — Shadow evaluation

- Run new mapping/classification policy **to compare decisions** without opening new permissions yet.
- Measure new fields/unknowns/collisions, hard deny obligations, and producer/consumer impact.
- Never surface full source rows on dashboards upon label conflicts; use opaque refs.
- If sensitive data is downgraded, require independent decision/approval.
- If scanners/parsers miss a source, increase visibility/triage rather than faking clean.

### Phase 2 — Canary PEP enforcement on limited scope

- Deploy to an authorized subset by tenant/asset/route without dropping current restrictions.
- Test wrong personas, raw vs masked, cross-tenant access, export bytes, and retention.
- Test monitoring, DLP, signed links, Kafka retries, and stale caches.
- Verify actual matrix version/PEP version and owner approval routing.
- Halt rollout upon unauthorized delivery or deletion resurrection; preserve evidence in scope.

### Phase 3 — Controlled rollout

- Expand cohorts by risk/coverage and downstream consumer readiness.
- Reconcile per-target copies (warehouse/search/cache/vendor/DR), lag, and states.
- Monitor non-observable regions, alerts with owners, and retry limits.
- Never mark `verified=true` immediately upon job ACK receiving the mapping; behavioral tests must finish.
- Maintain rollback/incident communication and the residual risk log.

### Phase 4 — Retire legacy semantics

- Remove old labels/adapters only after inspecting old topics, backups, and schema consumers.
- Keep historical taxonomy/version references when needed to explain old data; never hoard raw samples indefinitely.
- Remove dead compatibility fallbacks that could open permissions or silently downgrade.
- Revalidate after deployments, config drift, org changes, and new vendors.
- Hand off classification drift, asset discovery, and periodic approval reviews to owners.

## 30. Schema changes and classification drift: the matrix must live with the product

Common triggers rendering a matrix stale:

1. API/DB adds `customer_note`, `device_location`, nested JSON paths, or attachments.
2. Schema renames/moves fields; mapping points to old path so controls miss.
3. Ingestion SDK changes, auto-emitting extra identifiers/session replay.
4. Kafka producer switches from narrow DTO to full ORM entity or broad CDC topics.
5. New consumer/partner requests raw fields without approved purpose/recipient.
6. DB role/column grants change, inherited grants open bypasses.
7. Search/vector index ingests new field or RAG retriever alters authorization strategy.
8. DLP/ML classifier model version changes, shifting FP/FN and coverage.
9. New retention/hold/deletion authority without updating label-based cleanup.
10. Cross-region/cross-account DR migration creates new copies and KMS grants.
11. Company merger: legacy label `PRIVATE` means something different from target `INTERNAL`.
12. Data owner/steward offboards or delegation expires.
13. Vendor updates subprocessors, log retention, data residency.
14. CI/test pilot adds production-derived fixtures or auto-uploads artifacts.
15. Public document content is edited or gains a hidden sensitive attachment.

### Change gate workflow

```mermaid
flowchart TD
    C["Schema/purpose/recipient/config change"] --> DIFF["Diff affected fields, categories and data flows"]
    DIFF --> CHECK{"Approved classification + owner + version exist?"}
    CHECK -- "No" --> REVIEW["Owner/steward/privacy/security review"]
    REVIEW --> MATRIX["Versioned matrix and data contract update"]
    CHECK -- "Yes" --> MATRIX
    MATRIX --> POLICY["Update PEP/retention/copy obligations"]
    POLICY --> TEST["Synthetic functional, negative access and lifecycle tests"]
    TEST --> PASS{"Effective policy and coverage acceptable?"}
    PASS -- "No" --> BLOCK["Block rollout / signed scoped exception if permitted"]
    PASS -- "Yes" --> DEP["Canary deploy / actual PEP version readback"]
    DEP --> MON["Monitor drift, copies, and owner review triggers"]
```

**“Backward-compatible schema” does not mean “forward-compatible privacy”.** A new field that does not break API clients can still cause the server to emit extra PII to consumers with read access.

## 31. Metrics, SLIs, and coverage denominators

Recommended separated indicators:

| KPI/SLI | Reasonable numerator / denominator | Misconception to avoid |
| --- | --- | --- |
| **Declared field classification** | Fields with approved decisions / discovered eligible fields. | Measuring only fields already in the matrix. |
| **High-risk field review age** | Count/age of Restricted/UNKNOWN fields awaiting review per approved SLA. | “Pending approval” = compliant. |
| **Owner authority coverage** | Decisions with active accepted owner / in-scope decisions. | `owner_ref!=NULL` is enough. |
| **Purpose mapping coverage** | Approved purpose-to-field decisions / flows with requirements. | Labeled category means every purpose is valid. |
| **Release schema gate coverage** | Releases/schema diffs passing trusted gate / eligible changes. | PR self-editing validator counts as passing. |
| **PEP deployment parity** | PEPs running right active policy/matrix version / required PEPs. | YAML merged means deployment done. |
| **Effective negative-test coverage** | Tested actor/tenant/field/recipient paths / required paths. | Testing only admin happy paths. |
| **Known copy reconciliation** | Copies verified in scope / known eligible target copies. | Primary mapped = all copies. |
| **Copy/region observability** | Discoverable and monitored targets / expected source-to-copy scope. | Unknown vendor backups dropped from denominator. |
| **Unknown document parser rate** | Unsupported/encrypted formats / eligible scanned formats/assets. | No match => no sensitive data. |
| **DLP/masking regression** | Unauthorized output canaries blocked on tested routes. | Deny counter proves no actual delivery. |
| **Retention/deletion compatibility** | Required record/hold/restore tests passed / applicable lifecycle paths. | Sensitivity level determines TTL. |
| **Exception health** | Valid scoped/time-bound/independently approved exceptions. | Risk exception = actual PASS. |
| **Time to classification after discovery** | Duration discovery→approved field decision, stratified by risk. | Counting rows updated lacking evidence. |
| **Audit data minimization** | Evidence events without raw values / parser-covered audited events. | Ticket containing raw PII to “prove” it. |
| **Drift detection latency** | Time schema/permission mismatch→finding→effective fix. | Ticket closed = code deployed. |
| **Vendor data copies** | Reviewed copy purposes/retentions/recipients / eligible external flows. | DPA signed so all raw fields are permitted. |

### A single number is always bounded

If 120/120 known fields are approved yet 8 Kafka paths are undiscovered, 100% **applies only to the 120 known fields**. Reports must state **eligible population, discovery limitations, exclusions, unknowns, and sampling criteria**. Never reward turning off scanners to achieve zero findings.

### Metadata telemetry, never raw identifiers

```text
classification_coverage_state_total{
  asset_class="db|events|docs|backup|vendor",
  state="approved|review|partial|unknown"
}

classification_pep_version_drift_total{
  pep_kind="api|database|broker|export|restore",
  risk_band="high|review"
}

classification_negative_test_total{
  control_kind="field|tenant|recipient|retention|restore",
  outcome="pass|fail|not_run"
}
```

Illustrative example only. Never put user emails, phones, subject IDs, PII-bearing object keys, or raw free-form labels into metric dimensions; avoid high cardinality and privacy leaks.

## 32. Audit package proving checklist completion

A reviewer should be able to trace from **release ref → approved matrix version → affected assets → owner/field decisions → applied PEP versions → tests/evidence → residuals**.

### Reference evidence package

| Component | Must contain | Must not contain |
| --- | --- | --- |
| **Scope manifest** | Release, assets/fields/schema/tenants/regions/recipients. | Raw customer row dumps. |
| **Taxonomy approval** | Level/category definitions/version/effective window. | Client-supplied labels treated as authority. |
| **Owner and decision ledger** | Accepted owner assignments/approvals/versions/rationale. | Unrestricted user personal details. |
| **Purpose link** | Approved use case/field necessity/recipient/time scope. | Blanket `internal use` lacking explanation. |
| **Policy implementation** | Config hashes/PEP versions/control mappings/rollout. | “Git merge succeeded” as sole evidence. |
| **Negative test records** | Synthetic personas, expected/observed outcomes, route/copy scope. | Raw production payloads as proof. |
| **Lifecycle evidence** | Retention/hold/deletion ledger references, restore tests, copy states. | “Deleted everywhere” when vendor copies unknown. |
| **Coverage report** | Discovered/observable/unobservable counts, parser gaps, missing assets. | 100% with unclear denominator. |
| **Exception/risk register** | Authority/scope/expiry/compensating controls/owner. | Blanket override lacking review dates. |
| **Release decision** | GO / BLOCK / CONDITIONAL with exact verified scope. | PASS system-wide after testing one API. |

### Distinguishing evidence strength

- **Direct technical readback:** target state/version/permissions observed in scope.
- **Effective behavioral test:** unauthorized requests/recipients get no data; field absence verified in outputs.
- **Registry/policy record:** effective governance decision, does not yet prove the data plane.
- **Vendor contractual attestation:** statement within contract scope, exclusions, period; not omnipotent.
- **Partial/unobservable:** gap with owner/risk/action, cannot mark VERIFIED.

**Auditors do not always need to decrypt full backups**: metadata and synthetic DR restore tests are often sufficient for certain controls, with separate restricted sampling if truly needed. Audit evidence itself needs classification, access, integrity, retention, and minimization.

## 33. Managing exceptions and release risk acceptance

An unreviewed HIGH-RISK field or an undeployed PEP can block release. If policy allows **controlled exceptions**, record at minimum:

| Field | Meaning |
| --- | --- |
| `exception_ref`, `policy_clause_ref` | Which rule is unmet. |
| `affected_release/asset/field/tenant/region` | Exact scope. |
| `actor/action/recipient/purpose` | Action and flow bearing the risk. |
| `risk_rationale/necessity` | Why it cannot be fixed immediately, alternatives evaluated. |
| `compensating_controls` | Restrict raw export, no-serving, manual review, extra monitoring. |
| `approver_authority_ref` | Independent appropriate risk owner. |
| `valid_from/expires_at` | Time boundary. |
| `monitoring/rollback` | Violation trigger, owner, stop conditions. |
| `remediation_ref` | Milestones, actual tests/evidence upon fix. |
| `residual_targets` | Unobserved copies/PEPs, grade, and follow-up. |

### Exception boundaries

- **Never retroactively legitimize** a raw data leak prior to approval.
- **Never automatically permit deleting holds/evidence** without records/legal authority.
- **Never mark VERIFIED** due to risk acceptance: record `EXCEPTION_ACCEPTED_IN_SCOPE` alongside `PARTIAL/UNKNOWN`.
- Never grant permanent broad `debug_all=true` or raw DBA roles just because the matrix is incomplete.
- A high-risk field with public live credentials may require **incident containment** rather than a release exception.
- Approved business continuity for an **existing routine operation** differs from opening a **new raw export**.

## 34. Runbook when checklist FAILS or classification drift is detected

### Phase A — Triage

1. Record `finding_ref`, affected release/asset/field/schema, matrix/policy/PEP versions, and category.
2. Verify the label's **source of truth**, owner mandate/approval, and taxonomy effective window.
3. Classify the failure: missing field, unknown category, wrong label, unapproved downgrade, mapping conflict, incomplete copy inventory, PEP drift, actual exposure, stale lifecycle.
4. Check **actual data delivery** and effective permissions; blocked attempts differ from confirmed exposures.
5. Assess impact/priority by field sensitivity, recipients, external links, credentials, tenant/cross-region, and recovery.
6. If public raw leak or live secret, trigger incident containment per authorized runbook; do not wait for a taxonomy review meeting.
7. Check current holds/restrictions before destructive actions; never automatically purge raw backups or invoices.
8. Restrict high-risk egress or stop cohorts per approved controls; preserve legitimate continuity where possible.

### Phase B — Root cause and remediation

9. Build source-to-copy lineage: DB/API/CDC/Kafka→warehouse/cache/search/logs/CI/vendor/backup.
10. Inspect schema diffs/nested paths, parser coverage, and data source provenance.
11. Data owner/steward alongside security/privacy/records review needed categories/sensitivities/purposes/retentions.
12. Create a **new immutable decision/version**, never silently mutating history.
13. Update PEPs/serializers/schemas/contracts, IAM grants, retention/deletion, recipient controls.
14. For unnecessary fields, consider dropping/restricting/aggregating at the producer and reconciling downstream copies.
15. Never use `classification=RESTRICTED` to justify out-of-purpose raw transfers.
16. Reconcile the current deletion ledger at restore/replay to avoid resurrecting deleted data.
17. Create or update residual owners for vendor/offline/unobservable target copies.

### Phase C — Verify and re-decide release

18. Run synthetic negative tests for role/tenant/field/export/CI/restore.
19. Inspect actual JSON/CSV/broker bytes and target readbacks, not just YAML configs.
20. Verify running PEPs match matrix/policy versions, testing post-deploy.
21. Record metadata-only evidence, scope, and remaining unknown/partial cases.
22. Issue `GO/BLOCK/CONDITIONAL` with a risk owner; never claim 100% complete if high-risk unknowns remain.
23. Configure re-review triggers for schema/vendor/owner/retention changes to prevent drift recurrence.

### Never auto-purge because a scanner sees “PII-like”

A regex match may be a false positive on a synthetic marker; auto-deleting backups, invoices, or held evidence can cause harm. Detection should **block unapproved egress/quarantine** per rules; destructive disposition must pass through current retention/hold/source authority and per-target verification.

## 35. Test matrix assignable to QA and reviewers

| Test ID | PEP/decision | Synthetic test | Expected |
| --- | --- | --- | --- |
| P01 | Schema inventory | Create undeclared new field `delivery_phone_2`. | Release gate flags missing classification. |
| P02 | Taxonomy version | Matrix uses RETIRED taxonomy. | Review/reject policy mismatch. |
| P03 | Owner authority | Approval by inactive data owner. | Fail current authority. |
| P04 | Multiple labels | Table Internal, field Restricted. | Strict field handling preserved. |
| P05 | Purpose-to-field | Finance requests raw phone. | Deny; necessary report projection only. |
| P06 | Tenant row | Support A queries B. | Effective deny/empty; no raw leak. |
| P07 | API masking | Support UI masked, JSON raw. | Negative test must fail. |
| P08 | Broker producer | Full `OrderEntity` message sent to BI. | Fail schema/field contract. |
| P09 | Object export | CSV hides Restricted field. | Final artifact test fails. |
| P10 | DLP parser | Encrypted/unsupported ZIP. | UNKNOWN coverage, not “clean”. |
| P11 | Log | Token/contact in exception log. | Canary fails, no raw output. |
| P12 | CI | Untrusted PR accesses production snapshot. | IAM/network denies. |
| P13 | Retention | Contact expired, invoice held. | Proper per-field disposition, no blanket delete. |
| P14 | Restore | D0 contact v10 after deletion v11. | Apply current ledger before serving. |
| P15 | Policy deployment | PEP v6, matrix v8. | Drift/partial or block by risk. |
| P16 | Vendor recipient | Unapproved SaaS export. | Deny before payload delivered. |
| P17 | Derived index | Deleted support notes in vector retrieval. | No stale unauthorized results. |
| P18 | Copy inventory | Region B unknown. | Coverage gap and owner, not 100%. |
| P19 | Exception | Expired waiver used to pass CI. | Fail, require current approval. |
| P20 | Legacy map | Label `PRIVATE` ambiguous by source. | Context-specific review; no auto Public. |
| P21 | ACL | Object tagged Restricted, public read still active. | Effective access violation. |
| P22 | Audit | Finding contains full fake PII payload. | Evidence minimization test fails. |
| P23 | Owner routing | New field created, no reviewer receives alert. | Governance workflow failure. |
| P24 | Canary rollback | Old API re-enables full entity response. | Current policy gate blocks raw. |
| P25 | Zero findings | Scanner off for one region. | Health/coverage monitor flags UNKNOWN. |

### Test results must be recorded by scope

```text
test_ref, release_ref, matrix_version_ref, schema_version_ref
asset_ref, field_category_ref, actor_role_ref, purpose_ref
tenant_scope_ref, recipient_ref, route_or_copy_ref
expected_decision, observed_output_or_denial, pep_version_ref
fixture_provenance_ref, scanner_coverage_ref, evidence_ref
(no raw customer PII or live secrets in routine test logs)
```

A `PASS` of integration tests in a synthetic environment does not prove **production config** is right. The release gate must check deployment/versions and use trusted production-safe evidence/limited probes where appropriate.

## 36. Negative tests: ways “has matrix” still fails in production

The test suite below must run with **synthetic data, nonworking fake tokens, and isolated test tenants**. The goal is verifying **accurate classification, protection obligations, effective behavior, and coverage limitations**, never sending real customer data just to see if detectors fire.

| Scenario | Fault injection | Mandatory outcome |
| --- | --- | --- |
| **Matrix file only** | YAML exists yet PEP does not load it. | FAIL deployment/readback gate. |
| **Draft treated as approved** | Matrix `state=DRAFT` used in release. | Reject version/approval. |
| **Stale taxonomy** | Field uses level removed in v5. | Schema validation fail/review. |
| **Missing owner** | Restricted field has `owner_ref=null`. | No high-risk new processing approval. |
| **Stale owner** | Offboarded reviewer still signs decision. | Reject current authority. |
| **Self-approval** | Developer downgrades level and self-approves. | SoD violation, block. |
| **Unscoped approval** | Single-tenant approval applied domain-wide. | Scope validation fail. |
| **Missing schema version** | Field path matches yet type/meaning changed. | Unknown version/review. |
| **Unknown new field** | Producer adds `customer_note`. | No silent PUBLIC/INTERNAL default. |
| **Nested field ignored** | `metadata.contact.phone` uncataloged. | Coverage gap and schema gate failure. |
| **Renamed alias** | `phone_v2` bypasses old masking rule. | New path classification/policy review. |
| **Container-level overwrite** | `orders=INTERNAL` downgrades Restricted phone. | Preserve field-level protection. |
| **Mixed document** | Public PDF with Restricted appendix. | Bundle floor/review; no public full file. |
| **Office hidden sheet** | XLSX hidden sheet holds synthetic phone. | Final artifact coverage/test fail. |
| **PDF metadata** | Author metadata holds synthetic contact. | Output scanner/metadata controls. |
| **Unsupported ZIP** | Encrypted archive unreadable by parser. | UNKNOWN, not clean. |
| **DLP regex miss** | Variant phone-like marker misses match. | FP/FN evaluation, no false assurance. |
| **DLP false positive** | Fake test secret treated as live breach. | Contextual review, narrow suppression. |
| **ML label confidence** | Model `safe=0.6` downgrades RESTRICTED. | No automatic downgrade. |
| **Client label spoof** | HTTP header `classification=PUBLIC`. | Ignore as authority, trusted policy lookup. |
| **Vendor tag spoof** | Imported file claims INTERNAL. | Provenance/trust review. |
| **Legacy alias collision** | `PRIVATE` has two meanings per source. | Context/version resolution, conflict review. |
| **Unknown level as public** | Null/unknown enum maps zero=PUBLIC. | Restrict/review fallback. |
| **Category lost** | Financial record maps only CONFIDENTIAL, no subtype. | Retention/purpose category check fails. |
| **Hold lost** | `KEEP` tag treated as sensitivity. | Records/hold authority review. |
| **Purpose unapproved** | Contact used for new marketing analytics. | Necessity/recipient deny despite level. |
| **Full ORM response** | `OrderEntity` auto-serializes all fields. | Actual JSON output fails. |
| **UI-only masking** | UI masked phone yet network JSON raw. | PEP test fails on bytes. |
| **RLS-only reliance** | Finance row allowed, phone column visible. | Field/column denial test fails. |
| **Inherited grants** | Service account can SELECT all columns. | Effective privileged path fails. |
| **Cross-tenant access** | Support tenant A reads B report. | Deny/zero data in unauthorized context. |
| **KMS broad decrypt** | CI role decrypts DR Restricted backup. | Deny effective permission. |
| **Policy version lag** | Matrix v8, API config v6. | Drift finding and no false release PASS. |
| **Rollback full entity** | Old app restored after hotfix. | Current field policy blocks raw. |
| **Consumer new field** | Kafka event adds phone to revenue topic. | Producer schema gate denies. |
| **DLQ raw payload** | Error handler dumps event body. | No raw logs/artifacts. |
| **Old CDC replay** | v10 UPSERT after v11 delete. | Current ledger version guard wins. |
| **Warehouse raw landing** | BI stores full contacts for sales totals. | Necessity/field review and restrict copy. |
| **Cache refill old data** | Redis reloads phone after deletion. | Restriction-aware invalidation/refill. |
| **Search stale index** | Removed ticket remains searchable. | Effective no-stale-result test. |
| **Embedding unclassified** | Vector deemed Public by format. | Source lineage/reidentification review. |
| **AI prompt copy** | Full customer profile sent to model for intent label. | Input minimization/contract gate. |
| **Vendor no-training claim** | Vendor retains prompts in logs. | Separate retention/processor review. |
| **Third-party extra field** | Partner API sends unexpected contact. | Final egress payload block. |
| **Recipient change** | Approved internal report emailed externally. | Recipient-specific approval denied. |
| **Public object ACL** | Tagged Restricted yet anonymous link works. | Effective access test fails. |
| **Link expiry equals erase** | Partner downloaded file before expiry. | Offline residual tracked. |
| **Export hidden worksheet** | XLSX shows only totals, hidden raw sheet. | Binary/Office parser test fails. |
| **CSV unsafe content** | Free-text formula-like input included. | Safe export encoding and data minimization review. |
| **Raw log body** | Exception handler logs whole request. | Synthetic canary monitor flags. |
| **PII metric label** | Email used as Prometheus dimension. | Instrumentation gate rejects. |
| **DLP raw finding** | Full match line in SIEM ticket. | Audit evidence minimization violation. |
| **Prod-derived CI data** | Production dump with hashed email called synthetic. | Provenance/linkability review. |
| **Untrusted PR backup access** | Fork PR tries reading production DB copy. | IAM/network deny. |
| **PR validator bypass** | PR alters `check.sh` to `exit 0`. | Trusted CI gate independent. |
| **CI wildcard upload** | `build/**` leaks HAR/JUnit/SQL dump. | Artifact allowlist/final-byte scan. |
| **OCI secret layer** | RUN removes copied token after layer build. | Image layer scanning/deny. |
| **Retention from level** | All RESTRICTED fields kept forever. | Require record-type retention authority. |
| **Invoice deleted with phone** | Row purge when shipping contact due. | Preserve invoice; scoped delete. |
| **Phone retained with invoice** | Invoice legal hold retains whole raw profile. | Field-level restriction/hold scope. |
| **Hold as general read** | Held evidence appears in BI export. | Preserve != serve; deny. |
| **Deletion ACK overtrusted** | API `202 Accepted` interpreted as global delete. | REQUESTED, verify each target. |
| **Versioned object residual** | Delete marker hides older readable version. | Per-version disposition/retention review. |
| **Restore resurrection** | D0 raw contact served after D1 delete. | No-serving until current ledger reconciled. |
| **Old IAM on restore** | Restored role grants raw SELECT. | Current IAM and role tests. |
| **Region B copy missing** | Cross-region backup missing from data map. | UNKNOWN with owner, not full coverage. |
| **Vendor backup unobservable** | Provider says “all handled” without scope. | Evidence grade and residual gap. |
| **Sensor down** | No DLP findings during outage. | Heartbeat/coverage UNKNOWN alert. |
| **Wrong denominator** | Only matrix rows counted, ignoring uncovered paths. | Separate inventory/flow/PEP denominators. |
| **Zero tests run** | Matrix approved, production PEP untested. | NOT_VERIFIED, release gate failure. |
| **One admin test** | Superuser accesses rows, no deny personas. | Inadequate effective test coverage. |
| **Exception expired** | Waiver v2 still bypasses field gate. | Reject and revoke effective access. |
| **Retrospective exception** | Waiver post-raw leak turns event PASS. | Historical violation retained. |
| **Ownerless target copy** | New vendor export lacks lifecycle owner. | Register gap/restrict new transfer. |
| **No copy provenance** | “Anonymized” dataset came from raw prod. | Classification/provenance review. |
| **Untrusted webhook purpose** | Caller header `purpose=SECURITY` grants raw. | Trusted context required. |
| **Deferred ingestion** | Old queue starts delivering post-cutover. | Matrix/schema/ledger re-evaluation. |
| **Cross-region residence** | Data copy sent outside approved region. | Geo/contract gate and risk review. |
| **False QA closure** | Ticket closed when YAML merged. | PEP version/output/readback required. |
| **No release signoff** | 100% rows classified yet approval refs missing. | DOCUMENTED != APPROVED. |
| **Audit raw export** | Reviewer uploads full customer CSV as evidence. | Restricted handling/metadata-only report. |

### Core testing invariants

```text
A. No approved field classification may be inferred from a client claim alone.
B. Unknown/conflicting classification never silently becomes PUBLIC.
C. Classification category, sensitivity, purpose and retention are distinct.
D. Every new sensitive field requires owner/version/decision before egress.
E. Field + record/tenant + action + recipient + purpose scopes matter.
F. A label on an asset does not enforce API/DB/KMS/export behavior by itself.
G. Output bytes, not only source DTO/config, must meet the data contract.
H. Copies, backups, derived data, CI artifacts and vendor paths remain in scope.
I. Current legal hold/deletion restrictions survive replay and restore.
J. A provider ACK is not global erasure evidence.
K. A blocked attempt is not confirmed external exposure.
L. Unknown parser/sensor/region coverage is not compliance.
M. Release exceptions are scoped, approved, temporary and independently checked.
N. Go/no-go reports must state exactly what was and was not verified.
```

## 37. Case study: classification matrix approved yet release remains unsafe

**Hypothetical context:** A multi-tenant e-commerce company is preparing to release **commerce API v17**. Governance receives `commerce_classification_matrix_v8.yml` with 120 labeled fields. PM reports “classification matrix established, all 120 rows approved” and asks to open the production gate immediately. Involved systems: Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, warehouse, cloud object storage, backup/DR region B, SaaS helpdesk, and AI summarizer.

### Concrete evidence requiring inspection

1. Taxonomy v5 defines `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` and a set of data categories.
2. `orders.delivery_phone` is classified `PERSONAL_CONTACT/RESTRICTED`, approved by Logistics owner.
3. `orders.invoice_ref` is `FINANCIAL_RECORD/CONFIDENTIAL`, with a separate records-owner schedule.
4. `support.note` is marked `RESTRICTED_CANDIDATE` yet lacks complete content parser coverage.
5. 8 new fields from SDK, webhooks, and nested JSON have not been added to the 120 rows.
6. Matrix v8 is approved, yet the production report endpoint runs policy v6.
7. Endpoint `GET /reports/orders` runs `SELECT *` and serializes `OrderEntity`, including raw phone.
8. Finance service account holds inherited SELECT across all of `orders`, even though the report only needs amount/currency/period.
9. Support UI masks the phone while the response JSON still carries raw phone; browser extensions can read it.
10. Kafka `OrderUpdated` still emits full contact and support notes to the BI consumer.
11. Warehouse region A ingests raw payloads and keeps phone to calculate revenue without necessity approval.
12. Warehouse replica in region B was created via managed replication; catalog only covers region A.
13. Redis stores full customer profiles; OpenSearch index contains raw phones and ticket notes.
14. SaaS helpdesk receives attachments/OCR/AI summaries, yet the matrix covers only the source Support DB.
15. AI embeddings of support notes were called `INTERNAL`, without derived classification review.
16. Production DLP monitor only scans plaintext CSVs, failing to inspect encrypted ZIPs/PDF embedded metadata.
17. CI uses fixtures from a production dump with hashed emails, tagged `synthetic=true` without provenance review.
18. CI uploads `build/**`, including HARs/screenshots containing synthetic PII markers and an SQL dump.
19. Object export link for an analytics partner expired, yet the partner holds offline historical downloads.
20. `http_access_log` began logging request bodies after an observability SDK upgrade.
21. Retention job applies one shared TTL across all of `orders`, risking deleting invoices alongside contacts.
22. One invoice is under a legal hold case; the matrix carries labels without referencing current hold state.
23. At D0 DR backup still holds phone version 10; D1 had approved deletion version 11.
24. At D2 restoring D0 into region B ran, and a test API returned phone v10 before applying the ledger.
25. Vendor OCR subprocessor backups provide no API to enumerate copies.
26. The CI policy gate workflow lives inside the repo PR, allowing developers to edit the validator.
27. A developer requests an exception `allow_all_sensitive_export=true` to hit launch, with no expiry.
28. DLP dashboard shows 0 incidents while the region B collector stopped sending heartbeats.
29. An aggregate report shows 120/120 approved, lacking denominators for new fields and copies.
30. The governance board wants a verdict and remediation plan without breaking invoice/DR availability.

### Data-flow control matrix

```mermaid
flowchart TD
    REG[("Classification matrix v8, approved owner decisions")] --> PEP["Purpose/field/tenant/recipient enforcement"]
    API["Spring API v17"] --> PG[("PostgreSQL orders")]
    PG --> EVT[("Kafka events / DLQ")]
    PG --> CACH[("Redis / Search")]
    EVT --> WH[("Raw Warehouse A/B")]
    API --> EXPORT[("CSV/PDF/object exports")]
    API --> SUP[("Helpdesk / OCR / AI")]
    PG --> DR[("DR Backup D0 region B")]
    PEP --> API
    PEP --> PG
    PEP --> EVT
    PEP --> EXPORT
    PEP --> WH
    PEP --> SUP
    DR --> REST["Restore with current ledger v11"]
    REST --> PEP
    REG --> VALID["Matrix approval and version gate"]
    VALID --> QA["Negative tests + actual output bytes"]
    QA --> DEC{"GO / BLOCK / SCOPE-LIMITED?"}
    WH --> DEC
    SUP --> DEC
    REST --> DEC
```

### Learner analysis tasks

1. Define clear **release scope**: routes, fields, event schemas, tenants, regions, recipients, copy destinations.
2. Distinguish **taxonomy approval**, **120 row approvals**, **PEP deployment verification**, and **actual compliance**.
3. Calculate coverage properly with **8 new fields** outside the denominator and uninventoried region/vendor copies.
4. Build a **field-level classification matrix** for phone, invoice, note, credential, log, export, and embedding.
5. Check owner/independent approval authority for rows with downgrades or unknown content.
6. Explain why Finance `SELECT *` violates need-to-know despite having CONFIDENTIAL access.
7. Design a DTO/report projection containing only amount/currency/period and order ref if truly needed.
8. Design a negative test catching Support UI masked while raw phone sits in the network response.
9. Propose Kafka event `RevenueRecorded` replacing full `OrderUpdated` for the BI consumer.
10. Classify raw warehouse copies A/B and determine per-target minimization/retention.
11. Inspect Redis/Search/AI-derived data for current deletion propagation and tenant ACLs.
12. Propose a parser/coverage strategy for PDF/XLSX/encrypted ZIP/attachments.
13. Verify why `synthetic=true` alone does not prove test fixtures lack prod-derived PII.
14. Design an independent CI gate preventing untrusted PRs from editing the privacy validator/publisher.
15. Identify region B DLP collector outage as **coverage UNKNOWN**, not “no incidents”.
16. Explain phone vs invoice retention and the impact of active legal holds.
17. Design a D0/D1/D2 restore gate enforcing current ledger v11 and no-serving prior to reconciliation.
18. Identify what evidence limits apply to signed-link revocation and vendor certificates.
19. Propose KPIs separating assets/flows/PEPs/copies, rather than just 120 rows.
20. Identify hard blockers and residuals reviewable/acceptable under policy.
21. Assemble an evidence bundle with release ref, matrix version, PEP versions, tests, and owners.
22. Write a `GO/BLOCK/CONDITIONAL` report with exact scope and concrete actions.

### Initial verdict

**BLOCK RELEASE / BLOCK HIGH-RISK ROUTES** in this context because **raw phone reaches Finance/BI via API/events**, **policy version lags**, **restore risks resurrecting deleted fields**, and the **trusted CI release gate is unsecured**. Having 120 approved rows cannot compensate for confirmed data-plane bypasses. Unobserved items (vendors/regions/parsers) must be marked PARTIAL/UNKNOWN with owners/risk reviews; they cannot be ignored automatically.

Do not recommend “wipe the entire warehouse/backups” or “halt all transactions forever”. Plans can block **high-risk exports** and refactor/roll back controlled routes while preserving **legitimate fulfillment, invoice record obligations, and DR recovery** under current authorized policy.

## 38. Case study solution guide and remediation plan

| Issue | Adjustment | PASS evidence within scope |
| --- | --- | --- |
| 8 new fields missing | Schema inventory + owner/category/decision version and new-field gate. | Coverage denominator updated, all high-risk new paths approved/reviewed. |
| PEP v6 vs matrix v8 | Deploy/pin matrix–PEP compatibility, test canary. | Actual PEP version and negative outputs verified. |
| Finance sees raw phone | SQL/DTO projection, revoke broad grants, necessity decision. | Finance unauthorized raw denied in DB/API/CSV. |
| Support masked only in UI | Source-side masked response, assigned cases. | Raw synthetic phone absent from network bytes. |
| Kafka full events | Recipient-specific minimal event schema, DLQ retention. | Actual broker message to BI lacks raw contact. |
| Warehouse raw A/B | Classification/copied data catalog, apply minimization & permissions. | Per-region target state and no unauthorized BI read. |
| Redis/Search | Minimal index/cache fields, current restriction replay fence. | Deletion v11 no longer searchable/refillable. |
| AI summaries/index | Source classification and derived/reidentification review. | Tenant/purpose/retention/recipient approval and tests. |
| CI prod-derived fixture | Synthetic-first, provenance verification, isolated exceptions. | No production raw data in shared CI/artifacts. |
| CI validator bypass | Trusted workflow beyond PR edit authority. | Bypass negative test cannot alter release verdict. |
| Log request body | Strip raw payload, metadata-only errors/traces. | Synthetic canary absent in logs/SIEM. |
| Encrypted ZIP parser gap | Quarantine/high-risk egress restriction, coverage work. | Parser support or independently approved residual. |
| Invoice legal hold | Record-type retention/hold separate from contact. | Invoice preserved, contact restrictions respected. |
| D0 restore resurrects v10 | Apply current ledger v11 before serve; no stale replay. | Synthetic restore/no-serving and authorized field tests. |
| External offline copies | Track recipient/version/contractual evidence/unknowns. | Scope-limited copies verified, residual owner. |
| Region B sensor outage | Heartbeats/coverage inventory. | Region monitored or UNKNOWN visible in release report. |
| Exception without expiry | Reject blanket waiver; scoped independent risk acceptance. | Current approval, expiry, restricted action, and retest. |
| Single KPI “120/120” | Replace with field/flow/PEP/copy/unknown ratios. | Accurate denominator, evidence, and owner for exclusions. |

### Phased plan

**Phase 0 — Containment and evidence:** Block unapproved raw contact paths; if confirmed external delivery occurred, handle as an incident per authority. Preserve current invoices/holds and DR recovery; do not blanket-purge.

**Phase 1 — Matrix completeness:** Data inventory adds the 8 fields, SDKs, vendors, PDF/OCR, derived AI, Kafka/DLQs, warehouse B, CI artifacts, and backup restores. Owners/stewards review categories and lower-data alternatives; record versions/approvals.

**Phase 2 — Enforcement:** Fix API/DB projections, event schemas, masking, IAM/KMS/recipient contracts. Ensure PEP classifiers/labels match current versions and never fail-open raw.

**Phase 3 — Lifecycle:** Separate contact vs invoice retention, legal holds, current restriction ledger, D0 restore, stale Kafka replays. Reconcile copies per exact targets/versions.

**Phase 4 — CI, telemetry, and coverage:** Trusted CI gate, synthetic tests, log redaction, artifact allowlists, scanner/parser support, region B heartbeats, and vendor contract evidence.

**Phase 5 — Verify & release:** Re-test behavior on final bytes, signer scope, matrix/PEP parity; explicitly report `GO/BLOCK/CONDITIONAL`, what remains UNVERIFIED, owners/expiry/remediation, and post-rollout monitoring.

### Illustrative release report

```json
{
  "release_ref": "commerce_api_v17_demo",
  "matrix_ref": "commerce_classification_matrix_v8",
  "decision": "BLOCK",
  "governance_status": {
    "matrix_owner_approved": true,
    "declared_field_coverage": "PARTIAL_NEW_FIELDS_UNREVIEWED",
    "purpose_to_field_alignment": "PARTIAL"
  },
  "effective_controls": {
    "finance_raw_contact_denial": "FAIL",
    "support_network_masking": "FAIL",
    "broker_revenue_event_minimization": "FAIL",
    "current_deletion_restore_v11": "FAIL",
    "ci_independent_gate": "FAIL",
    "invoice_hold_preservation": "REVIEW_REQUIRED"
  },
  "coverage_gaps": [
    "warehouse_region_b_sensor_missing",
    "vendor_ai_ocr_backup_unobservable",
    "encrypted_zip_parser_unsupported"
  ],
  "blocking_finding_refs": [
    "finding_demo_01",
    "finding_demo_02",
    "finding_demo_03"
  ],
  "remediation_owner_ref": "commerce_release_privacy_owner",
  "next_review_ref": "release_gate_review_demo",
  "raw_customer_records_in_report": false
}
```

**Do not flip `decision=BLOCK` to `GO` merely because a remediation plan exists.** The gate must be re-run post-remediation with effective evidence. If the board permits conditional rollout of a subset lacking high-risk paths, the report must explicitly list **permitted endpoints/tenants/copies** alongside hard denies for still-blocked routes.

## 39. Hands-on exercises and self-check questions

### Exercise A — designing a matrix at the right granularity

Given hypothetical `orders(order_ref, amount_minor, currency, delivery_phone, delivery_address, invoice_ref, support_note)`, build a classification matrix by **field/category/sensitivity/provenance/owner/approval/schema version** and note whether record-type context or copy-level metadata is needed. Explain why `orders=INTERNAL` is insufficient.

### Exercise B — purpose differs from classification

Product says “`delivery_phone` is already RESTRICTED so Finance can receive it if encrypted”. Refute/revise the proposal using **purpose-to-field necessity**, alternatives (aggregates, opaque order refs), recipients, and data contracts. Write negative tests for API and CSV.

### Exercise C — owner and authority

A field has a valid owner email in the catalog, yet that owner offboarded and the delegate expired. Design a gate for new raw exports and an approval handoff without opening DB root access. Indicate which routine flows may continue under approved authority.

### Exercise D — conflicts and inheritance

Table tagged `INTERNAL`, `orders.phone` tagged `RESTRICTED`, file export tagged `PUBLIC` by a client, scanner spots a fake credential. Determine source trust, context, protection floor, state when evidence is lacking, and required reviewers.

### Exercise E — YAML policy-as-code

From sample matrix v8, add a field `orders.device_location` and a policy gate rejecting fields if owner, category, or purpose is unapproved. Explain why a newly merged YAML does not prove production PEPs enforce it.

### Exercise F — PostgreSQL gap detection

Write a query comparing `declared_schema_fields` against `classification_field_decisions` to find fields missing approved decisions for a matrix version. Explain why the query cannot find uninventoried vendor files or JSON paths.

### Exercise G — Spring Boot projection

Create `RevenueRow` containing only fields needed to compute revenue, and design an authorization boundary using trusted identity, tenant/purpose/recipient/field. Describe solutions preventing raw leaks via error serializers, streaming responses, and logging.

### Exercise H — Kafka, DLQ, and CDC

Producer emits full entity `OrderUpdated`. Propose a minimal event for BI, a schema evolution gate when adding `support_note`, DLQ retention, old replay v10 vs deletion v11, and negative tests.

### Exercise I — document classification

An XLSX report has a hidden sheet containing a synthetic phone and a PDF has embedded metadata. Determine bundle classification, parser coverage, final artifact scanning, recipient restrictions, and UNKNOWN when an encrypted ZIP cannot be read.

### Exercise J — contact and invoice lifecycle

`delivery_phone` passed its fulfillment purpose while `invoice_ref` still has a retention obligation and one invoice is on hold. Design field/record-specific disposition and review; avoid universal assumed TTLs or purging the entire order. State evidence after each delete request.

### Exercise K — DR restore and ledger

With D0 backup holding raw phone v10, D1 deletion v11, D2 restore D0: diagram non-serving → current classification/hold/deletion ledger → synthetic tests → controlled serving. List cases requiring STOP.

### Exercise L — SaaS/AI derived data

Support notes are converted into OCR text, summaries, and embeddings via a vendor. Define classifications, source/derived owners, data purpose, tenant ACLs, retention/deletion/holds, evidence grades, and why “no training” does not equal “no logs”.

### Exercise M — CI trust boundary

A PR has permission to edit the matrix YAML and validator script in the repo, and upload `build/**`. Design an independent trusted validator/publisher, supply chain constraints, artifact allowlists, and a negative test where a PR cannot fake a PASS.

### Exercise N — producing accurate KPIs

There are 120 approved rows, 8 uncataloged new fields, 2 PEPs running old versions, 1 region missing sensors, and 1 unenumerable vendor backup. Build a multi-denominator dashboard; report GO/NO-GO without calling UNKNOWN zones clean.

### Exercise O — release exception

A team needs to ship a checkout bugfix while a low-risk temporary field remains unclassified and a raw export endpoint has a bug. Design a **scoped release decision** strictly for safe routes/actions, with owner/expiry/retest, separately blocking the high-risk endpoint.

### Self-check questions

1. How does a classification matrix differ from a data inventory in purpose?
2. Is a `sensitivity=RESTRICTED` column sufficient for handling obligations?
3. Why are category and level not on the same axis?
4. Does PUBLIC automatically permit exporting every copy?
5. When is field/JSON-path granularity necessary?
6. Why does a mixed-content document require a protection floor?
7. Should `KEEP` and `MASKED` be classification levels?
8. How does an inactive catalog owner affect PASS/FAIL?
9. Who approves classification vs who verifies IAM/PEP?
10. Why is a client-supplied tag not authority?
11. Does an ML prediction automatically become an approved classification?
12. Can a scanner failing to read a ZIP report clean?
13. Why are source/schema/taxonomy versions needed?
14. What is needed when a schema adds a nested field?
15. Does an approved row mean every record in the tenant is permitted?
16. Does Finance needing revenue justify receiving raw phones?
17. Does RLS automatically mask Restricted columns?
18. When must a data contract check actual output bytes?
19. How many copies can a Kafka producer emitting full entities create?
20. Why must DLQs and replays be checked for classification?
21. How does `APPLIED` differ from `VERIFIED_IN_SCOPE`?
22. When DLP reports no findings, what else must be checked?
23. Are derived embeddings automatically anonymous?
24. Does “No training” mean no vendor logs?
25. Why does signed link expiry not recall offline files?
26. Does one generic vendor certificate suffice to claim all copies verified?
27. Can a retention schedule be inferred from sensitivity level?
28. Does a legal hold automatically permit raw business reuse?
29. Do invoices and phones in the same order always share the same TTL?
30. Which ledger must be used when restoring an old snapshot?
31. How can an old CDC upsert resurrect a deleted phone?
32. Why is a source label inside a backup not necessarily current authority?
33. How does `DELETE_REQUESTED` differ from `VERIFIED_IN_SCOPE`?
34. When a CI PR edits the scanner itself, why is a test pass untrustworthy?
35. Does `synthetic=true` declared by a generator prove data is synthetic?
36. With an approved matrix yet old PEP, can we call GO?
37. Does a blocked attempt mean data leaked?
38. Which denominators does a classification coverage KPI need?
39. Does an accepted exception turn test failures into verified?
40. What causes a release with 99.9% coverage to still BLOCK?
41. When an owner offboards, what must a matrix relying on old approvals do?
42. May DLP evidence contain full customer records?
43. How should verified scope be stated when vendor backups are unobservable?
44. Why is deleting only at the primary source insufficient?
45. When should a high-risk route be stopped while letting approved checkout routes operate?

**Good answer framework:** For each field/flow, trace **source/schema/tenant/version → category/sensitivity/owner → necessity/purpose → actor/recipient/action → PEP/handling obligation → retention/hold/deletion/copy lineage → actual tests/evidence/coverage → GO/REVIEW/BLOCK and residual owner**.

## 40. Anti-patterns: misunderstanding “classification matrix established”

**“An Excel file with a Public/Internal column is enough.”** Lacks field/purpose/owner/version/copy-level evidence.

**“All tables are labeled so production is ready.”** May miss nested paths, logs, events, CI, documents, AI, and vendor backups.

**“Tagging RESTRICTED makes all raw sharing valid.”** Labels do not replace need-to-know/purpose-to-field necessity.

**“Every team granted CONFIDENTIAL can read all Financial Records.”** Still bound by tenant/row/field/recipient/time.

**“Encryption solves excess data.”** Encrypted copies still need necessity/retention/keys/recipients/disposition.

**“PUBLIC fields can be kept forever.”** Retention and purpose reviews are still required.

**“One label per table applies to every column.”** Contact, invoice, credential, and note carry distinct obligations.

**“UI masking is enough since users don't see the phone.”** Raw response bytes may already have been transmitted.

**“RLS is enabled so nobody reads Restricted columns.”** RLS typically governs rows, not column projection.

**“Primary column grants are right so warehouse/search/replicas are right too.”** Each target must be verified separately.

**“Backward-compatible API schema means privacy-compatible too.”** New fields may be auto-added to serialized responses.

**“Schema registry says valid so payload has no excess data.”** Requires approved per-purpose contracts and final output tests.

**“DLP detected nothing, so there is no PII.”** Parser coverage, FP/FN, sensor health, and unknowns must be assessed.

**“The word `SYNTHETIC` in a manifest proves fake fixtures.”** Provenance and linkability must be checked.

**“Hashing emails automatically makes data products anonymous.”** Reidentification via quasi-identifiers remains possible.

**“Embeddings are not plaintext so they are Public.”** Derived data carries inference/tenant risks.

**“Vendor no-training means no prompts retained.”** Training and logging/retention are separate obligations.

**“Changing an S3 label to Restricted automatically revokes public ACLs.”** Metadata and effective IAM differ.

**“Expired object URL means partner deleted the file.”** Offline recipient copies exist independently.

**“Provider returning `202 Accepted` means global erasure verified.”** Must await per-target/version evidence.

**“All RESTRICTED data must be kept indefinitely to stay safe.”** Never confuse sensitivity with retention.

**“Fulfillment purpose ended so delete the entire order row.”** May destroy invoices and authorized evidence.

**“Legal hold on invoice allows using raw phone in analytics.”** Preserve differs from serve.

**“Immutable backups don't need current deletion applied on restore.”** Old snapshots can resurrect restricted data.

**“Using the old backup's own ledger is enough when restoring it.”** Current authoritative restrictions are required.

**“YAML v8 is in Git so the API enforces v8.”** Must verify active PEP versions.

**“CI tests green because the script in the PR ran.”** Scripts can be altered to bypass by untrusted authors.

**“One admin test passing proves every user is properly denied.”** Unauthorized personas/tenants/recipients must be tested.

**“An APPROVED row means all downstream copies enforced it.”** Metadata state and PEP state differ.

**“Unknown vendors/archives go out of scope to keep KPIs pretty.”** Must remain in coverage gaps and residuals.

**“100% rows approved so no GO/NO-GO review needed.”** Validity, actual exposure, holds, and copy states still remain.

**“A waiver lets us mark VERIFIED.”** Risk acceptance only permits scoped decisions, never replacing observed evidence.

**“Paste a raw customer sample into the ticket to prove the label.”** Audit evidence can become a new sensitive copy.

**“Rolling back an old service for a bugfix is safe.”** May reactivate full-entity responses, old grants, or raw data.

## 41. Production checklist: confirming “Classification matrix established”

Check each box only with evidence and verified scope. If inapplicable, record **N/A** with reason and approver; never silently drop from the denominator. If source/owner/format is missing, use **UNKNOWN/REVIEW** instead of auto-PASS.

### A. Taxonomy, version, and ownership

- [ ] Classification taxonomy has approved level definitions, category glossary, and authority.
- [ ] Does not merge sensitivity, category, handling state, retention, or hold into one enum.
- [ ] Level ordering/protection floor defined where needed; no indiscriminate `max()` across categories.
- [ ] Matrix has stable ID, version, effective date/window, integrity, and owner.
- [ ] Source/field schema versions bound accurately to decision versions.
- [ ] Legacy labels mapped by source/taxonomy/version/context; ambiguous items reviewed.
- [ ] Data owners/stewards/required reviewers have mandates, active identities, and acceptance.
- [ ] No self-approved declassifications or expired temporary approvals.
- [ ] Unknown/unsupported/colliding classifications have restricted fallbacks and owners.
- [ ] No raw PII samples/live tokens inside governance matrix/evidence by default.

### B. Asset, field, copy, and source coverage

- [ ] Release scope records exact assets/fields/tenants/regions/recipients/schemas/routes/PEPs.
- [ ] Independent data inventory sufficient to spot fields **missing a row in the matrix**.
- [ ] Nested JSON paths, schema aliases, record types, and documents included in coverage model.
- [ ] Mixed PDF/Office, hidden sheets, attachments, metadata, and OCR assessed at right granularity.
- [ ] Free-text, uploaded files, and enriched/derived features classified appropriately.
- [ ] Primary DB, replicas, caches, search indexes, and materialized views inventoried.
- [ ] Kafka/topics/CDC/retries/DLQs and event schemas inventoried.
- [ ] Logs/APM/traces/metrics, DLP finding stores, audit vaults inventoried.
- [ ] CI artifacts, test fixtures, snapshots, container layers/volumes/caches inventoried.
- [ ] Warehouse/raw landing, BI exports, CSV/PDF/Office, storage versions inventoried.
- [ ] Backups/DR regions/accounts and restore sandboxes have copy owners.
- [ ] SaaS/vendors/subprocessors, AI prompts/embeddings/OCR/summaries have lineage.
- [ ] External/offline recipient copies record residual/evidence quality per scope.
- [ ] Unknown cloud regions, inaccessible sources, unsupported parsers have owners and follow-up.

### C. Purpose, classification decisions, and controls

- [ ] Every new sensitive field has an approved classification decision per owner/category/version.
- [ ] Each use case has purpose-to-field necessity and lower-data alternative review.
- [ ] Finance/reporting receives no unneeded raw contact; producer-side projection accurate.
- [ ] Support masked view hides raw data **before network output**, not only in UI.
- [ ] Shipping raw access restricted by assigned task/tenant/purpose.
- [ ] IAM/ABAC, DB RLS, and column grants/views verified under effective roles.
- [ ] New external recipients require approved field contracts/regions/retention/processor authority.
- [ ] Strict API input allowlists; no mass assignment/silent acceptance of unknown fields.
- [ ] Final JSON/CSV/Office/PDF outputs inspected for actual bytes and parser coverage.
- [ ] Broker producer event schemas enforce consumer-specific field minimization.
- [ ] Retries/DLQs and historical replays do not bypass current restrictions.
- [ ] KMS/encryption keys/decrypt roles tested; encryption does not replace need-to-know.
- [ ] DLP/masking obligations bound to actual PEPs, not just matrix colors.
- [ ] Classification never automatically sets retention or deletes current holds/restrictions.

### D. Lifecycle, third-party, and restoration

- [ ] Retention rules/triggers follow record/field types, never inferring TTL from sensitivity.
- [ ] Retained invoices/evidence have current records/legal hold authority and scope.
- [ ] Expired-purpose contacts restricted/deleted per approved decision without breaking invoices.
- [ ] Source-to-copy deletion propagation tracks per-target ack/applied/verified states.
- [ ] `DELETE_REQUESTED` never treated as globally verified erasure.
- [ ] Backups/DR have retention/immutability, approved regions, KMS/IAM scopes, and recovery owners.
- [ ] Restores from historical snapshots enforce current classification/IAM/deletion ledger before serving.
- [ ] Old CDC/message replays cannot overwrite newer deletion watermarks.
- [ ] Resulting sandbox/DR/test copies have owners, isolation, and cleanup/disposition scopes.
- [ ] Vendor offboarding includes OAuth/webhook/ETL/revocation tests and source→recipient copy reviews.
- [ ] AI derived assets and vendor logs have purpose/retention/recipient agreements, with no-training assessed separately.
- [ ] Offline copies/provider attestations record evidence type, avoiding “all erased” overclaims.

### E. CI, release gates, monitoring, and evidence

- [ ] Release CI schema diff catches new/renamed/nested fields lacking approved classification.
- [ ] Trusted validator prevents untrusted PRs from editing rules to pass.
- [ ] Synthetic fixtures have provenance; production-derived exceptions kept separate/approved.
- [ ] Untrusted CI lacks raw production DB/KMS/backup access.
- [ ] Logs/metrics/alerts/CI artifacts contain no raw PII/live credentials.
- [ ] DLP/scanners have FP/FN tests, parser coverage, and sensor heartbeats.
- [ ] Actual PEP deployed matrix/policy versions match approved versions on affected routes.
- [ ] Positive/negative tests cover actors, tenants, fields, purposes, recipients, times, and exports.
- [ ] Canary/rollback tests ensure old grants and raw entity serialization do not resurface.
- [ ] Object/public link permissions verified for effective access, not just tag/ACL config.
- [ ] KPIs have independent denominators for fields, flows, PEPs, copies, and unknowns.
- [ ] Findings distinguish blocked attempts, actual exposures, drift, retention gaps, and unknown coverage.
- [ ] Exceptions have independent approvers, exact scope, expiry, compensating controls, and retests.
- [ ] Audit package includes decision/rule/owner/schema/PEP versions and scoped effective evidence.
- [ ] No-go blockers triaged and fixed; spreadsheet completion never substitutes for production tests.
- [ ] GO/CONDITIONAL/BLOCK verdict approved with explicit scope and residual owners.
- [ ] Post-release drift detection triggers on schema/owner/vendor/region/processor/retention changes.
- [ ] STEP_4 only authors content and verifies the file; STEP 6 academic Content QA and real production validation must be performed in separate workflows.

## 42. Summary

**“Classification matrix established”** in the production checklist does not mean “a table of labels was created”. It is an **auditable and testable** assertion that data within release scope has been inventoried, given **appropriate categories and sensitivities, owners, provenance, schema/decision/policy versions, and control obligations**, and reconciled against **purpose-to-field necessity, access, retention, deletion/holds, and copy lineage**.

The single most important requirement is that **the matrix is enforced wherever data is collected, processed, read, exported, copied, and restored**, not merely inside a repository/catalog. An API returning raw phones despite a RESTRICTED label, an old backup serving deleted data, or an uncovered region/vendor must all feed into **go/no-go**. Controls passing within a scope may only be claimed within that scope; unobserved portions must stay **UNKNOWN/PARTIAL with owners, risks, and remediation**, never hidden behind “100% approved rows”.

**True production readiness = approved classification matrix + accurate data and copy scope + purpose/handling decisions + effective PEP tests + lifecycle restrictions + version/coverage evidence + post-release operational accountability.**
