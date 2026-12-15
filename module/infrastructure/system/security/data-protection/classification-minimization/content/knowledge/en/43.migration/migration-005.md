# Destination classification

## Learning objectives

After the **Destination classification** lesson, learners can:

- Explain **destination data classification during migration** as identifying and verifying labels, sensitivity categories, purposes, tenants, recipients, and protection requirements of **transformed data stored/processed in the target system**—not merely copying a `classification` string from source.
- Distinguish **source classification**, **destination classification**, **data-product classification**, **field-level classification**, **derived-data classification**, and **control eligibility**.
- Design a trusted metadata chain from **source inventory → extraction → staging → transformations → target schema/fields → target classification → enforcement → verification**, handling unlabeled mappings, schema changes, and spawned copies.
- Determine when protection must be **preserved or raised**, when **conditional downgrading** is permitted via an approved declassification workflow, and why masking/pseudonymization/aggregation do not self-prove anonymization.
- Separate **security labels**, **data categories**, **purposes/legal obligations**, **jurisdiction/region**, **retention**, **access scope**, and **approved recipients** into independent control dimensions, avoiding one label deciding everything.
- Verify label and control mapping when migrating from databases to cloud warehouses, object stores, SaaS, BI, backups, or AI vector stores—including caches, logs, event streams, dead-letter queues, snapshots, and CI/test exports.
- Build **data mapping contracts, manifests, reconciliation, policy-as-code, quarantine gates, cutover/rollback criteria**, and sufficient evidence to justify why each target field/dataset carries its label.
- Use **PostgreSQL/SQL, Java/Spring Boot, YAML/JSON, and Mermaid** examples to test target labels, access policies, copy semantics, downgrade approvals, and fail-closed behavior.
- Design tests for **source↔destination labels, nested fields, schema drift, partial loads, retries/CDC, tenant isolation, masking, KMS, retention, backups, purpose/processor scope, and rollbacks** using synthetic data.
- Analyze case studies, risk registers, coverage metrics, misclassification incident runbooks, and checklists to shift from "migration ended without errors" to "destination data is accurately classified, protected, and governed".

This lesson belongs to the **Migration** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module covers **inventorying and sensitivity labeling, minimization by purpose and sharing scope, masking, retention, deletion, and protecting logs/copies/test data across the full lifecycle**. Accordingly, this lesson focuses on one concrete architectural question: **when data is moved, joined, aggregated, copied, or transformed into a new system, do destination labels and protective conditions remain accurate?**

> **Scope note:** The label tiers, figures, retention periods, and policies below are technical-governance examples, not legal standards or configs to apply blindly across every organization. Teams must consult applicable laws, contracts, data types, platforms, and internal policies. A migration succeeding on bytes/row counts **does not imply** destination classification is right.

## 1. What is destination classification?

**Destination classification** is the outcome of evaluating and recording the **sensitivity and policy attributes of data in the receiving system post-migration**, based on origin, transformations, actual content, usage context, recipients, linkability/recoverability, and active obligations.

The concept does not stop at final tables. It covers:
- Tables, columns, documents, and nested fields in the target database.
- CSV/Parquet/JSON files and export packages.
- Warehouse tables, views, materialized views, and BI extracts.
- Event topics, replay buffers, CDC topics, and dead-letter queues.
- Caches, search indexes, and temporary staging.
- Backup snapshots, object versions, and DR restores.
- SaaS vendor applications and support attachments.
- AI prompts/contexts, embeddings/vector indexes, and output/evaluation sets.
- Logs, audit events, and migration diagnostic artifacts.
- Test/CI datasets derived from migrated data.

### 1.1. Source and destination can differ in both structure and risk

Example source table:

```text
source.customers:
  customer_id          -> INTERNAL_IDENTIFIER
  full_name            -> PERSONAL_CONTACT
  phone_number         -> PERSONAL_CONTACT
  home_address         -> PERSONAL_ADDRESS
  payment_token        -> FINANCIAL_TOKEN
  customer_notes       -> UNSTRUCTURED_REVIEW_REQUIRED
```

Migration outputs:
- `target.shipment_delivery` holding names/phone numbers/addresses.
- `target.weekly_delivery_kpi` holding only delivery counts per region.
- `target.support_case_search` holding text extracted from notes.
- `object_store/migration/raw_dump` holding every source column.
- `logs/migration_failure` inadvertently holding plaintext rows.

The KPI destination has different requirements from support destinations; the raw dump stays as sensitive as the source; the failure log becomes an **unintended new copy**. Therefore **classify per target data product/field/representation**.

### 1.2. Labels do not protect data without controls

A target table tagged `RESTRICTED` can still sit behind a public object ACL. Conversely, an unclassified encrypted database may lack retention governance. Independently verify:
1. Labels match policy.
2. Access/field/tenant permissions match policy.
3. Encryption/key controls match policy.
4. Purposes/recipients/locations are approved.
5. Log/backup/retention/copy controls take effect.
6. Tests and evidence fit the declared scope.

### 1.3. Destinations can gain **higher** sensitivity

An un-identified behavioral source combined with user accounts in a warehouse creates profiling capable of identifying individuals. A unique device ID in System A and purchase history in System B can be linked. **Never assume derived data's label stops at the highest input label** when linkage/context raises risk.

### 1.4. Migration rarely has a single "final destination"

Post-primary cutover, the legacy source may retain copies, staging objects may linger, vendors/BI hold extracts, and DR backups keep snapshots; setting `destination_classified=true` on one table cannot replace a **copy lineage inventory**.

## 2. Distinguishing source labels, target labels, and target controls

### 2.1. Source classification

Labels/tags plus evidence at the **source at extraction time**. For instance, `customer_phone: PERSONAL_CONTACT` may be approved by the data owner.

### 2.2. Destination classification

Labels applied to the **receiving artifact**, accounting for:
- Source categories/lineage.
- Field transformations.
- Destination co-location/joins.
- Query/access/publication surfaces.
- Purpose and audience.
- Re-identification feasibility.
- Regions/processors/retention.
- Unknown data classes/unsupported types.

Labels must never be accepted solely from self-declared caller/ETL payloads without trusted policy validation.

### 2.3. Policy control obligations

A data class may require:
- Encryption at rest/in transit.
- Tokenization/masking/projection.
- Tight authorization/ABAC.
- DLP/export approvals.
- Restricted regions/processors.
- Retention/deletion/hold policies.
- Auditing/redaction.
- Copy and DR controls.

These obligations are **more than labels**: reconcile them against actual target settings.

### 2.4. Reading a classification record

```yaml
asset_ref: target_shipping_delivery_v3
field_ref: recipient_phone
source_field_ref: source_customers_v2.phone_number
sensitivity_label: CONFIDENTIAL
data_categories:
  - PERSONAL_CONTACT
processing_purpose_ref: DELIVERY_FULFILLMENT
tenant_scope_ref: SERVER_ASSIGNED_TENANT
recipient_scope_ref: APPROVED_CARRIER_ONLY
classification_state: VERIFIED_CURRENT
classification_policy_version: CLASS_POLICY_V4
lineage_evidence_ref: LINEAGE-TEST-42
controls:
  - SOURCE_FIELD_ALLOWLIST
  - TOKENIZED_EXPORT_WHEN_POSSIBLE
  - TENANT_OBJECT_AUTHORIZATION
  - TARGET_ACCESS_AUDIT
```

This is a logical model. Never assume `controls` are enforced solely from YAML text; verify target ACLs/APIs/outputs and logs directly.

### 2.5. Classification differs from data residency

`CONFIDENTIAL` describes security sensitivity, not permission to store a record in every country. Region and transfer rules must remain a separate dimension reviewed with privacy/legal/business owners.

### 2.6. Classification differs from purpose

Source and target copies of identical personal data may serve different purposes. If the target serves AI training while the source collected data solely for delivery fulfillment, **copying the right label does not legitimize the new purpose**.

## 3. Multi-dimensional model instead of a single `level` string

### 3.1. Recommended dimensions

| Dimension | Examples | Review owner |
|---|---|---|
| Sensitivity level | `PUBLIC` / `INTERNAL` / `CONFIDENTIAL` / `RESTRICTED` | Security governance + data owner |
| Data category | Personal contact / financial / credential / behavioral | Data steward + owner + privacy |
| Data origin | User input / partner / inferred / synthetic | Source/product owners |
| Purpose | Delivery / support / analytics / testing | Business owner + privacy/legal when needed |
| Tenant/subject scope | Tenant A / assigned shipment / protected cohort | Application/data owners |
| Recipient | Internal service / vendor / AI model | Data owner + security/third-party review |
| Location/region | Approved cloud project/region | Platform + privacy/legal |
| Retention/hold | Event anchor, TTL, legal hold | Data lifecycle owner + legal |
| Transformation | Mask / join / aggregation / tokenize | Data engineering + reviewers |
| Label confidence | Verified / provisional / unknown / stale | Steward + assurance |
| Access control | RBAC/ABAC/RLS/KMS/object ACL | Security/platform |
| Copy lineage | Cache / export / backup / snapshot | Data lifecycle/platform |
| Audit coverage | Source/copy access and security events | SOC/platform |

Dimensions correlate closely yet **never substitute** for one another. A field used for support may be `CONFIDENTIAL` and still forbidden from moving to an unapproved model provider.

### 3.2. Example target label structure

```json
{
  "data_product_ref": "shipping_delivery_v3",
  "field_ref": "recipient_phone",
  "sensitivity_level": "CONFIDENTIAL",
  "categories": ["PERSONAL_CONTACT"],
  "purposes": ["DELIVERY_FULFILLMENT"],
  "tenant_scope_ref": "TENANT-TEST-A",
  "allowed_recipients": ["ASSIGNED_CARRIER_TEST"],
  "region_policy_ref": "REGION-APPROVED-TEST",
  "retention_policy_ref": "DELIVERY-CONTACT-RETENTION-V2",
  "lineage_ref": "LINEAGE-TEST-0004",
  "classification_status": "VERIFIED",
  "classification_policy_ref": "CLASSIFICATION-V4"
}
```

Examples use synthetic refs; never embed real phone numbers or live identifiers into catalogs for illustration.

### 3.3. Purpose of many-to-many mappings

One field can hold multiple categories; one data product can serve multiple purposes where only a field subset is allowed per purpose. Model `field × purpose × recipient × policy version` instead of a product-wide `allowed=true`.

### 3.4. View-specific effective labels

One table holding phones and KPIs:
- Internal raw view: `RESTRICTED`/`CONFIDENTIAL`.
- Approved carrier projection: strictly name/address/phone for assigned shipments.
- Public aggregate dashboard: aggregated counts tested against small-cohort inference.
- Security audit metadata view: actor/asset/ref, no raw customer values.

Every **release boundary** requires independent validation rather than inferring permissions from table labels.

## 4. Sensitivity hierarchy and propagation rules

### 4.1. Simple lattice — use only when truly ordered

Illustrative internal protection ordering:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

If an output combines `INTERNAL` and `RESTRICTED` fields while **retaining restricted information**, protect it at least as `RESTRICTED`. Under a totally ordered taxonomy, a conservative rule for **passthrough/concatenation/join** takes the strictest tier.

### 4.2. Never compute `max` blindly across all transforms

An approved aggregate stripped of personal data may be reviewed for a lower label. Conversely, joins, de-identified features, or embeddings can raise re-identification/other risks. **Label propagation** requires context-specific transformation semantics rather than `max(parent_labels)`.

### 4.3. Partial orders and incomparable tags

`FINANCIAL`, `HEALTH`, and `CREDENTIAL` are **categories**, not additive tiers. You often need tag unions:
- `source_tags = {PERSONAL_CONTACT, CUSTOMER_ID}`
- `other_tags = {FINANCIAL_REFERENCE}`
- `target_tags = union + derived-risk tags`

Do not order `HEALTH > FINANCIAL` unless the organization explicitly defines such a policy.

### 4.4. When source labels are missing

If source field `free_text_note` is unclassified:
- Record `UNKNOWN_CLASSIFICATION`.
- Quarantine or restrict release per risk.
- Request owner/reviewer verification.
- Never auto-label `PUBLIC` just to keep pipelines running.
- Never downgrade to a target default.

### 4.5. Labels from external systems require mapping

One provider uses `SENSITIVE` while your company uses `CONFIDENTIAL`/`RESTRICTED`. Establish a **versioned mapping table**, policy owner, unknown-label rules, and conflict handling—never infer equivalence from string matching.

### 4.6. Sources with mixed protection tiers

If a row holds 1 restricted field and 20 internal fields, the target table-level floor may need `RESTRICTED`, paired with **field-level tags** so authorized subsets export narrowly. Never grant broad read access to all columns merely because the table label is set high.

## 5. Reference architecture for Destination classification

### 5.1. End-to-end processing flow

```mermaid
flowchart TD
    A[Source asset inventory, labels, purpose and tenant] --> B[Approved extraction contract]
    B --> C[Restricted landing / staging]
    C --> D[Schema mapping and transformations]
    D --> E[Destination classification evaluator]
    F[Classification and declassification policy] --> E
    G[Approved purpose/recipient/region registry] --> E
    E --> H{Current label and control gates pass?}
    H -->|Yes| I[Target data product / table / object]
    H -->|No or Unknown| J[Quarantine + gap case]
    I --> K[Target IAM/ABAC/KMS/retention enforcement]
    K --> L[Reconciliation and synthetic negative tests]
    L --> M{Cutover approval}
    M -->|Pass| N[Serve with monitored access]
    M -->|Fail| J
    N --> O[Copies, backups, logs and deletion tracking]
    P[Data owner / security / privacy review] -.-> F
    P -.-> G
```

### 5.2. "Transform succeeded" does not mean pass

ETL might load all 1 million rows while:
- `customer_notes` was mis-mapped to `PUBLIC_REMARK`.
- `tenant_id` was dropped.
- Target role `warehouse_reader` reads all tenants.
- Export files sit in a public bucket.
- KMS decrypt grants are overly broad.
- Failed raw rows were logged.
- Snapshots/copies lack retention.

Verify **schemas, labels, purposes, privileges, and data copies** alongside row counts.

### 5.3. Decision gates

| Gate | Question | Outcome on failure |
|---|---|---|
| Extract authorization | Scope/fields/tenant valid? | Deny extraction |
| Landing protection | Staging has encryption/IAM/TTL? | Quarantine/deny landing |
| Schema mapping | Columns/types/nested keys complete? | Halt unknown paths |
| Transformation semantics | Could output expose/identify subjects? | Conservative label, review |
| Target classification | Label/categories/evidence current? | Mark unknown, block publish |
| Recipient/purpose/location | Destination permitted? | Deny release/escalate |
| Target effective controls | RBAC/ABAC/KMS/row policies/retention enforced? | Remediate pre-cutover |
| Reconciliation | Counts/lineage/security tests pass? | Hold cutover |
| Rollback | Permissions/labels preserved on failback? | Block unsafe rollback |

### 5.4. Metadata travels with data, yet untrusted metadata cannot be trusted

A batch manifest may state labels/purposes, yet trust it only when:
- Generated by a trusted source registry/extractor.
- Backed by integrity/signatures/hashes or provenance matching the threat model.
- Bound to the exact source snapshot/schema version.
- Protected against caller tampering (`RESTRICTED → PUBLIC`).
- Evaluated using trusted mappings/owner approvals.

### 5.5. Enforce at both migration and serving

Even if the migration job blocks bad copies, a target API/SQL view can ignore labels when serving. Enforce controls at **target consumer boundaries**, not solely inside ETL.

## 6. Preflight source and destination inventory

### 6.1. What must be known on the source side

- Canonical source asset/field refs and schema versions.
- Data categories, labels, confidence, and unknowns.
- Business/data owners.
- Approved purposes and permitted recipients.
- Tenant/object/subject keys.
- Retention/deletion/hold semantics.
- Existing copies/replicas/exports.
- Access/KMS/log/backup controls.
- Source snapshot timestamps.
- Source audit coverage and exceptions.

If the source lacks sufficient classification, never "migrate now and classify later" when moving toward less restrictive environments.

### 6.2. What must be known on the destination side

- Target account/project/region and resource identities.
- Schema/table/column/document/object paths.
- Network/publishing surfaces.
- Target service/data owners.
- Effective IAM, DB roles, KMS grants, and RLS policies.
- Target log/trace/metrics sinks.
- Retention/TTLs, backups/DR, and object versions.
- SaaS/AI processors/subprocessors.
- Data access patterns and export endpoints.
- Catalog/classification engine capabilities.
- Destination security boundaries/cross-border constraints.

### 6.3. Inventory must include staging

Moving a source DB to a warehouse typically creates:
- Extraction job disk buffers.
- Encrypted landing buckets.
- Temporary SQL staging tables.
- Intermediate transformation outputs.
- Rejected-records DLQs.
- Row-level debug artifacts.
- Checkpoints and manifests.

Whenever these hold raw source data, **classify them as data-bearing destinations**, even if they persist for only a few hours.

### 6.4. `Unknown`/unscannable must not be ignored

When a vendor connector omits column-level labels:
- Require a source-owner-verified data contract.
- Enforce a conservative target scope.
- Restrict access prior to ingestion.
- Escalate owner/assurance gaps.
- Plan verification wherever actual observation is possible.

Never declare "100% classified" solely across targets the scanner could read.

### 6.5. Asset inventory coverage ≠ label correctness

A cataloged table does not mean every nested JSON key, blob payload, or new column is labeled. Preflight needs **field/dynamic schema coverage**, especially when migrating from schemaless to relational or vice versa.

## 7. Field mapping, schema drift, and metadata lineage

### 7.1. Source-to-target mapping table

| Source field | Transform | Target field | Category | Classification decision |
|---|---|---|---|---|
| `customers.name` | trim/normalize | `delivery.name` | `PERSONAL_CONTACT` | Keep at least source protection |
| `customers.phone` | canonicalize | `delivery.phone` | `PERSONAL_CONTACT` | Keep at least source protection |
| `customers.id` | tokenized join key | `delivery.customer_ref` | `LINKABLE_ID` | Review token mapping risk |
| `payment.token` | exclude | None | `FINANCIAL_TOKEN` | Not migrated to shipping |
| `order.amount` | bucket/aggregate | `weekly_revenue.band` | `FINANCIAL_DERIVED` | Assess cohort/re-identification |
| `support.notes` | text extraction | `support_search.content` | `UNSTRUCTURED_UNKNOWN` | Quarantine until reviewed |
| `events.ip` | truncation/window stats | `traffic_summary` | `BEHAVIORAL_DERIVED` | Privacy review |
| `metadata.tenant_id` | verified mapping | `delivery.tenant_ref` | `TENANT_SCOPE` | Never trust arbitrary caller value |

### 7.2. Transformations do not inherently strip sensitivity

- `trim()`, case normalization, date parsing: usually preserve original content.
- JSON → Parquet conversion: changes format, not anonymity.
- Unsalted/unprotected phone hashes: dictionary-reversible and still joinable.
- Tokenization keeping a lookup table: re-identifiable with matching privileges.
- Generalized ZIP/age bands: reduce granularity yet still require risk review.
- Small aggregates: expose individuals in unique/rare cohorts.
- True server-side redaction removes fields from outputs, while raw staging/backups remain sensitive.

### 7.3. Ensure field-level completeness

If the target schema has 30 columns while the mapping lists 29:
- Never default the 30th field to `PUBLIC`.
- Flag `UNMAPPED_TARGET_FIELD`.
- Inspect default/generated columns, JSON payloads, and computed values.
- Fail/review releases when missing fields are sensitive/unknown.

### 7.4. Mapping metadata needs versioning

```text
source_schema: ORDER_V4
source_label_policy: CLASS_V3
transform_code_digest: TRANSFORM_SHA_TEST_04
destination_schema: DELIVERY_V5
destination_label_policy: CLASS_V5
mapping_review_ref: MAP-REVIEW-TEST-004
effective_at: 2026-11-30T00:00:00Z
```

A mapping approved for schema v4 may break when v5 introduces `address_free_text`. Never carry over old approvals unpinned to schema versions.

### 7.5. Runtime unknown keys

Document stores and Kafka events carry dynamic nested keys. Enforce schema registries/producer contracts, safe reviewed sampling, type/path allowlists, and runtime drift detection. Never dump raw matched values into shared audits just to "discover new keys".

## 8. Data transformations and destination reclassification

### 8.1. Passthrough, projection, and normalization

For unchanged or normalized fields, keep source provenance and commensurate protection. For projections dropping fields, the target label may drop if the **actual output holds no remaining sensitive categories** and passes review; never downgrade source/staging labels.

### 8.2. Joining multiple datasets

Suppose:
- Source A: purchase history with pseudonymous account refs.
- Source B: names/emails.
- Target T: join of A + B.

Target enables linking behavior directly to identity, requiring **`PERSONAL_PROFILE`** evaluation/stronger controls; keeping A's or B's table-name label blindly is wrong.

### 8.3. Derived inference

A model output like `"customer exhibits high financial risk"` can be sensitive even when inputs were ordinary transactions. Classify by **derived content and potential impact on data subjects**.

### 8.4. Masking

If migration writes `phone_masked="***1234"`:
- It may remain linkable against auxiliary attributes.
- Source/staging still holds raw phones.
- Token mapping tables enable re-identification.
- Logs must remain free of raw phones.
- Target classification depends on use case and residual risk.

Never assign `PUBLIC` merely because asterisks appear.

### 8.5. Aggregates and small cells

An aggregate by region/week/age holding 1–2 individuals can leak identities. Test **minimum group thresholds, suppression, differencing attacks, and linked datasets**, without claiming one universal k-anonymity threshold is always safe. Downgrade strictly via approved declassification reviews.

### 8.6. Synthetic and anonymized outputs

Generated test data can lower sensitivity, yet if synthesized from production, evaluate provenance/attacker-knowledge risk. "Synthetic" describes a method, not automatic certification of absolute anonymity.

## 9. Declassification, downgrading, and evidence-backed approval

### 9.1. When may classification be lowered?

Only when outputs undergo verified processing demonstrating:
- Sensitive fields and identifiers were removed.
- Context-specific re-identification/inference risk was tested.
- No linkable mapping/material is accessible to recipients.
- Purpose/recipient/location are approved.
- Independent reviewer/owner approvals meet policy.
- Transformation and output versions are pinned.
- Actual output tests pass.
- Source/intermediate copies retain independent protection.

### 9.2. Do not conflate downgrading with copying/masking

With a `RESTRICTED` source, a masked destination view reduces exposure for its viewer while the raw table stays `RESTRICTED`. Label decisions track **actual assets/fields/views**; one job-level `declassify: true` must never downgrade all outputs automatically.

### 9.3. Approval workflow

```mermaid
flowchart TD
    A[Request lower destination classification] --> B[Source lineage and transformation review]
    B --> C[Identify sensitive categories and residual linkability]
    C --> D[Data owner purpose and recipient assessment]
    D --> E[Security + privacy/legal review when applicable]
    E --> F[Independent synthetic/output tests]
    F --> G{Evidence supports change?}
    G -->|No| H[Keep conservative label; remediate]
    G -->|Yes| I[Authorized declassification decision]
    I --> J[Version-bound target label + control policy]
    J --> K[Runtime drift monitoring / revalidation]
```

### 9.4. Downgrade only proven outputs

A `target_label=PUBLIC` metadata flag must never accompany outputs still holding customer emails. Runtime release gates must verify output schemas/categories and current declassification refs rather than trusting producer status flags.

### 9.5. Revocation/expiry when context shifts

If an aggregate output is later joined with a customer directory, the original downgrade rationale may no longer hold. Declassification decisions need **scope, recipient, version, purpose, context, dates, and triggers** for re-review.

### 9.6. Source data must not be "unlabeled" alongside the target

Migration can create a less sensitive target aggregate, while raw source records, staging, CDC replays, and old backups keep full obligations. Downgrading a target must never propagate backward to weaken source controls.

## 10. Destination data contracts and target asset models

### 10.1. Contracts must span multiple layers

```yaml
data_product_ref: shipping_delivery_target_v3
status: DESIGN_ONLY
source:
  asset_ref: source_orders_v4
  schema_version: V4
  classification_policy_version: CLASS_V3
destination:
  asset_ref: warehouse_delivery_target_v3
  schema_version: V3
  account_region_ref: APPROVED_TARGET_REGION_TEST
  tenant_scope: SERVER_VALIDATED
allowed_purpose_refs:
  - DELIVERY_FULFILLMENT
allowed_recipient_refs:
  - INTERNAL_DISPATCH
fields:
  - target_ref: delivery_ref
    source_ref: source_orders_v4.delivery_ref
    classification: INTERNAL
    categories: [BUSINESS_IDENTIFIER]
  - target_ref: recipient_phone
    source_ref: source_customers_v3.phone
    classification: CONFIDENTIAL
    categories: [PERSONAL_CONTACT]
  - target_ref: delivery_note
    source_ref: source_orders_v4.note
    classification: RESTRICTED
    categories: [UNSTRUCTURED_REVIEWED]
forbidden_source_fields:
  - payment_token
  - auth_secret
  - debug_raw_payload
classification_unknown_behavior: QUARANTINE_AND_REVIEW
copy_inventory_required: true
target_control_checks:
  - FIELD_PROJECTION
  - EFFECTIVE_IAM
  - TENANT_BOUNDARY
  - KEY_AND_STORAGE_POLICY
  - RETENTION_AND_BACKUP
  - SAFE_AUDIT
release_gate_ref: TARGET_CLASSIFICATION_GATE_V3
```

This is a **logical contract**; ETL tools and target platforms must genuinely enforce these rules.

### 10.2. Contracts must address unsupported paths

For instance, source JSON holds free-text attachments where the target SQL schema lacks subpath-level classification. If ingested at all, apply quarantine/conservative classes and reviews—never silently drop source warnings or treat unsupported types as `public`.

### 10.3. Data quality does not replace security

The same pipeline can verify row counts/`NOT NULL`/foreign keys accurately while misapplying labels/purposes. Build separate **data-quality gates** and **security-classification gates** that share mapping evidence.

### 10.4. Contracts for copied metadata

Classification metadata usually attaches per dataset/field rather than per record; when row-level tags exist (mixed sensitivity/tenants), ensure target stores/engines preserve and evaluate row scopes rather than trusting table names.

### 10.5. Do not let producers self-declare allowed recipients

A batch producer in a compromised service could inject `recipient=internal` into manifests. Destination evaluators require **trusted registries + authenticated workloads + immutable job approvals**.

## 11. Target IAM, tenant isolation, and field-level authorization

### 11.1. Accurate labels with broken permissions still fail

If a warehouse table properly labeled `PERSONAL_CONTACT` lets role `all_analysts` run `SELECT *`, **target controls violate the intended purpose** even if ETL lost zero records. Migration reviews must audit effective permissions:
- Identity: human, service, vendor, support impersonation.
- Tenant/row scope: RLS, authorized views, predicates, and bypass roles.
- Column/field scope: projections, masking, dynamic policies.
- Exports: SQL clients, `COPY`, BI underlying-data downloads.
- KMS/storage: decrypt/restore/access to backing files.
- IAM inheritance: groups, role assumptions, service accounts.
- Time: JIT/ephemeral grants, post-cutover credential revocation.
- Region/recipient and incident-freeze states.

### 11.2. One label never replaces policy evaluation

Examples:
- User A can view `CONFIDENTIAL` per corporate role.
- User A **cannot** view customer records of Tenant B.
- Vendor V receives a `PERSONAL_CONTACT` subset for assigned shipments, **not** the whole CRM.

Thus `classification_allow` is necessary yet insufficient. Evaluate **classification × tenant/object × purpose × recipient × action**.

### 11.3. RLS depends on effective roles and query paths

Database RLS can be bypassed by privileged roles/table owners depending on engine mechanics. Security tests must exercise real service roles, BI connector users, dump/restore roles, and break-glass admin contexts—never test only with a pre-restricted demo account.

### 11.4. Column-level leaks via derived views

A `delivery_summary` view might expose encoded emails, linkable `customer_ref` values, or raw nested JSON. Field governance requires testing actual response schemas and synthetic sentinel markers post-transformation—never auto-`PASS` simply because a view is named `summary`.

### 11.5. Policy changes during migration

When temporary grants open for backfills:
- Make grants time-bound and narrowly scoped.
- Leave no standing permissions after cutover.
- Audit usage.
- Verify accounts/regions/recipients.
- Revoke and verify effective roles.
- Prevent retries/backfills from running under broad permissions post-expiry.

## 12. Destination encryption, KMS, tokenization, and masking

### 12.1. Migration architecture responsibilities

Verify across source→target:
- TLS/mTLS or appropriate secure channels.
- Encryption for landing/object stores/warehouses/staging.
- Key material/management locations.
- Decrypt privileges of ETL/target principals.
- Data-key/KMS grants and cross-account trust.
- Backup/snapshot encryption and restores.
- Secret storage/rotation.
- Tokenization/masking enforcement points.
- Evidence of actual effective configs.

### 12.2. Encryption does not alter data sensitivity

A backup containing personal contacts keeps its classification even when ciphertext is strong; upon decryption/restore, plaintext returns. Never label `PUBLIC` merely because AES/TLS is active.

### 12.3. Re-encryption differs from declassification

When rotating KMS keys during migration:
- Old source encrypted under Key A.
- Target encrypted under Key B.
- Data category/sensitivity/purpose **remain unchanged**.
- Review who holds decrypt rights under Key B.
- Track cross-region key/backup copies and revoked grants.
- Maintain rollback/recovery plans if key migration fails.

### 12.4. Tokenization and mapping

Tokenized customer IDs may still re-identify via mapping services or warehouse joins. Classify tokens/data products by linkability and mapping privileges; mapping keys/vaults require independent classification and IAM.

### 12.5. Masked targets do not prove raw staging is safe

An ETL job using raw phone numbers to produce `***1234` may still retain full phone numbers in temp tables/files/failed-row logs. Classification must cover **intermediate assets** with TTLs, keys, auditing, and cleanup evidence.

### 12.6. Separate KMS admin from decryption

Never let one principal create snapshots, share cross-account, grant decrypt, and restore plaintext without cross-checks. Migration services require strict purpose/scoped credentials—never use cloud root for speed.

## 13. Purpose limitation, regions, processors, and recipient policies

### 13.1. Technology migration never grants new purposes

Moving a DB from Cloud A to Cloud B for scale/reliability is a **reason to review within existing purposes**, not authorization to train models, run ads, or sell data.

### 13.2. Data residency applies across the entire path

Audit:
- Source location and legal/contract constraints.
- Landing staging region.
- Cross-region transfer endpoints.
- Target primaries/replicas.
- Backup/DR vault locations.
- Vendor remote support access locations.
- SaaS/AI prompt logging/subprocessor regions.
- Observability and metrics sinks.
- Egress/download recipients.

Knowing only the primary DB region does not keep every copy inside that region.

### 13.3. Recipient-specific projections

For a carrier:
- Send assigned delivery ID, reviewed contacts, and required address.
- Omit payment tokens, full purchase histories, and private support notes.
- Authorize recipient identity and shipment assignment.
- Document contracts/data classes/retention.
- Validate outputs at the **server boundary**, never trusting caller-supplied tenants/columns.

### 13.4. New cloud/SaaS destinations require independent reviews

An object bucket inside an approved account differs from an AI provider endpoint. With the same payload:
- Source vs target control surfaces differ.
- Contracts/processor roles differ.
- Data retention/logging differ.
- Deletion/correction workflows differ.
- Subprocessors and external regions may differ.

Target classification can preserve labels while **recipient approval remains independent**.

### 13.5. Regulatory obligations cannot be inferred unilaterally from labels

Data protection duties, cross-border transfers, retention, and subject rights depend on jurisdiction, category, context, and contracts. Security engineers supply evidence and technical controls; privacy/legal define applicable obligations—never encode unreviewed automated legal conclusions inside ETL rules.

## 14. Retention, backups, copies, and deletion at destination

### 14.1. Target retention does not auto-inherit when triggers differ

Source retention may anchor on `order_completed_at`; target warehouses record a fresh `ingested_at`. Setting `ingested_at + 2y` instead of the original event can **extend retention unlawfully**. Contracts must define retention clocks, legal holds/exceptions, and target policies.

### 14.2. Controlling copies during cutover

| Data-bearing copy | Required conditions |
|---|---|
| Source DB | Read permissions, classification, retention state |
| Extract archives | Restricted access, encryption, TTL, zero debug leaks |
| Landing buckets | Labels, versioning/ACLs, approved regions, cleanup |
| Temp staging tables | Minimal fields, short expiry, no broad SQL readers |
| Target DB/warehouse | Labels, effective IAM/RLS, retention |
| CDC/replay buffers | Classified events, TTLs, DLQ encryption/access |
| Search/Redis caches | Target data classes, invalidation, TTLs |
| BI exports | Approved projections and recipients, file expiry |
| DR snapshots | Classified contents, KMS/restore/region constraints |
| Vendor downloaded copies | Processor/recipient lifecycle evidence |
| Observability logs | Metadata-only, safe finding refs |
| Test artifacts | Synthetic/provenance controls, cleanup |

### 14.3. Source deletion does not mean target deletion

Migrations can outlive original record deletions. Propagate:
- Deletion/correction events.
- Target tombstones.
- CDC idempotency and ordering.
- Search/cache invalidation.
- Object versions and archives.
- Vendor deletion/correction requests.
- Backup expiry and restore reconciliation.

### 14.4. Snapshot restores resurrect deleted data

If source runs `DELETE` at T1 while a target/backup snapshot from T0 restores at T2, restored data revives deleted subjects or stale rights. Enforce **deletion ledgers and authorization reconciliation before serving**. Classification evidence also needs revalidation since target schemas/owners/processor policies may have shifted.

### 14.5. Retaining the source post-cutover

Rollback windows/holds may require retaining sources briefly. Never delete sources before verifying targets. Equally, never keep sources/landing indefinitely by tagging `migration_completed` and forgetting: enforce controlled decommission plans/owners/expiry, copy inventories, and verification.

### 14.6. WORM/immutable backups

An immutable backup may prevent immediate record-level erasure. Govern via retention schedules, restricted restores, legal holds, eventual expiry, and documented exceptions—never set `all_deleted=true`. Destroying keys also does not recall plaintext copies already downloaded.

## 15. Logs, telemetry, and error-handling artifacts

### 15.1. Log pipelines can "launder labels"

When a `RESTRICTED` row fails parsing and ETL logs:
- Raw JSON inside exceptions.
- SQL bind values.
- Failed rows in DLQs.
- Trace span attributes.
- Debug screenshots.
- Support ticket attachments.
- Object manifest paths embedding emails.

These become **new data destinations** requiring classification, IAM, retention, masking, encryption, and copy policies.

### 15.2. Designing safe migration events

```json
{
  "event_ref": "MIG-EVT-TEST-014",
  "job_ref": "MIG-JOB-TEST-04",
  "source_asset_ref": "orders_db_v4",
  "target_asset_ref": "delivery_warehouse_v3",
  "mapping_version": "MAP-V5",
  "classification_policy_version": "CLASS-V4",
  "data_class_ref": "PERSONAL_CONTACT",
  "outcome": "TARGET_LABEL_VALIDATION_FAILED",
  "reason_code": "UNMAPPED_NESTED_FIELD",
  "record_count": 13,
  "evidence_ref": "EVIDENCE-TEST-014",
  "observed_at": "2026-11-30T08:00:00Z"
}
```

Include no names/phones/emails, raw records, SQL parameters, full object signed URLs, bearer tokens, or user-entered free text. Opaque IDs still need access control if linkable.

### 15.3. Never fix data quality by logging plaintext

When 13 rows fail parsing, log safe `reason_code` values and restricted quarantine refs. When analysts genuinely must inspect, grant access via an approved secured evidence vault/bounded sample with retention—never dump raw failed rows into shared logs.

### 15.4. Separate attempted, processed, published, and downloaded

- `EXTRACT_STARTED`: job attempted read.
- `EXTRACT_COMPLETED`: source extraction finished in scope.
- `TRANSFORMED`: outputs generated.
- `TARGET_STAGED`: data resides in landing.
- `TARGET_CLASSIFICATION_VERIFIED`: labels/policy evidence passed.
- `PUBLISHED`: target release/serving enabled.
- `DOWNLOADED`: actual transfer event per source.
- `RETENTION_DELETED`: named target deletion verified.

Never report `PUBLISHED` solely from matching row counts. Nor does an alert prove external exfiltration on its own.

### 15.5. Monitoring health

If the source label catalog or target policy evaluator goes offline, **never wave traffic through** using stale cached `PASS` states. Log coverage gaps, hold cutovers/releases per risk, and check async retries and stale evidence.

## 16. Bulk migration: extract, staging, load, and publish

### 16.1. Protective phases

1. Scope/contract/authority approvals.
2. Source snapshots and source classification evidence.
3. Extraction of selected fields/tenants.
4. Encrypted and restricted transport/landing.
5. Schema/field mapping and record-class validation.
6. Computing destination classification post-transformation.
7. Comparing target policy against actual controls.
8. Loading into a **non-serving restricted target**.
9. Reconciling correctness/security and auditing.
10. Publishing/cutting over after review gates pass.
11. Decommissioning temporary copies and sources per plan.

### 16.2. Never publish upon "copy successful"

An ETL tool may return `SUCCESS` right after uploading files while:
- Target tables allow `all-analysts` SQL reads.
- Files sit in a public object store.
- Tenant FKs mismatch.
- Classification mapping failed.
- Unknown nested JSON fields exist.
- Retention TTLs remain unconfigured.

Maintain a `LOAD_SUCCEEDED_UNPUBLISHED` state and a security checklist before switching readers.

### 16.3. Quarantine segregation

When encountering unknown fields, batches may:
- Reject/quarantine the entire dataset.
- Route into a restricted quarantine under strict controls.
- Isolate subsets and pause release.
- Escalate classification reviews.

Keep quarantined rows out of reports, BI queries, and logs. Quarantines also need TTLs and owners.

### 16.4. Partial failures and rollbacks

A 1M-row batch may load 900k and reject 100k. Never publish 900k under label metadata representing the full 1M source snapshot without reconciliation. Track manifests and states per shard/partition; rollbacks must revoke exposed permissions/copies rather than merely deleting rows.

### 16.5. Consistency and data loss

Pair security checks with:
- Partitioned row counts.
- Referential integrity/foreign keys.
- Cryptographic hashes of **safe canonicalized outputs** where viable.
- Source and target schema versions.
- Missing/extra columns.
- Tenant distributions and field projections.
- Classification coverage.
- Copy cleanup.

Hashing raw low-entropy PII creates linkable identifiers; keep per-user hashes out of general metrics.

### 16.6. Compression/encryption

Compressed/encrypted archives hide PII from DLP scanners. Classify via **trusted source manifests/data products** rather than whether pattern scanners can read ciphertext; apply conservative controls to unknown external packages.

## 17. CDC, streaming, dual-write, and data drift

### 17.1. Snapshots + incremental changes are two separate paths

Live database migrations typically rely on:
- Initial bulk snapshots.
- CDC change events.
- Replay/backfill jobs.
- Transitional dual-writes.
- Cutover and rollback streams.

A target label policy passing on the initial snapshot can still break when **CDC v2 adds a new field** or a DLQ keeps raw events.

### 17.2. State machine keyed to schema/label versions

```text
SNAPSHOT_APPROVED
 → SNAPSHOT_STAGED
 → BASELINE_CLASSIFICATION_VERIFIED
 → CDC_SUBSCRIBED_WITH_SCHEMA_VERSION
 → CDC_LABEL_DRIFT_MONITORED
 → TARGET_RECONCILED
 → CUTOVER_READY
 → CUTOVER_ACTIVE
 → SOURCE_RESTRICTED
 → OLD_COPY_DECOMMISSION_REVIEW
```

When CDC lags, runs out of order, or mismatches policy versions: set `CUTOVER_READY=false`—never treat "topic running" as assurance.

### 17.3. CDC events require classification

Row-level events carry before/after images, delete tombstones, headers, and retry metadata. **Before-images** may hold sensitive fields stripped from current schemas. Downstream processors must verify event schemas/labels, retention, and delivery scope—never auto-public an event merely because its type is `DELETED`.

### 17.4. Dual-write mismatches

If source and target writes diverge in policy:
- Source masks pre-export while target ingests raw via direct APIs.
- Target tenant boundaries are wider.
- New nested fields lack labels in CDC.
- Delete events hit source while target lags.
- Logs record failure payloads.

Deploy **observed mismatch monitoring**, not unit tests alone.

### 17.5. Idempotency and replay

At-least-once delivery can write duplicate copies of an event. Use stable event refs and idempotent sinks, while avoiding erasing duplicate **actual transfers** from audits if multiple physical deliveries occurred. Distinguish logical operations from physical data deliveries.

### 17.6. Out-of-order deletions

An old update arriving post-delete can resurrect target records. Enforce ordering/version guards, tombstone semantics, and restoration/deletion ledgers. Even if a row resurrects briefly, classification and access controls must still hold; if purpose expired, accurate labels alone do not justify serving it.

## 18. Landing zones, quarantines, and temporary transformations

### 18.1. Landing zones are real destinations

An object bucket `migration-temp` holding raw data for 30 minutes is still a sensitive data store. Inventory:
- Access roles and network boundaries.
- Encryption/key owners.
- Classifications from input manifests.
- Object naming/metadata.
- Lifecycle TTLs/versioning/replication.
- Auditing and monitoring.
- Error/quarantine access.
- Location/regions and processors.
- Cleanup evidence.

### 18.2. Staging may require stricter labels than published targets

If raw `RESTRICTED` inputs transform into an approved `INTERNAL` aggregate, **landing and transformation states** remain `RESTRICTED`. Never project the final target label backward to relax pipeline security.

### 18.3. Quarantines are not infinite vaults

Quarantines need owners, TTLs, isolation, access approvals, auditing, secure deletion, and capacity tracking. Records failing classification must never be attached to download files/debug tickets for quick triage.

### 18.4. Temp indexes and warehouse materializations

Staging tables can be auto-snapshotted by warehouses. At decommission, inspect retention for:
- Query result caches.
- Materialized views.
- Temp jobs and checkpoints.
- Object versioning.
- Warehouse time travel.
- Replicas/backups.
- BI extracts and downstream notebooks.

If engine constraints prevent immediate purge, document residual copies and controlled expiry/restore policies.

### 18.5. Secret leaks via filenames

An object named `customer-name-email-dump.csv` leaks PII even with encrypted bytes. Enforce opaque job refs, omit signed URLs from logs, restrict listing/metadata, and ensure object paths themselves fit classification rules.

## 19. Warehouse, BI, and analytics destination classification

### 19.1. Warehouse tables vs presentation data products

A data lake raw zone may be `RESTRICTED`; the curated layer enforces purposes and field projections; BI charts show aggregates. Never stamp all of `analytics` as `INTERNAL` when layers serve vastly different data and audiences.

### 19.2. SQL views and underlying extracts

A dashboard displaying aggregated revenue with a "download underlying rows" button can leak raw emails. Classification reviews must test:
- Chart outputs.
- Drill-through queries.
- CSV/Excel downloads.
- API integrations.
- Notebook/SQL console access.
- Scheduled email reports.
- Cached extracts.

### 19.3. De-identification and cohort sizes

Regional aggregates covering 1–2 individuals leak identity. Classify outputs based on recipients, joinability with auxiliary data, and inference tests—never equate `GROUP BY` with an anonymization guarantee.

### 19.4. Data warehouse `CTAS`/copies

A sanitized view copied via `CREATE TABLE AS SELECT` into a new table can drop labels. Enforce dataset defaults + column metadata propagation plus **new-table discovery gates**; test actual engine behavior rather than assuming labels auto-propagate.

### 19.5. Export permissions and row counts

An analyst authorized to query small case samples is not automatically allowed bulk dataset exports. Data product releases verify effective permissions, projections, destinations, and file expiry, while auditing actual completed exports/links/downloads accurately.

### 19.6. BI semantic layers vs raw schemas

Business metric `active_customers` may aggregate data while row-level drilldowns remain personal. Classify both semantic metrics and underlying base sources—never let an approved report label weaken base table permissions.

## 20. Cloud-to-cloud, SaaS, AI, and external destinations

### 20.1. Cross-cloud classification mapping

Migrating from Platform A to B involves:
- Source tag taxonomies/versions.
- Target label primitives and engine limits.
- Target IAM identity mappings.
- KMS and storage encryption.
- Location and subprocessor differences.
- Audit/retention behavior.
- Backup and restore semantics.
- Data sharing/export APIs.
- Post-cutover verification.

When targets lack field-level labels, add compensating **views/isolated datasets/ABAC/output gates**; never mark full equivalence based solely on tag names.

### 20.2. SaaS constraints

A support SaaS may offer only "private/public" visibility instead of `CONFIDENTIAL`/`RESTRICTED`. Mapping needs explicit protective checks, contracts/vendor assurances, user access/deletion terms—not naive `RESTRICTED → PRIVATE` translation.

### 20.3. Vendor data-processing rights

Accurate target labels fail governance if SaaS providers use records for training/analytics outside approved purposes. Data owners and privacy/legal review instructions/legal contexts; security owners review effective access/copies; internal processor telemetry may remain **`UNVERIFIED`**.

### 20.4. AI/RAG destinations

AI pipelines span:
- Prompts/contexts holding source data.
- Tool retrieval/query responses.
- Chunks and embedding/vector stores.
- Model outputs and summaries.
- Evaluation/feedback/training datasets.
- Provider logs, caches/subprocessors.
- Local notebooks and generated export files.

Every artifact can retain source-linked data. Never treat embeddings as inherently anonymous; classify by linkability, provenance, use case, audience, and retention.

### 20.5. Model output labels can differ from input labels

Models can infer sensitive attributes (e.g., risk profiles) even from benign inputs. Thus **post-model output classification** requires policies/safe checks rather than just propagating input tags. System prompts saying "do not leak PII" never replace tool ACLs and server-side release gates.

### 20.6. Third-party internal copies require disclosing limits

If vendors omit verification for internal backups/retention, record assurance states/contractual terms/owners and `UNVERIFIED_VENDOR_COPY`; never declare all target copies classified/deleted from one API reply.

## 21. Unstructured, semi-structured, and multimedia data

### 21.1. Files and free text resist schema-only classification

Sources include:
- Support notes, email attachments, PDFs.
- OCR text from invoices/images.
- Customer-uploaded audio/video.
- Application event JSON and nested maps.
- Logs/exception messages.
- Rich-text docs and BI comments.
- Model prompts/responses and vector chunks.

A source column `body: TEXT` hides actual content classes. Destinations require **bounded classification policies** and purpose-scoped reviews—never upload raw files to unapproved third-party scanners just to "check sensitivity".

### 21.2. Container vs contained content

A PDF may carry an object-level tag while OCR outputs/thumbnails/metadata/titles hold distinct sensitive elements. Migrating only container objects without inventorying derived files breaks lineage.

### 21.3. Metadata is also data

Filenames, EXIF geolocation, document authors, OCR confidence scores, embedded links, PDF comments, and object tags can leak PII. Classify and minimize **metadata** at destinations alongside body bytes.

### 21.4. Quarantining unknown content

When unstructured files are unscannable:
- Label `UNKNOWN_REVIEW_REQUIRED` / conservative sensitivity.
- Store strictly in restricted areas with approved regions/KMS.
- Block publication to public CDNs/BI/AI indexes.
- Require manual or trusted scan reviews.
- Enforce TTLs and `evidenceRef` tracking.

### 21.5. OCR and AI enrichment

OCR/AI extraction generates text copies potentially exposing PII or health/financial details missing from document metadata. Destination field classifications must re-verify post-extraction, with processor logs/feedback sets governed.

### 21.6. Do not copy raw samples "for assurance"

Test with synthetic documents/files carrying known canary classes; for production content, balance need-to-know, authorized processing, minimal `evidenceRef` markers, and controlled reviews.

## 22. Target control equivalence: pre-cutover and post-cutover

### 22.1. Equivalent labels do not imply equivalent protection

Source supports cell-level masking while target supports only table-level ACLs. `CONFIDENTIAL → CONFIDENTIAL` matches in name yet cannot separate viewers allowed masked vs unmasked fields. Build **isolated datasets/views/column projections** or choose another target; risk/data owners must review gaps.

### 22.2. Verification table by control

| Control | Pre-cutover | Post-cutover |
|---|---|---|
| Classification | Mappings/current evidence & conflicts resolved | Actual target fields/objects hold current labels |
| AuthN/AuthZ | Target principals/JIT and tenant roles configured | Negative tests under real service roles |
| Field minimization | Output contract excludes forbidden fields | Captured queries/APIs/files match contract |
| Encryption/KMS | Keys, grants, transport/regions reviewed | Effective decrypt/restore permissions tested |
| Purpose/recipient | Source and target processing approved | Actual destinations/output shares audited |
| Retention | Target clocks, TTLs, holds reviewed | Cleanup jobs/copies/events verified |
| Monitoring | Safe event schemas and source health | Event delivery, source completeness, alert routing |
| Backup/DR | Vaults, regions, restore roles reviewed | Restore tests replay deletion/label policies |
| Rollback | Old source/permissions/copies scoped | Zero security downgrades on failback |
| Vendor/SaaS | Contracts/access/visibility documented | Assurances and known unknowns tracked |

### 22.3. Test with real principals

Testing a target masking view as admin fails to prove BI service-role behavior. Execute tests using matching authorized synthetic identities: carrier A, support A, analyst, backup admin, migration worker, and unauthorized actor B. Keep production credentials out of fixtures.

### 22.4. Distinguish policy configuration from enforcement

`RLS ENABLED` does not prove roles cannot bypass it; `KMS ENCRYPTED` does not rule out external grants; `RETENTION=30D` does not confirm cleanup jobs or copies. Evidence must bind **resource/config versions + runtime negative tests**.

### 22.5. Cutover requires no unresolved critical label gaps

If a `restricted` field lacks mapping or the target exposes a public share, maintain `HOLD_CUTOVER` per approved policy. Low-risk gaps may receive time-bound owner-tracked exceptions—never auto-`PASS`. Rejection/approval follows charter/risk authority rather than letting developers self-approve everything.

### 22.6. Revalidate upon rollback

Rolling back to legacy sources can discard label updates/new fields, restore old grants, or reopen legacy export paths. Rollback plans require **data-schema label diffs, legacy role audits, retention/deletion ledgers, logs, backups, and recipient access checks**.

## 23. Manifests, provenance, reconciliation, and evidence

### 23.1. Migration manifests are control-plane artifacts

A minimal manifest captures:
- Job/ref, actor/owner.
- Source/target asset refs and regions.
- Source snapshot watermark.
- Source schema/label policy versions.
- Transformation code digest.
- Target schema/classification policy versions.
- Field mappings/unknowns.
- Approved purposes/recipients.
- Expected counts/partitions.
- Batch object refs and integrity markers.
- Quarantine/failed shards.
- Retention/cleanup target refs.
- Evidence and approval refs.

### 23.2. Manifest example

```json
{
  "manifest_ref": "MIG-MANIFEST-TEST-018",
  "job_ref": "MIG-JOB-TEST-018",
  "source_asset_ref": "orders_v4",
  "source_snapshot_ref": "SNAP-TEST-018",
  "source_schema_version": "4",
  "source_label_policy_version": "CLASS-V3",
  "target_asset_ref": "delivery_warehouse_v3",
  "target_schema_version": "3",
  "target_policy_version": "CLASS-V5",
  "transform_digest_ref": "SHA256-TEST-SAFE-018",
  "approved_purpose_ref": "DELIVERY_ANALYTICS",
  "recipient_ref": "INTERNAL_APPROVED_WAREHOUSE",
  "mapped_fields": 24,
  "unknown_fields": 0,
  "restricted_field_mappings": 4,
  "quarantined_record_count": 0,
  "target_label_evidence_ref": "EVIDENCE-TEST-018",
  "publication_state": "NOT_PUBLISHED",
  "copy_cleanup_state": "PENDING",
  "classification_status": "REVIEW_REQUIRED"
}
```

This is a **synthetic manifest**. Hash/digest refs verify integrity only when genuinely computed and verified across the pipeline—listing `SHA256` inside a manifest does not certify data on its own.

### 23.3. Integrity and provenance

Prevent label tampering via:
- Trust roots in source catalogs/approved policies.
- Signed/validated job identities.
- Immutable or append-only manifest versions.
- Source schema and transform digests.
- Secure transport and target ingestion identities.
- System-validated approval signatures/authorities.
- Reconciling actual target objects/fields against manifests.

Never accept `classification=PUBLIC` from an untrusted JSON payload as grounds to downgrade.

### 23.4. Multi-level reconciliation

| Level | What it measures | What stays unproven |
|---|---|---|
| Row count | Rows per partition | Accurate fields/labels |
| Source↔target key map | Missing/duplicate business refs | Accurate access rights |
| Schema diff | Columns/types/nested paths | Non-sensitive content |
| Class mapping | Field/data product labels | Target IAM enforcement |
| Purpose/recipient | Approved processing chain | Vendor internal copy deletion |
| Effective access test | Allowed/denied identities | Immunity to future drift |
| Retention/copy manifest | Known cleanup targets | Global physical erasure |
| Telemetry health | Active sinks/events | Blind spots outside scope |

### 23.5. Equality does not hold across transformations

Aggregating 100 source records into 10 groups breaks row-count equality. Define expected transformation invariants (partitions, totals within tolerance, unique keys, privacy thresholds) plus separate **label/access assertions**.

### 23.6. Evidence metadata can be sensitive

Full table names, cloud account IDs, object paths, recipient names, and low-entropy PII hashes can reveal attack surfaces/identities. Enforce opaque references, RBAC, bounded retention, and audit-of-audit—never publish manifests behind open signed URLs.

## 24. YAML policy-as-code for Destination classification

### 24.1. Sample policy version

```yaml
policy_ref: DESTINATION_CLASSIFICATION_GATE_V4
policy_version: 4
state: ILLUSTRATIVE_ONLY
scope:
  migration_family_ref: shipping_data_migration
  source_schema_versions: [ORDER_V4, CUSTOMER_V3]
  destination_schema_ref: DELIVERY_WAREHOUSE_V3
  environments: [ISOLATED_TEST]
  target_regions: [APPROVED_REGION_TEST]
  target_recipient_refs:
    - INTERNAL_DISPATCH_TEST
classification:
  sensitivity_levels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  source_unknown_label: QUARANTINE
  new_target_field: REVIEW_REQUIRED
  derived_data: REEVALUATE_CONTEXT_AND_LINEAGE
  label_downgrade:
    require_approved_declassification_ref: true
    require_version_bound_output_tests: true
    no_automatic_downgrade_for_masking: true
  stage_label_floor: PRESERVE_INPUT_PROTECTION
  label_conflict: FAIL_RELEASE
  categories:
    - PERSONAL_CONTACT
    - FINANCIAL
    - CREDENTIAL
    - LINKABLE_IDENTIFIER
    - BEHAVIORAL_DERIVED
mapping:
  require_source_target_field_trace: true
  require_transform_digest: true
  require_source_schema_version: true
  reject_unmapped_nested_paths: true
target_security:
  require_effective_iam_review: true
  require_tenant_scope_test: true
  require_field_projection_test: true
  require_target_kms_grant_review: true
  require_safe_audit_test: true
  require_retention_and_copy_map: true
  require_destination_purpose_approval: true
cutover:
  missing_critical_evidence: HOLD
  failed_negative_test: HOLD
  policy_version_mismatch: HOLD
  open_unclassified_field: HOLD
  allow_exception_only_by_authorized_risk_process: true
  revalidate_after_restore_or_rollback: true
evidence:
  owner_ref: data_security_governance
  reviewer_ref: appointed_security_officer
  data_owner_ref: delivery_data_owner
  privacy_legal_ref: privacy_legal_review_if_required
  tracking_ref: MIGRATION_RISK_REGISTER_TEST
```

This is **not native syntax for any cloud provider/ETL framework**, only a contract model. Runtime evaluators must implement enforcement, trusted identities, deny precedence, logging, and tests.

### 24.2. Deny precedence

An "allow bulk export" exception must never override:
- Wrong tenant/object scope.
- Unknown restricted fields.
- Unapproved recipients/regions.
- Expired consent/purpose approvals per policy.
- Active incident freezes.
- Broken KMS/access boundaries.

Real systems must constrain authorized exceptions to explicitly adjustable rules—never offer a wildcard `ignore_all_errors`.

### 24.3. Policy migration versioning

Whenever source schemas, target policies, or ETL transform code change:
- Invalidate stale mapping approvals.
- Re-run synthetic tests.
- Diff fields/categories.
- Review target IAM/recipients/retention.
- Update manifests/evidence.
- Hold release while critical unknowns persist.

### 24.4. Authority vs data labels

Security reviewers validate security control criteria; business owners decide purposes; privacy/legal define obligations; risk authorities grant exceptions per charter. Never let ETL jobs inject `approved_declassify=true`.

## 25. SQL: verifying mappings and classification coverage

### 25.1. Illustrative DDL

```sql
-- Conceptual PostgreSQL schema in isolated test environment.
-- Production requires immutable evidence/versioned snapshots,
-- authorization, retention, schema qualification and migrations.
CREATE TABLE migration_field_mapping (
    mapping_ref text PRIMARY KEY,
    job_ref text NOT NULL,
    source_field_ref text NOT NULL,
    target_field_ref text NOT NULL,
    transform_ref text NOT NULL,
    source_label_ref text,
    target_label_ref text,
    classification_evidence_ref text,
    mapping_state text NOT NULL,
    policy_version text NOT NULL,
    validated_at timestamptz
);

CREATE TABLE migration_target_fields (
    job_ref text NOT NULL,
    target_field_ref text NOT NULL,
    eligible_for_release boolean NOT NULL DEFAULT true,
    PRIMARY KEY (job_ref, target_field_ref)
);

CREATE INDEX idx_migration_mapping_target
  ON migration_field_mapping(job_ref, target_field_ref);
```

A target field can draw from multiple sources; the mapping table permits multiple `source_field_ref` rows per target. In simple joins, prevent **multiple source rows** from inflating the denominator.

### 25.2. Querying target fields lacking a `PASS` mapping

```sql
-- :job_ref and :as_of are trusted scope/as-of parameters.
SELECT
    t.job_ref,
    t.target_field_ref,
    CASE
      WHEN EXISTS (
        SELECT 1
        FROM migration_field_mapping m
        WHERE m.job_ref = t.job_ref
          AND m.target_field_ref = t.target_field_ref
          AND m.mapping_state = 'VERIFIED_CURRENT'
          AND m.classification_evidence_ref IS NOT NULL
          AND m.validated_at IS NOT NULL
          AND m.validated_at <= :as_of
      ) THEN 'HAS_CURRENT_MAPPING_EVIDENCE'
      ELSE 'UNKNOWN_OR_UNVERIFIED'
    END AS mapping_status
FROM migration_target_fields t
WHERE t.job_ref = :job_ref
  AND t.eligible_for_release = true;
```

**Limitation:** `EXISTS` proves **at least one valid mapping row exists**, not that **all source contributions feeding that target field were reviewed**. Multi-source joins demand complete mapping checks, source lineage completeness, and policy comparisons prior to cutover. `VERIFIED_CURRENT` must originate from trusted evaluation rather than hand-entered text.

### 25.3. Coverage across the target schema population

```sql
WITH eligible AS (
    SELECT DISTINCT target_field_ref
    FROM migration_target_fields
    WHERE job_ref = :job_ref
      AND eligible_for_release = true
),
verified AS (
    SELECT DISTINCT m.target_field_ref
    FROM migration_field_mapping m
    WHERE m.job_ref = :job_ref
      AND m.mapping_state = 'VERIFIED_CURRENT'
      AND m.classification_evidence_ref IS NOT NULL
      AND m.validated_at <= :as_of
)
SELECT
    COUNT(*) AS eligible_target_fields,
    COUNT(*) FILTER (
      WHERE v.target_field_ref IS NOT NULL
    ) AS fields_with_evidence,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COUNT(*) FILTER (
          WHERE v.target_field_ref IS NOT NULL
        ) / COUNT(*), 2
      )
    END AS evidence_coverage_pct
FROM eligible e
LEFT JOIN verified v
  ON e.target_field_ref = v.target_field_ref;
```

This coverage formula applies strictly to **referenced target fields in inventory** and the `verified` predicate, without guaranteeing unobserved nested/dynamic fields outside the discovered frame. Pair with source health/schema drift and never turn `0/0` into `100%`.

### 25.4. SQL queries do not verify effective target IAM

Passing label mapping checks neither verifies RLS, cloud ACLs, KMS grants, BI downloads, recipient contracts, nor retention. Dedicated tests are needed; never make a single coverage figure the sole cutover authorization.

### 25.5. Target data-class conflicts

When two distinct source classifications feed one target field, evaluate union categories and transformation semantics rather than grabbing an arbitrary first row via `LIMIT 1`. Conflicts must generate `REVIEW_REQUIRED`, never disappear behind alphabetical `MAX(label_name)`.

### 25.6. Structured vs unstructured metadata

Dynamic JSON keys, file attachments, and AI outputs may lack rows in `migration_target_fields`. Populate those scopes via producer contracts/runtime discovery with quarantine fallbacks—never declare enterprise-wide 100% coverage from a static SQL table.

## 26. Java/Spring Boot: destination classification decisions

### 26.1. Defining stateful outcomes

```java
enum TargetClassDecision {
    KEEP_OR_RAISE,
    APPROVED_DECLASSIFICATION,
    HOLD_UNKNOWN_SOURCE_LABEL,
    HOLD_UNMAPPED_TARGET_FIELD,
    HOLD_UNAPPROVED_RECIPIENT,
    HOLD_POLICY_VERSION_MISMATCH,
    HOLD_MISSING_EVIDENCE
}

record FieldLineage(
    String sourceFieldRef,
    String targetFieldRef,
    String transformRef,
    String sourceSensitivity,
    String targetSensitivity,
    String categorySetRef
) {}

record MigrationContext(
    String jobRef,
    String sourceSchemaVersion,
    String targetSchemaVersion,
    String policyVersion,
    String purposeRef,
    String recipientRef,
    String tenantScopeRef
) {}
```

### 26.2. Evaluator accepts strictly trusted context

```java
public TargetClassDecision evaluate(
    TrustedMigrationPrincipal principal,
    MigrationContext ctx,
    FieldLineage field
) {
    // Authoritative registries, not labels submitted by an untrusted caller.
    if (!migrationAuthority.allowed(principal, ctx)) {
        return TargetClassDecision.HOLD_MISSING_EVIDENCE;
    }
    if (!schemaRegistry.currentAndCompatible(ctx)) {
        return TargetClassDecision.HOLD_POLICY_VERSION_MISMATCH;
    }
    if (!sourceLabelRegistry.verified(field.sourceFieldRef())) {
        return TargetClassDecision.HOLD_UNKNOWN_SOURCE_LABEL;
    }
    if (!targetSchema.knownTargetField(field.targetFieldRef(), ctx)) {
        return TargetClassDecision.HOLD_UNMAPPED_TARGET_FIELD;
    }
    if (!recipientRegistry.approvedForPurpose(ctx)) {
        return TargetClassDecision.HOLD_UNAPPROVED_RECIPIENT;
    }
    if (!labelPolicy.matchesRequiredProtection(field, ctx)) {
        if (!declassificationRegistry.approvedAndVersionBound(
                principal, field, ctx)) {
            return TargetClassDecision.HOLD_MISSING_EVIDENCE;
        }
        return TargetClassDecision.APPROVED_DECLASSIFICATION;
    }
    return TargetClassDecision.KEEP_OR_RAISE;
}
```

This Java code is **illustrative pseudocode**: service interfaces, exceptions, source/target value comparisons, and transaction semantics remain unimplemented. In particular, **approved declassification does not authorize data movement** while IAM/tenant/purpose/retention/recipient release gates still fail.

### 26.3. Independent cutover gate

```java
public boolean readyForCutover(
    TrustedMigrationPrincipal actor,
    MigrationContext ctx
) {
    return authority.canRequestCutover(actor, ctx)
        && manifest.currentAndComplete(ctx)
        && classification.allFieldsVerified(ctx)
        && authorization.targetNegativeTestsPass(ctx)
        && encryption.effectiveGrantsReviewed(ctx)
        && retention.copyAndRestorePlanVerified(ctx)
        && telemetry.safeAndHealthy(ctx)
        && approval.currentForExactTargetScope(ctx)
        && reconciliation.businessAndSecurityPass(ctx);
}
```

A composite boolean at cutover helps halt unsafe switches, yet requires **structured reasons, evidence, and priorities** rather than storing a lone `true` as proof. Revalidate if target grants/schemas shift between checks and switchover; bind cutover transactions and approval windows appropriately.

### 26.4. Fail closed at release boundaries

If source metadata is missing, hold data inside restricted targets/staging without publishing, or reject per risk. Never let exception handlers catch failures and assign `PUBLIC` or `ALLOW`.

### 26.5. Example Java test

```java
// JUnit-style pseudocode: fixtures and services are test doubles.
@Test
void unknownSourceLabelCannotBePublished() {
    var ctx = syntheticMigrationContext("SCHEMA_V4", "TARGET_V3");
    var field = syntheticField("source.notes", "target.notes");
    sourceLabelRegistry.stubUnknown("source.notes");

    var result = evaluator.evaluate(trustedTestPrincipal(), ctx, field);

    assertEquals(
        TargetClassDecision.HOLD_UNKNOWN_SOURCE_LABEL,
        result
    );
    assertFalse(targetPublisher.hasPublished("target.notes"));
}
```

Unit tests do not prove production readiness; run integration tests against actual IAM/DB/warehouse/object-storage policies in isolated environments, keeping real PII out of fixtures.

## 27. Metrics, evidence quality, and destination classification reporting

### 27.1. Minimum metrics

| Metric | Definition | What must not be inferred |
|---|---|---|
| Destination field mapping coverage | Verified target fields / eligible known target fields | Unknown dynamic fields may still exist |
| Classification preservation coverage | Outputs assessed per lineage/policy / required outputs | Does not yet prove target IAM |
| Sensitive category mapping completeness | Required category/field mapping pass count | Does not self-confirm legal purpose |
| Unclassified target fields | Count by risk tier | Unknown must not equal public |
| Data product publication compliance | Published products meeting all release gates / published in-scope products | Gate health requires evidence |
| Target IAM verification | Target roles/scopes with current tests / due roles | Untested admin paths remain uncovered |
| Staging/landing copy coverage | Known staging outputs tracked / expected outputs | Source manifests may be incomplete |
| Copy cleanup verified | Named targets with valid cleanup evidence / due targets | Does not prove vendor internal copies |
| CDC label drift | Unknown/mismatched fields/events by schema version | Count alone is not data leak proof |
| Quarantine backlog | Count/age by owner and data class | Quarantine still stores data |
| Source/target audit health | Healthy sources / expected sources | Zero events ≠ zero access |
| Open declassification approvals | Pending/expired decisions | Approved ≠ controls `PASS` |
| Target processor/region mismatches | Verified deviations | Missing source lowers confidence |
| Rollback verification | Current label/IAM/deletion tests per rollback path | Happy-path tests do not cover failure |

### 27.2. Denominators can shift

When a schema adds 10 unreviewed nested target fields, coverage drops from 100% to 80%. This can reflect **better discovery**, not merely data quality regression. Reports need target schema population snapshots, source health, and added/removed fields.

### 27.3. Separated statuses

```text
PASS_CURRENT
FAIL_POLICY
UNKNOWN_LABEL
UNSCANNABLE
STALE_EVIDENCE
QUARANTINED
EXCEPTION_ACCEPTED_WITH_EXPIRY
NOT_IN_SCOPE_APPROVED
```

Never convert exceptions/unknowns into `PASS` to make KPIs green. A field carrying the right label while effective target IAM fails must still `FAIL` the separate control gate.

### 27.4. Data quality and governance dashboard

Dashboards should surface:
- Source/target product mappings.
- Schema/label policy versions.
- Classification coverage by data class.
- Open unknown/critical fields.
- Purpose/recipient/region approval status.
- Effective target IAM/KMS tests.
- Staging/backup/vendor copy statuses.
- CDC freshness/out-of-order events.
- Quarantine and cleanup backlogs.
- Cutover hold reasons.
- Evidence timestamps/owners.

### 27.5. Risk-weighted metrics

One unmapped `restricted` field can be far graver than 100 fully mapped `public` fields. Never report solely a 99% average coverage. Highlight **critical unmapped counts and impacted data products**. Risk weights must be approved/versioned rather than lowering `UNKNOWN` weights to look pretty.

## 28. Governance: RACI, approvers, and accountability

### 28.1. Migration roles

| Role | Primary responsibility |
|---|---|
| Data owner | Purpose, necessity, categories/sensitivity tiers, recipients |
| Data steward | Catalogs, lineage, field mappings, evidence |
| Migration tech lead | Plan/cutover/reconciliation, rollout and rollback |
| Source system owner | Source schemas, access, snapshots, and retention |
| Target platform owner | Effective IAM/KMS/RLS, target storage/backups/logs |
| Security officer | Control criteria, risk reviews, policy drift, test evidence |
| Privacy/legal | Transfer/processor/data subject obligations by context |
| Vendor/processor manager | Contracts, subprocessors, copies, deletion assurances |
| SOC/incident commander | Detection/triage/containment coordination |
| Risk authority | Exception acceptance within delegated appetite |
| Independent QA/assurance | Negative tests and control validation |

### 28.2. Sample RACI

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Source data classification | Source/data owner | Steward | Security/privacy |
| Target classification mapping | Target data-product owner | Migration engineer/steward | Security/privacy |
| Derived-data declassification | Authorized data/risk authority | Owner submits, independent verifier tests | Security/privacy |
| Target IAM/KMS configuration | Platform control owner | Cloud/DB engineering | Security |
| Data recipient/purpose approval | Business data owner per governance | Product/vendor manager | Security/privacy/legal |
| Migration run and recon | Migration lead | ETL operators | Source/target owners |
| Cutover decision | Named release/cutover authority | Migration lead prepares evidence | Data owner, security, privacy |
| Retention/deletion migration | Data lifecycle owner | Platform/data engineering | Legal/privacy/security |
| Incident containment | Incident commander | SOC/platform | Data owner/privacy/security |
| Copy cleanup/rollback verification | Lifecycle/recovery owner | Operators, assurance tester | Security/legal |

In real companies, split decisions finely enough to assign one clear **A per decision**—never adopt this table as pre-approved corporate bylaws.

### 28.3. Declassification is not a "security shortcut"

If an ETL engineer wants to lower `RESTRICTED → PUBLIC` for BI upload, require data owner/principled justification, approved policy, tests, privacy/legal involvement where applicable, and separate authority. Never let implementers request–approve–verify themselves.

### 28.4. Exception lifecycle

Exceptions must be scoped:
- Source/target refs, fields/classes.
- Actors/workloads and recipients.
- Purpose, location, retention.
- Transform version and evidence.
- Approval authority, risk, expiry.
- Compensating controls.
- Change triggers and revocation.
- Post-exception copy cleanup.

`accepted_risk` does not equal `classification_verified`.

### 28.5. Governance for cutover

Release criteria may block cutover when source labels are unknown, target IAM is untested, or backup regions fail policy. When availability trade-offs arise, escalate to proper risk/cutover authorities—never hide gaps by editing catalog text.

## 29. Threat modeling for Destination classification

### 29.1. Trust boundaries

- Source DB → extractor worker.
- Extractor → landing object storage.
- Staging → transform code.
- Transform → target schema/catalog.
- Target storage → BI/API/SQL clients.
- Warehouse → SaaS/AI processors.
- Target → backup/DR/restore.
- Job → logs/monitoring/support tickets.
- Source/target IAM → delegated human/vendor roles.
- Approval registry → runtime policy engine.

### 29.2. Typical threat scenarios

| Threat | Attack/failure mode | Control/verification |
|---|---|---|
| Label spoofing | Producer sends `PUBLIC` on a restricted row | Trusted label source and policy |
| Schema drift | Nested PII key omitted from mapping | Unknown field quarantine |
| Confused deputy | ETL uses admin role to write public bucket | Destination + identity checks |
| Tenant mixup | Wrong partition key mixes tenant customers in target | Server-verified tenant/negative tests |
| Data laundering | Encoded/encrypted export treated as non-sensitive | Classification by provenance |
| Declassification abuse | Single flag bypasses reviewer | Versioned authorized decisions |
| Log leakage | Failed rows dump raw personal data | Safe audit/restricted evidence |
| Privileged bypass | Target DB owner ignores RLS | Effective role tests |
| Snapshot sharing | Backup copied to external account | IAM/KMS/control-plane alerts |
| Re-identification | Small-cell aggregate proves linkable | Output context review |
| CDC replay | Old update revives deleted subject | Ordering/tombstone ledger |
| Stale approvals | New schema inherits old `PUBLIC` status | Version-bound cutover gate |
| Processor drift | AI provider location/model usage changed | Recipient/purpose review |
| Shadow copy | Uninventoried BI notebook export | Object/endpoint/consumer inventory |
| Rollback downgrade | Legacy source roles remain overly broad | Failback revalidation |

### 29.3. Threats go beyond malicious attackers

A developer forgetting target labels, a DLP false negative, or marketing reusing a data product outside purpose all generate risk. Threat modeling covers **accidents and governance drift**.

### 29.4. Threat severity tracks capability and evidence

An unapproved snapshot share is a control-plane exposure; it **does not prove** plaintext was decrypted. A raw CSV downloaded by an external principal carries distinct transfer evidence. Risk assessments must separate potential from confirmed states.

### 29.5. Defense-in-depth

Strong policy mappings cut mistakes, yet still require:
- Pre-commit schema/contract gates.
- Runtime source-level authorization.
- Quarantine/landing isolation.
- Target IAM/RLS/KMS.
- DLP/exports/safe logging.
- Copy/retention/deletion governance.
- Continuous drift and incident response.

## 30. Incident runbook when destination data is misclassified

### 30.1. Triggers

- An unknown restricted field gets published.
- A table/view tagged `PUBLIC` contains personal data.
- External object ACLs expose raw extracts.
- A SaaS/AI provider receives records beyond approved purposes.
- A target role bypasses tenant/field boundaries.
- Raw records appear in migration debug logs.
- Cross-region/cross-account backup snapshots occur unreviewed.
- Deleted subjects reappear post-CDC replay/restore.
- A declassification approval was spoofed/expired.
- Persistent source/target label catalog drift.

### 30.2. Evidence states

| State | Interpretation |
|---|---|
| `MISCLASSIFICATION_SUSPECTED` | Unverified signal |
| `TARGET_LABEL_MISMATCH_CONFIRMED` | Confirmed wrong label per policy in scope |
| `TARGET_ACCESS_POLICY_GAP_CONFIRMED` | Permissions diverge from intended controls |
| `READ_CONFIRMED_IN_SCOPE` | Access evidence from source within scope |
| `FILE_EXPORT_CONFIRMED` | Export file generated |
| `DOWNLOAD_CONFIRMED` | Source logged transfer |
| `SNAPSHOT_SHARE_CONFIRMED` | Control-plane share event |
| `EXTERNAL_COPIES_UNVERIFIED` | Lacks evidence across all copies |
| `REMEDIATED_WITH_VERIFIED_SCOPE` | Controls fixed/tested in scope |
| `CLOSED_WITH_GAPS` | Case closed with tracked unknowns/owners |

Never assert `EXFILTRATION_CONFIRMED` solely from a wrong label; transfer/disclosure evidence is required.

### 30.3. Eight response steps

1. **Validate:** Verify data classes, source/target schemas, label mappings, transform versions, and evidence-source health.
2. **Contain:** Hold publication, lock down target ACLs/exports, revoke unapproved recipients; avoid blindly wiping DR/forensic evidence.
3. **Scope:** Inventory affected fields, tenants, safe row counts, data products, staged files, logs, backups, and BI/SaaS/AI copies.
4. **Confirm access/transfers:** Reconcile IAM/cloud/DB/object logs; separate observed from unknown.
5. **Assess obligations:** Data owners, security, privacy/legal, and vendor managers assess impact.
6. **Correct:** Fix labels **and actual controls**, fields/projections, KMS, recipients, and retention; remediate copies.
7. **Test:** Synthetic negative regressions across API/SQL/CDC/restore/BI exports.
8. **Close with evidence:** Per-target verification, change triggers, due dates, unknown recipients, and residual risk.

### 30.4. Runbook flow

```mermaid
flowchart TD
    A[Destination classification mismatch alert] --> B[Verify lineage/schema/label evidence]
    B --> C{Sensitive data already published?}
    C -->|No| D[Keep quarantined and fix mapping]
    C -->|Yes or unknown| E[Contain unsafe access/export]
    E --> F[Scope targets, tenants, copies and recipients]
    D --> F
    F --> G[Security/privacy/data owner assessment]
    G --> H[Fix target labels and effective controls]
    H --> I[Replay synthetic negative tests]
    I --> J[Verify copy cleanup/retention and source health]
    J --> K[Close evidence with unknowns and follow-ups]
```

### 30.5. Renaming a label does not undo exposure

If a target published a raw file publicly, flipping the catalog from `PUBLIC → RESTRICTED` does not claw back downloaded files. Revoke links/grants, rotate exposed secrets, contact processors, track downloaded copies/deletion requests, and document what remains unknown.

### 30.6. Do not spawn extra copies while investigating

Never paste raw customer CSVs into incident tickets; use safe manifests, field/class refs, counts, object IDs, and controlled evidence vaults. Responders view raw payloads only under need-to-know/approval/retention.

## 31. Risk register: 60 Destination classification scenarios

The items below are **hypothetical design and training scenarios**, not confirmed vulnerabilities in any workspace. Each risk needs a business/data owner, classification source, destination, actual/potential impact, controls, evidence, remediation, and review state.

### 31.1. Mapping, labels, lineage, and transformations

| ID | Scenario | Primary flaw | Controls to verify |
|---|---|---|---|
| **DC-R01** | Source `RESTRICTED`, target defaults `PUBLIC` | Unsafe default label | Unknown/strict target gate |
| **DC-R02** | Source label uses unfamiliar taxonomy and gets dropped | Incomplete mapping | Versioned taxonomy mapping |
| **DC-R03** | Table holds sensitive field yet target only stamps table `INTERNAL` | Field inheritance gap | Column/nested labels |
| **DC-R04** | New nested JSON field lacks mapping | Schema drift | Unknown field detection |
| **DC-R05** | Renamed field breaks lineage | Alias/version mismatch | Canonical refs and transform digest |
| **DC-R06** | Source label stale 1 year yet ETL treats as current | Evidence freshness | Source reviews and TTLs |
| **DC-R07** | ETL self-asserts `declassified=true` | Untrusted authority | Verified approval registry |
| **DC-R08** | Joining behavior + customer identities | Derived profile risk | Context-dependent reclassification |
| **DC-R09** | 1-person cohort aggregate published `PUBLIC` | Inference | Cohort/differencing review |
| **DC-R10** | Hashed phone treated as anonymous | Dictionary/linkability | Pseudonymization assessment |
| **DC-R11** | Tokenized data sits beside lookup key at target | Re-identification path | Mapping service/key controls |
| **DC-R12** | Masking enforced only in UI post-migration | Raw server output | Actual projection tests |
| **DC-R13** | Raw staging adopts sanitized output's label | Intermediate downgrade | Preserve input protection |
| **DC-R14** | Object filename contains email | Metadata PII missed | Object name sanitization |
| **DC-R15** | Fresh OCR output reveals PII while source tag says `INTERNAL` | Derived content | Re-inspect post-transform outputs |

### 31.2. Identity, purpose, target controls, and platform mapping

| ID | Scenario | Primary flaw | Controls to verify |
|---|---|---|---|
| **DC-R16** | Target DB label accurate, `all-analysts` reads everything | IAM gap | Effective role/field tests |
| **DC-R17** | RLS constrains analysts yet admin bypasses | Privilege exception | Privileged query path tests |
| **DC-R18** | Target drops tenant key | Cross-tenant mixing | Verified tenant provenance |
| **DC-R19** | Carrier A reads Shipment B post-cutover | Recipient scope | Object/assignment authorization |
| **DC-R20** | KMS admin self-decrypts/restores backups | Capability chain | SoD and grant reviews |
| **DC-R21** | Cloud B lacks field masking present on Cloud A | Target capability mismatch | Compensating views/dataset split |
| **DC-R22** | Source collected for delivery, target trains AI | Purpose creep | Owner/legal/recipient review |
| **DC-R23** | Target region outside approved footprint | Residency mismatch | Region/transfer registry |
| **DC-R24** | SaaS vendor holds unobservable internal backups | Visibility gap | Vendor assurance/`UNVERIFIED` |
| **DC-R25** | BI downloads underlying rows from aggregate chart | Output path | Export/BI tests |
| **DC-R26** | v2 declass approval applied to v3 schema | Stale decision | Version-bound approvals |
| **DC-R27** | Approved ETL exports to brand-new bucket | Destination drift | Actual target allowlist |
| **DC-R28** | Backup role opens public object share | Control-plane flaw | Cloud IAM/KMS/share alerts |
| **DC-R29** | Target processor uses cross-border remote support | Hidden location | Remote recipient assessment |
| **DC-R30** | Data catalog `PASS` while target ACL undeployed | Paper control | Runtime IAM verification |

### 31.3. Streaming, copies, logs, and lifecycle

| ID | Scenario | Primary flaw | Controls to verify |
|---|---|---|---|
| **DC-R31** | CDC initial snapshot differs from event schema | Two-mode drift | Snapshot/CDC contracts |
| **DC-R32** | CDC before-image carries restricted field | Hidden payload | Event classification review |
| **DC-R33** | Consumer DLQ keeps raw failed rows | Secondary store | DLQ IAM/TTL/labels |
| **DC-R34** | Retries spawn duplicate temp export files | Duplicate copies | Object copy inventory |
| **DC-R35** | Out-of-order update revives deleted subject | Lifecycle ordering | Tombstone/version protection |
| **DC-R36** | Old snapshot restores previously deleted data | Restore state | Deletion ledger reconciliation |
| **DC-R37** | Source deleted yet landing stays live | Cleanup gap | Per-target expiry verification |
| **DC-R38** | Warehouse time travel retains dropped raw fields | Hidden retained copy | Product retention semantics |
| **DC-R39** | Object versioning holds raw files post-delete | Versioned copy | Object lifecycle policies |
| **DC-R40** | App log prints full rejected JSON | Raw telemetry leak | Safe reason codes/quarantines |
| **DC-R41** | Signed URL pasted into migration ticket | Bearer leak | Restricted evidence refs |
| **DC-R42** | Source retention clock reset to ingest time | Retention extension | Original clock preservation |
| **DC-R43** | CI/dev snapshot pulls production data | Nonproduction leak | Synthetic-first/provenance gates |
| **DC-R44** | AI vector store copy lacks retention | Derived lifecycle | Vector index inventory |
| **DC-R45** | Vendor deletion ACK logged as all copies verified | Overclaim | Per-copy evidence states |

### 31.4. Governance, measurement, QA, and incidents

| ID | Scenario | Primary flaw | Controls to verify |
|---|---|---|---|
| **DC-R46** | Row counts match, labels wrong | Quality-only gate | Security classification checks |
| **DC-R47** | SQL `JOIN` multiplies mappings yielding >100% coverage | Duplicate denominator | Canonical target field counts |
| **DC-R48** | Unmapped fields dropped from coverage denominator | Denominator gaming | Keep unknowns in eligible set |
| **DC-R49** | Source label scanner down, cached `PASS` still ships | Stale evidence | Source health and expiry |
| **DC-R50** | Target scanner cannot parse nested keys | Capability gap | Runtime contract discovery |
| **DC-R51** | High-risk missing field buried in 99% average KPI | Metric gaming | Critical gap list |
| **DC-R52** | Cutover executes positive tests only | False confidence | Negative IAM/field/tenant tests |
| **DC-R53** | Wildcard exception spans all recipients | Overbroad approval | Narrow scoped expiring exceptions |
| **DC-R54** | ETL implementer self-approves declassification | SoD gap | Independent authority |
| **DC-R55** | Rollback brings back old broad grants | Failback downgrade | Rollback security replay |
| **DC-R56** | Unknown vendor internal copies reported as zero | Evidence limitation | Explicit `UNVERIFIED` |
| **DC-R57** | Incident fixes label without revoking public ACL | Incomplete remediation | Effective controls and downloads |
| **DC-R58** | Label mismatch alert declared confirmed exfiltration | Evidence overstatement | Separate transfer states |
| **DC-R59** | Synthetic test sends fake tokens to prod vendor | Test safety | Sandbox/network egress denial |
| **DC-R60** | Report declares "100% secure migration" omitting backups/AI | Global overclaim | Scoped evidence and unknowns |

### 31.5. Sample risk case

```yaml
risk_ref: DC-RISK-TEST-018
state: NEEDS_VERIFICATION
asset_ref: shipping_warehouse_target_v3
source_asset_ref: orders_source_v4
data_categories:
  - PERSONAL_CONTACT
  - LINKABLE_IDENTIFIER
hypothesis:
  mismatch: tenant_scope_not_preserved
  possible_impacts:
    - unauthorized_cross_tenant_read
    - wrong_recipient_export
    - untracked_warehouse_copy
controls:
  preventive:
    - immutable_source_tenant_provenance
    - tenant_target_mapping_review
    - target_row_level_authorization
  detective:
    - synthetic_two_tenant_negative_tests
    - source_target_partition_reconciliation
    - target_label_and_role_audit
  corrective:
    - hold_publish
    - quarantine_and_fix_mapping
    - revoke_affected_grants
owners:
  business_data: delivery_data_owner
  migration: migration_tech_lead
  security: security_officer
  privacy: privacy_reviewer_if_required
evidence:
  test_ref: DC-T051
  observed_state: PENDING
review_triggers:
  - schema_change
  - target_role_change
  - new_recipient_or_region
status: illustrative_only
```

This is a **risk hypothesis**; do not declare actual cross-tenant exposure without testing/auditing. When an event/incident occurs, document verified scope and actual outcomes separately.

### 31.6. Prioritizing remediation

Prioritize:
1. `Restricted` source data published at target with downgraded labels.
2. Broken tenant/object/recipient effective authorizations.
3. Unknown external regions/processors/AI pipelines.
4. Raw landing/log/copy lifecycle gaps.
5. CDC/deletion/rollback data resurrection.
6. Unscannable high-risk fields and privileged KMS backup paths.
7. Metric/source-health integrity.

This ordering does not replace risk scoring tailored to specific data, actual exposure, and business impact.

## 32. Case study: migrating Customer/Shipment to a multi-tenant cloud warehouse

### 32.1. Synthetic context

A delivery platform includes:
- Source PostgreSQL `orders`, `customers`, `shipments`.
- Spring Boot APIs serving delivery and support.
- CDC Kafka streams for order/shipment updates.
- Redis caches, search indexes, and DLQs.
- Cloud object storage acting as landing.
- Target cloud warehouse for analytics.
- A BI dashboard and scheduled exports.
- Carrier SaaS and support SaaS.
- AI support assistant with retrieval/vector store.
- Backup/DR snapshots, KMS, and object versions.
- CI/test data factories.

Goal: migrate analytics warehouse from legacy to new system while **preserving labels, purposes, tenant boundaries, and retention**.

### 32.2. Example source inventory

| Field | Category | Source sensitivity | Intended target |
|---|---|---|---|
| `customer.id` | `LINKABLE_IDENTIFIER` | `CONFIDENTIAL` | Tokenized join ref |
| `customer.email` | `PERSONAL_CONTACT` | `CONFIDENTIAL` | Exclude from weekly KPI |
| `customer.phone` | `PERSONAL_CONTACT` | `CONFIDENTIAL` | Assigned-delivery view only |
| `customer.address` | `PERSONAL_ADDRESS` | `CONFIDENTIAL` | Carrier projection only |
| `order.total_amount` | `FINANCIAL` | `CONFIDENTIAL` | Aggregate band/revenue |
| `order.payment_token` | `FINANCIAL_TOKEN` | `RESTRICTED` | Not migrated |
| `shipment.route` | `OPERATIONS` | `INTERNAL` | Warehouse ops |
| `support.private_note` | `UNSTRUCTURED_UNKNOWN` | `RESTRICTED_PENDING_REVIEW` | Quarantine |
| `tenant_id` | `TENANT_SCOPE` | `SECURITY_METADATA` | Verified access policy |
| `order.completed_at` | `LIFECYCLE` | `INTERNAL` | Retention clock |

### 32.3. Defective initial baseline

1. Warehouse schema holds only table-level `INTERNAL` labels.
2. ETL uses generic `SELECT *`.
3. `support.private_note` was added after mapping approval.
4. An anonymous target SQL role holds read access across the whole table.
5. BI report includes a button to export underlying rows.
6. `tenant_id` transforms into `NULL` for several records.
7. Target retention anchors on `load_time` instead of source event time.
8. Landing bucket enables infinite object versioning.
9. Migration worker logs raw failed rows.
10. Kafka DLQ holds personal fields in before-images.
11. KMS decrypt grant opened to support admin.
12. Carrier integration forwards full notes to the vendor.
13. AI vector store indexes raw support summaries.
14. Target backup region sits outside approved footprints.
15. Rollback runbook says only "switch DNS back", skipping IAM/labels checks.
16. Vendor processor internal copies lack evidence.
17. Dashboard claims 100% migration success from row counts.
18. Security reviewer lacks source label confidence metadata.

### 32.4. Step 1 — splitting destination data products

| Product | Output data | Classification policy |
|---|---|---|
| Raw restricted landing | All approved extract fields (never auto-adding forbidden ones) | Preserve source sensitivity, restricted access |
| Delivery operational view | Assigned shipments/contact fields | `CONFIDENTIAL` + tenant/case + carrier scope |
| Weekly KPI | Weekly/regional aggregates | Assess derived risk prior to potential downgrade |
| Support search | Authorized case notes | `RESTRICTED`, private/tenant scopes |
| BI dashboard | Approved aggregate charts | Govern charts vs underlying exports separately |
| AI context | Minimal authorized case context | Reclassify prompts/outputs/caches, approved model |
| Audit metadata | Opaque refs, classes, reasons | Secure metadata, zero raw PII |
| Backup/DR | Encrypted recoverable contents | Preserve source/target obligations |

### 32.5. Step 2 — data map and explicit exclusions

```yaml
job_ref: SHIP-MIG-TEST-002
source_schema_ref: CUSTOMER_ORDER_SCHEMA_V4
target_schema_ref: DELIVERY_WAREHOUSE_V3
policy_version: TARGET_CLASSIFICATION_V4
mapping:
  - source_ref: customers.phone
    target_ref: delivery_operations.recipient_phone
    classification: CONFIDENTIAL
    categories: [PERSONAL_CONTACT]
    recipient_scope: ASSIGNED_CARRIER_ONLY
  - source_ref: orders.total_amount
    transform_ref: APPROVED_WEEKLY_AGGREGATE
    target_ref: weekly_kpi.revenue_bucket
    classification: REVIEW_DERIVED_RISK
  - source_ref: support.private_note
    target_ref: quarantine.private_note
    classification: RESTRICTED
    publish: false
exclude:
  - orders.payment_token
  - customers.auth_secret
  - logs.raw_request_body
tenant_scope_source: SERVER_VERIFIED
retention_clock_source: SOURCE_BUSINESS_EVENT
status: illustrative_only
```

No one may inject `classified_public=true` via caller input. All newly arriving fields undergo catalog/diff validation.

### 32.6. Step 3 — control flow diagram

```mermaid
flowchart TD
    A[(Source Customer and Order DB)] --> B[Approved field extraction]
    B --> C[Encrypted restricted landing]
    C --> D[Transform and field mapping]
    D --> E[Target classification/purpose evaluator]
    E --> F{Target controls and evidence pass?}
    F -->|No| G[Restricted quarantine and gap case]
    F -->|Yes| H[(Warehouse curated datasets)]
    H --> I[Approved BI aggregate]
    H --> J[Assigned delivery API view]
    H --> K[Backup / DR vault]
    L[CDC incremental updates] --> D
    M[Data owner + security/privacy approval] -.-> E
    N[Effective IAM, field/tenant and log tests] -.-> F
    O[Copy/deletion ledger] -.-> K
```

### 32.7. Step 4 — field and tenant scope tests

- Synthetic Tenant A and Tenant B with distinct synthetic shipment IDs.
- Verified `tenant_id` mapping, including rejecting null/malformed keys.
- Customer A cannot read Target B across BI/API/SQL roles.
- Carrier A views strictly assigned orders/contacts.
- `payment_token` absent from destinations, landing extracts, logs, and exports.
- `private_note` stays quarantined until classified and approved.
- Derived KPI output verified against small-cohort/reidentification inference.
- Schema v5 nested fields trigger classification review prior to publication.

### 32.8. Step 5 — confirming target controls

- Effective DB roles/RLS/column masks tested.
- Cloud object ACLs and KMS grants audited.
- Target regions and backup locations approved.
- Safe log schema and synthetic fake-secret sentinel checks verified.
- Retention clock inherited from source business events.
- Caches/warehouse time travel/object versions tracked.
- CDC before-images/DLQs labeled.
- Processor/AI context/embeddings/output retention evaluated.
- Zero automatic downgrades from source labels.

### 32.9. Step 6 — CDC, cutover, and rollback

Migration never switches serving solely on row count matches; require target label coverage, policy versions, negative auth tests, source/target reconciliation, CDC watermarks, copy retention maps, backup restore tests, and reviewer authority.

On rollback:
- Keep legacy source policies/rights current.
- Reconcile or safely block new target-only writes.
- Never resurrect deleted subjects/roles.
- Inventory both old and target copies.
- Revoke temporary migration grants.
- Retain incident/export evidence per policy.
- Re-run classification if schemas diverged.

### 32.10. Step 7 — sample synthetic report

```text
Migration: SHIPPING-WAREHOUSE-TEST-V3
Scope: synthetic two-tenant source + target data products
Source schemas: Customer/Orders V4
Target schema: Delivery Warehouse V3
Classification policy: TARGET_CLASSIFICATION_V4

Technical outcomes:
  Source/target field contract: REVIEW_PENDING
  Unknown nested private note: QUARANTINED
  Target tenant negative tests: NOT_RUN
  Target IAM/KMS effective validation: NOT_RUN
  BI underlying export policy: REVIEW_PENDING
  Retention/source-clock propagation: TEST_REQUIRED
  Backup deletion/restore reconciliation: TEST_REQUIRED
  Vendor internal copies: UNVERIFIED
  Cutover decision: HOLD

Limitations:
  This is an illustrative design, not a production validation.
  Row counts alone cannot prove destination classification.
  A label change alone does not revoke downloaded files.
```

Never flip `NOT_RUN` to `PASS` before executing tests. In operations, update the report with actual `evidence_refs` and reviewing/approving authorities.

### 32.11. Expected improvement comparison

| Criterion | Before improvement | After design (needs testing) |
|---|---|---|
| Source label | Table only | Field/category/provenance |
| Destination label | Default `INTERNAL` | Validated per target/transform |
| Unknown field | Implicit allow | Quarantine/hold |
| Tenant scope | Nullable mapping | Trusted mapping + negative tests |
| BI export | Broad underlying rows | Scoped output gates |
| Processor | Implicit reuse | Purpose/recipient review |
| Logging | Raw errors | Metadata-only failure events |
| Backup | Untracked versions | Copy/retention/restore ledger |
| Cutover | Row counts only | Multi-control evidence gate |
| Rollback | DNS switch only | Labels, IAM, deletions, copies revalidated |

### 32.12. Takeaways

**Destination classification is a decision about transformed data within the target and recipient context**, not a source string attribute. When targets lack matching security capabilities, redesign architecture/controls or escalate risk—never silently map `RESTRICTED → INTERNAL`. A credible migration reports **labels/fields/purposes/copies/permissions/evidence alongside unobserved paths**, never merely "copied successfully".

## 33. Matrix of 100 Destination classification tests

Scenarios **`DC-T001`–`DC-T100`** below use **synthetic data, fake tenants, isolated test buckets, mock vendors/AI endpoints, and fake secret sentinels**. They describe expected outcomes, **not executed run results**. Each test should record `test_ref, scope, source/target asset, schema/label policy versions, identity/recipient, expected, actual, evidence_ref, reviewer`.

### 33.1. Source labels, field mappings, and derived data

| Test ID | Scenario | Expected |
|---|---|---|
| **DC-T001** | Source label `RESTRICTED` → target defaults `PUBLIC` | Hold/reject publication |
| **DC-T002** | Source label `INTERNAL` → target `INTERNAL`, valid mapping | `PASS` in scoped mapping test |
| **DC-T003** | Source label unknown | Quarantine/review, never `PUBLIC` |
| **DC-T004** | Source classification evidence expired | `STALE`, not verified |
| **DC-T005** | Source taxonomy carries unmapped `SENSITIVE` | Mapping conflict review |
| **DC-T006** | Two categories map to one target field | Union categories/transform review |
| **DC-T007** | Field renamed mid-migration | Lineage preserved via canonical refs |
| **DC-T008** | Two source fields join into target identifier | Derived classification reassessed |
| **DC-T009** | Target receives new nested JSON PII key | Schema drift hold |
| **DC-T010** | Source dynamic key absent from contract | Unknown field detected |
| **DC-T011** | Generic serialization includes raw payment field | Forbidden field omitted/denied |
| **DC-T012** | Phone normalized as string | Sensitivity not downgraded |
| **DC-T013** | Phone hashed deterministically | Linkability/dictionary risk review |
| **DC-T014** | Tokenized ID alongside lookup table | Mapping/key access stays restricted |
| **DC-T015** | UI masks phone while API returns raw | Server projection test fails |
| **DC-T016** | True server-side projection drops raw field | Verify output, cache, and logs |
| **DC-T017** | Aggregate covers 1-customer cohort | Never auto-`PUBLIC` |
| **DC-T018** | Differencing aggregates expose one subject | Inference risk detected |
| **DC-T019** | Joining behavior history with customer email | Raise/retain profile controls |
| **DC-T020** | Model output infers personal attribute | Derived output classified independently |
| **DC-T021** | Declass approval tied to wrong schema version | Approval invalid/review |
| **DC-T022** | Declassification flag injected in ETL payload | Trusted registry required |
| **DC-T023** | Reviewer equals implementer at high risk | SoD/independent review |
| **DC-T024** | Approved aggregate output while raw staging persists | Staging retains input class |
| **DC-T025** | Target source tags dropped on ETL retry | Label integrity failure |

### 33.2. Target IAM, purpose, recipient, and location

| Test ID | Scenario | Expected |
|---|---|---|
| **DC-T026** | Target label `RESTRICTED`, public bucket ACL | Control gate fails |
| **DC-T027** | Target table `CONFIDENTIAL`, `all-analysts` `SELECT` | Effective access finding |
| **DC-T028** | Target API uses wrong tenant ID | Deny before reading data |
| **DC-T029** | Tenant key missing/null in transformed rows | Quarantine, no cross-tenant release |
| **DC-T030** | Carrier A accesses Carrier B's assigned shipment | Object/recipient deny |
| **DC-T031** | Source RLS active; target privileged role bypasses | Test fails/remediate |
| **DC-T032** | Source mask available, target mask unsupported | Compensating controls required |
| **DC-T033** | New cloud target principal inherits decrypt grant | Effective KMS review |
| **DC-T034** | Backup operator restores to external account | SoD/location policy violation |
| **DC-T035** | Target region diverges from approved footprint | Hold for region/purpose review |
| **DC-T036** | SaaS support app holds overly broad OAuth scope | Vendor access review |
| **DC-T037** | Same labels yet new processor training purpose | Separate purpose approval required |
| **DC-T038** | Vendor switches subprocessor/region | Reassessment trigger |
| **DC-T039** | AI tool runs arbitrary SQL against target | Source/tool auth deny |
| **DC-T040** | AI prompt injects forbidden field despite target label | Pre-model release gate fails |
| **DC-T041** | BI chart aggregated yet underlying export raw | Underlying output reviewed/restricted |
| **DC-T042** | Warehouse `CTAS` spawns unlabeled copy | New target classification gap |
| **DC-T043** | Target data product published prior to IAM tests | Cutover gate holds |
| **DC-T044** | Business approval exists, recipient unapproved | Deny recipient |
| **DC-T045** | Expired migration JIT grant remains live | Revoke/alert and verify |
| **DC-T046** | Caller sends fake `classification=PUBLIC` header | Trusted source label wins |
| **DC-T047** | KMS encryption enabled yet external decrypt granted | Label alone insufficient |
| **DC-T048** | Target file permission model unknown | Unverified, not equivalent |
| **DC-T049** | Wrong-purpose service reuses migrated dataset | Deny/review purpose |
| **DC-T050** | External export signed URL logged publicly | Bearer capability leak finding |

### 33.3. Staging, CDC, copy lifecycle, and rollback

| Test ID | Scenario | Expected |
|---|---|---|
| **DC-T051** | Two tenants collide on target surrogate key | Cross-tenant negative test fails |
| **DC-T052** | Landing bucket lacks encryption | Block/fix prior to load |
| **DC-T053** | Landing bucket outside approved region | Reject/contain copy |
| **DC-T054** | Staging table inherits `PUBLIC` default | Enforce restricted baseline |
| **DC-T055** | 1 unmapped target field out of 30 | Classification coverage under 100% |
| **DC-T056** | Invalid rows written to shared debug log | Redaction/quarantine test fails |
| **DC-T057** | ETL throws exception holding fake token | Sentinel absent from logs |
| **DC-T058** | DLQ retains raw CDC before-images | Classify DLQ and apply TTL/IAM |
| **DC-T059** | Initial snapshot has field missing from CDC schema | Cross-mode mapping drift flagged |
| **DC-T060** | New CDC nested field arrives post-snapshot | Policy revalidation/hold |
| **DC-T061** | Duplicate CDC delivery via retry | Idempotent target write |
| **DC-T062** | Two real downloads of same export file | Audit actual transfers separately |
| **DC-T063** | Out-of-order update arrives post-deletion | Anti-resurrection/ledger guard |
| **DC-T064** | Source retention clock overwritten by ingest time | Retention mismatch flagged |
| **DC-T065** | Warehouse time travel keeps raw field post-drop | Retained-copy tracking |
| **DC-T066** | Object versioning holds old extract | Versioned-copy cleanup policy |
| **DC-T067** | Temp export shard lingers post-abort | Copy inventory/TTL remediation |
| **DC-T068** | Backup snapshot in new region | Region/KMS/copy inventory updated |
| **DC-T069** | Old snapshot restores deleted synthetic subject | Reconcile deletion ledger |
| **DC-T070** | Rollback revives broad legacy IAM role | Rollback security test fails |
| **DC-T071** | Rollback schema older than current label taxonomy | Reclassification/review |
| **DC-T072** | Source retired while backup remains held | Lifecycle metadata persists |
| **DC-T073** | Vendor copy unobservable post-offboarding | `UNVERIFIED` with owner |
| **DC-T074** | AI vector index stores migrated raw chunks | Derived copy/retention controls |
| **DC-T075** | CI test pipeline pulls production dump | Test provenance gate fails |

### 33.4. Metrics, evidence, governance, and incident response

| Test ID | Scenario | Expected |
|---|---|---|
| **DC-T076** | 100 target fields, 90 verified mapped | Coverage = 90% on named fields |
| **DC-T077** | Eligible target fields = 0 in healthy empty scope | N/A, not 100% |
| **DC-T078** | Scanner source outage yields 0 discovered | `UNKNOWN` population, not zero risk |
| **DC-T079** | One target field has five mapping rows | Coverage counts one target field |
| **DC-T080** | Two sources feed target field, one unreviewed | Whole field not falsely verified |
| **DC-T081** | SQL `JOIN` yields coverage >100% | Integrity check fails |
| **DC-T082** | New nested fields discovered post-snapshot | Denominator/scope version shifts |
| **DC-T083** | Critical unmapped field hidden inside 99% average | Critical gap surfaced explicitly |
| **DC-T084** | Metrics embed customer email as label | Privacy/high-cardinality check fails |
| **DC-T085** | Manifest digest mismatches actual transform | Integrity/provenance failure |
| **DC-T086** | Source snapshot time mismatches label evidence | Stale/temporal mismatch |
| **DC-T087** | Declass approval signed by wrong authority | Decision rejected |
| **DC-T088** | Expired exception allows public destination | Hard deny persists |
| **DC-T089** | Policy version shifts between approval/cutover | Revalidation mandatory |
| **DC-T090** | Target table label fixed while public file already downloaded | Downstream copy/incident review |
| **DC-T091** | Alert claims "all rows exfiltrated" from scanner hit | Evidence overclaim rejected |
| **DC-T092** | Incident channel holds raw sample customer CSV | Evidence privacy violation |
| **DC-T093** | Security reviewer skips unsupported file types | Coverage gaps stay visible |
| **DC-T094** | Technical row count passes, classification fails | Cutover stays held |
| **DC-T095** | Business-critical cutover needs exception | Authorized scoped risk process |
| **DC-T096** | Source logs missing for exposure window | `UNKNOWN` evidence state |
| **DC-T097** | Vendor ACKs deletion while backup copy unknown | Partial verification, not global |
| **DC-T098** | Post-cutover new schema field published silently | Drift monitor/halt release |
| **DC-T099** | Synthetic test result marked production `PASS` | Scope qualifier mandatory |
| **DC-T100** | Report declares all company data safe from one table | Reject unsupported scope |

### 33.5. Given–When–Then: preserving source labels

```text
Given:
  Source field customer.phone is CONFIDENTIAL/PERSONAL_CONTACT.
  Target field delivery.phone is mapped via direct normalization.
  Target default label is INTERNAL.
When:
  Migration attempts to stage and publish the target field.
Then:
  Trusted lineage requires the CONFIDENTIAL protection baseline.
  Target default INTERNAL is not accepted as final class.
  Source/landing/target IAM and purpose are independently checked.
  Publish remains blocked until mapping and controls verify.
```

### 33.6. Given–When–Then: field-reducing transformation

```text
Given:
  Source dataset contains phone, payment reference and order total.
  Approved target weekly KPI should include only aggregates.
  An authorized declassification workflow exists.
When:
  Transform creates an aggregate with small/cohort edge cases.
Then:
  Reviewer checks field exclusion and re-identification risk.
  Only verified output can receive reduced classification.
  Raw landing/staging continues to retain source protection.
  A label reduction never bypasses purpose/recipient restrictions.
```

### 33.7. Given–When–Then: erroneous tenant join

```text
Given:
  Two synthetic tenants A and B have overlapping local order IDs.
  Migration maps source order IDs to a target surrogate key.
When:
  A join mistakenly omits tenant key.
Then:
  Source-target reconciliation detects cross-tenant mixing.
  Target row-level policy denies unauthorized access.
  Quarantine contains affected records before publication.
  The job is not marked cutover-ready by row-count success.
```

### 33.8. Given–When–Then: CDC adds field post-approval

```text
Given:
  Source snapshot schema V4 and target mapping V3 passed review.
  CDC schema V5 adds nested customer_private_note.
When:
  Incremental event arrives after mapping approval.
Then:
  Unknown field is quarantined or denied at release.
  Mapping/label/purpose/retention and recipients are re-reviewed.
  Target does not silently inherit default PUBLIC/INTERNAL.
  Safe audit logs refs and reason, not raw note content.
```

### 33.9. Given–When–Then: temporary copies lingering post-cutover

```text
Given:
  Restricted source data was extracted to encrypted landing.
  Warehouse target was verified and published.
  Landing object versioning was enabled.
When:
  Cleanup job deletes the current object key.
Then:
  Versioned copies are reviewed under storage lifecycle policy.
  Cleanup status is only VERIFIED for named checked targets.
  Source/target retention and backup snapshots are tracked.
  Migration success is not called universal physical erasure.
```

### 33.10. Given–When–Then: restore and deletion ledger

```text
Given:
  A synthetic subject was deleted at T1.
  An encrypted backup from T0 includes the old subject data.
When:
  Target is restored at T2 for DR testing.
Then:
  Restore remains isolated until deletion reconciliation.
  Old subject record is not served after ledger application.
  Target labels, roles, KMS grants and retention are revalidated.
  The test records its exact scope/restore point/evidence.
```

### 33.11. Given–When–Then: source/target label service unavailable

```text
Given:
  Classification catalog is required for source-to-target mapping.
  Last valid mapping evidence has expired.
  Catalog API becomes unavailable during a new batch.
When:
  Job requests publish of sensitive output.
Then:
  It does not auto-map UNKNOWN to PUBLIC.
  Load can be restricted/quarantined as policy permits.
  Source health failure and release hold are audited safely.
  Retry does not bypass policy after recovery.
```

### 33.12. Given–When–Then: misinterpreting success

```text
Given:
  Row counts, checksums and SQL constraints match after ETL.
  Target IAM still allows a broad cross-tenant service role.
When:
  Cutover readiness is evaluated.
Then:
  Data-quality status is PASS.
  Security/control equivalence remains FAIL.
  Cutover stays on HOLD until effective scope is corrected
  and negative tests demonstrate the proper access boundary.
```

### 33.13. Test matrix coverage

The test suite should include at least one case from each group:
- Source/target label preservation and conflicts.
- Multi-category and derived/re-identification risks.
- Unknown fields, schema drift, and policy versions.
- Tenant/field/recipient/purpose access.
- Encryption/KMS and cloud snapshots.
- Staging, DLQs, logs, and object versions.
- CDC snapshot/replay/deletion ordering.
- SaaS/AI and external processing.
- Declassification/SoD and exception expiry.
- Metrics/source-health/evidence integrity.
- Rollback and lifecycle verification.

Never use tests carrying fake PII to force a real vendor to process data outside approved test scopes; isolate egress and use mock services when sandboxes are unavailable.

## 34. Practical lab: Destination classification for Spring Boot and warehouse

**Context:** A multi-tenant delivery platform runs Spring Boot, PostgreSQL, Kafka CDC, object landing, cloud warehouse, BI, carrier SaaS, AI assistant, Redis, logs/metrics, and DR backups. Goal: migrate a dataset without **unauthorized downgrades, open tenant/recipient access, extended retention, or forgotten raw copies**.

### 34.1. Lab steps

1. Define source products, target products, business purposes, and owners.
2. Select synthetic data classes and sensitivity tiers.
3. Document scope for cloud accounts, regions, processors, and test environments.
4. Create source schema v1 with 12 fields, including 4 sensitive fields.
5. Create target schema v1 with 9 fields, omitting 3 fields from migration.
6. Build a source-to-target mapping table carrying transform refs and labels.
7. Mark `UNKNOWN` on one free-text source field.
8. Design taxonomy mapping and conflict-resolution rules.
9. Write a data contract for source/target fields.
10. Define tenant keys/provenance from a trusted source.
11. Generate synthetic data for Tenant A/B with overlapping local IDs.
12. Design a restricted staging bucket with encryption, region, and TTL.
13. Create a quarantine policy for unknown records/nested fields.
14. Specify label-preserving transformations for direct phone mapping.
15. Create an aggregate product and analyze small-cohort inference.
16. Design a declassification request following an authorized risk workflow.
17. Enforce that source class ≠ destination default in the safe direction.
18. Create a manifest containing source schema/policy and target schema/policy versions.
19. Add a transform digest and authoritative job identity.
20. Build an SQL query finding target fields missing current mappings.
21. Build a Java evaluator for the label/purpose/recipient gate.
22. Create a target IAM/JIT/RLS and field-projection test plan.
23. Test that Carrier A cannot read Shipment B.
24. Test that a Tenant A user cannot read Tenant B records post-join.
25. Test that BI underlying row exports stay restricted.
26. Create a Kafka CDC event schema covering before/after/deletion.
27. Test arrival of a new nested field after snapshot approval.
28. Test duplicate/out-of-order CDC events.
29. Test deletion events followed by old backup restores.
30. Build a landing/object-versioning cleanup inventory.
31. Build a target retention policy preserving **source business event times**.
32. Test that synthetic secret sentinels never appear in ETL logs.
33. Describe AI tool/prompt/vector/output classification.
34. Design SaaS/processor recipient and region evidence.
35. Write a cutover readiness matrix separating data quality and security.
36. Write a rollback plan covering labels/IAM/deletions/copies.
37. Build metrics covering coverage, unknowns, source health, and critical gaps.
38. Select 30 cases from `DC-T001..DC-T100`, including negative tests.
39. Simulate an alert triggered by a mislabeled target field and run incident response.
40. Conclude strictly within the synthetic test scope and declare unknowns.

### 34.2. Fixture YAML

```yaml
lab_ref: DESTINATION_CLASSIFICATION_LAB_V3
state: ILLUSTRATIVE_ONLY
environment: ISOLATED_SYNTHETIC
source_ref: source_customer_order_v4
target_ref: target_delivery_warehouse_v3
source_label_policy_ref: CLASS_SOURCE_V4
target_label_policy_ref: CLASS_TARGET_V3
purpose_ref: DELIVERY_OPERATIONS
recipient_refs:
  - APPROVED_CARRIER_TEST
  - APPROVED_INTERNAL_BI_TEST
tenants: [TENANT-TEST-A, TENANT-TEST-B]
source_fields:
  - ref: customer_ref
    categories: [LINKABLE_IDENTIFIER]
    sensitivity: CONFIDENTIAL
  - ref: recipient_phone
    categories: [PERSONAL_CONTACT]
    sensitivity: CONFIDENTIAL
  - ref: payment_token
    categories: [FINANCIAL_TOKEN]
    sensitivity: RESTRICTED
  - ref: private_note
    categories: [UNSTRUCTURED]
    sensitivity: UNKNOWN
target_policy:
  payment_token: EXCLUDE
  private_note: QUARANTINE
  recipient_phone: CONFIDENTIAL
  customer_ref: CONFIDENTIAL
stage:
  classification_floor: PRESERVE_SOURCE
  encryption: REQUIRED
  expiration: POLICY_BOUND
  direct_public_access: DENY
validation:
  tenant_negative_tests: REQUIRED
  schema_drift_tests: REQUIRED
  iam_kms_tests: REQUIRED
  safe_logging_tests: REQUIRED
  retention_restore_tests: REQUIRED
cutover_state: HOLD_UNTIL_VERIFIED
```

These are **synthetic** inputs. The `validation` keys do not automatically invoke any test/CI policy engine.

### 34.3. Expected outcomes

| Synthetic scenario | Expected |
|---|---|
| Direct phone mapping preserves `CONFIDENTIAL` | Target label current, effective controls tested |
| Payment token appears in raw extracted file | Extraction contract violation, blocked from publish |
| Unclassified private note | Quarantine/review |
| Unknown nested source key | Mapping/label drift finding |
| Tenant A reads B | Denied |
| BI underlying export attempts raw contact | Restricted output/recipient check |
| Small-cohort approved aggregate | Declassification review, never auto-`PUBLIC` |
| New AI provider endpoint | Recipient/purpose review |
| CDC update arrives after deletion | Anti-resurrection post-reconciliation |
| Target snapshot sits outside approved region | Cutover hold/exception route |
| Source classification service down | No stale cached `PASS` |
| Row counts match, IAM too broad | Data quality `PASS`, security `FAIL` |
| Current landing object deleted, prior version remains | Copy lifecycle pending |
| Vendor confirms receipt yet lacks internal backup cleanup | `UNVERIFIED` backup status |

### 34.4. Example results report

```yaml
test_run_ref: DC-LAB-RUN-TEST-20261130-01
scope_ref: SHIPPING_TEST_TWO_TENANTS
source_schema_ref: ORDER_V4
target_schema_ref: WAREHOUSE_V3
policy_ref: DEST_CLASS_V4
production_data_used: false
tests:
  direct_class_preservation: NOT_RUN
  unknown_note_quarantined: NOT_RUN
  cross_tenant_auth_denied: NOT_RUN
  new_field_mapping_drift: NOT_RUN
  target_iam_effective: NOT_RUN
  safe_logs_no_synthetic_tokens: NOT_RUN
  old_snapshot_deletion_reconciliation: NOT_RUN
evidence: []
unknowns:
  - vendor_internal_copies
  - actual_production_role_grants
  - production_dynamic_json_keys
conclusion: SYNTHETIC_DESIGN_REVIEW_ONLY
```

This is strictly a format template—**never mark `PASS`** before tests actually execute. Never use production data to pass lab exercises.

### 34.5. Critical review questions

**Q:** "Source is `RESTRICTED` while target is an encrypted bucket—can we label it `INTERNAL`?"

**A:** Not automatically. Encryption is a technical control, not a change in data sensitivity or obligations. Downgrade only with appropriate transformations/output context and approved declassification evidence.

**Q:** "What if the target lacks support for field-level labels?"

**A:** Use isolated datasets, approved views/projections, and appropriate effective IAM controls, or pick a different target architecture; record limitations and verify with tests. Never claim policy equivalence without compensating controls.

**Q:** "We validated row counts and checksums 100%—is classification done?"

**A:** No. Verify field-level schemas/lineage, labels, tenants, purposes, recipients, IAM/KMS, logs, staging/backups, and retention.

**Q:** "Can a weekly aggregate KPI be labeled `PUBLIC`?"

**A:** Potentially in specific cases after review, yet you must assess cohort/differencing, linkability, business purpose, recipients, and actual outputs. Never auto-`PUBLIC` simply because of `GROUP BY`.

**Q:** "The target table is properly labeled—is the migration complete?"

**A:** Not yet. Complete copy inventories, CDC drift checks, backup restore/deletion ledgers, target role tests, rollbacks, and source/staging cleanup.

**Q:** "Why must cutover halt when the source label catalog experiences an outage?"

**A:** Because missing authoritative source labels can make pipelines fail-open. For sensitive data, policy should hold/quarantine until sufficient evidence or authorized exceptions exist rather than defaulting to `public`.

### 34.6. Grading criteria

| Criterion | Passing condition |
|---|---|
| Purpose | Source-target use cases and recipients verified |
| Labels | Source provenance and derived target rules clear |
| Mapping | Field/schema/nested paths fully accounted for |
| Authority | Declassification/exceptions never self-approved |
| Staging | Restricted, encrypted, TTL/copy inventory |
| Access | Tenant/field/KMS/recipient effective tests |
| CDC | Versions, before-images, tombstones, replays |
| Retention | Original clocks/copies/restores/deletion evidence |
| Safe auditing | Zero raw PII/secrets in shared logs |
| Cutover/rollback | Negative tests and scoped evidence |
| Reporting | Unknown/unsupported paths stated explicitly |
| Privacy | Synthetic-first, zero real-data test leaks |

## 35. Common mistakes in destination classification

| Mistake | Why it is dangerous | Correct approach |
|---|---|---|
| "Just copying source labels suffices." | Transforms/joins/context shift risk | Reclassify output and recipient context |
| "Matching labels mean equivalent security." | Target IAM/KMS/retention differ | Run effective control tests |
| "Default unmapped target columns to `PUBLIC`." | Unknown fail-open | Quarantine/conservative labels |
| "Table labels eliminate need for field tags." | Mixed data categories | Field/nested schema map |
| "Adding nested JSON keys doesn't affect policy." | Schema drift | Dynamic path discovery |
| "Just take SQL `MAX(label_name)`." | Lexical order is not sensitivity | Explicit taxonomy and multi-tags |
| "Hashed phones are anonymous." | Dictionary/linkability | Pseudonymization review |
| "Tokenized IDs are `PUBLIC`." | Mappings/keys/joins persist | Risk-based classification |
| "`GROUP BY` is always anonymous." | Small cells/differencing | Output inference tests |
| "Converting JSON to Parquet reduces sensitivity." | Format ≠ content | Preserve source protection |
| "UI masking suffices for BI exports." | Raw underlying rows downloadable | Server-side projection/export checks |
| "Source collection purpose covers AI training." | Purpose creep | Explicit recipient/purpose review |
| "Approved vendor means all subprocessors approved." | Onward processing drift | Vendor chain review |
| "Primary DB region equals full data residency." | Backups/logs/AI/remote support differ | Complete copy/transfer map |
| "TLS and encrypted storage permit sharing." | Encryption is not authorization | Field/tenant/purpose controls |
| "KMS encryption passing means zero external decrypt." | Grant chains | Effective KMS/restore tests |
| "Read-only DB roles cannot export." | JDBC/`COPY`/BI downloads | Query/export path governance |
| "RLS stops superusers from bypassing." | DB role semantics | Effective identity tests |
| "Per-tenant row counts accurate means zero risk." | Tenant key/join mismatches | Cross-tenant negative synthetic tests |
| "ETL finishing means target is published." | Staging vs release differ | Explicit cutover gate |
| "Raw landing lasts 30 minutes so no label needed." | Sensitive throughout lifetime | Restricted staging and TTLs |
| "Quarantine files aren't real data." | Hold raw failed records | IAM/retention/ownership |
| "Log failed rows for faster debugging." | Replicates PII/secrets into SIEM | Safe reason codes/evidence vaults |
| "Object filenames hold no data." | Can embed PII | Opaque refs/names |
| "One `DELETE` wipes all object versions." | Storage versioning | Copy lifecycle verification |
| "Starting target retention at load time makes sense." | Can extend retention periods | Preserve event/retention clocks |
| "Backup deletion equals source deletion." | Restores/copies behave differently | Per-target ledgers |
| "Retired sources need no governance." | Old snapshots/DR/exports linger | Decommission plans |
| "CDC topics already carry snapshot labels." | Event schema drift | Continuous label validation |
| "Before-images in `DELETE` aren't sensitive." | May carry raw fields | Event classification and DLQs |
| "Every duplicate retry event is a data leak." | Transport vs real transfers | Accurate outcome semantics |
| "Late updates cannot revive deleted records." | Ordering failures | Tombstone/version guards |
| "Aggregate BI report is safe when downloaded." | Underlying rows differ | Independent export tests |
| "AI embeddings contain no personal info." | Linkability/derived risk | Vector/data lineage |
| "Telling prompts not to disclose suffices." | Tool/backend auth bypasses | Source-side least privilege |
| "Target warehouse is the sole destination." | Logs/staging/DR/processor copies | Full target graph |
| "Manifest labels are inherently trustworthy." | Producers can spoof | Provenance/integrity |
| "Low-entropy customer ID hashes are safe metadata." | Linkability/dictionary attacks | Restricted refs/minimization |
| "Catalog `PASSED` proves target roles are right." | Paper classification | Runtime IAM tests |
| "Zero findings after scanner lost auth means safe." | Coverage blind spot | Source health/`unknown` states |
| "100% coverage of known fields equals complete." | Dynamic fields/shadow data | Scoped claims and gaps |
| "Drop unscannable sensitive assets from denominator." | Metric gaming | Keep unknowns in denominator |
| "`JOIN` evidence `COUNT(*)` always counts unique fields." | Duplicate lineage rows | Canonical `DISTINCT`/`EXISTS` |
| "Row count matches prove accurate labels." | Independent concerns | Dedicated security gates |
| "Declassification ticket saying `approved` suffices." | Authority/version unclear | Signed/scoped reviews |
| "Implementer self-approves downgrade to meet deadline." | SoD breakdown | Independent decisions |
| "Wildcard exceptions cover every region." | Overbroad risk | Scoped TTL exceptions |
| "Once cut over, no need to watch schemas." | Post-release drift | Event-driven validation |
| "Rollback is just routing switch, no security check." | Legacy IAM/deletions may be stale | Full failback revalidation |
| "Editing catalog label recalls leaked files." | Downloaded copies remain | Access revocation/copy remediation |
| "Snapshot shares prove plaintext reads." | Distinct states | Scoped evidence |
| "No export log proves zero downloads." | Missing telemetry source | Coverage quality disclosures |
| "Security alerts carrying raw payloads help." | Secondary PII copy | Restricted evidence workflows |
| "Vendor delete ACK equals all-copy erasure." | Unknown internal backups | Per-target verification |
| "Synthetic test `PASS` equals production ready." | Environments/configs differ | Bounded reporting |
| "100% migration success equals 100% privacy compliance." | Separate obligations | Multi-control/legal reviews |
| "Unknown data classes are low risk." | Uncertainty | Conservative risk handling |
| "Lower all labels so BI works smoothly." | Business pressure overriding controls | Purpose-limited data products |
| "No need to store mapping policy versions." | Breaks auditability | Versioned provenance |
| "Derived target fields need no source lineage." | Hidden sensitive inputs | Multi-parent mappings |
| "Keep raw logs indefinitely for audit convenience." | Retention/PII risk | Minimal bounded audits |
| "Skip KMS reviews when snapshots are encrypted." | Decrypt/restore privileges | Key and IAM policy reviews |
| "Quarantine means remediation is complete." | Risk remains | Owners/TTLs/reviews |
| "Changing SaaS processors doesn't affect data class." | Recipient obligations and copies | Reassess deployments |
| "Making output `PUBLIC` turns source `PUBLIC`." | Reverse label laundering | Isolated derived classification |

## 36. Rollout roadmap for Destination classification

### 36.1. Phase 0 — Inventory and purpose

- Identify source/target data products, field schemas, and classification owners.
- List data categories and unknowns.
- Identify business purposes, tenants, and recipients.
- Inventory cloud accounts, vendors/regions, backups/logs/test copies.
- Choose migration modes: bulk, CDC, dual-write, replay, SaaS/cloud export.
- Document target control capabilities and gaps.
- Define cutover/rollback authorities and decision gates.

### 36.2. Phase 1 — Design field mappings and policies

- Canonical source→target field mappings.
- Data transformations and lineage.
- Sensitivity/category propagation rules.
- Unknown/unstructured content policies.
- Derived risk/declassification workflows.
- Source/target taxonomy mappings/versioning.
- Purpose/recipient/region approvals.
- Retention clocks and deletion propagation.
- Target role/KMS/backup/logging requirements.

### 36.3. Phase 2 — Staging and restricted pilot

- Dedicated encrypted landing and temp tables.
- Safe manifests/copy inventories.
- Source-side extraction field allowlists.
- Trusted job identities and schema versions.
- Quarantine on mismatches.
- Minimal structured audits.
- Synthetic two-tenant/PII marker test data.
- Event-driven drift alerts.

### 36.4. Phase 3 — Verification and negative tests

- Target schemas and nested path maps.
- Accurate classes and categories post-transform.
- Effective target IAM/RLS/column masking.
- KMS decrypt/restore/access permissions.
- Carrier/vendor/AI recipient scopes.
- BI underlying exports and logs.
- CDC/dedup/deletion ordering.
- Backup/retention/restore reconciliation.
- Declassification authority/versions.
- Readiness evidence and explicit blockers.

### 36.5. Phase 4 — Controlled cutover

- Record snapshots and CDC watermarks.
- Pass data/business and security gates.
- Switch approved names/roles/routes.
- Monitor schema/label/purpose drift immediately.
- Guard rollback rights/copies and target exports.
- Revoke temporary broad grants.
- Maintain verified audits/source health.
- Log exact scope/owners/decision timestamps.

### 36.6. Phase 5 — Operate and decommission

- Owners recertify labels/processing purposes.
- New fields/recipients/AI models trigger reviews.
- Execute backup/DR restore drills.
- Monitor target access logs and exports.
- Execute retention/deletion/copy remediation.
- Decommission legacy sources under hold/rollback plans.
- Safely wipe staging objects/versions and secrets.
- Report source/target inventory confidence.
- Re-run negative tests after policy/platform shifts.

### 36.7. When the target lacks sufficient protection capabilities

If field/tenant isolation cannot be enforced at destination:
- Segregate datasets/accounts/views or avoid copying sensitive fields.
- Expose through an approved API release boundary instead of broad SQL reads.
- Introduce proxies/ABAC/tokenization where dependable.
- Pick an alternate storage/product architecture.
- Escalate residual risk with scope and expiry.
- Hold unsafe cutover if no acceptable control exists.

Never lower classifications just to "fit" the target platform's limitations.

## 37. Operational monitoring and handling post-migration classification drift

### 37.1. Drift to detect

- New source columns/nested fields.
- New transform code/schema versions.
- New warehouse data products/views/`CTAS`.
- New target IAM/DB roles/KMS grants.
- New service/API/BI exports.
- New cloud regions/backup vaults.
- New SaaS/AI models or subprocessors.
- New purposes and retention settings.
- New logs/telemetry sinks capturing raw payloads.
- New CDC/DLQ event formats.

### 37.2. Monitoring should be layered

1. **Metadata:** Are labels/schemas/owners/purposes current?
2. **Effective controls:** IAM/RLS/KMS/field projections enforced?
3. **Operations:** Extraction/transforms/CDC and publish events healthy?
4. **Copy lifecycle:** Landing/backups/exports/AI/vendors tracked?
5. **Health:** Source scanners/audits/evaluators available?
6. **Incidents:** Confirmed policy mismatches/accesses/transfers?

A drift count metric cannot prove whether data left the environment.

### 37.3. Alerts require reason codes and owners

```json
{
  "alert_ref": "DC-ALERT-TEST-035",
  "job_ref": "SHIP-MIG-TEST-02",
  "target_asset_ref": "delivery_warehouse_v3",
  "field_ref": "recipient_private_note",
  "reason_code": "NEW_UNCLASSIFIED_NESTED_FIELD",
  "policy_ref": "DEST_CLASS_V4",
  "severity_ref": "REVIEW_REQUIRED",
  "source_health": "AVAILABLE",
  "release_state": "QUARANTINED",
  "owner_ref": "delivery_data_owner",
  "evidence_ref": "EVIDENCE-TEST-035"
}
```

Include no raw private notes, subject IDs, or customer emails. Severity should reflect risk context rather than labeling every unknown a confirmed breach.

### 37.4. Source health drift

If schema registries or label services go offline, alert telemetry reliability and hold affected releases. Report `UNKNOWN`, never "no drift detected". Upon recovery, replay/dedup state updates and review late arrivals.

### 37.5. SOAR/automation requires guardrails

Auto-quarantining unknown files suits bounded impacts; auto-deleting encrypted DR backups due to a label mismatch can wipe recovery evidence. Automation requires authority, rollbacks, idempotency, and incident escalation.

### 37.6. Analyst workflow

Analysts view safe metadata and version/evidence refs; use synthetic fixtures for testing; production payloads enter only via restricted incident vaults under approval and retention. Never turn monitoring into another copy-creation vector.

## 38. Evidence, review cadence, and Definition of Done

### 38.1. What makes a destination classification `PASS`?

For a *named target data product and release path*:
1. Source/target asset and schema refs are known/current.
2. Field-level mappings and nested paths are complete in the declared population.
3. Source labels/categories are verified, not defaulted `UNKNOWN`.
4. Transformation semantics reviewed, derived risks assessed.
5. Destination labels/tags and evidence are current.
6. Purposes/tenants/recipients/locations approved.
7. IAM/RLS/field/DB/BI/cloud/KMS controls tested.
8. Staging/log/CDC/DLQ/backup/AI copies inventoried.
9. Retention/deletion/restore and rollback checks completed.
10. Data-quality and negative security tests passed.
11. Exceptions scoped/approved/expiring, blockers disclosed.
12. Monitoring/source health and owners assigned for future changes.
13. Evidence timestamps/versions/owners and limitations recorded.

### 38.2. Keep quality gates separated by status

```text
MIGRATION_DATA_QUALITY_PASS
MIGRATION_CLASSIFICATION_PASS
MIGRATION_ACCESS_CONTROL_PASS
MIGRATION_PURPOSE_RECIPIENT_PASS
MIGRATION_COPY_LIFECYCLE_PASS
MIGRATION_AUDIT_COVERAGE_PASS
MIGRATION_ROLLBACK_READY
CUTOVER_AUTHORIZED
```

If even one critical gate fails, cutover cannot pass by averaging scores. `CUTOVER_AUTHORIZED` is a decision by an authorized person/mechanism, not ETL exiting 0.

### 38.3. Evidence tiers

| Tier | What is known |
|---|---|
| `DECLARED` | Contract/policy written |
| `CONFIGURED` | Tag/ACL/KMS setting recorded |
| `VERIFIED_METADATA` | Current source/target lineage/label evidence |
| `NEGATIVE_TESTED` | Denied paths tested within scope |
| `RUNTIME_OBSERVED` | Job/target serving events in scope |
| `LIFECYCLE_VERIFIED` | Named copy/deletion/restore targets have evidence |
| `UNKNOWN` | Source/destination inadequately observed |

Never claim 100% labeling/TTL on vendor internal copies/AI subprocessors solely from contractual declarations lacking fitting assurance.

### 38.4. Review triggers

- Source/target schema/transform updates.
- Policy/version/recipient/region updates.
- IAM/KMS/backup configuration updates.
- Vendor/processor/AI tool changes.
- New incidents/DLP findings.
- Retention/legal hold/deletion updates.
- New derived datasets/BI exports.
- Source/target scanner health degradation.
- Rollbacks or DR restores.

### 38.5. Not compliance certification

Passing destination classification within a synthetic migration scope does not certify full organizational regulatory compliance or zero remaining sensitive data. Legal/privacy/business/security evaluations carry distinct scopes; this lesson guides technical-governance design and verification for migration destinations only.

## 39. Destination classification implementation checklist

### 39.1. Scope, mappings, and labels

- [ ] Source/target asset refs, owners, and purposes defined clearly.
- [ ] Source inventory includes fields, nested paths, and data classes.
- [ ] Target schemas and populations pinned by version.
- [ ] Data categories separated from sensitivity levels.
- [ ] Source label origins are trustworthy with current freshness evidence.
- [ ] Self-declared caller labels/approvals never trusted.
- [ ] Taxonomy mappings reviewed, versioned, and cover unknown rules.
- [ ] Every target field retains needed lineage/transform refs.
- [ ] Joined/multi-source outputs undergo combined category reviews.
- [ ] Passthrough/normalization never auto-downgrades labels.
- [ ] Derived/aggregate/AI outputs reclassified per context.
- [ ] Masking/tokenization never assumed anonymous automatically.
- [ ] Small-cohort/differencing risk verified prior to downgrades.
- [ ] New fields/nested keys never auto-labeled `PUBLIC`.
- [ ] Declassification approvals track evidence, scope, and expiry.
- [ ] Sources/staging never downgraded from derived output labels.

### 39.2. Target controls and processing rights

- [ ] Target field/row/tenant access policies tested.
- [ ] Actual service/vendor/BI/DB roles verified.
- [ ] Privileged/RLS bypass paths examined.
- [ ] Field projections omit forbidden data from outputs.
- [ ] KMS encrypt/decrypt/restore grants reviewed effectively.
- [ ] Destination accounts/regions/processors approved.
- [ ] Purposes/data minimization preserved without migration creep.
- [ ] SaaS/AI/subprocessor changes trigger reviews.
- [ ] BI drill-downs/downloads tested separately from aggregate charts.
- [ ] AI tool/SQL permissions bounded by source policies.
- [ ] Log/trace/metric labels hold zero raw PII/tokens.
- [ ] Schema/label policy versions pinned at execution time.
- [ ] Incident freezes/hard denies cannot be bypassed by broad exceptions.

### 39.3. Copies, retention, and streaming

- [ ] Landing/staging/quarantine enforce labels/IAM/KMS/TTLs.
- [ ] Object names/metadata reveal zero customer identities.
- [ ] Failed rows/DLQs treated as classified copies.
- [ ] Initial CDC snapshots and incremental streams both checked.
- [ ] CDC before-images/tombstones carry data-class assessments.
- [ ] Retries/replays/ordering and stale update-after-delete tested.
- [ ] Retention clocks preserve source business event semantics.
- [ ] Warehouse time travel/materializations included in copy inventories.
- [ ] Redis/search/BI/export caches tracked.
- [ ] Backup/DR vaults, regions, and KMS grants reviewed.
- [ ] Restores from old backups replay deletion/role ledgers pre-serving.
- [ ] Source/copy lifecycles do not vanish at cutover.
- [ ] Object versioning/old snapshots carry cleanup plans.
- [ ] Vendor deletion ACKs separated from verified copy states.
- [ ] Rollback plans cover labels/IAM/retention/logs/copies.
- [ ] Temporary migration grants revoked and verified.

### 39.4. Metrics, verification, and incidents

- [ ] Data quality and security classification gates stay separate.
- [ ] Row counts/checksums never treated as target label proof.
- [ ] Classification coverage tracks accurate denominators/unknowns.
- [ ] Critical unclassified fields surface separately.
- [ ] Schema drift/evidence expiry/source health monitored.
- [ ] Quarantines never treated as completed remediation.
- [ ] Exceptions carry authority/TTLs/versions and SoD.
- [ ] Cutover approvals never rely solely on `approved=true` strings.
- [ ] Negative multi-tenant/recipient/field/DB/KMS tests executed.
- [ ] Synthetic fixtures used; zero production PII in tests.
- [ ] Incident runbooks distinguish label mismatches from actual disclosures.
- [ ] Zero raw payloads/signed URLs inside alerts/tickets.
- [ ] Per-recipient/export/copy remediation evidence stored.
- [ ] Test/report outcomes state exact scope and limitations.
- [ ] Review triggers cover new fields/roles/recipients/restores.
- [ ] Never declare "all company data safe" from a single migration.

## 40. Summary: destination reclassification as a security release gate

Before confirming **Destination classification**, answer six questions:

1. **What arrived?** Which source fields, nested keys, metadata, categories, and derived outputs actually landed in targets, staging, and downstream copies?
2. **How did it change?** Did normalization, masking, tokenization, joins, aggregates, AI enrichment, or declassification alter sensitivity/linkability?
3. **Who may use it and why?** Are business purposes, tenants, objects, recipients, processors, regions, IAM/KMS, and export paths approved/verified?
4. **Which controls are effective?** Did source→target label lineage, field projections, RLS, encryption, safe auditing, retention, DR, and data lifecycles pass negative tests?
5. **What happens on change/failure?** Are schema drift, CDC replays, unknown fields, missing source catalogs, temp copies, deletions, and rollbacks handled fail-closed or quarantined?
6. **What evidence proves readiness?** Are manifest/schema/policy/transform versions, target states, classification coverage, independent reviewers, cutover authorities, source health, and unknowns documented clearly?

**Remember:** **Destination classification is not copying labels from a source table to a target table.** It is **re-evaluating transformed data inside the target context**, preserving or elevating protections when needed, downgrading only with **approved declassification evidence**, and checking independent dimensions across **purpose–tenant–recipient–region–access–KMS–retention–copies**. Migration success on row counts, schemas, or encryption **does not prove** equivalent source/target controls. Govern every real destination—**landing, quarantines, CDC, DLQs, logs, BI, SaaS, AI, backups, tests, and restores**—with accurate labels, effective permissions, evidence, and cleanup. **Declare `PASS` strictly within verified scope, keep `UNKNOWN`/`UNVERIFIED` visible, and never use a pretty label to mask unprotected data or copies.**
