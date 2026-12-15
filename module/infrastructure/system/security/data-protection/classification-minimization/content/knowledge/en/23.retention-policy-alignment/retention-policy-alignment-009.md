# Anonymization Rule

## Learning Objectives

After this lesson, learners can:

- Explain **anonymization rules** and their relationship to **retention policies**: once the purpose for keeping identifiable details ends, systems must decide whether to delete, minimize, aggregate, verifiably anonymize, or keep retaining under a valid obligation.
- Distinguish **anonymization** from **masking, redaction, pseudonymization, tokenization, hashing, encryption, aggregation**, and **de-identification**, avoiding calling data anonymous merely because names were stripped.
- Identify **direct identifiers, quasi-identifiers, sensitive attributes, linkage keys**, derived copies, and recipient context to evaluate identifiability, linkability, and inference.
- Design rules specifying **purpose triggers, retention triggers, scope, output schemas, recipients, and threat models**, with accountable owners and approval gates.
- Apply **suppression, generalization, aggregation, sampling, and risk-analyzed noise**; understand the limits of *k*-anonymity, *l*-diversity, *t*-closeness, and differential privacy.
- Design workflows spanning **review → transform → validate → release → delete/restrict sources and copies → monitor**, without corrupting records still required for valid operations or reconciliation.
- Audit anonymization across databases, ETL/BI, APIs/exports, logs, backups, processors, AI/OCR/RAG, and test/staging; manage copies, retention, and shifting risks over time.
- Author YAML policy metadata, illustrative Python code, test matrices, and safe case studies using synthetic data.

This lesson sits in the **Retention Policy Alignment** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module addresses inventory, classification, sensitive labeling, defining purposes/sharing scopes, and practicing masking, collection reduction, retention, deletion, and safeguarding logs, copies, and test data across the lifecycle. **Anonymization rules** are vital for aligning retention: when a remaining purpose only needs statistics, systems should not keep holding or sharing personal records simply because they were collected earlier.

## 1. What Is an Anonymization Rule?

An **anonymization rule** is a governance and technical rule defining **when, on which data, for what purpose and recipient, using which transformations, under what risk checks, and within what boundaries outputs may be released or retained** to reduce the ability to relate data to an individual down to applicable anonymization criteria.

Rules must be far more concrete than statements like:

> "After 90 days, drop names and mark the data anonymous."

That ignores emails, phone numbers, addresses, timestamps, coordinates, customer IDs, rare event combinations, linkage keys, cross-system data, and recipient access. **The 90-day duration here is neither a recommendation nor a legal mandate**; the flaw lies in incomplete anonymization verification logic.

A high-quality rule should specify:

1. **Purpose:** what the output is still needed for (e.g., weekly ticket counts).
2. **Input:** which asset types, fields, labels, sources, and partitions/tenants?
3. **Trigger:** why now (e.g., operational purpose ended or retention milestone reached)?
4. **Transformation:** field removals, aggregation, generalization, outlier suppression, statistical mechanisms?
5. **Adversary/recipient:** who receives the output; what auxiliary datasets or permissions do they hold?
6. **Risk criteria:** acceptable bounds on singling out, linkability, and inference?
7. **Validation:** who and what tools verify before release; does real output pass?
8. **Lifecycle:** how are sources, mappings, caches, backups, logs, and processor copies handled?
9. **Governance:** owner, reviewer, policy version, decision dossier, reassessment schedule?
10. **Fallback:** if output fails criteria, block release and delete or retain narrowly per policy.

**Never equate "ran an anonymization script" with "proven non-identifiable."** Evaluation standards depend on data, context, recipients, techniques, and applicable regulations.

## 2. Why Anonymization Rules Must Align with Retention

**Retention policies** answer: for which purpose/obligation is data retained and until when?

**Anonymization rules** answer: once identifiable storage ends, does an **identifiability-reduced data product** still serve a separate approved purpose, and do transformations satisfy release/retention criteria?

These two rules are inseparable:

- Data whose **operational purpose has not ended** may need controlled retention rather than premature anonymization breaking transactions.
- Data whose **purpose ended with no remaining retention basis** should be deleted/minimized appropriately—never turned into an "anonymous" warehouse just to keep it forever.
- When an **independent aggregated analytics purpose** is vetted and transformations meet criteria, keeping the approved output while processing old identifiable records per retention may be justified.
- When an **evidence preservation obligation** stays active, systems may need to preserve the restricted source; aggregates cannot substitute for evidence unless permitted.
- If **technical methods cannot anonymize adequately**, never relabel it anyway; delete, restrict access, or cancel publication.

### Decision Flow

```mermaid
flowchart TD
  A["Verified retention/purpose event"] --> B["Inventory: source, labels, owner, copies"]
  B --> C{"Identifiable retention purpose/obligation remains?"}
  C -- "Yes" --> D["Keep in scope/duration, restrict access; re-review later"]
  C -- "No" --> E{"Independent purpose needs reduced-identifiability output?"}
  E -- "No" --> F["Delete/restrict per policy and reconcile copies"]
  E -- "Yes" --> G["Design anonymization rule + threat model"]
  G --> H["Transform inside restricted zone"]
  H --> I{"Risk assessment + output checks pass?"}
  I -- "No" --> J["Block release; adjust or delete"]
  I -- "Yes" --> K["Approve output/scope/recipients"]
  K --> L["Release per contract; handle source & mapping per retention"]
  L --> M["Monitor context changes and re-identification risk"]
  D --> N["Until next review/expiry"]
  N --> B
```

**A decision of `KEEP_ANONYMIZED_OUTPUT` never implies `KEEP_RAW_SOURCE_FOREVER`.** Sources and outputs carry independent assets, purposes, labels, permissions, and lifecycles.

## 3. Distinguishing Easily Confused Transformations

| Technique | Operation | What **must not be inferred** |
| --- | --- | --- |
| **Masking** | Partially hides display values, e.g., `***1234` | Originals may remain in DB or APIs; not automatically anonymous |
| **Redaction** | Removes content from shared copies, docs, or responses | Text layers, metadata, embedded files, or old copies may persist |
| **Pseudonymization** | Replaces identifiers with codes linkable via some mechanism | Codes still link one person; not inherently anonymous |
| **Tokenization** | Uses tokens and lookup vaults/reversal capability | Vaults, mappings, lookup access, and stable tokens pose risks |
| **Hashing** | Maps inputs into digests | Hashes of predictable emails, phones, or IDs are not anonymous |
| **Encryption** | Decryptable only by key holders | Key holders still see plaintext; ciphertext does not block all linkage |
| **Generalization** | Coarsens values: age → age band, date → month | Attribute combinations may stay unique |
| **Suppression** | Drops rare values, rows, groups, or traits | Remaining slices may still permit inference |
| **Aggregation** | `COUNT`, `SUM`, `AVG` per group | Small groups or repeated differencing queries expose individuals |
| **Noise/statistical disclosure control** | Perturbs outputs or caps queries | Protection depends on mechanism and parameters, not mere "noise" |
| **Differential privacy** | Quantifies one record's output impact mathematically | Does not happen automatically from random noise; needs budgets, sensitivity, composition, threat model |
| **Anonymization** | Process/assessment cutting identifiability to applicable criteria | Never permanently absolute; reassess as context shifts |
| **Deletion/erasure** | Removes values or accessibility within deletion scope | One `DELETE` omits backups, replicas, and shared copies |

**Pseudonymized data generally still requires treatment as potentially identifiable personal data.** Whenever mapping tables or reversible keys exist, never label outputs "anonymous" simply because `name` was dropped.

### Example: Replacing Email with SHA-256

```text
email: sample@example.test
sha256(email): <deterministic-digest>
```

Deterministic hashes always yield identical digests for identical emails; over guessable domains, anyone can hash email lists and match digests. Even without reversing the email, repeated digests across datasets enable **activity correlation**. Salts/HMACs help secure certain **pseudonymization** designs, yet **never turn outputs anonymous** and still require governing keys, permissions, and auxiliary data.

## 4. Anonymity Depends on Context and Linkability

A dataset lacking names can still identify people when attributes combine.

Example columns:

```text
age, district, job_title, event_timestamp, outcome
```

A very high age, tiny district, rare occupation, and exact event timestamp can single out an individual via public data. Even without `user_id` or `phone`, outputs retain identification risk.

### Three Data Categories to Inventory

1. **Direct identifiers:** names, national IDs, emails, phones, public account IDs, portraits, or identifiers pointing directly to a person in context.
2. **Quasi-identifiers:** age/DOB, location, occupation, timestamps, behavioral sequences, device traits, rare facts; harmless individually, yet identifying **when combined**.
3. **Sensitive attributes:** details whose inference causes impact, such as transaction outcomes or special-category data depending on context.

One field can act as both quasi-identifier and sensitive attribute. Classification depends on **context, purpose, recipient rights, and auxiliary sources**, not a fixed static list.

### Assessment Questions

- Do recipients already hold **CRMs, mapping tables, public datasets, purchased datasets**, or prior knowledge of participants?
- Do IDs stay stable across multiple datasets or export cycles?
- Are there tiny subsets or rows with unique trait combinations?
- Are timestamps or locations overly granular?
- Could **differencing** two reports reveal one person added/removed?
- Could small groups or repeated queries infer sensitive values?
- Is the recipient an access-controlled internal group or the **general public**?
- Could future technology and auxiliary datasets shift risk?

**Wider release scopes and lower recipient control demand stricter assessment.** Datasets cleared for controlled internal use must never auto-publish externally just because masking ran.

## 5. Designing a Threat Model Before Picking Techniques

An **anonymization threat model** defines who might attempt identification or inference and what auxiliary sources they possess. Adversaries need not be external hackers; curious authorized analysts or partners holding external tables can intentionally or accidentally link records.

| Component | Details to specify |
| --- | --- |
| **Audience/recipient** | BI staff, partners, researchers, general public |
| **Access scope** | Dashboard views only, full downloads, ad-hoc queries, or repeated API calls |
| **Auxiliary data** | Public registries, CRMs, order tables, directories, or prior exports |
| **Identifier surfaces** | IDs, rare events, timestamps, geolocation, free text, images/audio |
| **Possible attacks** | Singling out, linkability, inference, membership, differencing |
| **Success criteria** | When identifiability crosses unacceptable thresholds |
| **Controls beyond transformation** | Access, query limits, rate caps, contracts, audits, release reviews |
| **Residual risks** | Unassessed techniques, new auxiliary sources, dataset/model joins |

Risk reviews need **authorized approvers and evidence**, avoiding letting a developer declare "anonymous" after eyeballing a few sample rows.

### Three Core Risks Commonly Evaluated

- **Singling out:** can one individual or entity be isolated from the dataset?
- **Linkability:** can records or datasets belonging to the same person be linked together?
- **Inference:** can attributes about a person be deduced without knowing their name or from partial context?

Rules must evaluate all three rather than merely checking that `name` and `email` disappeared.

## 6. K-Anonymity: Useful Yet Not an Anonymity Certificate

**k-anonymity** states for a chosen set of quasi-identifiers that every value combination appears in at least **k** records in the dataset.

Simulated example post-generalization:

| Age band | Region | Record count | Result at k = 5 |
| --- | --- | ---: | --- |
| 20–29 | Region A | 8 | Meets checked group-size condition |
| 30–39 | Region A | 5 | Meets checked group-size condition |
| 60–69 | Region C | 1 | Fails; requires suppression/removal/further coarsening |
| 40–49 | Region B | 3 | Fails; requires suppression/removal/further coarsening |

This illustrates **a group-size check only**, not proof the dataset can be published safely. Selected quasi-identifiers might omit rare occupations, exact event dates, or sequences; recipients may hold external data.

### Limitations of k-Anonymity

- If all five individuals in a group share the same sensitive attribute, recipients infer it for any known member.
- Auxiliary datasets can break equivalence-class ambiguity.
- When one person spans **multiple rows**, counting rows fails to guarantee *k* distinct individuals.
- Multiple releases across time with shifting cohorts are vulnerable to **differencing**.
- A high *k* does not automatically satisfy legal standards or guarantee zero re-identification.

**k-anonymity is a narrow check within a specific model.** Never treat `k=5` as a universal standard across all data, purposes, and audiences. That number is purely an educational example.

### l-Diversity and t-Closeness

- **l-diversity** requires diversity among sensitive attributes within each equivalence class to prevent uniform-value inference.
- **t-closeness** constrains how much the sensitive attribute distribution inside a group diverges from the overall distribution under a chosen metric.

Both refine analysis yet still depend on chosen attributes, distance measures, auxiliary data, and context. They **neither make every release safe** nor replace deciding whether data should be shared at all.

## 7. Differential Privacy: An Approach for Statistical Outputs

For certain analytical purposes, **differential privacy (DP)** offers a mathematical framework bounding how much any single record influences output distributions under chosen parameters.

For a Laplace mechanism over a count query with properly bounded sensitivity, an illustrative expression is:

\[
\widetilde{f(D)} = f(D) + \operatorname{Laplace}\left(0,\frac{\Delta f}{\varepsilon}\right)
\]

Where:

- `D` is the dataset; `f(D)` is the exact query result.
- `Δf` is **global sensitivity** under adjacent-dataset definitions and bounded user contributions.
- `ε > 0` is the privacy budget parameter governing privacy/accuracy trade-off.
- `Laplace` is noise calibrated to sensitivity and chosen mechanism.

This is **not "add random noise and call it anonymous."** Implementations must define record/individual contribution units, bound contributions, govern repeated queries, and track composition/privacy budgets. Multiple queries or releases accumulate budget spend requiring proper composition accounting.

### When Not to Roll Your Own DP

For sensitive production data needing strong guarantees, never write an ad-hoc `random()` wrapper in a dashboard and claim DP. Engage proper statistical/security review, adopt vetted libraries/frameworks, and validate correctness and access controls.

DP helps **aggregated statistics**, yet does not by itself solve **storing raw events, query logs, data lakes, or other exports**. Retention and minimization still govern those layers.

## 8. Selecting Outputs: Never Export Individual Rows When Aggregates Suffice

An analysis needing only ticket resolution rates should compute and publish **approved counts/rates** rather than rows carrying user IDs and statuses.

Example:

```sql
-- Illustrative SQL: scope parameters resolved by backend.
-- DATE_TRUNC syntax depends on the database.
SELECT
    DATE_TRUNC('week', closed_at) AS report_week,
    COUNT(*) AS resolved_cases
FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND status = 'RESOLVED'
  AND closed_at >= :window_start
  AND closed_at < :window_end
GROUP BY DATE_TRUNC('week', closed_at);
```

This query returns no `email`, `identity_document`, or `customer_id`. However:

- The database still **processes source rows** to compute metrics.
- `COUNT(*)` outputs can still leak via small groups or combined filters.
- `tenant_id` must never come straight from unauthenticated clients.
- Cross-tenant reports need explicit purposes and sharing authority.
- Statistical outputs require **release review** when audiences or granularity raise risk.

**Aggregation is a powerful minimization technique in many cases, yet never proof of anonymization on its own.**

### Never Keep Both Raw and Aggregated Forever by Default

Once operational use of raw rows ends, policies may retain only qualifying statistical outputs. If raw rows must persist under another obligation, **separate retention rules and permissions**, never letting aggregate retention excuse broader raw sharing.

## 9. Policy Decisions: Retain, Delete, Anonymize, or Restrict?

Systems can apply a decision matrix:

| Scenario | Decision direction | Notes |
| --- | --- | --- |
| Data still needed for valid current processing | `RETAIN_WITH_CONTROLS` | Keep minimal fields, exact scope, bounded duration |
| Obligation requires keeping specific original values | `RESTRICTED_RETENTION` | Never anonymize away required evidence |
| Purpose ended, no new purpose | `DELETE_OR_ERASE` | Check copies and deletion criteria |
| Identifiable purpose ended; approved stats remain | `ANONYMIZE_FOR_APPROVED_AGGREGATE` if review passes | Separate output; handle source per policy |
| Transformed output keeps material link/re-id risk | `PSEUDONYMIZED_RESTRICTED` or `REVIEW_REQUIRED` | Never publish as anonymous |
| Lacks metadata/provenance to evaluate | `REVIEW_REQUIRED` | Never default to `PUBLIC` or keep indefinitely |
| Data under substantiated dispute/investigation | `HOLD_WITH_SCOPE` if approved | Assign owner and review schedule |
| Dataset holds tiny groups/rare traits | `SUPPRESS_OR_GENERALIZE`, or withhold release | Guard against differencing/repeated queries |
| Recipient lacks purpose or authorization | `DENY_TRANSFER` | Anonymization never grants reuse permission |

**Not every dataset needs or merits anonymization.** Often **scoped deletion** is better minimization, especially when no ongoing output is needed.

## 10. Structure of an Implementable Anonymization Rule

A rule should describe **input conditions, process, decision criteria, and output lifecycle**.

### Structural Template

```text
RULE:
  Source type + classification + owner + purpose
  Retention trigger and eligibility review
  Permitted target purpose and approved audience
  Fields eligible to retain after transformation
  Identifiers/quasi-identifiers/sensitive attributes
  Transformations + parameters + forbidden fields
  Linkage/re-identification threat model
  Validation criteria and reviewer authority
  Success/failure paths and publication gates
  Source/mapping/derived-copy deletion or restriction
  Output retention, sharing, periodic risk reassessment
  Audit evidence without raw payload
```

Never store a rule containing only `remove_fields: [name, email]` and `anonymized: true`. Leaving `event_timestamp`, `location`, and `rare_event_text` intact leaves data identifiable.

### Illustrative YAML Metadata

```yaml
anonymization_rule:
  rule_id: ANON-SUPPORT-TRENDS-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  processing_activity_id: ACT-SUPPORT-OPERATIONS-ANALYTICS
  approved_purpose_ref: weekly_support_trend_report

  eligibility:
    source_asset_id: SUPPORT-CASES
    source_classification_ref: SUPPORT-DATA-CLASSIFICATION-V2
    source_retention_policy_ref: SUPPORT-CASE-RETENTION
    trigger: operational_purpose_completed_and_retention_reviewed
    require_authoritative_hold_check: true
    do_not_override_legal_retention: true

  threat_model:
    audience: approved_internal_analytics
    external_public_release: false
    auxiliary_data_assessment_required: true
    linkage_risk_review_required: true
    inference_risk_review_required: true

  input:
    direct_identifiers:
      - customer_id
      - email
      - phone
      - identity_document_ref
    quasi_identifiers:
      - event_timestamp
      - location
      - age
      - rare_case_type
    sensitive_attributes:
      - case_resolution
      - verification_status

  transformation:
    output_type: aggregate_only
    prohibited_output_fields:
      - customer_id
      - email
      - phone
      - identity_document_ref
      - raw_case_text
      - raw_ocr_text
    group_by:
      - week_bucket
      - broad_case_category
    include:
      - approved_group_count
    small_group_policy_ref: ANALYTICS-DISCLOSURE-REVIEW
    release_only_after_review: true

  validation:
    direct_identifier_scan: required
    quasi_identifier_risk_review: required
    group_and_differencing_review: required
    recipient_linkage_assessment: required
    reviewer_role: privacy-and-data-governance
    approval_ref: null

  source_and_copies:
    source_deletion_policy_ref: SUPPORT-CASE-RETENTION
    mapping_deletion_review_required: true
    logs_and_exports_review_required: true
    processor_copy_review_required: true
    backup_restore_reconciliation_required: true

  output:
    asset_id: SUPPORT-TRENDS-AGGREGATE-EXAMPLE
    owner_role: support-analytics-owner
    purpose_ref: weekly_support_trend_report
    classification_decision: REVIEW_REQUIRED
    allowed_recipients:
      - approved_support_analytics_team
    retention_policy_ref: SUPPORT-TRENDS-OUTPUT-RETENTION
    reassessment_trigger:
      - new_dataset_linkage
      - changed_audience
      - changed_schema_or_granularity
      - changed_external_data_risk

  audit:
    raw_source_values_logged: false
    evidence_ref: null
    last_evaluated_at: null
```

This is a **simulated governance template**, not engine-executed config. `DRAFT_FOR_REVIEW`, `approval_ref: null`, and `classification_decision: REVIEW_REQUIRED` indicate **not yet approved for release or considered anonymous**. Rules take operational effect only when wired into processing, policy enforcement, and verification.

## 11. Field Inventory and Data Lineage Before Transformation

Exports rarely contain only direct identifiers. Example ticket dataset:

| Field | Illustrative category | Risk |
| --- | --- | --- |
| `customer_id` | Direct/linkable identifier | Joins back to account tables |
| `email` | Direct identifier | Direct identification |
| `phone` | Direct identifier | Direct identification and external matching |
| `date_of_birth` | Quasi-identifier | Unique when combined with location/time |
| `postal_code` | Quasi-identifier | Granular geography |
| `created_at` | Quasi-identifier | Exact timestamp creates traces |
| `rare_case_code` | Quasi/sensitive | Rare events single out individuals |
| `full_text` | Unstructured/sensitive | May hold names, addresses, tokens, third-party data |
| `device_id` | Stable/linkable identifier | Cross-activity tracking |
| `verification_status` | Sensitive/derived attribute | Reveals verification outcomes |
| `tenant_id` | Scope and linkage | Can shrink groups or enable linkage |
| `order_ref` | Linkage key | Correlates orders/recipients |

A **column allowlist** keeps unneeded raw columns out of exports, yet `full_text` or JSON blobs can hide unlisted data. A "name-free" dump can still carry addresses in comments, filenames, PDF metadata, images, or OCR text.

### Derived-Copy Dependencies

One source can spawn:

- CSV/BI staging and data marts.
- Search indexes, term dictionaries, and facets.
- OCR text, embeddings, RAG chunks, and summaries.
- Events/webhooks, DLQs, and retry payloads.
- Caches, export reports, email attachments.
- Logs/APM, test snapshots, and backups.
- Datasets sent to processors or partners.

To evaluate anonymization, track **which assets were transformed and which remain raw**, rather than transforming one source table and claiming zero identifiers survive anywhere.

## 12. Pipeline Design: Separating Raw Zones from Approved Outputs

Pipelines should limit moving raw data across permission zones:

```mermaid
flowchart LR
  SRC["Raw source per purpose/retention"] --> ENF["Server-side eligibility + hold check"]
  ENF --> SAFE["Restricted transformation job"]
  SAFE --> TRANS["Projection, suppression, generalization, aggregation"]
  TRANS --> TEST["Risk validation: identifier, linkage, inference"]
  TEST -- "Fails" --> BLOCK["Quarantine / rework / no release"]
  TEST -- "Passes evaluation criteria" --> REVIEW["Owner + reviewer approval"]
  REVIEW --> OUT["Output asset per purpose/recipient"]
  OUT --> GATE["Egress contract + ACL + retention"]
  SAFE --> AUDIT["Audit metadata without raw"]
  ENF --> LIFE["Source & mapping retention/deletion"]
  OUT --> DRIFT["Monitor new risks, dataset links, schema drift"]
  DRIFT --> REVIEW
```

### Pipeline Principles

1. **Restricted transformation zone:** workload identities access only required sources/columns—never broad warehouse-wide rights unnecessarily.
2. **Fetch only needed fields:** project columns and filter rows at source instead of copying whole tables to strip later.
3. **Zero raw debug dumps:** transform errors must never attach real records to stack traces or tickets.
4. **Dedicated output schemas:** prohibit raw identifiers, JSON blobs, PII-laden filenames, and out-of-contract extension fields.
5. **Release gates:** technical validation plus policy review; never auto-publish upon job finish.
6. **No indefinite staging:** purge/restrict staging per pipeline lifecycle and obligations.
7. **Separate ACLs for raw vs. aggregates:** enforce access by actual content, recipient, and purpose.
8. **Scope-clear audit results:** "transformed output X" differs from "deleted all sources and copies."

## 13. Illustrative Python: Suppression and Aggregation for Statistics

The snippet below demonstrates **output minimization** and group-threshold checks using synthetic data. It is **not an anonymization certification algorithm**; it teaches pipeline structure and catches basic flaws.

```python
from collections import Counter
from typing import Iterable

# Synthetic aggregated data; contains no real individuals.
rows = [
    {"region": "A", "week": "2026-W40", "ticket_ref": "T001"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T002"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T003"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T004"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T005"},
    {"region": "A", "week": "2026-W40", "ticket_ref": "T006"},
    {"region": "B", "week": "2026-W40", "ticket_ref": "T007"},
]

def publish_candidate_counts(
    source: Iterable[dict], min_group_size: int = 5
) -> list[dict]:
    if min_group_size < 1:
        raise ValueError("Invalid test threshold")

    counts = Counter((r["region"], r["week"]) for r in source)
    result = []
    for (region, week), size in sorted(counts.items()):
        # Do not output rows or direct identifier fields.
        # Threshold 5 is illustrative only, not a universal standard.
        if size >= min_group_size:
            result.append({
                "region": region,
                "week": week,
                "ticket_count": size,
            })
    return result

candidate = publish_candidate_counts(rows)
assert candidate == [
    {"region": "A", "week": "2026-W40", "ticket_count": 6}
]

# Not yet considered anonymous or approved for release.
release_state = "REVIEW_REQUIRED"
```

### Critical Limitations

- Counting **tickets** does not equal counting **distinct people**; one person can submit multiple tickets.
- Region/week can act as quasi-identifiers, especially in tiny groups or rare regions.
- Suppressed groups can still be deduced from overall totals or companion reports.
- Consecutive releases can be differenced to infer newly added individuals.
- Recipient datasets and external sources can heighten linkability.
- No assessment of sensitive attributes, auxiliary sources, attackers, or publication rights occurs here.
- Does not address raw inputs, backups, caches, processors, or log copies.
- `min_group_size = 5` is solely a **unit-test example**, not sufficient for every use case.

Production pipelines require **purpose policies, statistical/privacy reviews, linkage tests, and recipient contracts** before changing `release_state`.

## 14. Why Never "Drop Names and Keep Every Row"?

The example below drops only `name`:

```json
{
  "age": 94,
  "location": "SMALL-AREA-EXAMPLE",
  "eventTime": "2026-11-30T08:31:11+07:00",
  "rareCaseType": "UNUSUAL-EVENT-EXAMPLE",
  "outcome": "PENDING"
}
```

Despite lacking names, IDs, or emails, the rare age, small location, and exact timestamp make the record **uniquely distinguishable**. A partner or employee familiar with the event can deduce the individual.

### Three Options to Evaluate

1. **Reduce granularity:** turn age into wide bands, exact time into reporting periods, and fine areas into broader regions.
2. **Suppress rare cells/groups:** drop values or groups whose release raises risk.
3. **Switch to aggregation:** emit reviewed counts/distributions instead of individual rows.

None guarantees zero identification on its own. Every transform reduces or shifts analytical utility; reviewers must weigh **utility** against **risk**.

### Separating Source and Output

An operation needing record-level verification can retain its restricted source under valid retention. Trend reporting has no need to export that source. **Retaining originals for operations** and **publishing reduced-identifiability outputs** are independent decisions.

## 15. Assessing Inference Risks from Statistics and Small Groups

Statistics can disclose individuals without exposing single rows.

### Differencing Example

- Report A shows 6 cases for a group.
- Report B uses the same filter minus one person and shows 5 cases.
- Anyone knowing who was excluded deduces that person's contribution or attribute.

Similarly, hourly vs. daily counts or intersecting multiple dimensions (region, age, event type) shrinks groups rapidly.

### Controls to Consider

- Limit group dimensions, spatial/temporal resolution, and sensitive filters.
- Check small groups, rare outliers, and multi-report combinations.
- Enforce cumulative release/query budgets where supported.
- Rate-limit and access-review ad-hoc queries; avoid relying solely on minimum group thresholds.
- Assess recipient auxiliary data and re-identification risks.
- Monitor schema/recipient changes since risk shifts across releases.
- Maintain a **no-release option** if risk cannot be reduced acceptably.

**A "name-free" statistic must never be automatically deemed anonymous.** Query and release controls matter as much as value transformations.

## 16. Retention Triggers and Workflow States

An anonymization rule must specify **when** transformation is permitted, **when sources delete**, and **when outputs release**.

| State | Meaning | Must not be assumed |
| --- | --- | --- |
| `SOURCE_ACTIVE` | Source serves valid purpose | Ready for immediate deletion if obligation remains |
| `RETENTION_REVIEW_DUE` | Reached retention review milestone | Automatically eligible for anonymization |
| `ELIGIBILITY_APPROVED` | Purpose/hold/source scope checked | Output already anonymous |
| `TRANSFORMING` | Job building candidate | Raw data broadly shareable |
| `VALIDATING` | Checking identifiers, linkage, inference | Scanning only `name` column suffices |
| `REVIEW_REQUIRED` | Lacks approval or basis | Auto-public |
| `REJECTED_FOR_RELEASE` | Output failed criteria | Kept indefinitely in staging |
| `OUTPUT_APPROVED` | Output met criteria in evaluated context | Safe in all future contexts |
| `OUTPUT_RELEASED` | Dispatched/accessible per contract | Source and processor copies deleted |
| `SOURCE_CLEANUP_PENDING` | Processing raw source/mappings/copies | Fully deleted everywhere |
| `PRIMARY_DELETED` | Primary store confirmed per backend | Backups/replicas/vendors also handled |
| `COPIES_RECONCILING` | Caches/logs/processors/backups under reconciliation | Safe to claim all copies deleted |
| `CLOSED_WITH_SCOPE` | Closed within verified scope | Zero future re-identification risk |

### Illustrative State Machine

```mermaid
stateDiagram-v2
  [*] --> SOURCE_ACTIVE
  SOURCE_ACTIVE --> RETENTION_REVIEW_DUE: Purpose/retention milestone
  RETENTION_REVIEW_DUE --> ELIGIBILITY_APPROVED: Owner/hold checks pass
  RETENTION_REVIEW_DUE --> REVIEW_REQUIRED: Insufficient basis
  ELIGIBILITY_APPROVED --> TRANSFORMING
  TRANSFORMING --> VALIDATING: Create candidate
  VALIDATING --> REJECTED_FOR_RELEASE: Risk check fail
  REJECTED_FOR_RELEASE --> REVIEW_REQUIRED: Adjust method
  REVIEW_REQUIRED --> ELIGIBILITY_APPROVED: Re-approved
  VALIDATING --> OUTPUT_APPROVED: Review passed
  OUTPUT_APPROVED --> OUTPUT_RELEASED: Proper recipient/purpose
  OUTPUT_RELEASED --> SOURCE_CLEANUP_PENDING: Apply source lifecycle
  SOURCE_CLEANUP_PENDING --> PRIMARY_DELETED: Backend confirmed
  PRIMARY_DELETED --> COPIES_RECONCILING
  COPIES_RECONCILING --> CLOSED_WITH_SCOPE: Record scope/pending exception
  CLOSED_WITH_SCOPE --> [*]
```

Production adds `HOLD`, `DELETE_ONLY`, `RETRY`, `FAILED`, and retained-source paths. Not every case takes "release then delete"; when no output is needed, **direct deletion** is cleaner.

## 17. Database and ETL Enforcement: Avoiding Over-Collection

### Scenario

A report needs only monthly case counts, yet ETL exports full `customer_profile` and `support_case` tables to the warehouse, dropping identifying columns only at the dashboard layer.

That still creates **raw copies** across staging, queues, data lakes, logs, and backups, even though the dashboard looks aggregated.

### Preferred Changes

- Query **only required fields** and **only approved record scopes**.
- Aggregate/transform near the source where technology and policy permit.
- Bound staging TTLs, permissions, encryption, and logs.
- Enforce output schema allowlists banning raw `email`/`identity_document`/`full_text` when unneeded.
- Separate raw-source query rights from aggregate-view rights.
- Track field lineage, source versions, and transform versions.
- Block jobs when source classifications/contracts shift unreviewed.
- Handle raw staging and old exports per retention; never call data anonymous just because dashboards hide raw fields.

### Illustrative SQL Separating Output

```sql
-- Reporting dataset; returns no individual records.
SELECT
    report_period,
    broad_category,
    COUNT(*) AS case_count
FROM approved_case_events
WHERE event_at >= :start_time
  AND event_at < :end_time
  AND authorized_scope = :server_resolved_scope
GROUP BY report_period, broad_category;
```

The query alone neither prevents **small-group inference**, verifies recipient authorization, nor deletes raw sources. Release reviews and source/destination policies remain mandatory.

## 18. Mappings, Tokens, and Linkage Keys Need Their Own Lifecycles

A common error: output omits names yet retains `customer_token`, while the token → customer mapping still sits in the system.

If the organization or recipient can map tokens back to records, the result generally remains **pseudonymized/linkable data**, failing anonymization standards in most contexts.

### Decision Table

| Configuration | Residual risk |
| --- | --- |
| Stable token across multiple systems | Linkability and behavioral tracking |
| Deterministic email hash without extra safeguards | Dictionary attacks, correlation |
| HMAC with restricted key | Key holders can link; key governance risk |
| Token vault with indefinite retention | Ongoing re-identification path |
| Mapping deleted while rare quasi-identifiers remain | Re-identifiable via external sources |
| Mapping retained under separate obligation | Cannot claim output is anonymous just because mapping sits elsewhere |

**Deleting mappings is not anonymization magic**: direct identifiers may persist in free text, logs, rare timestamps, locations, links, or other outputs.

When designing operational tokenization, specify purpose, lookup rights, rotation/revocation, mapping TTL, key management, and recipient bounds. Often the safe choice is **keeping data restricted under an appropriate label** rather than downgrading labels without basis.

## 19. Free Text, Files, and Unstructured Data

A single `notes` column can hold names, phone numbers, addresses, account numbers, third-party names, or rare event descriptions.

### Document Risks

- **PDFs:** text layers survive black-box overlays; metadata, comments, embedded files, or revisions retain data.
- **Images:** faces, ID numbers, backgrounds, EXIF/location, or QR codes.
- **Audio/video:** voices, faces, spoken names, ambient clues.
- **OCR text:** extracted text preserves every document identifier even after original images are deleted.
- **CSV/Excel:** hidden sheets, comments, cell formulas, tab names, or out-of-schema columns.
- **Logs:** stack traces, URLs, raw requests/responses, and exceptions capture PII/secrets.

**Anonymizing unstructured data is far harder than dropping columns.** Detectors and NLP help redact yet produce false negatives; real testing and review are vital before broad release.

### What When Guarantees Fail?

When free text risks exposing individuals without reliable verification tools, never publish it as anonymous. Retain **safer aggregated counts only**, or drop/stop publishing outputs once the source purpose ends.

## 20. Rules for AI, OCR, RAG, and Embeddings

AI creates **derived artifacts** from identifiable sources without displaying those columns directly.

| Asset | Risk | Measures to evaluate |
| --- | --- | --- |
| **OCR text** | Retains or extracts identifiers | Extract only needed fields; protect outputs and retention |
| **Prompt** | Serializes raw profiles to models/providers | Project before calling models; govern providers |
| **Model response** | Leaks source content or infers attributes | Review outputs by permission/purpose; limit logging |
| **RAG chunk** | Holds identifying passages or rare events | ACLs, tenants, source lineage, pre-prompt filtering |
| **Embedding** | Relates to source text; link/inference risks | Never assume vectors are anonymous |
| **Summary** | Summarized text still holds names/rare details | Inspect real content and recipients |
| **Training dataset** | New purpose; membership/memorization risks | Dedicated purpose, permissions, retention per source |
| **Prompt/answer cache** | Serves another user's/tenant's data | Cache scoping, TTLs, invalidation on permission/source changes |
| **Provider logs/backups** | Inputs/outputs stored outside source | Review contracts, subprocessors, handling/deletion |

An **embedding is not automatically anonymous data**. Even when hard to invert into exact text, it can enable similarity matching, linkage, or membership inference in certain contexts.

### When Sources Reach Retention Expiry

- Stop using raw sources outside their purpose.
- Trace OCR, chunks, embeddings, summaries, caches, and reports via lineage.
- For **genuinely verified anonymous outputs**, reassess them if new usage contexts emerge.
- For **still-linkable artifacts**, enforce retention, permissions, and deletion/restriction alongside source rules.
- Never let RAG retrieve stale unauthorized chunks simply because "they were vectorized."
- Never claim source deletion erased all influence from trained models without evidence.

An assistant needing only `verification_status` can query an authorized status field **without sending original ID documents or OCR text to the model**.

## 21. Backups, Archives, and Data Transferred to Processors

An anonymization job in production tables does not automatically update:

- Database replicas or snapshots.
- Immutable backups and restored copies.
- Data lakes and previously sent CSV exports.
- Queues, DLQs, retry payloads.
- Caches/search indexes, BI dashboard snapshots.
- Log stores, APMs, or crash reporters.
- Copies held by OCR/AI providers, analytics vendors, or partners.
- Production copies cloned to test/staging.

### Selecting Handling per Copy

| Copy type | Evaluation direction |
| --- | --- |
| **Primary source** | Delete, restrict, or transform per approved retention |
| **Pseudonymization mapping** | Isolate permissions, TTLs, and reversal capability |
| **Cache/index** | Invalidate/rebuild per source/version/permissions |
| **BI/export** | Recompute/release updated versions; restrict raw files and recipients |
| **Logs** | Prevent raw ingestion upfront; govern backlog per policy |
| **Processor copies** | Request deletion/return/restriction per contract and duties |
| **Backups** | Rotation policies, restore permissions, post-recovery reconciliation |
| **Test datasets** | Prefer synthetic; evaluate even pseudonymized copies |

A backup required for recovery may keep raw data past primary expiry; handling depends on architecture, obligations, and backup policy. **Never claim "all copies anonymized/deleted"** after checking only one view or table.

### Restores and Re-Identification Risk

After restoring an old snapshot:

1. Keep the system isolated; block APIs and export jobs.
2. Fetch current retention/deletion decisions and active policies.
3. Reapply deletions/restrictions and ACL/label changes effective after the snapshot.
4. Rebuild caches/indexes/derived outputs at the right version.
5. Verify no raw copies re-enter channels expecting reduced-identifiability outputs.
6. Log pending items honestly instead of falsely reporting complete.

## 22. Legal Holds, Retention Obligations, and Access Permissions

Certain assets must remain intact for a substantiated window, e.g., transaction vouchers or disputes under applicable demands. Never **anonymize away required evidence** before authorized.

However:

- Retention obligations **never grant permission** for analytics, marketing, or training.
- Holds need **asset scope, owner, basis, approver, review checkpoints, and end criteria**.
- Never apply one hold across a vast dataset when only a small evidentiary set is needed.
- Unneeded temp files, caches, logs, and exports need not automatically follow source holds.
- Once obligations and purposes end, evaluate deletion/minimization per policy.

### Example: Splitting Retention

A system holds document photos for verification alongside a status result:

- **Original photo:** requires review/deletion or narrow retention per activity and obligations.
- **Status:** may support other valid workflows under separate retention.
- **Verification volume report:** if only aggregates are needed, keep zero individuals/photos.
- **Decision audit:** retain minimal metadata for its own window without copying the photo.

**One anonymization activity never replaces assessing obligations per asset.**

## 23. Approvals, Reclassification, and Scoped Certification

A reduced-identifiability output should never auto-downgrade from `RESTRICTED` to `PUBLIC` solely because a pipeline finished.

### Role Separation

| Role | Responsibilities |
| --- | --- |
| **Business/process owner** | Proves output purpose and ongoing need |
| **Data owner/steward** | Field inventory, classification, source lineage, schema |
| **Privacy/governance reviewer** | Evaluates identification, linkability, inference risks, and release scope |
| **Security/engineering** | Protects transform zones, access, keys/mappings, egress controls |
| **Analytics/statistics owner** | Verifies accuracy, statistical trade-offs, small-group risks |
| **Retention/legal where relevant** | Reviews preservation duties, holds, processing/release rules |
| **Processor/vendor owner** | Reconciles received data, retention, external copies |
| **SRE/operations** | Cleanup, monitoring, restores, reconciliation |
| **Authorized approver** | Finalizes decisions per policy and recipient scope |

### What a Decision Should Record

- **Output asset/version**, field list, transforms, and source lineage.
- **Threat model** and evaluated recipient types.
- Checked risk/quality criteria and remaining limitations.
- Output label/ACL/purpose, retention, and sharing conditions.
- Conditions invalidating conclusions: added fields, new joins, region moves, audience expansion, public sharing...
- Disposition outcomes for raw sources, mappings, backups, and processor copies.
- Approver, review date, and reassessment schedule.

Never treat "certified anonymous" as universal for **all purposes and all time**. Decisions bind to **a specific output version and context**, subject to re-evaluation.

## 24. Automated Testing and Release Verification

Test suites should use **synthetic or authorized test data**, covering rare edge cases and failure paths.

### Test Matrix

| Scenario | Expected outcome |
| --- | --- |
| Source retention ended, no independent analytics purpose | No "anonymous" store created; deleted/restricted per policy |
| Active valid hold | Does not anonymize/delete required evidence |
| Drops only `name`, leaves email/ID | Rule rejected; never marked anonymous |
| Deterministic email hash with surviving mapping | Linkability flagged; not deemed anonymous |
| Pseudonym token spans multiple datasets | Linkage evaluated; proper safeguards kept |
| Size-1 group in output | Suppressed/generalized or release blocked |
| Group ≥ k yet all share same sensitive attribute | Risk review catches homogeneity/inference |
| One person spans many rows inflating group size | Checks distinct persons where required |
| Two report releases can be differenced | Differencing check catches leakage across releases |
| Rare quasi-identifier outside initial list | Inventory/risk test catches schema drift |
| JSON blob column carries raw docs | Output schema/content validation flags |
| PDF redaction leaves text layer | Blocks file release |
| OCR text leaves ID number in summary | Detector/reviewer catches before release |
| RAG chunk holds name despite embedding | Retrieval/sharing blocked per ACL; never deemed anonymous |
| Recipient shifts from internal to public | Forces fresh risk and release review |
| Dataset joined externally exposes groups | Re-identification/linkage test flags |
| Output adds exact timestamps | Policy/schema diff triggers review |
| DP dashboard runs unlimited queries | Budget/composition test flags |
| Pipeline logs raw input on transform failure | Sanitization test fails; blocks raw logging |
| Mapping deleted while replica keeps mapping | Copy reconciliation catches; prevents claiming full wipe |
| Backup restores expired raw data | Reconciles before opening access |
| Processor keeps raw copy past retention | Prevents claiming all copies processed; tracked |
| Source deleted while index/query cache lingers | Invalidated/reindexed; tests confirm no stale serving |
| Output reviewed yet approval expired | Blocks release if re-approval required |
| Output retention unclear | Never kept forever; requires policy |
| Aggregate-only role queries raw source | Blocked by need-to-know |
| Duplicate rows skew group counts | Quality test catches before release without sacrificing rigor |
| Post-release new re-id risk discovered | Triggers incident/review workflow |

### Story-Style Tests

```text
GIVEN source operational purpose ended
  AND an approved independent analytics purpose exists
WHEN anonymization workflow starts
THEN candidate output is created inside restricted zone
 AND release is blocked pending risk review/approval

GIVEN candidate dataset omits name/email
  BUT contains rare timestamp + very small geographic group
WHEN disclosure risk tests run
THEN output remains REVIEW_REQUIRED or REJECTED_FOR_RELEASE

GIVEN an aggregate output approved for internal audience
WHEN user tries routing exact output to public endpoint
THEN egress policy requires new recipient/threat model review

GIVEN raw primary deleted per retention
  BUT a backup still holds old raw copy
WHEN deletion status reports
THEN verified_scope = PRIMARY_ONLY
 AND backup_reconciliation = PENDING, never ALL_COPIES_DELETED
```

Assertions are illustrative. Integration tests must verify actual DBs/ETL, serializers/exports, object storage, indexes, processor mocks, and restore flows; unit tests checking field names alone cannot prove non-identifiability.

## 25. Post-Release Monitoring and Re-Identification Checks

An output acceptable at release time can weaken as **environments evolve**:

- New public datasets enable joins.
- Recipients gain access to additional datasets.
- Schemas add finer dates or locations.
- Previously large groups shrink under new filters.
- Repeated periodic reports enable differencing.
- Analytical methods and inference models improve.
- Outputs move from internal dashboards to public downloads.
- Raw source/processor leaks increase linkage power.

### Reassessment Triggers

| Change | Impact |
| --- | --- |
| Audience expands | Threat model and release criteria need review |
| New fields or finer granularity | Higher singling-out/linkage risk |
| Added joinable datasets | Opens correlation paths |
| Retention or purpose changes | Requires updating keep/share conditions |
| Repeated reports with new filters | Differencing/inference exposure |
| Source classification upgraded/changed | Re-evaluate derived outputs and ACLs |
| Re-identification attempt detected | Trigger security/privacy incident response |
| AI/model/provider changes | Audit uses, storage, training, and auxiliary sources |

**One approval never grants carte blanche for all future copies.** Especially for public releases, recalling downloaded files is rarely feasible—making pre-release controls critical.

## 26. Operational Metrics and Evidence

| Metric | Question |
| --- | --- |
| `anonymization_rule_coverage` | How many outputs/assets have rules, owners, purposes, reviews? |
| `source_retention_alignment_rate` | Do sources have triggers and lifecycles aligned with outputs? |
| `outputs_pending_risk_review` | How many candidates await release qualification? |
| `failed_direct_identifier_checks` | How many outputs carry direct identifiers outside contracts? |
| `quasi_identifier_risk_findings` | How many rare-group/linkability issues appeared? |
| `unauthorized_reidentification_attempts` | Signals of out-of-scope access/joins? |
| `schema_or_audience_drift_events` | Changes requiring rule reassessment? |
| `raw_staging_cleanup_lag` | How long raw data lingers in staging post-need? |
| `mapping_retention_overdue` | Mappings/vaults kept past policy? |
| `processor_deletion_ack_pending` | Recipients lacking copy-handling confirmation? |
| `backup_restore_reintroductions` | Restores bringing expired raw data back to live service? |
| `released_output_reassessment_age` | Time since outputs were reviewed after context shifts? |
| `downstream_sensitive_egress_attempts` | Attempts sending raw/pseudonymized data outside contract? |
| `privacy_audit_payload_leaks` | Audits/logs capturing raw sources or secrets? |

Audits should record **asset IDs, policy versions, transform versions, validation outcomes, reviewers, recipients, scopes, timestamps, and exceptions**. Never copy raw sources or full before/after rows into audits just to prove transformation.

### Example Audit Metadata

```yaml
anonymization_audit_event:
  event_id: ANON-AUDIT-EXAMPLE-001
  output_asset_ref: SUPPORT-TRENDS-AGGREGATE-EXAMPLE
  source_asset_ref: SUPPORT-CASES
  source_policy_ref: SUPPORT-CASE-RETENTION
  anonymization_rule_ref: ANON-SUPPORT-TRENDS-EXAMPLE-V1
  rule_version: 1
  transform_version: 2
  audience_ref: APPROVED-INTERNAL-ANALYTICS
  decision: APPROVED_WITH_DEFINED_SCOPE
  reviewed_by_role: privacy-and-data-governance
  review_evidence_ref: ANON-REVIEW-EXAMPLE-001
  source_cleanup_state: PENDING_PER_RETENTION
  mapping_cleanup_state: NOT_APPLICABLE
  processor_copies_state: REVIEW_REQUIRED
  raw_data_logged: false
  release_state: NOT_YET_RELEASED
```

`APPROVED_WITH_DEFINED_SCOPE` and `NOT_YET_RELEASED` emphasize that **reviewer approval** and **actual dispatch** are separate steps. Self-written metadata fields never prove anonymization without validation and real enforcement.

## 27. Rollout Roadmap on Live Systems

Organizations holding historical data should roll out in phases, avoiding flipping whole datasets to "anonymous" overnight or wiping obligated records.

1. **Inventory:** map sources, data categories, labels, owners, purposes, retention, egress points, and copies.
2. **Pick high-value use cases:** start with reports truly needing only statistics rather than personal rows.
3. **Confirm bases:** verify output purposes and source retention statuses; legal/hold checks where needed.
4. **Threat model:** define audience, auxiliary sources, link/inference risks, pass criteria, reviewers.
5. **Design transforms:** projection, suppression, generalization, aggregation, or other vetted mechanisms.
6. **Segregate environments:** restricted staging, output contracts, egress enforcement, raw-free audits.
7. **Dry-run with authorized/test data:** measure row counts, rare groups, accuracy, and control gaps.
8. **Validate candidates:** check identifiers, schemas, text/file outputs, multi-release inference, recipient linkage.
9. **Pre-release approval:** reviewer approves exact version, purpose, recipients, and scope.
10. **Controlled release:** deliver to exact target, track versions, expiry, access; prevent accidental public opening.
11. **Clean sources/mappings/copies:** apply retention/holds; delete/restrict; reconcile logs, indexes, backups, processors.
12. **Monitor and review:** catch schema drift, audience changes, new releases, and re-identification incidents.

### Migrating from Pseudonymized to Truly Reduced-Identifiability Outputs

If a data mart currently uses a stable `customer_hash`:

- Never rename the field `anonymous_id` and declare victory.
- Check whether reports genuinely need **per-person identifiers**.
- If only counts/trends are needed, aggregate instead of outputting record rows.
- Assess risks prior to publication, including cross-report matching.
- Revoke raw mart access; handle hashed exports/caches per retention.
- For mappings/keys still needed operationally, separate permissions and durations; **never treat hashes as anonymous** just because the mapping lives in another DB.

## 28. When Anonymization Criteria Cannot Be Met: Options

Not every dataset can be anonymized while staying useful. A list of rare events with exact times and locations may resist safe publication.

Options include:

- **Do not export**; use restricted sources internally under proper permissions.
- Publish only **broader aggregates** after review.
- **Drop rare details** or suppress non-qualifying groups, noting analytical impact.
- Consider **quantitatively bounded statistical protection** where expertise permits.
- **Delete** once purposes and obligations end.
- **Retain restricted** while valid purposes remain without meeting release thresholds.
- Shift testing/algorithm work to **synthetic data** where only structural realism is needed.

Never **force k-anonymity by distorting data meaning** and feeding corrupted metrics into vital business decisions. Document accuracy loss, suppression, and potential bias.

### The Myth of "Once Anonymous, Keep Forever"

Even outputs assessed as reduced-identifiability carry **owners, purposes, access rules, retention, and review triggers**. Labeling something "anonymous" never erases source obligations, authorizes unrestricted recipient reuse, or makes environmental changes irrelevant.

## 29. Suspected Re-Identification or Unsafe Output Incidents

When an output appears linkable back to individuals:

1. **Log the incident** and identify output versions, sources, recipients, and egress points.
2. **Pause new sharing/releases** or restrict endpoints matching impact and permissions.
3. **Evaluate actual technical risk:** singling out, linkability, inference, auxiliary data.
4. **Audit access and activity**, avoiding unauthorized identification queries just to prove risk.
5. **Reconcile dispatched copies** and notice/recall obligations per policy and requirements.
6. **Tighten rules:** aggregation level, suppression, audiences, query controls, or retire output.
7. **Review raw retention** and derived copies; avoid spawning extra sensitive copies during investigation.
8. **Report scoped outcomes:** where blocked, what stays pending, what cannot be recalled.
9. **Update threat models and tests** to prevent recurrence.
10. **Monitor post-remediation** as new audiences/datasets/versions appear.

This is an illustrative workflow, not a replacement for organizational incident response and legal duties. Unverified suspicions should not be prematurely declared confirmed breaches, nor brushed aside to keep publishing while material risks go unassessed.

## 30. Common Design Mistakes

1. **Dropping only name/email and calling it anonymous**, ignoring quasi-identifiers.
2. **Using `SHA-256(email)` as an anonymous ID**, forgetting dictionaries and linkability.
3. **Keeping token mappings forever** while publishing outputs as unlinkable.
4. **Calling encryption anonymization** when recipients hold decryption keys.
5. **Checking only small-group `COUNT`**, ignoring differencing across multiple reports.
6. **Picking `k=5` as a universal legal threshold** with no threat model.
7. **Counting rows instead of people** when individuals span multiple records.
8. **Ignoring *l*-diversity/homogeneity**, exposing shared sensitive attributes.
9. **Adding uncalibrated random noise** and claiming differential privacy.
10. **Neglecting privacy budgets** across repeated dashboard queries.
11. **Transforming after sending raw data to vendors** instead of minimizing pre-egress.
12. **Leaving free-text/JSON blobs unconstrained**, letting PII slip past detectors.
13. **Covering PDFs with rectangles**, leaving underlying text copyable.
14. **Trusting OCR/AI summaries to strip all identifiers** without checking outputs.
15. **Assuming embeddings are inherently anonymous**, ignoring membership/linkage.
16. **Auto-marking outputs `PUBLIC`** without reviewing classification and audience.
17. **Enforcing retention expiry while keeping raw staging** indefinitely.
18. **Deleting only sources**, forgetting backups, logs, BI, RAG, exports, processors.
19. **Deleting sources under holds/obligations**, destroying required evidence.
20. **Using source retention obligations to retain all exports**, inflating redundant data.
21. **Lacking approvers**, letting developers self-certify jobs as "anonymized."
22. **Failing to version rules/sources/outputs**, making decisions irreproducible.
23. **Ignoring recipient auxiliary data**, releasing linkable outputs.
24. **Skipping reassessment when audiences widen**, stretching internal approvals to public.
25. **Keeping "anonymous" outputs forever** without distinct purposes or retention.
26. **Ignoring quality degradation post-suppression**, producing biased reports.
27. **Logging raw before/after rows in audits**, spawning hard-to-delete sensitive copies.
28. **Leaving ad-hoc queries unconstrained**, enabling repeated filtering inference.
29. **Confusing pseudonymized with anonymized**, relaxing access controls prematurely.
30. **Reporting all copies deleted when only primary passed**, hiding pending copies.
31. **Failing to reapply policies post-restore**, re-exporting expired raw data.
32. **Generating synthetic data carelessly**, memorizing real individual details.
33. **Confusing deletion with anonymization**, producing unneeded outputs when deletion suffices.
34. **Treating one review as a permanent guarantee**, ignoring new techniques/datasets.

## 31. Comprehensive Exercise: Retention and Anonymization for a Support Platform

A commerce and support system holds these assets:

- **A — `customer_profile`:** full name, email, address, phone, account ID.
- **B — `support_cases`:** ticket, timestamps, agent, tenant, free-text body, status.
- **C — `identity_document`:** document images used for special verification.
- **D — `identity_ocr_text`:** extracted text containing ID numbers.
- **E — `verification_status`:** final outcome of an approved workflow.
- **F — `weekly_support_report`:** weekly/region/age-band report currently holding `customer_hash`.
- **G — `data_warehouse` and CSV exports:** raw A+B+E dumps from years ago.
- **H — `rag_chunks` and embeddings:** generated from tickets and OCR text.
- **I — `logs/backups/tests`:** raw requests and production snapshots.
- **J — OCR/BI processors:** external recipients with separate inputs/outputs and retention.

Business owners note that operational purposes ended for several completed tickets. BI only needs weekly resolved ticket trends by issue category. Output F uses deterministic email hashes; several cells contain 1–2 people. A data scientist requests exact birthdates and addresses for "deep analysis." Some tickets carry defined retention obligations while others retain zero purpose/obligation; backups hold pre-deletion copies.

### Tasks

1. Build an **asset/purpose/retention matrix** for A–J, separating retained sources, deleted sources, and independent-purpose outputs.
2. Identify direct identifiers, quasi-identifiers, sensitive fields, and stable linkage keys; explain why `customer_hash` is not anonymous.
3. Design an **anonymization rule YAML** for a trend-only report covering owner, trigger, transforms, recipients, tests, and output retention.
4. Propose an **aggregated** output; explain handling for 1–2 person groups, overly granular dates/areas, and differencing across releases.
5. Distinguish what **k-anonymity** catches vs. misses, covering homogeneity and auxiliary data.
6. Explain when **differential privacy** merits consideration and non-negotiable implementation conditions.
7. Design threat-model-based release gates; explain why internal BI approval cannot authorize public release.
8. Plan raw handling across A/B/C/D/G/H/I/J covering retention, access, obligations, lineage, processor copies, and backup restores.
9. Write three positive tests, six negative tests, and two tests covering permissions/restores or recipient drift.
10. Propose audits/metrics tracking candidates, approvals, source deletions, and pending copies without raw values.

### Guided Answers

| Asset | Direction | Notes |
| --- | --- | --- |
| **A — Profile** | Keep/delete per account purpose and linked obligations | Do not retain just because F needs statistics |
| **B — Tickets** | Classify by state, purpose, retention/holds | Free text may hide out-of-schema PII |
| **C — Images** | Keep narrowly while needed, otherwise process per policy | Never put photos in reports |
| **D — OCR** | Keep strictly for substantiated verification activity | Deleting source photos does not wipe OCR |
| **E — Status** | Derived asset with separate retention/need-to-know | Usable for aggregation without individual exports |
| **F — Report** | Drop stable hashes; use broad groups/aggregates under review | Small groups/differencing remain risks |
| **G — Warehouse/exports** | Inventory old raw dumps, restrict access, process per retention | Do not fix only dashboards |
| **H — RAG** | ACLs, lineage, source versions, delete/invalidate | Embeddings are not anonymous by default |
| **I — Logs/backups/tests** | Stop raw logs, use synthetic tests, backup/restore reconciliation | Never promise instant wipe across snapshots |
| **J — Processors** | Verify scopes, contracts, retention, delete/return, evidence | Never label processor-held copies anonymous |

**Three positive tests:** aggregated output lacks direct identifiers; owner and reviewer approve exact version/purpose/recipient post-risk review; expired-purpose sources lacking holds follow scoped retention.

**Eight negative tests:** hashed email accepted as anonymous; size-1 group published; PDF retains text layer; repeated filters deduce an individual; raw RAG chunk leaks into report; dataset join re-identifies; aggregate-view role reads raw source endpoint; processor holds raw copies outside evaluated scope.

**Drift test:** internally approved report routed to public download triggers fresh review. **Restore test:** backup reviving expired raw data reapplies deletion/access policies prior to serving and avoids regenerating stale exports.

### Self-Check Questions

- Does removing `name` and `email` automatically make a dataset anonymous?
- Can deterministic hashing of identical inputs link records across tables?
- Does a group of *k* records guarantee *k* distinct individuals?
- Does meeting *k*-anonymity completely eliminate sensitive-attribute inference?
- Does adding random noise automatically equal differential privacy?
- Can an aggregated output still expose an individual via differencing?
- Is an internally approved output automatically safe to make public?
- Does deleting raw primary records prove backups/processors/RAG no longer hold raw data?
- Must every dataset reaching retention expiry be converted into a permanent "anonymous" store?

**Answers:** Questions 1, 3, 4, 5, 7, 8, and 9 are **no**; questions 2 and 6 are **yes/potentially** (deterministic hashes link records; differencing two aggregates reveals individual contributions). Thus anonymization guarantees must never rely on a single transformation or check. Decisions require **purpose, context, auxiliary sources, recipients, transforms, validation, and per-copy lifecycles**.

## Key Takeaways

**Anonymization rules are controlled decisions about creating and using reduced-identifiability outputs aligned with retention**, never a script dropping names or flipping labels to `PUBLIC`. Before transforming, establish **sources, purposes, owners, classification, identifier/quasi-identifier classes, recipients, and copies**. Afterward, evaluate **singling out, linkability, and inference**, accounting for rare groups, differencing queries, auxiliary data, and the limits of *k*-anonymity or chosen statistical methods. Release **strictly the approved output version, recipient, and purpose**, while handling raw sources, mappings, logs, caches, backups, processors, and AI/RAG under independent retention and access rules. Where no output basis exists or required anonymization criteria cannot be proven, **deleting or retaining narrowly under valid obligations** beats applying an unsubstantiated "anonymous" label.
