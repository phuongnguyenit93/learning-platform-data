# Label conflict: Identifying and Resolving Data Label Conflicts

> **Chapter:** Label  
> **Scope:** Designing data classification and minimization policies: inventory, sensitivity labeling, purpose management, sharing permissions, masking, retention, deletion, and protecting logs, backups, and test data throughout the entire lifecycle.

## Learning objectives

After this lesson, learners can:

1. Explain **label conflict** and distinguish real label conflicts from multiple labels on different axes validly describing the same asset.
2. Identify conflicts among data-owner-approved labels, scanner suggestions, central policies, producers, consumers, and labels inherited through lineage.
3. Compare the exact asset, label axis, scope, taxonomy, version, and timestamp before concluding a conflict exists.
4. Propose risk-based interim controls without automatically opening access, lowering protection, extending retention, or deleting records that must be retained.
5. Design findings with provenance, evidence, owner, review state, and closure verification criteria.
6. Analyze conflicts across databases, APIs, events, images/OCR, caches, logs, warehouses, backups, and test environments.
7. Build policy-as-code and tests to turn metadata labels into verifiable system behavior.

## 1. What is label conflict?

A **label** is a governance attribute attached to a data asset. Labels can describe **data category**, **sensitivity level**, **processing purpose**, **recipients**, **retention conditions**, **provenance**, or **verification status**.

**Label conflict** occurs when two or more assertions about **the same asset, the same attribute dimension, and the same meaningful comparison scope** contradict each other to the extent they cannot simultaneously determine policy without clarification.

For example, the data owner approved **Restricted** for an identity document image field, yet a label sync job wrote **Internal** into that field's catalog entry. If an export service relies on Internal, data may be shared more broadly than approved. This is a conflict requiring investigation of both metadata and runtime impact.

Conversely, a single column carrying `data_category = personal.contact.phone`, `classification = Confidential`, `purpose = delivery`, and `retention_policy = delivery_schedule` creates no conflict. Four labels explain four distinct dimensions.

### 1.1. Labels are not runtime enforcement controls

Attaching Restricted does not encrypt a column, block APIs from sending raw data, delete test files, or cap cache TTLs. After resolving a conflict in the catalog, still check:

- Do APIs/DTOs send unnecessary fields?
- Are roles and record relationships verified server-side?
- Do logs, traces, APM, events, DLQs, exports, and backups create copies?
- Do retention and deletion execute per actual obligations and purposes?

**An accurate label without enforcement remains an uncontrolled design.**

## 2. Multidimensional labels: Avoid false conflicts

Before comparing, place each label on its proper metadata dimension.

| Dimension | Example | Reconciliation question |
| --- | --- | --- |
| **Data category** | Personal, financial, health, identity | Can multiple categories apply concurrently? |
| **Classification level** | Public, Internal, Confidential, Restricted | Do levels share the same taxonomy and ordering? |
| **Processing purpose** | Delivery, support, reporting | Are these distinct purposes or an unapproved added purpose? |
| **Recipient scope** | Shipping service, assigned analyst | Which recipients are allowed per task? |
| **Retention rule** | Active task, record schedule, backup cycle | Same copy, condition, and expiration trigger? |
| **Identifiability** | Direct, pseudonymous, aggregated | Are link keys or inference capabilities still present? |
| **Lineage** | Derived from source A | Which derived copy inherits source attributes? |
| **Review state** | Proposed, confirmed, disputed | Is the value a suggestion or an approved decision? |

A health dataset can simultaneously hold **health**, **personal data**, and **Restricted** without any dispute. Yet two values **Internal** and **Restricted** on the same classification dimension for the exact column and timestamp usually require resolution.

### 2.1. Three mandatory semantic checks

1. **Same asset?** An original image differs from a redacted image, production differs from staging, a source column differs from an aggregate view.
2. **Same dimension?** Health data is a content category, Restricted is a protection tier; do not put them head-to-head in a single-dimension precedence table.
3. **Same scope and timestamp?** Does the label apply to the whole table or one field, for which consumer, under which version, and at which stage?

If answers are unclear, first resolve **identity mapping**, **taxonomy mapping**, or **scope**. Never flag conflicts based solely on matching string names.

## 3. Common conflict types

| Type | Manifestation | Possible error |
| --- | --- | --- |
| **Classification downgrade** | Restricted at source, Internal on copied data | Inappropriate permissions, masking, or protection drop |
| **Parent–child mismatch** | Internal table containing Restricted column | Consumers read table label only and miss column |
| **Source–derived mismatch** | Restricted image, OCR text marked Public | Searchable text copy gets exposed |
| **Purpose mismatch** | Delivery address tagged with marketing | Misuse out of purpose |
| **Recipient mismatch** | Shipping only, yet analytics also receives | Sharing scope expands |
| **Retention conflict** | Cache adopts retention schedule of mandatory records | Retained too long or deleted improperly |
| **Taxonomy conflict** | Sensitive at source, Restricted at target | Wrong or unapproved semantic mapping |
| **Temporal conflict** | New policy differs from label stored under old version | Wrong policy applied to historical data |
| **Environment drift** | Production snapshot marked `test_only` | Weakened protection while holding real data |
| **Scanner–owner disagreement** | Scanner detects PII, owner claims mock data | False blocking or missed personal data |
| **Alias/identity conflict** | Two paths point to same asset with different labels | Fragmented metadata and faulty syncing |

Not every security discrepancy is a label conflict. If the catalog accurately records Confidential yet middleware still logs phone numbers, that is **enforcement drift**: labels and system behavior mismatch. Fix the logger and remediate existing log copies, not just the label.

## 4. Label sources and provenance

Common sources include data stewards, business owners, policy registries, scanners, schema registries, producer services, lineage tools, ETL, cloud providers, catalog imports, and manual edits.

Each source has strengths and limits:

| Source | Can provide evidence on | Cannot prove on its own |
| --- | --- | --- |
| Data owner | Purpose, necessity, valid recipients | Every newly created technical copy |
| Approved policy | Taxonomy and control conditions | Continuous runtime compliance |
| Data steward | Identity, labels, and catalog history | Runtime values generated inside apps |
| Schema scanner | Fields, data types, object names | Purpose and unstructured data inside |
| Content scanner | Signals of PII/sensitive data | Absence of false positives/negatives |
| API contract | Fields producer intends to send | Error paths, debug paths, or old versions |
| Runtime/egress audit | Observed payloads/flows within scope | Unrecorded behaviors |
| Lineage | Detected source–transform–sink paths | Manual exports and missed custom pipelines |

**Approved labels** and **technical observations** can disagree while both provide useful evidence. Never use "owner always wins," "scanner always wins," or "last write wins" to discard the other source.

### 4.1. Data model for an assertion

~~~yaml
asset_id: prod/commerce/orders/recipient_phone
asset_version: schema-v5
dimension: classification
taxonomy_ref: company-classification-v2
value: confidential
source:
  type: approved_catalog
  reference: CAT-DEMO-017
approved_by: order_data_owner
review_state: confirmed
observed_at: "2026-01-10T08:00:00Z"
evidence_ref: metadata-only-review
~~~

An **assertion** is a sourced claim, not necessarily the final value. An asset can keep multiple assertions for traceability. Never put phone numbers or real personal values into metadata records.

## 5. Identity keys and version scope

Never use a bare field name as a key. Two distinct systems can both have an `email` column, and two copies with identical contents can have different governance roles.

Illustrative identifier:

~~~text
environment / tenant / system / storage / namespace /
object / field-path / asset-version

prod / commerce / postgres / public / orders / recipient_phone / v5
prod / commerce / kafka / orders / OrderCreated / recipientPhone / v3
test / commerce / postgres / public / orders_test / recipient_phone / v5
~~~

This structure is organization-designed, not a mandatory standard. Different versions can link via migration or lineage, yet **must not be collapsed into one asset**.

Record timestamps of catalog snapshots and scans. If a schema migration occurred between two snapshots, the difference may be a **valid state transition**, not a blocking conflict. Likewise, a redacted copy's label must never be pushed back onto the original image.

## 6. Classifying by data granularity

Labels can appear at many tiers:

| Tier | Example | Risk |
| --- | --- | --- |
| Namespace/system | Entire ordering application | Overly broad label hides sensitive fields |
| Database/table | Customers table | Mixed information types |
| Column / JSON path | `recipient_phone`, `identity.document` | Granular enough for field-level policy |
| Row/record | Profile in a special workflow | Requires record or relationship conditions |
| Object/file | Image, PDF, CSV | May contain multiple data groups |
| OCR region | Document region holding identifiers | Text derivative may retain information |
| Event/API field | Payload field per recipient | Recipients/purposes differ from source |
| Derived table/model output | Aggregate or inference result | May re-identify or introduce new sensitivity |

An organization may set a container's protection equal to the highest sensitivity inside, yet that must be a **defined and tested inheritance rule**, not an assumption that parent labels always override child labels.

**Crucially:** never allow a low label on a bucket or table to downgrade protection on columns or images assessed at a higher tier.

## 7. Resolving conflicts on sensitivity levels

Suppose an internal taxonomy has ascending order:

~~~text
Public < Internal < Confidential < Restricted
~~~

For the **same asset**, **same taxonomy**, and **same classification dimension**, when two assertions say Confidential and Restricted, **effective protection** can apply the stricter level **while pending review**.

However, separate three concepts:

1. **Source assertions:** proposals and evidence history.
2. **Effective protection:** restrictions actually enforced at runtime.
3. **Approved label:** official label confirmed by authorized personnel.

If Restricted is chosen temporarily while the catalog remains disputed, do not close the finding. Conversely, when review proves data was aggregated and risk sufficiently lowered, a new label can be considered for **that specific derived copy** without altering source labels.

### 7.1. When values are incomparable

There is no meaningful **max** between data categories like Health and Financial. There is no higher/lower ordering between purposes Delivery and Analytics. If a source taxonomy uses **Highly Confidential** and a target uses **Restricted**, an approved, versioned mapping is needed. Until one exists, flag **TAXONOMY_MAPPING_GAP** instead of guessing a lower tier.

## 8. Purpose and recipient scope conflicts

A field may serve multiple purposes **if each purpose is assessed and approved under applicable conditions**. However, adding a **marketing** label to a column collected for delivery does not legitimize advertising use.

### 8.1. Do not merge allowlists recklessly

Suppose Policy A lets Shipping Service read addresses for delivery. Policy B proposes Shipping Service and Analytics Service. Taking the union of both policies can over-expand access.

Before granting additional access, verify:

- Does Analytics need **raw addresses** or only region codes/aggregates?
- Is the analytics purpose specifically defined and approved?
- Which consumers, environments, and exact workflow states apply?
- Can projection, masking, aggregation, or synthetic data be used?
- Do new retention and destinations have clear controls and owners?

While unapproved, systems can keep permitted paths intact and temporarily restrict **new paths**, per risk governance. For safety-critical functions needing data, fallback behavior when policies are undetermined must be pre-designed so vital features are not unintentionally broken.

### 8.2. Purpose labels do not replace authorization

A client sending `purpose = safety` or `purpose = delivery` does not prove the actor is permitted to view data. Permissions must derive from trusted identity, approved tasks, resource relationships, and workflow state.

## 9. Retention conflicts: Do not resolve day counts by max/min

A record retained under a verified obligation may need longer storage than a single-request cache. Forcing a single retention label onto both can cause:

- **Over-retention:** raw requests, logs, or test data kept on record schedules needlessly.
- **Premature deletion:** mandatory records purged on cache or temp-file TTLs.
- **Inconsistent deletion:** database deleted while events, exports, backups, or warehouses still hold data.
- **Indefinite extension:** temporary hold exceptions lacking owners and release criteria.

| Asset | Distinct purpose | Retention question |
| --- | --- | --- |
| Record store | Retain records under approved obligation | Record type, trigger, exceptions |
| Cache | Accelerate task | TTL and invalidation when task ends |
| Application logs | Diagnostics | Are raw values needed and for how long? |
| Events/DLQ | Messaging/retries | Payloads, access rights, retention duration |
| Analytics | Statistics | Are individual rows needed or aggregates only? |
| Test snapshot | Testing | Why is real data required? |
| Backup | Recovery | Lifecycle, restore access, expired-data handling |

One cannot conclude **`max(7, 365)` days** is right. Every copy has its own purpose, conditions, and expiration triggers; accountable owners must verify policy sources and obligations. Never auto-delete or auto-extend retention merely to clear a metadata finding.

## 10. Derived labels, lineage, and linkability

A Restricted field may flow through these stages:

~~~mermaid
flowchart LR
    A[(Customer DB)] --> B[Order Service]
    B --> C[Shipping API]
    B --> D[OrderCreated Event]
    D --> E[Analytics Warehouse]
    B --> F[Debug Log]
    A --> G[Test Snapshot]
~~~

At each step, evaluate transformation types and label meaning.

| Transformation | Evaluation principle |
| --- | --- |
| Verbatim field copy | Do not auto-downgrade source label; check recipients and permissions |
| Field rename | New name does not alter data nature |
| Join multiple sources | May raise sensitivity due to linkability |
| Hash | May be guessed or linked depending on domain and design |
| Tokenization | Mapping tables and tokens still require control |
| Display masking | Does not erase raw data in APIs/DBs/logs |
| OCR from image | Text is a content copy, often easier to search and leak |
| Genuine redaction | Downgrade published output only after verifying pixels/layers/metadata |
| Aggregate | Assess small groups and inference capability before downgrading |
| Drop field from payload | Verify field is gone from **that exact payload**; other copies still need checking |

A `verified = true/false` flag can still reveal health status or identity if tied to a user profile. Never automatically treat it as Public. Post-transformation data must be labeled by **content, context, re-identifiability, and approved policy**.

### 10.1. When data may be downgraded

Required: a separately identified derived asset, documented transformation, owned source data, linkage risk review, tracking where originals persist, and recorded downgrade approval. It is never merely editing a string in a catalog without verifying outputs.

## 11. Conflict detection workflow

A reconciliation pipeline should pull from approved catalogs, schemas/contracts, scanners, runtime audits, policy registries, and lineage.

~~~mermaid
flowchart TD
    A[Approved catalog and policies] --> C[Normalize IDs, scopes, taxonomies]
    B[Scanners, schemas, lineage, runtime] --> C
    C --> D{Same dimension and semantic scope?}
    D -->|No| E[Keep distinct labels or fix mapping]
    D -->|Yes| F{Real contradiction?}
    F -->|No| G[Mark consistent, save evidence]
    F -->|Yes| H[Create conflict with provenance]
    H --> I[Risk-based interim protection]
    I --> J[Owner and specialist review]
    J --> K{Decision}
    K -->|Wrong metadata| L[Fix label / taxonomy mapping]
    K -->|Wrong runtime| M[Fix API, logs, exports, retention]
    K -->|Insufficient| N[Gather additional evidence]
    N --> J
    L --> O[Re-scan and test]
    M --> O
    O --> G
~~~

This workflow covers **reconciliation and remediation**, not merely picking one label over another. Scanner failures or unsupported asset types must be recorded as **COVERAGE_GAP**, never concluding data is absent or safe.

## 12. Auditable conflict record template

~~~yaml
finding_id: LABEL-DEMO-021
asset_id: prod/commerce/orders/recipient_phone
asset_version: schema-v5
dimension: classification
taxonomy_ref: company-classification-v2
conflict_type: CLASSIFICATION_DOWNGRADE
assertions:
  - value: restricted
    source: approved_catalog
    evidence_ref: CAT-DEMO-100
    review_state: confirmed
  - value: internal
    source: sync_job
    evidence_ref: SYNC-DEMO-017
    review_state: proposed
effective_protection: restricted
resolution_state: awaiting_owner_review
assigned_owner: order_data_owner
runtime_verification_required: true
evidence_data_policy: metadata_only
~~~

The example avoids storing real phone numbers. If sample values are needed for confirmation, authorized staff access protected sources and record only conclusions/references. A finding must carry enough info to answer **who asserted which label, from which version, when, and why**.

### 12.1. Finding lifecycle states

~~~text
DETECTED
  -> NORMALIZED
  -> TRIAGED
  -> OWNER_ASSIGNED
  -> UNDER_REVIEW
  -> DECISION_APPROVED
  -> REMEDIATED
  -> REVERIFIED
  -> CLOSED

If verification fails: REOPENED
If evidence missing: NEEDS_EVIDENCE
~~~

Do not close a finding simply by deleting a lower label from the catalog. If logs or test files already captured data, handle affected paths and copies per policy.

## 13. Precedence rules and interim controls

A solid strategy separates **approved labels**, **label proposals**, and **effective runtime protection**.

| Dimension | Potentially suitable interim control | What must not be done automatically |
| --- | --- | --- |
| Ordered classification | Protect at stricter tier during review | Treat interim state as final approved decision |
| Category | Retain multiple evidence-backed categories; require review | Pick one category simply for text similarity |
| Purpose | Do not open unassessed new activities | Validate a new purpose just via labels |
| Recipient | Restrict new recipients or require approval | Union all allowlists |
| Retention | Review each copy, obligation, and timeline | Pick longest/shortest duration automatically |
| Unknown/unmapped | Record unknown state, restrict by risk | Default to Public |
| Safety-critical workflow | Use approved fallback paths and authority | Blindly halt vital operations |

These are **design principles**, not default legal mandates. Choosing fail-open vs. fail-closed must weigh disclosure risk against necessary functional availability.

### 13.1. Pseudo policy-as-code

~~~yaml
policy_id: label_conflict_resolution
taxonomy_ref: company-classification-v2
identity:
  require_environment: true
  require_asset_version: true
  require_dimension: true
rules:
  classification:
    levels: [public, internal, confidential, restricted]
    on_comparable_conflict:
      interim_protection: most_restrictive
      approved_state: disputed
      route_to: data_owner_and_security
      auto_downgrade: false
  purpose:
    on_unapproved_addition:
      enable_new_processing: false
      route_to: purpose_owner
  recipient:
    on_unapproved_expansion:
      enable_new_export: false
  retention:
    on_conflict:
      action: lifecycle_and_legal_review
      auto_delete: false
      auto_extend: false
  taxonomy_mapping:
    on_unknown_value: mapping_review
  coverage:
    on_scan_failure: record_gap
evidence:
  save_source_assertions: true
  avoid_raw_personal_values: true
~~~

Values in pseudo YAML are illustrative only, not runnable configs. A real engine must bind to access rights, DTOs, egress, logs, and retention. Never trust client-supplied purpose headers as authority.

## 14. Reconciliation pseudocode

~~~text
for asset in verified_inventory_scope:
    assertions = load_label_assertions(asset.id, asset.version)

    for dimension in group_assertions_by_dimension(assertions):
        values = normalize_by_versioned_taxonomy(dimension)

        if values.unmapped:
            create_finding("TAXONOMY_MAPPING_GAP", asset, dimension)
            continue

        if not same_asset_scope_and_time(values):
            preserve_distinct_assertions(values)
            continue

        if compatible_under_policy(values):
            retain_labels_and_provenance(values)
            continue

        finding = create_conflict_with_evidence(asset, dimension, values)

        if dimension == "classification" and ordered(values):
            set_temporary_protection(asset, strictest(values))
        else:
            enforce_approved_interim_controls(asset, dimension)

        assign_review_owner(finding)
        require_runtime_reverification(finding)

# Never auto-approve purposes, legal bases, or retention periods.
# Never auto-delete data, expand recipients, or erase label history.
~~~

Real implementations must handle race conditions: multiple scanners may write concurrently, and labels from older schema versions may arrive late. Record version, source, observation time, and finding idempotency keys to avoid duplicates and wrong overwrites.

## 15. End-to-end example: delivery system

Suppose the catalog stores `recipient_phone` as Confidential or Restricted per policy and delivery purpose. Services generate copies via events, analytics, logs, and test environments.

| Location | Declared or detected finding | Handling |
| --- | --- | --- |
| Source catalog | Owner-confirmed label | Keep as an authoritative evidence source |
| Warehouse copy pipeline | Flipped to Public by taking table-level label | Open conflict, fix mapping, block over-export |
| `OrderCreated` event | Marked Internal while payload carries phone | Check consumers, trim unneeded fields |
| Debug logger | Logs contain raw phone | Enforcement drift; fix logger and remediate existing logs |
| Regional report | Needs only order counts per region | Use projection/aggregation, check small groups |
| Staging snapshot | Marked `test_only` despite production copy | Do not auto-downgrade; use mock data or separate flow |
| Delivery cache | TTL longer than task need | Fix cache TTL after verifying purpose and impact |
| Record archive | May have separate retention schedule | Do not apply cache TTL to mandatory records |

### 15.1. Minimal event contract

~~~json
{
  "eventType": "OrderStatusChanged",
  "orderRef": "ORDER-DEMO-032",
  "status": "READY_FOR_DELIVERY",
  "occurredAt": "2026-01-01T09:00:00Z"
}
~~~

A consumer needing only status should not receive names, addresses, and contact numbers. Order IDs can still link to individuals; appropriate permissions, purpose, and retention remain required.

### 15.2. Resolution summary

Fix pipeline under-labeling via mapping corrections and downstream tests. Fix logs by blocking raw payloads at the source and checking copies. Fix analytics by minimizing field sets. Fix staging via appropriate test data. **No single catalog edit replaces all of these.**

## 16. Image/OCR and derived data scenarios

An ID image is approved as Restricted. An OCR system produces text, yet a classifier marks it Public because regex detects no ID numbers. The image contains handwriting and background regions with sensitive info, while the UI hides them only with a CSS overlay.

Issues:

1. OCR detecting nothing does not prove the document lacks sensitive data; account for false negatives and non-text content.
2. OCR text is a separate asset with lineage from the image; do not auto-downgrade without checking inference/identifiability.
3. CSS overlays do not strip content from files downloaded by browsers; server-side filtering and real redaction are needed for shared outputs.
4. For multi-layer/thumbnail/metadata PDFs, a black box on a page is insufficient proof that all data was removed.
5. Short outputs like `verificationStatus` can be evaluated separately, while source images and texts still need distinct retention and access controls.
6. Deleting the original image does not automatically delete crops, OCR full text, previews, logs, DLQs, backups, or test files.

This represents both a **classification conflict** between source and derived output, and potential **enforcement drift** in image delivery. Address both.

## 17. Testing label conflicts at runtime

Test suites must verify **system behavior**, not merely metadata sync outcomes.

| Scenario | Expected result |
| --- | --- |
| Scanner proposes Public for approved Restricted field | No auto-downgrade; finding routed for review |
| Health and Restricted coexist on one asset | Distinct dimensions coexist, no false conflict |
| Two unmapped taxonomies | Mapping gap finding, no arbitrary tier assumptions |
| Internal table contains Restricted field | Field protected per policy, does not inherit low tier |
| Aggregated view | Assess linkage and small groups before downgrading |
| New event consumer added | Verify purpose, recipients, and required fields |
| Two conflicting retention rules | Authorized owner inspects copies, durations, exceptions |
| Scanner lacks bucket access | Coverage gap, never mark Public |
| Debug logger logs raw PII | Report enforcement drift and fix source |
| Copy production to staging | Keep protection requirements until processed per workflow |
| Policy engine missing label | Apply approved interim controls, never expand permissions |
| Catalog label fixed yet old logs still hold PII | Do not close until copy remediation is verified |

### 17.1. Given–When–Then

~~~text
Given:
  - recipient_phone is owner-confirmed as Confidential
  - sync job proposes Public for the copy
  - analytics lacks purpose to receive phone numbers
When:
  - reconciliation runs and producer emits new events
Then:
  - store both assertions with provenance
  - do not lower effective protection pre-review
  - analytics does not receive recipient_phone
  - logs and traces contain no raw phone
  - owner receives finding for resolution
  - close only after re-scan and runtime tests pass
~~~

Also test error paths, timeouts, retries, legacy event schemas, stale caches, and backup restores; those branches can retain stale data or labels after the main path is fixed.

## 18. Metrics, reviews, and evidence

| Metric | What to specify |
| --- | --- |
| Conflicts by dimension | Classification, category, recipient, purpose, retention, taxonomy |
| Risk tier and finding age | Prioritize protection drops, widened access, sensitive data |
| Percentage of findings reverified | Do not count closed tickets alone |
| Taxonomy mapping gaps | Which sources and versions lack mappings |
| Unowned labels | Which assets lack confirmation |
| Drift at API/event/log/export | Runtime wrong despite matching catalog |
| Scanner coverage | Successfully scanned scope; never equate empty with safe |
| False positives/negatives | Evaluated on authorized, controlled samples |
| Recurring conflicts | Detect pipelines or workflows repeatedly mislabeling |
| Overdue copies | Caches, DLQs, tests, exports, and backups needing review |

**Zero findings does not prove safety.** Scanners might skip images, connectors might fail, or manual exports might be missing from inventory. Reports must include denominators, scope, timestamps, policy versions, and observation gaps.

Good closure evidence includes finding ID, initial assertions, decision/owner, code/config/policy changes, real-path test results, copy statuses, and verification timestamp. Never copy personal data into tickets just as proof.

## 19. Mistakes to avoid

**"Taking the highest label finishes it."** That may provide interim protection in ordered taxonomies, yet does not fix drift causes or purpose/retention.

**"Latest record wins."** A scanner updating later does not hold higher approval authority. Provenance and review are needed.

**"Every differing label is a conflict."** Data category, classification, purpose, and retention are separate dimensions.

**"Tokens or hashes are public data."** Linkability, reverse lookups, or re-identification may remain. Evaluate the transformation.

**"Grant every recipient appearing in any policy."** Unioning allowlists can expand permissions beyond approval.

**"Longer retention is always better."** Over-retention carries risk; premature deletion can also violate valid obligations.

**"Fixing the label fixes the incident."** APIs/logs/test files may still hold raw data. Verify and remediate copies.

**"Unscanned means nonexistent."** Tool coverage, permissions, and error rates must be explicitly documented.

## 20. Guided case study exercise

A care-booking platform has fields **`patientRef`, `appointmentTime`, `serviceName`, `observationValue`, `freeTextNote`** plus document images. The catalog labels observations, notes, and images as Restricted, yet:

- Warehouse marks `observationValue` Internal because the column is named **`metric`**.
- Notification service receives the full appointment object, including health notes.
- OCR text is marked Public because scanners found no ID-number pattern.
- Reports by specialty and month contain very small groups.
- Cache and records have differing retention, yet deletion jobs share one TTL field.
- Staging holds a production snapshot labeled **`test_only`**.
- Error loggers write the entire object containing notes.
- A deletion request arrives while a subset of records has a confirmed separate retention obligation.

### 20.1. Analysis

| Issue | Type | Resolution |
| --- | --- | --- |
| Warehouse Internal vs. source Restricted | Classification/lineage conflict | Appropriate interim protection, fix mapping, review field |
| Notification receives notes | Purpose/recipient mismatch | Use minimal appointment and status DTO |
| OCR text Public | Conflict from insufficient detection | Check pixels/OCR, keep label when evidence lacking |
| Small-group aggregate | Re-identification risk | Assess groups and permissions before downgrading |
| Shared TTL on cache/records | Retention conflict | Separate policies and expiration triggers per copy |
| Staging `test_only` | Environment-based downgrade | Use synthetic data or approved real-data workflow |
| Raw object in error log | Enforcement drift | Fix logging and assess already-created logs |
| Deletion request with retention exception | Lifecycle review | Retain strictly substantiated portion; process other copies per policy |

### 20.2. Acceptance workflow

1. Normalize asset IDs and lineage across sources, warehouse, OCR, logs, tests, and backups.
2. Separate dimensions and assertion sets; never merge category/sensitivity/purpose into one label.
3. Assess impact, choose interim measures for new export paths, and assign owners.
4. Verify policy sources, purposes, recipient rights, and retention for every copy type.
5. Fix mappings, serializers, loggers, OCR rules, test data, and lifecycle jobs.
6. Re-scan and run tests across APIs/events/logs/exports/backups/tests using synthetic data; note untested scope.
7. Close findings only when approved labels and runtime enforcement align and evidence is properly stored.

### Self-check questions

1. When do two differing labels not constitute a conflict?
2. Why is a strict interim protection level not the final label decision?
3. Why should retention conflicts never be resolved by taking the longest day count?
4. How can table-level and column-level labels conflict?
5. Does an OCR scanner finding no PII prove an image is Public?
6. How can a new consumer create an issue even when the event schema did not change?
7. Why do both source owners and scanners need evidence?
8. What is the difference between a label conflict and enforcement drift in logs?
9. When can aggregates still disclose personal data?
10. What must be verified before closing a finding?

## 21. Summary

**Label conflict** is a discrepancy needing resolution among metadata assertions on **the same asset, same dimension, and matching comparison context**. Sound resolution is not merely picking one label string: preserve provenance, taxonomy, versions, timestamps, owners, and impacts across data flows.

A reliable workflow is **detect → normalize → classify conflict → interim protect → owner review → fix metadata or systems → runtime verification → close with evidence**. For ordered classifications, stricter tiers can provide interim protection; for purposes, recipients, and retention, never auto-open permissions or choose durations arbitrarily. The ultimate goal is **real data collected, used, shared, and stored for approved purposes with verified protections**, including across logs, backups, events, exports, and test environments.
