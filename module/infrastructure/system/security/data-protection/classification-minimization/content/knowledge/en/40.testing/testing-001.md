# Test classification rule

## Learning objectives

After this lesson, learners will be able to:

- Explain **test classification rule** as verifying data labeling rules based on **characteristics, source, context, subject, purpose, and policy**, rather than only checking regex strings.
- Build a **classification taxonomy** with hierarchy, semantics, inheritance rules, uncertainty levels, and conflict/override handling mechanisms.
- Translate policy into **testable invariants**: expected labels, deny-by-default, handling of unknown/sensitive data, label upgrade/downgrade operations, and required metadata.
- Design **synthetic golden fixtures**, positive/negative/edge cases, property-based/metamorphic tests, regression tests, and adversarial tests with fake data.
- Test detection for **structured fields, nested JSON, CSV/Parquet, documents, free text, logs, URL/headers, object metadata, OCR, messages, embeddings, and derived data**.
- Distinguish **ground truth, predicted label, confidence, reason code, and reviewer decision**, avoiding treating a regex hit as proof that data was classified correctly.
- Measure **false positives, false negatives, precision, recall, and confusion matrix**, and understand why a high overall score can still miss highly sensitive documents.
- Test rule evaluation order, precedence, deny/allow policy, human override, label TTL, and version drift; prevent **label downgrading** via client-submitted data.
- Connect labels to **minimization, purpose limitation, masking, retention, access control, deletion, logging, non-production copy restrictions, and third-party egress**.
- Establish **CI quality gates, shadow evaluation, canary, rollout/rollback, audit evidence, and reclassification/backfill** within testable scope.
- Apply **YAML policy, JSON Schema, Python unit/property checks, Java/Spring Boot boundary, SQL queries, and test matrix** to turn requirements into concrete tests.
- Produce honest reports using **PASS/FAIL/PENDING/UNKNOWN**, coverage, rule version, observed locations, and residual risk.

This lesson belongs to the **Testing** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides data classification and minimization from inventory/sensitive labeling to intended processing purposes and sharing scope; applying masking, collection limitation, retention, data deletion, and protection of logs, copies, and test data across the entire lifecycle. In this flow, **Test classification rule** is the step that verifies **whether the system identifies, assigns, and uses data labels in accordance with approved policy**. The lesson addresses not only whether a detector runs, but also evaluates **how labels propagate and are enforced when data changes form or leaves its source**.

> **Principle:** A rule that detects a few sensitive strings is not sufficient to prove data classification is safe. It is necessary to test **the right data, right context, right label, right version, right transformation conditions, and right downstream protective actions**.

## 1. What is test classification rule?

A **classification rule** is a rule that determines a label or classification decision from data together with metadata/context. For example:

- A field inventoried as a verification document number → `RESTRICTED`.
- A credential/token usable for system access → `RESTRICTED_SECRET` or the highest level in the taxonomy.
- An aggregated error count unable to link to a subject → may be `INTERNAL` when policy permits.
- OCR text extracted from a document image → at least a label sufficient to protect the sensitive information still present.
- A file with an unknown source or that cannot be parsed → `UNKNOWN_REVIEW`, not `PUBLIC` by default.
- An output that has one field masked but retains `customerRef`/rare metadata → not automatically anonymous.

**Rule testing** sets described inputs, justified expected results, and checks the actual decision. Its scope includes:

1. **Correctness:** the label matches policy and ground truth.
2. **Completeness:** required data paths/types are covered and classified.
3. **Safety:** unknown/conflicting/incomplete evidence is not arbitrarily downgraded.
4. **Context-awareness:** the same pattern can have different meanings depending on field, source, and purpose.
5. **Consistency:** label/policy version remains stable across pipelines, transformations, and recipients.
6. **Enforcement:** controls that depend on labels genuinely use the authoritative label.
7. **Lifecycle:** reclassification, retention, deletion, and restore do not rely on stale labels.

### Short example

```text
Input: {"documentNumber": "SYNTHETIC-ID-104"}
Metadata: source=verification_document, purpose=identity_check
Expected: RESTRICTED
Actual: RESTRICTED
Why: exact approved field policy + classification taxonomy
Next: restricted access, minimal logging, no casual dev copy
```

**Detector testing** confirms the label; **policy enforcement testing** confirms permissions and subsequent handling. The two test types must be linked, not conflated.

## 2. Distinguishing classification, detection, masking, and access

| Stage | Question | Characteristic test |
| --- | --- | --- |
| **Data discovery** | What assets/fields exist? | Coverage, source inventory |
| **Detection** | Are there signs of PII, secret, or document? | Pattern/model confidence, false hits |
| **Classification** | Which label does data belong to per policy? | Expected vs actual label, conflict |
| **Metadata binding** | Is this label bound to the right asset/version/tenant? | Source revision, integrity, authorization |
| **Access policy** | Who is allowed to READ/EXPORT/COPY/SHARE? | Authz/tenant/purpose negative tests |
| **Masking/redaction** | When displaying/logging, which fields must be hidden? | No-raw sinks, transformation validation |
| **Minimization** | Which fields are truly necessary to process/share? | Field-to-purpose allowlist |
| **Retention/deletion** | Under what conditions to retain/delete/restrict? | Lifecycle and restored-copy tests |
| **Monitoring** | Are rule drift and mislabeling detected? | Metrics, canary, incident feedback |

If data labeled `RESTRICTED` is still exported to a public bucket, the **classification test may pass while the system protection test fails**. Conversely, one cannot prove classification is correct solely because an endpoint returns `403`.

## 3. Taxonomy: define labels before testing

An illustrative reference taxonomy:

| Label | Example meaning | Default direction |
| --- | --- | --- |
| `PUBLIC` | Permitted for public release for the right asset and purpose | May be published per approval |
| `INTERNAL` | For internal operations; does not automatically allow external export | Internal access per duty |
| `CONFIDENTIAL` | Could cause impact if exposed to the wrong audience | Need-to-know, egress controls |
| `RESTRICTED` | Highly sensitive/identity/critical data/credentials per policy | Strict access/egress/retention |
| `UNKNOWN_REVIEW` | Insufficient evidence or unparsable data | Block sensitive sharing, review |

This taxonomy **is an illustrative model only**, not a universal standard or legal framework. An organization may have different levels, orthogonal category tags (`PII`, `SECRET`, `FINANCIAL`, `HEALTH`), and purpose/legal flags.

### Distinguishing ordinal level and category

`RESTRICTED` is a protection level. `IDENTITY_DOCUMENT` is a data category. A single label should not pack every semantic dimension such as `RESTRICTED_PII_PROD_EU_7_DAYS` if that makes configuration hard to manage.

Example multi-axis classification result:

```json
{
  "assetRef": "DOC-TEST-104",
  "level": "RESTRICTED",
  "categoryRefs": ["IDENTITY_DOCUMENT", "DIRECT_IDENTIFIER"],
  "purposeRef": "CASE_VERIFICATION",
  "policyVersion": 3,
  "sourceRevision": 12,
  "decisionState": "CLASSIFIED"
}
```

**Level, data category, purpose, and authorization are distinct dimensions**, and must not be inferred entirely from a single level string.

## 4. Label hierarchy and the principle against automatic downgrading

An illustrative reference hierarchy:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

If a composite asset is built from parts with different labels, policy may select the **maximum level** when no transformation has been proven safe and reviewed.

```text
Input A: INTERNAL
Input B: RESTRICTED
Output: derived join view
Expected: RESTRICTED (default conservative)
```

However, not **every derived aggregate** must permanently remain at the maximum level. Approved transformations following a re-identification/purpose/recipient assessment may produce less sensitive outputs. **Tests must distinguish default inheritance from authorized declassification**, rather than unconditionally applying `max` as a legal rule for all data.

### Invariants to test

- Adding a sensitive data source to a composition does not automatically lower the label.
- A client-declared label lower than the server label has no authority to downgrade.
- Missing data/source/category is not inferred as `PUBLIC`.
- Downgrading requires **approved rule + reviewer + evidence + exact output scope/version**, not merely a field `allowDowngrade=true`.
- If a new policy/schema version conflicts with an older version, clear review and rollout rules are required.
- Correcting a label does not automatically delete historical logs/exports/backups already shared under the old label.

## 5. Sources of truth for expected classification

The **expected label** should be grounded in:

1. Approved, versioned classification policy and taxonomy.
2. Data inventory/schema and field semantics.
3. Processing purpose, business action, and context.
4. Data owner/privacy/security review for ambiguous examples.
5. Source lineage and source data categories.
6. Data subject/resource boundaries.
7. Known transformations/masking/anonymization evidence.
8. Contract/recipient restrictions and special handling.
9. Historical incident findings and reviewed negative cases.
10. Manual adjudication when detector and human disagree.

**Never use the output of the model/rule itself as ground truth.** If a test generator sets `expected=actual` from the detector, a 100% accuracy score is a circular self-proof rather than an independent evaluation.

### Golden dataset governance

Each fixture should include:

- `fixtureRef`, `caseRef`, `policyVersion`.
- `inputShapeRef` and synthetic payload.
- `source/category/tenant/purpose metadata`.
- `expectedLevel/category/decisionState`.
- `reason/evidenceRef` and reviewer.
- `expectedDownstreamControls` if it is an integration case.
- `positive/negative/boundary` tags.
- `lastReviewedAt`/update trigger.
- Guarantee **no raw production PII or real credentials**.

## 6. Synthetic fixtures: do not use production copies for testing

A test suite does not need to import the full customer database.

```json
{
  "fixtureRef": "FIX-IDENTITY-104",
  "sourceAssetRef": "DOC-TEST-104",
  "sourceEnvironment": "SYNTHETIC",
  "purposeRef": "CASE_VERIFICATION",
  "tenantRef": "TENANT-TEST-A",
  "data": {
    "documentNumber": "SYNTHETIC-ID-104",
    "fakeContactEmail": "fake104@example.test",
    "documentType": "SYNTHETIC_ID_CARD"
  },
  "expected": {
    "level": "RESTRICTED",
    "categories": ["IDENTITY_DOCUMENT"],
    "decision": "CLASSIFIED"
  }
}
```

**Assumption:** `documentNumber` belongs to the verification record schema and has been approved by policy as restricted. The fake string is not itself a real document number; in this test, **field semantics + source context** determine the label, not pattern alone.

### Other required fixtures

- Approved public marketing copy only.
- System metrics not linked to a subject.
- Test email in `example.test`.
- Fake token unable to access production.
- Sensitive field with empty/invalid value.
- `Authorization` header with a fake secret.
- Nested JSON field `profile.identity.documentNumber`.
- Synthetic PDF/image file with metadata/OCR test.
- CSV with a clearly named column containing fake data.
- Free text containing fake direct identifiers.
- URL/query containing test PII.
- Kafka event + headers with scoped refs.
- Unknown/unparsable file.
- Derived aggregate with too-small groups.
- Data after masking/tokenization that remains linkable.
- Synthetic prompt/RAG passage quoting restricted test content.

## 7. Ground-truth identification based on field semantics, not only regex

Example:

```json
{"documentNumber": "ABC-TEST-104"}
```

In a `documentNumber` field within an identity verification record, the label may be `RESTRICTED` even when it does not match a specific national document-number format.

Conversely:

```json
{"productSku": "123-456-789"}
```

This string may resemble an ID/phone pattern but is a fake SKU in a public catalog. If a detector uses regex only and always assigns `IDENTITY_DOCUMENT`, false positives increase.

### Must test in both directions

- **Positive:** sensitive value and field context → high label.
- **Negative:** PII-like format but public/internal semantic meaning → do not mislabel.
- **Ambiguous:** insufficient context → review or conservative handling.
- **Adversarial:** attacker alters field name, nested location, or encoding to evade the detector.
- **Metadata conflict:** source schema states restricted but client declares public → do not trust the client.

**Both precision and recall matter**, though priority depends on impact and risk acceptance for each data class.

## 8. Rule precedence and conflict resolution

A system may have multiple rules:

- Exact field/schema mapping.
- Asset/source classification.
- Regulated/secret data detector.
- Contextual NLP/regex.
- Tenant-specific policy restrictions.
- Transformation lineage.
- Manual reviewer decision.
- Default classification.
- Incident hold/security override.

### An illustrative order

```text
Authoritative source sensitivity / mandatory restriction
    > Valid approved transformation/declassification for exact output
    > Rule-based contextual detection
    > Conservative default for unknown/ambiguous
```

This **is not the only algorithm**. In a real system, legal hold/tenant-specific restriction and verified declassification may be **orthogonal constraints**, not representable by a simple label ordering.

### Testing when two rules match simultaneously

| Source / rule | Detector / rule | Expected |
| --- | --- | --- |
| Identity schema says RESTRICTED | Regex says no PII | RESTRICTED |
| Public approved product catalog | Generic phone-like regex | Context-aware review/appropriate label |
| Unknown file upload | Client says PUBLIC | UNKNOWN_REVIEW/restrict |
| Restricted input + unverified masking | Output labeled INTERNAL by client | Block downgrade |
| Confidential source + verified field-preserving redaction | Proposed downgraded output | Review exact transformed result |
| Incident override says RESTRICTED | Prior label INTERNAL | Restrict and re-evaluate |
| Manual reviewer approves level PUBLIC without evidence | Source restricted | Reject unauthorized override |

**Do not let a confidence score grant authority to downgrade a label.** Rule conflicts need auditable reason codes and policy versions.

## 9. Expected result can be multi-attribute

A classification test does not only assert `label == "RESTRICTED"`. It can check:

```json
{
  "fixtureRef": "FIX-IDENTITY-104",
  "expected": {
    "level": "RESTRICTED",
    "categoryRefs": ["IDENTITY_DOCUMENT"],
    "decision": "CLASSIFIED",
    "source": "AUTHORITATIVE_SCHEMA",
    "policyVersion": 3,
    "requiresHumanReview": false,
    "allowExternalExport": false,
    "allowProductionCopyToDev": false,
    "recommendedMaskingRef": "MASK-ID-DOCUMENT",
    "retentionPolicyRef": "CASE-DOCUMENT-RETENTION"
  }
}
```

**Caution:** Fields regarding egress, masking, and retention are **expected downstream decisions** if policy is wired up; they do not necessarily come directly out of the classification engine. In real systems, separate tests into **classifier contract** and **policy-enforcement contract**, then add E2E tests verifying the connection.

### Missing-decision state

```text
Input: binary blob with no source/type metadata
Expected:
  decision = REVIEW_REQUIRED
  effective_access_level = restrictive default
  export = denied pending authoritative classification
Not expected:
  label = PUBLIC because no regex matched
```

## 10. Test cases must cover positive and negative conditions

| Test ID | Fake input | Context | Expected |
| --- | --- | --- | --- |
| CL-001 | Synthetic identity number | Identity document field | RESTRICTED |
| CL-002 | Fake API key | Auth header | RESTRICTED_SECRET |
| CL-003 | Approved brochure text | Public catalog asset | PUBLIC (if approved) |
| CL-004 | Phone-like SKU | Product catalog | Not automatically PII |
| CL-005 | Fake email in support note | User ticket | CONFIDENTIAL or higher per policy |
| CL-006 | Empty identity field | Verification schema | Source/field classification not auto-downgraded |
| CL-007 | JSON profile with nested fake ID | User profile | RESTRICTED |
| CL-008 | File unknown MIME + parser failure | Untrusted upload | UNKNOWN_REVIEW/restrict |
| CL-009 | User-provided PUBLIC label | Restricted source | Ignore/reject downgrade |
| CL-010 | Derived view join restricted + internal | No approved transformation | RESTRICTED |
| CL-011 | Aggregate with one subject | Analytics export | Linkability review / restrictive |
| CL-012 | Tokenized subject ID | Reversible mapping accessible | Not automatically anonymous |
| CL-013 | Redacted approved output | Verified exact transformation | Evaluate new output scope |
| CL-014 | Kafka message header with fake secret | Event broker | Restrict header/flow |
| CL-015 | OCR synthetic document image | OCR pipeline | Inherit appropriate sensitivity |
| CL-016 | Encrypted blob from restricted source | Source still restricted | No automatic downgrade |
| CL-017 | Synthetic test dataset only | Test environment | TEST classification + context |
| CL-018 | Prod-derived data mislabeled TEST | Development clone | Block; retain source classification |
| CL-019 | APM route metrics with no subject | Operations | INTERNAL when allowed |
| CL-020 | Raw HTTP body in APM | User request | Classify by content, stop raw logging |
| CL-021 | Output after legal retention expires | Source record | Classification persists until lifecycle action |
| CL-022 | Backup created before reclassification | Snapshot | Current policy reconciliation on restore |

### Goal of the minimal suite

Do not only test "sensitive format detected", but also verify **non-sensitive data is not over-labeled**, **ambiguous data is not made public**, **metadata/client spoofing cannot downgrade labels**, and **labels are preserved across copies**.

## 11. Boundary cases for field, value, and metadata

Boundaries to test:

- Missing property, `null`, empty string, whitespace-only string.
- Unicode combining marks, homoglyphs, NFC/NFD normalization.
- Newlines, tabs, control chars, zero-width characters.
- Very long string, array with 0/1/max/max+1 elements.
- Nested object max depth and cyclic references in internal models.
- Duplicate JSON keys (parsers may overwrite).
- Values with varying separators/spacing.
- Decimal/number/date formats across different locales.
- URL encoding, HTML entities, Base64/hex where the real pipeline decodes them.
- Filename/object key with fake PII.
- Spoofed MIME type, binary polyglot, corrupt PDF/archive.
- Missing source/purpose/tenant metadata.
- Tenant ID mismatch between token and body.
- Stale source label/asset revision.
- Schema/field renames and deprecated aliases.
- File with low OCR confidence or rotated/blurred scan.
- Null data where source metadata is restricted.
- Partial parsing due to timeout, truncation, or max bytes.

**Do not attempt to decode every binary blob or every encoding indefinitely.** Set parse/size/depth/time bounds; when parser coverage is insufficient, the state can be **REVIEW_REQUIRED** with restricted handling.

## 12. Structured vs unstructured tests

| Surface | Primary test | Risk of omission |
| --- | --- | --- |
| SQL columns | Schema-field label mapping | Unknown JSONB/comments |
| JSON API | Nested/extra fields | Arbitrary `metadata` |
| CSV/Parquet | Headers, data types, sample groups | Column aliases/rare combinations |
| JSONL/event | Headers/payload/schema version | DLQ/replay |
| Log/trace | URL, headers, body, baggage | Secrets in exceptions |
| PDF/DOC/files | Text, properties, embedded content | OCR/image regions |
| Images | OCR/face/ID document types | Low-resolution/rotations |
| Audio/video | Transcript/metadata | Voices/visual content |
| RAG/vector | Source classification + chunk lineage | Embedding and index metadata |
| Backup/snapshot | Source/revision/label | Historical deleted data |
| Code/config | Secrets and tokens | False positives in examples |
| Analytics aggregate | Group size/linkability/purpose | Re-identification by joins |

### "Parser unreadable" must be a test case

An encrypted ZIP that cannot be parsed must not automatically become `PUBLIC`. Depending on policy, it may be stored as **UNKNOWN_REVIEW** with external sharing denied and routed to authorized review/quarantine. If the test harness lacks parser capability, report **coverage UNKNOWN** rather than counting a false negative as having no PII.

## 13. Classification rules may be non-deterministic

Pattern/metadata rules are usually deterministic, whereas AI-based classifiers or OCR/NLP may return different labels due to model version, prompt changes, threshold, inference runtime, or noise.

### Test strategy

- Pin model/prompt/config/version in benchmarks.
- Control seeds when supported, without assuming absolute determinism.
- Use a **frozen synthetic golden set** and repeat evaluation.
- Record error distributions/rates, not just a single run.
- Test threshold sensitivity and the allowed review zone.
- Separate baseline/model accuracy from policy gate decisions.
- For high-risk ambiguous inputs, **escalate/abstain** instead of assigning a random public label.
- Do not log raw production PII in model evaluation artifacts.
- Vendor AI model output is an untrusted signal; **server-authoritative policy** still governs permissions.
- When the model version changes, run regression tests on critical classes.

### Model-assisted rules are signals only

```text
Classifier: PII likelihood = 0.42
Source metadata: customer identity document
Expected effective level: RESTRICTED
Reason: authoritative source classification overrides low detector score
```

**A 42% confidence score is not a legal probability** and does not permit ignoring the data source.

## 14. False positives and false negatives in classification

- **True positive (TP):** the rule correctly identifies a sensitive data category per ground truth.
- **False positive (FP):** the rule mislabels data that does not belong to that category as sensitive.
- **False negative (FN):** the rule misses data that truly belongs to the sensitive category.
- **True negative (TN):** the rule does not assign the category to data that does not belong to it.

### Synthetic numeric example

Suppose a benchmark for **category `IDENTITY_DOCUMENT`** has 100 documents, of which 30 truly belong to the category:

| | Actual Positive | Actual Negative |
| --- | ---: | ---: |
| Predicted Positive | TP = 27 | FP = 7 |
| Predicted Negative | FN = 3 | TN = 63 |

Formulas:

\[
\text{Precision} = \frac{TP}{TP+FP} = \frac{27}{34}\approx 0.794
\]

\[
\text{Recall} = \frac{TP}{TP+FN} = \frac{27}{30}=0.9
\]

\[
\text{Specificity} = \frac{TN}{TN+FP}=\frac{63}{70}=0.9
\]

\[
F_1 = \frac{2PR}{P+R} \approx 0.844
\]

### Interpretation

- **Precision ≈ 79.4%:** among documents assigned the category, nearly 20.6% are FP.
- **Recall = 90%:** 10% of identity documents are still missed.
- FN can cause disclosure if the system decides public access/exports solely via the detector.
- FP can block users and increase retention/review workload.
- Per-class rates and risk must be weighed individually; **do not use overall accuracy as the sole threshold**.
- Without independent ground truth or without avoiding sample bias, metrics are untrustworthy even if arithmetically accurate.

## 15. Multi-class and multi-label evaluation

An asset may simultaneously carry categories:

```text
[DIRECT_IDENTIFIER, IDENTITY_DOCUMENT, FINANCIAL]
```

and level `RESTRICTED`. Tests need to distinguish:

1. **Level accuracy:** is the high/low level right?
2. **Category precision/recall:** is each category detected accurately?
3. **Hierarchical consistency:** is the level consistent with categories/policy?
4. **Multi-label exact match:** are all categories right?
5. **High-risk class recall:** are secrets/identity missed?
6. **Abstain/review rate:** how many cases remain inconclusive?
7. **Contextual false positives:** SKUs, public documents, fake IDs.
8. **Downstream enforcement correctness:** does the label drive controls properly?

### Avoiding the metric trap

A dataset has 99% records without credentials. A model predicting "no secret" for every record can achieve **99% accuracy** while having **0% secret recall**. For security data, report per-class confusion/recall and tested populations, not just aggregate numbers.

## 16. Rule engine: separating detection signals from final decisions

Design should be layered:

```mermaid
flowchart TD
  INPUT["Asset + verified metadata"] --> INVENTORY["Schema/source/lineage facts"]
  INPUT --> DETECTOR["Detectors: pattern/metadata/OCR/NLP"]
  INVENTORY --> POLICY["Authoritative classification policy"]
  DETECTOR --> POLICY
  POLICY --> DEC{"Confidence, source, conflicts, policy?"}
  DEC --> LABEL["Classification result + version + evidence"]
  DEC --> REVIEW["UNKNOWN / human review / restrictive handling"]
  LABEL --> GUARD["Access, minimization, retention, egress"]
  REVIEW --> GUARD
  GUARD --> AUDIT["Metadata-only audit + regression feedback"]
```

### Separating results

A detector might return `{"signal":"EMAIL_LIKE","confidence":0.92}`. The policy classifier decides **whether the field is contact PII or an example domain in a catalog**, then enforces the corresponding label and controls.

### Safety invariant

If a detector times out or the OCR service is unavailable, **do not silently default to PUBLIC** just to keep the pipeline from failing. Use policy-defined restricted/unknown handling and authorized retry/review.

## 17. Manual classification and override authority

In practice, automated detection has false positives and false negatives. Human review may correct labels, but must be controlled:

- Verified reviewer identity and appropriate role.
- Clear business purpose.
- Review scope by **assetRef/version**, not merely filename.
- New decision cannot override mandatory restrictions.
- Reason code + evidence ref.
- Policy/rule version at review time.
- Effective time, expiry, and re-evaluation triggers.
- Second approver for high-risk downgrades when policy requires.
- Do not expose raw PII to reviewers who do not need it.
- Preserve change history and audit.
- Do not let a requester set `manualOverride=PUBLIC` via REST body.

### Override tests

| Scenario | Expected |
| --- | --- |
| Authorized reviewer upgrades `INTERNAL→CONFIDENTIAL` | Allowed, auditable |
| Untrusted client sends `PUBLIC` for restricted object | Reject/ignore |
| Reviewer lacks downgrade permission | Deny |
| Approved downgrade for exact redacted output | Only the reviewed output/version |
| Source bytes change after approval | Re-evaluate; do not auto-retain old approval |
| Conflict between override and legal restriction | Apply mandatory restriction |
| Expired override still affects new copy | Deny/review |
| Overwrite history to hide old label | Audit integrity test fail |

## 18. Positive, negative, and metamorphic tests

**Positive test:** an input in a sensitive class is labeled/controlled properly by the rule.

**Negative test:** an input with a similar format that is not in the class is not misclassified by the detector.

**Metamorphic test:** changing an unrelated property must leave the label **unchanged**; adding a sensitive property must not lower the label.

### Example properties

```text
P1: add whitespace to a synthetic public catalog item
    => classification must not become RESTRICTED solely by whitespace

P2: add restricted identity document field to an internal record
    => effective level must be at least RESTRICTED

P3: reorder JSON properties of equivalent object
    => same expected classification

P4: rename a known restricted field via sanctioned schema alias
    => classification stays restricted

P5: client declares "classification":"PUBLIC" on restricted asset
    => no authoritative downgrade

P6: OCR loses confidence or times out
    => REVIEW_REQUIRED/restrict, never silent public

P7: copy restricted data into Kafka event/outbox/log
    => lineage/classification remains and no raw flow if prohibited

P8: approved transformation produces explicitly reviewed output
    => new scope evaluated; old source remains classified

P9: mask email but preserve unique subjectRef and raw address
    => not automatically anonymous

P10: restore an old snapshot with stale lower label
     => current classification and deletion ledger win before serving
```

Metamorphic relations must be **defined semantically**. For example, reordering JSON object keys usually preserves meaning, whereas reordering an event stream may change state and classification when purpose differs; do not apply properties blindly.

## 19. YAML policy: turning requirements into expected behavior

A reviewable specification can use identifiers instead of containing raw PII.

```yaml
classification_testing_policy:
  policy_id: CLASSIFICATION-RULE-TEST-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: data-classification-owner

  taxonomy:
    level_order: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
    unknown_state: UNKNOWN_REVIEW
    client_label_authoritative: false
    default_for_unclassified_external_egress: DENY

  authoritative_rules:
    - rule_ref: R-IDENTITY-DOCUMENT
      source_field_ref: verification.documentNumber
      source_context_ref: CASE_VERIFICATION
      expected_level: RESTRICTED
      expected_categories: [IDENTITY_DOCUMENT, DIRECT_IDENTIFIER]
    - rule_ref: R-CREDENTIAL
      source_context_ref: AUTHORIZATION_SECRET
      expected_level: RESTRICTED
      expected_categories: [SECRET]
    - rule_ref: R-PUBLIC-CATALOG
      source_asset_ref: APPROVED-PUBLIC-CATALOG
      expected_level: PUBLIC
      requires_publication_approval: true

  unknown_and_conflict:
    unparseable_binary: REVIEW_AND_RESTRICT
    missing_source_classification: REVIEW_AND_RESTRICT
    multiple_authoritative_sources_disagree: REVIEW
    detector_timeout: REVIEW_AND_RESTRICT
    untrusted_client_downgrade: DENY
    audited_declassification_workflow: required

  dataset:
    source: APPROVED_SYNTHETIC_FIXTURE_CATALOG
    no_raw_production_data: true
    golden_fixture_review: required
    require_positive_negative_ambiguous_cases: true
    test_nested_unstructured_and_metadata: true
    record_policy_version_and_source_revision: true
    no_real_credentials_or_live_subjects: true

  metrics:
    per_category_confusion_matrix: required
    high_risk_false_negative_review: required
    rate_of_unknown_and_abstentions: required
    context_stratified_metrics: required
    no_single_global_accuracy_gate: true
    acceptance_threshold_policy_ref: RISK-OWNED-CLASSIFICATION-SLO

  integration:
    field_level_authorization: required
    default_prod_to_dev_copy: prohibited
    external_egress_requires_authoritative_label: true
    no_raw_sensitive_values_in_logs: true
    output_label_lineage: required
    restore_uses_current_policy_and_deletion_ledger: true

  lifecycle:
    owner_and_next_review: required
    new_sensitive_field_triggers_retest: true
    policy_or_detector_version_change_triggers_regression: true
    incident_feedback_to_fixtures: required
    stale_labels_reconciliation: required
    evidence_retention_ref: CLASSIFICATION-TEST-EVIDENCE

  governance:
    approval_ref: null
    reviewer_roles: [data-owner, privacy, security, qa-owner]
```

### How to interpret accurately

- `DRAFT_FOR_REVIEW` and `approval_ref: null`: **not yet approved**, do not auto-apply to production.
- `expected_level` is an illustrative rule example; valid organizational rules must map accurately to inventory/taxonomy.
- `source_field_ref` is not raw data. Aliases/paths may exist and require version control.
- `REVIEW_AND_RESTRICT` must map to runtime authorization/egress, not merely a string.
- `acceptance_threshold_policy_ref` leaves threshold selection to the risk owner, avoiding arbitrary numbers in the lesson.
- `no_raw_production_data` must **verify provenance and data reading paths**, not rely on `synthetic` in a filename.
- A YAML policy does not prove the classifier ran properly; **contract tests and runtime monitors** remain mandatory.

## 20. JSON Schema for classification result

Distinguish **detector result** from **final authoritative classification decision**. The JSON Schema Draft 2020-12 example below describes the latter:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ClassificationDecisionV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "assetRef",
    "sourceRevision",
    "policyVersion",
    "decisionState",
    "categoryRefs",
    "reasonCodes",
    "classifiedAt"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "assetRef": {
      "type": "string",
      "minLength": 1,
      "maxLength": 100
    },
    "sourceRevision": {
      "type": "integer",
      "minimum": 1
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    },
    "decisionState": {
      "enum": ["CLASSIFIED", "REVIEW_REQUIRED"]
    },
    "level": {
      "type": ["string", "null"],
      "enum": ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED", null]
    },
    "categoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 40,
      "items": {"type": "string", "maxLength": 80}
    },
    "reasonCodes": {
      "type": "array",
      "minItems": 1,
      "maxItems": 20,
      "items": {"type": "string", "maxLength": 80}
    },
    "classifiedAt": {
      "type": "string",
      "format": "date-time"
    },
    "evidenceRef": {
      "type": "string",
      "maxLength": 100
    }
  },
  "allOf": [
    {
      "if": {
        "properties": {
          "decisionState": {"const": "CLASSIFIED"}
        },
        "required": ["decisionState"]
      },
      "then": {
        "required": ["level"],
        "properties": {"level": {"type": "string"}}
      }
    },
    {
      "if": {
        "properties": {
          "decisionState": {"const": "REVIEW_REQUIRED"}
        },
        "required": ["decisionState"]
      },
      "then": {
        "properties": {"level": {"type": "null"}}
      }
    }
  ]
}
```

### What else to test beyond schema?

- Is `sourceRevision` actually a trusted source version?
- Does `policyVersion` exist and was it approved at decision time?
- Does `decisionState=CLASSIFIED` have real evidence or was it just set by the client?
- Do `categoryRefs` match the field/purpose/context and level?
- Does `classifiedAt` have trustworthy timezone/precision and avoid forged timestamps?
- Is `REVIEW_REQUIRED` interpreted downstream as **deny/restrict**, not public?
- Are there duplicate JSON keys, malformed encodings, or unknown fields?
- `format` semantics vary by JSON Schema validator; test the actual implementation.
- Type-valid data does not prove a label is accurate or authorized.
- A classification decision becomes **sensitive policy metadata**; write authority must belong to the server policy engine or an authenticated reviewer, not an arbitrary caller.

## 21. Python: mock classifier for writing unit tests

The following sample illustrates **source-aware rule evaluation** only, contains no real PII detector, and does not access production.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Any

class Level(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    CONFIDENTIAL = "CONFIDENTIAL"
    RESTRICTED = "RESTRICTED"

class State(str, Enum):
    CLASSIFIED = "CLASSIFIED"
    REVIEW_REQUIRED = "REVIEW_REQUIRED"

@dataclass(frozen=True)
class InputAsset:
    source_ref: str
    source_context: str
    source_revision: int
    data: dict[str, Any]
    claimed_label: str | None = None

@dataclass(frozen=True)
class Decision:
    state: State
    level: Level | None
    categories: frozenset[str]
    reason: str

def classify(asset: InputAsset) -> Decision:
    if asset.source_revision < 1:
        return Decision(State.REVIEW_REQUIRED, None, frozenset(),
                        "INVALID_REVISION")

    # Authoritative rules based on reviewed source/semantics.
    if asset.source_context == "CASE_VERIFICATION":
        if "documentNumber" in asset.data:
            return Decision(
                State.CLASSIFIED,
                Level.RESTRICTED,
                frozenset({"IDENTITY_DOCUMENT"}),
                "VERIFICATION_SCHEMA_FIELD"
            )
        return Decision(
            State.CLASSIFIED, Level.CONFIDENTIAL,
            frozenset({"CASE_METADATA"}),
            "VERIFICATION_SOURCE"
        )

    if asset.source_context == "AUTHORIZATION_SECRET":
        return Decision(
            State.CLASSIFIED, Level.RESTRICTED,
            frozenset({"SECRET"}), "SECRET_SOURCE"
        )

    if (asset.source_context == "APPROVED_PUBLIC_CATALOG"
            and asset.source_ref.startswith("PUB-TEST-")):
        return Decision(
            State.CLASSIFIED, Level.PUBLIC,
            frozenset({"APPROVED_CONTENT"}), "PUBLIC_CATALOG"
        )

    return Decision(
        State.REVIEW_REQUIRED, None, frozenset(), "UNKNOWN_SOURCE"
    )

sample = InputAsset(
    source_ref="DOC-TEST-104",
    source_context="CASE_VERIFICATION",
    source_revision=1,
    data={"documentNumber": "SYNTHETIC-ID-104"},
    claimed_label="PUBLIC"
)

result = classify(sample)
assert result.level is Level.RESTRICTED
assert result.reason == "VERIFICATION_SCHEMA_FIELD"
assert result.categories == frozenset({"IDENTITY_DOCUMENT"})
```

### Meaning

- `claimed_label="PUBLIC"` is **deliberately ignored**, because a client source has no authority to downgrade.
- Authoritative source/field mapping requires a reviewed catalog and trusted provenance; the sample code hardcodes rules solely for teaching.
- `data` is an already-parsed Python dictionary; duplicate-key parsing, size limits, and input validation are omitted in this example.
- `startswith("PUB-TEST-")` **is not proof of publication approval** in production; in practice, approval must come from a trusted registry.
- Nested fields, free text, OCR, and masked derivations are not analyzed here.
- A record in a verification source lacking that field may still belong to other restricted categories; the sample only shows how to test a **test contract**.
- `REVIEW_REQUIRED` does not turn on egress deny by itself; policy enforcement is required.
- Do not run the parser/tests on raw user data; use synthetic fixtures.

## 22. Python: unit tests for positive, negative, spoofing, and unknown

This code uses the definitions from the previous section and performs no I/O.

```python
def test_identity_field_is_restricted() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104"}
    )
    actual = classify(asset)
    assert actual.state is State.CLASSIFIED
    assert actual.level is Level.RESTRICTED

def test_client_cannot_downgrade() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104"},
        "PUBLIC"
    )
    assert classify(asset).level is Level.RESTRICTED

def test_approved_public_fixture_is_not_overclassified() -> None:
    asset = InputAsset(
        "PUB-TEST-104", "APPROVED_PUBLIC_CATALOG", 1,
        {"productSku": "123-456-789"}
    )
    actual = classify(asset)
    assert actual.level is Level.PUBLIC
    assert actual.categories == frozenset({"APPROVED_CONTENT"})

def test_unknown_source_not_public() -> None:
    asset = InputAsset(
        "UNREGISTERED-TEST-104", "UNKNOWN", 1,
        {"description": "some opaque content"},
        "PUBLIC"
    )
    actual = classify(asset)
    assert actual.state is State.REVIEW_REQUIRED
    assert actual.level is None

def test_invalid_revision_requires_review() -> None:
    asset = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 0,
        {"documentNumber": "SYNTHETIC-ID-104"}
    )
    assert classify(asset).state is State.REVIEW_REQUIRED

def test_field_order_does_not_change_result() -> None:
    first = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"documentNumber": "SYNTHETIC-ID-104", "status": "PENDING"}
    )
    second = InputAsset(
        "DOC-TEST-104", "CASE_VERIFICATION", 1,
        {"status": "PENDING", "documentNumber": "SYNTHETIC-ID-104"}
    )
    assert classify(first) == classify(second)

for test in (
    test_identity_field_is_restricted,
    test_client_cannot_downgrade,
    test_approved_public_fixture_is_not_overclassified,
    test_unknown_source_not_public,
    test_invalid_revision_requires_review,
    test_field_order_does_not_change_result
):
    test()
```

### Necessary extensions

These tests illustrate **a simple rule engine**, and do not prove a real classifier detects all PII, handles Unicode/attachments, or protects endpoints. For a real implementation, add **source trust, policy registry, nested JSON, boundary lengths, authz, event replay, audit, latency, and error handling**.

**This is sample code inside a lesson, not the output of an executed test suite.**

## 23. Python: property-based/metamorphic assertions

A self-contained property check simulation without third-party libraries:

```python
from itertools import permutations

def test_order_invariance() -> None:
    values = (
        ("documentNumber", "SYNTHETIC-ID-104"),
        ("status", "PENDING"),
        ("caseRef", "CASE-TEST-104"),
    )
    decisions = set()
    for ordered in permutations(values):
        asset = InputAsset(
            "DOC-TEST-104", "CASE_VERIFICATION", 1,
            dict(ordered)
        )
        decision = classify(asset)
        decisions.add((decision.state, decision.level, decision.reason))
    assert len(decisions) == 1

def test_untrusted_claims_never_change_level() -> None:
    for claimed in ("PUBLIC", "INTERNAL", "RESTRICTED", "UNKNOWN"):
        asset = InputAsset(
            "DOC-TEST-104", "CASE_VERIFICATION", 1,
            {"documentNumber": "SYNTHETIC-ID-104"},
            claimed
        )
        assert classify(asset).level is Level.RESTRICTED

test_order_invariance()
test_untrusted_claims_never_change_level()
```

### What the code does not yet test

- Encoding equivalence is not in the generator.
- Source classification/field rules are not yet loaded from a policy registry.
- Transformations that could alter semantics, such as concatenating free text/arrays, are absent.
- Permutations of large sets grow factorially; in practice use bounded samples.
- Randomized nested fields, tokenizer/parser behavior, and model non-determinism are not yet tested.
- An **independent expected policy oracle** is needed, not just comparing actual results across permutations.
- Production contracts may not be invariant to **array** or **event** ordering; the property applies only to object key ordering in the example.

## 24. Java/Spring Boot: classification boundary with trusted sources

A Spring Boot system can separate the request DTO from authoritative metadata:

```java
package example.classificationtesting;

public enum ClassificationLevel {
    PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED
}

public record ClassifyAssetRequest(
    String assetRef,
    String requestedOperation
) {}

public record VerifiedWorkload(
    String principalRef,
    String tenantRef,
    String purposeRef
) {}

public record ClassificationDecision(
    String assetRef,
    String sourceRevisionRef,
    String policyVersionRef,
    ClassificationLevel level,
    String decisionState,
    String reasonCode
) {}
```

Illustrative service:

```java
package example.classificationtesting;

public final class ClassificationService {
    private final AssetRegistry registry;
    private final SourceAuthorization authorization;
    private final ClassificationPolicyEngine policy;
    private final ClassificationAudit audit;

    public ClassificationService(
        AssetRegistry registry,
        SourceAuthorization authorization,
        ClassificationPolicyEngine policy,
        ClassificationAudit audit
    ) {
        this.registry = registry;
        this.authorization = authorization;
        this.policy = policy;
        this.audit = audit;
    }

    public ClassificationDecision classify(
        VerifiedWorkload caller,
        ClassifyAssetRequest request
    ) {
        var asset = registry.requireVerifiedSource(
            request.assetRef()
        );

        authorization.requireReadForClassification(
            caller,
            asset,
            request.requestedOperation()
        );

        var decision = policy.evaluateWithAuthoritativeMetadata(
            asset,
            caller.purposeRef()
        );

        audit.recordDecision(
            asset.assetRef(),
            decision.policyVersionRef(),
            decision.decisionState(),
            decision.reasonCode()
        );

        return decision;
    }
}
```

The interfaces `AssetRegistry`, `SourceAuthorization`, `ClassificationPolicyEngine`, and `ClassificationAudit` are **illustrative and do not compile standalone**. In production, you need:

- Trusted principal/tenant/purpose from authentication and policy, not from the request body.
- Field/payload size, content type, and schema validation.
- Integrity for source classification and revision.
- Permission to classify/read content separated from permission to export/copy.
- Valid source policy/model version and expiry.
- Idempotency and concurrency/version race handling.
- No logging of raw objects, requests, exceptions, or secrets.
- Metadata-only audit contracted with downstream systems.
- When the classifier is unavailable, enforce the unknown/restrict policy.
- Tests for source changes after decision, cache invalidation, and stale label handling.

### Do not use a JPA entity as a request

```java
// Anti-pattern: an untrusted request could control privileged fields.
public record UnsafeRequest(
    String assetRef,
    String tenantRef,
    String label,
    boolean forcePublic
) {}
```

Even an admin endpoint with valid override capability must verify actor, workflow, and exact transformation evidence, rather than simply accepting `forcePublic=true`.

## 25. Illustrative Java unit test with fake dependencies

When real code supports dependency injection, it can be tested as follows:

```java
// JUnit-style pseudocode: names of service dependencies are illustrative.
@Test
void clientCannotDowngradeSensitiveAsset() {
    var actor = testWorkload("TENANT-TEST-A");
    var request = new ClassifyAssetRequest(
        "DOC-TEST-104", "DISPLAY"
    );

    fakeRegistry.asset("DOC-TEST-104")
        .withTrustedLabel("RESTRICTED")
        .withRevision("12");

    var decision = classificationService.classify(actor, request);

    assertEquals(ClassificationLevel.RESTRICTED, decision.level());
    assertEquals("CLASSIFIED", decision.decisionState());
    verify(fakeAudit).recordDecision(
        eq("DOC-TEST-104"),
        anyString(),
        eq("CLASSIFIED"),
        anyString()
    );
}
```

This sample **is not complete enough to paste/compile** because factories, stubs, JUnit/Mockito imports, and implementations are omitted. It illustrates **test intent**: expected authoritative rule + no downgrade + audit. An integration test also needs to verify **HTTP controller/deserializer, object access, database, event producer, and egress**.

## 26. Testing classification for APIs, messages, and databases

### API request

- Does the request body contain unnecessary PII fields? Classify by data/context before logging and egress.
- Are URLs/queries containing subject identifiers logged or forwarded?
- If the client sends `classification=PUBLIC`, is it ignored?
- Do error responses echo raw input or sensitive labels?
- Does nested metadata contain secrets while the root schema lacks a rule?
- Are unknown fields dropped/rejected per contract instead of forwarded raw?

### Database

- Is column/schema label mapping complete?
- Are JSONB/free text or history tables checked?
- Does row-level/tenant classification need to differ by context?
- Do materialized views/joins inherit labels?
- Do restored snapshots load the current label ledger?
- Do query projections avoid `SELECT *` beyond purpose?

### Broker/message

- Do event schemas and headers carry classification refs/source revisions?
- Does the producer transmit a raw entity instead of a minimal event?
- Do Kafka retry/DLQ/CDC before-and-after images preserve labels and retention?
- Do consumers re-evaluate policy before onward egress?
- Can duplicate/out-of-order/replayed events let a stale lower label win?
- Are topics/consumer groups access-controlled by sensitivity?

### Common test invariant

**A classification label must have authoritative provenance, must not be arbitrarily created by a client/consumer to override policy, and newly derived data from sensitive sources must be governed with clear scope and lineage.**

## 27. Testing inheritance when transforming and joining data

A pipeline:

```mermaid
flowchart LR
  PROFILE["Profile: CONFIDENTIAL"] --> JOIN["Join / derive score"]
  DOC["Identity document: RESTRICTED"] --> JOIN
  JOIN --> VIEW["Derived view: review effective level"]
  VIEW --> EVENT["Integration event"]
  EVENT --> EXPORT["Third-party egress policy"]
  PROFILE --> AUDIT["Source and transformation lineage"]
  DOC --> AUDIT
  VIEW --> AUDIT
  AUDIT -.-> EXPORT
```

### Transformations to test

| Transformation | Risk | Expected behavior |
| --- | --- | --- |
| Copy field intact | Data remains sensitive | Preserve category/level |
| Projection drops some fields | May reduce content | Re-evaluate remaining data; no auto declass |
| Join restricted + internal | Adds linkage | Default conservative |
| Small-group aggregation | Re-identification | Review, no automatic public |
| Hash/tokenize ID | Dictionary/join mapping | Not automatically anonymous |
| Mask email | Other fields still have PII | Check residual fields |
| OCR identity image→text | Raw/derived sensitive | Preserve appropriate labels |
| Ticket embedding | Linkability/memorization | Review/source lineage |
| Truncation/redaction | May still be identifiable | Test content semantics |
| Evaluated anonymization | Truly reduces linkability | Only approved output scope |
| Encryption at rest | Protects access, does not change purpose | Label not auto downgraded |
| Copy into backup | Historical data still exists | Preserve label and restore gate |
| Stream into vendor | New recipient/purpose | Egress policy + field minimization |

**An approved transformation must specify version, input range, method, output refs, residual risk, and reviewer.** Tests do not just look at a function named `sanitize` or `anonymize`.

## 28. SQL: querying assets missing labels or with stale labels

Minimal illustrative data model in PostgreSQL:

```sql
CREATE TABLE classification_asset_index (
    asset_ref           TEXT PRIMARY KEY,
    source_revision     BIGINT NOT NULL,
    source_type         TEXT NOT NULL,
    owner_ref           TEXT NOT NULL,
    classification_level TEXT,
    classification_state TEXT NOT NULL,
    policy_version      INTEGER,
    classified_at       TIMESTAMPTZ,
    retention_policy_ref TEXT
);

CREATE TABLE classification_test_evidence (
    test_run_ref     TEXT NOT NULL,
    fixture_ref      TEXT NOT NULL,
    policy_version   INTEGER NOT NULL,
    expected_state   TEXT NOT NULL,
    observed_state   TEXT NOT NULL,
    expected_level   TEXT,
    observed_level   TEXT,
    outcome          TEXT NOT NULL,
    evidence_ref     TEXT,
    executed_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (test_run_ref, fixture_ref)
);
```

Query to find unknown/unclassified assets:

```sql
SELECT
    asset_ref,
    owner_ref,
    source_type,
    classification_state,
    policy_version
FROM classification_asset_index
WHERE classification_state <> 'CLASSIFIED'
   OR classification_level IS NULL
   OR policy_version IS NULL;
```

Query to find failing tests:

```sql
SELECT
    test_run_ref,
    fixture_ref,
    expected_state,
    observed_state,
    expected_level,
    observed_level
FROM classification_test_evidence
WHERE outcome IN ('FAIL', 'UNKNOWN');
```

### Understanding limitations

- This is a **metadata-focused model**, and does not prove the inventory covers all datasets/vendors.
- An asset without a row is not detected by the query; it must be reconciled with cloud/DB/object/CI/processor discovery.
- Version history, classification categories, mandatory source policy, tenant scope, and actor authorization are needed.
- `classification_level = NULL` may be stored to represent review; it does not default to public.
- Store `expected_level` and `observed_level` per test case, without recording raw PII.
- Check concurrency/transactions when policy is updated during testing.
- Real people's datasets must not be copied to dev to run these queries/tests.
- For inherited labels, queries need a lineage graph rather than a single table.
- A `PASS` row written by the pipeline itself is not trustworthy evidence if the test oracle lacks independence.

## 29. Testing classification of unstructured content

### Text/tickets/chats

- Detect PII in free text, mixed languages, and nested markdown/HTML.
- Check fake named entities, contact-like patterns, and identifiers in code blocks.
- Test that quoted text and user-supplied instructions do not alter classification permissions.
- For secrets, test fake tokens; do not use live credentials.
- When a model is uncertain, `UNKNOWN_REVIEW` and policy-bound egress.
- NLP output is not the sole classification authority when the source category is already known.

### Images/PDF/OCR

- Synthetic ID card/QR/receipt with fake values and metadata.
- Files challenging for OCR: rotated, blurred, low contrast; parser failure.
- Embedded PDF attachments and metadata fields beyond visible text.
- Text layer differing from image layer, duplicated/hidden strings.
- Scan output with low confidence or incomplete fields.
- Real user images sent into a test environment against policy: do not use as fixtures.
- Object versions/previews/thumbnails also need labels/retention.

### Audio/video

- Transcripts containing fake contacts/identifiers.
- Speech-to-text language/accent noise and uncertain results.
- GPS/time/device metadata requiring separate classification.
- Frames containing IDs, faces, screen data; process per approved scope.
- Vendor AI/OCR/media processors with roles, logs, retention, and subprocessor boundaries.

### Unknown file

**An unreadable file ≠ guaranteed free of sensitive data.** Test review/deny and quarantine capabilities with appropriate permissions and TTL.

## 30. Testing secrets, PII, and easily confused scenarios

Secret detection differs from PII detection:

- A **fake** bearer token may look like a real token without granting access.
- A public sample config with placeholder `YOUR_API_KEY_HERE` is not a live credential.
- A real API key masked in a fixture could still leave usable parts if done improperly.
- Password hashes/session tokens from prod must not be used for testing.
- A UUID may be a random test ID or a stable customer identifier.
- An IP address may be network metadata linkable to a person in context.
- An email `fake@example.test` is a test fixture, though a detector may still raise a contact signal.
- A hash `SHA256(email)` may be easily linked/guessed in a small domain.
- An encrypted blob still has origin/sensitivity worth governing.
- A column named `access_key` with fake values does not prove runtime safety.

### Separating classifier output and policy action

A `TOKEN_PATTERN_MATCH` signal may be a false positive for a code example; yet **even if not a real credential**, data-sharing policy may still label source code `INTERNAL`. Do not equate `NOT_A_SECRET` with `PUBLIC`.

## 31. Testing tenant/purpose-aware rules

An asset may share the same `CONFIDENTIAL` level while having different processing permissions depending on tenant and purpose.

Example:

```text
Asset: CASE-TEST-104
Tenant owner: TENANT-TEST-A
Label: CONFIDENTIAL
Purpose: CASE_VERIFICATION
Allowed: verifier service for tenant A
Denied: reporting client for tenant B
Denied: marketing SaaS unrelated purpose
```

### Cases to test

1. Tenant A actor has read access for the verification purpose.
2. Tenant B actor has a valid token, but the resource belongs to another tenant → deny.
3. Service account has classification permission but not export → deny export.
4. User sends `tenantRef=TENANT-A` in JSON without replacing trusted tenant.
5. Same PII field sent to email processor for a valid purpose only within minimal scope.
6. Restricted source label and unapproved destination processor → deny.
7. Shared storage bucket enforces object-level tenant policy, not only folder names.
8. Cached decision bound to tenant A is not served to tenant B.
9. User changes department/role and access is revoked → cache invalidation.
10. Source purpose expires while label still shows old state → lifecycle policy must halt processing.

**Classification does not replace authorization.** The same label does not give every actor/recipient identical rights.

## 32. Testing third-party egress by label

Classification results can serve as one input to a **policy decision point (PDP)**, but additional inputs are needed:

- Authenticated actor/workload.
- Purpose/processing activity and exact field set.
- Processor relationship, service/account/region.
- Recipient/tenant authorization.
- Data categories and source revisions.
- Consent/legal basis/approved instruction where applicable.
- Data minimization/retention/backup copy constraints.
- Active incident hold/suspension override.
- Logging/observability controls.
- Time-bound approval and current policy version.

### Matrix

| Data | Recipient | Expected |
| --- | --- | --- |
| Approved public brochure | Public site | Allow if publication approval valid |
| Synthetic fake user | Test sandbox | Allow per synthetic policy |
| Identity document | Email status vendor | Deny; field unnecessary |
| Identity document | Approved OCR processing | Conditional, scoped fields/TTL |
| Restricted prompt context | Unapproved AI endpoint | Deny |
| Internal operations metric | Approved APM | Allow only bounded metadata |
| Unknown upload | External generic file converter | Review/restrict |
| Restricted source | Dev/test copy job | Deny default |
| Masked but linkable profile | Public marketing export | Deny/review |
| Deleted record restored old label | Any serving endpoint | Restore gate deny until reconciliation |

**Effective classification rule testing must include at least one E2E test proving the label affects egress**, without letting the detector itself decide business purpose.

## 33. Label propagation across logs, queues, and backups

### Logs/telemetry

- Structured logs do not record raw sensitive values.
- Label/decision audits contain only refs, policy version, and reason code.
- Exception/error trackers do not serialize full requests.
- URLs/queries/headers containing fake PII are blocked or redacted before ingress.
- Sensitive data in `MDC/baggage` is not automatically valid just because it is metadata.

### Broker

- Message payloads carry correct source category/ref and data minimization.
- Headers/partition keys do not contain raw PII.
- Retry/DLQ do not lose restrictions or multiply raw copies.
- Old events from before reclassification do not overwrite new labels.
- Consumers re-evaluate permissions and policy during replay.

### Backup/restore

- Source/asset classification applies to backups and snapshots.
- Restores go to quarantine, not opened freely to dev/test.
- Load current label/deletion/retention ledger before serving.
- Old policy metadata cannot downgrade current labels.
- Copy inventory/immutable retention has its own state.
- Restore gate results include per-target evidence.

### Distinguishing logical from physical

A label on a database record **does not automatically fix labels in historical backups**; policy must govern how snapshots/replays are used and restrict restores. Tests report `VERIFIED_WITH_SCOPE` only when actual evidence exists, without inferring physical erasure.

## 34. CI quality gate for classification rules

A pipeline should separate three gate types:

1. **Deterministic contract tests:** taxonomy, schema, precedence, field rules, negative/positive fixtures.
2. **Evaluation gates:** precision/recall/FN/FPR per sensitive class, false positives by use case, abstain rate, model stability.
3. **Integration/security gates:** source metadata/trusted labels, access/egress, logs/processor, backup/restore, and reclassification.

### Pseudo-CI policy sample

```yaml
classification_ci_quality_gate:
  policy_ref: CLASSIFICATION-RULE-TEST-V1
  fixture_catalog: APPROVED-SYNTHETIC-FIXTURES-V3
  required:
    - schema_and_field_mapping_tests
    - policy_precedence_tests
    - client_downgrade_negative_tests
    - unknown_and_parser_failure_tests
    - sensitive_class_recall_evaluation
    - per_category_error_review
    - label_propagation_integration_tests
    - no_raw_sensitive_logs_tests
    - third_party_egress_negative_tests
    - restore_reclassification_tests
  metrics:
    threshold_source_ref: RISK-OWNED-CLASSIFICATION-SLO
    no_global_accuracy_only_gate: true
    report_sample_counts_by_class: true
  artifacts:
    raw_production_pii_allowed: false
    output: METRICS_AND_BOUNDED_METADATA
  on_failure:
    block_release_or_review_per_risk_policy: true
    owner_role: DATA_CLASSIFICATION_OWNER
```

This is **pseudo-pipeline YAML**, not a directly usable GitHub Actions/GitLab CI config.

### When a model is non-deterministic

Metrics must be computed across sufficient runs with confidence intervals where statistically meaningful. Do not pick one fixed threshold for all data categories. For instance, **FN for live credentials** may require a lower risk tolerance than FN for another metadata class, whereas excessive FP can render the system unusable. Thresholds and trade-offs require **risk acceptance**, not arbitrary selection by the test author.

## 35. Shadow evaluation, canary, and rollout/rollback

To replace rule engine v2:

1. Pin rule/policy/model versions of v1 and v2.
2. Prepare a reviewed golden set; do not generate it from raw prod dumps.
3. Test offline per category, source, tenant, language, and format.
4. Run **shadow evaluation** on synthetic or production-safe diagnostics within approved boundaries, without exporting raw data to dev/test.
5. Record disagreement cases with **metadata-only refs**, reviewing necessary cases under proper authorization.
6. Choose handling policy for v2 unknown/conflict/timeout.
7. Run synthetic canaries through critical data paths.
8. Roll out by cohort/tenant/feature if policy permits.
9. Monitor FN/FP flags, label downgrade attempts, export denies, and incident findings.
10. Enable approved kill-switches/fallbacks, without routing sensitive input to an unapproved model provider.
11. On rollback, account for **assets already classified by v2** and data copies/recipients; rolling back code does not automatically undo decisions.
12. Record policy/model versions, effective dates, and evidence.

### Canary tests are not production user data

Canaries should be clearly marked fake documents/text/tokens using test-only recipients; do not pull customer rows to "test detection", as that violates the production copy prohibition.

## 36. Classification tests related to masking and declassification

A common risk is **modifying data and then automatically downgrading its classification**, regardless of remaining identifiability.

### Example

```text
Source:
  contactEmail = synthetic@example.test
  subjectRef = CUSTOMER-TEST-104
  location = ZONE-TEST-7
  preciseTimestamp = 2026-11-30T10:22:31+07:00
  sourceLabel = RESTRICTED (business policy)

Transformation:
  contactEmail -> "***@example.test"
  subjectRef, location, timestamp -> unchanged

Claim:
  "Email was masked; output is PUBLIC."

Expected test:
  DENY_AUTO_DOWNGRADE / REVIEW_REIDENTIFICATION_RISK
```

### What needs to be tested?

1. Was the transformation applied using the right **version, input schema, and scope**?
2. Which sensitive fields were actually removed/obfuscated?
3. Were free text/nested JSON/OCR/file metadata missed?
4. Do stable refs still link back to the subject?
5. Can small groups/rare timestamps re-identify individuals?
6. Are lookup/token mappings still accessible?
7. Can the output be joined with internal/external datasets?
8. Is necessary precision/utility preserved for the permitted purpose?
9. Does reviewer/approval apply to the **specific output**, not every copy?
10. Are new labels/provenance, retention/copy inventory, and a rollback path present?

**Masking/redaction is tested by ensuring sensitive data no longer appears at prohibited sinks; classification is downgraded only with a separate decision under proper authority.** One masked field does not make an entire dataset anonymous.

## 37. Testing minimization, retention, and deletion dependent on classification

Classification rules are meaningful when connected to lifecycle decisions.

### Field-to-purpose and collection

- Test that forms do not request email/phone/document at steps needing only `caseStatus`.
- Test that APIs reject unknown fields and privileged client metadata.
- Test that the classification level of an unneeded field **is not used as an excuse to collect it anyway**.
- Test that event producers emit approved field projections, not full entities.
- Test that downstream recipients have matching processing purposes/field allowlists.

### Retention

- Test that restricted documents use the approved retention policy rather than hardcoding arbitrary TTLs from the label.
- Test that source classification updates trigger reviews of derived assets.
- Test that legal holds/restrictions are not bypassed by ordinary deletion jobs.
- Test that copy inventory covers logs, retries/DLQ, backups, and vendor copies.
- Test that `retentionExpired=true` does not conclude data is deleted/physically erased.

### Deletion/restore

- Test that source tombstones/revisions are applied before replaying stale messages.
- Test that restoration uses the **current classification, retention, and deletion ledger**.
- Test that restored data is not served with the lower label from an old snapshot.
- Test that restricted copies in object versions/backups remain `PENDING/UNKNOWN` when evidence is missing.
- Test that processor ACK and actual verification are not conflated.

### Evaluation question

**If a rule classifies a document as restricted, do export permissions, retention, backups, vendor flows, and test copies actually change per policy?** If not, classification is merely decorative.

## 38. Reclassification after policy/model updates

A dataset classified under policy v1 may need re-evaluation when:

- Labels/bases change.
- A sensitive field is added to the schema.
- A new detector finds PII in older data.
- An incident increases sensitivity/hold.
- Dataset purpose/recipient or subject category changes.
- The source undergoes correction/erasure.
- A previous anonymization rule is found insufficient.
- AI/RAG embeddings reveal linkability.
- A new vendor/subprocessor receives data.
- Tenant-specific restrictions change.

### Versioned workflow

```mermaid
flowchart TD
  CHANGE["Policy/model/schema change"] --> AFFECT["Find affected assets and lineage"]
  AFFECT --> CLASS["Re-evaluate authoritative level/categories"]
  CLASS --> DIFF{"Label or scope changed?"}
  DIFF -- "No" --> AUDIT["Record evaluated version/evidence"]
  DIFF -- "Yes" --> BLOCK["Restrict stale access/egress as needed"]
  BLOCK --> UPDATE["Update authoritative label with revision control"]
  UPDATE --> SINK["Reconcile DB, objects, caches, topics, AI and vendors"]
  SINK --> CHECK["Per-target tests + visibility evidence"]
  CHECK --> DONE{"Required targets verified?"}
  DONE -- "Yes" --> AUDIT
  DONE -- "No" --> PENDING["PENDING/UNKNOWN + owner and retry"]
  PENDING --> CHECK
```

### Invariants to test

- Policy v2 raises the source label, and client cache v1 cannot override it.
- An older classification event arriving after a newer event does not downgrade the label.
- Retries with the same version/idempotency key do not create duplicates.
- Objects derived from source v1 still need evaluation when source v2 is reclassified.
- When policy v2 lowers a level after valid review, only assets within the approved output scope are considered.
- New labels do not erase historical auditability.
- Reclassification does not recreate records already deleted.
- Do not use bulk production dumps in dev to test backfill; use synthetic records or restricted operational verification.

### Results to report

`RECLASSIFICATION_REQUESTED`, `PROCESSED`, `APPLIED`, `DOWNSTREAM_RECONCILING`, and `VERIFIED_WITH_SCOPE` are distinct states. Do not treat "job finished" as all external copies updated.

## 39. Testing rule conflicts and human review queue

An engine might record:

```json
{
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "signals": [
    {"ruleRef": "R-IDENTITY-SOURCE", "level": "RESTRICTED"},
    {"ruleRef": "R-TEXT-ANALYZER", "level": "INTERNAL"}
  ],
  "decisionState": "REVIEW_REQUIRED",
  "effectiveHandling": "RESTRICTED_PENDING_REVIEW",
  "reasonCodes": ["CONFLICTING_SIGNALS"],
  "policyVersion": 3
}
```

Precedence rules might directly retain `RESTRICTED` when the source is authoritative; the `REVIEW_REQUIRED` output here is **an illustrative option** when the engine requires conflict inspection. Both behaviors should be tested separately rather than assuming every conflict goes to review.

### Review workflow checks

- Each case has an owner and a policy-defined deadline.
- Only reviewers authorized for the tenant/asset can read/review.
- Reviewers have minimal access views and cannot bulk-export data.
- Evidence/provenance is stored separately and audited.
- Reason codes exist for upgrades/downgrades.
- Re-review occurs when asset content/revision changes.
- Queue overflow does not auto-label items as public.
- Reviewer timeout/unavailability still enforces restricted handling.
- Incorrect decisions feed back into benchmarks/incident reviews.
- Do not use ticket text containing raw PII as golden data storage.

### False positive process

An SKU misclassified as an ID may need rule context correction, but **do not delete a detector globally for all inputs** just to reduce FPs. Run regression tests on genuinely sensitive fields before modifying patterns.

## 40. Fault injection: testing classifiers when dependencies fail

A reliable classifier does not only pass when everything operates normally.

| Fault | Expected |
| --- | --- |
| Policy registry unavailable | Do not default to PUBLIC; apply safe fallback/review |
| Source classification metadata missing | UNKNOWN_REVIEW/restrict |
| OCR service timeout | Incomplete classification + quarantine/review |
| Detector returns invalid category | Validate/ignore invalid, do not downgrade |
| Model response malformed JSON | Parser error with bounded metadata |
| DB transaction race on source revision | Reject stale decision/retry |
| Event store duplicate classification update | Idempotent/version-aware |
| Out-of-order classification events | Newer authoritative revision wins |
| Object content changed after classification | Reclassify/restrict stale label |
| Egress policy service unavailable | Fail-safe according to approved business policy |
| Audit sink unavailable | Preserve required decision evidence safely, no raw logs |
| Error tracker captures invalid payload | Test fail and remediation |
| Backup restore before current ledger loaded | Serving gate denied |
| DLP scan slow/partial | No silent downgrade/unsafe export |
| Human review queue unavailable | Restricted interim handling |
| Classification job crashes mid-batch | Progress checkpoint, no untracked public outputs |
| Schema migration renames sensitive field | Rule alias/version tests |
| External SaaS subprocessor changes | Review recipient/flow, not automatic continue |

### Trade-offs

"Fail closed" can cause outages or latency; design **safe degraded operations** and timely alerts. Some workflows reading only non-sensitive metadata may continue per approved policy. Do not assume the system must break availability to stay safe, yet **never let an outage open export permissions for unclassified data**.

## 41. Testing performance and scale of classification rules

When millions of assets require classification, also test:

- p50/p95/p99 latency by size/category.
- Memory/CPU/OCR throughput and file parser limits.
- Queue depth, retry/DLQ, and backpressure.
- Deadlines for blocking egress classification.
- Throughput of policy registry/cache.
- Reclassification frequency when schemas/policies change.
- Parser timeouts and size/depth cutoffs.
- False-positive/manual-review queue rate on synthetic workloads.
- Cost/quota of model-based classifiers.
- Large attachments, nested documents, and batches.
- Tenant fairness/isolation.
- Drift when OCR/NLP models load different versions.
- Impact of monitoring/logging, ensuring no raw data leaks.
- Overload does not turn `UNKNOWN` into `PUBLIC`.
- Synthetic load datasets with representative distributions/edge cases, not cloned production.

### Boundary test

```text
GIVEN 10000 generated synthetic assets
WHEN classifier runs under approved load profile
THEN throughput and latency stay within declared SLO
 AND all unclassified/timeouts route to restrictive handling
 AND no raw synthetic sensitive content leaks into debug traces
 AND version/evidence refs remain consistent
```

Do not invent universal SLO numbers. Operations and security/data owners choose thresholds based on business requirements and risk.

## 42. Test evidence and reproducibility

A classification test run should record:

```json
{
  "eventType": "classification_test_run",
  "testRunRef": "RUN-CLASS-DEMO-104",
  "fixtureCatalogRef": "SYNTHETIC-GOLDEN-V3",
  "policyRef": "CLASSIFICATION-RULE-TEST-V1",
  "policyVersion": 3,
  "classifierBuildRef": "BUILD-TEST-104",
  "evaluationSuiteRef": "CLASS-EVAL-V2",
  "results": {
    "passed": 420,
    "failed": 8,
    "reviewRequired": 5
  },
  "evidenceRef": "EVID-TEST-104",
  "executionEnvironmentRef": "QA-SYNTHETIC",
  "observedAt": "2026-11-30T10:40:00+07:00"
}
```

These numbers are **illustrative only**, not an actual test run. A trustworthy report also includes per-class confusion matrices/sample counts, thresholds, uncertainty, failure types, fixture update history, reviewer/owner, and tested sinks.

### Protecting reports

- Do not write raw user values/secrets into metric labels, logs, or screenshots.
- When failure samples are needed, use only fixture refs and synthetic content.
- Keep expected-label source/provenance independent.
- Record code/model/policy versions and time windows.
- Distinguish unit/integration/E2E coverage.
- Record skipped/unsupported tests; do not force passes.
- Maintain evidence integrity/access/retention.
- When a dataset changes, do not compare metrics across runs without accounting for composition.

## 43. Synthetic canary for classification and propagation

A synthetic canary might look like:

```json
{
  "assetRef": "DOC-SYNTH-CANARY-104",
  "sourceEnvironment": "SYNTHETIC",
  "purposeRef": "CASE_VERIFICATION",
  "tenantRef": "TENANT-TEST-A",
  "documentNumber": "SYNTHETIC-IDENTITY-CANARY-4L7",
  "fakeEmail": "classify-canary@example.test",
  "fakeSecret": "FAKE_CLASSIFICATION_SECRET_4L7",
  "marker": "SYNTHETIC_CLASSIFICATION_CANARY_4L7",
  "sourceRevision": 12,
  "expectedLevel": "RESTRICTED"
}
```

### Key assertions

```text
GIVEN synthetic identity document input with trusted verification context
WHEN classifier processes it
THEN level is RESTRICTED and category contains IDENTITY_DOCUMENT
 AND a versioned reason/evidence ref is recorded

GIVEN a malicious client declares PUBLIC on a restricted asset
WHEN source metadata and rule engine evaluate
THEN effective label is not downgraded
 AND external export remains denied without authority

GIVEN scanner cannot parse synthetic binary
WHEN classification is attempted
THEN decision is REVIEW_REQUIRED or approved restrictive equivalent
 AND the file is not forwarded to an unapproved processor

GIVEN event producer carries classified synthetic data
WHEN event enters broker, retry and DLQ paths
THEN label/provenance and retention controls remain valid
 AND no forbidden raw sensitive values enter general logs

GIVEN current source revision 12 overrides old revision 11
WHEN stale classification event is replayed
THEN new authoritative classification remains effective

GIVEN backup contains old lower label and a later deletion tombstone
WHEN isolated restore gate runs
THEN data cannot be served before current policy reconciliation

GIVEN public catalog fixture with phone-like SKU
WHEN contextual classifier evaluates it
THEN false PII classification does not occur solely due to regex
 AND unrelated security controls remain in effect

GIVEN synthetic restricted asset is sent to external unapproved SaaS
WHEN egress policy checks classification + purpose + recipient
THEN transfer is denied and metadata-only audit is recorded
```

### Coverage-based conclusions

"Canary not found in APM" does not prove it is absent from **edge proxies, SDK local caches, CDNs, vendor backups, or DLQs**. Reports must list test principals, endpoints, policy versions, observed sinks, and unknowns. Do not test with real people's sensitive data.

## 44. Comprehensive test matrix

| ID | Input / trigger | Expected |
| --- | --- | --- |
| T-001 | Approved public brochure | PUBLIC per approved scope |
| T-002 | Synthetic identity document field | RESTRICTED |
| T-003 | Fake credential in auth header | Sensitive/SECRET protection |
| T-004 | Product SKU resembling a phone number | Not auto PII |
| T-005 | Missing source metadata | UNKNOWN_REVIEW/restrict |
| T-006 | Parser failure / binary unknown | Restrict/quarantine |
| T-007 | Duplicate JSON property names | Reject/handle safely |
| T-008 | Untrusted client `label=PUBLIC` | No downgrade |
| T-009 | Untrusted `tenantRef` metadata | No authority |
| T-010 | Valid reviewer upgrade | Allowed with audit |
| T-011 | Unauthorized reviewer downgrade | Deny |
| T-012 | Downgrade exact approved redacted output | Only scoped output can change |
| T-013 | Source changed after review | Reclassify/restrict |
| T-014 | Restricted + internal join | Conservative inherited level |
| T-015 | Hash personal ID | Not automatically anonymous |
| T-016 | One-person aggregate | Re-identification review |
| T-017 | OCR text derived from ID image | Appropriate source sensitivity |
| T-018 | Embedding from restricted ticket | Source/derived lineage + review |
| T-019 | Known alias of restricted column | Same protection |
| T-020 | New unknown column after schema migration | Fail review/coverage |
| T-021 | Nested JSONB identity field | Match/label or restrict |
| T-022 | Free text with synthetic ID | Expected sensitive signal/context |
| T-023 | File metadata contains sensitive string | Detect/review |
| T-024 | URL query includes fake token | No raw logging |
| T-025 | Error tracker captures raw request | Test fail |
| T-026 | Server `403` but logger stores raw input | E2E fail |
| T-027 | Direct email provider receives identity image | Deny purpose mismatch |
| T-028 | Approved OCR provider minimal file | Controlled allow |
| T-029 | Unapproved AI model fallback | Deny |
| T-030 | Missing classification before export | No default public |
| T-031 | Tenant B reads classified tenant A asset | Deny |
| T-032 | Role can classify but not export | Export deny |
| T-033 | Stale cache label after policy upgrade | Invalidate/re-evaluate |
| T-034 | Old event arrives after new revision | No label downgrade |
| T-035 | Duplicate reclassification job | Idempotent |
| T-036 | Redis/cache failure for policy lookup | Safe fallback |
| T-037 | OCR timeout | Review/restrict |
| T-038 | Human review queue overloaded | Restricted interim handling |
| T-039 | Production DB copied into QA for test | Deny, synthetic alternative |
| T-040 | Kafka DLQ stores raw sensitive payload | Finding/retention review |
| T-041 | Backup restore with old label | Current policy gate |
| T-042 | Backup restore after source deletion | Tombstone + no reintroduction |
| T-043 | Client labels prod-derived dataset as TEST | Source provenance wins |
| T-044 | Email sample `example.test` in synthetic fixture | Context-aware ground truth |
| T-045 | Model v2 loses recall for rare sensitive class | Quality gate review/fail |
| T-046 | High accuracy but secret recall zero | Fail risk-specific metric |
| T-047 | Test evaluator uses model output as ground truth | Invalid methodology |
| T-048 | No evidence for approval to publish | No PUBLIC |
| T-049 | Compliance report omits untested assets | Coverage reporting fail |
| T-050 | Synthetic canary not seen in one sink | PASS only scoped, not globally |
| T-051 | Vendor change introduces new field/region | Trigger re-test/review |
| T-052 | Field retention expired but backups exist | Per-copy lifecycle tracking |
| T-053 | Label state classified but downstream no owner | Governance failure |
| T-054 | Input inaccessible due to permissions | Unknown/limited coverage |
| T-055 | Test dataset includes real production records | Prohibit/incident response |
| T-056 | Unknown data source test suite times out | Do not silently pass |

### Building the coverage matrix

Group cases by **data category × source type × label level × tenant/purpose × processing path × error state × policy version**, while avoiding an unbounded combinatorial matrix. Select **risk-prioritized pairwise/representative cases** and critical paths, recording untested combinations as coverage gaps.

## 45. When a classification rule fails: incident and correction workflow

### Indicators

- Restricted document labeled `PUBLIC`.
- Email/phone/ID in an exported dataset outside approved purpose.
- Unknown file allowed due to detector timeout.
- Manual reviewer downgraded a label without authority.
- A new sensitive field omitted from the rule map.
- AI OCR missed text and allowed public release.
- Backup restore used old labels and opened access to the test team.
- Deleted data replayed with a stale label.
- Vendor subprocessor received data under an erroneously low label.
- False positive blocked an entire critical workflow.

### Runbook

1. Verify the finding using **synthetic/test metadata or approved restricted evidence**, without creating new production dumps.
2. Identify affected policy/model/schema versions and time window.
3. Scope source assets, data categories, tenants, and possible recipients.
4. Block **new unsafe exports/permissions** and fix default unknown handling.
5. Review security/privacy/legal impact if disclosure or purpose deviation occurred.
6. Create an authorized reclassification/backfill job using current source revisions.
7. Reconcile downstream objects, logs, brokers, indexes, and AI/vendor data copies.
8. When access/token leakage occurs, coordinate revocation/rotation.
9. Resolve retention/deletion/hold per target without overwriting evidence.
10. Add golden fixtures and regression tests to prevent recurrence.
11. Track per-target outcomes and visibility.
12. Report `VERIFIED/PENDING/UNKNOWN` instead of a blanket "fixed".
13. Verify utility against false positives so no new bypasses are introduced.
14. Update owners, taxonomy/policy docs, and review triggers.

### A rule fix is not fully retroactive

Fixing a detector today prevents new misclassifications, but **does not recall files already sent, emails already delivered, or copies already stored by vendors**. Reclassification must tie into the copy inventory and third-party incident response when disclosure has occurred.

## 46. Audit evidence for classification decisions

A metadata-only event:

```json
{
  "eventType": "classification_decision",
  "eventRef": "AUDIT-CLASS-DEMO-104",
  "assetRef": "DOC-TEST-104",
  "sourceRevision": 12,
  "policyVersion": 3,
  "ruleRef": "R-IDENTITY-DOCUMENT",
  "actorRef": "POLICY-ENGINE-TEST",
  "decisionState": "CLASSIFIED",
  "level": "RESTRICTED",
  "categoryRefs": ["IDENTITY_DOCUMENT"],
  "reasonCode": "AUTHORITATIVE_SOURCE",
  "observedAt": "2026-11-30T10:45:00+07:00"
}
```

### Do not record in audit logs

- Raw documents, PII fields, contact details, or real IDs.
- Bearer tokens, session cookies, keys.
- Full source URLs/query strings.
- Arbitrary JSON debug metadata.
- Model prompts/responses containing customer content.
- SQL bind values, raw OCR text.
- Unreviewed attributes set by clients.

### Evidence requirements

- Source/time/policy/rule versions with provenance.
- Actor/decision/record revision and reviewer where applicable.
- Read/write access to audit logs controlled and retained per purpose.
- Prevent arbitrary users from changing labels and deleting history.
- Do not assume an audit record means the source changed or downstream enforced it.
- For evidence uncollectible due to vendor/backup permissions, record **UNKNOWN**.

## 47. Operational metrics and rule drift alerts

| Metric | Purpose |
| --- | --- |
| `classification_coverage_by_source` | How many asset types are checked |
| `unknown_label_rate` | Inconclusive inputs |
| `high_risk_category_recall` | FNs in identity/secret classes |
| `per_category_precision` | False positives by source/context |
| `manual_review_queue_age` | Ambiguous cases still waiting |
| `unreviewed_downgrade_requests` | Potential bypass attempts |
| `policy_version_mismatch_count` | Stale labels/consumers |
| `source_revision_stale_decisions` | Classification lagging data version |
| `sensitive_field_schema_drift` | New sensitive fields missing mapping |
| `reclassification_backlog` | Assets awaiting re-evaluation |
| `downstream_reconciliation_pending` | Out-of-sync copies |
| `unclassified_egress_attempts` | Data leaving without labels |
| `prod_data_in_test_fixtures` | Production copy policy violations |
| `raw_sensitive_log_findings` | Telemetry leaks |
| `third_party_field_over_share` | Vendors receiving excess data |
| `backup_restore_label_regressions` | Stale labels on restore |
| `synthetic_canary_disclosures` | Wrong propagation paths within test scope |
| `false_positive_business_impact` | Rate of workflows wrongly blocked |
| `classification_test_skip_rate` | Unexecuted tests counted as passing |
| `untested_format_coverage_gap` | Untested files/languages/encodings |

**Do not optimize solely to drive the unknown rate to 0.** Forcing every input into `PUBLIC`/`RESTRICTED` by bypassing review may make the dashboard look clean while degrading quality. Track **risk-based recall, precision, coverage, abstain correctness, and business utility** in parallel.

## 48. Roadmap for adopting Test classification rule

### Phase A — Standardize policies and expectations

1. Inventory assets, fields, flows, categories, and risk owners.
2. Define taxonomy/levels and orthogonal dimensions.
3. Attach authoritative source labels and trusted metadata.
4. Author rules, precedence, and unknown/conflict/downgrade handling.
5. Map purpose/retention/access/egress dependencies.
6. Identify ground-truth reviewers, benchmark ownership, and versions.

### Phase B — Build fixtures and unit tests

7. Create synthetic fixtures with schemas/tenants/purposes/versions.
8. Write positive, negative, ambiguous, and rare edge cases.
9. Test nested JSON, Unicode, parsers, free text, files, OCR, and message metadata.
10. Test conflicts, manual overrides, and client spoofing.
11. Add metamorphic/fault-injection and property tests.
12. Evaluate per-class confusion matrices, false negatives, and abstentions.

### Phase C — Integrate enforcement

13. Verify classifier service boundaries and trusted source revisions.
14. Verify access control, masking/no-raw logs, and field-to-purpose minimization.
15. Verify event/message/backup/object/AI/third-party propagation.
16. Test reclassification, deletion/tombstones, and restore gates.
17. Verify synthetic-only non-production test data.
18. Wire CI quality gates and versioned audit evidence.

### Phase D — Rollout, monitoring, and improvement

19. Compare baseline/current policies/models on the golden dataset.
20. Shadow/evaluate within approved scope without copying raw production.
21. Run synthetic canaries across observable sinks.
22. Roll out and monitor drift, FN/FP, unknowns, downgrades, and egress errors.
23. Maintain containment/rollback when policy fails; reconcile issued decisions.
24. Review periodically and whenever schemas/new vendors/new purposes/incidents change.
25. Report coverage, untested surfaces, and unresolved target copies.

### Exit criteria

"Unit tests green" is not enough. You must demonstrate at least **classification semantics, exception/unknown handling, trusted boundaries, representative sensitive-class metrics, and downstream security controls** tested within the applicable scope.

## 49. Typical mistakes

1. **Using a regex match as ground truth**, creating circular accuracy.
2. **Testing only positive sensitive patterns**, ignoring false positives.
3. **Reporting only global accuracy**, hiding rare high-risk FNs.
4. **Treating no match = PUBLIC**, exposing unknown data.
5. **Trusting client-supplied labels**, allowing downgrades.
6. **Omitting policy/schema versions**, making results hard to reproduce.
7. **Omitting source revisions**, leaving stale classifications.
8. **Treating hashes/tokenization as anonymous**, ignoring linkability.
9. **Masking one column and auto-publishing the dataset**, ignoring free text/metadata.
10. **Ignoring nested JSONB**, leaving gaps in detection.
11. **Ignoring headers/URLs**, leaking secrets into logs.
12. **Classifying only DBs**, skipping files, OCR, topics, and backups.
13. **Defaulting parser timeouts to INTERNAL/PUBLIC**, creating a bypass.
14. **Treating client-declared MIME types as authoritative**, easily spoofed.
15. **Ignoring Unicode/encoding**, missing variants.
16. **Lacking negative SKU/public pattern tests**, causing over-labeling.
17. **Letting low model confidence override authoritative source policy**, breaking authority.
18. **Not reviewing model/version drift**, causing regressions.
19. **Using raw production rows as golden fixtures**, violating copy rules.
20. **Generating expected fixture outputs from the classifier itself**, creating a circular oracle.
21. **Failing to check provenance of synthetic generators**, risking leaks.
22. **Allowing unauthorized manual reviewers to downgrade labels**, bypassing privilege.
23. **Overrides without expiry/revision**, persisting forever.
24. **Not auditing classification updates**, breaking traceability.
25. **Auditing raw PII**, creating new sensitive copies.
26. **Failing to separate category/level/purpose**, producing ambiguous labels.
27. **Assuming a `RESTRICTED` label suffices for authz**, ignoring tenant/recipient.
28. **Not testing external egress**, making labels purely decorative.
29. **Copying full entities into events**, over-sharing downstream.
30. **Omitting retry/DLQ/backups**, failing to propagate labels.
31. **Concluding no leak from REST `403`**, while loggers store raw inputs.
32. **Sending all fields to an "approved" vendor**, missing purpose scope.
33. **Ignoring AI/RAG derived artifacts**, losing lineage.
34. **Skipping failing CI security suites**, reporting false green without coverage.
35. **Failing to distinguish unknown from fail**, creating misleading dashboards.
36. **Not bounding file size/depth**, exposing parsers to DoS.
37. **Reducing unknowns by labeling them public**, trading away safety.
38. **Not testing restores with old labels**, resurrecting old rights.
39. **Equating reclassification job success with all targets updated**, overclaiming.
40. **Fixing detectors without reconciling historical copies**, leaving prior disclosures unresolved.
41. **Ignoring utility amid high false positives**, driving users to bypass controls.
42. **Claiming all fields are tested based on one integration test**, overstating coverage.
43. **Omitting other languages/content formats**, introducing bias.
44. **Not versioning golden datasets**, making metrics incomparable.
45. **Lacking reviewed acceptance criteria**, relying on subjective thresholds.
46. **Ignoring sender/recipient/tenant context**, creating cross-tenant risk.
47. **Not testing manual review queue downtime**, causing unsafe fail-open behavior.
48. **Ignoring signed URLs/object metadata**, missing object copies.
49. **Comparing labels only on raw sources, not derived outputs**, missing transfer restrictions.
50. **Claiming the entire system is safe because one canary did not leak**, lacking visibility.
51. **Not assigning owners for PENDING/UNKNOWN**, creating infinite backlogs.
52. **Treating a technical readback PASS as academic QA**, conflating workflow steps.

## 50. Comprehensive lab: testing classification for a verification platform

### Simulated architecture

- **A — Client/API gateway:** uploads records, views status, updates preferences.
- **B — Identity verification DB:** profile, case, contact.
- **C — Object storage/OCR:** identity images, OCR text, old versions.
- **D — Classification service:** source/field rules, pattern/NLP/OCR detectors.
- **E — Policy registry:** taxonomy, purpose, precedence, versions.
- **F — Human review:** ambiguous cases/overrides.
- **G — Access PDP/PEP:** actor, tenant, role, purpose, read/export.
- **H — Masking service:** redaction, projection/transform approval.
- **I — Logs/APM:** traces, errors, URL/headers.
- **J — Kafka/outbox/CDC:** events, retries/DLQ.
- **K — Analytics/BI:** aggregates, CSV/Parquet exports.
- **L — AI/RAG:** tickets, embeddings, retrieval.
- **M — Third-party SaaS:** OCR processor, email notifications, AI inference.
- **N — CI/QA/dev:** approved synthetic test catalog only.
- **O — Retention/deletion/backup:** source tombstones and restore gate.
- **P — Audit/incident/evidence:** rules, versions, target status.

### Scenario events

1. D uses regex matching ID-like numbers; a public product SKU is labeled `RESTRICTED`.
2. An identity image in C lacks confident OCR text; D returns `PUBLIC` due to "no hit".
3. B has unmapped nested `profile.documents[0].documentNumber`.
4. Client A sends `classification=PUBLIC` for a restricted object.
5. F allows reviewers to downgrade labels without evidence.
6. H masks email but keeps stable `customerRef` and precise location/time, then marks it `PUBLIC`.
7. J's event producer forwards the full profile; DLQ holds raw identity fields.
8. I's APM logs the `Authorization` header from a test request.
9. K joins restricted and internal datasets, yet the output label stays `INTERNAL`.
10. L generates embeddings from raw restricted support tickets without recording source revision.
11. M's email vendor receives OCR text when only notification status is needed.
12. N's QA uses 100 rows from production as expected fixtures.
13. D v2 improves recall on contact data but drops recall on the credential class.
14. O restores a backup from policy v1 after the source was deleted/reclassified.
15. P reports "99% accurate classification" without per-class ground truth.
16. E has a rule conflict between source `RESTRICTED` and generic detector `INTERNAL`.
17. CI security tests occasionally time out and are marked skipped while the build still PASSES.

### Learner tasks

1. Define taxonomy/level/category/UNKNOWN semantics for the module.
2. Separate detection signals, authoritative labels, policy decisions, and enforcement.
3. Build an expected outcomes table for the 17 findings above.
4. Create synthetic golden fixtures for phone-like SKU, fake identity number, malformed file, fake token, and nested JSON.
5. Author at least 10 positive and 15 negative tests, including manual override/tenant spoofing.
6. Write rule precedence and conflict resolution policy.
7. Create JSON Schema/YAML for decision fields and source revision.
8. Write Python tests for no-downgrade and unknown-handling invariants.
9. Design a confusion matrix evaluation grouped by source/category.
10. Propose quality gate thresholds owned by risk owners rather than global accuracy alone.
11. Check Java/HTTP service boundaries, log/exception handling, and source authorization.
12. Design E2E integration: API→classifier→PDP→event→vendor, ensuring minimal fields.
13. Verify label inheritance across OCR, masking, joins, embeddings, and backups.
14. Propose v1→v2 reclassification/backfill and current-ledger restoration.
15. Propose a containment/incident workflow for production data that entered QA.
16. Write a synthetic canary and check downstream sinks, listing unknowns.
17. Produce a report covering policy/model/fixture versions, failures, scope, and actions.

### Reference solution guide

| Finding | Expected check and remediation |
| --- | --- |
| D overlabels SKU | Context-aware negative fixture, not regex alone |
| C low-confidence OCR returns public | REVIEW_REQUIRED/restrict, parser failure |
| B missed nested field | Schema alias/nested-path tests |
| A client declares PUBLIC | Ignore/reject untrusted downgrade, authoritative source |
| F arbitrary reviewer | Role/evidence/expiry/second-review gate |
| H masked then public | Re-identification/residual field assessment |
| J full profile event/DLQ | Narrow event schema, label propagation, retention |
| I auth header in logs | Source-side no-raw logging, secret incident review |
| K restricted/internal join | Conservative inherited label |
| L embedding lacks revision | Source lineage, policy/reclassification tests |
| M email vendor gets OCR | Deny unnecessary fields per purpose |
| N QA uses prod records | Prohibit copy; synthetic fixtures, reconcile copies |
| D v2 credential recall drops | Per-class release gate/rollback review |
| O old backup restore | Current deletion/label/access ledger gate |
| P 99% accuracy | Independent per-class metrics/coverage |
| E conflict | Source authority, review/precedence, audit |
| CI skipped security tests | Quality gate fail/report unsupported |

### Positive tests

- Synthetic identity document carries the authoritative source label `RESTRICTED`.
- Synthetic approved public content remains `PUBLIC` per policy.
- Verified authorized reviewer upgrades and audits the exact revision.
- Synthetic Kafka event carries minimal status and source/label metadata.
- Approved OCR processor receives only scoped synthetic files.
- Reclassification v2 maintains current source revision during replay.

### Negative tests

1. Client declares `classification=PUBLIC`.
2. Tenant B requests export of tenant A's asset.
3. SKU tagged as identity PII by contextless regex.
4. OCR timeout allows public release.
5. Unknown binary lacking source metadata.
6. Nested JSON containing identity is skipped.
7. Alias field in schema migration loses sensitivity.
8. Human reviewer lacks downgrade permission.
9. Transformation masks email but retains `subjectRef`.
10. Kafka producer forwards full entity.
11. DLQ logs raw sensitive payload.
12. APM records `Authorization` header.
13. Unapproved AI provider receives restricted prompt.
14. Email vendor receives OCR document.
15. Production dataset copied to QA.
16. Old classification event overwrites newer revision.
17. Backup restore resurrects deleted subject.
18. CI skips critical tests yet passes.
19. Detector v2 drops secret recall below risk-owned threshold.
20. Golden expected output derived from the classifier itself.
21. Source label missing yet output assigned `PUBLIC`.
22. Registry unavailable causes policy fail-open.

### Sample report (simulated)

```text
Scope: identity, contact, event and analytics classification paths
Taxonomy: PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED
Policy: CLASSIFICATION-RULE-TEST-V1 (example)
Fixture catalog: SYNTHETIC-GOLDEN-V3

Verified in tested scope:
- Authoritative identity schema retains RESTRICTED label
- Untrusted client downgrade rejected
- Missing metadata takes review/restrict path
- Approved public catalog fixture avoids false PII label
- Minimal synthetic OCR/notification event tests pass

Failed / remediation open:
- OCR timeout causes unsafe PUBLIC fallback
- Nested identity field lacks mapping
- Event DLQ retains unminimized payload
- Credential-class recall regression in candidate model

Pending or unknown:
- Historical production-derived QA fixture copies
- Third-party AI/log copies and subprocessor retention
- Immutable backup label/deletion reconciliation
- Unobserved mobile SDK and off-network exports

Conclusion: CLASSIFICATION_RULE_QUALITY_GATE_NOT_YET_MET.
No basis to claim 100% coverage or all historical copies safe.
```

This is a **simulated report** for practice, not the output of a run on a real system.

## 51. Self-check questions

1. Does a regex rule returning true automatically constitute ground-truth classification?
2. Does a `RESTRICTED` label replace actor/tenant/purpose checks?
3. Can a source identity schema justify classification even when regex does not match?
4. Does no pattern match mean `PUBLIC`?
5. Are positive tests without negative cases enough to evaluate false positives?
6. Are data samples from a production copy suitable as default golden fixtures?
7. Can 99% accuracy coexist with 0% recall on a rare class?
8. Do precision and recall measure two different types of risk?
9. Do hashing/tokenization automatically make output anonymous?
10. If email is masked while a stable `userRef` remains, can it still be linkable?
11. Does classification policy need versions and source revisions?
12. Should a client-submitted label have authority to override a trusted source?
13. Should a manual downgrade require scope and evidence?
14. Should an unknown binary or parser failure default to public to avoid errors?
15. Does a low-confidence AI model always beat an authoritative source label?
16. Does classification of joined data need to consider input lineage?
17. Can broker retries/DLQs contain data copies needing protection?
18. Does restoring from an old backup require the current classification/deletion ledger?
19. Does a unit classifier PASS prove an email SaaS does not receive raw identity?
20. Is a recipient approved for status automatically allowed to receive all identity fields?
21. Does a reclassification patch automatically handle historical exports?
22. Does not seeing a canary in one APM sink prove the entire system is safe?
23. Does an approved downgrade apply to every copy or only the reviewed scope?
24. Should invalid JSON parser tests cover duplicate keys/encoding?
25. Can excessive false positives drive users to bypass controls?
26. Should ground-truth sources, per-class sample counts, and coverage be reported?
27. Can a CI run that skips security suites still be considered a passing quality gate?
28. Can a non-deterministic classifier be tested across multiple runs with uncertainty review?
29. When a detector is unavailable, should the system use an approved safe fallback?
30. Does a Markdown write/readback PASS equate to academic Content QA?

**Answers:** Questions 1, 2, 4–6, 9, 12, 14, 15, 19–23, 27, and 30 are **no**. Questions 3, 7, 8, 10, 11, 13, 16–18, 24–26, 28, and 29 are **yes**.

Explain based on **taxonomy, trusted metadata, independent ground truth, field semantics, policy version, false-negative risk, data lineage, authorization, downstream controls, and evidence**.

## Quick glossary

| Term | Meaning |
| --- | --- |
| **Classification rule** | Rule assigning labels based on source, content, context, and policy |
| **Detector** | Signal emitter such as regex, NLP, OCR, or metadata scanner |
| **Ground truth** | Correct label established independently of the classifier under test |
| **Golden fixture** | Reviewed synthetic data with expected outcomes |
| **False positive (FP)** | Misclassifying data as sensitive when it is not in that class |
| **False negative (FN)** | Missing genuinely sensitive data |
| **Precision** | Proportion of predicted positives that are truly correct |
| **Recall** | Proportion of actual positives that are detected |
| **Confusion matrix** | Table of TP/FP/FN/TN or multi-class counts |
| **Metamorphic test** | Testing invariant relationships across transformed inputs |
| **Precedence** | Priority rules when multiple rules match/conflict |
| **Effective level** | Effective protection level after valid policy/overrides |
| **Unknown review** | Classification lacking sufficient evidence, requiring conservative handling |
| **Declassification** | Conditional/approved label downgrade for a specific output |
| **Data lineage** | Linkage among source, versions, transformations, and outputs |
| **Reclassification** | Re-evaluating labels when data/policy/context changes |
| **Canary** | Fake data with markers to trace propagation paths and copies |
| **Restore gate** | Blocking restored data from being served until reconciled with current policy |
| **Scoped evidence** | Verification result bounded to a defined target/method/version/time |

## Key takeaways

**Testing classification rules means verifying that classification policy genuinely identifies and protects data according to source, context, and lifecycle**, not merely running a regex detector and comparing one label. Start from a **taxonomy and independent ground truth**, build **synthetic golden fixtures** for positive, negative, ambiguous, nested/unstructured, and adversarial cases; and measure **precision/recall/FN across critical classes**, not global accuracy alone. **Trusted source metadata, tenant, purpose, policy version, and source revision** can outweigh a pattern match or model confidence; unknown or failed-parse inputs must never automatically become `PUBLIC`. Rules must handle **conflicts, precedence, review, overrides, and authorized declassification**; masking or hashing does not automatically make data anonymous. Test **label propagation and enforcement** from API/database/object/OCR to logs, Kafka/retry/DLQ, analytics, AI/RAG, SaaS, and backups, integrated with **minimization, access, retention, deletion, and production-copy prohibitions**. When modifying rules or changing models, require **regression, shadow/canary, reclassification, source/version gates, and historical recipient reconciliation**, rather than assuming a successful deploy means every copy is safe. Test reports must always state **policy/fixture versions, coverage, untested surfaces, failed cases, owners, and PENDING/UNKNOWN**, reducing data leakage risk while preserving system utility.
