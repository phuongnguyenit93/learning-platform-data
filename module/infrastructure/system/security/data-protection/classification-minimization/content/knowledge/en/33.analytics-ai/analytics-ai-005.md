# PII in Datasets

## Learning Objectives

After completing this lesson, learners can:

- Explain **PII (Personally Identifiable Information)** and distinguish **direct identifiers, indirect identifiers, quasi-identifiers, sensitive data, derived data, and authentication secrets** in analytics and AI environments.
- Identify PII at the **dataset, column, row, free-text, metadata, and inference-output** levels, even when a dataset does not contain explicit names or emails.
- Design **data inventory, lineage, classification, and purpose binding** across ingestion, ETL/ELT, data lakes, warehouses, BI, notebooks, feature stores, training/evaluation datasets, vector stores, model artifacts, and exports.
- Apply **data minimization**: drop unnecessary columns, restrict rows, limit time windows, coarsen precision, aggregate, avoid purposeless joins, reduce copies, and replace real data with synthetic data when appropriate.
- Distinguish **masking, redaction, pseudonymization, tokenization, hashing/HMAC, aggregation, anonymization, and differential privacy**, along with their practical protection limits.
- Identify risks of **re-identification, linkage, membership inference, model inversion, memorization, attribute inference**, and inference from small groups or query results.
- Design a **dataset access contract** by principal, tenant, purpose, region, dataset version, fields, rows, operations, duration, and recipient; apply RBAC/ABAC and control exported copies as well.
- Design **retention, deletion, correction, reclassification, and downstream propagation** when source data changes or its purpose ends, without claiming a model has "forgotten" when lacking evidence.
- Write illustrative **SQL, Python, YAML, and JSON Schema** examples, synthetic canary tests, schema drift checks, and train/test leakage and cross-tenant exposure checks.
- Build **audit/evidence, incident response, metrics, and checklists** to handle PII in analytics/AI pipelines end-to-end.

This lesson belongs to the **Analytics and AI** chapter in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling to purpose and sharing scope; applying masking, collection restriction, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle. For datasets serving analytics/AI, risk does not stop at storing raw records: **joins, feature engineering, embeddings, reports, notebooks, and models can create derived copies or new identifying signals**. Therefore, governance must cover **raw data, transformed data, consumers/accessors, and output lifecycles**.

## 1. What Is a Dataset Containing PII?

A **dataset** is a collection of data managed as an asset: it has a schema, identifier, version, source, owner, purpose, access permissions, storage location, retention period, and copies/derivatives. It may be:

- A relational table or view in a data warehouse.
- A CSV/JSON/Parquet/Avro file in a data lake.
- A dataframe in a notebook or in the memory of a job.
- A collection of clickstream events, telemetry, or support tickets.
- A feature table, feature vectors, or training examples.
- An AI test/evaluation/prompt-response dataset.
- Embeddings, vector index, RAG chunks, or retrieval metadata.
- A report, dashboard, summary table, or model output.
- An archive, snapshot, or dataset at an external provider.

A dataset is considered **to contain PII** when it holds information that can identify or link to an individual given the context and available data, not only when it has columns named `full_name` or `email`.

### Example

Consider the table:

| record_ref | city | age | visit_time | purchase_category |
| --- | --- | --- | --- | --- |
| r-01 | C1 | 28 | 2026-11-20 08:21 | healthcare |
| r-02 | C1 | 29 | 2026-11-21 09:10 | grocery |
| r-03 | C2 | 47 | 2026-11-22 18:30 | transport |

There is no name, phone number, or email. However, **city + age + detailed timestamp + rare behavior** can be linked with external data or the source system, especially when a group is very small. A dataset does not automatically become anonymous simply because the `customer_id` column was removed.

## 2. Distinguishing Direct PII, Indirect PII, and Inferred Data

| Category | Examples | Assessment |
| --- | --- | --- |
| **Direct identifier** | Full name with context, email, phone number, ID document number | Can identify directly |
| **Pseudonymous identifier** | customer_ref, token, loyalty ID, device ID | Can look up mappings or link across tables |
| **Quasi-identifier** | Age, occupation, postal/area code, timestamp, location | Combining multiple attributes can identify |
| **Sensitive attribute** | Health status, financial behavior, private content | High risk when linked to a person |
| **Free text/unstructured** | Support note, search query, OCR, prompt | May contain PII outside the schema |
| **Biometric/location signal** | Facial image, voice embedding, precise coordinates | Can identify or track |
| **Derived features** | Risk score, churn prediction, purchase embeddings | Can link to a person or reveal attributes |
| **Graph relationships** | Contact, transaction, or household relationships | Can identify through structure even without names |
| **Model/evaluation output** | Predictions, rankings, explanations, memorized text | May leak content from training/eval |
| **Secrets** | API keys, session tokens, passwords | Not necessarily PII, but must be excluded or protected separately |

### PII Is a Context-Dependent Concept

An opaque code `subject-7QK` meaningless to outsiders can still be PII when the feature store holds a `subject_ref -> customer account` mapping table. Sparse coordinates can become an identifier when combined with time and public data. Conversely, **not every integer is PII**; linkability, purpose, subjects, and other data accessible to actors must be examined.

In this document, **PII** is a general technical term; the scope of "personal data" or sensitive data must be checked against applicable regulations, contracts, and policies rather than inferring a single legal list for every context.

## 3. Why Do Analytics and AI Increase PII Risk?

An operational database might restrict an API to returning three fields, but analytics pipelines tend to copy many tables, consolidate them, retain history, and open access for SQL/notebooks.

Mechanisms that increase risk:

1. **Data replication:** raw data copied to lake, warehouse, dev/staging, and BI.
2. **Schema widening:** ETL using `SELECT *` or dumping entire JSON payloads.
3. **Join/linkage:** multiple individually low-sensitivity tables combine into an easily identifiable set.
4. **Historical snapshots:** data deleted at the source still persists in snapshots.
5. **Feature engineering:** generating attributes capable of inferring facts about individuals.
6. **Notebook outputs:** dataframe previews, HTML, checkpoints, and artifacts storing raw data.
7. **Training/evaluation copies:** data packaged into new dataset versions.
8. **Provider egress:** inputs sent to labeling, model, embedding, or analytics services.
9. **RAG/vector stores:** text chunks and metadata remain retrievable.
10. **Model-related leakage:** memorization, inference, or debug traces.
11. **BI small groups:** aggregates revealing information about groups with very few people.
12. **Exports:** downloaded CSV/PDF/Parquet files often bypass read-time controls.

### A Typical Example

A team wants to measure "average document verification processing time per day," yet copies full document images, OCR text, names, emails, and prompts into the data lake. Most of those fields are **unnecessary** for this KPI. An appropriate analytics dataset might only need `day`, `verification_stage`, `duration_bucket`, and counts, paired with checks for small-group inference risk.

**The first question is not "how do we mask email?" but "why does email need to enter the dataset at all?"**

## 4. PII Lifecycle Through Analytics and AI

```mermaid
flowchart TD
  SRC["Source application: profiles, tickets, documents"] --> ING["Ingest / CDC / batch / events"]
  ING --> RAW["Raw/landing zone"]
  RAW --> CUR["Curation: projection, filtering, minimization"]
  CUR --> WH["Warehouse / BI"]
  CUR --> FEAT["Feature store / ML dataset"]
  CUR --> TEXT["OCR / text chunks / RAG"]
  WH --> DASH["Dashboard / report / CSV"]
  FEAT --> TRAIN["Training / evaluation / experiment tracking"]
  TRAIN --> MODEL["Model artifact / inference"]
  TEXT --> VECTOR["Embedding / vector index"]
  VECTOR --> RET["Retrieval / prompt / response"]
  RAW --> LOG["Logs / notebook outputs / CI artifacts"]
  TRAIN --> LOG
  MODEL --> LOG
  DASH --> EXP["External recipient"]
  RET --> EXP
  RAW --> BACK["Snapshot / backup / archive"]
  WH --> BACK
  P["Classification + purpose + retention policy"] -.-> ING
  P -.-> CUR
  P -.-> TRAIN
  P -.-> RET
  P -.-> EXP
  DEL["Deletion/consent/rights/hold decisions"] -.-> RAW
  DEL -.-> WH
  DEL -.-> FEAT
  DEL -.-> TEXT
  DEL -.-> TRAIN
  DEL -.-> BACK
```

**Every arrow that creates a copy, changes permissions, or transforms content needs review.** If a copy loses its link to the source, handling scoped correction, retention, or deletion later becomes very difficult.

### A Minimum Asset Inventory

| Field | Role |
| --- | --- |
| `dataset_ref`, `dataset_version` | Dataset and revision |
| `owner_ref`, `steward_ref` | Policy and technical accountability |
| `source_asset_refs` | Source systems and versions |
| `processing_activity_ref` | Exact purpose |
| `classification_ref` | Data/sensitivity label |
| `field_classification_map_ref` | Labels mapped down to each field/feature |
| `subject_scope_ref`, `tenant_scope_ref` | Subject/tenant scope |
| `schema_contract_ref` | Approved schema |
| `transformation_version` | How the dataset is generated |
| `recipient_refs` | Downstream stores/vendors/recipients |
| `storage_location_refs` | Region, lake, bucket, warehouse |
| `retention_policy_ref` | Trigger, duration, and holds |
| `deletion_lineage_ref` | Derived copies requiring reconciliation |
| `access_policy_ref` | Read/export/train/infer entitlement |
| `last_verified_at` | Verification timestamp |

Even an "anonymous" ID in an inventory can still help link subjects. The registry must have its own permissions and retention, and must not contain raw records merely for convenient lookup.

## 5. Design Questions Before Creating a Dataset

Before running an analytics/AI job, answer:

1. **Business question:** what problem needs solving, what metric or ML outcome is targeted?
2. **Purpose:** is it approved for this data category and processing activity?
3. **Need-to-have fields:** why is each column necessary?
4. **Rows/subjects:** whose data and which tenants are needed?
5. **Time window:** how much history is needed, and at what granularity?
6. **Output:** aggregate/statistic, prediction, or individual-level records?
7. **Destination:** processed internally or exported to an AI/analytics provider?
8. **Access:** who may query, train, export, debug, or download?
9. **Derived copies:** where are notebooks, feature stores, caches, and artifacts generated?
10. **Retention:** upon what event do the dataset and each copy expire?
11. **Revoke/delete/correction:** when the source changes, how are older versions handled?
12. **Evidence:** how is adherence to the right fields, rows, and scope proven?

### KPI Problem Example

**Requirement:** measure daily completed verification rate by channel.

**Do not start with:** exporting the user table via `SELECT *` plus images and OCR.

**Better starting point:** an aggregated dataset from status events with `day`, `channel_code`, `total_cases`, and `verified_cases`, with controls for small groups, tenants, and processing purpose. If analyzing individual cases is required for debugging, create a **separate restricted-access workflow**, rather than expanding the KPI dataset for all analysts.

## 6. Designing Data Classification at Column, Row, and Dataset Levels

A dataset can contain a mixture:

- Column `country_code` is relatively low-sensitivity in some contexts.
- Column `email` is a direct identifier.
- Column `customer_ref` is a pseudonymous link.
- Column `complaint_text` may contain medical records or document numbers.
- Column `risk_score` is an inferred attribute that can impact an individual.
- A row combining multiple features becomes easily identifiable.
- A district-level summary table may contain a group with only one individual.

### Classification Rules

**Dataset classification is not merely "the max label of column names."** Actual content, rows/groups, linkability, available mappings, purpose, and recipients must all be evaluated. Even a table containing only aggregate numbers carries risk of **disclosure via small cells**.

| Layer | Example label/rule | Control |
| --- | --- | --- |
| Source asset | `RESTRICTED_IDENTITY` | Restrict ingestion/use |
| Column | `DIRECT_IDENTIFIER` | Omit/mask/restrict |
| Row | Tenant/subject entitlement | Row-level filtering |
| Derived feature | `INFERRED_SENSITIVE` | Reclassification, purpose-bound access |
| Dataset | `RESTRICTED_ANALYTICS` | Protected storage/processor approval |
| Output | `AGGREGATED_REVIEW_REQUIRED` | Small-group disclosure checks |
| Model output | `PERSON_LEVEL_PREDICTION` | Inference authorization, logging policy |

**If classification changes at the source, do not assume every training/eval/cache copy has updated.** Events, lineage, and per-target verification are required.

## 7. Purpose Binding and the Principle of Purpose-Bound Use

A dataset "valid for operational reporting" is not automatically valid for:

- Training a model to predict individual behavior.
- Sharing with a new processor.
- Trying out an external foundation model.
- Creating a public chart containing small groups.
- Linking identity with advertising/personalization.
- Keeping indefinitely in debug notebooks.
- Running a scoring model that impacts an individual.

**Purpose binding** should be expressed via references to an approved processing activity, allowed operations, and recipients. Decisions to use data must rely on applicable legal/policy grounds, organizational policy, and competent review; do not assume "for analytics/AI" is a sufficiently specific purpose.

### Example Decision Matrix

| Request | Potentially appropriate decision |
| --- | --- |
| Compute daily completed case counts | Allow aggregation with small-group checks |
| Debug a specific case | Role-authorized, audited, time-bound access |
| Export raw PII to analysts without need-to-know | Deny or redesign |
| Use KPI dataset to train a new individual-level model | Review purpose/basis, do not reuse by default |
| Transfer training data to an unapproved vendor | Block until contract/security/privacy review completes |
| Keep raw snapshots indefinitely for "future research" | Inappropriate without purpose and retention |
| Use synthetic fixtures to test pipelines | Prefer when meeting testing requirements |

## 8. Filtering Data Before Copying Into Lake/Warehouse

In batch/ETL architectures, minimize **as close to the source as possible**:

1. Define a fields allowlist per use case.
2. Select only approved rows/tenants.
3. Select the event-time window.
4. Exclude free text/images if unneeded.
5. Coarsen precision of timestamps, locations, or ages when appropriate.
6. Never bring secrets or authentication data into the landing zone.
7. Keep required version/lineage metadata in a restricted area without raw payloads.
8. Verify output schema and field counts.
9. Ensure sink, processor, and region are approved.
10. Clean up intermediate job artifacts on their own TTL.

### Comparison

**Avoid:**

```sql
-- Anti-pattern: copy all data into an analytics table.
CREATE TABLE analytics_raw_copy AS
SELECT *
FROM identity_verification_documents;
```

**Better when the goal is only a daily KPI:**

```sql
-- General illustrative SQL: DATE functions and syntax depend on the engine.
SELECT
    tenant_id,
    CAST(completed_at AS DATE) AS completion_day,
    verification_channel_code,
    COUNT(*) AS case_count,
    SUM(CASE WHEN status = 'VERIFIED' THEN 1 ELSE 0 END)
      AS verified_count
FROM verification_events
WHERE tenant_id = :authorized_tenant_id
  AND completed_at >= :authorized_from
  AND completed_at < :authorized_to
  AND processing_activity_code = 'APPROVED_KPI'
GROUP BY
    tenant_id,
    CAST(completed_at AS DATE),
    verification_channel_code;
```

Note: SQL can aggregate, yet **it does not by itself address small-group risk, tenant scoping at report export time, or whether source purposes/authorizations are valid**. `:authorized_tenant_id` must be verified by the backend from the actor, never trusted from client input. Do not log bind values or raw queries containing identifiers.

### Minimize Data Even When Analytics Queries Only Use Aggregates

If a raw `SELECT *` copy has already been loaded into the lake and aggregated afterward, the minimization goal **has not been met**: excess data has already appeared in landing zones and backups. Selective ingestion or a restricted raw zone with clear basis, retention, and permissions must be designed.

## 9. Quasi-Identifiers and Linkage Attacks

A single column like `birth_year` is insufficient to identify most people. However, combining it with `postal_area`, `visit_timestamp`, and `occupation` can sharply narrow down the set of individuals.

### Thought Experiment

Dataset A:

```text
age_band=30-39, district=ZONE-7, visit_date=2026-11-18
```

Dataset B (with different access permissions):

```text
public_event_attendee, district=ZONE-7, same date
```

If someone with external knowledge can link them, dataset A is **not inherently anonymous**, even without an ID. Risk depends on rarity, reference sources, timing, and actor permissions.

### Ways to Reduce Risk

- Omit columns not yet needed for the business question.
- Generalize into `age_band` instead of exact age.
- Round timestamps to day/week when sufficient.
- Use broader geographic areas if consistent with purpose.
- Avoid stable join keys across multiple datasets.
- Restrict arbitrary joins and dataset exports.
- Evaluate small groups and repeated query patterns.
- Check outputs of analyst notebooks and dashboards.
- Reclassify after feature engineering.

**Reducing granularity does not guarantee absolute anonymity.** It must be evaluated against the threat model, reference datasets, and plausible inferences.

## 10. Joins Expand the Identification Surface

Two independent datasets may each have a low classification, yet a `JOIN` creates a combination containing sensitive information:

```sql
-- Anti-pattern: join full personal data for "convenient exploration."
SELECT *
FROM purchase_events p
JOIN customer_profiles c
  ON p.customer_ref = c.customer_ref
JOIN support_notes s
  ON c.customer_ref = s.customer_ref;
```

Risks:

- Increases field count and linkability.
- Merges multiple processing purposes.
- Exposes free text, history, and rare behavior.
- Creates result caches/notebook outputs containing PII.
- Once exported to CSV, real-time query permissions no longer apply.
- With duplicate keys, a one-to-many join duplicates user data.

### Join Contract

Define a `join_ref` or purpose-bound view: which tables/fields, which actors, purpose, tenant boundary, cardinality, and output label. A join valid in SQL is not necessarily permitted for data processing.

### Avoiding Cross-Tenant Leaks

Do not allow joins solely on `customer_id` when IDs can collide across tenants. Joins require tenant scoping or a provably globally unique key design, alongside backend authorizations. RLS at the source does not automatically protect data already exported to files or other platforms.

## 11. Pseudonymization and Tokenization in Datasets

**Pseudonymization** replaces direct identifiers with references/tokens while still permitting identification via mapping or linkage. It reduces direct exposure, but **does not turn a dataset into anonymous data**.

### Tokenization Design

- Separate the mapping vault from datasets meant for analysts.
- Grant access only to tasks whose purpose requires re-lookup.
- Separate token namespaces by tenant/purpose where appropriate.
- Do not use unsalted/plainly hashed email or phone as a global token.
- Define rotation and required linkability upfront.
- Audit all detokenization and bulk exports.
- Apply independent retention and deletion logic to the mapping.
- Do not use tokens as "passwords" or credentials.
- Check whether the dataset still contains quasi-identifiers and inferred sensitive features.

### Example Dataset After Separating Mapping

| analyst_subject_ref | event_day | failure_category | duration_bucket |
| --- | --- | --- | --- |
| subject-demo-1 | 2026-11-20 | TIMEOUT | 0–2s |
| subject-demo-2 | 2026-11-21 | VALIDATION | 2–5s |

If the use case only needs aggregates, still ask **whether `analyst_subject_ref` is needed at all**. A token does not make an unnecessary field "worth keeping."

## 12. Hashing/HMAC Does Not Solve PII on Its Own

Anti-patterns:

- `SHA256(email)` across every dataset causes identical emails to yield identical digests, making joins trivial.
- `SHA256(phone)` is vulnerable to dictionary guessing due to its constrained value domain.
- Using a single global salt to create a stable ID across systems enables unwanted tracking.
- Logging raw PII before hashing; the source still lingers in logs.
- Storing reversible keys/salts alongside the dataset.
- Allowing the analytics team to use mappings/fingerprints to track individuals.

### When Correlation Is Truly Needed

A **secret-keyed HMAC** scoped by namespace/tenant/purpose and duration, with keys managed in KMS/HSM by design, may be used—yet linkability, key compromise, and whether a stable identifier is genuinely required must still be evaluated. This is a **risk-reduction measure**, not a claim that the data is anonymous.

If the goal is solely daily counts, **do not generate per-subject fingerprints**.

## 13. Masking, Redaction, and Generalization in Analytics

| Measure | Effect | Limitations |
| --- | --- | --- |
| **Column omission** | Field never enters the dataset | Must still check other raw staging copies |
| **Row filtering** | Reduces subject/tenant set | Requires permission checks and query boundaries |
| **Suppression** | Hides risky groups/cells | Can still be inferred via totals/other queries |
| **Coarsening/bucketing** | Reduces precision of age, time, location | Quasi-identifiers can still be rare |
| **Partial masking** | Hides part of a string | Remaining portion can still be linkable |
| **Redaction** | Replaces raw value with placeholder | Raw data may remain at source/processor |
| **Tokenization** | Separates identity from dataset | Mapping vault remains sensitive data |
| **Aggregation** | Counts/averages at group level | Small cells and differencing can leak |
| **Noise injection** | Makes results less exact to curb inference | Requires proper noise design and evaluation |
| **Synthetic generation** | Uses generated data instead of raw | Risks memorization and utility/privacy trade-off |
| **Differential privacy** | Conditional mathematical guarantee for a mechanism | Depends on threat model, epsilon/delta, composition |

Never name a function `anonymize()` just because it strips email or swaps IDs. A **re-identification risk assessment** and explicit operating assumptions must accompany any "anonymous" conclusion.

## 14. Grouping, Small Cells, and Differencing Attacks

Even a table with only `COUNT(*)` can disclose information if:

- A group contains only one or two people.
- An observer already knows the group's membership list.
- Two queries differ by a single filter, allowing subtraction of the two counts.
- A dataset updates over time and dashboards publish multiple snapshots.
- Analysts can arbitrarily drill down and filter.
- Multiple overlapping summary tables and public information exist.

### Example

Table:

| district | rare_case_count |
| --- | --- |
| ZONE-A | 1 |
| ZONE-B | 20 |

If someone knows that exactly one person in ZONE-A belongs to the analyzed cohort, `rare_case_count=1` can reveal a sensitive attribute. Hiding names is not enough.

### Ways to Reduce Risk

- Output only cohorts meeting an approved threshold.
- Merge small groups with other groups when appropriate.
- Restrict arbitrary drill-down and flexible ad-hoc querying.
- Protect complementary totals to prevent subtraction.
- Round/bucket values and consider appropriate noise.
- Review external publications/recipients differently from internal dashboards.
- Never declare "zero risk" solely from a threshold.

**Small-cell thresholds must be determined by context**; there is no single automatic number universally safe for every dataset.

## 15. k-Anonymity and Its Limits

**k-anonymity**, in its simple model, requires each combination of quasi-identifiers to appear in at least `k` records in the evaluated table. This technique helps analyze one form of linkage risk, but has limits:

- Records in the same group may share a sensitive attribute, causing a **homogeneity attack**.
- An adversary with background knowledge can infer further facts.
- Multiple releases or temporal updates create linkage.
- Does not inherently protect against membership inference in all contexts.
- Does not guarantee a model trained on the dataset avoids memorization.
- Incomplete selection of quasi-identifiers leads to false conclusions.
- A group of k records could represent just one person if records repeat per subject.
- Utility can degrade sharply under generalization.

**k-anonymity is not an "anonymize button."** Consider l-diversity, t-closeness, or other methods when suitable, though no single formula protects against every threat or replaces evaluation of data and processing basis.

### The Right Questions

- Which quasi-identifiers are actually observable?
- Is the unit to protect a **row, subject, or household**?
- Which public or processor datasets could be joined against it?
- Are reports released repeatedly over time?
- Can users run arbitrary queries?

## 16. Differential Privacy: Adding Noise Alone Is Not Enough

**Differential privacy (DP)** defines how the output distribution shifts within bounded limits when one contributing unit of data changes, under a specific **adjacency definition** and privacy parameters (commonly denoted `ε`, sometimes `δ`). It is often useful for aggregate statistics or training using suitable methods.

### What DP Does Not Automatically Do

- Does not automatically delete raw sources.
- Does not protect copies in logs, exports, or notebooks if raw data is still used outside the mechanism.
- Does not replace rights and processing-purpose reviews.
- Does not make every model output safe if implementation is flawed.
- Does not neutralize risk when **privacy budget/composition** is ignored.
- Is not merely adding arbitrary Gaussian noise to a table and calling it "DP."
- Does not completely solve fairness, utility, or security.

### Decisions Required

1. **Unit of protection:** an event, a user, or a household?
2. **Adjacency:** are two datasets considered neighbors by differing in one record or one subject?
3. **Sensitivity/clipping:** how much can one person contribute?
4. **ε, δ, and composition:** how is the privacy budget chosen and tracked?
5. **Mechanism and accounting:** implemented accurately according to a reviewed library/design?
6. **Output scope:** who has access, what precision level, republication rules, query allowances?
7. **Evaluation:** accuracy, bias, group-level disclosure, budget exhaustion?

Never pick epsilon by a context-free "universal safe threshold"; accountable owners must weigh the threat model, regulations, and utility.

## 17. Synthetic Data: Prefer for Testing, Evaluate the Source

**Synthetic data** is useful for testing pipelines, schemas, software features, and edge cases without using raw real-person data.

### Distinctions

- **Rule-based synthetic:** generated from fictitious rules/fixtures without learning directly from real people.
- **Statistical synthetic:** sampled from controlled statistics.
- **Generative synthetic:** a model learns from original data and generates new records.

Each category carries different risk levels. A generative model can **memorize rare records**, producing examples nearly identical to real records. Labeling data `synthetic` does not guarantee anonymity.

### Checklist for Synthetic Datasets

1. Identify source, generator/version, and purpose.
2. Do not copy real names, emails, or photos into examples.
3. Use `example.test` domains, fake IDs, and values not tied to real individuals.
4. Evaluate uniqueness/nearest-neighbor distances and resemblance to training data if the generator learned from raw data.
5. Check train/test leakage and subject-level overlap.
6. Do not use synthetic data to claim system compliance if tests have not covered production data paths.
7. Restrict permissions/retention of generated datasets while residual risk remains.
8. Record lineage: whether the synthetic dataset came from rules, stats, or which trained model.

**Rule-based synthetic data is the first choice for unit/integration tests** whenever it meets testing needs.

## 18. Dataset Contracts, Schemas, and Preventing Field Drift

A solid schema is essential to data minimization:

- Dataset ID and schema version.
- Approved field allowlist and types.
- Source-to-output column mapping.
- Field classification and purpose.
- Nullable/missing-value semantics.
- Time granularity and locale.
- Tenant/subject scope.
- Output recipient/destination.
- Row- and field-level access requirements.
- Allowed transformations and output retention.
- Unknown/new field handling.
- Validation/evidence requirements.

### Why Is `SELECT *` Dangerous?

When the source adds `identity_number` or `health_note`, an ETL using `SELECT *` inadvertently pulls the new field into the lake/warehouse. In training pipelines, auto-generated features may absorb fields the model owner never reviewed. **Schema drift can turn into purpose drift.**

### How Should the Contract Fail?

A new field should not flow out by default. Systems can **fail closed, drop unapproved fields, record a metadata-only violation, and require review**. At the same time, design fail-safe handling for mandatory events/audits: do not dump raw rejected rows on validation failure.

## 19. Dataset Policy as YAML

A policy can define usage boundaries for analytics/AI datasets, yet **YAML does not enforce permissions or execute deletions on its own**. It must map to controls across ingestion, storage, query, training, and egress.

```yaml
pii_dataset_policy:
  policy_id: ANALYTICS-CASE-KPI-V1
  state: DRAFT_FOR_REVIEW
  dataset_ref: DS-CASE-KPI-DAILY
  owner_role: case-data-owner
  steward_role: analytics-data-steward
  processing_activity_ref: ACT-CASE-OPERATIONS-KPI
  purpose: approved_internal_operational_aggregation

  sources:
    - source_ref: VERIFICATION-EVENTS
      source_schema_ref: VERIFICATION-EVENTS-V3
      allowed_tenant_scope: authorized_tenants_only
      source_label_ref: RESTRICTED-SOURCE
    - source_ref: CASE-STATUS
      source_schema_ref: CASE-STATUS-V2
      allowed_tenant_scope: authorized_tenants_only

  output_contract:
    schema_ref: CASE-KPI-DAILY-V1
    allowed_fields:
      - tenant_ref
      - completion_day
      - channel_code
      - case_count
      - verified_count
    forbidden_categories:
      - direct_identity
      - credential
      - raw_document_image
      - raw_ocr_text
      - free_text_support_note
      - raw_ai_prompt
    unknown_field_action: REJECT_AND_REPORT_METADATA_ONLY
    allowed_granularity: day
    small_group_review_required: true
    raw_row_export: forbidden

  access:
    allowed_actions:
      - read_approved_aggregate
    training_uses_allowed: false
    external_export_allowed: false
    tenant_scope_from_backend: required
    read_and_export_entitlements_separate: true

  storage:
    allowed_region_refs:
      - APPROVED-ANALYTICS-REGION
    encrypted_at_rest: true
    encrypted_in_transit: true
    derived_copy_registration: required
    unapproved_notebook_cache: forbidden

  lifecycle:
    retention_policy_ref: KPI-DATASET-RETENTION
    source_correction_reconciliation: required
    source_deletion_impact_review: required
    backup_and_restore_controls_ref: KPI-RESTORE-POLICY
    temporary_artifact_ttl_ref: ANALYTICS-TEMP-TTL

  evidence:
    contract_test_ref: CASE-KPI-CONTRACT-TEST
    lineage_verification_required: true
    no_raw_values_in_audit: true

  governance:
    reviewer_role: privacy-security-analytics
    approval_ref: null
    reviewed_at: null
```

### Meaning

- `state: DRAFT_FOR_REVIEW` and `approval_ref: null`: not yet approved for production.
- `training_uses_allowed: false`: this KPI dataset is not implicitly valid for model training.
- `source_deletion_impact_review`: does not blindly delete aggregates in every case, but requires evaluating specific dependencies and obligations.
- `small_group_review_required`: does not mean the system already provides differential privacy.
- `unknown_field_action`: only takes effect if the pipeline validator/sink actually implements it.
- `forbidden_categories` must map from classifications down to fields/features, including nested JSON and free text.

A real policy needs an approver, version, effective time, and enforcement testing; neat field names do not prove enforcement.

## 20. JSON Schema for a Minimized Dataset

Example of an output contract for **daily KPIs**:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CaseKpiDailyV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "tenantRef",
    "completionDay",
    "channelCode",
    "caseCount",
    "verifiedCount"
  ],
  "properties": {
    "tenantRef": {
      "type": "string",
      "pattern": "^TENANT-[A-Z0-9-]+$",
      "maxLength": 64
    },
    "completionDay": {
      "type": "string",
      "format": "date"
    },
    "channelCode": {
      "enum": ["WEB", "MOBILE", "ASSISTED"]
    },
    "caseCount": {
      "type": "integer",
      "minimum": 0
    },
    "verifiedCount": {
      "type": "integer",
      "minimum": 0
    }
  }
}
```

**Important limitations:**

- `additionalProperties: false` only works if a validator enforces it.
- Schema does not verify that the tenant is one the actor is authorized to read.
- `format: date` may require enabling format assertion depending on validator and draft version.
- Schema does not automatically prevent small groups, inference, query differencing, or joining output with other data.
- JSON Schema does not automatically validate `verifiedCount <= caseCount`; an additional business validator is needed.
- Do not log rejected raw rows when schema validation fails; log an error code, dataset ref, and allowlisted field ref.
- Parquet/Arrow datasets require an equivalent contract for column mapping/types and file metadata, not just a JSON schema.
- Validate **content after queries/transforms**, not just the input schema.

## 21. Python/Pandas: Exact Field Projection and Output Testing

The example below uses synthetic data solely to illustrate the difference between **building an analytics dataset** and **keeping all raw data**.

```python
import pandas as pd

# Synthetic data solely for documentation, containing no real PII.
synthetic_events = pd.DataFrame([
    {
        "tenant_ref": "TENANT-DEMO-A",
        "case_ref": "CASE-DEMO-101",
        "completion_day": "2026-11-21",
        "channel_code": "WEB",
        "status": "VERIFIED",
        "email": "fake-one@example.test",
        "ocr_text": "SYNTHETIC_OCR_CANARY_A"
    },
    {
        "tenant_ref": "TENANT-DEMO-A",
        "case_ref": "CASE-DEMO-102",
        "completion_day": "2026-11-21",
        "channel_code": "WEB",
        "status": "FAILED",
        "email": "fake-two@example.test",
        "ocr_text": "SYNTHETIC_OCR_CANARY_B"
    }
])

AUTHORIZED_TENANT = "TENANT-DEMO-A"

# In production, project and filter at the source before
# pulling raw rows into an analyst's dataframe.
needed = synthetic_events.loc[
    synthetic_events["tenant_ref"] == AUTHORIZED_TENANT,
    ["tenant_ref", "completion_day", "channel_code", "status"]
].copy()

needed["is_verified"] = (
    needed["status"] == "VERIFIED"
).astype(int)

daily = (
    needed.groupby(
        ["tenant_ref", "completion_day", "channel_code"],
        as_index=False
    )
    .agg(
        case_count=("status", "size"),
        verified_count=("is_verified", "sum")
    )
)

assert "email" not in daily.columns
assert "ocr_text" not in daily.columns
assert "case_ref" not in daily.columns
assert (daily["verified_count"] <= daily["case_count"]).all()
```

### Key Points to Understand Correctly

1. The demo code builds `synthetic_events` with raw test fields **in memory**. That is safe here because the data is fake; in production, **project directly in the query/ingestion**, rather than copying raw rows into a notebook and dropping them afterward.
2. `AUTHORIZED_TENANT` in the example is just a fixture; production must resolve it from actor entitlements rather than trusting a client-supplied string.
3. `daily` is aggregated, yet can still have small groups. A disclosure review is required before sharing.
4. Do not log `synthetic_events.to_json()` or `daily` arbitrarily into logs/CI.
5. Pandas `.copy()` creates an in-memory copy; memory/disk caching and notebook outputs require lifecycle governance.
6. Code alone does not prove valid purpose or legal compliance.
7. Batch jobs should store approved columns and schema versions, rather than calling `df.drop(["email"])` after giving analysts all raw data.

### Test When the Source Adds a Field

If the source newly adds `face_embedding`, the output allowlist must still contain only the five approved fields. A pre-emission schema contract check must catch **any extra field**, including nested JSON.

## 22. SQL Views and Row/Column-Level Access

A **curated view** can act as a minimization boundary for analysts:

```sql
-- Illustrative SQL; verify syntax and RLS specifics per DB engine.
CREATE VIEW analytics_case_kpi_daily AS
SELECT
  tenant_id,
  CAST(completed_at AS DATE) AS completion_day,
  channel_code,
  COUNT(*) AS case_count,
  SUM(CASE WHEN status = 'VERIFIED' THEN 1 ELSE 0 END)
    AS verified_count
FROM case_verification_events
WHERE processing_activity_code = 'APPROVED_KPI'
GROUP BY
  tenant_id,
  CAST(completed_at AS DATE),
  channel_code;
```

**Warning:** This view is **insufficient for tenant isolation** if analysts can read all rows through the view. Required controls:

- RLS or gateway authorization enforced based on the authenticated caller.
- Do not grant direct `SELECT` on raw source tables to users who only need aggregates.
- Separate `read_summary` from `export_rows`, `train_model`, and `share_external`.
- Do not rely on application SQL views as the sole protection layer if DBAs/warehouse admins still hold raw permissions.
- Check outputs of BI connectors, notebook SQL credentials, and service accounts.
- Evaluate small groups and query differencing, even on views.

### Do Not Rely on Analyst-Entered Filters

`WHERE tenant_id = :tenant` is only safe when `:tenant` is resolved from an authenticated/authorized context and cannot be tampered with. A report allowing users to switch filters to another tenant still leaks, even if email was removed.

## 23. Feature Engineering: Derived Attributes Can Still Be PII

A feature store can contain:

- `orders_last_30d`, `risk_score`, `days_since_last_login`.
- `avg_spend`, `location_cluster`, `device_fingerprint`.
- `support_sentiment` or `financial_stress_prediction`.
- `embedding_vector` from text, images, or voice.
- `customer_segment` linked to an account ref.

These features can **infer private information**, becoming sensitive when linked to a person or used in decisions affecting individuals. "Computed data" does not equal "non-PII."

### Feature Inventory

| Field | Question |
| --- | --- |
| `feature_ref` | Which feature and version? |
| `source_refs` | Derived from which raw fields/systems? |
| `entity_key_ref` | How is the feature joined to a person/tenant? |
| `purpose_ref` | Used for which model/decision? |
| `classification_ref` | Label after inference? |
| `feature_computation_ref` | Logic/version and transform |
| `online_store_ref` | Is there a copy serving inference? |
| `offline_store_ref` | Is there a copy for training/batch? |
| `ttl/retention_policy_ref` | When does it expire? |
| `deletion_dependency_ref` | How is it handled when the source changes/deletes? |
| `access_model_ref` | Who may query/serve/export it? |

### Feature Reuse Risk

A feature originally built for fraud prevention may be reused for marketing without a purpose review. **A feature registry is not just technical metadata; it must bind processing purpose and allowed consumers.**

## 24. Online/Offline Feature Stores and Sync Lag

A feature store typically has:

- **Offline feature store:** historical data serving training/batch.
- **Online feature store:** latest values, low latency for inference.
- **Materialized views or caches:** access-optimized copies.
- **Feature logs/lineage:** reproduction and monitoring data.
- **Training snapshots:** point-in-time state captures.

Upon source correction/deletion:

1. Identify `entity_key` along with tenant scope and mappings.
2. Check purpose and retention obligations of each feature.
3. Invalidate/update online features by revision.
4. Recompute or purge eligible offline records.
5. Review materialized views, experiment datasets, and exports.
6. Handle old events/CDC replays so features are not reintroduced.
7. Track model artifacts that used the feature in training; **do not claim the model unlearned automatically**.
8. Record per-target verification and pending exceptions.

### Do Not Treat TTL as Immediate Deletion

A TTL on an online key-value store may cause a key to vanish after some time, yet **offline snapshots, backups, and cached predictions** have separate retention schedules. An `EXPIRED` event does not prove every copy was purged.

## 25. Training Datasets: PII Can Enter Many Artifacts

An ML training pipeline typically creates:

- Original training corpus.
- Tokenized/normalized data.
- Feature arrays/tensors.
- Train/validation/test splits.
- Batch caches, shuffle buffers, checkpoints.
- Hyperparameter/experiment logs.
- Evaluation sample predictions, errors, and explanations.
- Model weights, tokenizer/vocabulary metadata.
- Monitoring samples and drift datasets.
- Reproducibility artifacts and model registry packages.

These artifacts can carry PII **verbatim or in a linkable/inferable form**.

### What a Dataset Card Should State

| Item | Content |
| --- | --- |
| Name/version | Dataset ID, snapshot/version |
| Purpose | Model task and approved processing activity |
| Source | Source systems, collection context |
| PII categories | Direct/indirect/sensitive/derived |
| Unit of data | Row, event, subject, device, household |
| Population | Cohort/tenants/time window |
| Transformations | Projection, pseudonymization, filtering |
| Exclusions | Disallowed fields/subjects |
| Access | Who can train/view/export |
| Recipients | Training platform, labeling/model providers |
| Retention | Raw/processed/checkpoints/outputs |
| Withdrawal/correction | Propagation and limits on model changes |
| Risks | Linkage, memorization, inference, subgroup |
| Evaluation | Privacy tests/QA results and limitations |
| Owner/review | Reviewers, policy version, approval |
| Evidence | Contract tests, lineage, verification refs |

**A dataset card does not replace access permissions or prove data is safe**; it gives review and operations an explicit basis.

## 26. Train/Validation/Test Splits and Leakage Risk

Besides causing overly optimistic ML metrics, improper splitting can cause **the same individual's data** to appear across multiple partitions or environments.

### Issues

- The same subject has multiple rows across train and test.
- Events from different days are split randomly, causing temporal leakage.
- Synthetic variants of an original record appear in both train and eval.
- Validation examples are stored in error reports with raw text.
- Test data is sent to multiple vendors or annotation platforms.
- Holdout sets outlive their original retention period.
- Notebooks display top errors with real names.
- Cross-tenant splits omit authorization checks.
- Data augmentation preserves raw PII nearly verbatim.

### Practices

- Define the split unit by **subject/group**, not by row by default.
- For temporal forecasting tasks, use temporal splits where metric semantics require.
- Check duplicates/near-duplicates within a safe scope.
- Do not send full raw examples to broad-access evaluation dashboards.
- Separate data-science access from production inference access.
- Register each train/val/test snapshot as an asset with purpose and retention.
- When sources change, evaluate splits and cached evaluation artifacts as well.

Fixture example:

```text
Subject A: events A1, A2, A3
Subject B: events B1, B2
Subject C: events C1, C2

If evaluating generalization across people:
train  = {A, B}
test   = {C}
do not let A3 leak into test if A1/A2 are in train.
```

Splitting by subject may still be insufficient if shared households, devices, or graph neighborhoods create linkage; choose the unit based on threat model and ML objective.

## 27. Labels and Annotations Can Also Be Sensitive Data

ML datasets often contain human- or model-supplied labels:

- "Churn likelihood," "fraud risk," "health status," "mood."
- Classification results for resumes, voice, or images.
- Violation flags or quality reviews.
- Annotator IDs, reviewer comments, disagreement notes.

**Labels are derived data** capable of revealing individual attributes and becoming sensitive when tied to accounts/cases. Free-text annotation comments may contain names, contacts, or source records.

### Checklist

1. Classify both labels and annotation text.
2. Define purpose/justification for labels.
3. Do not bring raw identity into the annotation UI when the task only needs minimal content snippets.
4. For external labelers, apply recipient contracts, field allowlists, and retention.
5. Separate labeler identity from end-user records when unneeded.
6. Treat quality/evaluation exports as new copies.
7. When a label is corrected, propagate to training/eval datasets and relevant outputs.
8. Evaluate data subject access/deletion rights under applicable policies; do not exempt labels as "model property" from governance.

## 28. AI Providers, Transfer Boundaries, and Contracts

When a dataset goes to an external model/embedding/annotation provider, inventory:

- Provider and subprocessor refs, region, endpoint, purpose.
- Request fields and maximum payload.
- Retention/processing terms, logging, support access.
- Contractual terms on whether the provider uses data for training.
- Encryption, access controls, audit.
- Handling of raw prompts, attachments, embeddings, and outputs.
- Deletion/return workflow and backup exceptions.
- Egress approval, vendor migration, and termination.
- Automatic tracing/logging behavior in apps, SDKs, or providers.
- Limitations when recipient copies cannot be independently verified.

### "Model API Does Not Train on Requests" Is Not Enough

Even if a provider commits or configures requests not to be used for model training, distinguish this from **request logging, abuse monitoring, support access, temporary storage, backups, and subprocessor handling** under actual terms. Never infer from a product name or toggle switch that all data is deleted immediately.

**Do not send a raw dataset merely because an AI tool can process it.** Try projections, anonymized aggregates, or synthetic samples, or choose internal options when suited to purpose and risk.

## 29. RAG, OCR, and Unstructured Text

A pipeline might look like:

```text
Document image
  -> OCR text
  -> normalized text
  -> chunks
  -> embeddings
  -> vector index + metadata
  -> retrieved passages
  -> prompt/tool result
  -> generated answer / citation / cache
```

PII can exist in **raw text, chunks, metadata, filenames, citation URLs, retrieved passages, prompts, generated answers, and logs**.

### Step-by-Step Controls

| Step | Control |
| --- | --- |
| OCR | Process only authorized documents; do not log raw text/images |
| Parsing | Identify PII spans and source refs; do not assume parsers are infallible |
| Chunking | Select content needed for indexing per purpose; avoid unnecessary chunks |
| Embedding | Treat vectors/metadata as linkable assets with risk |
| Vector store | Enforce tenant/source version/ACL on every chunk/document |
| Retrieval | Check authorization before placing chunks into prompts |
| Prompt assembly | Minimize passages; omit out-of-task PII |
| Model output | Apply output filtering, restrictions, and appropriate PII leakage checks |
| Tracing | Do not capture raw prompts/chunks/tool results by default |
| Deletion | Invalidate source -> chunk -> vector -> cache/citation with verification |

### "Deleting a Document From the Index" Requires Multi-Path Checks

- Do vectors still exist even after the chunk is removed from the search API?
- Do cached retrieval results still return stale text?
- Can RAG citations still open raw files via old signed URLs?
- Do vector index backups hold earlier versions?
- Was the data copied into notebooks or training datasets?
- Can a delayed indexing job reinsert after a tombstone?
- Do metadata titles/filenames still contain names/emails?
- Does the provider hold copies of inputs/outputs?

A single query returning no hits **does not prove every copy was deleted**.

## 30. Embeddings: Not Inherently Anonymous

Embeddings are vector representations learned from input data. Many applications use embeddings without storing original text in the vector payload, yet:

- Vectors can be linked back to documents/subjects via mappings.
- Metadata inside the vector DB may contain plaintext PII.
- A retrieval system may keep raw text chunks in another store.
- Embeddings can leak information under specific threat models.
- Approximate nearest-neighbor search aids linking content and relationships.
- Those same vectors may appear in logs, exports, and backups.
- Vector indexes carry version/chunk history and retention differing from the source.

**One cannot assert "embedding = anonymized data."** Classify by lineage, linkability, presence of metadata, access, and practical re-identification possibilities.

### When Deleting a Source

Locate and process source -> chunk -> embedding -> index/caches by `source_ref` and version. Record pending states. If a model trained on the data, that belongs separately to training/unlearning governance.

## 31. Model Memorization, Inversion, and Membership Inference

AI-specific risks:

- **Memorization:** a model reproduces rare strings or examples from training.
- **Membership inference:** an attacker guesses whether a record/subject was in the training set.
- **Model inversion/attribute inference:** attempting to recover sensitive attributes or features from outputs/models.
- **Extraction/model leakage:** repeated querying to extract information about the model or training data.
- **RAG leakage:** the model receives unauthorized chunks so outputs include raw PII.
- **Prompt injection:** untrusted documents instruct the model to disclose retrieved out-of-task data or invoke unauthorized tools.
- **Overfitting:** fitting rare cases too closely, increasing disclosure risk.

### Corresponding Mitigations

- Reduce PII in the training set; remove out-of-purpose assets prior to training.
- Govern access/query rates, output policies, and inference permissions.
- Evaluate memorization/membership risks using well-designed privacy tests.
- Use regularization or DP training when appropriate and reviewed.
- For RAG, **enforce authorization at the retrieval/tool gateway**, not solely via prompts saying "do not disclose."
- Use source lineage, tenant filters, output validation, and cross-tenant adversarial tests.
- Separate user-provided instructions inside documents from system instruction authority.
- Restrict logging and prompt traces across models and SDKs.
- Track model/data versions and incident triggers.

No single technique eliminates all leakage; defense must align with **the specific threat model and data paths**.

## 32. Inference Outputs Can Be New Personal Data

Even when model inputs are reduced numeric values, outputs such as:

- `risk_score_by_customer`
- `predicted_income_band`
- `medical_risk_category`
- `fraud_probability`
- `next_purchase_intent`
- `customer_profile_embedding`

can relate to, affect, or disclose attributes of an individual. They require appropriate **purpose, classification, permissions, retention, and correction/dispute workflows**. Never default outputs to "non-PII" merely because they did not exist in the source.

### When Outputs Are Used for Decisions

Consider explainability, accuracy, fairness, auditing, purpose alignment, and user accountability. These concerns do not replace this topic's scope, yet remind us that **data minimization does not happen only before the model**: outputs are also derived datasets requiring governance.

## 33. Modeling Access: Read, Train, Infer, Export, Share

A `SELECT` privilege in a warehouse differs from permission to train or export:

| Action | Primary risk | Control |
| --- | --- | --- |
| `read_aggregate` | Inference via small groups | Disclosure checks, query controls |
| `read_raw_rows` | Direct PII viewing | Need-to-know, row/column filtering |
| `join_datasets` | Re-identification and purpose combining | Join contract, recipient review |
| `train_model` | Embedding copies into long-lived models/artifacts | Dataset approval, provenance, evaluation |
| `run_inference` | Predicting on individuals, returning outputs | Subject/action authz and output policy |
| `create_embedding` | Creating linkable derived representations | Index/retention/source lineage |
| `export_csv` | Leaving query-time controls | Separate entitlement, TTL/recipient |
| `share_vendor` | New processor/location | Contract, region, transfer purpose |
| `publish_dashboard` | Leaking aggregates or filters | Small-group protection and audience |
| `restore_snapshot` | Resurrecting deleted data | Quarantine, deletion ledger |
| `delete_dataset` | Losing needed data or leaving stray copies | Policy/hold/manifest + verification |

### What Does an Access Decision Need?

- Authenticated actor/workload identity.
- Tenant/project/resource scope.
- Approved purpose and processing activity.
- Dataset classification and version.
- Field categories and row/subject scope.
- Recipient/destination/region and device/egress context where meaningful.
- Action `read/train/infer/export/share/delete`.
- Approved time window and conditions.
- Hold/retention/deletion state.
- Audit decision and source policy version.

**RBAC is necessary but sometimes insufficient:** being a "data scientist" does not mean permission to read all PII across all tenants. Combine ABAC/ReBAC or scoped entitlements based on task, project, and dataset.

## 34. Do Not Equate Warehouse RLS With Post-Export Permissions

A dashboard with row-level security may behave properly during live queries, yet:

- An analyst exports a CSV and emails it.
- A notebook saves Parquet files to a separate object bucket.
- A BI tool snapshots scheduled extracts.
- Query result caches sit in a workspace without matching ACLs.
- A dataset is copied to a training provider.
- Screenshots/citations contain small groups.
- A model artifact or feature store uses an exported version.

**Source permissions do not automatically travel with the data.** Recipients/copies need data contracts, classification propagation, export tracking, TTLs, and copy revocation/reconciliation when purpose ends.

### Risk-Reduction Mechanisms

- Restrict raw exports to a separate entitlement.
- Keep dashboards aggregated with disclosure checks.
- Use approved managed workspaces rather than ad-hoc file downloads.
- Protect storage and encryption; enforce expiring links.
- Record lineage/recipients and per-copy retention.
- DLP/egress controls help, though cannot fully block already-screenshotted or offline copies.
- Review the necessity of external ML platforms or annotation tools.

## 35. Notebooks, Experiment Trackers, and Data-Science Artifacts

PII can slip into:

- Notebook cell outputs from `df.head()`/`display(df)`.
- Auto-saved notebook HTML or IPYNB files.
- Matplotlib/plot hover tooltips holding raw IDs.
- Local caches, temporary files, scratch buckets.
- Pickle/joblib/checkpoint artifacts.
- Error plots containing sample text.
- ML experiment trackers: params, examples, predictions, attachments.
- CI logs, build/test artifacts, model registry descriptions.
- Shared drives, chat threads, PR screenshots.
- Profilers and crash memory dumps.
- Backups/restores of notebook workspaces.

### Controls

1. Use masked/synthetic previews for development.
2. Never pass raw dataframes into experiment loggers.
3. Log only metrics/aggregates and approved sample refs.
4. Set TTLs/cleanup for notebook outputs and scratch data.
5. Forbid auto-uploading raw artifacts to unapproved SaaS.
6. Partition projects/tenants and identities; enforce least privilege.
7. Check secrets, filenames/paths, and stdout on failure.
8. After training, inventory artifacts and log copies.
9. On training/eval failure, log `reasonCode` instead of raw samples.
10. Periodically audit notebook workspaces when purpose or retention changes.

## 36. Versioning and Provenance for Handling Correction/Deletion

A dataset derived from multiple sources needs versioned lineage:

```yaml
dataset_lineage:
  dataset_ref: TRAINING-CASE-RISK-DEMO
  dataset_version: 5
  processing_activity_ref: ACT-APPROVED-RISK-ANALYSIS
  classification_ref: RESTRICTED-DERIVED

  inputs:
    - source_ref: CASE-EVENTS
      schema_version: 3
      source_watermark_ref: WATERMARK-CASE-EVENTS-DEMO
    - source_ref: SUPPORT-TICKETS
      schema_version: 2
      source_watermark_ref: WATERMARK-SUPPORT-TICKETS-DEMO

  transforms:
    pipeline_ref: CASE-FEATURE-BUILD-V4
    projection_ref: CASE-RISK-FIELDS-V2
    join_review_ref: JOIN-REVIEW-DEMO
    split_policy_ref: SUBJECT-LEVEL-SPLIT-V1

  outputs:
    - asset_ref: OFFLINE-FEATURES-V5
    - asset_ref: TRAINING-SPLIT-V5
    - asset_ref: EVALUATION-SPLIT-V5
    - asset_ref: MODEL-EXPERIMENT-DEMO

  lifecycle:
    retention_policy_ref: RISK-DATASET-RETENTION
    source_deletion_reconciliation_ref: DELETION-LEDGER
    correction_propagation_required: true
    processor_approval_ref: PROVIDER-REVIEW-DEMO
```

All refs are **illustrative**, not pre-approved values. Source watermarks help track versions and lag, yet **do not prove all PII was removed**. Input and output artifacts require separate ACLs and retention; lineage metadata can itself link to individuals.

### Deltas, Incremental Transforms, and Replays

If a pipeline computes features from CDC, an old late-arriving event can overwrite newer state or recreate a deleted subject. Implement **revision/tombstone awareness, idempotent transformations, replay guards**, and post-restore reconciliation.

## 37. When a Subject or Source Requests Correction, Restriction, or Deletion

One action at the source can create multiple technical obligations:

- **Correction:** source field changed; are analytics/feature snapshots now stale/wrong?
- **Reclassification:** data is now higher-sensitivity; who still holds read access to prior versions?
- **Purpose end:** does the dataset still have a reason to exist or continue processing?
- **Retention due:** which assets/copies must be purged?
- **Access revoked:** have cached extracts, sharing links, and provider grants been restricted?
- **Verified deletion:** which exact primary/derived scopes were deleted?
- **Hold/exception:** which portion must be kept restricted under specific obligations?

### Impact by Target

| Target | Questions when source is deleted or changed |
| --- | --- |
| Raw/landing zone | Which copies can be purged, and which fall under holds? |
| Curated warehouse | Were rows/fields processed, or do aggregates need re-review? |
| BI dashboard/cache | Can stale data still be queried or downloaded? |
| Parquet/CSV exports | Which recipients hold copies with separate retention? |
| Online feature store | Was the entity key/revision invalidated or updated? |
| Offline feature store | Do historical snapshots retain raw or linkable derived data? |
| Training/eval splits | Which dataset versions still contain the row/subject? |
| Experiment tracker | Do sample predictions/attachments contain raw data? |
| RAG/vector store | Were source chunks/embeddings/caches handled? |
| Model checkpoint/weights | Is there a verified mechanism to address training influence? |
| Logs/telemetry | Were prompts or raw rows recorded? |
| Processor/subprocessor | Was a processing request sent and acknowledged for full scope? |
| Backup/archive | Are historical copies awaiting expiry/hold and restore gate? |

**Deleting one warehouse row does not automatically resolve the remaining targets.** Conversely, not every aggregate or model output must be deleted identically to raw sources; assess **purpose, data form, obligations, and practical linkability**.

## 38. Deletion Orchestration for Derived Datasets

Never write a `deleteCustomerFromAnalytics()` function that returns `true` while multiple stores and processors are still handling things asynchronously.

```mermaid
flowchart TD
  REQ["Verified request / retention trigger"] --> EVAL["Purpose + policy + identity + hold review"]
  EVAL --> PLAN["Versioned deletion manifest / lineage"]
  PLAN --> GATE["Block unauthorized read/export/retrain"]
  GATE --> WH["Raw/warehouse/lake"]
  GATE --> FEAT["Feature stores / model datasets"]
  GATE --> RAG["OCR/RAG/vector indexes"]
  GATE --> EXP["Exports / processors / recipients"]
  GATE --> BAK["Backups / restore ledger"]
  WH --> VER["Per-target verification"]
  FEAT --> VER
  RAG --> VER
  EXP --> VER
  BAK --> VER
  VER --> DEC{"Meets scope closure criteria?"}
  DEC -- "No" --> PEND["Pending/retry/exception + owner"]
  PEND --> VER
  DEC -- "Yes" --> CLOSE["Closed with verified scope"]
```

### Essential Components

1. Verify **caller, subject, and tenant**; never delete by client-submitted email ID alone.
2. Check purpose, retention, legal holds, shared records, and retention obligations.
3. Record a **manifest** of source/derived copies before erasing metadata needed for discovery.
4. Restrict reads/egress appropriately while processing is underway.
5. Use source revisions or tombstones to block replay/reinsertion.
6. Fan out to warehouse, feature store, vector DB, exports/processors, and caches.
7. Track per-target state, idempotency/retry/backoff, and safe errors.
8. For training artifacts/model weights, record **handling capabilities and limits**.
9. Check backup lifecycle and reconcile after restores.
10. Conclude with a scoped report and evidence, not an ambiguous boolean.

### Illustrative State Taxonomy

```text
REQUESTED
 -> VALIDATING
 -> ELIGIBLE / HOLD_REVIEW / NOT_ELIGIBLE
 -> ACCESS_RESTRICTED
 -> SOURCE_AND_DERIVED_CLEANUP
 -> PROCESSOR_RECONCILIATION
 -> VERIFYING
 -> CLOSED_WITH_SCOPE / RETRY_REQUIRED / EXCEPTION
```

A `PROCESSOR_ACK_PENDING` or `BACKUP_CONTROLLED_PENDING_EXPIRY` target must never be hidden behind `deleted=true` on a dashboard.

## 39. Model Training and Limits of "Machine Unlearning"

If PII was used to train a model, deleting the training dataset from disk **does not prove the model weights completely forgot that information**. Addressing the influence of one or more training examples is a separate challenge:

- Do the model architecture and training algorithm support unlearning?
- Can the model be retrained from a dataset with the relevant source excluded?
- Are checkpoints/model versions deployed in production, staging, or at vendors?
- Is there evaluation evidence quantifying reduction in influence/memorization?
- Can an old checkpoint containing pre-removal influence be restored?
- Do output caches or retrieved contexts hold raw data independently of the model?
- What retention governs model serving endpoints and query logs?
- Are there specific obligations or principles regarding the trained model requiring separate decision?

### Clearly Distinguish Claims

| Action | Supportable claim with evidence | Unsupported overclaim |
| --- | --- | --- |
| Delete source row | Source row processed per scope | Model retains zero influence |
| Delete training dataset file | File/versions handled per target | Checkpoints and vendor copies vanished |
| Delete RAG chunk | Chunk/index target processed | Model weights changed |
| Retrain on new data | New model version uses approved dataset version | All old information completely gone |
| Unlearning algorithm | A mitigation procedure was executed/evaluated | Absolute guarantee beyond threat model/tests |
| Revoke inference access | Endpoint blocks actor calls | Previously downloaded predictions recalled |

Never portray a single algorithm or test as guaranteed proof that "PII was removed from all models." Record **model version, dataset version, method, evidence, limitations, processor state**, and competent review.

## 40. Retention Across Raw, Curated, Feature, Model, and Notebook Assets

Each copy is an asset with its own purpose and retention:

| Asset | Trigger/conditions to define | Easily forgotten copies |
| --- | --- | --- |
| Raw landing | Time needed for validation/reprocessing | Dead-letter queues, staging objects, local spools |
| Curated table | Dataset purpose and approved duration | Warehouse snapshots, materialized views |
| Aggregate KPI | Dashboard purpose and disclosure risk | CSV exports, cached screenshots |
| Online feature store | Inference need and feature TTL | Replicas, caches, backups |
| Offline feature store | Retraining/eval purpose | Historical partitions, artifact stores |
| Training dataset | Model version, approved retention | Checkpoints, notebook outputs |
| Evaluation dataset | Quality testing and permitted subjects | Error reports, sample predictions |
| Model artifact | Model lifecycle, deployment/rollback | Registry replicas, backups |
| Vector DB | Document source/purpose, version | Chunk stores, indexes, caches |
| Prompt/response traces | Diagnostic/monitoring needs | SDK vendors, APMs, alerts |
| Notebook scratch | Temporary analysis | Autosaves, local files, CI artifacts |
| Synthetic dataset | Test purpose and generation provenance | Generated model artifacts |

### Do Not Choose Retention Solely for "Model Reproducibility"

Reproducibility is an important engineering goal in many systems, yet **does not automatically justify retaining raw PII indefinitely**. Consider:

- Manifests and transformation code/versions.
- Minimal aggregate/provenance metadata.
- Synthetic benchmarks.
- Restricted escrow where justified.
- Model/version documentation without raw samples.
- Re-running from permitted sources at review time.

If a model requires keeping a bounded PII copy, document clear purpose, owner, permissions, retention, and evidence—not a vague generic explanation.

## 41. Backups, Restores, and Resurrecting Deleted PII

A backup of a data lake or training platform can contain rows deleted from production after the snapshot timestamp. Upon restore:

1. Restore into an **isolated area** without exposing SQL/BI/model serving broadly.
2. Load the authoritative deletion ledger and current policy.
3. Reapply deletions, reclassifications, and access revocations per source revision.
4. Invalidate/rebuild feature stores, materialized views, and search/RAG indexes.
5. Check dataset versions and training artifacts before permitting retraining.
6. Confirm separate status of external exports and vendor copies.
7. Verify token/credential rotations and tenant boundaries.
8. Record per-target verification, exceptions, and approver.
9. Open serving/egress only after passing the approved restore gate.
10. Monitor for stale CDC/replays after restart.

### Never "Restore Now, Delete Later"

If services start serving stale rows, raw PII can be downloaded, cached, injected into prompts, or written to logs before cleanup runs. **Reconciliation must happen before serving**, not merely as a post-startup cron job.

### Immutable Backups

If a backup does not support selective deletion while under a retention lock, mark `CONTROLLED_PENDING_EXPIRY` and protect access and restore paths. Do not claim all copies are deleted while immutable backups still hold raw data. Evaluate concrete obligations and scope rather than applying one rigid timeframe to all backup types.

## 42. Audit Evidence for Datasets Containing PII

Auditing aims to answer "which decision, under which policy, was executed and verified on which targets?"—**not to retain yet another copy of raw PII**.

### Illustrative Metadata Event

```json
{
  "eventType": "dataset_export_authorization",
  "evidenceRef": "EVID-ANALYTICS-104",
  "datasetRef": "DS-CASE-KPI-DAILY",
  "datasetVersion": 4,
  "tenantScopeRef": "TENANT-DEMO-A",
  "actorRef": "ACTOR-DEMO-08",
  "processingActivityRef": "ACT-CASE-OPERATIONS-KPI",
  "action": "export_aggregate",
  "recipientRef": "APPROVED-INTERNAL-BI",
  "fieldSetRef": "CASE-KPI-DAILY-V1",
  "policyRef": "ANALYTICS-CASE-KPI-V1",
  "decision": "ALLOW",
  "executionState": "NOT_STARTED",
  "verificationState": "NOT_ASSESSED"
}
```

**`ALLOW` does not prove a file was exported, much less that the file contents match `fieldSet`.** Execution/verification evidence is required where needed at egress boundaries and recipients.

### Evidence Components

- Policy/owner/reviewer/version/effective time.
- Source/derived lineage and schema version.
- Actor/tenant/purpose/field set/action.
- Destination/recipient/version and transfer scope.
- Execution result, safe output sizes/counts, target ack.
- Retention/hold/deletion decision and current state.
- Test/canary/verification refs and limitations.

Opaque refs can still be linkable; registries still need separate permissions, classification, and retention. Never log raw emails, OCR, tokens, model prompts, or full dataset rows just to "prove masking happened."

## 43. Privacy Review Before Publishing a Dashboard or Dataset

When a report leaves a restricted environment:

- Does the dataset achieve purpose-bound aggregation?
- Do any row-level identifiers or hidden dimensions remain?
- Can users drill down to small groups?
- Can totals and subgroup breakdowns be cross-subtracted to reveal an individual?
- Does the dataset account for refresh/temporal differencing?
- Could one subject appear in multiple rows, skewing thresholds?
- Does the recipient have access to join with other datasets?
- Do exports/CSV/Excel contain metadata, hidden sheets, or raw source data?
- Do APIs and downloadable artifacts enforce matching permissions?
- Can dashboard screenshots/alerts be shared externally?
- How do retention, withdrawal, and corrections handle cached reports?

### A Better Decision

For the KPI "verification rate by channel," choose a **daily report with group thresholds** and disable self-service querying across arbitrary filter combinations. For authorized research, use a **managed secure analytics workspace** instead of raw exports. Every option needs an owner, risk assessment, and evidence.

## 44. Data Leakage Through Model Monitoring and Evaluation

An inference pipeline may record:

- Full input requests, retrieved chunks, and prompts.
- Predictions linked to customer IDs.
- User feedback/free text.
- "Top mispredicted examples" carrying raw samples.
- Evaluation datasets sent to model-as-a-judge providers.
- Error traces containing tool responses.
- Metric labels sliced by individual user or tiny segments.
- Model explanations reflecting sensitive attributes.

### Controls

1. Choose **aggregate metrics, reason codes, and cohort counts** instead of raw data.
2. Do not log payloads or model inputs by default, including on error paths.
3. Conduct anonymization/privacy reviews before letting analysts inspect samples.
4. If samples are genuinely required for investigation, use a restricted case workflow with TTL and audit.
5. Never send raw eval data to external model-as-a-judge providers without scope/contract.
6. Never log prompts in APM when OCR/PII may appear.
7. Separate drift/statistical metrics from subject-level records.
8. Check small groups and fairness metrics prior to publication.
9. When sources are deleted, reconcile monitoring samples, traces, and alerts.
10. Maintain detector/canary tests across SDK and collector versions.

A dashboard "storing only probabilities" can still leak if probabilities are attached to `customer_ref` for each person.

## 45. Incident Response When Out-of-Scope PII Is Discovered

Example incidents:

- Training Parquet contains an unapproved `identity_number` column.
- A notebook accidentally exports raw support notes.
- A feature store exposes tenant B's table to tenant A.
- RAG returns another person's documents.
- A model evaluation dashboard displays raw prompts.
- A vendor receives files outside contract.
- A public dashboard displays a single-person group.
- A deleted dataset resurrects after a restore.

### Response Workflow

1. Confirm data type, source, classification, purpose, and scope.
2. Identify **copies, recipients, time windows, schema versions, and affected subject counts** using appropriate permissions.
3. Restrict reads, exports, inference/egress, and jobs continuing to consume the erroneous copy.
4. Never copy raw rows into general tickets or investigation logs.
5. For exposed credentials, coordinate revocation/rotation with owners.
6. Preserve minimal evidence and comply with legal holds/incident obligations where applicable.
7. Remediate primary/derived caches, features, indexes, notebooks, and training/eval artifacts.
8. Notify processors; reconcile ACKs, backups, and subprocessors.
9. Decide handling for model versions and unlearning limits without promising "already forgotten."
10. Check backup/restore and replay paths.
11. Assess notification duties under applicable laws/contracts with competent authorities.
12. Run synthetic regression tests and tighten data contracts/access.
13. Report outcomes per target: `VERIFIED`/`PENDING`/`UNKNOWN`/`EXCEPTION`.

### Do Not Blindly Erase All Evidence

Incident audits may need retention within strict scope; this does not authorize copying raw datasets into a SIEM forever. Use case references, evidence IDs, and restricted artifacts only where truly required.

## 46. Test Matrix for Dataset PII From Source to Model

Use **synthetic data** or properly authorized test datasets; never test with real user records or live credentials.

| Scenario | Expected outcome |
| --- | --- |
| Dataset lacks direct IDs yet has rare quasi-identifiers | Proper privacy review/labeling; do not default to anonymous |
| Source schema adds `identity_number` | Curated allowlist does not pull the new column |
| CSV input has nested PII inside a JSON field | Detector/contract review catches it; no pass-through |
| KPI needs only counts | Do not ingest images/OCR/email |
| Analyst from tenant A queries tenant B | Deny without revealing existence |
| Analyst with `read_aggregate` calls `export_raw` | Deny |
| Warehouse row-level permissions | Remain enforced across BI connector/gateway |
| Unauthorized join across datasets | Blocked by join contract/permissions |
| Small cell contains one subject | Disclosure check/threshold review triggered |
| Two dashboard outputs can be subtracted to infer an individual | Differencing review/test catches it |
| Plain SHA-256 hashed email | Not treated as anonymous |
| Broad analyst access to tokenization vault | Denied/audited |
| HMAC token shared across multiple tenants | Linkage and key scope reviewed |
| `synthetic` dataset contains near-exact copies of training records | Memorization/re-identification test fails |
| Train/test split shares rows from same subject | Split validation flags leakage |
| Labels contain sensitive attributes | Classification/purpose reviewed |
| Feature store builds inferred sensitive score | Corresponding labels, rights, and retention applied |
| Online feature expired while offline still exists | Target reported pending, not all erased |
| Notebook `df.head()` shows real email | Preview policy/CI checks fail |
| Experiment tracker auto-uploads examples | Contract/export check fails |
| RAG chunk outside caller's tenant | Retrieval authz blocks prior to prompt assembly |
| Vector metadata contains names/filenames | Classification/schema check flags it |
| Delayed CDC reinserts deleted document | Tombstone/revision gate blocks it |
| Prompt trace stores OCR text | Logging/processor review fails |
| Unapproved external AI provider | Raw data never sent |
| Provider marks deletion request `received` | Not assumed completed |
| Training Parquet deleted while checkpoint remains | State partial; model impact review triggered |
| Model output attached to subject for scoring | Classification/access reviewed |
| Membership inference test flags risk | Model/threat model reviewed; not ignored |
| DP mechanism omits clipping/budget accounting | Differential privacy guarantee not claimed |
| Backup restored from older version | Quarantined + ledger reapplied before serving |
| Downloaded export remains after source revoked | Recipient copy reconciliation triggered |
| Audit event contains deleted raw text | Test fails |
| Exception handler dumps rejected rows | Fails no-raw logging controls |
| Dataset retention expires under active hold | Restricted/hold-review; evidence not deleted |
| Source correction fails to propagate to derived data | Freshness/reconciliation test fails |
| Public dashboard built from restricted dataset | Output review/approval required |
| Synthetic canary absent in SIEM | Conclude only within tested scope, never absolute |

### Test Groups

1. **Schema/field:** allowlists, nested fields, free text, new columns.
2. **Row/tenant/access:** authenticated scope, export/train/infer rights.
3. **Linkage/privacy:** quasi-IDs, joins, small cells, temporal differencing.
4. **ML integrity/privacy:** subject splits, duplicates, memorization, model outputs.
5. **RAG/AI:** retrieval authorization, prompts/traces, processors, vector lineage.
6. **Lifecycle:** correction, retention, deletion, backup restore, stale replay.
7. **Evidence:** policy versions, per-target verification, report semantics.

## 47. Synthetic Canary and End-to-End Assertions

A safe fixture:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-01",
  "caseRef": "CASE-TEST-104",
  "email": "synthetic-analytics-user@example.test",
  "documentText": "SYNTHETIC_DATASET_CANARY_8R3",
  "fakeToken": "FAKE_TOKEN_CANARY_8R3",
  "verificationStatus": "VERIFIED",
  "durationMs": 820,
  "classification": "RESTRICTED_TEST"
}
```

### Sample Assertions

```text
GIVEN a business question requiring daily KPIs
WHEN the curated dataset is built
THEN only completionDay, channelCode, counts, and approved tenant scope appear
 AND email/documentText/fakeToken are absent from the output
 AND raw test fields are not copied into the standard landing zone

GIVEN the source adds field identityNumber after pipeline deployment
WHEN schema drift occurs
THEN the contract rejects/quarantines metadata-only or omits the field
 AND never automatically emits the new field into training snapshots

GIVEN an analyst in tenant A attempts to join with a tenant B record
WHEN query/export/train is executed
THEN resource/tenant authorization returns DENY
 AND existence of record B is not disclosed

GIVEN RAG deleted source DOC-TEST-104 at revision=6
WHEN a delayed index update at revision=5 is replayed
THEN the consumer does not recreate old chunks or embeddings

GIVEN model training data was deleted from the store
WHEN evaluating deletion status
THEN the dataset target holds separate evidence
 AND model-weight/unlearning state does not automatically mark VERIFIED

GIVEN a pre-deletion backup snapshot is restored
WHEN opening serving for BI/feature/RAG
THEN the current deletion ledger and ACLs are reconciled
 AND no raw canaries from the prior version are exposed
```

### Testing Limitations

Finding no canaries in inspected sinks **does not prove unobserved paths are free of PII**, and synthetic canaries do not replace reviews of law, purpose, model memorization, or processor obligations. Record **test run ID, versions, timestamps, checker permissions, sink coverage, and limitations**.

## 48. Monitoring, Metrics, and Control Quality

| Metric | Question |
| --- | --- |
| `dataset_inventory_coverage` | How many datasets have owner/source/purpose/retention? |
| `field_classification_coverage` | How many columns/features are labeled? |
| `unknown_schema_fields` | Did pipelines receive unreviewed fields? |
| `unapproved_pii_columns_detected` | Which raw columns appeared in forbidden sinks? |
| `cross_tenant_access_denials` | Are there out-of-scope read/join/export attempts? |
| `raw_export_approval_coverage` | Do exports have recipient/purpose reviews? |
| `small_cell_disclosure_findings` | Do outputs contain easily inferable cohorts? |
| `join_contract_violations` | Joins outside purpose/scope? |
| `training_dataset_lineage_gaps` | Training snapshots missing clear source/version? |
| `feature_store_stale_deletions` | Online/offline stores retaining data after deletion events? |
| `rag_acl_failures` | Unauthorized chunk retrievals? |
| `pii_in_prompt_trace_findings` | AI instrumentation logging raw data? |
| `synthetic_canary_findings` | Which sinks detected raw fixtures? |
| `processor_ack_pending` | Vendors still unconfirmed? |
| `retention_overdue_assets` | Datasets/artifacts past due without exceptions? |
| `backup_restore_reintroduced_assets` | Restores resurrecting deleted data? |
| `model_privacy_test_failures` | Memorization/inference risks needing review? |
| `dataset_version_drift` | Training/serving using unapproved versions? |
| `evidence_gap_backlog` | Which targets lack verification? |
| `experiment_artifact_cleanup_lag` | Notebook/evaluation copies living past TTL? |

### Do Not Blindly Optimize Counts

A PII detector firing many alerts does not prove good protection if apps keep copying raw data into the lake. Few alerts do not prove safety if the detector skips notebooks, model APIs, backups, and vendors. Measure **coverage, test precision/recall, raw reduction at source, unresolved states, and business utility**.

## 49. Roles and Responsibilities

| Role | Responsibility |
| --- | --- |
| **Data owner** | Approves purpose, classification, retention, dataset scope |
| **Data steward** | Field catalog, lineage, quality, governance metadata |
| **Data engineer** | Ingestion projection, ETL contracts, target cleanup |
| **Analytics engineer** | Aggregate views, BI output privacy, access controls |
| **ML engineer** | Training/eval/model artifacts, features, and versions |
| **AI/RAG engineer** | Retrieval authz, chunk/vector lineage, prompt/output limits |
| **Security/IAM** | Tenant/field permissions, egress/credential protection |
| **Privacy/legal** | Processing/rights/holds/processor obligations by context |
| **SRE/platform** | Storage, jobs, logs, backup restores, monitoring |
| **Processor owner** | Vendor contracts, acknowledgments, and copies |
| **Auditor/reviewer** | Scoped evidence and report honesty |

### A Schema Change Can Be a Policy Change

A PR adding `source_json_payload` to a curated dataset can break field minimization even while the pipeline runs and unit tests stay "green." Schema/output contract reviews must therefore involve data owners, not just code reviewers.

## 50. Implementation Roadmap for Dataset PII Controls

### Phase A — Discovery and Mapping

1. Inventory data lakes, warehouses, feature stores, model registries, RAG stores, and reports.
2. Identify direct/indirect identifiers, free text, secrets, and derived labels.
3. Attach source/recipient/tenant/classification/purpose/owner/retention.
4. Identify datasets used for analytics, training, eval, inference, and export.
5. List copies in notebooks, CI, processors, logs, and backups.

### Phase B — Data Reduction and Access Control

6. Design purpose-specific curated datasets.
7. Remove unnecessary fields, rows, and time granularity **before copying**.
8. Enforce schema allowlists, contract tests, and fail-closed field drift.
9. Configure row/column/resource authorization and tenant isolation.
10. Separate read/raw/export/train/infer/share entitlements.
11. Review quasi-identifier joins and small-group outputs.
12. Use synthetic data for tests; check generator memorization if learned from real sources.
13. Apply field/feature labels to derived data.

### Phase C — AI/ML Lifecycle

14. Version training/validation/evaluation datasets and lineage.
15. Manage experiment artifacts, model registries, and feature stores.
16. Govern provider/model egress and processor retention.
17. Test retrieval authorization, embedding metadata, and prompt traces.
18. Assess memorization/membership risks per threat model.
19. Define deletion/correction impact on model versions without overclaiming.

### Phase D — Retention, Verification, and Operations

20. Implement dataset expiration, source deletion ledgers, and restore gates.
21. Integrate per-target cleanup across warehouses, features, RAG, exports, and vendors.
22. Test replay/idempotency and stale-version reintroduction.
23. Run synthetic canaries and negative tests across sinks.
24. Monitor drift, unknown fields, permissions, and copy inventories.
25. Protect evidence access, keep minimal audit metadata, and measure unresolved backlogs.
26. Re-review whenever schemas, purposes, tenants, vendors, models, or regions change.

## 51. Common Design Mistakes

1. **Removing email and declaring a dataset anonymous**, forgetting quasi-identifiers.
2. **`SELECT *` into the data lake** and dropping extra columns later in notebooks.
3. **Datasets lacking owners, purposes, or retention**, open for anyone to use.
4. **SHA-256 hashing phone numbers and calling them anonymized.**
5. **Sharing a single stable token across tenants**, opening cross-dataset linkage.
6. **Granting analysts access to the mapping vault** when they only need aggregates.
7. **Treating k-anonymity as an absolute guarantee**, ignoring sensitive-attribute inference.
8. **Calling arbitrary random noise differential privacy** without accounting.
9. **Skipping small-group and differencing checks**, letting aggregate outputs leak.
10. **Joining datasets merely because they share a key**, without purpose review.
11. **Omitting tenant keys in joins**, leaking or mixing data across tenants.
12. **Putting RLS at the source while allowing unrestricted raw CSV exports.**
13. **Checking permissions only on dashboards**, ignoring direct dataset APIs.
14. **Reusing read entitlements to train/infer/share**, failing to separate actions.
15. **Auto-accepting new source columns**, accidentally pulling PII into models.
16. **Logging full rejected rows on schema failure**, creating another copy.
17. **Failing to classify labels and derived scores**, treating all features as non-personal.
18. **Publishing face/voice embeddings in public datasets** without assessing linkability.
19. **Not knowing feature source versions**, making correction/deletion hard.
20. **Assuming online feature TTL also deletes offline snapshots.**
21. **Splitting train/test by row**, letting the same subject appear in both.
22. **Synthetic generators reproducing training samples closely**, just tagged "fake."
23. **Auto-saving notebooks with `df.head()` containing PII**, lacking TTLs.
24. **Experiment trackers logging sample predictions/raw prompts** with broad permissions.
25. **AI SDKs automatically logging prompts/tool responses** outside logging inventories.
26. **Using unapproved vendors because "they don't train,"** ignoring logging/backup terms.
27. **RAG retrieval skipping ACL checks before prompts**, exposing unauthorized data to the model.
28. **Relying on prompt instructions instead of authorization**, which is untrustworthy.
29. **Deleting chunks while index caches/metadata remain** due to missing lineage.
30. **Assuming embeddings are anonymous by default**, ignoring sources/metadata/linkage.
31. **Deleting a training dataset and claiming the model unlearned** without evidence.
32. **Failing to track model checkpoints and registry replicas**, leaving long-lived artifacts.
33. **Unclassified inference outputs** exposing sensitive attributes.
34. **Model monitoring logging PII**, creating a shadow dataset.
35. **Restoring old snapshots and immediately serving**, resurrecting deleted data.
36. **Stale CDC upserts replaying**, recreating tombstoned records.
37. **Missing processor/subprocessor copy inventories**, leaving deletion scope unknown.
38. **Deleting only the hot warehouse**, missing Parquet exports, notebooks, tests, and backups.
39. **Audit logs storing raw datasets**, contradicting minimization.
40. **Keeping datasets indefinitely "for reproducibility"** without policy.
41. **Applying legal holds without scoping**, over-retaining entire tenants.
42. **Failing to propagate data classification**, leaving derived features under-labeled.
43. **Skipping reviews for new analytics purposes**, reusing data outside consent/basis.
44. **Seeing no synthetic canary leak and declaring production completely safe.**
45. **Failing to check verifier authorization**, recording `UNKNOWN` as `PASS`.
46. **Letting partners download raw files and only revoking the link**, leaving offline copies intact.
47. **Reporting `deleted=true` while vendor/backup is pending**, misleading stakeholders.
48. **Missing schema/contract versions**, unable to reconstruct past decisions.
49. **Ignoring cumulative inference risk across repeated queries**, inspecting only one output.
50. **Assigning no owner to exceptions**, causing data to persist indefinitely.

## 52. Capstone Exercise: PII in a Customer Support Analytics and AI System

A simulated support/verification platform has these assets:

- **A — Customer profile:** name, email, phone number, `accountRef`, tenant.
- **B — Verification document:** document image, OCR text, and timestamp.
- **C — Support tickets:** free text, `caseRef`, assignment, and status.
- **D — Verification events:** stage, result, duration, channel.
- **E — Data lake raw zone:** snapshots of A–D.
- **F — Curated warehouse:** daily/region/channel KPIs, sometimes keeping `customerRef`.
- **G — Feature store:** `recent_support_count`, `verification_risk_score`.
- **H — Training/evaluation:** ticket triage prioritization dataset.
- **I — RAG/vector store:** OCR and support content chunks.
- **J — Model provider:** embedding/generation/labeling service.
- **K — BI dashboard:** KPIs and drill-down.
- **L — Notebook/experiment tracker:** outputs, predictions, checkpoints.
- **M — Logs/telemetry:** prompt traces, SQL debug, and errors.
- **N — Backup/test:** snapshots and restore clones.
- **O — Governance:** purpose/rights/hold/classification/deletion ledger.
- **P — Exports/partners:** CSVs, emails, external recipients.

### Scenarios

1. The team only needs to measure **daily/channel verification completion rate**, yet ETL copies all of A–D into E via `SELECT *`.
2. F contains emails and raw OCR alongside KPI columns; an analyst enables filtering by district and age.
3. G computes scores from C/B attached to `customerRef`, yet the feature registry has not reclassified them.
4. H shares the same individuals in train and test due to row-level splitting.
5. I stores chunks containing ID numbers; retrieval does not filter by tenant before assembling prompts.
6. J receives full prompts while the vendor contract approves only minimal status data.
7. K has a group with count 1 and allows making the dashboard public.
8. L logs predictions with raw ticket text and has no artifact TTL.
9. M records request bodies and SQL parameters containing identifiers.
10. N holds backups created before B was deleted in primary storage.
11. O records a retention deletion request for B/OCR; D is still needed for KPIs and independent purposes.
12. P involves an externally sent CSV whose link can be revoked, though downloaded files remain unverified.
13. A developer suggests hashing emails in E and treating the dataset as "anonymized."
14. The ML team says "we deleted the training dataset so the model has completely forgotten."

### Tasks

1. Build a **PII inventory/classification/lineage** across A–P; identify direct/indirect/derived fields and copies.
2. Propose a **minimal-field** curated schema for KPIs and handle small groups.
3. Write SQL or ETL pseudocode that avoids pulling A/B/C unnecessarily.
4. Design a YAML policy/schema contract for F specifying read/export/train permissions.
5. Review G/H: entity keys, sensitive scores, subject-level splitting, purpose, and retention.
6. Describe controls for I/J: retrieval authz, pre-prompt data minimization, provider contract.
7. Assess re-identification risk when F holds age/district and K permits continuous filtering.
8. Design retention across E–P without using a single blanket duration.
9. Build a deletion manifest for B/OCR covering warehouse, features, RAG, training/eval, processor, logs, and backups.
10. Explain why deleting one file cannot support claiming the model has unlearned.
11. Design a restore gate with deletion ledger and source revisions, blocking stale CDC.
12. Propose at least three positive tests, eight negative tests, one processor/restore test, and one canary.
13. Write an honest audit report stating pending/unknown items.

### Solution Guide

| Asset/issue | Handling approach | Rationale |
| --- | --- | --- |
| A/B/C unneeded for KPI | Do not ingest into the KPI dataset | Purpose minimization |
| D event stage/status/duration | Use scoped projection and aggregation | Answers operational question |
| Overbroad E raw zone | Restrict access/copies, minimize/set TTL, clean per policy | High-risk raw assets |
| Out-of-scope email/OCR in F | Remove from output/schema; review old copies | Data contract |
| Quasi-IDs in F | Generalize, review linkage/small cells | Not inherently anonymous |
| Risk score in G | Classify as derived sensitive, separate purpose | Derived value remains subject-linked |
| Row split in H | Switch to subject/group split where appropriate | Prevent leakage |
| Chunks with PII in I | Review necessity, enforce ACL before retrieval, track source lineage | RAG holds text copies |
| Out-of-contract full prompts to J | Halt unapproved egress, review processor | Sharing scope |
| Public count=1 in K | Disclosure review, suppress/aggregate per risk | Small-group inference |
| Notebook artifacts in L | Synthetic previews, TTL, IAM, cleanup | New copies |
| Raw logging in M | Structured metadata, scrubbing + incident review | Logging minimization |
| Old backups in N | Restore quarantine / reapply deletion ledger | Prevent rehydration |
| Deletion decision in O | Target-specific cleanup, hold/retention review | Avoid wrongly deleting valid D |
| Downloaded CSV in P | Recipient reconciliation, not just URL revocation | Offline copies persist |

**Three positive tests:** curated KPI contains only approved fields/counts; RAG returns only tenant- and purpose-verified chunks; deletion workflow processes B/OCR at the proper source revision without deleting valid-retention D.

**Eight negative tests:** source adds an email field; RLS bypassed after export; small cell exposes one person; hashed email treated as anonymous; train/test splits share the same subject; cross-tenant RAG chunk; prompt trace contains OCR; processor `RECEIVED` treated as `DELETED`; notebook saves raw PII; backup restores ahead of ledger; stale CDC reinserts; audit contains raw data.

**Processor test:** if J only confirms receipt while backups/subprocessors have not ACKed, status must stay pending. **Restore test:** N restores in isolation and applies the current deletion ledger before serving dashboards/features/RAG. **Canary:** string `SYNTHETIC_DATASET_CANARY_8R3` does not appear in forbidden sinks across the defined test suite.

### Example Report

```text
Scope: Case KPI curated dataset and related derived assets.
Purpose: Approved operational verification KPI.
Contract: CASE-KPI-DAILY-V1 (example).

Verified within tested scope:
- Curated output uses only approved fields.
- Tenant-scoped aggregate API passed authorization checks.
- Source deletion decision for document B was recorded.

Pending/unknown:
- Historical raw copy E and notebook artifacts L.
- RAG/vector and training/evaluation versions derived from B.
- Provider J and external CSV recipient P.
- Backup/restore reconciliation N and legacy logs M.
- Model-weight influence/unlearning not assessed.

Conclusion: DATASET_RECONCILIATION_PENDING.
No basis to claim ALL_PII_REMOVED or MODEL_FULLY_UNLEARNED.
```

This is a **simulated scenario report**, not evidence that a production system has achieved compliance.

## 53. Self-Check Questions

1. Is removing email from a table sufficient to conclude a dataset is anonymous?
2. Does SHA-256 hashing a phone number guarantee non-identifiability?
3. Can an aggregate table with a single-person group leak information?
4. Does running `SELECT *` into a raw lake and picking two columns on a dashboard achieve source-level minimization?
5. Does warehouse row-level security automatically protect exported CSVs?
6. Can inferred `risk_score` data linked to `customerRef` constitute personal data?
7. Should pseudonymous tokens be protected and have separate retention?
8. Can synthetic datasets trained on raw data memorize rare samples?
9. Can a random row split place the same subject in both train and test?
10. Are embeddings without raw text inherently anonymous?
11. Does RAG need ACL checks at retrieval before injecting chunks into prompts?
12. Is "provider does not train on requests" enough to conclude no provider logs/backups exist?
13. Does deleting a training Parquet file prove weights have unlearned?
14. Does a schema with `additionalProperties: false` protect data without a validator?
15. Upon source deletion, must online/offline feature stores and artifact versions be checked?
16. Can a backup restore resurrect deleted rows if the ledger is not applied?
17. Does DP require defining adjacency, ε/δ, clipping, and composition?
18. Can a numeric-only model output reveal sensitive attributes when linked to a subject?
19. Can minimal audit metadata be kept without storing raw sources inside evidence?
20. Should `ALL_PII_REMOVED` be reported while processor/backup/model impact remains unknown?

**Answers:** Questions 1, 2, 4, 5, 10, 12–14, and 20 are **no**. Questions 3, 6–9, 11, and 15–19 are **yes**. Core principle: **privacy depends on data, linkability, purpose, recipients, sources, and every derived copy**, not solely on column names or a single transformation.

## Key Takeaways

**PII in datasets is not limited to emails, names, or ID numbers.** Quasi-identifiers, pseudonymous IDs, free text, inferred scores, labels, embeddings, model outputs, and joins can continue to link or disclose personal data. Start from **business question, processing purpose, classification, source/subject/tenant scope, and data inventory**, then **filter columns, rows, timestamps, and granularity before copying**, instead of pushing raw data through lakes/feature stores only to mask at the end. **Hashing, tokenization, k-anonymity, synthetic generation, or differential privacy are scoped, conditional techniques**, neither granting automatic rights to use data nor guaranteeing absolute anonymity. Across analytics/AI, governance must cover **curated datasets, joins, BI outputs, online/offline features, train/validation/test splits, notebooks, RAG chunks, embeddings, prompts, providers, model artifacts, logs, exports, and backups**. Separate **read, join, train, infer, export, share, and delete** permissions; version schemas and policies, record lineage and retention, and test synthetic canaries, small-group inference, and cross-tenant access. When sources are corrected, revoked, or deleted, **reconcile derived copies and backup restores prior to serving**, report **VERIFIED/PENDING/UNKNOWN** per target, and **never claim a model has forgotten** without an appropriate process, evidence, and explicit verification limits. The ultimate goal is **analytics/AI that is useful for approved purposes without retaining, linking, or sharing more personal data than necessary**.
