# Test Anonymization

## 1. Why Test Anonymization?

An education platform prepares a learning-outcomes report for a research partner. The engineering team strips `full_name` and `email`, then exports a CSV containing `course_id`, `age`, `province`, `enrolled_at`, `score`, and `completion_status`. They label the file "anonymous" and share it externally. Yet in a specialized course, only one learner lives in that province, has an uncommon age, and enrolled at a publicly announced time. That record can still be linked back to an individual despite having no name.

In another pipeline, a developer uses `SHA-256(email)` as `learner_id` and labels it anonymized. Anyone holding a list of candidate emails can hash them to match entries, or join the stable token across multiple releases. A masked dataset leaks raw emails into error logs when a transformation fails. An aggregate report contains a single-person cohort, allowing that person's score to be inferred.

These examples illustrate that **anonymization is never proven merely by dropping a few columns or applying a transformation function**. You must test actual outputs, access paths, auxiliary information available to recipients, cross-dataset linkability, release cadence, utility requirements, and auxiliary copies.

**Test anonymization** is the design and execution of tests evaluating whether a transformation satisfies goals to reduce identification, linkage, or inference of individual information **within a defined threat model and release scope**. Outcomes are never a simple boolean `anonymous=true`; reports must specify evidence levels, limitations, and residual risk.

This lesson belongs to the **Testing** chapter of module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. The module governs inventory, classification, and minimization by processing purpose and sharing scope; learners practice masking, collection minimization, retention, deletion, and protection across logs, backups, copies, and test datasets throughout the lifecycle. Therefore, testing anonymization integrates **privacy risk, utility, security access controls, lineage, CI, and lifecycle** rather than running statistics over one CSV file.

### Learning Objectives

After completing this lesson, learners can:

1. Distinguish **anonymization, de-identification, pseudonymization, tokenization, masking, redaction, aggregation, synthetic data**, and **differential privacy**.
2. Establish threat models based on recipients, auxiliary information, linkability, internal vs. external users, duration, and repeated releases.
3. Identify direct identifiers, quasi-identifiers, sensitive attributes, and indirect identifiers across structured data, free text, logs, media, and AI workflows.
4. Understand, test, and articulate limitations of `k-anonymity`, `l-diversity`, `t-closeness`, and uniqueness/linkability measures.
5. Separate privacy-risk evaluation from **utility and business-logic correctness testing** post-transformation.
6. Construct synthetic test fixtures, negative cases, approved thresholds, review gates, and sanitized evidence that does not re-leak sensitive data.
7. Author SQL/Java/JUnit/YAML examples and CI/CD-ready verification workflows.
8. Evaluate risks across reporting, APIs, analytics, test databases, logs, exports, vector indexes, third parties, and post-retention/deletion stages.

## 2. Distinguishing Techniques and Protection Levels

### 2.1. Anonymization

Anonymization transforms data so individuals can no longer be identified within applicable criteria and context. **Assessment depends on who gains access, auxiliary information, technology, and legal/policy frameworks**—no universal button or single check proves data anonymous in every context.

### 2.2. De-Identification

De-identification is a broad term for removing, masking, or transforming identifying elements. Depending on standards and law, de-identified data is not automatically anonymous; state exact scope and methods clearly. Stripping `email` may de-identify direct fields while leaving linkage wide open.

### 2.3. Pseudonymization

Replacing direct identifiers with pseudonyms or tokens while identification remains possible via mapping tables, keys, or auxiliary linkage. It is an **important safeguard**, yet never synonymous with anonymization. Fixed tokens allow linking behavior across multiple releases.

### 2.4. Masking and Redaction

Masking obscures part of a value for specific viewers, such as `le***@example.test`. Redaction strips or obscures regions of content. While source values or mappings persist, UI masking does not scrub PII from APIs, logs, or exports. Test full responses, payloads, and metadata.

### 2.5. Tokenization

Tokenization replaces sensitive values with tokens backed by lookup vaults where reversible. Whenever mappings remain retrievable by the organization, data generally stays linkable. Require vault/key security, purpose scoping, expiration, and access logs—never label data anonymous just because tokens look random.

### 2.6. Generalization, Suppression, Perturbation

- **Generalization:** Replacing exact age 28 with band 25–34, or exact addresses with broad regions.
- **Suppression:** Withholding high-risk records, fields, or cells from output.
- **Perturbation:** Adjusting values under a sound statistical design.

Balance utility and integrity: generalization can still leave unique cohorts; suppression can skew cohorts; ad-hoc random noise lacking privacy calibration is not differential privacy.

### 2.7. Aggregation

Replacing individual records with group statistics, such as completion rates by quarter and course category. Yet single-person groups, overlapping tables, or repeated queries allow inference. Test small-cell disclosure, overlap, and query differencing.

### 2.8. Synthetic Data

Generating fresh records mimicking statistical patterns for testing or development. **Synthetic does not automatically equal anonymous**: overfitting source records, copying rare outliers, or generative-model memorization can expose real individuals. Test privacy, utility, and provenance; use purely invented fixtures for routine development.

### 2.9. Differential Privacy

Differential privacy (DP) establishes parameterized probabilistic bounds limiting how much an output distribution shifts when one individual's contribution is added or removed. It is a property of a **mechanism** and query/training process—not a label slapped onto a noisy table. Examine adjacency, sensitivity, mechanism, `epsilon`, `delta`, composition budgets, and implementations; many DP deployments cover aggregates only.

### 2.10. Comparison Matrix

| Technique | Example Output | Reversibly Linkable? | Testing Focus |
| --- | --- | --- | --- |
| Strip email | Age, province, submission date | Possibly | QIs/linkage, rare combinations |
| UI masking | `a***@example.test` | Possibly via API/logs | Multi-surface leakage |
| Stable HMAC ID | Opaque learner token | Yes via keys/linkage | Key/mapping scope, joinability |
| Token vault | Token replacing contact | Yes via vault | Least privilege, expiry, join scope |
| Generalization | Age band/region | Possibly in small groups | Equivalence classes |
| Aggregation | Completion counts | Yes if small cell/overlap | Suppression, differencing, utility |
| Synthetic data | Fake learners/scores | Yes if cloning originals | Similarity/membership/rare records |
| DP aggregate | Noisy counts | Depends on mechanism bounds | Sensitivity, budget, contribution bounds |

**Rule:** Name techniques accurately. Whenever linkability remains in context, govern the dataset as identifiable/linkable rather than waiving access controls, retention, or protections.

## 3. Threat Models for Anonymization Testing

### 3.1. Who Could Re-Identify Individuals?

Threat models may span:

- Public users viewing an aggregate report.
- Researchers receiving a CSV without internal mapping tables.
- Internal staff holding CRM or course-roster access.
- Analytics vendors retaining stable IDs from prior exports.
- Observers knowing public facts (province, cohort, certificate dates).
- Actors misusing access to logs, backups, or token vaults.

Never declare data "anonymous to everyone" after testing only an outsider lacking auxiliary context.

### 3.2. Realistic Auxiliary Information

Auxiliary context arises from public schedules, authorized graduate rosters, social profiles, notification emails, event calendars, or earlier published reports. Adversaries need not hack systems to link records; re-identification often leverages legitimately public facts.

### 3.3. Release Boundaries

An enclave accessible strictly to NDA-bound researchers under auditing and no-transfer terms differs vastly from an open public download with zero expiration. Identical transformations carry different residual risks. Anchor tests to **audience, region, duration, and recipient contracts**.

### 3.4. Three Core Disclosure Risks

| Risk | Question |
| --- | --- |
| **Identity disclosure** | Can a specific record be tied to a known person? |
| **Attribute disclosure** | Can sensitive traits of a person be inferred even without naming them? |
| **Membership disclosure** | Can someone determine whether a person appears in the dataset? |

Cross-version linkage or stable tokens amplify all three risks.

### 3.5. Sensitivity Extends Beyond Name Columns

Specialized support courses, learning notes, rare schedules, tiny-group grades, or certificate artifacts reveal personal context when combined. Data classification and purposes must inspect semantics rather than only email/phone regexes.

### 3.6. Assumptions and Time Decay

Risk today grows when future datasets publish, ID schemas change, or stronger linking methods emerge. Bind test outcomes to review cadences and event triggers instead of permanent certifications.

### 3.7. Authorization for Privacy Testing

Run linkage/re-identification simulations strictly on synthetic data or inside authorized protected environments under approved scope, methods, and evidence handling. **Never attempt to re-identify real individuals in public data** to demonstrate a flaw: synthetic canaries, uniqueness queries, and controlled simulations suffice.

### 3.8. Threat-Model Contract

```yaml
anonymization_threat_model:
  assessment_ref: ANON-SYNTH-REVIEW-017
  source_ref: learner-completion-dataset
  release_ref: research-quarterly-export-v2
  audience: APPROVED_RESEARCH_PARTNER
  external_auxiliary_information:
    - COARSE_LOCATION_PUBLICATION
    - COURSE_COMPLETION_ANNOUNCEMENTS
  attacker_capabilities: LINK_DATASETS_AND_COMPARE_RELEASES
  sensitive_attributes:
    - assessment_score
    - special_support_flag
  expected_use: AGGREGATE_EDUCATION_RESEARCH
  duration_and_access_ref: RESEARCH_DATA_SHARING_POLICY-v2
  decision_owner_ref: privacy-data-steward
  review_state: NEEDS_TEST_EVIDENCE
```

This illustrative YAML shows a structural model; it does not establish legal basis or risk sign-off.

## 4. Inventory, Classification, and Source Controls

### 4.1. Schema and Data Dictionary

Prior to testing, document meaningful fields, data subjects, direct/indirect/sensitive classifications, relationships, cardinality, temporal granularity, key semantics, and provenance.

| Field | Role | Risk |
| --- | --- | --- |
| `learner_email` | Direct identifier | Immediate identification |
| `learner_ref` | Stable identifier | Cross-dataset linking |
| `age` | Quasi-identifier | Rare age combinations |
| `province` | Quasi-identifier | Links with public rosters |
| `enrolled_at` | Temporal QI | Unique exact timestamps |
| `course_ref` | QI/purpose context | Rare courses |
| `assessment_score` | Sensitive attribute | Score exposure |
| `support_note` | Unstructured sensitive | Names, free text, context |
| `guardian_phone` | Direct ID of third party | Multi-subject data |
| `certificate_pdf` | Embedded/visual identity | Metadata/text/QR codes |

### 4.2. Pre-Transformation Data Lineage

```mermaid
flowchart TD
    SRC[("Learning service / primary DB")]
    CLASS["Classify fields and purpose"]
    PROJ["Select permitted rows / columns"]
    TRANS["Anonymization / de-identification process"]
    TEST["Privacy & utility evaluation"]
    GATE{"Release gate"}
    DEST["Approved research export"]
    Q["Restricted quarantine"]
    LOG[("Safe evidence ledger")]
    SRC --> CLASS --> PROJ --> TRANS --> TEST --> GATE
    GATE -->|"Approved for scope"| DEST
    GATE -->|"Failed / unknown"| Q
    TEST --> LOG
```

Projection deliberately precedes transformation: collecting and exporting fewer fields beats trying to "anonymize" bloated profiles packed with unneeded attributes.

### 4.3. Inspect Copies Outside the Main Dataset

Staging directories, Kafka topics, failed-job DLQs, SQL query logs, backups, log payloads, cached CSVs, analytics extracts, and vendor attachments can all harbor raw PII. Never verify the final output file while leaving raw staging artifacts exposed.

### 4.4. Version Tracking

Record source schema versions, transformation versions, detector rule versions, threat models/audiences, snapshot windows, and release policies. Adding `family_support_note` to a schema must fail or halt CI for classification review.

### 4.5. Tenant and Authorization Boundaries

A pseudonymous scheme might reuse tokens across tenants or leak tenancy via `course_ref`; test recipient/tenant scopes explicitly. Roles permitted to read research datasets do not automatically inherit access to token vaults or source PII.

### 4.6. Classify Derived Features

`completion_probability`, `engagement_cluster`, embeddings, and model predictions can still encode individual inferences. Never downgrade sensitivity merely because new fields look unlike direct names.

### 4.7. Data Minimization Before Anonymization

If researchers need completion rates only, prefer approved aggregates over row-level anonymous CSVs. Where row-level records are justified, tighten fields, precision, time windows, and audiences proportionally.

### 4.8. Assign Owners and Retention

Sources, working extracts, transformed candidates, test evidence, and approved outputs carry separate retention windows. Assign every copy an owner, purpose, region/storage ACL, and disposal schedule—never let staging copies live forever.

## 5. Building a Test Plan: Privacy Risk and Utility Are Separate Gates

### 5.1. Hypotheses to Verify

An effective test plan specifies: source scope; intended output; recipients; likely auxiliary knowledge; owner-approved risk tolerances; business questions that must remain answerable; and prohibited fields/copies.

### 5.2. Privacy Objectives

- Zero direct identifiers across any published surface.
- Zero unapproved/unknown fields in output schemas.
- Quasi-identifier equivalence classes obey small-cell/uniqueness policies.
- No persistent identifiers enabling out-of-scope joins.
- Zero raw PII in logs, error reports, thumbnails, or file metadata.
- Query differencing cannot isolate single learners under the threat model.
- No publishing while threat models or auxiliary assumptions stay unassessed.

### 5.3. Utility Objectives

Transformed outputs must still fulfill valid goals like quarterly completion rates by course family, controlled score distributions, synthetic model validation, or API logic checks. Never pass an output solely for privacy if distorted metrics drive wrong business decisions.

### 5.4. Trade-Offs

Rolling timestamps up to quarters cuts uniqueness yet removes weekly insight; suppressing small cohorts biases comparisons; noise lowers count precision. Approval weighs **valid purpose, context, and risk-utility assessments**, never privacy or utility in isolation.

### 5.5. Test Layers

| Layer | Objective | Sample Test |
| --- | --- | --- |
| Schema gate | No unapproved columns | Unknown fields rejected |
| Format/ID gate | Zero direct identifiers | Synthetic canaries absent |
| Statistical risk | QI group sizes and attributes | Count equivalence classes |
| Linkability | Block unauthorized cross-release joins | Stability/overlap checks |
| Inference | Block membership/attribute inference per model | Authorized simulations |
| Utility | Outputs serve valid purpose | Error/bias/drift checks |
| Lifecycle | No raw copies in logs/backups/CI | Storage/retention checks |
| Authorization | Recipients read strictly scoped releases | Wrong-role/wrong-tenant denials |

### 5.6. Evidence for PASS

"No email matched regex" confirms only what the scanner checked. Strong PASS results document schema, candidate/sample scope, quantitative risk metrics, utility metrics, metadata checks, roles, exceptions, dates, and test versions—naming all uninspected surfaces transparently.

### 5.7. Failure Policy

For high-risk external sharing, FAIL or UNKNOWN privacy gates halt external emission. Hold candidates inside restricted quarantine for remediation and retesting. In test-only CI, fail builds per policy without auto-deleting authoritative source data.

### 5.8. Acceptance Contract

```yaml
anonymization_test_contract:
  test_plan_ref: ANON-RESEARCH-Q4-v3
  source_ref: completion-report-source-v4
  transformation_ref: course-aggregate-v3
  threat_model_ref: PARTNER-RESEARCH-THREAT-v2
  audience_ref: APPROVED-RESEARCH-PARTNER
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completion_count
    - mean_score_band
  prohibited_fields:
    - learner_ref
    - email
    - full_name
    - raw_support_note
    - exact_enrolled_at
  privacy_policy_ref: APPROVED-DISCLOSURE-CRITERIA-v2
  utility_policy_ref: COURSE-REPORT-UTILITY-v2
  unknown_fields: FAIL_CLOSED
  evidence_storage_ref: RESTRICTED-ANON-TEST-EVIDENCE
  review_state: PENDING
```

This illustrative contract sets no universal legal duration or `k` threshold; concrete thresholds require domain definitions, approvals, and verification.

## 6. K-Anonymity: Testing Quasi-Identifier Group Sizes

### 6.1. Definition

A dataset satisfies `k-anonymity` over a chosen set of quasi-identifiers (QIs) when every appearing QI combination occurs at least `k` times within that evaluated release. With `k=5`, no record belongs to a QI group of size 1–4. This **does not guarantee immunity** against attribute disclosure, auxiliary knowledge, or linkage beyond the selected QIs.

### 6.2. Equivalence Classes

Suppose a candidate research extract contains QIs:

```text
age_band | province_group | enrollment_quarter
---------|----------------|-------------------
20-29    | NORTH          | 2026-Q1
20-29    | NORTH          | 2026-Q1
20-29    | NORTH          | 2026-Q1
30-39    | SOUTH          | 2026-Q1
30-39    | SOUTH          | 2026-Q2
```

Rows sharing `(age_band, province_group, enrollment_quarter)` form one equivalence class. Here the first group has 3 rows while the other two have 1 each.

### 6.3. Computing Minimum Group Size

Given an approved QI set:

\[
k_{\mathrm{observed}}=\min_{g \in G} |g|
\]

`G` is the set of QI groups present in the candidate. If empty, `k_observed` is undefined and handled explicitly. This value applies solely to **the tested QI choice and exact release**—never generalize blindly across external auxiliary datasets.

### 6.4. QI Findings Depend on the Threat Model

Evaluating only `(age_band, province_group)` while ignoring a publicly posted `course_ref` leaves individuals identifiable through course/time metadata. Select QIs from recipient linking capabilities, not merely columns ending in `ID`.

### 6.5. High K Fails When Sensitive Values Are Homogeneous

Ten learners sharing `special_support_flag=true` satisfy `k=10` yet reveal the sensitive trait to anyone confirming membership. Pair `k` with **attribute diversity** and sensitive-distribution tests.

### 6.6. Information Loss

Over-broad generalization lumps everyone into huge bands devoid of age, course, or time utility. Pair `k` tests with utility metrics, subgroup bias checks, and analytical accuracy tests.

### 6.7. Sample Rule

```yaml
equivalence_class_policy:
  release_ref: PARTNER-COMPLETION-EXPORT-v2
  quasi_identifiers:
    - age_band
    - province_group
    - enrollment_quarter
  minimum_group_size_ref: DATA_OWNER_APPROVED_K
  no_singleton_groups: true
  unassessed_auxiliary_data: REVIEW_REQUIRED
```

`DATA_OWNER_APPROVED_K` points to a context-bound threshold, never a magic global constant. Checking `no_singleton_groups` never replaces formal risk review.

### 6.8. Warning Against Equating K-Anonymity with Total Anonymity

K-anonymity measures QI group size only; it overlooks temporal trajectories, collusion, overlapping exports, rare attribute inference, unstructured text, and reverse mappings. Record `MET_SPECIFIED_K_CRITERION_IN_SCOPE`, never `ANONYMOUS_FOREVER`.

## 7. L-Diversity and T-Closeness: Mitigating Attribute Inference

### 7.1. Why K Alone Falls Short

If all members of a `k`-anonymous equivalence class share the same low grade, confirming someone's group reveals their grade without singling out a row. `l-diversity` evaluates variety across sensitive attributes inside each class.

### 7.2. Distinct L-Diversity

The simplest form mandates at least `l` distinct sensitive values per class. Yet a class split 99%/1% passes distinct count while still allowing near-certain inference. Stronger variants (entropy, recursive diversity) introduce separate assumptions.

### 7.3. Semantic Similarity

Values `"needs language support"` and `"needs reading-comprehension support"` differ textually yet expose equivalent sensitive meaning. String-based `l`-diversity fails when categories cluster semantically.

### 7.4. T-Closeness

`t-closeness` measures divergence between a class's sensitive distribution and the overall dataset distribution against a chosen distance metric (e.g., Earth Mover's Distance) and threshold `t`. Metric selection depends on ordinality, data types, and design—no single comparison works across all fields.

### 7.5. Limitations of T-Closeness

Highly skewed global distributions or tiny classes retain exposure risks; threat models, auxiliary facts, and release composition still matter. Threshold `t` is a policy/risk choice, not a statutory universal.

### 7.6. Synthetic Example

```text
QI group: province=NORTH, age_band=20-29, quarter=Q1
Number of learners: 12
Sensitive grades: [A,A,A,A,A,A,A,A,A,A,B,B]
Distinct labels: 2
Dominant label share: 10/12
```

With 2 labels, the group satisfies naive `distinct-l=2`, yet an attacker knowing membership predicts grade A with high confidence. Never release small-group grades merely for clearing a diversity threshold.

### 7.7. Purpose-Driven Rule Design

If reports need completion counts only, **omitting raw grades** prevents attribute disclosure outright. Pre-transformation minimization eliminates classes of risk cleaner than tuning `l`-diversity.

### 7.8. Combined Checks

Release gates may combine min QI class size, sensitive attribute distributions, small-cell limits, cross-release risk, privacy/utility trade-offs, and human review—never relying on one standalone metric as proof of anonymity.

## 8. Differential Privacy: Testing Mechanisms Rather Than Regexing Files

### 8.1. Recognizing the Goal

DP fits controlled aggregate publishing, model training, or budgeted query APIs. It bounds probabilistic output shifts between neighboring datasets rather than asserting "every row was masked."

### 8.2. Core Formulation

For a randomized mechanism `M`, neighboring datasets `D` and `D'`, and measurable outcome set `S`, `(ε,δ)-DP` requires:

\[
\Pr[M(D)\in S]\le e^{\varepsilon}\Pr[M(D')\in S]+\delta.
\]

Define **adjacency** (adding/removing one person vs. one event), contribution bounds, sensitivity, and mechanism upfront—never pick a small `ε` while omitting mechanism bounds.

### 8.3. Query Sensitivity

Counting distinct learners (1 contribution max per person) has sensitivity 1, whereas counting submission attempts can reach thousands per person. Without bounding per-person contributions before adding noise, user-level DP claims fail.

### 8.4. Composition Budgets

Repeated queries or noisy views over one dataset accumulate privacy loss. Track budgets per data subject, dataset, period, and mechanism—never reset budgets on dashboard refresh to yield cleaner charts.

### 8.5. Testing Distributions and Implementations

Unit/property tests verify clipping/bounding, proper PRNG/seed hygiene, calibrated noise distributions, `epsilon`/`delta` accounting, bypass prevention, and reproducible statistical checks in test environments. Ten test runs do not "prove" DP guarantees; audit algorithms, implementations, and assumptions.

### 8.6. Randomness Is Not Differential Privacy

Adding `Math.random()*3` or shuffling rows does not establish DP. Uncalibrated Gaussian noise proves nothing. Adopt vetted libraries/mechanisms and audit exact configurations and versions.

### 8.7. DP and Utility

Small cohorts suffer high relative noise; document error bounds, suppression rules, biases, and postprocessing constraints. Avoid making high-stakes individual decisions from heavily noised estimates alone.

### 8.8. DP Never Covers Uncontrolled Raw Copies

A DP dashboard leaves raw events in source DBs, logs, Kafka, warehouses, caches, and partner exports untouched. DP bounds specific mechanism outputs—raw copy lifecycles and ACLs remain mandatory.

## 9. Linkability, Uniqueness, and Repeated Releases

### 9.1. Uniqueness

A unique QI row inside a release carries elevated linkability relative to larger classes. Still, uniqueness neither guarantees re-identification nor does 0% sample uniqueness ensure full safety.

### 9.2. Cross-Dataset Linkability

A stable `learner_token` spanning gradebooks, course-access logs, and support extracts enables long-term profiling. Even free of direct PII, stable tokens act as strong linking keys.

### 9.3. Aggregate Differencing Attacks

Suppose a dashboard reports "all completions" and lets recipients filter out one tiny cohort/course. Subtracting the two counts isolates an individual's outcome. Test overlapping filters, consecutive releases, and query budgets—not isolated per-table cell sizes.

### 9.4. Temporal Fingerprints

Exact submission timestamps, course enrollment sequences, or activity timings quickly become unique. Across periodic exports, identical trajectories act like fingerprints even when single quarters look coarse.

### 9.5. Metadata Joinability

Filenames, Excel sheet tabs, embedded PDF properties, vector source IDs, URL slugs, row order, record counts, and `auditRef` values act as hidden join keys. Inspect containers and metadata alongside main table columns.

### 9.6. Testing Membership Inference

When releasing datasets or models built from personal records, assess whether observers distinguish members from non-members. Run approved synthetic canary simulations under defined attacker models—never hunt real people.

### 9.7. Repeated Snapshots

Q1 and Q2 snapshots using shifting age bands or course groupings allow differencing that isolates individuals. Release gates need output history and composition checks rather than testing the latest snapshot alone.

### 9.8. Shifting Auxiliary Knowledge

New graduate announcements or certificates published after an export erode past anonymization safety. Define review triggers for shifts in audience, auxiliary facts, or release terms—acknowledging already-downloaded public data cannot be clawed back.

## 10. Testing Pseudonymization, Tokenization, and Hashing

### 10.1. Key Questions

Verify whether tokens reverse via vaults/keys, remain stable across exports, succumb to dictionary attacks, leak into logs/URLs, spread to external recipients, or support rotation/revocation. **Never call random-looking UUIDs anonymous.**

### 10.2. SHA-256 of Email

`SHA-256(lowercase(trim(email)))` produces identical digests everywhere; because emails follow predictable domains/formats, attackers hash candidate lists to match them. Proper salting/HMAC hardens against guessing under a threat model, yet tokens remain linkable and keys/mappings retain lifecycles.

### 10.3. Purpose-Scoped HMAC

```text
purposeA_token = HMAC(keyA, canonical_learner_identifier)
purposeB_token = HMAC(keyB, canonical_learner_identifier)
```

Distinct secret keys impede cross-purpose joins for holders lacking keys. Even then, **data is not automatically anonymous**—shared QIs/metadata, leaked keys, or overbroad vault access still bridge identities.

### 10.4. Collision and Stability Tests

Verify collision bounds on synthetic inputs, canonicalization (casing, Unicode normalization, whitespace, nulls), intra-scope consistency, and **cross-scope unlinkability where mandated**. Token rotation needs migration/retention controls so old tokens do not linger in backups.

### 10.5. Vault Access

Where vaults map tokens↔identities, test denials for unauthorized analysts/vendors, JIT/break-glass auditing, key rotation/retention, and log sanitization. Anonymization tests must never read vaults casually "to verify names" without authority.

### 10.6. Partial Masking

`learner***@domain.test` exposes domains and naming patterns; `***-***-1234` joins readily with auxiliary context. Evaluate context and entropy—"asterisks rendered" tests UI presentation, not anonymization.

### 10.7. Hashing Does Not Replace Field Minimization

If a model requires course-group counts only, sending `hash(email)` to a vendor leaks an unnecessary stable person feature. Never ship hashed IDs merely for convenient debugging or joins.

### 10.8. State Scope Limitations Honestly

Report `PSEUDONYMIZED_WITH_PURPOSE_SCOPED_KEY` and `TOKEN_VAULT_RESTRICTED` instead of `ANONYMOUS`, making residual linkage, utility, and storage risks clear to decision-makers.

## 11. Testing Synthetic Data and Source Memorization

### 11.1. Two Generation Paths

**Rule-based synthetic data** invents fake records obeying domain rules (courses, valid ages, attempts, FKs). **Model-generated synthetic data** learns source distributions to synthesize records. Both require utility testing; model-generated outputs also demand membership, nearest-neighbor, and memorization checks.

### 11.2. Disguised Clones Are Not Synthetic

Swapping `full_name` and `email` while copying exact timestamps, rare courses, support notes, scores, and stable IDs produces linkable production-derived data. Never mislabel disguised clones as synthetic.

### 11.3. Exact Duplicate Detection

For model-generated outputs, check normalized exact matches across multi-field tuples and rare combinations against source within a protected enclave—never print matched rows in CI logs. Whole-row hashing misses near-duplicates differing by one field; test field-level combinations.

### 11.4. Nearest-Neighbor and Rare Records

Measuring distance between synthetic and real rows requires proper scaling and encoding. A model can memorize rare outliers verbatim while macro-distributions look clean. Inspect high-risk outliers rather than relying on average distances alone.

### 11.5. Membership Inference Under Threat Models

Evaluate whether synthetic outputs enable distinguishing training members from non-members under approved baselines and attacker capabilities. Use controlled synthetic/canary splits rather than targeting live public datasets.

### 11.6. Utility Tests

Synthetic data must honor domain invariants: non-negative attempts, valid completion states, tenant boundaries, sensible timestamps, FK integrity, error edge cases, and retention cutoffs. Matching aggregate distributions alone can silently drop rare business paths.

### 11.7. Overfitting and Generalization

Generating plausible records does not verify privacy. When memorization risk exceeds policy bounds, constrain model capacity, strengthen regularization/DP synthesis, or exclude real training records altogether based on specialist assessment.

### 11.8. Publishing Synthetic Datasets

Public release carries stricter threat models than internal sandboxes. Secure versioned sign-offs, privacy/utility evidence, licenses, and access controls before releasing—never publish merely because "a synthetic generator produced it."

## 12. Unstructured Text: Names, Notes, Prompts, and Exception Messages

### 12.1. Regex Alone Is Inadequate

An email regex catches `learner17@example.test` yet misses uncommon personal names, free-form street addresses, unformatted IDs, family references, or contextual clues. Detectors always incur false negatives and false positives.

### 12.2. Structured + Contextual Analysis

Inspect schema fields, NER candidates, format dictionaries, and risk-sampled human reviews inside protected environments. Never send raw free text to external scanners lacking approved processing terms and contracts.

### 12.3. Prompts and RAG

AI pipelines copy raw `support_note` text into prompts, retrieved chunks, tool outputs, responses, and external provider logs. Inspect **the actual assembled outbound requests** and downstream sinks under authorization, not merely the initial redacted CSV.

### 12.4. Contextual Identifiers

Phrases like "the sole graduate on date X at center Y" uniquely identify someone without naming them. Review rare event descriptions against the threat model rather than relying strictly on entity spans.

### 12.5. Exception and Error Messages

`throw new IllegalArgumentException("Unknown learner " + email)` pushes PII straight into error trackers and logs. Emit safe `reasonCode`/`requestRef` tokens and block raw exception payloads from CI/external alerts.

### 12.6. HTML/Markdown and Hidden Text

Hiding elements via CSS or comments leaves raw source intact. Markdown front matter, embedded links, alt text, code fences, and metadata carry PII too. Inspect **raw bytes, DOM, and serialized output**, not visual rendering alone.

### 12.7. Languages, Unicode, and Variants

Diacritics, abbreviations, alternate Unicode normalization, whitespace/punctuation splits, and OCR noise defeat naive detectors. Build synthetic multilingual/diacritic fixtures rather than trusting ASCII-only English regexes.

### 12.8. Over-Redaction Breaks Utility

Stripping every course or status term from support tickets destroys triage utility. Validate utility alongside purpose-safe replacements (e.g., generic course codes) without leaking raw PII just to preserve accuracy.

## 13. Images, Video, Audio, Documents, and Metadata

### 13.1. Visual Anonymization Spans Layers

Blurring a name on a screenshot misses faces, ID badges, QR codes, background text, EXIF metadata, thumbnails, and embedded originals. Inspect both rendered views **and** internal containers.

### 13.2. PDF and Office Documents

PDFs hide searchable text/OCR layers, annotations, embedded files, XMP metadata, and raw bitmaps. DOCX/PPTX/XLSX retain comments, tracked changes, hidden sheets, alt text, and embedded objects. Drawing opaque boxes over text often leaves selectable text intact underneath.

### 13.3. Audio

Voices, spoken names, background chatter, transcripts/captions, diarization tags, and filenames identify speakers. Redacting transcripts while publishing raw unreviewed audio still leaks identity.

### 13.4. Video

Faces, voices, name tags, location cues, notification pop-ups, and frame metadata re-identify subjects. Blurring one frame fails across motion; inspect tracks and segments proportionally.

### 13.5. EXIF/GPS and Thumbnails

Photos store EXIF GPS, device IDs, and edit history. Pipelines may cache original thumbnails separately; test metadata stripping and thumbnail lifecycles.

### 13.6. QR Codes and Encoded Payloads

ID badges and certificates embed linkable URLs/tokens in QR codes; blurring text leaves QR payloads readable. Decode and validate containers and signed URLs in protected labs.

### 13.7. Processing Tool Logs

OCR engines, transcription SaaS, and media redactors may retain raw inputs, debug dumps, and outputs. Audit contracts, purposes, retention, and copies alongside output files.

### 13.8. Verification Evidence

Never attach raw before/after PII images to public CI logs; store manual-review artifacts in restricted storage with `caseRef`, TTLs, and sanitized summaries. Filenames ending in `_anonymized.pdf` prove nothing on their own.

## 14. Location, Time, and Behavioral Trajectories

### 14.1. Event Sequences Act as QIs

Logins at 05:12, 08:37, and 20:05 paired with courses/locales/devices quickly distinguish individuals. Coarsening individual timestamps fails if long behavioral trajectories stay linkable.

### 14.2. Location Generalization

Dropping street addresses to provinces can still single out learners in sparse specialties. Group regions by population density and business need while evaluating rare combinations—zip prefixes or rounded coordinates never guarantee `k`.

### 14.3. Time Bucketing

Bucketing `submitted_at` into calendar weeks or quarters reduces temporal uniqueness. Yet a single learner active that week still exposes scores. Test small cells alongside utility instead of assuming bucketing always suffices.

### 14.4. Event Sequence Fingerprints

Completing 12 courses in a rare order links directly to public badge profiles. Aggregate to course categories or histograms upstream whenever exact sequences are unneeded.

### 14.5. Repeated Disclosures

Publishing quarterly completions followed by monthly slices with course filters exposes differences. Review release histories and query composition instead of clearing each dashboard individually.

### 14.6. Small Cohorts

In a 3-person class, age bands and regions yield singletons instantly. Thresholds tuned on large tenants fail on small tenants; evaluate per audience/cohort rather than company averages.

### 14.7. Nulls and Outliers

`NULL` or `"other"` forms its own rare equivalence class; test nulls, unknowns, and outliers under the threat model rather than filtering them out with `WHERE` and ignoring distortion.

### 14.8. Temporal Utility

Weekly dropout analysis breaks under yearly generalization. Use protected enclaves releasing only reviewed aggregates—or budgeted DP queries—instead of stripping all utility or leaking raw rows.

## 15. Quantitative Risk Metrics and What They Do Not Prove

### 15.1. Uniqueness Rate

\[
\text{sample uniqueness rate} =
\frac{\text{records in size-1 QI classes}}
{\text{total records in sample}}.
\]

This describes only the sampled QI table, not population-wide re-identification odds. Never equate 0% sample uniqueness with permanent safety.

### 15.2. Minimum Class Size and Distribution

Examine `min group size`, fraction below threshold, median/P5, and size histograms; a single `min=1` matters even when 99% sit in large classes. Include data class, purpose, and coverage metadata.

### 15.3. Attribute Concentration

Measure sensitive-value dominance, entropy, or related statistics per class. When 95% of one class shares a sensitive trait, exposure stays high despite distinct counts ≥2; pair privacy metrics with utility checks.

### 15.4. Cross-Release Linkability

Measure overlap of pseudonyms, date/course buckets, or fingerprint tuples across releases in controlled tests. Report counts and risk tiers via protected `evidenceRef` rather than printing matched identities.

### 15.5. Suppression Rate

\[
\text{suppression fraction} =
\frac{\text{records removed under a defined rule}}
{\text{records eligible before suppression}}.
\]

High suppression skews research findings. Track rates by cohort/reason for bias while avoiding exposing sensitive tiny-cohort counts on public dashboards.

### 15.6. Distance and Similarity

In synthetic generation, nearest-neighbor or distributional metrics spot near-clones depending on distance choices and encodings. Never run raw Euclidean distance over email strings or grades and treat it as privacy proof.

### 15.7. Simulated Attack Success Estimates

Authorized re-identification/inference simulation outcomes depend heavily on attacker priors, pool sizes, and matching algorithms. A successful synthetic attack confirms a vulnerability; a failed test never guarantees every real adversary will fail.

### 15.8. Coverage, Confidence, and Uncertainty

Attach dataset version, QI/sensitive fields, audience, sample/population scope, detector limits, run timestamps, policy refs, and owners to every metric. Where unstructured, media, backup, or vendor surfaces went unchecked, report `PARTIAL/UNKNOWN` instead of "fully anonymized."

## 16. Utility Tests: Safer Data Must Still Serve Its Purpose

### 16.1. Define Use Cases Upfront

For example: "Report quarterly completion counts by course group to track cohort trends." When exact grades or learner IDs are unneeded, test utility against approved trends rather than profile reconstruction.

### 16.2. Statistical Fidelity

Inside protected environments, measure divergences in aggregate counts, approved means/medians, category shares, trends, and rank stability against reference data. Never copy raw reference sets into public CI to compute diffs.

### 16.3. Business Invariants

Anonymized/synthetic test sets must uphold logic invariants: `attempt_no >= 1`, `completion_state=FINAL` matching rules, valid score ranges, valid `course_ref` schemas, coherent timestamps, tenant boundaries, and uniqueness rules.

### 16.4. Cohort Bias

Suppression/aggregation can erase rare groups from analysis. Measure error/suppression rates across authorized cohorts inside protected environments without publishing tiny subgroup counts or PII in reports. Where access forbids checking a subgroup, mark `UNKNOWN`.

### 16.5. Temporal Utility

Quarterly granularity supports annual reviews while blinding daily enrollment monitors. Privacy and business owners must align on acceptable granularity pre-gate rather than letting developers sneak precision back in.

### 16.6. Test-Data Utility

Unit/integration tests rarely need true production distributions when checking validation, races, or error handling. Build purely synthetic fixtures packing critical edge cases instead of sacrificing privacy for "realism."

### 16.7. Baselines and Thresholds

Utility thresholds trace directly to intended uses and owner-approved tolerances (`max_aggregate_error_ref`, `max_suppression_bias_ref`) rather than inventing ±1% across every table.

### 16.8. Dual Gate Failures

Outputs passing privacy while failing utility mislead decisions and should not ship; outputs passing utility while failing privacy must never ship. Hold outputs in restricted quarantine whenever either gate reads `UNKNOWN`.

## 17. SQL: Checking QI Group Sizes and Uniqueness on Synthetic Data

### 17.1. Hypothetical Test Table

```sql
CREATE TABLE test_candidate_completion (
    synthetic_row_ref       VARCHAR(80) PRIMARY KEY,
    age_band                VARCHAR(24) NOT NULL,
    province_group          VARCHAR(40) NOT NULL,
    enrollment_quarter      VARCHAR(12) NOT NULL,
    course_group            VARCHAR(60) NOT NULL,
    score_band              VARCHAR(12),
    completion_state        VARCHAR(24) NOT NULL
);
```

Run strictly on synthetic/candidate extracts in authorized environments. Because `synthetic_row_ref` becomes a joinable technical key if leaked, strip it from exported outputs.

### 17.2. Synthetic Seed

```sql
INSERT INTO test_candidate_completion
  (synthetic_row_ref, age_band, province_group,
   enrollment_quarter, course_group, score_band, completion_state)
VALUES
  ('SYN-01', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'A', 'FINAL'),
  ('SYN-02', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'B', 'FINAL'),
  ('SYN-03', '20-29', 'NORTH', '2026-Q1', 'BACKEND', 'A', 'FINAL'),
  ('SYN-04', '30-39', 'SOUTH', '2026-Q1', 'DATA', 'C', 'FINAL'),
  ('SYN-05', '30-39', 'SOUTH', '2026-Q2', 'DATA', 'C', 'FINAL');
```

All rows are synthetic; zero live PII or real research data.

### 17.3. Counting Equivalence Classes

```sql
SELECT age_band, province_group, enrollment_quarter,
       COUNT(*) AS class_size
FROM test_candidate_completion
GROUP BY age_band, province_group, enrollment_quarter
ORDER BY class_size, age_band, province_group, enrollment_quarter;
```

This yields one class of size 3 and two classes of size 1. Whenever `course_group` acts as a QI in your threat model, include it in `GROUP BY`—never certify safety from an incomplete QI tuple.

### 17.4. Summary Risk Metrics

```sql
WITH class_sizes AS (
    SELECT COUNT(*) AS class_size
    FROM test_candidate_completion
    GROUP BY age_band, province_group, enrollment_quarter
)
SELECT
    MIN(class_size) AS observed_k,
    SUM(CASE WHEN class_size = 1 THEN class_size ELSE 0 END)
        AS records_in_singletons,
    COUNT(*) AS equivalence_class_count
FROM class_sizes;
```

This emits group sizes only. On production-derived runs, even singleton counts in small cohorts require restricted reporting rather than public dashboards.

### 17.5. Evaluating Policy Thresholds

```sql
WITH class_sizes AS (
    SELECT COUNT(*) AS class_size
    FROM test_candidate_completion
    GROUP BY age_band, province_group, enrollment_quarter
)
SELECT
  CASE
    WHEN COUNT(*) = 0 THEN 'EMPTY_OR_NOT_EVALUABLE'
    WHEN MIN(class_size) >= :approved_k_threshold THEN 'K_CRITERION_MET'
    ELSE 'K_CRITERION_FAILED'
  END AS k_test_outcome
FROM class_sizes;
```

Supply `:approved_k_threshold` from approved policy (validating `>=2` or specific policy rules) without hardcoding arbitrary thresholds to claim anonymity. Remember this evaluates **one criterion**, not a complete release verdict.

### 17.6. Distinct Attribute Diversity

```sql
SELECT
    age_band,
    province_group,
    enrollment_quarter,
    COUNT(*) AS class_size,
    COUNT(DISTINCT score_band) AS distinct_score_bands
FROM test_candidate_completion
GROUP BY age_band, province_group, enrollment_quarter;
```

Since SQL `COUNT(DISTINCT ...)` skips `NULL`, define explicit null semantics. Distinct counts ignore entropy, dominant shares, and value distances.

### 17.7. Re-Evaluating Post-Suppression

Compute class sizes inside protected storage, apply approved suppression, and **recompute risk metrics on the actual outgoing candidate**. Suppressing rows in one table while exposing unadjusted totals elsewhere reintroduces differencing leaks.

### 17.8. Never Dump Raw PII into CI

When testing on production-derived extracts is authorized, execute inside restricted compute and emit only safe aggregate metrics and evidence refs—never `SELECT *` into JUnit logs or shared CSVs merely to verify `k`.

## 18. SQL: Small-Cell Gates, Aggregation, and Cross-Release Differencing

### 18.1. Aggregate Counts

```sql
-- Illustrative source table in an authorized environment.
SELECT
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE completion_state = 'FINAL'
  AND tenant_ref = :verified_tenant_ref
GROUP BY date_trunc('quarter', completed_at), course_group;
```

Aggregation does not guarantee anonymity. Require small-cell policies, cross-release/filter overlap checks, bias/utility reviews, and zero/unknown handling.

### 18.2. Small-Cell Gate in Protected Compute

```sql
WITH counts AS (
    SELECT course_group,
           COUNT(DISTINCT learner_ref) AS people_count
    FROM learning.learning_completion
    WHERE completion_state = 'FINAL'
      AND tenant_ref = :verified_tenant_ref
    GROUP BY course_group
)
SELECT
    course_group,
    CASE
      WHEN people_count >= :approved_cell_threshold
        THEN people_count
      ELSE NULL
    END AS public_count,
    CASE
      WHEN people_count >= :approved_cell_threshold
        THEN 'RELEASE_CANDIDATE'
      ELSE 'SUPPRESSED'
    END AS disclosure_state
FROM counts;
```

Check further whether totals/quarters/overlaps reconstruct suppressed cells or whether `course_group` names themselves leak context. Enforce suppression upstream; emitting `NULL` alone does not guarantee safety.

### 18.3. Complementary Suppression

If a total reads 18 and two groups show 10 and 7, the lone suppressed cell obviously equals 1. Apply complementary suppression on sibling cells/totals, constrain filters, or adopt budgeted DP queries per release review.

### 18.4. Noise vs. Suppression

Noise requires calibrated mechanisms and budgets; suppression fails when overlapping dashboards expose differences. Treat both as tools with explicit trade-offs rather than stacking them arbitrarily to boast "double protection."

### 18.5. Multi-Tenant Aggregations

Per-tenant reports over tiny cohorts still expose learners even when company-wide totals exceed thousands. Evaluate against the **specific authorized audience** (tenant admin, research partner, public) rather than global volume.

### 18.6. Differential Release Checks

Track prior releases in a restricted catalog (`releaseRef`, `filterSetRef`, `queryDefinitionVersion`, `privacyBudgetRef`, `scope/recipient`) to audit cross-release differencing without copying raw historical rows.

### 18.7. Accuracy Controls

Row counts can diverge from `COUNT(DISTINCT learner_ref)`; test grain and business rules for completion. Anonymizing a report that mistakenly counts attempts as people remains a bug—privacy and accuracy both matter.

### 18.8. Server-Side Query Policy Enforcement

Never let clients pass `approved_cell_threshold` via query parameters; resolve thresholds, permitted dimensions, authorization, and tenant scoping server-side. SQL output remains an unapproved candidate until format/copy gates clear.

## 19. Java/Spring Boot: DTO Projections and Policy Boundaries

### 19.1. Never Serialize Full Entities

Anti-pattern:

```java
// Never serialize entities containing emails, notes, grades, and tokens.
return learnerRepository.findAll();
```

Even authenticated research endpoints demand **dedicated output contracts**; backend DB access does not entitle recipients to every column.

### 19.2. Minimized Output Record

```java
package com.example.learning.privacy;

public record CompletionResearchRow(
        String ageBand,
        String provinceGroup,
        String enrollmentQuarter,
        String courseGroup,
        String completionState
) {}
```

While free of raw emails/names, this DTO still carries QIs where a singleton remains linkable. Projection is layer one, not complete anonymization.

### 19.3. Service Interface

```java
package com.example.learning.privacy;

import java.util.List;

public interface AnonymizationCandidateService {
    List<CompletionResearchRow> generateRestrictedCandidate(
            AuthorizedResearchScope scope);
}
```

`AuthorizedResearchScope` is an illustrative domain type constructed strictly from verified principals, purposes, tenants, and policies—never accept raw caller `tenantRef` strings marked `approved=true`.

### 19.4. Policy Gate

```java
package com.example.learning.privacy;

public interface ResearchReleaseGate {
    ReleaseDecision evaluate(
            AuthorizedResearchScope scope,
            AnonymizationTestEvidence evidence);
}
```

Concrete `ReleaseDecision` and `AnonymizationTestEvidence` types validate privacy, utility, coverage, and evidence versions while **failing closed by default** on unknown high-risk outcomes.

### 19.5. Release Stages

```text
REQUESTED
  → AUTHORIZED_FOR_SOURCE_ACCESS
  → CANDIDATE_CREATED_IN_RESTRICTED_ZONE
  → TESTED_PRIVACY_AND_UTILITY
  → APPROVED_FOR_SPECIFIC_RECIPIENT
  → EXPORTED_WITH_RETENTION
  → MONITORED_OR_REVOKED_AS_POSSIBLE
```

Never push candidates directly to public S3 URLs when transform jobs finish. Passing technical tests never grants legal/contract approval where sharing lacks authorization.

### 19.6. Error Messages

Avoid throwing `new IllegalArgumentException("Unsafe learner " + learnerEmail)` into logs. Record sanitized `reasonCode`, `releaseRef`, and `evidenceRef` in protected audits, holding any required raw diagnostic samples strictly inside restricted enclaves.

### 19.7. Spring Profiles

Dev/test profiles often turn on verbose logging and wider datasets. Verify effective runtime configuration and CI artifacts rather than assuming `application-prod.yml` guards against environment overrides or HTTP client loggers.

### 19.8. Access Lifecycles

Grant research recipients access **strictly to approved releases**, barring queries against staging candidates, token vaults, raw training splits, or hidden files. Enforce expiration, auditing, and contract limits—anonymization never replaces authorization.

## 20. Java/JUnit: Testing Schemas, Synthetic Canaries, and QI Groups

### 20.1. Fixture Rules

Use purely synthetic inputs (`learner17@example.test`, `SYNTH-PII-CANARY-017`) instead of live user data to test mappers. Where production-derived risk assessments are authorized, execute inside protected enclaves emitting sanitized summaries only.

### 20.2. Unit Testing Output Schema

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import java.lang.reflect.RecordComponent;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class CompletionResearchRowSchemaTest {
    @Test
    void approvedOutputHasOnlyExpectedFields() {
        Set<String> fields = List.of(
                CompletionResearchRow.class.getRecordComponents())
                .stream()
                .map(RecordComponent::getName)
                .collect(Collectors.toSet());

        assertEquals(Set.of(
                "ageBand", "provinceGroup",
                "enrollmentQuarter", "courseGroup",
                "completionState"), fields);
    }
}
```

Because mappers may expose extra getters or Jackson properties beyond record components, reflection alone is incomplete—**test actual serialized JSON bytes**, nested fields, HTTP headers, stack traces, and Jackson configs.

### 20.3. Testing K-Criterion in Pure Java

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class EquivalenceClassCriterionTest {
    record Row(String ageBand, String region, String quarter) {}
    record QI(String ageBand, String region, String quarter) {}

    int minimumClassSize(List<Row> rows) {
        if (rows.isEmpty()) {
            throw new IllegalArgumentException("empty candidate");
        }
        Map<QI, Long> classes = rows.stream()
                .collect(Collectors.groupingBy(
                        r -> new QI(r.ageBand(), r.region(), r.quarter()),
                        Collectors.counting()));
        return classes.values().stream()
                .mapToInt(Long::intValue)
                .min()
                .orElseThrow();
    }

    @Test
    void singletonGroupFailsAnIllustrativeK3Criterion() {
        var rows = List.of(
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("20-29", "NORTH", "2026-Q1"),
                new Row("30-39", "SOUTH", "2026-Q1"));
        assertEquals(1, minimumClassSize(rows));
        assertFalse(minimumClassSize(rows) >= 3);
    }
}
```

`k=3` acts purely as an **illustrative failing threshold**, never a sufficient standard for real releases. This check omits sensitive-attribute diversity, auxiliary knowledge, and cross-release linkage.

### 20.4. Canary Leak Test in Serialized JSON

```java
package com.example.learning.privacy;

import static org.junit.jupiter.api.Assertions.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class SafeOutputSerializationTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void serializedRowDoesNotContainSyntheticIdentifier() throws Exception {
        var candidate = new CompletionResearchRow(
                "20-29", "NORTH", "2026-Q1", "BACKEND", "FINAL");

        String json = mapper.writeValueAsString(candidate);

        assertFalse(json.contains("learner17@example.test"));
        assertFalse(json.contains("SYNTH-PII-CANARY-017"));
        assertFalse(json.contains("learnerEmail"));
    }
}
```

**Important Limitation:** This merely proves a hardcoded DTO lacks canaries. Stronger tests feed **synthetic canary inputs** through real mappers/services/APIs, inspecting payloads, errors, logs, and export files—never claim anonymization from testing inputs devoid of canaries upfront.

### 20.5. Positive Mapping Tests

Feed synthetic records packed with emails, grades, phones, and notes into the real mapper, verifying safe outputs alongside zero forbidden values. If an API returns `CompletionResearchRow` while logging the raw entity underneath, integration privacy gates must fail.

### 20.6. Negative Schema Tests

Add `studentEmail` to the source DTO and assert fail-closed unknown-field handling. Explicit allowlists prevent silently exporting new fields while still preserving required utility fields.

### 20.7. Null and Outlier Tests

Test null provinces, age 99, rare courses, single-learner cohorts, repeated attempts, and Unicode text. Missing/unknown values form unique classes—never strip them via `WHERE` clauses just to claim safety.

### 20.8. Treat Sample Code as Illustrative Architecture

Real suites depend on project Spring Boot/JUnit versions paired with policy thresholds, actual serialization, real authorization, restricted job outputs, and integration tests. These snippets illustrate patterns rather than providing certification or replacing privacy reviews.

## 21. Property-Based, Metamorphic, and Regression Testing

### 21.1. Property-Based Tests

Generate synthetic inputs spanning QI combinations, nulls, rare groups, date granularities, and shifted distributions. Assert across candidates that forbidden fields vanish, policy-required group sizes hold, unknown classifications halt, and utility invariants remain intact.

### 21.2. Metamorphic Testing

Verify output invariants under controlled input perturbations:

- Appending a row in a fresh QI class never slips past small-cell gates while undersized.
- Changing synthetic emails leaves approved aggregate counts unchanged.
- Reordering requests never injects row identifiers.
- Passing untrusted client debug flags never exposes raw fields.

Match assertions to algorithm properties; randomized DP mechanisms will not return identical counts across runs.

### 21.3. Golden Schema Snapshots

JSON schema snapshots catch unapproved field creep. Store strictly synthetic golden fixtures—never commit live API payloads or production-derived rows. Trigger classification and release re-reviews on schema updates.

### 21.4. Differential Utility Tests

Compare reference queries inside restricted source compute against transformed candidate queries under owner-approved tolerances, exporting sanitized summaries rather than shipping joined raw CSVs to CI.

### 21.5. Cross-Release History Regression

A safe Q1 release combined with an added Q2 filter can isolate rare groups. Maintain sanitized release manifests and simulated cross-release differencing tests on synthetic datasets instead of checking snapshots in isolation.

### 21.6. Gate Mutation Testing

On test branches/sandboxes only, temporarily drop suppression, re-inject exact timestamps, refine `province_group` down to districts, re-add stable tokens, or bypass utility checks—confirming tests reliably catch every regression.

### 21.7. Negative Authorization Tests

Verify developers lacking raw vault access cannot abuse debug routes to read sources, and research partners access only approved releases rather than staging candidates or prior failed outputs—testing APIs and object URLs alike.

### 21.8. Determinism vs. Randomness

Fixed PRNG seeds make synthetic test generators reproducible without providing privacy; for DP, test deterministic budgeting/clipping separately from statistical mechanism checks without freezing production noise seeds.

## 22. CI/CD: Release Gates Must Never Leak Data

### 22.1. Sample Pipeline

```mermaid
flowchart TD
    CHANGE["Schema / transformation change"]
    STATIC["Field allowlist and classification checks"]
    UNIT["Synthetic unit/property tests"]
    PROTECTED["Restricted privacy evaluation job"]
    UTILITY["Purpose-specific utility tests"]
    REVIEW{"Evidence and owner approval?"}
    RELEASE["Approve scoped release"]
    HOLD["Hold candidate in restricted zone"]
    AUD[("Safe evaluation evidence")]
    CHANGE --> STATIC --> UNIT --> PROTECTED --> UTILITY --> REVIEW
    REVIEW -->|"Approved"| RELEASE
    REVIEW -->|"Failed/unknown"| HOLD
    PROTECTED --> AUD
    UTILITY --> AUD
```

Where production-derived risk evaluation is authorized, execute strictly inside restricted environments emitting safe metrics and `evidenceRef` pointers—never publish raw candidates into shared CI artifacts.

### 22.2. Artifacts Requiring Inspection

Check JUnit XML, assertion diffs, snapshots, coverage/profiler dumps, `*.csv` files, screenshots, failed request bodies, SQL dumps, pipeline debug logs, and object exports. Failing assertions commonly print full expected/actual DTOs containing PII even when normal runs look safe.

### 22.3. CI Logs

Avoid `set -x` or dumping env vars, vendor tokens, or raw inputs. Prevent debug entity logging. Log safe `reasonCode`, counts, `releaseRef`, and protected evidence pointers under audited reviewer access.

### 22.4. Branch and Fork Security

External pull requests/forks must never access production secrets, real datasets, or token vaults. Audit environment protections, runner identities, artifact ACLs, vault scopes, and third-party dependencies.

### 22.5. Static Policy Gate

```yaml
anonymization_ci_gate:
  gate_ref: RESEARCH-EXPORT-PRIVACY-v3
  test_fixture_mode: SYNTHETIC_ONLY
  required_checks:
    - OUTPUT_SCHEMA_ALLOWLIST
    - NO_DIRECT_IDENTIFIERS_IN_OUTPUT
    - QI_RISK_POLICY_CHECK
    - SENSITIVE_ATTRIBUTE_DISCLOSURE_REVIEW
    - CROSS_RELEASE_LINKABILITY_REVIEW
    - UTILITY_CONTRACT_CHECK
    - NO_PII_IN_TEST_REPORTS
    - OUTPUT_DESTINATION_AND_TTL
  unknown_risk: FAIL_CLOSED
  release_authority_ref: DATA_PRIVACY_REVIEW_BOARD
```

This illustrative contract is not a native GitHub Actions/GitLab config; enforce rules actively through tooling and code gates.

### 22.6. Quarantine on Failure

When checks read FAIL or UNKNOWN, keep candidates inside restricted storage with owners and TTLs—never copy "temporary drafts" onto shared drives or paste failing rows into public issue trackers.

### 22.7. Honest Scan Coverage

A CI job inspecting JSON column keys omits hidden XLSX sheets, PDF metadata, vendor logs, and past releases. Report `TESTED_SCOPE` alongside `UNTESTED_SURFACES` without inflating verdicts.

### 22.8. Provenance and Approvals

Record schema hashes/versions, transformation commit refs, policy versions, evidence types, reviewers, dates, recipients, and retention. Strip raw source PII while protecting linkable refs under access controls.

## 23. APIs, Logging, Telemetry, and Data-Copy Surfaces

### 23.1. Safe Response Does Not Mean Safe System

A controller may return clean aggregates while middleware logs raw request bodies or APM ships query params to a vendor. Test end-to-end across source, transform, API, proxy, logs, CDN, and CI—not just JSON serialization.

### 23.2. Headers, Cookies, and Query Strings

`Authorization` headers, cookies, URL `learner_id`, signed links, and `X-User-Email` leak into gateway logs, access logs, and browser history. Keep direct IDs out of URLs; verify redaction and ACLs.

### 23.3. Error Responses

Validation messages like `"Invalid learner profile: ..."` echo raw inputs. Return generic error codes and `requestRef`s. Test malformed payloads, timeouts, serializer crashes, stack traces, and invalid paths—failure paths leak PII most often.

### 23.4. Spring Actuator and Debug Endpoints

Depending on configuration, `heapdump`, environment, config, trace, and logger endpoints leak runtime state or flip on verbose logging. Inspect actual runtime exposure, authorization, and network restrictions—never expose debug routes publicly to ease testing.

### 23.5. Database/SQL Traces

Even when queries select minimized columns, Hibernate/driver TRACE logging prints bind parameters from lookups. Audit effective logger levels and versions instead of assuming `show_sql=false` covers every library.

### 23.6. DLQ and Retries

Failed anonymization jobs pushing raw source payloads onto Kafka DLQs expose data to shared monitoring consumers. Test key/header/payload/stack-trace contracts, quarantine/retention, and retries—never append raw PII to `errorMessage`.

### 23.7. Caches and Previews

Unredacted legacy PDFs linger on CDNs, old object versions, thumbnails, and browser caches. Clean new releases never auto-wipe old copies. Test per-target URL/version invalidation and retention.

### 23.8. Test Observability

Keep metric labels low-cardinality (`dataset_type`, `policy_ref`, `outcome_code`, `environment`) with zero emails, subject IDs, or record hashes. Reports expose sanitized counts and protected `evidenceRef` links rather than public lists of "identifiable rows."

## 24. Storage, Backups, Lineage, and Test-Data Retention

### 24.1. Anonymization Testing Spawns Copies

Jobs generate source extracts, working copies, transformed candidates, fixtures, failed outputs, approved releases, log samples, and review files. Even after candidates clear checks, **raw inputs** and failed intermediates retain higher sensitivity and independent TTLs—never downgrade an entire workspace blindly.

### 24.2. Environment Segregation

Run authorized production-derived checks solely inside restricted compute/storage. Keep verified synthetic fixtures in test repos strictly free of real data or linkable tokens. Never store raw datasets in public buckets or developer laptops "just for testing."

### 24.3. Artifact Metadata

```yaml
anonymization_artifact:
  artifact_ref: ANON-ARTIFACT-SYNTH-017
  source_ref: COURSE-COMPLETION-CANDIDATE-v3
  artifact_type: RESTRICTED_TEST_CANDIDATE
  classification: CONFIDENTIAL
  transformation_ref: ANON-PIPELINE-v4
  purpose_ref: RESEARCH_EXPORT_REVIEW
  owner_ref: privacy-data-steward
  created_at: "2026-11-30T05:00:00Z"
  policy_ref: ANON-EVIDENCE-RETENTION-v2
  approved_recipients_ref: PRIVACY-EVALUATION-TEAM
  external_share: DENIED_UNTIL_APPROVED
  observation_status: TEST_PENDING
```

IDs and timestamps are illustrative. Protect inventory metadata whenever refs link back to source subjects.

### 24.4. Backups and Object Versions

Deleting a candidate from staging leaves raw working copies, prior object versions, snapshots, and backups intact. Policies must span source, derived, and test copies alongside backup expiry, holds, and restore reconciliation.

### 24.5. Cleanup on Failure

Crashes or timeouts abandon temp files in `/tmp`, pod volumes, Spark scratch space, notebook snapshots, and CI artifacts. Assign owners, cleanup-on-failure hooks, orphan scans, TTLs, and evidence instead of simply logging "job failed."

### 24.6. Evidence Retention

Avoid retaining bad records merely to prove a gate failed when safe metrics plus `evidenceRef` suffice. Any necessary forensic sample requires scoped ACLs, TTLs, and log checks so test infrastructure never becomes a long-term PII hoard.

### 24.7. Anti-Resurrection on Restore

Backups can revive unredacted candidates or deleted sources. Restore into isolated sandboxes, reconcile current deletion/retention ledgers and ACLs before opening reads/exports, and never repurpose old snapshots as permanent fixtures.

### 24.8. Post-Approval Sharing Boundaries

Clearing a release for Partner X never authorizes reuse in marketing or AI training. Track purpose, audience, contracts, link expirations, downloads, copies, and offline-copy limitations transparently.

## 25. Vendors, Outsourcing, and AI Providers: Testing Up to Sharing Boundaries

### 25.1. Third-Party Threat Model

Vendors observe raw API payloads, logs, support tickets, evaluation splits, or subprocessor backups depending on product/contract. When entitled only to approved exports, verify source fields never leak via headers, retries, SDK auto-capture, or telemetry.

### 25.2. DPAs and Contracts Do Not Replace Technical Controls

Contractual usage bans are administrative controls; still test actual exported fields, vendor storage/retention settings, delete/return workflows, subprocessor lists, access controls, and evidence. Never assume a security certificate implies vendor "anonymization."

### 25.3. AI Provider Terms

Never generalize across AI vendors regarding training use or prompt retention. Inspect exact product/tier/API endpoints, opt-in/out toggles, default retention, abuse-monitoring logs, tool traces, file uploads, and permitted secondary uses.

### 25.4. Synthetic Support Snippets

If a vendor only classifies `LOGIN_FAILURE`, transmit categories, safe error codes, and synthetic/redacted summaries instead of raw tickets. Where real text is strictly justified for model evals, enforce legal/security reviews, minimization, and evidence—never treat a lone regex sanitizer as sufficient.

### 25.5. Subprocessor Chains

Vendor A may route logs to B or backups to C. Technical tests verify A directly while contracts/attestations cover downstream links. Never mark `all copies erased` without subprocessor evidence.

### 25.6. Independent Controller Scenarios

Certain recipients process data under independent obligations rather than acting strictly as deletion-commanded processors. Evaluate roles, legal bases, and contracts accurately rather than guaranteeing deletions on the recipient's behalf.

### 25.7. Output Versioning and Onward Transfers

Partners can re-export approved CSVs or combine them with auxiliary datasets. Track recipients, secondary processing rules, onward transfers, retention, deletion cooperation, and limitations in tests and agreements.

### 25.8. Unobservable Vendor Bytes

When vendors supply periodic attestations only, record **`ASSURED_BY_VENDOR_DOCUMENTATION`**, never `CUSTOMER_VERIFIED_PHYSICAL_PURGE`. Never mark unknown copies as zero bytes—report residual risk honestly.

## 26. Review Workflow and Evidence Structure

### 26.1. Recommended Flow

```mermaid
flowchart TD
    REQ["Release/use-case request"]
    AUTH["Verify purpose and audience"]
    INV["Inventory fields, copies, lineage"]
    MODEL["Threat model and assumptions"]
    TRANS["Protected transformation candidate"]
    PRIV["Privacy risk tests"]
    UTIL["Utility tests"]
    DEC{"Approved policy and evidence?"}
    SHARE["Scoped release with audit and TTL"]
    QUAR["Restricted quarantine and remediation"]
    MON["Monitor drift, repeated releases and copies"]
    REQ --> AUTH --> INV --> MODEL --> TRANS
    TRANS --> PRIV --> UTIL --> DEC
    DEC -->|"Yes"| SHARE --> MON
    DEC -->|"No / unknown"| QUAR
```

Prohibit informal workarounds like "hand-editing a CSV and uploading it over public channels for review." Keep reviews authorized, isolated, and sanitized.

### 26.2. Layered Outcomes

```text
Schema / direct-ID checks:       PASS_IN_TESTED_SCOPE
QI group-size criterion:         PASS_FOR_DEFINED_QI_SET
Attribute disclosure review:     REVIEW_REQUIRED
Cross-release linkability:       PARTIAL_COVERAGE
Utility for cohort trends:       PASS
PDF/metadata artifacts:          NOT_EVALUATED
Third-party backup assurance:    UNKNOWN
Overall release decision:        NOT_APPROVED_YET
```

Never roll subgroup PASS marks up into an overall PASS while critical reviews remain pending.

### 26.3. Evidence Manifest

```json
{
  "reviewRef": "ANON-REVIEW-SYNTH-017",
  "candidateRef": "COURSE-REPORT-v3",
  "sourceSchemaRef": "completion-source-v4",
  "transformationRef": "anonymizer-v4",
  "threatModelRef": "RESEARCH-AUDIENCE-v2",
  "privacyCriteriaRef": "APPROVED-QI-RISK-v3",
  "utilityCriteriaRef": "APPROVED-TRENDS-UTILITY-v2",
  "testScope": "STRUCTURED_CSV_AND_AGGREGATES",
  "privacyOutcome": "PARTIAL",
  "utilityOutcome": "PASS",
  "untestedSurfaces": ["VENDOR_BACKUP", "HISTORICAL_RELEASES"],
  "releaseDecision": "HOLD_FOR_REVIEW",
  "rawPersonalValuesInEvidence": false
}
```

All values are synthetic; `rawPersonalValuesInEvidence: false` must itself be verified against actual evidence logs rather than blindly trusted.

### 26.4. Risk Acceptance

Risk acceptances require authorized sign-off binding purpose, recipient, scope, residual risk, mitigations, expiration, and review schedule. Never allow pipeline operators to toggle `APPROVED` solely because regex scans returned clean.

### 26.5. Handling Unknowns

When embedded PDFs or external datasets cannot be assessed, record `UNKNOWN`/`REVIEW_REQUIRED`; respond by narrowing exports to verified data, shifting to protected enclaves, or ordering targeted reviews.

### 26.6. Approvals Are Not Evergreen

Schema changes, added columns, new vendors, newly published external lists, shifting QI cardinality, model updates, new dashboard filters, or regulatory updates invalidate prior sign-offs and trigger reassessment.

### 26.7. Minimum Audit Record

Log `reviewRef`, decisions, policy versions, actors/roles, timestamps, scoped `evidenceRef`s, exceptions, and release destinations—never copy identifiable failing rows into public audits "for proof."

### 26.8. Post-Release Monitoring

Monitor audiences/access, newly leaked IDs, repeated exports, applicable subject deletion duties, copy retention, and incidents. Because downloaded public copies cannot be reclaimed reliably, rigorous pre-release vetting is paramount.

## 27. Case Study A: Research CSV with Unique Age–Province–Course Combinations

### 27.1. Context

A research partner requests completion outcomes for 4,000 technical learners. Developers drop `name` and `email`, keeping `age`, `province`, `course_name`, `enrolled_date`, and `score`. Most learners sit in large cohorts, yet niche courses contain only 1–2 learners per locality.

### 27.2. Threat Model

The partner has access to public graduate lists for specialized courses showing dates and provinces. Without touching internal DBs or vaults, an observer can link single rows back to real individuals.

### 27.3. Synthetic Test Results

```text
Release candidate rows                    4,000
QI fields: age, province, course, date
Records in singleton equivalence classes    138
Small groups below approved policy          present
Sensitive score distribution                highly concentrated in some groups
Cross-release overlap                       not yet assessed
Decision                                   HOLD
```

Numbers are synthetic. Never post the 138 rows or exact unique tuples into shared tickets—share safe summary counts inside protected reviews only.

### 27.4. Transformation Redesign

1. Coarsen `age` into approved bands if justified by purpose.
2. Coarsen location into suitably large regional groups.
3. Coarsen exact dates into quarters if utility holds.
4. Suppress or roll up rare `course_name` values into course families.
5. Omit raw `score` if trends suffice, outputting approved score bands/counts only.
6. Re-run uniqueness, diversity, small-cell, and cross-release checks.

### 27.5. Utility Review

If research specifically requires comparing individual niche courses, suppression destroys utility. Move analysis into a protected enclave with query controls and vetted outputs instead of forcing public row-level CSVs to satisfy contradictory goals.

### 27.6. Revised Test Outcome

```yaml
case_a_outcome:
  case_ref: ANON-CASE-A-SYNTH
  direct_identifiers_removed: VERIFIED_IN_SCOPE
  qi_group_risk: REVIEWED_AFTER_GENERALIZATION
  sensitive_attribute_leakage: NEEDS_DISCLOSURE_APPROVAL
  cross_release_assessment: PENDING
  utility_trend_report: ACCEPTABLE_IN_TEST
  share_decision: NOT_APPROVED_UNTIL_REVIEW
```

### 27.7. Regression Guard

New tenants introducing rare age/province combinations or new dashboard filters creating size-1 cells must trigger holds/reviews. Guard against schema additions, exact timestamp creep, and overlapping exports.

### 27.8. Takeaway

**Column-level scrubbing fails whenever quasi-identifier combinations stay unique.** Combine threat models/auxiliary context with `k`/diversity/utility checks and audience-tailored release gates.

## 28. Case Study B: Stable Email Hashes Inside "Anonymous" Analytics

### 28.1. Context

The analytics team replaces `email` with `SHA-256(email)` across Kafka events, the warehouse, and an analytics SaaS, labeling the pipeline "fully anonymous." Events retain `courseRef`, `submittedAt`, `gradeBand`, and `userHash` under long retention for behavioral tracking.

### 28.2. Risk

Email hashes succumb to candidate-list dictionary matching; stable tokens allow cross-product and longitudinal joins; unique course/timing patterns form fingerprints. Even with raw emails hidden, recipients assemble persistent learner profiles.

### 28.3. Testing Approach

- Audit field contracts: are per-person tokens needed, or cohort counts only?
- Test token stability across tenants and purposes.
- Review threat model: what auxiliary data does the vendor possess?
- Inspect snapshots, event histories, and topic keys/headers/logs.
- Verify vendor token retention and access permissions.
- Demonstrate hash determinism/dictionary exposure inside an isolated sandbox using synthetic candidate emails rather than real targets.

### 28.4. Findings

```text
Direct raw email in exported JSON: absent in tested scope
Stable subject token: present
Cross-release joinability: demonstrated on synthetic fixtures
Source email mapping: exists internally
Vendor event retention: documented for some data stores
Subprocessor historical copies: UNKNOWN
Correct label: PSEUDONYMIZED / LINKABLE
```

### 28.5. Remediation

If aggregate trends suffice, drop individual tokens prior to transfer. Where per-person tracking is strictly authorized, adopt purpose-scoped HMAC keys alongside tight ACLs/retention and label the dataset pseudonymized—not anonymous. Prohibit external dataset joins contractually.

### 28.6. Downstream Impact

Changing token schemes disrupts analytics joins, deduplication, and attribution. Plan authorized, time-boxed migrations without retaining old↔new mapping tables indefinitely. Verify utility parity and purpose segmentation.

### 28.7. Third-Party Exit

Tokens already ingested into vendor topics, backups, exports, or ML features linger past key rotation. Inventory historical copies, secure retention/deletion assurances, and qualify claims accordingly.

### 28.8. Takeaway

**Hashing identifiers typically yields pseudonymization, never anonymization.** Test stability, linkability, dictionary exposure, purpose scoping, and external sharing consequences.

## 29. Case Study C: Redacted Report Still Leaking PII in Support Logs and PDFs

### 29.1. Context

A support team feeds learner tickets to an AI classifier. They scrub emails/phones inside `ticket_summary`, save a JSON report, and render a summary PDF for a model vendor. Candidate JSON clears regex scans, yet `exception.getMessage()` and raw prompts land in APM logs, while the PDF preserves searchable email text underneath visual black-out rectangles.

### 29.2. Why Initial Tests Produced a False Pass

- Tests scanned only the `ticket_summary` JSON field, skipping the assembled outbound prompt.
- Ignored HTTP/SDK/agent logs, failed-job artifacts, and DLQs.
- PDF reviewers inspected raster previews instead of underlying text layers/metadata.
- Email regexes missed personal names and guardian contacts in prose.
- Omitted vendor copy inventories, leaving a new external recipient unreviewed.

### 29.3. Corrected Data Flow

```mermaid
flowchart TD
    SRC[("Restricted ticket data")]
    MIN["Purpose-bound field projection"]
    RED["Structured + contextual redaction"]
    PROMPT["Assembled prompt and tool inputs"]
    MODEL["Approved AI processing boundary"]
    RESP["Response and PDF rendering"]
    TEST["Test JSON, PDF, logs, metadata, exports"]
    GATE{"Privacy and utility pass?"}
    PUB["Scoped approved report"]
    Q["Restricted quarantine"]
    SRC --> MIN --> RED --> PROMPT --> MODEL --> RESP --> TEST --> GATE
    GATE -->|"Yes"| PUB
    GATE -->|"No / unknown"| Q
```

### 29.4. Synthetic Canary Lab

Inject `learner17@example.test`, `SYNTH-GUARDIAN-017`, fake signed URLs, and a rare note into synthetic fixtures. Execute the full pipeline inside an authorized sandbox, inspecting outbound request payloads, permitted logs, PDF text layers, metadata, thumbnails, and final artifacts.

### 29.5. Technical Remediation

1. Never transmit raw tickets when safe categories and reason codes suffice.
2. Enforce field allowlists and protected preprocessors ahead of external egress.
3. Scrub exception logs and APM spans; suppress raw prompt capture.
4. Regenerate PDFs cleanly stripping underlying text/attachments, verifying file structure directly.
5. Audit vendor terms/purpose/retention and run incident/retention cleanup on already-sent copies.
6. Add negative fault tests covering tool calls, exceptions, and timeouts.

### 29.6. Test Result

```yaml
case_c_evidence:
  case_ref: ANON-CASE-C-SYNTH
  json_allowlist: PASS_IN_TEST
  prompt_boundary: REVIEWED_AFTER_REFACTOR
  apm_raw_prompt: FINDING_CONFIRMED_IN_TEST
  pdf_text_layer: FINDING_CONFIRMED_IN_TEST
  revised_pdf_output: TEST_PENDING
  vendor_backup_scope: UNKNOWN
  release_decision: HOLD_FOR_RETEST
```

### 29.7. Operational Lesson

Reports that "look anonymized" still leak through diagnostics, binary document layers, and third-party logs. Risk reviews must inspect **paths and derivative copies**, not merely final displays.

### 29.8. Takeaway

**Inspect the channels raw data traverses before, during, and after transformation—not solely the final file.** Keep forensic test evidence minimized so testing never multiplies PII.

## 30. Incident Response When Identifiable Data Is Exposed

### 30.1. Detection Signals

- Very small QI group/cell published publicly.
- Stable tokens allowing cross-release joins outside purpose.
- Raw identifiers uncovered inside CSVs/PDFs/HARs/logs/CI.
- Vendors receiving unapproved extra fields.
- New sensitive field bypassing schema gates.
- Dataset marked anonymous while lookup vault remains accessible.
- Unpreprocessed prompts/notes leaking into APM traces.
- Stale unredacted exports remaining accessible after pipeline fixes.

### 30.2. Do Not Presume Actual Re-Identification Without Evidence

Discovering linkable tuples constitutes a vulnerability/finding without proving someone identified an individual yet. Conversely, missing access logs never proves nobody downloaded an open file.

### 30.3. Response Workflow

```mermaid
flowchart TD
    FIND["Detect potential re-identification / leak"]
    CONT["Restrict further releases, links and affected access"]
    EVI["Preserve minimum protected evidence"]
    ASSESS["Assess audience, auxiliary data, copies and impact"]
    FIX["Fix transformation, data contracts and logging"]
    TEST["Rerun privacy + utility + lifecycle checks"]
    SHARE{"Approved to resume?"}
    MON["Monitor releases, vendors and residual copies"]
    FIND --> CONT --> EVI --> ASSESS --> FIX --> TEST --> SHARE
    SHARE -->|"Yes"| MON
    SHARE -->|"No / unknown"| FIX
```

Containment and evidence preservation may proceed in parallel; never delete records required by legal hold just to look clean.

### 30.4. Scope Assessment

Inventory source schemas, affected releases/versions, exact destinations, share links, vendors/subprocessors, logs, object versions, backups, screenshots, and test artifacts—never attach full raw datasets to public tickets.

### 30.5. Remediation

Revoke public links where possible, halt further sharing, repair field projections/generalizations, rotate leaked credentials if needed, dispose/expire copies within policies/holds, and state offline limitations honestly—never claim revoking a URL deletes downloaded files.

### 30.6. Legal and Compliance Review

Applicable statutes, subject rights, breach notifications, holds, and contracts vary by jurisdiction, role, and purpose. Legal, privacy, and security owners establish formal obligations rather than teams inventing ad-hoc notification timelines.

### 30.7. External Communication

State only verifiable facts: affected categories/releases, recipients, timelines, controls, and uncertainties. Never claim data was "completely anonymized" lacking adequate evidence, and avoid publishing details that aid linkage.

### 30.8. Postmortem

Audit schema gates, QI coverage, cross-release reviews, vendor inventories, document metadata, CI artifacts, detector misses, runbooks, and review cadences. Add synthetic regression tests pinning the root failure mode.

## 31. Anonymization Testing Acceptance Matrix

### 31.1. Sources, Classification, and Schemas

| Test | Scenario | Expected |
| --- | --- | --- |
| Direct identifier | `email` in output | Block/review |
| Unexpected field | Schema adds `guardianPhone` | Fail closed |
| Stable token | `learnerRef` still exported | Linkability review |
| Unknown classification | Unmapped raw column | `REVIEW_REQUIRED` |
| Source lineage | Missing transform provenance | Gate blocks |
| Tenant mismatch | Foreign tenant rows in candidate | Authz/test FAIL |
| Sensitive course | Niche special course | Classification/attribute review |
| Free-text notes | Names inside support summary | Contextual finding |
| Dates | Exact timestamps kept | QI/temporal test |
| Nulls | Missing location creates singleton | Risk review |
| Derived risk score | Lacks direct name | Still classified/reviewed |
| Extra metadata | Raw `sourceRef` inside export file | Check/strip accordingly |

### 31.2. K/L/T and QI Checks

| Test | Condition | Outcome |
| --- | --- | --- |
| QI singleton | Unique synthetic learner | K criterion fails |
| Partial QI set | Relevant course dropped | `REVIEW_REQUIRED` |
| Group sizes valid | All classes ≥ approved `k` | Only `k` criterion PASS |
| Diverse attributes | Distinct counts pass `l` | Not automatically anonymous |
| Dominant sensitive label | 95% share one sensitive value | Attribute-risk review |
| Near-synonym categories | Distinct strings with close meaning | Review semantic homogeneity |
| T-closeness | Distribution distance too wide | Policy FAIL |
| Empty candidate | Zero rows | `NOT_EVALUABLE`/defined handling |
| Small tenant | Large global classes, tiny tenant | Audience-scoped check |
| Cross-release overlap | Two filters isolate singleton | Fail/review |
| New public auxiliary data | Previously safe QIs become linkable | Reassessment triggered |
| Sensitive field dropped | Grades omitted when unneeded | Minimization verified |

### 31.3. Pseudonyms, Synthetic Data, and DP

| Test | Scenario | Expected |
| --- | --- | --- |
| SHA-256 email | Candidate-list match succeeds | Not labeled anonymous by hash alone |
| Cross-purpose token | Same token joins A and B | Purpose-isolation review |
| Token vault | Research role attempts lookup | Access denied |
| HMAC rotation | Old and new tokens coexist | Mapping/retention controls |
| Exact clone | Synthetic row matches real source | Risk finding inside enclave |
| Near clone | Rare event replicated closely | Similarity/membership review |
| Missing edge case | Synthetic set omits retries | Utility FAIL |
| DP missing contribution bound | Unbounded attempts | Claim invalid/review |
| DP budget reset | Unlimited repeat queries | Budget gate FAIL |
| Uncalibrated noise | Arbitrary random tweak | Not DP proof |
| Distribution skew | Core trends lost | Utility FAIL |
| Model update | Generator behavior shifts | Re-evaluate privacy/utility |

### 31.4. Structured, Unstructured, and Media Formats

| Test | Scenario | Outcome |
| --- | --- | --- |
| Nested JSON field | Direct ID inside nested object | Block |
| Serialized DTO | Added getter leaks extra property | Byte/JSON inspection catches |
| Hidden HTML comment | Original email persists | Test FAIL |
| Overlaid PDF text | Searchable underlying PII | Test FAIL |
| DOCX tracked changes | Prior learner name exposed | Format check catches |
| Hidden XLSX sheet | Raw gradebook tab | Block |
| EXIF GPS | Image metadata intact | Strip/restrict/review |
| QR code | Linkable subject ID | Decode/review |
| Video face/name | Incomplete blur | Review |
| Audio transcript | Raw names intact | Review |
| Unicode variants | Detector skips diacritics | Expand tests / `UNKNOWN` |
| Rare prose description | No email yet unique story | Contextual review |

### 31.5. CI, APIs, Logs, and Access

| Test | Condition | Outcome |
| --- | --- | --- |
| Synthetic canary | Seeded in input | Absent from approved outputs and logs |
| Failed assertion | Dumps full DTO | Test report FAIL |
| HTTP error | Exception echoes raw request | FAIL |
| APM span | Raw prompt/learner token | FAIL |
| SQL TRACE | Bind values enter shared log | FAIL |
| DLQ | Raw failed payload in shared queue | Restrict/remediate |
| Wrong role | Vendor fetches candidate file | Denied |
| Wrong tenant | API queries other tenant | Denied |
| Debug header | Client requests raw trace | Ignored |
| Staging export | Failed draft exposed publicly | FAIL |
| Object versions | Old raw export lingers | Track residual copy |
| Unknown vendor backup | Lacks assurance | `UNKNOWN`, never `PASS` |
| Static schema gate | Field contract drifts | CI blocks pending review |
| Expired approval | Reused release grant | Denied/re-review |

### 31.6. Utility and Lifecycle

| Test | Scenario | Outcome |
| --- | --- | --- |
| Count vs. distinct | Attempts counted as learners | Utility FAIL |
| Aggregated trends | Generalization breaks required trends | Utility FAIL |
| Cohort bias | Rare groups overly suppressed | Review |
| Test FKs | Orphan synthetic rows | Utility FAIL |
| Report purpose | Unneeded retained columns | Minimization finding |
| Expired staging | Candidate outlives retention | Cleanup/overdue finding |
| Backup restore | Deleted source reappears | Reconciliation FAIL |
| Vendor copy | Only attestation exists | Record exact assurance type |
| Release history | Prior exports alter linkage risk | Review |
| Policy version | Threshold updates | Re-run gate evaluation |
| Evidence report | Embeds raw PII | Security FAIL |
| Uninspectable binary | Scanner lacks format parser | `UNKNOWN` |

### 31.7. Test Outcome Taxonomy

```text
PASS_IN_DEFINED_SCOPE   The expected criterion was observed in tested scope
FAIL                    A prohibited property or risk gate failure observed
UNKNOWN                 Coverage/evidence insufficient for that criterion
REVIEW_REQUIRED         Policy, legal, threat model or exception unresolved
NOT_APPLICABLE          Explicitly excluded with documented rationale
```

Never extrapolate multiple `PASS_IN_DEFINED_SCOPE` ticks into "anonymous across all possible datasets." External release approval remains a distinct step.

### 31.8. Positive Tests

Systems must still enable legitimate research once privacy and utility gates clear under audience/copy rules, allow analysts authorized enclave reads, synthesize realistic domain edge cases, and keep legally held evidence intact. **A gate that blocks everything blindly** fails business purpose validation.

## 32. Anti-Patterns and Common Misconceptions

| Misconception | Why It Fails | Testing/Control Remedy |
| --- | --- | --- |
| "No name/email means anonymous." | QIs still link individuals | Uniqueness/linkage threat modeling |
| "SHA-256 on email makes it anonymous." | Dictionary attacks and stable joins | Pseudonym risk assessment |
| "Random UUID tokens are anonymous." | Mapping vaults or joins persist | Vault, ACL, and purpose scoping |
| "HMAC guarantees anonymity everywhere." | Shared keys, attributes, linkage remain | Key/scope risk analysis |
| "UI masking hides everything." | APIs, logs, exports still carry raw data | End-to-end surface tests |
| "CSS `display:none` counts as redaction." | HTML/PDF bytes keep underlying text | Inspect actual bytes/metadata |
| "Synthetic data never reflects real people." | Generators can memorize outliers | Exact/near-clone checks |
| "Swapping names on prod rows makes synthetic." | Rare QIs and timestamps link back | Purely synthetic fixtures |
| "`k=5` is universally legally compliant." | Thresholds depend on threat models | Approved policy + multi-criteria |
| "K-anonymity stops attribute inference." | Homogeneous sensitive groups fail | Diversity/concentration checks |
| "Distinct `l`-diversity guarantees low risk." | Skewed shares or semantic overlap | Distribution reviews |
| "`t`-closeness is an exact breach probability." | Depends on distance metric and fields | Explicit stated assumptions |
| "Zero uniqueness means unidentifiable." | Auxiliary data and multi-releases apply | Scoped residual risk statements |
| "Email regex PASS confirms safety." | Misses formats and prose clues | Layered detectors + reviews |
| "Zero regex findings means everywhere is safe." | Coverage gaps and false negatives | Track coverage and `UNKNOWN` |
| "DP just means adding some noise." | Requires formal mechanism, budget, sensitivity | Formal config reviews |
| "Smaller epsilon makes every output right." | Utility degrades and assumptions persist | Utility + DP mechanism testing |
| "A DP dashboard protects raw DBs/logs." | Mechanism bounds output only | Raw copy governance |
| "All users hold identical auxiliary data." | Audiences differ drastically | Recipient-specific threat models |
| "One clean release clears all future ones." | Composition and joins shift risk | Cross-release history reviews |
| "No person IDs means timing is harmless." | Activity trajectories are unique | Temporal QI tests |
| "Large groups never expose grades." | Uniform sensitive traits within class | Attribute concentration checks |
| "Suppressing small cells solves everything." | Totals and overlaps reveal suppressed counts | Complementary suppression |
| "Anonymous dashboards permit unlimited queries." | Filter differencing isolates individuals | Query budgets and ACLs |
| "Anonymized warehouses allow free sharing." | Audience and purpose bounds persist | Versioned release authorization |
| "Transforms waive legal basis requirements." | Context dictates applicable obligations | Legal/privacy reviews |
| "De-identification equals anonymization." | Different standards and definitions | Accurate terminology |
| "Unscannable binaries are clean." | Zero visibility | `UNKNOWN`/`RESTRICTED` |
| "Blurring part of an image makes it safe." | Backgrounds, EXIF, thumbnails, other frames | Media/metadata QA |
| "Black boxes over PDF text redact it." | Selectable underlying text remains | Binary/layer checks |
| "Clean visible DOCX text means clean file." | Comments, tracked changes, hidden sheets | Format-specific parsing |
| "Hashed filenames cannot link subjects." | Stable refs and correlation | Linkability checks |
| "Dropping a column never hurts utility." | Breaks business trends or rules | Purpose-specific utility checks |
| "High utility implies safe privacy." | Accuracy does not protect identities | Independent gates |
| "Strong privacy guarantees useful data." | Heavy suppression/noise introduces bias | Statistical/business invariants |
| "Real datasets make CI tests more realistic." | Multiplies production-derived copies | Synthetic first, enclaves if needed |
| "Failed test logs are harmless." | Assertion diffs/`toString()` dump PII | Safe CI artifacts |
| "Safe API JSON means a safe system." | Proxies, APM, DLQs store raw requests | End-to-end copy inventories |
| "Audit logs stay forever untouched." | Logs need retention and masking | Safe audit refs and TTLs |
| "Sanitized Actuator env can go public." | Still leaks diagnostics/config clues | Secure management endpoints |
| "Testing only the happy path suffices." | Error handlers dump raw values | Negative and error-path suites |
| "Skip testing nulls and outliers." | Singletons and outliers carry highest link risk | Synthetic edge-case suites |
| "Coarsening dates is always safe." | Niche cohorts and trajectories persist | Audience QI reviews |
| "Deleting output files cleans staging." | Temp copies, logs, backups linger | Per-target disposition |
| "DELETE accepted equals physical purge." | Async stores and backups unverified | Accurate verification semantics |
| "Vendor compliance letter equals bytes purged." | Attestations carry narrow bounds | Explicit evidence tiers |
| "Expiring links wipes offline downloads." | Downloaded files remain local | Honest scope and caveats |
| "One-time approval lasts forever." | New QIs, audiences, and releases change risk | Re-review triggers |
| "PASS tests replace reviewer approval." | Policy, legal, and recipient gates differ | Formal sign-off gates |
| "Print unique rows in reports as proof." | Creates a fresh PII leak | Safe counts and restricted vaults |
| "Zero observed re-ID means impossible." | Reflects attacker model and test limits | Residual risk disclosures |
| "Privacy testing yields one exact probability." | Metrics rely on proxies and assumptions | Multi-criteria and uncertainty |

## 33. Frequently Asked Questions

**Q1. What does Test anonymization verify?** Identifiability, linkability, and inference risk against a threat model, paired with utility, data-flow surfaces, security controls, and copy lifecycles post-transformation.

**Q2. Is stripping names and emails enough?** No; quasi-identifiers such as age, province, course, and timestamps combine to single out records.

**Q3. How does pseudonymization differ from anonymization?** Pseudonyms remain linkable or reversible via keys, vaults, or auxiliary facts; they are not inherently anonymous.

**Q4. What does HMAC provide?** Key isolation impedes dictionary guesses and cross-purpose joins, yet tokens remain linkable—requiring threat models and key governance.

**Q5. Does UI masking count as anonymization?** Not by default. Backends, APIs, exports, and logs can still serve raw values.

**Q6. Is synthetic data guaranteed PII-free?** No, if generators copy or memorize rare source records; audit provenance and similarity/membership risks.

**Q7. How do fully invented fixtures differ from production-derived synthetic sets?** Purely invented records avoid touching real people, lowering risk; model-trained synthetic sets need memorization, similarity, and membership checks.

**Q8. What is a quasi-identifier?** A non-direct field (age, location, timing, course) that identifies individuals when joined with other fields or auxiliary facts.

**Q9. How do sensitive attributes differ from QIs?** QIs aid identity linking; sensitive attributes hold protected facts (grades, support notes). One field can serve either role depending on context.

**Q10. What is k-anonymity?** Each QI combination in an evaluated release appears across at least `k` records.

**Q11. Does `k=5` guarantee full safety?** No. `k` checks QI class sizes only, overlooking attribute homogeneity and cross-release linkage.

**Q12. What does l-diversity address?** Variety of sensitive values within each QI equivalence class to curb straightforward attribute inference.

**Q13. Does distinct l-diversity have flaws?** Yes. Semantically similar labels or skewed class shares (e.g., 99% one grade) fool simple distinct counts.

**Q14. What is t-closeness?** Comparing the sensitive-value distribution inside every QI class against the overall dataset distribution within distance `t`.

**Q15. Is there a single `k`/`l`/`t` threshold valid everywhere?** No. Thresholds reflect purpose, attacker capabilities, audience, contracts/law, and utility.

**Q16. Does a 0% uniqueness rate prove safety?** No; linkability, auxiliary facts, and attribute concentration risks persist.

**Q17. How does DP differ from ad-hoc noise?** DP enforces calibrated mechanisms, explicit adjacency, bounded sensitivity, privacy budgets (`epsilon`/`delta`), and proven assumptions.

**Q18. What is a DP budget?** Accounting cumulative privacy loss across repeated queries, outputs, or training passes via composition rules.

**Q19. Can I freely increase `epsilon` for higher accuracy?** Every increase trades privacy for utility; adjustments require policy governance and threat-model review.

**Q20. Does a DP dashboard protect raw tables and logs?** No. Raw sources, logs, and backups still require ACLs, retention, and deletion controls.

**Q21. What is small-cell disclosure?** Statistical cells holding tiny headcounts—or reconstructible from totals/filters—that expose individuals.

**Q22. Does suppressing one small cell always protect it?** Not always; totals and overlapping queries reveal suppressed values unless complementary suppression or query controls apply.

**Q23. Why audit historical releases?** Multiple snapshots can be differenced or joined to uncover records hidden in single exports.

**Q24. Are exact timestamps risky?** Yes, particularly across niche courses or unique activity trajectories.

**Q25. Does replacing addresses with regions guarantee anonymity?** Not automatically. Region + course + age easily isolates singletons.

**Q26. Can regex scans catch all personal names?** No; natural prose, diacritics, Unicode variants, and context produce false negatives.

**Q27. Why inspect PDF internals?** Searchable text layers, OCR layers, annotations, metadata, and thumbnails can retain PII beneath visual redaction overlays.

**Q28. Is blurring a screenshot enough?** Depends on video frames, reflections/backgrounds, metadata, QR codes, and auxiliary copies; inspect thoroughly.

**Q29. Can audio or video identify learners?** Yes—via faces, voices, context, transcripts, and container metadata.

**Q30. Are embeddings anonymous by default?** No; embeddings can link subjects or reconstruct meaning, requiring classification and lineage.

**Q31. Is redacting the user's AI prompt input enough?** No. Inspect tool outputs, retrieved chunks, responses, logs, vendor retention, and training policies.

**Q32. Do all AI providers train on prompts?** No; behavior depends on specific offerings, tiers, contracts, and configs—verify explicitly.

**Q33. Does deleting a vector record make a model unlearn?** Not automatically; trained weights and logs operate independently from vector stores.

**Q34. Does a clean JSON unit test prove anonymization?** No; it tests one DTO/canary/schema inside a narrow scope.

**Q35. Why test utility?** Excessive coarsening, suppression, or noise breaks trends, skews cohorts, and corrupts decisions.

**Q36. If privacy passes yet utility fails, should we publish?** Only within purpose and approved gates—never ship misleading metrics lacking business validity.

**Q37. Should CI run on production data?** Not by default. Use synthetic fixtures; reserve production-derived evaluations for restricted protected environments.

**Q38. Can failed CI assertions leak PII?** Yes. `toString()` outputs and expected/actual diffs readily dump raw records into logs and XML artifacts.

**Q39. If API JSON is clean, are logs clean?** No. Proxies, ORMs, APMs, exceptions, and DLQs log independently.

**Q40. Can a research partner read raw candidates after signing a DPA?** Only within explicit authority, contract, and purpose—DPAs do not unlock arbitrary source access.

**Q41. Does a vendor attestation prove physical bytes were wiped?** Only within attested scope and terms; it does not equal direct storage inspection.

**Q42. Once deleted from S3, are all copies gone?** Not necessarily: prior versions, cross-region replicas, backups, CDN caches, and offline downloads may linger.

**Q43. How should detectors report unscannable binaries?** Record `UNKNOWN`/`REVIEW_REQUIRED`, never `0 findings = PASS`.

**Q44. What triggers when a source schema gains a new field?** Diff field contracts/classifications, re-run gates, and re-approve affected releases/audiences.

**Q45. Is one review valid for all subsequent exports?** No; new releases, auxiliary facts, filters, and vendor configs shift risk continuously.

**Q46. Can re-identification probability be calculated exactly?** Estimates depend on attacker models, candidate pools, and assumptions; treat metrics as bounded indicators with uncertainties.

**Q47. What if a published export contains a singleton?** Contain links/access, scope affected releases/copies, preserve minimal protected evidence, assess impact, patch, and retest under governance.

**Q48. What belongs in test evidence?** Safe verdicts, criteria, dataset/policy/release versions, scope, timestamps, owners, limitations, and `evidenceRef`s—never raw matching rows.

**Q49. Does zero confirmed exploitation mean zero risk?** No. Gate failures or plausible linkage findings demand remediation even without observed attacks.

**Q50. Where do we start with Test anonymization?** Build field inventories and audience threat models, minimize data pre-transfer, set independent privacy + utility gates, plant synthetic canaries, and verify end-to-end copies and retention.

## 34. Topic-Based Practice Exercises

Assume a learning platform built with Spring Boot/PostgreSQL, Kafka, Redis, cloud object storage, report exporters, CI/CD, and a research partner. Use **synthetic fixtures** or authorized sandboxes only; never attempt to identify real learners, extract production PII, or publish unapproved datasets.

### 34.1. Concepts and Threat Modeling

1. Define `Test anonymization` and contrast it with scanning for emails using regex.
2. Classify direct identifiers, quasi-identifiers, sensitive attributes, and metadata fields in a learner schema.
3. Differentiate anonymization, pseudonymization, masking, tokenization, redaction, and synthetic generation.
4. Draft a threat model for a research partner receiving row-level completion extracts.
5. List auxiliary facts an external public audience might legitimately access.
6. Diagram source→transform→candidate→report→partner alongside generated copies.
7. Construct a case where names/emails are scrubbed yet unique QIs remain linkable.
8. Contrast identity, attribute, and membership disclosure.
9. Evaluate risks of sharing stable email hashes across multiple vendors.
10. Design purpose-scoped HMAC keys and explain their linkability boundaries.
11. Map source field classifications onto derived output fields.
12. Create a negative test using a tiny tenant and niche course.
13. Explain why QI sets depend on recipient auxiliary knowledge.
14. Distinguish `PASS_IN_SCOPE` test status from formal legal/compliance approval.
15. List surfaces outside the final CSV where copies persist.

### 34.2. Statistical Privacy

16. Write SQL grouping by `age_band, province_group, quarter` and counting class sizes.
17. Compute `min observed k` across a synthetic dataset.
18. Add `course_group` to QIs and observe uniqueness shifts.
19. Construct a synthetic `k=5` class sharing identical sensitive values.
20. Compute distinct `l` scores and explain weaknesses under skewed distributions.
21. Explain `t-closeness` and select a distance metric for ordinal score tiers.
22. Design a small-cell rule paired with complementary suppression against sum differencing.
23. Build two overlapping synthetic releases and expose differencing leaks.
24. Evaluate temporal fingerprinting across 5 coarsened event timestamps.
25. Explain why sample uniqueness differs from population re-identification odds.
26. Contrast user-level vs. event-level DP adjacency.
27. Explain why attempt counts need contribution bounds before claiming user-level DP.
28. Draft a DP query budget table spanning three queries under a sample policy.
29. Explain why uncalibrated random noise fails DP requirements.
30. Specify separate privacy and utility criteria for a cohort report.

### 34.3. Java, JSON, SQL, and CI

31. Define a `CompletionResearchRow` DTO carrying only approved fields.
32. Write a JUnit test failing when `learnerEmail` appears in the schema.
33. Run synthetic canary inputs through a real mapper and assert serialized JSON bytes.
34. Write a JUnit grouping check failing on any equivalence class of size 1.
35. Inject nulls, unknown provinces, and outlier ages to inspect class formation.
36. Write a test ensuring `toString()` on entities holding PII cannot enter logs.
37. Specify an error-response contract limited to safe codes and `requestRef`s.
38. Verify unauthenticated callers cannot reach candidate staging endpoints.
39. Verify tenant A cannot read tenant B research outputs without authority.
40. Verify output allowlists hold firm across source schema version bumps.
41. Write a utility test catching distinct-learner vs. attempt-count errors.
42. Verify score-band distribution drift against approved tolerances.
43. Build a release manifest tracking source/policy/transform/test versions.
44. Write synthetic property-based checks across diverse QI tuples.
45. Design mutation checks verifying removed suppression or leaked exact timestamps fail CI.

### 34.4. Free Text, Media, AI, and Lifecycles

46. Build synthetic prose packing names, emails, contact digits, and rare courses to test detector recall.
47. Inspect a visually masked PDF containing searchable hidden text using synthetic values.
48. Inspect synthetic DOCX/XLSX exports containing comments and hidden tabs.
49. Inspect images holding EXIF GPS and synthetic QR tokens.
50. Design media QA for screenshots/videos capturing desktop notification pop-ups.
51. Trace how raw support notes leak via AI prompts, tool outputs, and APM spans.
52. Design `sourceRef → chunkRef → vectorRef` lineage and deletion verification.
53. Test model-generated synthetic records for near-clones and membership risk in scope.
54. List vendor/subprocessor copies needing retention and contract assurances.
55. Design cleanup/retention for failed candidates and CI artifacts.
56. Verify Kafka DLQs omit raw inputs when transformation exceptions occur.
57. Simulate lingering unredacted object versions after a safe candidate lands.
58. Draft an incident report after publishing a small-cell leak, separating risk from verified views.
59. Define re-review triggers for new public rosters or vendor schema updates.
60. Compile a final release decision summarizing privacy, utility, coverage, unknowns, and owners.

### 34.5. Scenario Questions

**Scenario A:** A 20,000-row report has `min QI group = 1`, yet overall uniqueness is only 0.2%. Explain why low average uniqueness cannot justify release, and how to triage high-risk singletons.

**Scenario B:** An aggregate dashboard suppresses small cells, yet recipients filter by year/quarter and course to derive a one-person difference. Design cross-query guards, complementary suppression, or controlled query access.

**Scenario C:** Shared email hashes feed Kafka, warehouses, and an AI vendor. Security confirms zero raw emails exist. Distinguish direct-ID `PASS` from linkability `FAIL` and propose tighter minimization.

**Scenario D:** A PDF visibly hides learner names while text extraction still reads them. Explain why visual QA failed, the impact on published copies, and byte-level verification fixes.

**Scenario E:** A synthetic grade table leaks zero exact rows yet distorts rare-cohort distributions. Run a joint privacy + utility review without copying raw production rows to boost accuracy.

### 34.6. Grading Rubric

Submissions pass when they:

- Name techniques precisely and state audience/assumptions behind privacy claims.
- Catalog QIs and sensitive attributes explicitly in a data dictionary.
- Never mislabel pseudonyms, hashes, or partial masks as unconditionally "fully anonymous."
- Test singleton classes, attribute concentration, and repeated releases.
- Include purpose-specific utility checks alongside correctness protections.
- Keep tests synthetic and isolate protected risk evaluations from CI artifacts.
- Check JSON, media, logs, metadata, backups, and vendor surfaces against true coverage.
- Anchor release decisions to policy versions, owners, evidence, and explicit unknowns.

## 35. Capstone Mini-Lab: Testing a Learning-Outcomes Research Export

### 35.1. Objective

Build a mock service with synthetic learner/attempt tables, a reporting anonymization pipeline, and a privacy release gate. Test direct IDs, quasi-identifiers, schema drift, small-cell leaks, repeated exports, utility, and cleanup—never touching real user data or attacking real identities.

### 35.2. Synthetic Dataset

```json
[
  {
    "learnerRef": "SYNTH-LEARNER-A1",
    "email": "learner.a1@example.test",
    "age": 22,
    "province": "NORTH-AREA",
    "courseGroup": "BACKEND",
    "enrolledAt": "2026-01-14T08:00:00Z",
    "score": 86,
    "completionState": "FINAL"
  },
  {
    "learnerRef": "SYNTH-LEARNER-B1",
    "email": "learner.b1@example.test",
    "age": 49,
    "province": "RARE-AREA",
    "courseGroup": "SPECIAL-COURSE",
    "enrolledAt": "2026-01-14T08:07:00Z",
    "score": 96,
    "completionState": "FINAL"
  }
]
```

Expand with additional synthetic rows to evaluate `k`, `l`, and cohort variety; `RARE-AREA` and `SPECIAL-COURSE` deliberately probe rare combinations.

### 35.3. Input/Output Contract

```yaml
mini_lab:
  input_ref: SYNTH-LEARNING-RECORDS-v1
  authorized_analyst: SYNTH-PRIVACY-REVIEWER
  output_audience: SIMULATED-RESEARCH-PARTNER
  privacy_policy_ref: SYNTH-RISK-CRITERIA-v2
  utility_policy_ref: SYNTH-COURSE-REPORT-v1
  candidate_fields:
    - age_band
    - province_group
    - enrollment_quarter
    - course_group
    - score_band
  forbidden_output_fields:
    - learnerRef
    - email
    - enrolledAt
    - supportNote
  release_mode: HOLD_UNTIL_EVIDENCE_APPROVED
```

Note `candidate_fields` retains QIs and is not automatically anonymous; substitute approved aggregates where use cases allow.

### 35.4. Lab Steps

1. Provision source tables and seed synthetic rows.
2. Classify direct IDs, QIs, and sensitive attributes in a data dictionary.
3. Implement candidate DTOs/schemas enforcing field allowlists.
4. Assert raw serialized JSON omits `email` and `learnerRef`.
5. Implement age, region, and quarter generalizations.
6. Run SQL checking equivalence classes, minimum sizes, and singleton counts.
7. Add rare courses/timestamps to the threat model and recompute risk.
8. Construct a homogeneous-grade multi-row class demonstrating `k`'s limits.
9. Evaluate attribute diversity/concentration per class.
10. Apply lab-approved suppression/aggregation thresholds.
11. Simulate overlapping Q1 and Q2 exports to test differencing.
12. Plant synthetic canaries inside prose notes and validate redaction.
13. Generate a PDF containing synthetic metadata/text layers and confirm hidden values vanish.
14. Add unapproved `guardianPhone` to source schema and confirm gate failure.
15. Write JUnit property checks covering nulls, outliers, Unicode, and tiny cohorts.
16. Verify distinct-learner vs. attempt counts pre- and post-transform.
17. Evaluate utility drift and subgroup bias.
18. Reproduce raw entity dumps in failing CI logs and patch assertions/loggers.
19. Wire a mock vendor confirming restricted fields, copies, and TTLs.
20. Test staging cleanup across both normal runs and mid-job crashes.
21. Simulate legacy unredacted object versions and record cleanup/unknown status.
22. Generate an evidence manifest reporting privacy, utility, and coverage.
23. Verify unauthorized roles/tenants cannot fetch staging candidates or sources.
24. Update the threat model with new auxiliary facts and trigger re-review.
25. Issue a final verdict (`APPROVE`/`HOLD`/`REJECT`) backed by authority and evidence.

### 35.5. Sample Lab Report Output

```yaml
mini_lab_result:
  review_ref: ANON-LAB-SYNTH-017
  source: SYNTHETIC_ONLY
  test_cases_executed:
    - schema_allowlist
    - direct_id_canary
    - qi_group_sizes
    - sensitive_attribute_diversity
    - cross_release_overlap
    - aggregate_utility
    - logging_output_security
    - object_version_retention
  outcomes:
    schema_allowlist: PASS_IN_TESTED_SCOPE
    direct_id_canary: PASS_IN_TESTED_SCOPE
    qi_group_sizes: FAIL_FOR_INITIAL_CANDIDATE
    sensitive_attribute_diversity: REVIEW_REQUIRED
    cross_release_overlap: PARTIAL_COVERAGE
    aggregate_utility: PASS_FOR_DEFINED_TRENDS
    logging_output_security: PASS_AFTER_REFACTOR
    object_version_retention: VERIFY_PENDING
  release_decision: HOLD
  raw_identity_values_in_report: false
```

Never extrapolate lab `PASS_AFTER_REFACTOR` into production certification; include source/transform/test versions, timestamps, owners, recipients, and coverage.

### 35.6. Positive Test

Once properly generalized, suppressed, or aggregated, candidates must preserve intended completion-trend utility and clear simulated policy approval—never game privacy simply by erasing everything useful.

### 35.7. Negative Test

Slip in a singleton record and a hidden stable metadata ID to confirm gate blocking; create a single-person cell reconstructible via totals to verify differencing detection; kill the scanner mid-run and confirm outcome reads `UNKNOWN`/`INCOMPLETE`, never `PASS`.

### 35.8. Lab Takeaway

**Test anonymization seeks an evidence-backed data protection decision—not a file named `anonymous.csv`.** Prove scoped criteria rigorously while admitting every gap honestly.

## 36. Anonymization Testing Implementation Checklist

### A. Purpose, Scope, and Classification

- [ ] Defined processing/sharing purpose and explicit recipients/audiences.
- [ ] Separated public, research-partner, internal, and protected-enclave outputs.
- [ ] Documented field inventory: direct IDs, QIs, sensitive attributes, derived features, and metadata.
- [ ] Inspected nested objects, free text, logs, media, and historical exports.
- [ ] Recorded sources, transformations, lineage, schemas/versions, and owners.
- [ ] Minimized fields, rows, and temporal precision ahead of transformation.
- [ ] Avoided equating masked/hashed/tokenized fields with anonymization.
- [ ] Established threat models capturing auxiliary info and attacker capabilities.
- [ ] Evaluated small cohorts, rare events, and temporal fingerprints.
- [ ] Flagged `UNKNOWN`/untested surfaces with assigned owners.

### B. Transformation Design and Privacy Criteria

- [ ] Approved field allowlist paired with fail-closed unknown fields.
- [ ] Generalization/suppression tailored to exact purpose and QIs.
- [ ] Context-specific min QI class size rather than arbitrary global `k`.
- [ ] Sensitive-attribute diversity/concentration evaluated where relevant.
- [ ] `t-closeness` metrics and thresholds tailored to field semantics if used.
- [ ] Cross-release linkability reviewed for lingering IDs and consecutive exports.
- [ ] Small-cell/complementary suppression or query budgets enforced.
- [ ] Nulls, outliers, rare categories, Unicode, and time granularities tested.
- [ ] Purpose isolation and key/access/retention checks enforced for hashes/HMACs/vaults.
- [ ] DP adjacency, sensitivity, contribution bounds, `epsilon`/`delta`/budget, and mechanisms audited if used.
- [ ] Refrained from treating ad-hoc noise, regex masks, or stable hashes as DP/anonymization proof.
- [ ] Scoped claims explicitly document assumptions instead of claiming universal anonymity.

### C. Synthetic Data and Utility

- [ ] Unit/integration fixtures prioritize invented synthetic records.
- [ ] Never disguised production clones merely by swapping names/emails.
- [ ] Model-generated synthetic data audited for exact/near clones and membership risk when trained on real inputs.
- [ ] Source records enter protected evaluation strictly under valid purpose/authority.
- [ ] Utility tests cover business counts, distributions, trends, and edge cases.
- [ ] Distinct learner counts separated from attempt counts.
- [ ] Suppression/generalization bias evaluated across permitted subgroups.
- [ ] Utility thresholds carry clear owners, purposes, and versions.
- [ ] Privacy PASS paired with utility FAIL never ships unchecked.
- [ ] Synthetic generator artifacts, seeds, and training snapshots enforce retention and audits.

### D. SQL, Java, APIs, and CI/CD

- [ ] SQL QI groupings evaluate exact candidate tables and field sets.
- [ ] SQL tests never spill production PII into CI logs.
- [ ] DTO/schema mappings enforce allowlists rather than serializing full entities.
- [ ] Actual serialized JSON bytes verified beyond DTO reflection.
- [ ] Errors and exceptions never echo raw identities.
- [ ] Server-side authn/authz and tenant scoping tested across source, candidate, and output.
- [ ] Synthetic canaries fail tests whenever leaking into outputs or logs.
- [ ] Property-based/metamorphic checks cover class/risk edge cases.
- [ ] Schema/field drift triggers reclassification and review pre-release.
- [ ] JUnit diffs and CI snapshots never dump expected/actual raw source values.
- [ ] External forks/branches blocked from production secrets, data, and token vaults.
- [ ] Privacy reports emit sanitized metrics, `evidenceRef`s, scopes, and limitations only.

### E. Free Text, Media, and AI

- [ ] Text detectors account for languages, Unicode, and nested structures alongside false-negative caveats.
- [ ] Contextual rare descriptions reviewed against threat models.
- [ ] PDFs inspected for searchable text, overlays, annotations, and metadata.
- [ ] Office files inspected for hidden tabs, comments, tracked changes, and embedded objects.
- [ ] Images/video/audio checked for faces, voices, backgrounds, captions, EXIF/GPS, and QR codes.
- [ ] OCR, transcription, and redaction vendor terms and log retention audited.
- [ ] AI prompts, tool responses, retrieved chunks, and model outputs avoid raw unnecessary fields.
- [ ] Embeddings, vector stores, and feature stores track source lineage and retention.
- [ ] Provider AI training and secondary-use terms verified per product/account/version.
- [ ] Never claimed model weights unlearned data merely from deleting vector/input rows.

### F. Copies, Retention, and Third Parties

- [ ] Source, staging, candidate, failed outputs, and approved releases track separate classifications and retention.
- [ ] Temp files, container volumes, notebooks, and CI artifacts enforce owners, cleanup, and TTLs.
- [ ] Object versions, backups, CDN caches, exports, and signed links checked where applicable.
- [ ] Deletion requests distinguished from verified postconditions and backup assurances.
- [ ] Restore/replay pipelines reconcile deletion ledgers to block stale resurrection.
- [ ] External recipients, contracts, and subprocessors undergo access and onward-transfer review.
- [ ] Vendor assurances documented by scope rather than misrepresented as observed physical purges.
- [ ] Legal holds/obligations evaluated ahead of destructive cleanups.
- [ ] Approved exports blocked from unreviewed reuse for new purposes or recipients.
- [ ] Limitations recalling offline public copies communicated transparently.

### G. Release Decisions, Incidents, and Monitoring

- [ ] Dedicated owners review risk, utility, and contracts—never let automated jobs self-approve.
- [ ] Evidence manifests stamp source, transformation, test, threat-model, policy, and recipient versions.
- [ ] Taxonomy separates `PASS_IN_SCOPE`, `FAIL`, `UNKNOWN`, and `REVIEW_REQUIRED`.
- [ ] Critical FAIL/UNKNOWN privacy or authorization gates block release.
- [ ] Re-review triggers catch schema, population, audience, auxiliary data, and release-history shifts.
- [ ] Audits/logs avoid raw failing row lists or matched PII.
- [ ] Incident runbooks cover containment, protected evidence, and impact assessment.
- [ ] API/log/CI/vendor outputs tested under pipeline crashes and retries.
- [ ] Metrics track scope coverage, failures, approvals, and overdue reviews.
- [ ] Every review states **what was checked, who remains linkable, residual risk, utility, and unverified surfaces**.

## 37. Key Takeaways

**Test anonymization is not finding and deleting email-shaped strings.** Scrubbed tables still expose learners via `age + location + course + time`, rare milestones, stable hashes, file metadata, overlapping exports, diagnostic logs, and vendor copies. Conclusions depend on **sharing purpose, recipient access, auxiliary context, exposed fields, transformation mechanics, and verified evidence**.

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, the practice pipeline runs **inventory & classification → purpose/audience scoping → pre-transfer minimization → identity/attribute/membership threat modeling → appropriate transformation (generalization, suppression, aggregation, tokenization, DP, or synthetic where justified) → scoped k/l/t/uniqueness/linkage checks → utility/bias verification → JSON/PDF/media/log/CI/AI output and copy inspection → evidence & unknowns recording → authorized release → monitoring schema drift, release history, vendor retention, and deletion**.

Three things to remember:

1. **Name protection levels accurately.** Pseudonymization, hashing, masking, generalization, and synthetic generation do not automatically yield anonymization. Criteria like `k`-anonymity or DP hold meaning only under clearly stated assumptions.
2. **Verify privacy and utility independently.** Safely distorted metrics that misstate completion counts or erase vital cohorts lack utility; conversely, high utility never justifies unauthorized exposure.
3. **Test the entire pipeline, never just the final file.** Logs, exception messages, DLQs, CI artifacts, PDF text layers, backups, caches, vendor stores, and past releases retain raw inputs. Passing tests never guarantee timeless safety or substitute for access controls, retention, and legal accountability.

**Guidance References:** Privacy-by-design, de-identification, and statistical disclosure control frameworks applicable by domain; foundational research on `k`-anonymity, `l`-diversity, `t-closeness`, and differential privacy; NIST Privacy Framework; OWASP Data Protection, Logging, Authorization, and API Security guidance; and Java/JUnit/Spring Boot, PostgreSQL, document format, and vendor AI/data-processing documentation. All SQL, Java, YAML, JSON, Mermaid examples, test fixtures, metrics, and `k`/`l`/`t` figures herein serve **educational illustration only**—neither certifying anonymization nor constituting production-ready code or legal counsel. Before applying in production, verify threat models, methods, tool versions, contracts/regulations, permissions, and actual released artifacts.
