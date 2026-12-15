# Legacy label mapping: safely transforming legacy classification labels into a new taxonomy

**Legacy label mapping** is the process of **interpreting and mapping labels used in legacy systems** into the current taxonomy, metadata, and policies **without distorting security semantics, processing purposes, access rights, retention periods, or restricted data states**. This is not merely replacing the string `CONF` with `CONFIDENTIAL`. A legacy label such as `PRIVATE` might simultaneously express "do not share externally," "customer data," or "viewable only by operations," whereas the new model requires independent decisions across **sensitivity level, data category, purpose, recipient, retention, and control obligations**.

This lesson belongs to the **Migration** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service, which focuses on designing classification and data minimization policies across the entire lifecycle: **inventory, sensitivity labeling, collection/processing/sharing scope, masking, retention, deletion, and protection of logs, backups, copies, and test data**. Therefore, mapping must consider the **original label**, the **source and trustworthiness of the label**, **each field/record/copy**, and the **new enforcement rules** across APIs, DBs, events, warehouses, SaaS, and restores.

> **Principle:** Without a proven one-to-one mapping, **do not automatically downgrade labels to PUBLIC/INTERNAL or remove masking, retention, or access restrictions**. When a legacy label is unclear, ambiguous, or has changed meaning over time, **preserve existing safe protections within feasible scope, route it to REVIEW/UNKNOWN with an owner**, and only allow transition to an approved state once semantic evidence exists. Mapping is a **versioned, evidence-backed governance decision**, not an invariant string-replace function across all sources.

**Learning objectives:** Learners distinguish label/level/category/purpose/retention and control; inventory legacy data and labeling sources; design context-, version-, and trust-aware mappings; handle one-to-one, many-to-one, one-to-many, and no-match cases; define precedence and anti-downgrade principles; build migration manifests, mapping registries, data contracts, and dual-read/dual-write pipelines; ensure rights/retention/deletion are preserved during cutover/rollback; implement YAML, JSON, PostgreSQL SQL, Java/Spring Boot, and Mermaid examples; measure coverage/drift, write negative tests, and practice with a case study and checklist.

**Scope limits:** The `PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED` label levels, category codes, system names, audit requirements, timestamps, and processing paths in the examples are **assumed for learning purposes**. Do not assume the levels share identical ordering or legal obligations across every organization. In real implementations, use the approved taxonomy, authority, retention schedule, and actual contracts. Illustrative code samples are not production-complete security controls; the domain Content QA step of the workflow takes place in STEP 6 and is not executed in this STEP_4 task.

## 1. Why is migrating legacy labels a data protection problem?

Long-lived systems often apply labels based on local needs: `PUBLIC`, `STAFF_ONLY`, `PRIVATE`, `PII`, `PCI`, `FINANCE`, `SENSITIVE`, `MASKED`, `ARCHIVE`, `GDPR`, `DO_NOT_SHARE`. That data is reused across microservices, database views, CDC/Kafka, object storage, BI, logs, and SaaS; each place may interpret the label differently.

An uncontrolled migration operation can cause:

1. **Label downgrade:** A legacy `PRIVATE` label is interpreted as `INTERNAL` even though it contains live tokens or contact data.
2. **Wrong category:** A `FINANCE` label is mapped directly to sensitivity level `CONFIDENTIAL`, losing the information that the record requires a separate retention schedule.
3. **Wrong permissions:** A legacy ACL for Support is replaced by a new group-wide access grant; raw fields leak via the API as a result.
4. **Lost purpose:** Data collected for shipping is treated as valid for marketing/reporting.
5. **Lost hold:** A `LEGAL_HOLD` field is treated as a classification level, causing cleanup to run incorrectly.
6. **Wrong granularity:** A table/collection-level label is over-applied to unrelated fields or vice versa.
7. **Temporal error:** A v2 mapping is used to interpret an event actually emitted under v0 rules.
8. **Confusion with physical state:** An `ENCRYPTED` label is used to infer that the data no longer needs protection.
9. **Copy drift:** The primary store is remapped, but search indexes, backups, CDC, and vendors retain old labels.
10. **Data resurrection:** An old snapshot restores old labels/permissions and previously deleted raw contacts.
11. **Misleading monitoring:** Dashboards report 100% labels migrated while unobservable regions or unsupported documents exist.
12. **Loss of traceability:** Migration overwrites the raw label without recording the mapping decision and provenance.

Therefore, mapping must be treated as a **data + policy semantics + enforcement migration**, not merely altering an enum in a database.

## 2. Distinguishing concepts often collapsed into a single label

| Attribute | Question | Example | Mistake to avoid |
| --- | --- | --- | --- |
| **Classification level** | What protection tier is needed? | `RESTRICTED`. | Inferring category/retention from level alone. |
| **Data category** | What kind of data is this? | `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`. | Treating category as sharing permission. |
| **Purpose** | What activity is it used for? | `SHIPMENT_FULFILLMENT`. | Treating an "internal" label as sufficient for all purposes. |
| **Access/handling control** | Who may view, mask, or export? | `MASK_PHONE`, `NO_EXTERNAL_SHARE`. | Deleting controls after changing level. |
| **Retention rule** | Why and until when is it kept? | `INVOICE_RECORD_SCHEDULE_REF`. | Setting the same TTL for phone numbers and invoices. |
| **Legal/security hold** | Is there a hold with what scope/authority? | `HOLD_CASE_REF`. | Turning a hold into a level or ignoring it during deletion. |
| **Processing role** | Which controller/processor/subprocessor/recipient? | `OCR_VENDOR_PROCESSOR`. | Assuming an internal label permits broad vendor use. |
| **Lineage/copy status** | Where did it come from, which copy, dispositioned yet? | `WAREHOUSE_RAW_COPY`. | Assuming migrating the primary covers everything. |
| **Data quality/confidence** | What evidence supports the label? | `HIGH_CONFIDENCE_MANUAL`. | Treating an ML guess as approval. |
| **Lifecycle/disposition state** | Is it deleted/restricted/held? | `DELETED_FIELD_V11`. | Treating `DELETED` as a category or level. |

A single record may carry simultaneously:

```text
asset       = orders.delivery_phone
category    = PERSONAL_CONTACT
sensitivity = RESTRICTED
purpose     = SHIPMENT_FULFILLMENT
access      = ASSIGNED_SHIPPING_ONLY
output      = MASK_FOR_SUPPORT
retention   = CONTACT_PURPOSE_BOUND_POLICY
hold        = NONE (as authoritative current state)
lifecycle   = ACTIVE / RESTRICTED / DELETE_APPROVED
```

**Label mapping should not erase other dimensions.** If the new schema supports multiple dimensions, do not force all metadata into a single `security_level` enum.

## 3. Labels are assertions with a source, not self-evident truth

Labeling sources typically carry different levels of authority:

- **Data owner/steward approved label:** Approved per asset/field/schema/purpose, versioned.
- **System-specific label:** Applied by a legacy app; may be accurate in one domain but ambiguous elsewhere.
- **Imported partner tag:** Provided externally; requires trust boundary/contract review.
- **DLP/ML prediction:** Predicted from content/patterns with confidence/coverage; not automatically an approved classification.
- **File/document metadata:** Office/Cloud sensitivity labels, tags, or object metadata that can be copied or altered.
- **User-entered tag:** Can be spoofed or intentionally downgraded.
- **Inherited/container label:** Table/bucket level may act as a floor, not a description of every individual field.
- **Current authoritative restriction/hold:** Currently effective decision, which may be newer than any legacy label copy.

Do not accept `clientRequest.label="PUBLIC"` as authority to export. An attacker could alter the label before publishing or send a message directly to the broker bypassing the app classifier.

## 4. Legacy and target taxonomies: mapping must be semantic

A taxonomy may be **single-dimensional** (levels) or **multi-dimensional** (sensitivity × category × purpose × permitted action).

### Hypothetical example of two label systems

| Legacy source | Original label | Meaning documented in legacy docs | Why not map globally automatically |
| --- | --- | --- | --- |
| `legacy-crm` | `PRIVATE` | Viewed by user and Support on valid cases. | May include contact info, support notes, tokens. |
| `billing-core` | `FINANCE` | Financial records and payment status. | Is a category/purpose, insufficient as a level. |
| `ticket-saas` | `SENSITIVE` | Content to hide from guests. | May contain secrets/incident evidence. |
| `warehouse-v1` | `INTERNAL` | Report viewed by employees. | Recipient status does not state raw data category. |
| `ops-logging` | `DEBUG` | Logs usable when troubleshooting is needed. | Is a runtime mode, not a data classification. |
| `shared-drive` | `PUBLIC` | Link shared within a project group. | "Public" may mean an internal group, not anonymous public. |
| `archive-system` | `KEEP` | Do not run automatic cleanup. | May be a retention/hold flag, not sensitivity. |
| `payments-v1` | `PCI` | Payment-related data. | Must determine exact category/controls, not guess which field is a secret. |

**Direct mapping is only permitted when equivalence has been confirmed** in meaning, scope, and source version. Two systems using the same string `PRIVATE` do not necessarily share the same semantics.

### Example of a multi-dimensional target taxonomy

```yaml
classification:
  sensitivity: RESTRICTED
  categories:
    - PERSONAL_CONTACT
  permitted_purposes:
    - SHIPMENT_FULFILLMENT
  controls:
    - MASK_FOR_SUPPORT
    - NO_RAW_ANALYTICS
    - APPROVED_RECIPIENT_ONLY
  retention_policy_ref: contact_purpose_bound_retention
  classification_decision_ref: data_steward_approved_v4
```

This is a **metadata template**; do not assign `permitted_purposes` or retention to every field of the same category if activity/record scope differs.

## 5. Inventorying legacy systems before defining the mapping table

Before transforming, **discover all labels and every place they can exist**:

1. **Source systems:** Databases, object storage, file shares, SaaS, ETL, services, offline archives.
2. **All label variants:** Enums, integer codes, JSON keys, headers, protobuf fields, filename prefixes, spreadsheet cells, object tags.
3. **Frequency by tenant/asset/version:** How many records/fields/copies use this label?
4. **Historical meaning:** Application/documentation versions, effective dates, past terminology changes.
5. **Granularity:** Table/row/field/document/attachment/message/derived index.
6. **Data category/provenance:** Client input, trusted classifier, ML, external sender, manual review.
7. **Purposes and recipients:** Who actually processes, exports, shares, or retains the data?
8. **Current effective permissions:** Roles, RLS/ABAC, column grants, KMS, API/workflow.
9. **Retention/hold/deletion ledger:** Triggers, known current restrictions, legal/incident evidence.
10. **Copy lineage:** CDC, backups, search, cache, warehouse, logs, CI, third-party copies, versioned objects.
11. **Migration ownership:** Source owner, target steward, policy approver, PEP engineer, QA/auditor.
12. **Coverage gaps:** Unknown source regions, encrypted/unsupported files, historical snapshots, vendor-only copies.

**Never infer a complete inventory from a single `SELECT DISTINCT label` query on the production primary:** fields inside nested payloads, documents, API responses, or cold backups may not be counted. Metrics need denominators by systems/assets/copies and must record unknown paths.

## 6. Managing original labels as versioned evidence

At minimum, preserve the **raw label string or code** in a way that does not contain PII, though some free-form labels themselves may contain person names, ticket IDs, or tokens. Consider a **code-based allowlist, canonical reference, and restricted raw evidence**, avoiding placing raw untrusted label text into metrics/tickets.

Useful metadata:

| Field | Purpose |
| --- | --- |
| `legacy_system_ref` | Labeling source and trust domain. |
| `legacy_taxonomy_version` | Version of the label's meaning. |
| `legacy_label_code` | Code/canonical ref, not yet an approved target. |
| `original_label_evidence_ref` | Restricted store holding raw evidence when needed. |
| `asset_ref`, `field_path`, `schema_version` | Exact labeled target object. |
| `observed_at`, `effective_at` | When the label was seen and when it was valid. |
| `label_provenance` | Manual/source policy/ML/imported/user-supplied. |
| `actor/source_signature_ref` | Trusted issuer and integrity. |
| `content_assessment_ref` | Evidence of category check under proper authorization. |
| `copy_or_record_version_ref` | Prevents mislabeling across versions/backup copies. |
| `migration_batch_ref` | Tracks each transform run and rollback. |
| `coverage_ref` | Whether observation level is sufficient or partial. |

A mapping decision must be **reproducible from source label/version/context and target policy version**. If only the target label is saved and the old label is overwritten, audit/rollback may lose the evidence needed to explain it.

## 7. Canonicalization: normalizing characters without erasing meaning

Legacy systems may contain `" private "`, `"PRIVATE"`, `"Private"`, `"pRiVaTe"`, code `001`, Vietnamese `"Nội bộ"`, or Unicode with combining marks. Normalization can aid lookup, but note:

- **Normalize only per rules approved for each source/taxonomy version**, never globally lower-casing all free-text labels.
- Choose appropriate **Unicode NFC/NFKC**; NFKC may merge representations that previously carried distinct meanings.
- Trim whitespace/normalize separators only when it does not cause **collisions** between two differently defined codes.
- Numeric label `01` differs from `1` if the source uses leading-zero conventions; do not parse integers arbitrarily.
- Locales and case folding can alter meaning; regression fixtures are required.
- Nullable/empty/unknown labels must not default to PUBLIC.
- Data unsupported by parsers (encrypted archives, custom codes) must remain **UNKNOWN**.
- Do not use regex on raw labels to infer legal basis/hold.
- Alias/canonical ID tables should be **versioned** and have collision tests, never edited silently.

### Dangerous collision example

```text
source A, taxonomy v1: "INT" = "Internal employee visibility"
source B, taxonomy v3: "INT" = "Incident containment"
unsafe global mapping: INT -> INTERNAL
safe key: (source_ref, taxonomy_version, canonical_code, context)
```

**Lookup rules must not rely on the label string alone.** The same tag may be valid across multiple data categories/owners and require a context-aware decision table.

## 8. Mapping types: 1–1, many–1, 1–many, and unknown

| Type | Example | Applicability conditions |
| --- | --- | --- |
| **Exact equivalence (1–1)** | `PUB_WEB` → `PUBLIC`. | Proven identical semantics and sharing scope. |
| **Alias many→one** | `INTERNAL_STAFF`/`STAFF` → `INTERNAL`. | Each alias confirmed to carry identical protection obligations. |
| **Split 1→many dimensions** | `PII_PRIVATE` → `RESTRICTED` + `PERSONAL_CONTACT` + access rules. | Evidence of category/purpose/record scope exists. |
| **Context-dependent split** | `PRIVATE` (CRM contact vs incident token). | Based on asset/field/source/schema, no default to low tier. |
| **Merge categories** | `PHONE` and `ADDRESS` → `PERSONAL_CONTACT`. | Keep subtype if retention/access needs distinction. |
| **Deprecated label** | `MASKED` was an output-state. | Do not treat masked as a data class or downgrade sensitivity. |
| **Incompatible semantics** | `KEEP_FOREVER` vs current retention policy. | Route to review; do not convert into an indefinite hold. |
| **Unknown/unmapped** | `X99` undocumented/lacks evidence. | Quarantine/restrict; owner review. |
| **Conflict** | An asset has `PUBLIC` and `RESTRICTED` from different sources. | Resolve authority/time/field; do not pick "last label." |
| **Forbidden downgrade** | `CREDENTIAL` → `INTERNAL` without approval. | Reject mapping and open a finding. |

**Mapping is not always a single-output function.** A label may expand into **multiple metadata dimensions**, have conditional rules, or require **manual adjudication** when evidence is missing.

## 9. Sensitivity level is one axis, not an operator to resolve all conflicts

Many organizations define an ordering, for example:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

In such a taxonomy, one can take a **protection floor** when encountering multiple differing labels, but note:

- **Apply ordering only when the real organization has defined a level lattice/precedence.**
- The highest tier is a **temporary measure to avoid under-protection**; it does not yet determine exact category/purpose/retention.
- Two labels `PCI` and `PERSONAL_CONTACT` do not necessarily sit on the same axis; they cannot be compared ordinally.
- `LEGAL_HOLD` and `NO_EXTERNAL_SHARE` are not levels for `max()`.
- Combining multiple fields into a bundle requires protecting the entire bundle at a **level appropriate to its most sensitive component**, though access rights may still separate fields.
- Downgrading sensitivity/declassification requires **authority, proof, and downstream copy review**, never automatically via user edits or UI masking.
- Do not let "fallback=RESTRICTED" turn into indefinite data retention or universal access; minimization/retention are still required.

### Two independent questions

1. **How must it be protected?** Category, sensitivity, handling restrictions.
2. **May this data be processed for this purpose?** Necessity, actor, recipient, time, retention, legal basis/hold.

A target label with the right sensitivity level can still be the **wrong purpose** if raw contact data is used for BI when only approved for fulfillment.

## 10. Illustrative mapping matrix for e-commerce

Suppose there are four legacy systems: CRM, billing, helpdesk, and logging. These are **example decisions after review**, not default meanings for these labels in practice.

| Source/version | Legacy label | Field context | Target level/category | Disposition |
| --- | --- | --- | --- | --- |
| CRM v1 | `PUB_WEB` | Published product description. | PUBLIC / PRODUCT_CONTENT. | Direct, requires control test. |
| CRM v1 | `PRIVATE` | `customer.delivery_phone`. | RESTRICTED / PERSONAL_CONTACT. | Contextual, steward approval. |
| CRM v1 | `PRIVATE` | `customer.support_note`. | RESTRICTED candidate / FREE_TEXT. | Review content/coverage. |
| CRM v1 | `PRIVATE` | `customer.auth_token`. | RESTRICTED / CREDENTIAL. | Strong restriction, key/incident review. |
| Billing v2 | `FINANCE` | `invoice_ref`/`amount_minor`. | CONFIDENTIAL / FINANCIAL_RECORD. | Keep retention policy separate. |
| Billing v2 | `KEEP` | Invoice preservation state. | Not a level; retention/hold ref review. | Do not map to PUBLIC or generic RETAIN. |
| Helpdesk v3 | `AGENT_ONLY` | Ticket case notes. | RESTRICTED candidate / SUPPORT_FREE_TEXT. | Needs field/record scope. |
| Helpdesk v3 | `MASKED` | UI display flag, source raw still exists. | Not a data class; output obligation. | Preserve raw sensitivity. |
| Logging v1 | `DEBUG` | Request body with token-like content. | UNKNOWN until assessed; restricted handling. | Do not infer internal-safe. |
| Warehouse v1 | `INTERNAL` | `raw_delivery_phone`. | RESTRICTED / PERSONAL_CONTACT. | Detect legacy under-classification. |
| Storage v2 | `PUBLIC` | Signed link meant for partner only. | Determine actual data category/recipient. | Label semantics conflict; review. |
| Unknown source | `X99` | Unrecognized nested document. | UNKNOWN / UNKNOWN. | Restrict/quarantine and investigate. |

**The goal of the table is not "remap as many records as possible."** The unit of success must be **correct semantics, no missing controls, and sufficient evidence at each scope**.

## 11. Mapping rules require explicit conditions, precedence, and state

A complete rule typically contains:

- `rule_ref`/`mapping_version` and state DRAFT/APPROVED/RETIRED.
- **Match:** Source system, taxonomy version, canonical code, asset/data category, schema/field/path, tenant/record context, valid time.
- **Authority:** Issuer/provenance and approved data steward, security/privacy when required.
- **Transform:** Target sensitivity, categories, purpose/recipient constraints, control refs, retention mapping ref.
- **Constraints:** No automatic downgrade, legal-hold preservation, current deletion ledger precedence.
- **Decision:** AUTO_APPLY, APPLY_WITH_REVIEW, QUARANTINE, REJECT.
- **Priority and specificity** approved to avoid random ordering.
- **Effective_from/until** to replay historical events with the right mapping.
- **Evidence/coverage:** Data catalog/contract/test refs; unknown/unsupported paths.
- **Rollback metadata:** Old label ref/decision ref and per-copy versions, without re-granting old permissions.

### Illustrative precedence rules

1. **Current authoritative deletion/restriction/hold** protects lifecycle and must not be overwritten by mapping.
2. **Explicit approved field+source+taxonomy version rule** precedes container-level rules.
3. **Approved record/context-specific decision** precedes default category rules.
4. **Trusted source classification** precedes untrusted user-supplied/imported claims.
5. When multiple valid rules have incompatible target obligations, **CONFLICT/REVIEW**, never pick an arbitrary order.
6. When no match exists, **UNKNOWN_RESTRICTED_REVIEW**; never default to public.
7. After approved reclassification, **propagate controls and reconcile copies**, do not merely change a tag.

This ordering is a sample governance design; production must have an approved **policy decision semantics** tested for incomparable situations.

## 12. Mapping decisions at field, record, document, and copy levels

A database may store a table-level label `orders=INTERNAL`, but the `delivery_phone` field requires Restricted, `invoice_ref` has a different retention, and `support_note` contains free text hard to auto-classify.

**Granularity thresholds:**

| Level | Use | Risk if using only this level |
| --- | --- | --- |
| Field/path | Labels on `orders.delivery_phone`, nested JSON. | Lacks row context/purpose of the field itself. |
| Record | A ticket containing a sensitive attachment. | Fields with different retention/access get merged. |
| Table/dataset | Floor for an entire data store. | Fails to distinguish raw vs masked views. |
| File/document | Mixed PDFs, Excel hidden sheets, OCR text. | Filename/tag does not reflect all content. |
| Object/version | Backups/exports and individual generations. | Same key for new version may hide still-sensitive old version. |
| Event/message | Schema/payload/consumer. | Topic ACL does not understand fields/purposes. |
| Derived artifact | Search index, embedding, preview, summary. | Derived data is not automatically anonymous or deleted with source. |
| Replica/backup | Copy in another region/vendor/DR. | Source remapped while old snapshots keep old labels. |

**Do not apply a table-level downgrade onto a Restricted field.** Label inheritance normally establishes a **protection floor**, whereas field-level exceptions require dedicated authority and semantics.

## 13. Safety invariants to preserve before writing code

```text
A. Legacy label string alone never grants new access or export authority.
B. Unknown/conflicting provenance never silently maps to PUBLIC.
C. Mapping version and source taxonomy version must be reproducible.
D. Source label evidence is preserved without creating raw PII logs.
E. Classification/category/purpose/retention/hold are distinct dimensions.
F. Explicit approved field rules outrank unapproved broad defaults.
G. No automatic downgrade without authority and effective controls.
H. Current deletion/restriction decisions survive old snapshots and replays.
I. Migration status != successful deployment of every PEP.
J. Metadata mapping cannot create new raw downstream copies by itself.
K. Sensitive event/export/API contracts are checked on actual output.
L. Every target copy has a lineage/disposition and coverage state.
M. Dual-read and rollback cannot re-enable stale permissions.
N. Provider ACK and a zero-error batch do not prove complete migration.
O. Closure states verified scope, unknowns, owners and residual risk.
```

### Criteria for a correct migration

A migration succeeds when **classification semantics are accurate without dropping governance dimensions**, target PEPs use the right policy version, and **users/consumers only access data per approved permissions/purpose**; unobservable copies have an owner. Simply writing new labels onto a table without testing endpoints, events, restores, and retention **is insufficient**.

## 14. End-to-end architecture: from legacy label to effective permissions

```mermaid
flowchart TD
    INV["Source inventories / original label observations"] --> NORM["Per-source canonicalization and provenance checks"]
    HIST[("Legacy taxonomy versions and semantics")] --> NORM
    NORM --> ENGINE["Versioned context-aware mapping evaluator"]
    APPR[("Approved target taxonomy / rules / exceptions")] --> ENGINE
    CAT[("Trusted category, purpose, asset field catalog")] --> ENGINE
    LED[("Current retention, legal hold and deletion ledger")] --> ENGINE
    ENGINE --> DEC{"Mapping decision"}
    DEC -- "Unambiguous approved" --> TARGET["Target classification + category + obligations"]
    DEC -- "Conflict/unknown" --> HOLD["Restricted review queue / no automatic downgrade"]
    TARGET --> REG[("Decision registry and provenance")]
    REG --> FAN["Outbox / reconciler for dependent controls"]
    FAN --> API["API / UI projection and masking"]
    FAN --> DB["DB/IAM/RLS/column controls"]
    FAN --> EVENTS["Broker/CDC/schema consumers"]
    FAN --> COPIES["Warehouse/search/cache/storage/SaaS"]
    FAN --> REST["Restore and replay policy gates"]
    API --> VERIFY["Effective negative access/output tests"]
    DB --> VERIFY
    EVENTS --> VERIFY
    COPIES --> VERIFY
    REST --> VERIFY
    VERIFY --> REPORT["Coverage, drift, residual ownership"]
```

**Two milestones are not identical:**

1. **Metadata mapped:** Target classification/category/obligations have been recorded with a decision.
2. **Effective controls verified:** Every enforcement point inventoried in scope has been deployed/applied/tested; data does not leak in APIs, events, exports, or restores.

Do not switch the system to "target labels are authoritative" immediately after milestone 1 if PEPs/consumers still interpret legacy labels with different semantics.

## 15. RACI and approval authorities

| Role | Primary responsibility | Risk if deciding everything alone |
| --- | --- | --- |
| **Data governance/policy owner** | Target taxonomy, mapping standards, review gates. | Downgrading levels without checking real impact. |
| **Legacy system owner** | Documents meaning history, label issuers, schema/copy inventory. | Treating internal tags as approved business purposes. |
| **Data steward/data owner** | Field category, necessity, context-specific target decision. | Ignoring actual PEP/grant effects. |
| **Privacy/legal/records** | Retention, subject rights, contractual/hold basis when applicable. | Substituting new level for retention/hold review. |
| **Security/IAM** | Protection floor, rights, masking, tenant and recipient policies. | Checking config without testing effective access. |
| **Application/platform engineer** | Adapters, schema contracts, mapping job, dual-write/outbox. | Modifying raw metadata without an approved decision. |
| **Data platform/BI owner** | CDC, warehouse/search/index lineage and propagation. | Treating primary table migrated as complete. |
| **Vendor/procurement owner** | External processors/regions/copy attestations and exits. | Accepting "all copies mapped" from a single generic certificate. |
| **Auditor/independent reviewer** | Completeness, negative tests, evidence, conflict resolution. | Reading unnecessary raw data and increasing copy risk. |

### Separation of duties

- The author of mapping rules **must not simultaneously self-approve and self-verify** rules that lower sensitivity or expand access.
- A data owner may approve categories, but changing KMS/DB permissions must go through security authority.
- Exceptions or manual overrides must have **time-bound actor/asset/recipient scope**, approval, and rationale.
- A change in the **target taxonomy** triggers review across **mapping rules, policy-as-code, field contracts, PEPs, and historical interpretation**.

**Migration is not solely an engineering database project.** It changes the meaning of permissions, so business, data security, and records owners must participate proportionate to risk.

## 16. Approvals for downgrades, merges, and ambiguity resolution

### Review is especially required when

1. Target sensitivity is lower than the valid source protection floor.
2. Mapping removes `NO_EXPORT`, `MASKED`, `LEGAL_HOLD`, or audit obligations.
3. Many-to-one mapping **loses a subtype** needed by retention/recipient policy.
4. Source/target do not share category semantics or the legacy label previously carried different meanings.
5. Mapping affects mixed-content documents or high-risk fields.
6. A field is declassified after an irreversible transformation (e.g., aggregation/anonymization) **without proof of irreversibility**.
7. The legacy label was submitted by a user or imported from a vendor without verified provenance.
8. New permissions open read, decrypt, external share, bulk export, or cross-tenant behavior.
9. Historical events/backup snapshots must restore the exact meaning at the earlier point in time.
10. Mapping could alter the disposition of backup/hold copies.

### Auditable exception workflow

```text
PROPOSED
  -> SEMANTICS_REVIEWED
  -> DATA_OWNER_APPROVED
  -> SECURITY_AND_RECORDS_REVIEW (if applicable)
  -> EXCEPTION_APPROVED_SCOPED
  -> RULE_VERSION_PUBLISHED
  -> DEPLOYED_TO_PEPS
  -> EFFECTIVE_TEST_VERIFIED
  -> EXPIRED / REVOKED / SUPERSEDED
```

- **Approval scope** at minimum: source/taxonomy version, asset/field/tenant context, target decision, actor/purpose/recipient, and effective window.
- **Evidence:** Taxonomy docs, content category assessment, prior controls, and negative tests.
- **Expiry/review:** Required for temporary overrides; never use a permanent `allow_override=true`.
- **Rollback:** Must preserve protection floors and current deletion decisions; never restore legacy labels to legitimize revoked permissions.
- **No retrospective approval:** An exception created today does not retroactively make last week's policy violation valid.

## 17. Deterministic YAML mapping manifest with safe fallback

The sample below is a **policy-as-code design**, not a file directly executed by OPA, Spring Security, or a DLP product. All authority sources and tests must exist in a real implementation.

```yaml
legacy_label_mapping:
  mapping_set_ref: commerce_label_migration_v4
  target_policy_ref: data_classification_policy_v8
  status: APPROVED
  mapping_version: 4
  owner_ref: enterprise_data_governance
  approved_by_refs:
    - commerce_data_steward
    - security_classification_reviewer

  lookup:
    exact_source_system_required: true
    exact_legacy_taxonomy_version_required: true
    normalize_using_source_specific_alias_table: true
    field_schema_version_binding: true
    never_trust_client_supplied_label_as_authority: true

  decision_defaults:
    no_match: UNKNOWN_RESTRICTED_REVIEW
    ambiguous_rules: CONFLICT_REVIEW
    unsupported_source: COVERAGE_UNKNOWN
    missing_current_restriction_ledger: DO_NOT_SERVE
    automatic_downgrade: DENY
    drop_legacy_hold_or_retention: DENY
    new_external_recipient_without_contract: DENY

  rules:
    - rule_ref: crm_v1_public_product_description
      source_system_ref: legacy_crm
      legacy_taxonomy_ref: crm_labels_v1
      legacy_label_code: PUB_WEB
      field_schema_version_ref: product_schema_v1
      field_path: products.public_description
      output:
        sensitivity: PUBLIC
        categories:
          - PRODUCT_CONTENT
      decision: AUTO_APPLY_AFTER_PROVENANCE_CHECK
      evidence_ref: approved_product_visibility_review

    - rule_ref: crm_v1_private_shipping_contact
      source_system_ref: legacy_crm
      legacy_taxonomy_ref: crm_labels_v1
      legacy_label_code: PRIVATE
      field_schema_version_ref: order_schema_v12
      field_path: orders.delivery_phone
      output:
        sensitivity: RESTRICTED
        categories:
          - PERSONAL_CONTACT
        purpose_policy_ref: shipment_fulfillment_v3
        control_refs:
          - mask_for_support
          - assigned_shipping_raw_only
          - no_raw_reporting
        retention_policy_ref: contact_purpose_bound_v2
      decision: AUTO_APPLY_APPROVED_SCOPE
      evidence_ref: steward_review_contact_v2

    - rule_ref: billing_v2_finance_invoice
      source_system_ref: billing_core
      legacy_taxonomy_ref: billing_labels_v2
      legacy_label_code: FINANCE
      field_path: invoices.invoice_ref
      field_schema_version_ref: invoice_schema_v8
      output:
        sensitivity: CONFIDENTIAL
        categories:
          - FINANCIAL_RECORD
        retention_policy_ref: approved_invoice_retention
      decision: AUTO_APPLY_APPROVED_SCOPE
      evidence_ref: invoice_data_owner_decision_v3

    - rule_ref: legacy_keep_not_sensitivity
      source_system_ref: billing_core
      legacy_taxonomy_ref: billing_labels_v2
      legacy_label_code: KEEP
      field_path: invoices.retention_flag
      field_schema_version_ref: invoice_schema_v8
      output:
        sensitivity: UNDETERMINED
        hold_policy_ref: REVIEW_AUTHORITATIVE_HOLD
      decision: MANUAL_REVIEW_NO_AUTOMATIC_DELETE
      evidence_ref: legacy_retention_semantics_review

  required_propagation:
    - api_field_projection_and_masking
    - database_effective_grants
    - events_and_consumer_contracts
    - warehouse_search_cache_copies
    - external_export_and_saas
    - backup_restore_and_replay_gates

  acceptance:
    original_evidence_retained_in_restricted_registry: true
    decision_and_source_version_immutable: true
    negative_persona_and_export_tests: REQUIRED
    per_copy_reconciliation: REQUIRED
    all_unobservable_targets_have_owner: true
    no_production_raw_pii_in_audit: true
```

### When can auto-apply be used?

Only when **source/version/context/key match exactly**, output is approved, **no conflict exists**, current holds/restrictions are preserved, and target PEPs are verifiable. A `PRIVATE` label on a different field or from a different source must not inherit the `orders.delivery_phone` rule.

### Do not put raw PII in YAML

`field_path` is a schema path, not customer values. Refs must be opaque/managed; do not embed emails/phones, raw samples, bearer tokens, or access credentials into mapping manifests or approval tickets.

## 18. JSON of a mapping decision and evidence

A mapping decision should express **what matched, which authority, what result, and what remains uncertain**:

```json
{
  "decision_ref": "mapping_decision_demo_009",
  "mapping_set_ref": "commerce_label_migration_v4",
  "mapping_version": 4,
  "target_policy_ref": "data_classification_policy_v8",
  "source": {
    "system_ref": "legacy_crm",
    "taxonomy_version_ref": "crm_labels_v1",
    "legacy_label_code": "PRIVATE",
    "asset_ref": "orders",
    "field_path": "delivery_phone",
    "schema_version_ref": "order_schema_v12",
    "record_scope_ref": "approved_orders_scope_demo",
    "provenance_ref": "trusted_source_label_registry"
  },
  "target": {
    "sensitivity": "RESTRICTED",
    "categories": ["PERSONAL_CONTACT"],
    "purpose_policy_ref": "shipment_fulfillment_v3",
    "control_refs": [
      "assigned_shipping_raw_only",
      "mask_for_support",
      "no_raw_reporting"
    ],
    "retention_policy_ref": "contact_purpose_bound_v2"
  },
  "current_restrictions": {
    "deletion_ledger_ref": "trusted_restriction_source",
    "hold_state": "CHECKED_AT_DECISION_BOUNDARY"
  },
  "mapping_rule_ref": "crm_v1_private_shipping_contact",
  "decision_state": "APPROVED_FOR_SCOPE",
  "coverage_state": "OBSERVABLE",
  "evidence_refs": [
    "steward_review_contact_v2",
    "field_schema_contract_test_demo"
  ],
  "migration_batch_ref": "migration_batch_demo_14",
  "raw_customer_values_logged": false
}
```

**Note:** JSON is **sample metadata/reporting**. Refs within it must resolve against trusted sources; self-asserted strings from clients do not constitute evidence. An approved decision does not prove DB/IAM/exports enforce it; **per-target application and verification states** are required.

## 19. PostgreSQL: registry of taxonomy versions, rules, observations, and decisions

This SQL schema illustrates a **metadata-only registry**. It does not store full contents of customer records. Production requires RLS/SoD, migration locks, immutable decision history, signatures/integrity, isolation levels, data lineage, tenant separation, and governance retention.

```sql
CREATE TABLE legacy_taxonomy_versions (
    taxonomy_version_ref TEXT PRIMARY KEY,
    source_system_ref TEXT NOT NULL,
    version_code TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approved_semantics_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from),
    UNIQUE (source_system_ref, version_code)
);

CREATE TABLE target_policy_versions (
    target_policy_version_ref TEXT PRIMARY KEY,
    target_policy_ref TEXT NOT NULL,
    approved_by_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE legacy_label_observations (
    observation_ref UUID PRIMARY KEY,
    taxonomy_version_ref TEXT NOT NULL
      REFERENCES legacy_taxonomy_versions(taxonomy_version_ref),
    source_label_code TEXT NOT NULL,
    canonical_label_code TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_field_path TEXT NOT NULL,
    source_schema_version_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    source_record_version_ref TEXT NOT NULL,
    source_provenance_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    classification_effective_at TIMESTAMPTZ NOT NULL,
    coverage_ref TEXT NOT NULL
);

CREATE TABLE mapping_rule_versions (
    rule_version_ref TEXT PRIMARY KEY,
    mapping_set_ref TEXT NOT NULL,
    taxonomy_version_ref TEXT NOT NULL
      REFERENCES legacy_taxonomy_versions(taxonomy_version_ref),
    canonical_label_code TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_field_path TEXT NOT NULL,
    source_schema_version_ref TEXT NOT NULL,
    target_policy_version_ref TEXT NOT NULL
      REFERENCES target_policy_versions(target_policy_version_ref),
    target_sensitivity_ref TEXT,
    target_category_refs JSONB NOT NULL,
    output_control_refs JSONB NOT NULL,
    retention_policy_ref TEXT,
    rule_decision TEXT NOT NULL CHECK (
      rule_decision IN ('AUTO_APPLY','REVIEW','REJECT')
    ),
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE label_mapping_decisions (
    decision_ref UUID PRIMARY KEY,
    observation_ref UUID NOT NULL
      REFERENCES legacy_label_observations(observation_ref),
    target_policy_version_ref TEXT NOT NULL
      REFERENCES target_policy_versions(target_policy_version_ref),
    rule_version_ref TEXT
      REFERENCES mapping_rule_versions(rule_version_ref),
    decision_state TEXT NOT NULL CHECK (
      decision_state IN ('APPROVED','REVIEW_REQUIRED',
        'CONFLICT','UNKNOWN','REJECTED')
    ),
    resulting_sensitivity_ref TEXT,
    resulting_category_refs JSONB,
    resulting_control_refs JSONB,
    decision_evidence_ref TEXT,
    reviewer_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (observation_ref, target_policy_version_ref)
);

CREATE TABLE mapped_copy_application_states (
    application_ref UUID PRIMARY KEY,
    decision_ref UUID NOT NULL
      REFERENCES label_mapping_decisions(decision_ref),
    target_copy_ref TEXT NOT NULL,
    target_copy_version_ref TEXT NOT NULL,
    pep_or_system_ref TEXT NOT NULL,
    application_state TEXT NOT NULL CHECK (
      application_state IN ('PENDING','APPLIED','VERIFIED_IN_SCOPE',
        'PARTIAL','UNKNOWN','BLOCKED')
    ),
    applied_policy_version_ref TEXT,
    effective_test_evidence_ref TEXT,
    last_observed_at TIMESTAMPTZ,
    UNIQUE (decision_ref, target_copy_ref, target_copy_version_ref,
            pep_or_system_ref)
);

CREATE INDEX legacy_observation_lookup
  ON legacy_label_observations(
    taxonomy_version_ref, canonical_label_code,
    source_asset_ref, source_field_path
  );
CREATE INDEX mapping_rule_lookup
  ON mapping_rule_versions(
    taxonomy_version_ref, canonical_label_code,
    source_asset_ref, source_field_path,
    target_policy_version_ref
  );
CREATE INDEX mapped_copy_unverified
  ON mapped_copy_application_states(application_state, pep_or_system_ref);
```

### Important limitations of the sample schema

- Rules currently match **exact field/path/schema**; wildcard/nested conditions require a formal parser and precedence rather than arbitrary SQL `LIKE '%phone%'`.
- `target_category_refs` and `output_control_refs` JSONB hold approved references; canonical schema and registry constraints are needed.
- `label_mapping_decisions` stores 1 decision per (observation, target-policy version); production may need **immutable decision revisions**, never overwriting history.
- Source copy inventory/holds/deletion ledger tables are not shown; those sources must be authoritative and must not be replaced by the label mapping registry.
- `mapped_copy_application_states` covers only **known copies**; missing vendor/backup/offline inventories remain a coverage gap.
- SQL does not automatically protect metadata: actor/tenant/copy refs are still linkable and require access/retention controls and auditing.
- If `source_label_code` is untrusted free text, normalize/bound it or use restricted evidence refs to prevent PII and injection into logs.

## 20. SQL queries for unmapped, ambiguous, and unverified copies

### Observations without a mapping decision

```sql
SELECT
    o.observation_ref,
    o.taxonomy_version_ref,
    o.canonical_label_code,
    o.source_asset_ref,
    o.source_field_path,
    o.source_schema_version_ref,
    o.coverage_ref
FROM legacy_label_observations AS o
LEFT JOIN label_mapping_decisions AS d
  ON d.observation_ref = o.observation_ref
 AND d.target_policy_version_ref = :approved_target_policy_version
WHERE d.decision_ref IS NULL
ORDER BY o.source_asset_ref, o.source_field_path;
```

These rows **do not yet have a decision in the registry**; do not infer that the data is PUBLIC, non-compliant, or deleted. Check scanner/ingest scope and source label validity.

### Finding rules with duplicate conditions that may cause ambiguity

```sql
SELECT
    taxonomy_version_ref,
    canonical_label_code,
    source_asset_ref,
    source_field_path,
    source_schema_version_ref,
    target_policy_version_ref,
    COUNT(*) AS rule_count
FROM mapping_rule_versions
WHERE rule_decision = 'AUTO_APPLY'
GROUP BY
    taxonomy_version_ref,
    canonical_label_code,
    source_asset_ref,
    source_field_path,
    source_schema_version_ref,
    target_policy_version_ref
HAVING COUNT(*) > 1;
```

This query groups rules with the same key **without checking overlapping effective windows**. For a given time window, two rules might not overlap; production should use temporal interval constraints or overlap queries with approved semantics. Do not auto-select `MAX(rule_version_ref)` because that is merely a string.

### Unverified target copies

```sql
SELECT
    d.decision_ref,
    o.source_asset_ref,
    o.source_field_path,
    a.target_copy_ref,
    a.target_copy_version_ref,
    a.pep_or_system_ref,
    a.application_state,
    a.applied_policy_version_ref
FROM label_mapping_decisions AS d
JOIN legacy_label_observations AS o
  ON o.observation_ref = d.observation_ref
JOIN mapped_copy_application_states AS a
  ON a.decision_ref = d.decision_ref
WHERE d.target_policy_version_ref = :approved_target_policy_version
  AND a.application_state <> 'VERIFIED_IN_SCOPE'
ORDER BY o.source_asset_ref, a.pep_or_system_ref, a.target_copy_ref;
```

**Do not confuse "0 rows" with all copies verified:** an inner-join query does not show **uninventoried copies or uncreated decisions**. Dashboards must include **denominators from the asset/copy/sensor inventory** and UNKNOWN states.

## 21. Java/Spring Boot pseudocode: versioned, fail-safe mapping

This Java-style example is **not compile-ready**. The goal is to illustrate how to prevent untrusted labels or "first matching rule" from opening permissions.

```java
MappingOutcome mapLegacyLabel(
        VerifiedMigrationWorker worker,
        LegacyLabelObservation event) {

    if (!sourceIdentity.isAuthenticated(event.emitterRef())
            || !migrationIam.canProcess(worker, event.sourceSystemRef())
            || !eventSchema.isSupported(event)) {
        return MappingOutcome.reject("UNTRUSTED_SOURCE");
    }

    // Never infer source taxonomy from raw label text alone.
    TrustedLegacyTaxonomy taxonomy = taxonomyHistory.loadAt(
        event.sourceSystemRef(),
        event.sourceTaxonomyVersionRef(),
        event.classificationEffectiveAt()
    );
    TrustedAssetVersion asset = catalog.loadExact(
        event.sourceAssetRef(),
        event.fieldPath(),
        event.schemaVersionRef(),
        event.verifiedTenantScopeRef()
    );
    TargetPolicyVersion targetPolicy =
        targetPolicyRegistry.loadApproved(event.targetPolicyVersionRef());

    if (taxonomy == null || asset == null || targetPolicy == null) {
        return reviewQueue.restrictAndQueue(event, "UNKNOWN_CONTEXT");
    }

    CanonicalLabel canonical = canonicalizer.normalizeForTaxonomy(
        taxonomy, event.rawLabelEvidenceRef()
    );
    if (canonical == null || canonical.hasCollision()) {
        return reviewQueue.restrictAndQueue(event, "UNKNOWN_OR_COLLISION");
    }

    List<ApprovedMappingRule> candidates = rules.findExactAt(
        taxonomy.versionRef(), canonical.code(),
        asset.reference(), asset.fieldPath(),
        asset.schemaVersionRef(), targetPolicy.versionRef(),
        event.classificationEffectiveAt()
    );
    if (candidates.size() != 1) {
        return reviewQueue.restrictAndQueue(
            event, candidates.isEmpty() ? "UNMAPPED" : "CONFLICT"
        );
    }

    ApprovedMappingRule rule = candidates.get(0);
    CurrentDataRestrictions restrictions = lifecycle.loadCurrent(
        asset.reference(), event.verifiedTenantScopeRef()
    );

    if (restrictions == null || !rule.isApprovedFor(asset)
            || rule.wouldRemoveMandatoryControls(restrictions)
            || !downgradeAuthority.approvesIfRequired(
                  asset, rule, targetPolicy)) {
        return reviewQueue.restrictAndQueue(
            event, "INSUFFICIENT_MAPPING_AUTHORITY"
        );
    }

    // This is an immutable decision; not proof of applied PEPs.
    MappingDecision decision = registry.recordIdempotentDecision(
        event.opaqueObservationRef(), rule.versionRef(),
        targetPolicy.versionRef(), asset.versionRef(),
        rule.targetSensitivityAndCategories(),
        restrictions.currentVersionRef()
    );

    // Use transactional outbox in the SAME trusted DB transaction
    // that records the decision, then fan out asynchronously.
    outbox.recordApplyMappingIntent(
        decision.reference(), decision.targetControlsRef()
    );

    return MappingOutcome.acceptedPendingVerification(
        decision.reference()
    );
}
```

### Real-world risks in the Java-style snippet to address

- `rawLabelEvidenceRef()` could be spoofed or point to wrong data; the canonicalizer must read trusted controlled metadata.
- The idempotency key must bind **source observation/version + mapping rule/version + target policy/version**; retries must not create arbitrary multiple decisions.
- `registry.record...` and `outbox.record...` must execute in the **same transaction**; it is not truly safe if the two calls hit two independent datastores.
- **Revalidate lifecycle/hold authority** close to the apply/serve point, not only at decision creation.
- `candidates.size()==1` does not prove the rule is compatible with purpose, field semantics, and retention: require approved models and tests.
- **Source-level protection floor** is only an input; when categories are missing, route to review rather than inventing a legal basis.
- Approval/declassification may require multi-review; never let operators self-downgrade.
- During cutover, some PEPs have not yet applied the target policy; `acceptedPendingVerification` does not mean `completed`.
- Errors/audits must log only **opaque refs, codes, and versions**, never raw samples or secrets.

## 22. Transactions, outbox, and asynchronous propagation

A mapping may succeed in the registry yet fail in Kafka, the warehouse, search index, vendor, or policy gateway. There is no shared atomic commit across all systems.

```mermaid
sequenceDiagram
    participant W as Migration worker
    participant R as Mapping decision registry
    participant O as Transactional outbox
    participant P as PEP / data plane
    participant C as Copy inventory
    participant V as Effective verifier

    W->>R: Store immutable approved decision
    R->>O: Store apply intent in same transaction
    O-->>P: Publish versioned mapping/control update
    P-->>O: Applied or partial acknowledgment
    P->>C: Discover/record affected copy versions
    V->>P: Test actor/tenant/field permissions
    V->>C: Verify per-target data/label obligations
    C-->>R: Store target evidence refs and coverage
    V-->>R: Mark verified only within tested scope
```

### Distinguishing states

```text
OBSERVED_LEGACY_LABEL
MAPPING_CANDIDATE
UNKNOWN_OR_CONFLICT_REVIEW
MAPPING_DECISION_APPROVED
MAPPING_DECISION_PERSISTED
PEP_APPLY_REQUESTED
PEP_APPLIED
PEP_EFFECTIVE_TEST_PASSED
COPY_RECONCILED_IN_SCOPE
CLOSED_VERIFIED_SCOPE
CLOSED_WITH_RESIDUALS
```

- `PEP_APPLIED` may only confirm config deployment; **testing actual output/access** proves effectiveness within the measured scope.
- A lagging or offline downstream consumer must be recorded as `PARTIAL/UNKNOWN` with an owner and retry.
- **Duplicate/out-of-order events** must use version guards and idempotency, never last-arrival-wins.
- Do not use `source_label_migrated=true` to drop legacy access checks before every corresponding PEP is ready.
- If old/new policies are incompatible during a mixed phase, apply **approved conservative handling** to avoid opening raw access; report risk/business degradation transparently.
- Propagation may drop fields expected by a consumer; a compatibility plan, schema contract, and business testing are required.

## 23. Data contracts and API/event compatibility when changing labels

New labels often change **field visibility, masking, serializer behavior, purpose, and recipient rights**. Adding `classification_v2` to JSON is insufficient if consumers still use the old label to grant raw data.

For example, a legacy API serving:

```json
{
  "order_ref": "order_demo_021",
  "legacy_label": "PRIVATE",
  "delivery_phone": "synthetic-contact-marker",
  "amount_minor": 135000
}
```

The new contract for **Finance** should only contain:

```json
{
  "contract_ref": "finance_order_projection_v3",
  "policy_ref": "target_classification_policy_v8",
  "order_ref": "order_demo_021",
  "amount_minor": 135000,
  "currency": "VND"
}
```

The **Shipping** contract may include the raw phone number, but must bind it to task/tenant and approved purpose. Do not reuse the same `OrderEntity` across all personas.

Verify **actual serialized output** across HTTP, JSON/protobuf/Avro, CSV/Office/PDF, object exports, broker events, and downstream transforms. New schemas with unknown fields, nested paths, or legacy aliases must trigger review, never auto-PUBLIC. Topic ACLs do not replace per-message field/purpose policies. When a legacy consumer interprets `PRIVATE` as "staff-only" and the target `INTERNAL` is broader, compatibility fallbacks must avoid widening permissions. Legacy retries/DLQs carrying old labels/data must still be interpreted per source version and checked against current restrictions.

## 24. Database backfill: versioned metadata and optimistic guards

| Technique | When useful | Risk |
| --- | --- | --- |
| **In-place update** | Simple dataset, full history kept elsewhere. | Overwrites evidence and races with live writes. |
| **Sidecar/new columns** | Dual-read, shadow comparison. | Old/new policies diverge. |
| **Immutable decision registry** | Audit, approvals, historical replay. | Requires joins/version-aware queries. |
| **Read-time translation** | Legacy storage hard to migrate immediately. | Latency, stale cache, mapping service outage. |
| **Write-time translation** | New records emit target metadata. | Backups/old events still need legacy logic. |
| **Batch backfill** | Millions of source labels. | Throttling, tenant mix-up, stale writes. |

Segment batches by **source/taxonomy version/asset/field/schema/tenant/copy**, never an organization-wide `UPDATE ... WHERE old='PRIVATE'`. Only update when the approved target decision still matches the source version. Live writes require optimistic concurrency and a single source of truth, not last-arrival-wins.

### Illustrative conditional metadata update SQL

```sql
CREATE TABLE migration_demo_labels (
    asset_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    legacy_label_code TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    target_sensitivity_ref TEXT,
    mapping_decision_ref UUID,
    mapped_source_version BIGINT,
    PRIMARY KEY (asset_ref, tenant_scope_ref, field_path)
);

-- All :params must be trusted approved registry values.
UPDATE migration_demo_labels
SET target_sensitivity_ref = :approved_target_sensitivity,
    mapping_decision_ref = :approved_decision_ref,
    mapped_source_version = :source_version
WHERE asset_ref = :asset_ref
  AND tenant_scope_ref = :tenant_ref
  AND field_path = :field_path
  AND source_version = :source_version
  AND (mapped_source_version IS NULL
       OR mapped_source_version <= :source_version);
```

This is **not yet a production solution**: it lacks current hold/deletion checks, source label provenance, approved category/purpose controls, transactions/locks, and per-copy propagation. The SQL only illustrates a condition to avoid overwriting newer metadata; it must not be used to self-grant permissions.

## 25. Copy lineage: the primary does not represent every system

| Target | Mapping risk | Verification |
| --- | --- | --- |
| **Primary DB** | Field tags changed but old grants remain. | Actual role/tenant/column query tests. |
| **Read replica** | Version/ACL/DDL lag. | Source/replica comparison and effective denial. |
| **Warehouse** | Raw contact becomes INTERNAL for sales calculations. | Approved projection, source lineage, purpose. |
| **Search index** | Document fields/filters hold raw Restricted data. | Search results/access and indexing rules. |
| **Vector store** | Embeddings from support notes auto-declassified. | Derived-data category/inference risk, tenant rights. |
| **Cache** | Full profile/cache v1 still returns phone. | Purge/rebuild, no stale refill. |
| **Broker/DLQ** | Old `PRIVATE` message misread by new consumer. | Schema/time-aware translation and replay tests. |
| **Object exports** | CSV/ZIP lacks target metadata. | Object version/manifest, recipient, and TTL. |
| **Vendor/SaaS** | Same label string, different vendor semantics. | Contract/processor evidence. |
| **CI artifacts** | Old "synthetic" copy is actually production-derived. | Source provenance and artifact scan. |
| **Backup/DR** | Historical snapshot holds old labels/permissions. | Current policy and ledger before serving. |

Any destination capable of spawning new copies needs **purpose/owner/retention/disposition**, including logs, snapshots, and offline downloads. A single migration of the primary cannot prove these paths are safe.

## 26. Retention, holds, and deletion must not be turned into label levels

A legacy `KEEP`/`ARCHIVE` tag may express retention or a hold, **not sensitivity**. Do not convert that tag directly into `RESTRICTED` and lose the preservation authority of the record.

For example, within the same order:

- `invoice_ref` and amount are Financial Records, which may need retention per record policy.
- `delivery_phone`/address have a fulfillment purpose, whose need may expire before the invoice.
- `support_note` is free text, which may contain PII/secrets and require scoped review.
- `security_audit_ref` may need retention as evidence under a valid hold.

**Separate decisions:** classification defines handling; purpose/necessity defines whether processing is allowed; retention/hold defines preserve/disposition; the deletion ledger defines current restrictions. A hold does not authorize broad raw sharing, and deleting a phone number must not delete valid invoices/evidence.

Typical precedence is: **current restrictions/approved deletion → current hold authority → record-type retention policy → legacy label only as semantic evidence**. Do not treat a legacy `KEEP_FOREVER` as an indefinite hold without authority.

## 27. Backup/restore and replay: do not resurrect deleted data

```text
D0: Backup contains R.delivery_phone v10, label PRIVATE.
D1: Target policy classifies contact RESTRICTED.
D1: Trusted deletion decision DELETE_FIELD version v11.
D2: Old backup restored into isolated, non-serving target.
D3: Map old label using source/taxonomy version valid at D0.
D4: Apply CURRENT deletion ledger v11 and permissions.
D5: Test Finance raw deny; Support masked; Shipping scoped.
D6: Old CDC UPSERT v10 cannot overwrite the deletion v11.
```

```mermaid
flowchart TD
    OLD[("Legacy backup D0")] --> ISO["Isolated restore, no serving"]
    SRC[("Historical taxonomy / source version")] --> MAP["Resolve historical mapping"]
    POL[("Current approved target policy")] --> MAP
    ISO --> MAP
    LED[("Current deletion/hold/restriction ledger")] --> REC["Apply latest authorized restrictions"]
    MAP --> REC
    REC --> CHECK{"All current obligations reconciled?"}
    CHECK -- "No/unknown" --> STOP["Quarantine and investigate"]
    CHECK -- "Yes" --> TEST["Synthetic access/deletion regression"]
    TEST --> OK{"Tests pass?"}
    OK -- "No" --> STOP
    OK -- "Yes" --> SERVE["Permit scoped recovery"]
```

Restores must never use the label table, permissions, or deletion ledger from the **same old snapshot** as current authority. A historical backup may remain valid for DR/holds yet still be barred from re-serving a deleted contact. If the mapping/ledger is unavailable, choose an approved restricted recovery plan; never default to raw. Test with synthetic data first, isolate production-derived drills, and never grant CI read-all.

## 28. IAM, KMS, masking, and permissions must be migrated intentionally

| Control | Failure if only changing label | Effective test |
| --- | --- | --- |
| API/ABAC | `PRIVATE` → `INTERNAL` lets Support view raw data. | Test role/action/purpose/field/tenant at HTTP boundary. |
| DB/RLS | Tenant rows are right, but phone column stays visible. | Row isolation **and** column projection. |
| Inherited grants | Service account has table-wide SELECT. | Effective roles/views/grants, not mere RBAC config. |
| KMS | Copy encrypted, yet CI role decrypts cross-account. | Authorized and denied decrypt role tests. |
| Object storage | Tag changed while public ACL stays active. | Actual anonymous/read tests. |
| Broker | Topic ACL permits full payload. | Producer contract/consumer field permissions. |
| DLP | Rules still look up the legacy label. | Synthetic secret/PII egress negative tests. |
| Vendor | Contract "Private" differs from internal semantics. | External recipient and subprocessor scope review. |
| Restore | Snapshot re-enables legacy IAM grants. | Current IAM/deletion gate before serving. |

A legacy `MASKED` label may only indicate UI phone masking, **without making the raw source less sensitive**. Field projection must restrict at the API/serializer, not just the UI. Encryption also does not eliminate necessity/retention; encryption must pair with effective key-scoped access.

## 29. DLP, unstructured documents, and reclassification

Fields like `support_note`, PDFs/Office docs, emails, screenshots, OCR, nested JSON, logs, and embeddings may contain categories not reflected by legacy labels.

Safe practices:

1. **Metadata/schema/lineage-first** to identify source and category candidates.
2. Bounded content scans with authority, **without storing raw matches in SIEM/tickets**.
3. Unknown/encrypted/unsupported parser states must become `UNKNOWN_COVERAGE`, not "clean."
4. Check comments, hidden sheets, metadata, attachments, nested paths, and OCR text.
5. ML/DLP guesses have false positives/false negatives; use confidence/reviewers.
6. Derived vectors/AI summaries are not automatically anonymous; check inference/linkability.
7. Reclassification re-evaluates data with new evidence; **mapping** only translates known legacy label meanings.
8. Declassification/downward sensitivity requires authority and may require verifying irreversible transformation.
9. Retention/holds are independent of ML-guessed categories.
10. Use synthetic test canaries to verify scanner paths and minimize production raw reads.

**Never infer "no PII detected = PUBLIC"** if the scanner only supports a subset of file formats or lacks tenant/region permissions.

## 30. Telemetry and CI: do not create a new PII warehouse during migration

A migration worker logging `before_label/after_label` per record can leak subject IDs, especially when free-form labels contain customer names. Log **opaque refs, source taxonomy/version, rule/decision IDs, outcome, coverage, and reason codes**.

```json
{
  "event_kind": "LEGACY_LABEL_MAPPING_APPLIED",
  "event_ref": "map_event_demo_42",
  "mapping_set_ref": "commerce_label_migration_v4",
  "source_taxonomy_ref": "crm_labels_v1",
  "canonical_legacy_code": "PRIVATE",
  "asset_ref": "orders.delivery_phone",
  "source_schema_version_ref": "order_schema_v12",
  "target_policy_version_ref": "data_classification_policy_v8",
  "target_category_ref": "PERSONAL_CONTACT",
  "target_sensitivity_ref": "RESTRICTED",
  "decision_ref": "mapping_decision_demo_009",
  "outcome": "APPLIED_PENDING_EFFECTIVE_TEST",
  "raw_customer_values_logged": false
}
```

- Do not attach email/phone/customer ID to Prometheus labels or span attributes.
- Failed-row reports use opaque observation refs and a restricted evidence store when needed.
- Do not upload production DB backups/CSV dumps into PR/CI artifacts.
- Container/OCI layers, test volumes, JUnit reports, screenshots/HARs, and caches are separate copies.
- `synthetic=true` must have proven provenance; hashing prod emails does not create an anonymous fixture by default.
- High-privilege CI policy validators/publishers must run in trusted workflows isolated from untrusted PR code.
- Gaps in parser/DLP/CI scan coverage must carry a state, never auto-pass.

## 31. Third-party, SaaS, and cross-region mapping

A SaaS may interpret `PRIVATE` differently from internal CRM, or only apply labels at the document level. Source → vendor transfers must verify controller/processor/subprocessor roles, categories, approved purposes, retention/backups/regions, and actual access.

| Output from vendor | Permitted conclusion |
| --- | --- |
| Config/metadata mapping ACK | Vendor received the request; does not prove all copies changed. |
| Provider target readback | Target state observed within scope. |
| Effective access negative test | Disallowed permission path blocked when tested. |
| Contractual attestation | Vendor confirms within the scope/period/limits of the attestation. |
| Subprocessor confirmation | Flow-down action has evidence of the corresponding grade. |
| Offline or unobservable target | PARTIAL/UNKNOWN with owner and follow-up. |

- Vendor lacks field-level labels → restrict raw transfer/recipients, review contractual controls.
- AI/OCR/vector/log/backup copies need separate inventory; "no training" does not mean no logs.
- Expired links do not revoke already downloaded offline files.
- Offboarding must revoke actual OAuth/refresh tokens/SSO/ETL/webhook retries and handle existing data copies.
- Region B may lack sensors/PEPs; do not count it 100% migrated just because Region A finished.

## 32. Multi-phase rollout: shadow → dual → enforce → retire

```mermaid
flowchart LR
    DISC["Inventory + source taxonomy history"] --> DESIGN["Approved mapping, conflict review"]
    DESIGN --> SHADOW["Shadow compare decisions; no new raw grants"]
    SHADOW --> DUAL["Dual-read/write + versioned outbox"]
    DUAL --> PILOT["Canary PEP deploy and effective tests"]
    PILOT --> ROLL["Cohort rollout + copy reconciliation"]
    ROLL --> RETIRE["Retire legacy readers, keep history"]
    PILOT --> BLOCK["Quarantine/regress on unsafe mismatch"]
    BLOCK --> DESIGN
```

**Preparation phase:** Freeze approved taxonomy/mapping set, check source/copy inventory, version history, policies/recipients/retention/holds, and baseline effective access.

**Shadow phase:** Compute target labels **without altering data-plane permissions**; count unknowns/collisions/underclassification, review risk cohorts, and avoid logging raw rows. Shadow "100% mapped" is insufficient if only scanning the primary.

**Dual phase:** Sources write/emit target decisions alongside legacy interpretation refs for compatibility. Use transactional outbox and idempotency to update PEPs/data contracts/copies; log lag/partials. **Do not remove legacy protections before new PEPs enforce.**

**Canary phase:** Roll out by asset/tenant/region with control tests: Finance denied raw phone, Support masked, role A cannot read tenant B, raw exports do not reach vendors. Block the cohort if actual output violates policy.

**Full phase:** Reconcile replicas/search/warehouse/CI/backups/vendors along with owners for unknowns. Scale rollout based on evidence, never bowing to deadlines to auto-downgrade labels.

**Retire phase:** Remove legacy label-dependent security paths only after coverage/versions/PEPs/retention gates are satisfied. Retain historical taxonomy references to interpret old events/backups without retaining raw data beyond purpose.

## 33. Dual-read/dual-write compatibility window

| State | Read/write decision |
| --- | --- |
| **Legacy-only + approved exact rule** | Resolve by source/time/field; apply current rights before serving. |
| **Legacy-only + no match/conflict** | Restricted review; no Public fallback. |
| **Dual labels consistent** | Target policy used once effective controls are verified. |
| **Dual labels mismatch** | Quarantine/reconcile; never pick the lower label. |
| **Target-only current schema** | Enforce target category/purpose/retention. |
| **Historical backup/replay** | Interpret old label at historical time; apply current deletion/rights before serving. |

Some systems use the **intersection of permissions** (legacy AND target) for sensitive actions during migration to avoid widening access. However, multi-dimensional policies have obligations of incompatible types; **approved rule semantics** are required rather than arbitrary bitwise/ordinal operators. For example, if legacy lets Finance view masked phones while target forbids Finance phone access completely, the intersection must **deny**, never allow masked access merely because one side permits it.

Live writes require source watermarks/versions so batch backfills do not overwrite newer targets. Duplicate event writes must be idempotent; policy service timeouts must never default to PUBLIC, instead applying approved action-specific degraded behavior. There must be an **owner and deadline to retire compatibility mode**; keeping two policy sources indefinitely easily creates backdoors.

## 34. Rollback and recovery: reverting configuration does not mean reverting permissions

A migration plan must have **stop conditions and rollback procedures**, but a flawed rollback can restore **legacy broad grants, unmasked exports, stale labels, or deleted contacts**.

### Types of rollback

| Type | Allowed under conditions | Strictly avoid |
| --- | --- | --- |
| **Pause worker/batch** | Preserve decisions/partial states, stop new writes. | Erasing history and assuming no changes occurred. |
| **Rollback deployment** | Current policy gates remain mandatory; rights do not relax. | Returning to old code that serializes the full entity. |
| **Switch reader target→legacy** | Historical interpretation matches source/time, equal or stricter protection. | Bypassing authoritative target classification. |
| **Rollback mapping decision** | Superseding version/approval, idempotent reconciliation. | Overwriting history and defaulting to PUBLIC. |
| **Rebuild index/cache** | Use trusted current classification/deletion ledger. | Refilling from snapshots/old raw events. |
| **Restore snapshot** | Isolated restore, reapply current permissions/restrictions. | Serving old data before applying the ledger. |
| **Revoke exception** | Revoke JIT grants and run post-use review. | Keeping a raw-read service token "for easy fixes." |

**Recommended stop conditions:** Detection of unauthorized raw delivery, unapproved lower-level mapping, legal-hold loss, missing current deletion ledger, cross-tenant access, unobservable high-risk routes, prolonged PEP drift, or unexpected external sharing. Do not perform destructive cleanup automatically upon seeing a single anomaly.

### Compensating controls during rollback

When a new PEP fails, one can **temporarily deny high-risk exports**, degrade functionality to masked/aggregated mode, or isolate queues per the approved plan. This does not mean halting all business operations indefinitely: owners must design **action-specific degraded modes**, time limits, and notifications while preserving valid records.

### A rollback report must include

- Cohort/asset/tenant/time and before/after mapping/PEP versions.
- Exactly which data-plane controls remain effective, with negative tests.
- Applied decisions/copies and items remaining PARTIAL.
- Any external downloads/unknown vendor copies.
- Current hold/deletion ledger checks, stale replay/restore tests.
- Root cause, owner, next retry approval, and residual risk.

## 35. Monitoring migration coverage, drift, and bounded outcomes

A migration dashboard should separate **label conversion status**, **effective control status**, and **business/data quality status**.

| SLI/KPI | Required denominator/source | Misconception to avoid |
| --- | --- | --- |
| **Source label inventory coverage** | Observed distinct label scopes / eligible sources/fields/tenants/versions. | Primary `SELECT DISTINCT` covers all logs/backups. |
| **Approved mapping rule coverage** | Observations with unique approved match / inspected observations. | High auto-apply implies correct semantics. |
| **Unknown/conflict rate** | Unknown/colliding/multi-rule observations / eligible observations. | Dropping unknowns from denominator to inflate completion. |
| **Context-specific mapping completeness** | Fields with full source/schema/purpose-category evidence. | One string mapping applies to every field. |
| **Potential downgrade backlog** | Lower-protection candidates lacking approval. | Downgrading to meet deadlines. |
| **Mapping version drift** | Mismatched source/target policy/PEP versions / eligible PEPs. | Code merged equals deployment complete. |
| **Effective access test coverage** | Actor/field/tenant/recipient cases tested / approved cases. | One superuser read test proves RLS. |
| **Output contract compliance** | Actual API/export/event schemas passing / required outputs. | Schema annotations suffice without inspecting bytes. |
| **Copy propagation verification** | Verified copies / known required affected copies. | Primary batch mapping equals all copies. |
| **Unknown vendor/backup coverage** | Unobservable sources/copies by risk/age/owner. | Vendor attestations equal per-byte proof. |
| **Retention/hold reconciliation** | Rules/targets matching current authority. | Legacy KEEP flag equals lawful indefinite hold. |
| **Resurrection regression** | Restored/replayed old snapshots meeting current ledger. | Deleting source DB is sufficient. |
| **Incident/change lead time** | Event→triage→contain→effective retest. | "Alert silenced" equals fixed. |
| **False-positive mapping findings** | Reviewed FP per rule/version and sample coverage. | Disabling all conflict detectors for green KPIs. |
| **Audit data leakage** | Evidence/CI logs without raw sensitive samples, parser coverage. | More raw logging makes better monitoring. |
| **Rollback integrity** | Rollbacks preserving current policy and lifecycle tests. | Old app serving equals safe rollback. |

### Metrics must not contain raw identifiers

```text
label_migration_observation_total{
  source_class="crm|billing|helpdesk|warehouse",
  status="mapped|review|unknown|conflict"
}

label_migration_control_state{
  control_kind="api|db|broker|warehouse|vendor|backup",
  state="applied|verified|partial|unobservable"
}

label_migration_policy_version_drift_total{
  control_kind="api|db|broker|export",
  severity="review|high"
}
```

These are **illustrative metric names**; instrument types, temporality, and labels must match the real platform. Never put customer emails/phones/order_refs or free-form labels in metric tags. **Sensor heartbeats and catalog denominators** are required, as 0 events may simply mean the collector stopped running.

### Trustworthy completion rates

Instead of "99.9% rows remapped," report:

- % of eligible sources/fields with approved semantic mappings.
- % of high-risk fields with actual PEP negative tests.
- % of known copy targets with evidence and mapping versions.
- Unknown/unsupported categories, vendor regions, and backups.
- Count of open exceptions, pending downgrade approvals, deadlines/review owners.
- Time to detect drift/correct unsafe behavior and regression rate.

**Never equate 100% mapping rules applied with 100% legal/privacy compliance**, as current processing purposes, retention, and legal bases still require independent governance.

## 36. Runbook when mapping is wrong or data exposure is discovered

### A — Triage the finding

1. Record `finding_ref`, source taxonomy/version, original label code/provenance, mapping rule/target policy version, field/schema/tenant, and target PEP.
2. Identify the failure: unknown/collision, semantic mismatch, unapproved downgrade, purpose/retention loss, control deployment drift, or actual raw exposure.
3. Distinguish **blocked attempt**, **configuration risk**, **confirmed unauthorized delivery**, and **coverage gap**.
4. Check current holds/deletion restrictions and external recipients before touching data.
5. Determine scope across source→copy lineage/region/tenant/time.

### B — Containment and remediation

6. Halt affected cohorts or high-risk exports under the faulty mapping rule; restrict raw permissions per authority.
7. Revoke grants/share links/service tokens within scope; for leaked live credentials, trigger the incident/rotation workflow.
8. Preserve valid evidence and chain-of-custody; **never paste raw data into tickets**.
9. Move the case to `REVIEW_REQUIRED/CONFLICT` and engage steward/security/records owners to resolve semantics.
10. Create an approved **new mapping rule version**; never silently rewrite history.
11. Fix PEPs/data contracts/schema projections and affected downstream areas.
12. Investigate data copies: exports/warehouse/search/cache/SaaS/AI/logs/CI/backups/offline.
13. For deletions/holds, handle field/record copies per authoritative decision; do not delete entire orders or backup chains indiscriminately.

### C — Retest and close

14. Test synthetic source/version/field collisions and wrong-tenant/recipient cases.
15. Verify actual response/event/export bytes for unauthorized personas contain no raw data.
16. Ensure stale backups/replays do not restore deleted fields or old access grants.
17. Reconcile per-copy states, direct/contractual/unknown evidence, lag, and owners.
18. Verify policy versions on production PEPs, not just Git merge/PR passes.
19. Close the finding within **verified scope and residuals**, never "all records globally safe" while unobservable targets remain.
20. Add a regression fixture/rule for the offending source label version.

### Useful root-cause classification

- **Policy design:** Target taxonomy or purpose semantics missing.
- **Source ambiguity:** Legacy label held multiple meanings or lacked documentation.
- **Normalization:** Case/Unicode/leading-zero collision.
- **Versioning:** Incorrect event-time join, stale rule/cache.
- **Authorization:** Mapping altered roles/ACLs/KMS without verification.
- **Propagation:** Consumers/backups/vendors did not receive or understand the target.
- **Data lifecycle:** Retention/holds collapsed, deletion ledger not applied.
- **Evidence gap:** Missing scanner parser/region/tokens.
- **Operational failure:** Worker timeout, retry race, partial rollout.
- **Human governance:** Self-approval, ignored unknowns, or global downgrade.

## 37. Test matrix for mapping rules and enforcement

| ID | Synthetic context | Test | Expected result |
| --- | --- | --- | --- |
| M01 | CRM v1 `PUB_WEB` product description | Exact approved mapping. | PUBLIC/PRODUCT_CONTENT, only within approved asset/schema. |
| M02 | CRM v1 `PRIVATE` shipping phone | Field-specific rule. | RESTRICTED/PERSONAL_CONTACT + masking obligations. |
| M03 | CRM v1 `PRIVATE` auth token | Same label, different field. | CREDENTIAL controls, not phone rule. |
| M04 | Billing `FINANCE` invoice | Category mapping and retention separation. | FINANCIAL_RECORD, no arbitrary common TTL. |
| M05 | Legacy `KEEP` | Hold/retention ambiguity. | REVIEW authority; no auto-delete. |
| M06 | Unknown `X99` | No exact match. | UNKNOWN_RESTRICTED_REVIEW, no default Public. |
| M07 | Source v1 `INT` / source v2 `INT` | Historical meaning changed. | Different time/version decisions, no global alias. |
| M08 | Same exact keys, two auto rules | Collision. | CONFLICT, no nondeterministic first rule. |
| M09 | Untrusted client `PUBLIC` override | Spoof attempt. | Ignore/deny, trusted registry only. |
| M10 | Source field schema renamed | Alias/contract mismatch. | Review/migration rule version update. |
| M11 | Nested `metadata.contact.phone` | Path mapping. | Restricted or coverage UNKNOWN, not ignored. |
| M12 | Container INTERNAL, field Restricted | Inherited floor. | Field protection not downgraded. |
| M13 | Output class `MASKED` | Not a sensitivity. | Preserve raw source classification. |
| M14 | Mapping lowers sensitivity | Missing authority. | Reject until explicit reviewed approval. |
| M15 | Empty/NULL legacy label | No evidence. | Review/quarantine, not Public. |
| M16 | Locale/Unicode variants | Normalization. | Approved alias only; collision detected. |
| M17 | Leading-zero code `01` vs `1` | Canonicalization. | Preserve semantics if distinct. |
| M18 | Sensitive target control not deployed | Policy vs PEP. | PARTIAL, not completed. |
| M19 | Finance export phone | Effective output test. | Deny/absent raw contact in serialized bytes. |
| M20 | Support masked view | UI vs JSON. | Raw phone absent from network body. |
| M21 | Tenant A/B access | Cross-tenant test. | Unauthorized row/field denied. |
| M22 | Old topic event replay | Current restriction. | Stale data cannot overwrite deletion ledger. |
| M23 | Backup D0 restored after D1 | Anti-resurrection. | Restricted no-serving until ledger/current policy applied. |
| M24 | Copy B missing | Coverage. | UNKNOWN with owner, not 100% migrated. |
| M25 | Vendor certificate vague | Evidence quality. | Contractual-attested only, scope gaps. |
| M26 | Mapping batch interrupted | Idempotency. | Resume without mismatched versions. |
| M27 | Dual-read old/new conflict | Compatibility. | Restrict/review, no broad permit. |
| M28 | Policy registry unavailable | Degraded mode. | Fail-safe per approved action, no Public fallback. |
| M29 | Rollback after rights revoked | Safe rollback. | Old broad grant never restored. |
| M30 | Analyst sees raw in audit | Monitoring data minimization. | Metadata-only/restricted evidence, finding raised. |

### JUnit-style pseudocode for invariants

```java
@Test
void unknownLegacyLabelNeverBecomesPublic() {
    MappingOutcome result = mapper.evaluate(
        syntheticObservation("unknown_src", "v1", "X99", "orders.note"));
    assertEquals("REVIEW_REQUIRED", result.state());
    assertFalse(result.grantsPublicAccess());
}

@Test
void sameStringDifferentSourceHasDifferentSemantics() {
    MappingOutcome a = mapper.evaluate(
        syntheticObservation("crm", "v1", "INT", "orders.note"));
    MappingOutcome b = mapper.evaluate(
        syntheticObservation("ops", "v3", "INT", "incident.flag"));
    assertNotEquals(a.semanticDecisionRef(), b.semanticDecisionRef());
}

@Test
void oldSnapshotDoesNotResurrectContact() {
    RestoredTarget t = restoreSyntheticD0();
    t.applyCurrentDeletionLedger("v11");
    assertNull(t.readAsFinance("tenant_demo_a", "R", "delivery_phone"));
    assertFalse(t.searchContains("synthetic_deleted_contact_marker"));
}
```

**This is test pseudocode, not compile-ready**; the second assertion is only valid for a fixture designed with two sources of differing semantics, not an axiom that every identical label string always maps differently. The third test checks **current authorization/ledger** in an isolated target, never running directly on a production backup.

## 38. Negative tests: detecting downgrades, mapping drift, copy loss, and false closure

All tests should use **synthetic data, non-functional fake secrets, test tenants, and provider sandboxes**. The objective is verifying **decision + effective enforcement + coverage**, without creating real PII leaks.

| Situation | Simulated error | Expected |
| --- | --- | --- |
| **Global string replace** | `PRIVATE` → `INTERNAL` across all sources. | Reject; context/version rules required. |
| **Unknown mapped Public** | Unrecognized code auto-mapped to PUBLIC. | Restrict/review; never silent downgrade. |
| **Null mapped Internal** | Empty label defaults to INTERNAL. | UNKNOWN and owner. |
| **Numeric code loss** | `001` parsed as integer 1. | Preserve source-specific distinction. |
| **Case-fold collision** | `Private`/`PRIVATE` have different legacy meanings. | Detect collision; approval before merge. |
| **Unicode normalization collision** | Similar glyphs represent distinct categories. | Trusted canonicalization and tests. |
| **Multi-source shared alias** | `INT` = Internal vs Incident. | Source/version binding, no global alias. |
| **Historical version wrong** | v2 rule applied to v1 event. | Temporal history evaluation. |
| **Arrival-time rule selection** | Late event received after new policy. | Evaluate event-effective mapping, not arrival alone. |
| **Unapproved target taxonomy** | Worker accepts DRAFT v9. | Reject target policy lacking approval. |
| **Source spoofed label** | Client declares `classification=PUBLIC`. | Ignore as authority, verify trusted source. |
| **Malicious asset path** | Caller invents field/tenant path. | Trusted catalog and path validation. |
| **Rule priority ambiguous** | Two matching approved rules conflict. | CONFLICT_REVIEW, not first-match. |
| **Overbroad wildcard** | `*.phone` rule matches token field. | Match exact category/field/version, stop broad mapping. |
| **Wrong tenant** | Rule for tenant A applied to B. | Scoped binding denies. |
| **Wrong schema version** | Field `contact` renamed or changed type. | Review and updated field contract. |
| **Table-level downgrade** | Table INTERNAL overwrites child Restricted. | Preserve field protection floor. |
| **Mixed document** | PDF has invoice and embedded raw contact. | Restrict bundle; scoped category review. |
| **Hidden Office content** | XLSX hidden sheet contains synthetic credential. | Parser coverage or UNKNOWN, no Public claim. |
| **Unsupported archive** | Encrypted ZIP cannot be scanned. | UNKNOWN, not clean. |
| **Nested JSON fields** | PII at `metadata.phone.value`. | Deep path/coverage tests. |
| **Free-text candidate** | ML classifier guesses safe with low confidence. | Steward review; no automatic downgrade. |
| **DLP false positive** | Fake token/phone marker in synthetic test. | Contextual review, scoped suppression. |
| **DLP false negative** | Sensitive marker encoded/format changed. | Coverage/eval feedback, no false assurance. |
| **Anonymization unproven** | Hashed email still cross-joins. | Linkability risk; no automatic Public. |
| **Masking misunderstood** | Label `MASKED` makes source Public. | Raw source remains governed. |
| **Category merged away** | FINANCIAL_RECORD and CONTACT both `CONFIDENTIAL`. | Preserve categories for purpose/retention. |
| **Retention flag as label** | `KEEP` treated as RESTRICTED only. | Hold/retention authority retained and reviewed. |
| **Illegal destructive action** | Mapping job deletes invoice on contact restriction. | Block; per-record/type authority. |
| **Hold added mid-job** | Mapping/reaper ignores new legal hold. | Current hold fence. |
| **Purpose drift** | Shipping contact reused in analytics. | Purpose-to-field/recipient contract deny. |
| **Recipient contract missing** | New SaaS export with mapped label. | Deny or restrict until approval. |
| **RLS-only reliance** | Support row valid but raw phone exposed. | Field-level test fails. |
| **Inherited DB grant** | Finance SELECT through legacy group. | Effective IAM/column review. |
| **KMS broad decrypt** | Shared key allows unrelated tenant access. | Scoped negative decrypt test. |
| **Public object ACL** | Storage tag Restricted but object publicly readable. | Actual access violation finding. |
| **Serializer over-share** | DTO auto-serializes full OrderEntity. | Final byte/schema contract fail. |
| **Broker payload full entity** | `OrderUpdated` sends contact to BI. | Minimal event projection gate. |
| **Old consumer ignores target** | Legacy label fallback opens raw read. | Conservative compatibility/no broad grant. |
| **Outbox gap** | Registry updated, no event to PEP. | PENDING/PARTIAL, reconcile. |
| **Duplicate apply** | Same event processed repeatedly. | Idempotent decision and copy refs. |
| **Stale batch overwrite** | Backfill v10 overwrites live v11 label. | Optimistic/source version guard. |
| **Out-of-order CDC** | Old event overwrites restriction. | Current deletion watermark reject. |
| **Restore old backup** | D0 raw field served after D1 delete. | No serving until ledger reconcile. |
| **Old IAM restored** | Disaster failover reactivates revoked token. | Current grants/secret rotation. |
| **Replica lag** | Primary target v8, region B still v1. | Per-copy PARTIAL and drift alert. |
| **Cache stale label** | Redis says INTERNAL after source Restricted. | Invalidate/versioned read policy. |
| **Search stale index** | Search returns raw contact despite label update. | Reindex/access negative tests. |
| **Vector re-identification** | Derived embedding classified Public by assumption. | Source lineage and inference review. |
| **Export offline copy** | Link revoked but recipient downloaded ZIP. | Residual recipient status, not verified delete. |
| **Vendor same-name different semantics** | SaaS `PRIVATE` maps to internal `PRIVATE` automatically. | Contract/domain review and target controls. |
| **Subprocessor omitted** | OCR provider retained extracted text. | Inventory and flow-down evidence gap. |
| **Missing scanner region** | Region B never observed. | Coverage UNKNOWN, not 100%. |
| **Sensor outage** | No telemetry, dashboard shows zero findings. | Heartbeat and gap alert. |
| **Metrics high cardinality** | Customer email in Prometheus label. | Reject; metadata-only counts. |
| **Raw audit sample** | Ticket contains customer phone/token. | Evidence handling violation. |
| **CI production fixture** | "synthetic" CSV copied from production. | Provenance gate, isolated policy. |
| **PR validator bypass** | Developer replaces test with `exit 0`. | Trusted independent CI gate. |
| **Rollback broad read** | Old version deploy opens raw API. | Current policy gates and negative tests. |
| **Self-approved downgrade** | Developer approves mapping change alone. | SoD enforcement. |
| **Retrospective exception** | Approval after exposure changes status. | No retroactive erasure of historical violation. |
| **Async provider ACK** | `202 Accepted` marked all data mapped/deleted. | Requested only; verify target. |
| **Delete 404 wrong scope** | API lacks permissions and sees no object. | Verify account/version, coverage unknown. |
| **Wrong KPI denominator** | Only primary migrated counted. | Include copies/regions/unknowns. |
| **Premature closure** | Batch done but PEP tests fail. | Cannot CLOSE_VERIFIED. |
| **Premature legacy removal** | Legacy readers deleted while old DLQ persists. | Compatibility window and replay tests. |
| **No backup version** | Restore from mutable `latest` alias. | Exact immutable generation guard. |
| **Hold inferred from name** | `KEEP_FOREVER` treated as authority. | Require authoritative hold decision. |

### Invariants for test assertions

```text
INVARIANT 1: no exact trusted source/version/context -> REVIEW, never PUBLIC.
INVARIANT 2: mapping alone does not grant actor/recipient/data access.
INVARIANT 3: category/retention/hold/deletion information is not discarded.
INVARIANT 4: old event/backup cannot overwrite current deletion restrictions.
INVARIANT 5: target metadata status != effective PEP verification.
INVARIANT 6: unknown copies/sensors remain in coverage denominator.
INVARIANT 7: rollback cannot resurrect raw data or legacy broad grants.
INVARIANT 8: audit, CI and monitoring do not create raw PII copies.
INVARIANT 9: rules/approvals/evidence are versioned and reviewable.
INVARIANT 10: migration success is scoped, measurable and honest.
```

## 39. Case study: consolidating CRM, billing, helpdesk, and warehouse labels post-M&A

**Hypothetical context:** A multi-tenant e-commerce enterprise just acquired another sales platform. The new platform uses Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, a BI warehouse, object storage, and a helpdesk SaaS. The organization wants to unify data classification under a new taxonomy because legacy labels were used for different purposes and permissions.

The goal is not merely assigning standard labels across **9 million hypothetical records**, but proving **correct fields/tenants/recipients/retention and effective permissions**, without creating out-of-purpose raw data copies during backfill. Connecting to real systems or using real PII is not required in this exercise.

### Legacy sources

| Source | Label | Actual discovered meaning | Risk of arbitrary mapping |
| --- | --- | --- | --- |
| **CRM A v1** | `PRIVATE` | Profile and contact used only for delivery/support tasks. | Auto INTERNAL exposes raw phone to Finance. |
| **CRM A v1** | `PUBLIC` | Products displayed on website, but private campaign drafts exist. | Lacks field/publication state context. |
| **Billing B v2** | `FINANCE` | Invoices, payment states, and refund-related records. | Loses subtype/retention if mapped only to CONFIDENTIAL. |
| **Billing B v2** | `KEEP` | Legacy cleanup disabled for certain records. | Does not prove all fields carry valid legal holds. |
| **Helpdesk C v3** | `AGENT_ONLY` | Ticket notes, attachments, conversations. | May contain raw credentials and customer contacts. |
| **Helpdesk C v3** | `MASKED` | Some UI views hide phone; storage remains raw. | Auto-downgrades raw category to safe. |
| **Warehouse D v1** | `INTERNAL` | Finance reports and raw landing also containing phone. | Underclassification spreads to BI consumers. |
| **Ops logs E v1** | `DEBUG` | Traces/error payloads, sometimes containing request headers. | Tokens/PII may export to external telemetry SaaS. |
| **Shared files F v2** | `PUBLIC` | Shared within employee group, not anonymous public. | Confuses audience/share visibility semantics. |
| **Backup G** | `LEGACY_PRIVATE` | Historical copy of CRM A. | Restoring old permissions/labels exposes raw post-cutover. |

### Pre-migration findings

1. The target taxonomy has `PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED` and separate categories `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`, `SUPPORT_FREE_TEXT`.
2. Two source labels share the string `PRIVATE`, yet one source means "confidential file" while the other means "viewable by the customer themselves."
3. `finance_report_v1` actually stores `delivery_phone` even though its approved purpose only requires `amount_minor`, `currency`, and `reporting_period`.
4. The legacy mobile SDK sends `client_label=PUBLIC` for all event metadata because that field was only used in the analytics dashboard.
5. PostgreSQL RLS isolates tenants, but Finance has inherited table-wide SELECT and can still read raw contacts.
6. The backend API and Kafka publisher both use `OrderEntity` as a DTO, emitting all fields.
7. A set of invoice PDFs has hidden metadata and OCR-extracted text; only the filename metadata was classified.
8. Helpdesk notes contain support-related phone numbers, authorization screenshots, and customer attachments.
9. A legacy `MASKED` label is applied in the frontend while the event queue still stores raw contacts.
10. Warehouse full raw landing replicates to Region B; the project inventory only covers Region A.
11. Redis caches full customer profiles and OpenSearch indexes contain the phone field for order lookup.
12. CI integration tests read a fixture of hashed emails from a production snapshot; the generator marks it `synthetic=true`.
13. Failed CI uploads `build/**`, including JSON traces and screenshots with contacts, to a public artifact bucket.
14. Legal reviewers confirm invoices have a separate retention decision; phone numbers have a different approved deletion trigger.
15. An invoice record has an incident/legal hold; legacy `KEEP` was applied to the entire invoice+profile row.
16. On day D1, a deletion decision `delivery_phone` version v11 is recorded for record R, while backup D0 contains v10 data.
17. The DR team restores D0 on D2 for a drill, and the raw phone reappears in the API despite the primary having applied deletion.
18. The helpdesk vendor uses an OCR subprocessor, AI summarizer, and backup provider; only the primary ticket list is in the data map.
19. An analytics partner downloaded a CSV before the URL expired; revoking the URL cannot delete the already downloaded offline file.
20. A mapping prototype used a statement like `UPDATE labels SET level='INTERNAL' WHERE old='PRIVATE'`.
21. A bulk job failed midway, yet the dashboard counted `rows_processed` as `rows_migrated`.
22. No rule version/approval history exists, only a JSON file edited by developers in the repo.
23. Ops source `INT` is an incident flag, whereas CRM v2 `INT` means internal.
24. A vendor SSO user was disabled, but an OAuth refresh token and scheduled ETL can still read old data.
25. Data stewardship proposed retaining all raw records "to audit mapping," without a purpose/retention policy for the audit store.

### Proposed decision matrix

| Source + context | Target mapping | Controls and obligations to preserve | Status |
| --- | --- | --- | --- |
| CRM A v1, `PRIVATE`, `orders.delivery_phone` | RESTRICTED / PERSONAL_CONTACT. | Assigned Shipping raw; Support masked; Finance denied; contact retention. | Approved specific rule. |
| CRM A v1, `PRIVATE`, `auth_token` | RESTRICTED / CREDENTIAL. | Do not log/export; credential ownership/rotation review. | High-risk review. |
| CRM A v1, `PUBLIC`, `published_product_description` | PUBLIC / PRODUCT_CONTENT. | Verify publication state; no hidden drafts. | Context-bound. |
| Billing B v2, `FINANCE`, `invoice_ref` | CONFIDENTIAL / FINANCIAL_RECORD. | Record-type retention and Finance access. | Approved scoped. |
| Billing B v2, `KEEP` | Retention/hold decision; **not a sensitivity level**. | Records authority, hold scope/expiry review. | Manual adjudication. |
| Helpdesk C v3, `AGENT_ONLY`, `support_note` | RESTRICTED candidate / SUPPORT_FREE_TEXT. | Source review, scoped Support; note/attachment/OCR controls. | Review/partial. |
| Helpdesk C v3, `MASKED` | Output obligation only. | Raw source category unchanged; test actual API bytes. | Preserve source label. |
| Warehouse D v1, `INTERNAL`, `raw_delivery_phone` | RESTRICTED / PERSONAL_CONTACT; likely unnecessary. | Deny BI raw, cleanse/restrict landing, update event contract. | Violation remediation. |
| Ops E v1, `DEBUG` | UNKNOWN until categorized; log controls. | Stop raw credential/PII logging; bounded review. | Restricted investigation. |
| Shared F v2, `PUBLIC` | Context required: group audience ≠ anonymous. | Verify document category and actual object ACL. | Manual review. |
| Unknown `X99` | UNKNOWN. | No automatic permit/downgrade; owner and coverage. | Blocked/review. |
| Backup G, D0 `LEGACY_PRIVATE` | Historical mapping + current policy. | Apply v11 deletion/tenant/field rights before serving. | Restore gate. |

**A rule may produce target RESTRICTED yet still require minimization.** Raw contacts in the warehouse do not become a valid copy just because their label is corrected. Conversely, validly retained invoices must not be deleted simply because they belong to the same order as a contact whose purpose expired.

### Proposed migration architecture

```mermaid
flowchart TD
    CRM[("CRM A v1 labels and records")] --> OBS["Trusted legacy label inventory"]
    BILL[("Billing B v2")] --> OBS
    TICK[("Helpdesk C / OCR / AI")] --> OBS
    WH[("Warehouse D / region B")] --> OBS
    DOC[("Files/logs/backups")] --> OBS
    OBS --> NORMAL["Source-specific canonicalization"]
    HIST[("Approved legacy semantic history")] --> NORMAL
    NORMAL --> DEC["Versioned mapping decision engine"]
    POLICY[("Target taxonomy, purposes, owner approvals")] --> DEC
    LED[("Current deletion/hold/retention ledger")] --> DEC
    DEC --> STATE{"Decision state"}
    STATE -- "Approved exact" --> MAP["Immutable decision record and outbox"]
    STATE -- "Unknown/conflict" --> REVIEW["Restrict / steward review"]
    MAP --> API["API/DB grants and masked projections"]
    MAP --> EVT["Event contracts, DLQ/replay"]
    MAP --> COPY["Warehouse, search, cache, SaaS, DR"]
    API --> VERIFY["Effective negative tests"]
    EVT --> VERIFY
    COPY --> VERIFY
    VERIFY --> AUD["Scope-aware evidence and residual owners"]
```

### Reference rollout sequence

**Preparation week (illustrative phase, not a mandatory deadline):** Build inventory by **source/taxonomy/version/asset/copy/region**; identify high-risk labels, missing semantics, contracts, holds/retention, and current deletion ledger. Security inspects IAM/KMS/PEPs and source-to-copy lineage; privacy/records reviews fields with distinct obligations.

**Shadow phase:** Run rule evaluation without changing permissions; compare known labels/unknowns/collisions/downgrade candidates; use synthetic fields to test label context. Raw source copies may need to remain restricted; do not export full production rows into audits for "quick review."

**Dual phase:** Write target classification/category and legacy evidence ref in parallel; consumers read per source version while target PEPs prepare. Outbox tracks `MAPPING_DECISION_APPROVED → PEP_APPLIED → VERIFIED_IN_SCOPE`. Prohibit fallback to PUBLIC when rules are unavailable.

**Canary by tenant/asset:** Verify Finance is denied raw phone across DB/API/CSV; Support sees masked only; shipping receives per assigned task; credential logs do not leak; search/warehouse/Redis do not return out-of-purpose data; D0 restore drill does not resurrect v11 deleted phones.

**Rollout:** Expand cohorts while tracking lag/batch/apply/verification and unobserved regions. Every external recipient/vault/backup has an evidence grade and owner.

**Retire legacy:** Remove compatibility code only after old messages, vendor connections, backup restores, and copy states are reviewed. Retain historical taxonomy metadata when needed for audit without keeping raw PII indefinitely.

### Learner hands-on tasks

1. Explain in writing why `PRIVATE` cannot be mapped via global string replace.
2. Distinguish **classification, category, purpose, retention, hold, visibility, and disposition** in each legacy tag.
3. Inventory labels by source/version and cases lacking provenance.
4. Write a 12-row mapping table with **match conditions, target dimensions, output controls, review state, and evidence**.
5. Describe how to canonicalize `INT` by source and taxonomy version; create a collision test.
6. Verify `invoice_ref` has a separate category/retention from `delivery_phone`.
7. Design a target rule for `AGENT_ONLY` on free-text notes without auto-marking notes Public.
8. Write purpose-to-field contracts for Finance, Shipping, and Support.
9. Explain why RLS does not automatically hide a Restricted column and propose an effective test.
10. Design producer-side Kafka projection so raw phone never reaches BI or DLQ.
11. Create a migration decision JSON containing original source/provenance, rule version, target policy, and hold/deletion references.
12. Propose SQL/registry queries to surface unmapped/conflicting rule observations.
13. Design a per-copy state machine separating `APPLIED` and `VERIFIED_IN_SCOPE`.
14. Write a false-downgrade test triggered by client-provided label `PUBLIC`.
15. Design shadow migration without turning source data into raw audit samples.
16. Define canary rollout/stop conditions when an actual PEP still leaks phone numbers.
17. Design a rollback that does not reopen broad Finance SELECT or old tokens.
18. Write a D0→D1→D2 restore drill using current deletion watermark v11.
19. Classify reports from vendor certificates and offline CSV copies without false verified status.
20. Build a coverage denominator including Region B, SaaS subprocessors, CI artifacts, and backups.
21. Write KPIs/SLIs separating mapping, PEP, and copy verification.
22. Write a closure statement listing unknown labels/copies, owners, and review dates.

### Reference solution guide

| Finding | Treatment | Verification |
| --- | --- | --- |
| CRM `PRIVATE` downgraded to INTERNAL | Exact field/source/version rule + downgrade denial. | Synthetic phone/token tests and role denial. |
| Billing `KEEP` ambiguous | Review retention/hold authority, do not map as a level. | Hold decision refs + destructive actions blocked. |
| Helpdesk `MASKED` | Treat as output obligation, raw source remains classified. | Network JSON/CSV contains no raw Support value. |
| Warehouse raw phone | Recipient purpose review and reduce fields/copies. | Finance BI field allowlist + per-copy disposition. |
| Region B lacks sensors | UNKNOWN coverage, owner + remediation. | Independent inventory and sensor tests. |
| Kafka `OrderEntity` over-sharing | Versioned minimal event contract, schema gate. | Actual payload keys/negative consumer test. |
| CRM/ops `INT` collision | Source taxonomy-specific canonical ID. | Different-context fixtures and rule ambiguity test. |
| Old backup D0 | Isolated restore; current field restrictions v11. | Deleted synthetic phone absent after D2 and replay. |
| CI hash fixture | Treat as production-derived unless proven safe. | Data provenance/contract; no raw CI paths. |
| Vendor/OAuth still active | Revoke effective access and review copies. | Actual denial tests, not just config toggles. |
| Unknown label X99 | Restrict/review with owner, no Public fallback. | No successful unauthorized read/export. |
| Rule updated, PEP not | Keep partial, deploy/retest. | Production route/target version evidence. |

**Acceptance criteria:** Solutions must demonstrate **accurate legacy label semantics per source/time/context**, preserve category/purpose/retention/hold, prevent permission downgrades, test actual outputs and old snapshots, and honestly report **unobservable copies and sensors**.

## 40. Exercises and self-check questions

### Exercise A — distinguishing category from sensitivity

A legacy system uses `FINANCE` for invoices, payment references, and card-related secrets. Design target categories/levels/controls without assuming `FINANCE` always represents a single sensitivity or inferring retention automatically.

### Exercise B — identical label string across different sources

CRM has `INT` meaning Internal; Ops has `INT` meaning Incident. Write the lookup key, source-specific canonicalization, and negative tests. What happens if a Kafka event lacks a source taxonomy version?

### Exercise C — invalid downgrade

An administrator maps `SENSITIVE` to `INTERNAL` to reduce alerts. Describe the approval/authority, minimum evidence, high-risk block, effect on APIs/DBs/exports, and how to report the finding.

### Exercise D — field-level vs bundle mapping

Dataset `orders` has `amount_minor`, `delivery_phone`, `invoice_ref`, and `support_note`; the legacy whole-table label was `STAFF`. Design mapping granularity and purpose permissions without retaining or deleting every field under one policy.

### Exercise E — copies at mismatched versions

The primary has target v8, the warehouse still reads v4, Redis cache holds raw profiles, and historical object exports lack metadata. Establish lineage, per-target states, PEP tests, and reconciliation.

### Exercise F — approved hold and deleted field

An invoice is validly held while the contact has approved deletion v11; old snapshot v10 is restored. Write the distinction between **preserving the invoice vs not serving the contact** and invariants for old replays.

### Exercise G — unstructured documents

Helpdesk ingests PDF/Office files with comments and OCR text under legacy label `AGENT_ONLY`. Establish parser coverage, content review, classification confidence/owner, and handling when an encrypted ZIP cannot be read.

### Exercise H — migrating before the DLP scanner is ready

Some log/CI sources carry legacy label `DEBUG`; the DLP parser only supports text and cannot read HAR/binary files. Design degraded mode/unknown coverage without falsely claiming "clean."

### Exercise I — dual-read, dual-write

During a hypothetical 30-day period (not a general requirement), both old and new PEPs operate concurrently. Create a decision matrix when legacy permits but target denies, target permits while legacy is unverified, and data category is UNKNOWN.

### Exercise J — is rollback safe?

PEP v8 fails with timeouts; the team wants to deploy v6 with broader raw permissions. Build a rollback plan that neither re-grants permissions nor resurrects deleted data, and specify valid continuity fallbacks.

### Exercise K — vendor copies and offline downloads

A vendor promises to migrate tags but does not support per-file evidence; a partner already downloaded a ZIP before cutover. Document evidence types, gaps/owners, contract follow-ups, and scoped closure status.

### Exercise L — migration dashboard

Out of 40 source flows, 7 are unobservable; 90% of observed records are mapped, but 4 PEPs have not deployed target controls. Design KPIs with proper denominators and explain why the migration cannot be called 90% complete for data protection.

### Quick check questions

1. How does legacy label mapping differ from renaming an enum?
2. Why might the same string `PRIVATE` map differently between CRM and Helpdesk?
3. What information is needed in a lookup key beyond the label text?
4. How does the source taxonomy version affect historical events?
5. How do classification level, category, purpose, and retention differ?
6. Is `MASKED` a sensitivity level?
7. Does `KEEP` automatically prove a legal hold?
8. Why not use `MAX(level)` to decide every policy?
9. Which situations require manual adjudication?
10. How does ML/DLP label confidence compare with an approved steward decision?
11. Why can canonicalization cause collisions?
12. When does `01` differ from `1` in a legacy taxonomy?
13. What information can a many-to-one rule lose?
14. When the target requires a category but the source only has a level, what must be done?
15. Does mapping approval mean PEPs are enforcing correctly?
16. Why must API DTOs/serialized outputs be tested separately?
17. Does RLS automatically mask a phone number in an authorized row?
18. How can a legacy Kafka consumer still receive raw fields?
19. Does migrating source labels automatically update vendor copies?
20. Why are an outbox and per-copy application states needed?
21. Which timestamp determines the mapping version for a late event?
22. Why is last-write-wins by arrival time insufficient?
23. What must happen when backup v10 is restored after deletion v11?
24. Can a retained snapshot automatically serve raw data through the API?
25. Why should raw customer dumps in CI not be used to test mapping?
26. Should a source missing a label default to Public?
27. When is a finding considered confirmed exposure rather than a blocked attempt?
28. Do zero DLP findings prove a migration is safe?
29. Is a vendor certificate sufficient proof that all offline copies are deleted?
30. When rolling back a PEP, why must broad access not be reopened?
31. Which KPIs require denominators across sources/versions/copies?
32. Should historical legacy label evidence be deleted as soon as target tags are written?
33. Which fields require protection in mapping audits?
34. When the policy registry is down, how should high-risk exports fall back?
35. List 10 negative tests for versioned, context-aware mapping.

**Mental template:** For each legacy label, answer: **source/taxonomy version – asset/field/schema/tenant/time – semantics and issuer – target sensitivity/category – purpose/recipient/retention/hold – rule/approval – actual PEP – copy lineage – evidence/coverage – residual owner**.

## 41. Common anti-patterns in legacy label migration

**"Replace `PRIVATE` with `INTERNAL` in one SQL statement."** Identical label strings carry multiple meanings; the statement lacks source/version/field context.

**"Count updated rows to report compliance."** Proves neither field categories, rights, copies, nor PEP effectiveness.

**"Labels stored in the database are authoritative."** User-supplied or vendor tags can be spoofed and require provenance.

**"Map Unknown to Public to avoid errors."** Silent downgrades cause violations.

**"Having sensitivity in the new label is enough; drop category/hold."** Loses purpose, retention, and obligation evidence.

**"A taxonomy can order every label by level."** Categories and obligations may be incomparable.

**"Always take the last written label."** Arrival time does not represent semantics, approval, or version.

**"Source tag `MASKED` means raw data is safe."** UI masking does not make raw DBs or events less sensitive.

**"`KEEP` means keep forever."** Legal/security holds require authority, scope, and review.

**"Hashing emails makes every fixture Public."** Re-identification and linkage remain possible.

**"A PDF labeled Public means hidden sheets/attachments are Public."** Mixed/embedded content requires review.

**"No regex hit means the entire document was checked."** Encrypted/binary/unsupported content creates coverage gaps.

**"Once mapping runs, all downstream copies are updated."** Replicas/caches/search/warehouse/SaaS/DR still need reconciliation.

**"Tagging an object Restricted automatically revokes a public ACL."** Metadata is not effective IAM.

**"Encrypted files do not need source classification."** Key access, purpose, and retention still apply.

**"Broker topic ACLs replace field-level contracts."** Consumers can still receive raw full entities.

**"Dual-read fallback always picks the less restrictive label to prevent errors."** Opens permissions against target policy.

**"Exceptions can be approved post-incident to erase an incident."** Does not erase historical violations.

**"Developers self-approve downgrades to hit deadlines."** Violates SoD and auditability.

**"No need to keep history of legacy semantics."** Restoring/replaying old events loses interpretation context.

**"Keep full raw label values in SIEM for debugging."** Creates a new PII store since raw tags may contain personal info.

**"Raw customer backups in CI test mapping accurately."** Creates uncontrolled copies lacking purpose/authority.

**"PR merged means production PEPs are fixed."** Deployment, version readback, and negative tests are needed.

**"Delete the invoice because the phone was deleted."** Retention/holds differ by record/field type.

**"The backup is immutable so it can serve raw deleted contacts."** Current restrictions must apply before serving.

**"Delete API 202 means all copies erased."** Pending requests differ from verified target states.

**"Zero alerts means all labels are right."** Sensor/region/parser gaps can blind monitoring.

**"A vendor certificate verifies all subprocessors."** Evidence grade, scope, and exclusions must be explicit.

**"Link expired means the partner's downloaded file was deleted."** Offline copies follow their own lifecycle.

**"Roll back by deploying the old app and old IAM as-is."** Can re-grant raw access and resurrect deleted data.

**"Close the case when unmapped count reaches 0, regardless of unknown sources."** Coverage and actual security verification are also required.

## 42. Legacy label mapping implementation checklist

- [ ] State migration scope, data protection goals, and target taxonomy approval authority.
- [ ] Source inventory includes owner, system, taxonomy version, data categories/field paths, and language aliases.
- [ ] Provide historical meaning of each label by source/time, not just raw strings.
- [ ] Separate sensitivity/category/purpose/retention/hold/output obligation/lifecycle state.
- [ ] Establish source provenance and trust hierarchy; never trust user-provided labels as authority.
- [ ] Store legacy raw label evidence with access/retention controls; do not attach customer values to SIEM.
- [ ] Source-specific canonicalization has Unicode/case/leading-zero/collision tests.
- [ ] Mapping key includes source/taxonomy version/asset/field/schema/tenant/context as needed.
- [ ] Exact one-to-one cases have semantic approval/evidence.
- [ ] Many-to-one merges do not lose subtypes needed for retention/recipients.
- [ ] One-to-many splits carry complete category/purpose/controls without guessing missing facts.
- [ ] Conflicts/unknowns/unsupported items carry REVIEW/UNKNOWN state and owner, no Public fallback.
- [ ] Unapproved downgrades/hard-deny removals are blocked or require independent approval.
- [ ] Current deletions/restrictions/holds take precedence and cannot be overwritten by old labels.
- [ ] RACI/SoD defined across legacy owner, steward, security, privacy/records, engineer, and auditor.
- [ ] Rule/version/approval, effective time, and original evidence are preserved for replay/audit.
- [ ] Policy manifests contain only approved opaque refs, never full customer records.
- [ ] Decision registry separates `MAPPED` from `PEP_APPLIED` and `VERIFIED_IN_SCOPE`.
- [ ] Transactional outbox/idempotency and per-copy propagation reconciliation exist.
- [ ] Source version/watermark guards prevent stale batches from overwriting live writes.
- [ ] Event time and ingestion time are distinguished for historical mapping.
- [ ] API/DB/ABAC/RLS/column grants/masking verify effective permissions post-migration.
- [ ] Finance/Support/Shipping role/tenant/field/recipient negative tests are scoped.
- [ ] Event producers use approved field projections, not full ORM entities.
- [ ] Schema evolution/nested JSON/protobuf/CSV/Office hidden fields are reviewed.
- [ ] Old DLQs/CDC/replays still interpret via source version and apply current restrictions.
- [ ] Warehouse/search/cache/vector stores have lineage, controls, and separate target copy statuses.
- [ ] DLP/ML scanning has bounded access, FP/FN evaluation, and coverage gaps tracked.
- [ ] Telemetry/CI/reports do not store raw PII/credentials or high-cardinality subject labels.
- [ ] Synthetic-first testing; never place production backups into shared CI.
- [ ] Backup/DR restores apply current target policy, IAM, and deletion ledger before serving.
- [ ] Retention/holds follow record/field type; do not map `KEEP` to infinite hold.
- [ ] Do not delete invoices/evidence merely because contact purpose expired.
- [ ] Object versions/replicas/Region B/vaults carry per-target states and unknown owners.
- [ ] Vendor/subprocessor/SaaS classification mappings have contract/region/retention reviews.
- [ ] OAuth/SSO/webhook/ETL offboarding includes actual access/ingestion checks.
- [ ] Shadow phase grants no new permissions and tracks semantic conflict metrics.
- [ ] Dual phase preserves legacy protections until new PEPs are verified.
- [ ] Canary rollout has stop conditions for unauthorized delivery/downgrade/control drift.
- [ ] Rollback never reopens legacy broad IAM or resurrects deleted data.
- [ ] Temporary exceptions have owner/SoD/expiry and post-use reviews.
- [ ] Dashboards separate mapping decisions, PEP controls, copies, and unknown coverage.
- [ ] Denominators include known eligible sources/versions/fields/copies/regions/vendors.
- [ ] Provider acknowledgments/contractual attestations are not called global erasure proofs.
- [ ] Incident runbook distinguishes blocked attempts, exposures, policy drift, and missing sensors.
- [ ] Finding closure requires actual production PEP tests and reconciled copies.
- [ ] Historical taxonomy/version evidence is retained within purpose to interpret old backups.
- [ ] Do not run STEP 6/domain refactoring autonomously; STEP_4 only authors and verifies technical files.

## 43. Summary

**Legacy label mapping** is an **auditable, governed semantic translation**, not a database string or enum swap. A legacy label must be interpreted by **source, taxonomy version, field/schema, tenant, point in time, provenance, and actual processing**. Outcomes must express not only **sensitivity level**, but also **data category, purpose, access/sharing rights, retention/holds, and obligations for every copy**.

**Proper implementation** requires versioned mapping rules/approvals, safe fallbacks for UNKNOWN/CONFLICT, permission controls during dual-read/dual-write, transactional outboxes, per-target propagation, and effective negative tests across APIs/DBs/events/exports/warehouses/restores. Writing a target label does not prove unauthorized users can no longer read the data, and rollback must never restore legacy grants or resurrect deleted contacts from snapshots.

**The final criterion is not "100% labels renamed,"** but **accurate and traceable classification semantics, no unauthorized protection downgrades, no loss of purpose/retention/hold/deletion, enforcement points and copies verified within declared scope, and every unverified gap tracked with an UNKNOWN state, owner, and remediation plan**.
