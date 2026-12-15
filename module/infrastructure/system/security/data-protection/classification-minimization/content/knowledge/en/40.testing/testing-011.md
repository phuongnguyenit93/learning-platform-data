# Test False Positive: Testing False Alerts in Data Classification and Minimization

## Learning Objectives

After completing **Test false positive**, learners can:

1. Define **false positives (FP)** accurately across sensitive-data detection, DLP, masking/redaction, and access control—distinguishing FP from false negatives (FN), true positives (TP), and true negatives (TN).
2. Establish **independent ground truth** covering data types, permitted usage scopes, and expected outcomes prior to testing detectors or policies.
3. Construct **context-stratified synthetic datasets** spanning confusing hard negatives such as numeric order codes, fake emails, sample documentation prose, internal IDs, test credentials, and PII-shaped strings.
4. Compute and explain **false-positive rate, precision, false discovery rate, recall, and specificity** alongside exact denominators, avoiding mistaking "false-alert share" for rates over all negatives.
5. Evaluate FP impacts across **data classification, DLP blocking/quarantine, masking, exports, access policies, retention, support, logs, backups, test data, and third-party sharing**.
6. Separate detector defects from **labeling bugs, policy-mapping defects, enforcement bugs, test-oracle flaws, and collector/environment outages**, avoiding tweaking thresholds in the wrong layer.
7. Conduct **precision-oriented regressions, hard-negative testing, boundary testing, stratified sampling, calibration, and threshold comparisons** without inflating false negatives unchecked.
8. Design workflows for **triage, reviewer overrides, time-bound exceptions, deduplication, root-cause fixes, CI/CD quality gates, and sanitized evidence**.
9. Author/read **SQL, YAML, Java/Spring Boot-style pseudocode, JUnit, Gherkin, and Mermaid** artifacts modeling an extensible FP suite.
10. Build dashboards breaking down **FPs by rule, source, class, field, action, recipient, and impact**, paired with denominators, confidence/uncertainty, checker health, and unverified surfaces.

> **Principle:** Reducing false alerts must never rely on disabling detectors, auto-labeling assets `PUBLIC`, or letting unassessed data leave boundaries. Strong testing proves both that **safe legitimate data is not needlessly blocked or masked** and that **genuinely sensitive data stays detected and protected**.

This lesson belongs to the **Testing** chapter of module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. The module guides classification and minimization policies from inventory and sensitivity labeling through purposes and sharing scopes—applying masking, collection limits, retention, deletion, and safeguarding logs, copies, and test data across the lifecycle.

**Scope Notice:** Examples present general technical workflows and patterns. Labels (`RESTRICTED`/`PUBLIC`), quality thresholds, DLP actions, retention terms, and legal/privacy obligations serve as illustrations rather than universal standards. In real systems, ground every check in approved policies, product capabilities, business purposes, actual data, and threat models. Real PII or active secrets are never needed to test false positives.

## 1. What Is a False Positive?

Within a **detection task**, define terms consistently:

- **Positive:** The detector concludes an item **exhibits the target alert condition** (e.g., contains PII, holds a secret, breaches DLP policy, or warrants `RESTRICTED`).
- **Negative:** The detector concludes the item **lacks that condition** within defined scope.
- **False positive:** Detector outputs positive while ground truth confirms the item **does not satisfy the positive condition**.
- **False negative:** Detector outputs negative while ground truth confirms the item **does satisfy the positive condition**.

For example, suppose a sensitive-ID rule flags every 12-digit sequence. A synthetic 12-digit order code inside a user guide triggers the rule even though the data owner confirms it is purely a random order reference lacking personal identity semantics: this is a **candidate FP for that identity rule**, pending scope and ground-truth verification.

### 1.1. FP Does Not Mean "Inconvenient Alert"

An accurate alert can feel noisy or repetitive without being an FP. When an employee sends raw emails to an out-of-purpose recipient and DLP blocks it, delaying workflow is expected—never declare FP merely because users complain.

### 1.2. FPs Are Relative to the Positive Definition

An `.invalid` example email is a **true positive for email-syntax detection**, yet a **false positive if the system treats it as live production customer PII and opens a severe privacy incident**. Always state which claim the detector makes.

### 1.3. FP Does Not Mean Completely Harmless Data

An order code is not a national ID, yet may remain linkable to customers. While the national-ID rule fired falsely, overall classification of that order reference may stay `INTERNAL`/`RESTRICTED` per policy. Never use "false positive" as an excuse to strip all access guards.

### 1.4. Main Consequences of FPs

- DLP blocks valid transactions and disrupts operations.
- Documents pile into quarantine or unneeded investigations.
- Masking over-scrubs fields, destroying utility.
- Support/engineering burns hours triaging noise.
- Staff invent unsafe workarounds because they distrust controls.
- Automation triggers destructive cleanups or wrong access denials.
- Detection and data-quality metrics become skewed.

Minimize FPs carefully while balancing the danger of **FNs letting sensitive data leak**.

## 2. Never Confuse "Positive" Across Classification and Access Rules

Protection platforms integrate multiple distinct decision engines:

| Task | How "Positive" Is Defined | FP Example |
| --- | --- | --- |
| PII detector | Contains personal data matching rule | Shipment lot ID read as government ID |
| Secret scanner | Contains protectable secret | Placeholder `FAKE_TEST_SECRET` flagged as live key |
| DLP violation detector | Transfer breaks policy | Authorized synthetic export blocked |
| Public exposure scanner | Unauthorized public asset | Private object with approved timed share flagged public |
| Classification anomaly | Missing/incorrect label | Valid catalog label from sibling system read as `NULL` |
| Masking-rule selector | Field requires masking in view | Non-sensitive attribute masked by broad regex |
| Access-denial anomaly | Authorized access wrongly refused | Assigned support case falsely denied by policy |

### 2.1. Boolean ALLOW/DENY Alone Fails to Define FP

In authorization tests, defining **`positive = DENY violation`** makes a wrongly blocked valid request a **false-positive violation alert**. Defining **`positive = PERMIT`** makes that identical failure a **false negative on permission**. Declare exact target conditions in every manifest.

### 2.2. Classification Is Multi-Label/Ordered, Not Binary

`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, and `RESTRICTED` form ordered or multiclass tiers. Mislabeling `INTERNAL` as `RESTRICTED` carries vastly different consequences from mislabeling `RESTRICTED` as `PUBLIC`.

### 2.3. Detection Differs from Enforcement

Matching an "email-like string" accurately while the policy engine blocks an authorized synthetic dataset represents an **action-rule defect**, not necessarily a detector failure. Separate pattern detection, data-class semantics, purpose authorization, and egress outcomes.

### 2.4. Coexisting Label Errors and Purpose Violations

A field might not be a government ID yet still carry contact PII; the ID rule fired falsely while blocking external export remained completely valid under the contact class. Never dismiss quarantine solely because one candidate rule reported FP.

### 2.5. Test Oracles Must Capture Full Context

Record per fixture: content type, subject linkability, source/environment, approved label, business purpose, recipient, action, and expected detector/policy verdicts.

## 3. Confusion Matrix: Selecting the Exact Denominators

Binary detector confusion matrix:

| | Ground Truth Positive | Ground Truth Negative |
| --- | ---: | ---: |
| Detector Positive | TP | FP |
| Detector Negative | FN | TN |

### 3.1. False Positive Rate (FPR)

\[
\operatorname{FPR}=\frac{FP}{FP+TN}
\]

FPR measures the fraction of **ground-truth negatives** wrongly flagged positive. Never divide FP by total alerts and call it FPR.

### 3.2. Precision and False Discovery Rate (FDR)

\[
\operatorname{Precision}=\frac{TP}{TP+FP}
\]

\[
\operatorname{FDR}=\frac{FP}{TP+FP}=1-\operatorname{Precision}
\]

FDR measures the fraction of **emitted positive alerts** that turn out wrong—directly answering the operational question "what percentage of alerts waste analyst triage effort?"

### 3.3. Recall and False Negative Rate (FNR)

\[
\operatorname{Recall}=\frac{TP}{TP+FN}
\qquad
\operatorname{FNR}=\frac{FN}{TP+FN}
\]

Raising thresholds to cut FPs tends to raise FNs. Never optimize FPR alone without checking recall.

### 3.4. Specificity and Accuracy

\[
\operatorname{Specificity}=\frac{TN}{TN+FP}=1-\operatorname{FPR}
\]

\[
\operatorname{Accuracy}=\frac{TP+TN}{TP+TN+FP+FN}
\]

In datasets dominated by negatives, high accuracy misleads: a broken detector always returning negative scores high accuracy while missing 100% of sensitive data.

### 3.5. Zero Denominators

When `TP + FP = 0`, precision/FDR are undefined; when `FP + TN = 0`, FPR is undefined. Dashboards must display **`N/A` and insufficient samples**, never substituting `0%` or `100%`.

### 3.6. Units of Measurement

Counting **matches, fields, rows, files, transfers, alerts, tickets, or affected users** yields different metrics. One file triggering ten wrong pattern matches may generate a single DLP incident: match-level FPR differs from alert-level FDR.

## 4. Worked Calculation and Interpretation of FP Metrics

Suppose a detector scans a reviewer-verified fixture suite:

| | True Positive | True Negative |
| --- | ---: | ---: |
| Reported Sensitive | 90 | 30 |
| Reported Not Sensitive | 10 | 870 |

Calculations:

- `TP = 90`, `FP = 30`, `FN = 10`, `TN = 870`.
- **FPR = 30 / 900 = 3.33%.**
- **FDR = 30 / 120 = 25%.**
- **Precision = 90 / 120 = 75%.**
- **Recall = 90 / 100 = 90%.**
- **Specificity = 870 / 900 = 96.67%.**

### 4.1. Why Can Low FPR Still Burden Operations with 25% Wrong Alerts?

Because ground-truth negatives vastly outnumber positives, even a small FPR over large traffic emits substantial false-alert volume. Never summarize quality using a single statistic.

### 4.2. Base-Rate Prevalence Shifts Precision

Given identical FPR and recall, an environment with 1% positives yields far worse precision (higher FDR) than a 10%-positive suite. Synthetic 50/50 benchmarks do not predict live triage load.

### 4.3. Annotation Uncertainty

When reviewers disagree whether an email-like token qualifies as PII under policy, label ground truth **`ADJUDICATION_PENDING`**—never silently mark it "safe" to massage FP counts.

### 4.4. Business-Impact Weighting

One FP halting a live payment event outweighs ten noisy warnings on test documents. Track **impact-weighted FP** under owner-approved weights alongside statistical rates.

### 4.5. Never Fabricate Unsupported Accuracy

Reviewing only emitted alerts without sampling detector negatives leaves source-wide recall and FPR unknowable. Report audited alert FDR, sampling methods, and unknown FNs honestly—never invent TN counts.

## 5. Independent Ground Truth and Labeling Discipline

### 5.1. Establish Ground Truth Independently Before Seeing Model Output

Labelers seeing `RESTRICTED` from the scanner anchor on it and skew results. For critical benchmarks, apply blind reviews or adjudicate from independent evidence and taxonomy rules.

### 5.2. Ground-Truth Record Components

~~~text
fixtureReference
dataSourceType / environment
semanticDataType / sensitivityClass
verifiedSyntheticOrProductionDerivedProvenance
fieldPath / fileType / recordScope
businessPurposeAndAllowedRecipient
expectedDetectorResultForNamedRule
expectedPolicyAction
labelReviewerAndApprovalVersion
adjudicationStatus
effectiveDateOrContext
evidenceReferenceWithLeastPrivilege
~~~

### 5.3. Review Team Roles

Data owners clarify field semantics; security/privacy sets sensitivity and exposure rules; app owners explain source schemas; detector engineers maintain rules. Never force one developer to guess legal/business intent from regex matches.

### 5.4. Handling Disagreements

When reviewers conflict over whether an alias leaks location, mark `REVIEW_PENDING` with unresolved criteria and exclude from `TN`/`FP` until adjudicated. Support multi-label truths where fields legitimately carry multiple categories.

### 5.5. Versioned Oracles

Policy changes redefining protected classes require versioning and re-reviewing ground truth. Yesterday's FP under v1 may become today's TP under v2—never alter expected labels mid-run stealthily.

### 5.6. Minimize Raw Data in Ground-Truth Audits

Rely on synthetic fixtures and safe refs. When real snippets are strictly required for incident triage, isolate them inside restricted vaults with IAM/retention and expose only safe metadata to CI.

## 6. Designing Safe, Representative Test Data

### 6.1. Zero Need for Production Data in CI

Construct synthetic suites containing:
- 12–16-digit numbers formatted as `orderRef` rather than personal IDs.
- Synthetic emails at `.invalid` domains (e.g., `example.invalid`).
- Phone-like examples inside regex documentation.
- Nonfunctional placeholders like `FAKE_TEST_SECRET_NOT_VALID`.
- Timestamps, UUIDs, and hashes colliding structurally with detector patterns.
- Code snippets mentioning "password" lacking real secrets.
- Synthetic CSV rows carrying `customerEmail` headers populated with fake non-live markers.
- Place names labeling projects/test fixtures rather than user addresses.
- Financial formulas inside educational docs.
- Synthetic positive controls carrying clear simulated sensitive semantics.

### 6.2. Hard Negatives

A **hard negative** closely mimics sensitive patterns while failing the rule's true target condition:

| Target Rule | Hard-Negative Fixture |
| --- | --- |
| National ID | Synthetic `orderRef` matching length/pattern within `orders` namespace |
| Email | Fake `.invalid` address in source docs when targeting live customer contacts |
| Phone | Numeric catalog SKU containing hyphens |
| Secret | Explicitly labeled `TEST_ONLY` nonfunctional sample key |
| Card-like digits | Synthetic non-transactional test sequence clearly scoped |
| Location PII | Datacenter region code unlinked to individuals |
| Personal name | Variable/class identifier inside source code |
| Restricted prose | Word "confidential" inside training glossary |
| PII-like CSV | Purely generated synthetic dataset with verified provenance |

**Note:** These remain negative strictly relative to the **named target rule**. An `orderRef` may stay `INTERNAL`/linkable, and fake tokens still need safeguards preventing accidental external calls.

### 6.3. Positive Controls

Pair hard negatives with synthetic positives mimicking real semantics: customer-like `.invalid` emails in fake profiles, fake contacts inside support tickets, and production-formatted nonfunctional secrets. Positive controls confirm detectors still guard sensitive assets.

### 6.4. Provenance Guarantees

A file labeled `TEST` cloned verbatim from production without sanitization is not a valid negative. Attach `generatedBy`, origin, timestamps, purpose, transforms, and approvals to every fixture.

### 6.5. Realistic Distributions

Span Vietnamese diacritics, English, Unicode normalization forms, whitespace, truncation, encodings, quoted CSVs, nested JSON, OCR text where supported, structured/unstructured blends, and schema versions.

### 6.6. Never Fabricate Real Sensitive Records Just to Test

Avoid live access tokens, production passwords, reachable phones/emails, real IDs, or live HR/health records. Synthetic accounts and nonfunctional markers test pipeline behavior within authorized scope.

## 7. Data Classification FPs Differ from DLP Blocking FPs

### 7.1. Data-Class Detectors

Rules observe patterns and propose candidate labels like `RESTRICTED_PERSONAL`. A wrong class label can occur even while the field still warrants `INTERNAL` protection.

### 7.2. DLP Policy Actions

DLP enforces rules such as:

~~~text
if approvedLabel == RESTRICTED
and destination is not approved
and user lacks exception:
    BLOCK or QUARANTINE
~~~

A detector firing positive while downstream policies select `REVIEW` rather than `BLOCK` causes vastly different disruption. Report classifier FPs, policy-decision FPs, and actual blocking FPs separately.

### 7.3. DLP FPs Caused by Recipient Resolution

Suppose a file holds real personal data legitimately minimized and routed to an approved vendor, yet DLP cries "unauthorized export" because it failed to resolve the recipient grant. This is a **violation-policy FP**, not a PII-detector FP.

### 7.4. Inspect Actual Side Effects

If DLP logs `BLOCK` after network bytes already transmitted—or logs raw payloads into error tickets during a false alert—test actual egress/queues and telemetry sinks.

### 7.5. Quarantine as an Independent Policy Action

Separate alerting, quarantine, and blocking. Quarantine spawns copies with dedicated IAM and retention; flooding restricted stores endlessly due to FPs amplifies cost and exposure.

### 7.6. Severity-Tiered False Positives

High-confidence false alerts auto-locking accounts disrupt users far worse than low-confidence informational tickets. Measure **action impact per tier** to design proportional guardrails and reviews.

## 8. False Positives in Masking and Redaction

### 8.1. Over-Masking Destroys Utility

Masking `orderRef` or build numbers as suspected IDs prevents support lookups and analytics joins—an FP of the **mask-selection rule** whenever policy expects those fields clear.

### 8.2. Field-Context Unit Tests

~~~json
{
  "fixtureRef": "DEMO_ORDER_A",
  "orderReference": "123456789012",
  "safeStatus": "SHIPPED",
  "contactEmail": "privacy-a@example.invalid"
}
~~~

Status endpoints may permit `orderReference` per role/purpose while omitting `contactEmail`. Applying blanket JSON regexes masks `orderReference` wrongly. Assert exact projected fields rather than counting `*` characters.

### 8.3. Over-Redaction in Free Text

Over-eager redactors replacing project names, common words like "May", library names, or RFC doc numbers with `[REDACTED]` break debugging. Evaluate prose context, entity types, schema metadata, and utility prior to tuning.

### 8.4. Keep Checking Under-Masking

Loosening rules to spare `orderRef` must never unmask live contact fields and inflate FNs. Pair every unmasked negative check with masked positive assertions.

### 8.5. Catalog Mismatch vs. Redactor Bug

If an asset carries `INTERNAL` correctly yet regex redacts it, the redactor overreached. Conversely, if a sensitive field carries a stale `PUBLIC` label, masking is not an FP. Oracles reflect true sensitivity rather than user convenience.

### 8.6. Output Contracts

Assert exact permitted columns, masked sensitive values, and intact business keys—merely asserting "token absent" fails to catch over-redacted broken responses.

## 9. False Positives in Access Controls and Workflows

### 9.1. Legitimate Access Wrongly Denied

Access monitors flagging assigned support agents reading assigned tickets due to stale role caches or unrefreshed PIPs produce **false-positive violation alerts** (when positive = access breach).

### 9.2. Positive Permission Oracle

~~~text
Actor: AGENT_A
Resource: TICKET_A
Condition: active assignment and verified support purpose
Action: READ_SAFE_SUMMARY
Expected: PERMIT_SCOPED
Observed: DENY_AND_ALERT
Finding: candidate false-positive violation alert
~~~

Verify active grants, purposes, and field sets at evaluation time—never accept an actor claiming "that's my job."

### 9.3. Never Bypass Controls Merely Due to Complaints

An agent calling rules "too strict" never proves an alert false. Require verified identity, resource lineage, policy version, timestamps, and purpose evidence.

### 9.4. Propagation Windows and Stale Caches

Case reassignments can take seconds to reach PIP caches. Test within agreed consistency SLAs rather than calling transient pre-sync blocks bugs when fail-safe gates protect data.

### 9.5. Audit Error Side Effects

If false access denials log full rejected payloads into broad incident queues, FPs trigger secondary leaks. Keep rejection audits sanitized.

### 9.6. Cap FP Workaround Risk

Wrongly refusing legitimate access disrupts operations, yet replacing tight rules with wildcard `READ_ALL` triggers critical FNs. Fix assignment bindings, cache freshness, or narrowly approved exceptions instead.

## 10. PII-Shaped Identifiers: Context-Driven Testing

### 10.1. Format Matches Do Not Prove Semantics

Twelve digits may signify inventory lots, shipment batches, compact timestamps, or government IDs depending on lineage. Length/digit regexes spot **candidates only**.

### 10.2. Context Decides Ground Truth

~~~text
fieldPath = warehouse.shipmentBatchReference
dataOwner = LOGISTICS_PLATFORM
sourceSchema = APPROVED_BATCH_SCHEMA_V2
value = 123456789012
purpose = INTERNAL_ROUTING
groundTruthForNationalIdRule = NEGATIVE
groundTruthForBusinessLinkability = REVIEW_SEPARATELY
~~~

If mapped back to individuals, the ID retains privacy obligations even while negative under national-ID rules. Never generalize one rule's FP into blanket non-sensitivity.

### 10.3. Signals Enabling Responsible FP Reduction

- Authoritative schemas, field categories, and owners.
- Dataset provenance and declared purposes.
- Explicit namespaces (`ORDER_REF`, `PAYMENT_REF`, `CUSTOMER_CONTACT`).
- Meaningful checksums or prefixes.
- Keyword proximity and surrounding labels.
- Endpoint and recipient context.
- Structured field validation ahead of prose scanning where possible.

### 10.4. Never Hardcode "Column Named `orderId` Is Safe"

Order IDs stay linkable, and `internalNote` columns frequently leak raw PII. Scope exceptions tightly to **`fieldPath + sourceSystem + schemaVersion + purpose`**, never blind column-name wildcards.

### 10.5. Format Fuzzing

Test leading zeros, Unicode numerals, delimiters, formatted/unformatted strings, quoted CSV cells, JSON strings, and extremes. Separate format parsers from semantic classifiers to prevent silent FNs.

### 10.6. Drift Triggers

Whenever an `orderRef` joins into customer profiles or hits public APIs, trigger re-review—old FP suppressions must invalidate upon context shifts.

## 11. Source Code, Documentation, and Sample Credentials

### 11.1. Secret Scanners Flagging Test Samples

Unit tests holding `API_KEY=FAKE_TEST_SECRET_NOT_VALID` routinely trip regex patterns. Verify they are confirmed **nonfunctional placeholders** without opening every `API_KEY*` string to bypass.

### 11.2. Test Matrix

| Artifact | Illustrative Expectation | Verification Check |
| --- | --- | --- |
| Verified fake placeholder | Negative for active-secret rule | Does not block release wrongly |
| Synthetic active-format token | Positive for secret-leak rule | Detector catches it cleanly |
| Nonfunctional RFC doc token | Review context | Does not auto-permit lookalikes |
| Config using `secretRef`, no plaintext | Negative for plaintext-secret rule | Confirms ref vs. credential |
| Sample private-key header in docs | Context-dependent | High-risk format still tracked |
| Field named `password` holding fake stub | Scoped context | Infers no live credential |
| Accidentally committed real secret | Positive | Scoped containment and rotation |

### 11.3. The Substring `"TEST"` Proves Nothing

Attackers readily name leaked keys `TEST_SECRET`. Exceptions require verified repo paths, provenance, proof of nonfunctionality, and security review—never substring matching.

### 11.4. Reusable Hard-Negative Corpora

Store safe synthetic corpora with provenance manifests—never paste real revoked secrets into issue trackers or raw suppression configs.

### 11.5. Paired Triage Controls

If dismissing an FP lets a real active-format key slip past elsewhere, fail CI on positive controls. Keep **paired negatives and positives** in every gate.

### 11.6. Scanning Privacy for Proprietary Source Code

Source classification and licensing still restrict third-party sharing even on fake tokens; FP checks grant no right to upload proprietary repos to unvetted SaaS scanners.

## 12. Free Text, NER, Locations, and Multilingual Data

### 12.1. Polysemy Causes FPs

NER models may tag `"Hanoi"` inside a course title as a personal address, or confuse technical library names with people. Clarify whether ground truth targets every entity mention or **individual-linked locations**.

### 12.2. Typical Prose Hard Negatives

- City names inside static shipping-region tables.
- Framework/tool names resembling human names.
- Columns named `customerName` carrying `NULL` or synthetic placeholders.
- Words like `"confidential"` in classification guides.
- Sample `.invalid` emails inside code examples.
- Phone-like numeric strings inside product SKUs.
- Synthetic log dates matching birth-date patterns.

### 12.3. When Keyword Hits Remain True Positives

If a scanner explicitly targets all location mentions, flagging `"Hanoi"` is a TP—even when downstream policy chooses not to block. Align **target semantics** before blaming detectors.

### 12.4. Vietnamese and Unicode Edge Cases

Test Vietnamese diacritics, decomposed vs. precomposed Unicode, unaccented text, abbreviations, punctuation, and OCR noise. Cutting English FPs at the cost of dropping Vietnamese PII fails regression.

### 12.5. Minimal Review Context

Analysts need minimal tokens/metadata to adjudicate NER hits. Prefer synthetic excerpts or isolated review UIs—never dump raw production support threads into CI outputs.

### 12.6. Track Semantic Definition Shifts

`LOCATION_PERSONAL` differs from `GEO_REGION_REFERENCE`. Manage definitions inside versioned catalogs/oracles rather than letting ML engineers redefine targets ad hoc.

## 13. Files, OCR, Object Storage, and Attachments

### 13.1. Extraction Artifacts Trigger False Alerts

OCR/PDF extraction merges adjacent table columns into 12-digit numbers, filenames resemble tax IDs, and blank scanned forms display header words like "Passport" lacking values.

### 13.2. Layer-by-Layer Testing

1. File type and source/purpose metadata.
2. Text extraction and layout reconstruction.
3. Detector semantic classification.
4. Policy decisions and recipient checks.
5. Actual quarantine, block, or sharing execution.
6. Sanitized alerts/evidence sans raw payloads.

### 13.3. Separate Extraction Bugs from Classifier Bugs

When OCR concatenates two numeric columns into a fake ID that the regex matches accurately, fix layout parsing—tweaking detector thresholds leaves OCR broken.

### 13.4. Paired Document Fixtures

Maintain synthetic PDFs/CSVs/docs testing:
- Blank template forms containing sensitive labels only.
- Filled forms carrying positive synthetic markers.
- Noisy multi-column numeric product tables.
- Multi-sheet/multi-section files with safe canaries.
- Textless binaries carrying sensitive metadata.
- Encodings spanning diacritics and Unicode variations.

### 13.5. Avoid Infinite Quarantine Bloat

Quarantined FP files demand owner reviews, ACLs, and bounded TTLs—never replicate raw quarantined artifacts across unvetted triage tools.

### 13.6. File Metadata Remains Linkable

Even clean file contents can hide `customerRef` inside object keys or filenames. Track content detection independently from metadata sensitivity.

## 14. Databases, Data Lakes, and Schema Labeling

### 14.1. Column-Name Heuristics Trigger FPs

Columns named `customer_reference` may hold opaque IDs; auto-tagging `HIGHLY_RESTRICTED` purely on keyword `"customer"` over-classifies when policy specifies `INTERNAL_LINKABLE`—yet still forbids making it `PUBLIC`.

### 14.2. Isolate Tests by Layer

- Schema/column-name detectors.
- Row-content scanners (where approved).
- Data-owner label sign-offs.
- Lineage propagation.
- Access, masking, and export policies.
- Retention mappings.

### 14.3. Unprovenanced "Synthetic" Tables

If warehouses ingest anonymized-looking production dumps lacking transformation proofs, never mark them ground-truth negatives merely from clean column names—flag `UNKNOWN` pending provenance review.

### 14.4. Derived Copies and Inference Risks

Joined aggregates stripped of direct IDs can still isolate small groups; flagging them `RESTRICTED` for inference risk can be valid rather than an FP. Test disclosure scenarios before assuming aggregates are negative.

### 14.5. Schema Drift Triggers FPs

Renaming `email` to `contactReference` can leave stale restrictive labels blocking valid uses. Test approved transform semantics explicitly instead of silently downgrading labels upon renames.

### 14.6. Purpose-Based Over-Classification

Tables labeled `RESTRICTED` overall can still expose authorized status views via strict projections. Never weaken table-wide classification solely to unblock one safe projection—verify **field-level projection** instead.

## 15. APIs, Messaging, Headers, and In-Transit DLP

### 15.1. Valid Payloads Flagged by Patterns

A 16-digit `transactionRef` inside JSON can trigger financial-ID rules. Cross-check approved field lists, semantics, and destinations before silencing rules.

### 15.2. Multi-Layer Enforcement

~~~mermaid
flowchart LR
    P["Producer/schema"] --> S["Payload serializer"]
    S --> D["Detector/classifier"]
    D --> A["Purpose, field and recipient policy"]
    A --> G["Gateway/block/review/allow"]
    G --> T["Actual recipient/test sink"]
    D --> F["Safe finding and labeled review"]
    T --> V["Positive delivery and forbidden marker checks"]
~~~

### 15.3. Clean Bodies with Sensitive Headers

DLP spotting `customerEmail` inside header `x-user-email` blocks rightly—body-only inspections wrongly scream FP unless testing complete serialized messages including topic keys, trace baggage, query strings, and filenames.

### 15.4. Post-Poll Consumer Filtering Never Excuses Raw Broadcast

Publishing `RESTRICTED` payloads onto shared topics violates boundaries even if consumers promise to discard fields post-poll. DLP blocking publication is a TP violation.

### 15.5. Retries and DLQs

An FP causing infinite retries and copying raw payloads into DLQs multiplies exposure. Test retry caps, quarantine ACLs, TTLs, and redacted error logs alongside detection accuracy.

### 15.6. Approved External Recipients

Transactional notices require authorized contact routes; policies banning everything outside the org over-block. Test valid approved-grant transfers paired with unapproved-endpoint denials.

## 16. False Positives in Data Minimization

### 16.1. Over-Minimization Breaks Legitimate Operations

Minimization does not erase every linkable key. Delivery routing legitimately requires minimal stop references; banning all location references breaks fulfillment.

### 16.2. Necessity Depends on Use Case

| Purpose | Fields to Check | When FP Occurs |
| --- | --- | --- |
| Order status notice | `orderRef`, status, approved channel | Blocks approved `orderRef` |
| Assigned delivery | Scoped stop/contact | Blocks `stopRef` for assigned courier |
| Support resolution | Case-scoped safe excerpt | Over-redacts entire ticket summary |
| KPI analytics | Aggregates/time buckets | Quarantines disclosure-safe aggregates |
| Security audit | Minimal actor/action/time | Blocks authorized audited reads/retention |
| Backup recovery | Approved snapshot/image | Blocks DR restore over test/system IDs |

### 16.3. Business Utility Never Overrides Missing Authorization

Needing a phone/address operationally still requires purpose/recipient authorization and minimization elsewhere. Derive positive utility tests strictly from approved necessity matrices.

### 16.4. Paired Variants

Pair every allowed-flow test with a forbidden sibling flipping one variable (recipient, resource, purpose, field, or assignment) so broad FP fixes immediately break forbidden pairs.

### 16.5. Measure Utility Metrics

Track successful minimal deliveries, processed record ratios, masked-output usability, workaround incidence, and quarantine backlogs—not alert counts alone.

### 16.6. Apply Minimization to Triage Artifacts Too

Copying entire payloads into support tickets to ask for an FP unblock creates worse exposure than the original block. Triage solely via safe `evidenceRef` pointers and restricted case stores.

## 17. Retention, Deletion, and Backups: FPs Carrying Irreversible Risk

### 17.1. Retention Expiry FPs

Flagging an active valid-purpose asset as "expired" constitutes an **expiry/eligibility detector FP**—far worse than alert noise if auto-purges destroy needed records or breach holds.

### 17.2. Lifecycle Oracles

Verify:
- Purpose retention anchors (T0).
- Record and copy owners.
- Legal hold scopes and expiries.
- Provider backup lifecycle semantics.
- Active deletion/restriction requests.
- Derived-copy duties.
- Exception and approval states.
- Target types and recoverability.

### 17.3. Never Disable Retention Enforcement Due to FPs

Fix faulty expiry anchors/rules rather than pausing cleanup globally and hoarding raw PII indefinitely.

### 17.4. Dry Runs and Staged Actions

Before destructive runs, test candidate queries on synthetic sets, audit dry runs, gather required approvals, restrict serving first, and reconcile post-cleanup. Dry runs prove neither purge completion nor production safety.

### 17.5. Backup Labeling FPs

Scanners flagging synthetic sensitive canaries inside immutable backups for instant wipe overlook backup DR obligations—enforce **scoped restore restrictions** rather than invalidating recovery chains.

### 17.6. Recovering After False-Positive Purges

Test isolated recovery of wrongly removed synthetic fixtures without letting restores wipe legitimate deletion requests or resurrect revoked records.

## 18. Analytics, AI, and Policy False-Positive Diagnosis

### 18.1. AI Classifiers Mislabeling Attributes

Models labeling product SKUs as emails or class names as personal names require confusion-matrix slicing by language, data type, class, confidence, and preprocessing.

### 18.2. Generated Explanations Are Not Proof

A model claiming "contains national ID" without pinpointing a verifiable field/span is never ground truth. Require safe span/field refs plus human adjudication.

### 18.3. LLM Privacy Scanning Can Spawn External Transfers

Sending raw tickets to external LLMs to ask "is PII present?" creates third-party processing requiring authorization. Prefer synthetic corpora, local/approved models, or metadata-first scans over ad-hoc live data uploads.

### 18.4. AI/RAG False Blocking

Output guards blocking public glossaries over the word `"password"` indicate FP overreach—yet blocking when an appendix hides a real private key stays valid. Verify source chunk provenance directly.

### 18.5. Embeddings and Aggregates Are Not Inherently Negative

Derived representations remain linkable or reconstructible. Review exposure before marking derived artifacts ground-truth negative.

### 18.6. Non-Determinism

Stochastic models shift across runs. Test across seeds/trials, pin model versions/configs, and report uncertainty—never declare "zero FP guaranteed" from one run.

## 19. Evaluation Sampling: Don't Benchmark Solely on Hard Negatives

### 19.1. Three Dataset Splits

- **Development set:** Analyze rules, build hard negatives, calibrate thresholds.
- **Validation set:** Tune configs/thresholds and compare alternatives.
- **Holdout test set:** Frozen evaluation split untouched during tuning.

Version and periodically refresh splits when policies evolve.

### 19.2. Multi-Source Sampling

~~~text
Structured DB:
  schema-matched positive, order IDs, UUIDs, free-text values
Documents:
  formatted tables, glossary, sample forms, OCR artifacts
Code/repository:
  example credentials, generated config, active-secret positives
Message/API:
  body, headers, route keys, schema revisions
Logs:
  safe code messages, fake personal markers, trace baggage
Analytics:
  aggregates, pseudonymous references, small cohorts
Third-party:
  authorized recipient, unapproved recipient paired actions
~~~

### 19.3. Stratified Sampling

If traffic comprises 70% structured logs, 20% CSVs, and 10% support notes, an 80%-OCR benchmark misstates operational FPR. Report per-slice metrics alongside true-proportion weighted aggregates where known.

### 19.4. Separate Stress Suites from Representative Suites

Oversample rare hard negatives inside a **regression stress suite** while estimating production rates solely from **representative suites**—never merge denominators and report "production FPR."

### 19.5. Correlated Samples

1,000 synthetic rows from one template do not equal 1,000 independent trials. Cluster uncertainty by source, asset, document, or tenant and document sampling mechanics.

### 19.6. Unlabeled Samples

Without verified ground truth, compute zero `FP`/`TN` rates. Sample strata for blind adjudication first, tracking unresolved ambiguities honestly.

## 20. Slicing Precision/FPR and Aggregation

### 20.1. Break Down Totals Into Actionable Slices

A 2% aggregate FPR can hide 25% FPR on Vietnamese prose or 40% on order IDs. Always report business-critical slices individually.

### 20.2. Slice Dimensions

| Dimension | Examples |
| --- | --- |
| Rule/entity | Email, phone, secret, government ID, free text |
| Source | PostgreSQL, object CSV, Kafka, API, repo, PDF |
| Environment | Development, production-like sandbox |
| Language | Vietnamese, English, mixed, code |
| Data format | Nested JSON, CSV, plain text, OCR |
| Classification | `INTERNAL`, `RESTRICTED`, `UNKNOWN` |
| Action | `ALERT`, `MASK`, `BLOCK`, `QUARANTINE`, `DELETE_CANDIDATE` |
| Recipient | Internal, approved vendor, unapproved external |
| Purpose | Support, analytics, notifications, fraud |
| Policy version | v1/v2 thresholds and exceptions |
| Owner | Application/data teams within approved scopes |
| Impact | Delayed transactions, over-redacted fields, analyst hours |

### 20.3. Micro vs. Macro Averaging

**Micro-averaging** pools `TP`/`FP`/`FN`/`TN` globally (dominated by high-volume sources); **macro-averaging** averages slice rates equally (highlighting weak slices yet noisy on tiny samples).

### 20.4. Weighted Cost Metrics Must Stay Explicit

Where false transaction blocks hurt far more than alert-only warnings, report weighted cost explicitly with stated cost formulas—never disguise weighted cost as FPR.

### 20.5. Sparse Slices

Slices lacking ground-truth negatives report `N/A` rather than `0%`. Flag slices below minimum sample counts with uncertainty notes.

### 20.6. Report Counts Alongside Confidence

A 0% rate over 3 rows means far less than 1,000 independent evaluations. Always surface `TP`, `FP`, `TN`, `FN`, sample sizes, and selection protocols.

## 21. Statistical Uncertainty and Confidence Intervals

### 21.1. Point Estimates Hide Sample Size

Observing `0 FP` across `n = 20` negatives never proves true FPR is `0%`.

### 21.2. Rule of Three Heuristic

Under approximate independence, representativeness, and low event rates, `0 FP` in `n` negatives suggests a rough 95% upper bound near **`3/n`** (e.g., `0/100` implies up to ~`3%`, not `0%`). Treat this purely as a heuristic rather than substituting for formal confidence intervals.

### 21.3. Wilson Score Intervals

For binomial proportions near 0 or 1 or modest samples, Wilson intervals outperform naive normal approximations—adjusting further when samples cluster or reflect stratification.

### 21.4. Statistics Never Prove Architectural Compliance

A 95% interval bounds sampled detector behavior under stated assumptions; it proves nothing about vendor training terms, uninventoried assets, or untested pipelines.

### 21.5. Paired Before/After Comparisons

When tuning thresholds, run v1 and v2 over **identical fixtures and policy contexts** to measure flip counts (`v1 wrong → v2 right` vs. `v1 right → v2 wrong`), applying paired tests (such as McNemar's test where binary independence assumptions fit).

### 21.6. Model Confidence Scores Are Not FPR Intervals

A `0.97` per-prediction classifier score never equates to `"policy FPR is 3% ± 1%"`. Keep internal model confidence distinct from empirical evaluation intervals.

## 22. Threshold Tuning and Precision–Recall Trade-Offs

### 22.1. Raising Thresholds Cuts Alerts at Recall's Expense

Higher cutoffs silence borderline negatives—lowering FPs while dropping borderline TPs and raising FNs.

### 22.2. Compare Operating Points Across Multiple Thresholds

| Illustrative Score Cutoff | TP | FP | FN | TN |
| --- | ---: | ---: | ---: | ---: |
| 0.50 | 92 | 50 | 8 | 850 |
| 0.70 | 90 | 30 | 10 | 870 |
| 0.90 | 75 | 10 | 25 | 890 |

These simulated numbers over 100 positives and 900 negatives demonstrate qualitatively how tightening thresholds cuts FPs from 50 to 10 while ballooning missed positives from 8 to 25.

### 22.3. Tiered Thresholds by Action

Pipelines commonly assign:
- Low score: no alert or telemetry sample.
- Medium score: `REVIEW` with safe metadata.
- High score: `BLOCK` under policy.
- Critical risk: security incident escalation.

Never impose one global threshold across data classes and recipients carrying unequal harm.

### 22.4. Calibration

Interpret scores like `0.8` strictly per classifier documentation and representative calibration. Never trigger irreversible auto-deletes from uncalibrated model scores claiming "80% sure."

### 22.5. Resist Ticket Pressure to Bypass Thresholds

Teams demanding looser blocks to speed workflows cannot modify production thresholds unilaterally. Require testing, evidence, risk reviews, and phased rollouts.

### 22.6. Roll Back on High-Risk FN Regressions

Whenever tuning leaks previously caught synthetic positives, CI or canary gates must halt/roll back—preserving recall for critical categories outranks shaving alert counts.

## 23. Risk-Weighted Error Budgets: Not All FPs Are Equal

### 23.1. Differentiating Action Costs

| FP Action | Impact to Measure |
| --- | --- |
| Alert-only | Analyst triage minutes, fatigue, duplicate tickets |
| Mask | Lost API utility, broken support workflows |
| Quarantine | Delivery delays, extra restricted copy sprawl |
| Block export | Lost transactions, delayed reporting SLAs |
| Disable user | Interrupted authorized work |
| Auto-delete candidate | Risk of irreversible loss |
| Revoke credential | Workflow/service outages |
| Incident escalation | Operational distraction and overhead |

### 23.2. Illustrative Impact Formula

~~~text
impactWeight =
  businessCriticality * operationDisruption
  + sensitiveReviewCost
  + downstreamReprocessingCost

weightedFP = sum(impactWeight over confirmed FP)
~~~

Never treat weights as universal constants; obtain owner approval and track FN harm simultaneously.

### 23.3. Reviewer Time

Track triage duration including escalations and reopenings—without gaming "minutes per ticket" via blind auto-dismissals.

### 23.4. User Workarounds

Strict FPs driving staff to email raw spreadsheets personally or paste screenshots into unapproved chats amplify risk. Monitor safe adoption alongside legitimate workflow friction.

### 23.5. Protecting Critical Operational Availability

A global 0.1% FPR rule blocking healthy DR backups triggers outages. Gate critical positive operational flows inside release suites.

### 23.6. Error Budgets Never Excuse Dropping Policy

Higher FPs remain acceptable where guarding live secrets or Restricted records. Balance residual FN risk and obligations rather than dictating one flat FPR cap everywhere.

## 24. Root-Cause Analysis: Where Did the Defect Occur?

### 24.1. Defects Extend Beyond Regexes

~~~mermaid
flowchart TD
    I["False-positive report candidate"] --> C["Check authoritative data and purpose"]
    C --> L{"Ground truth confirmed?"}
    L -- "No/unknown" --> R["Restricted adjudication"]
    L -- "Yes" --> D["Identify detector, label, policy or enforcement layer"]
    D --> X{"Root cause?"}
    X --> A["Extractor/format issue"]
    X --> B["Over-broad rule or threshold"]
    X --> M["Wrong data lineage/classification mapping"]
    X --> P["Stale purpose/recipient/grant"]
    X --> E["Duplicate alerts and workflow logic"]
    A --> T["Minimal targeted remediation"]
    B --> T
    M --> T
    P --> T
    E --> T
    T --> V["Paired negative/positive regression"]
    V --> O["Scoped closure and monitoring"]
~~~

### 24.2. Frequent Root Causes

- Overbroad keywords or regexes.
- Missing schema/semantic context.
- OCR/extraction column merging.
- Taxonomy conflating linkable IDs with personal identifiers.
- Unrecorded test/staging provenance.
- Stale or mispropagated source labels.
- Slow PIP/identity/assignment caches.
- Incomplete or stale DLP recipient/purpose registries.
- Policy rules combining conditions with `OR` instead of `AND`.
- Multiple scanners double-alerting one underlying event.
- Alert taxonomy flaws turning rule matches into "confirmed leaks."
- Blanket JSON masking selectors.
- Uncalibrated thresholds post-model update.

### 24.3. Isolate Layers Before Patching

A pattern match may be accurate while the label or enforcement rule is too tight. Blanket-allowlisting regexes breaks true catches elsewhere. Instrument extraction, detection, labeling, policy, and enforcement separately.

### 24.4. Check Training/Evaluation Leakage

If hard negatives leaked into classifier training or LLM pretraining, benchmarks flatter metrics falsely. Guard holdouts and provenance strictly.

### 24.5. Fix Upstream Instead of Downstream Suppression

Correct misclassified `orders.reference` semantics and propagation upstream rather than sprinkling consumer exceptions—without downgrading entire tables for one safe column.

### 24.6. Alert Duplication Is Not Detection FP

One true positive spawning 100 tickets is a **deduplication bug, not 99 FPs**. Measure unique findings separately from alert volume.

## 25. Exceptions, Allowlists, and Suppressions: Strictly Scoped

### 25.1. Anatomy of a Valid Exception

~~~text
exceptionReference
ruleReference
scope (asset, field, source, environment, recipient, action)
verifiedGroundTruthReference
reasonAndRiskReview
approvedBy
effectiveFrom/effectiveUntil
policyVersion
positiveControlThatMustStillTrigger
reviewDueAndRevocationCondition
auditEvidenceReference
~~~

### 25.2. Global Allowlist Anti-Patterns

"Ignore all 16-digit strings" drops payment card detection; "skip `test/` paths" lets live committed keys slip through.

### 25.3. Context-Specific Suppression

Suppress strictly `APPROVED_ORDER_REFERENCE_V2` when verified against schema/source/purpose while keeping `customer.paymentValue` and unknown fields actively scanned.

### 25.4. Exceptions Never Alter Overall Asset Classification

Exempting `orderReference` from national-ID alerts never grants `PUBLIC` access if linkability requires `INTERNAL` protection. Suppress the specific rule alert without dropping asset controls.

### 25.5. Expiration and Drift

Bind every suppression to expirations and triggers—auto-reopening upon schema, purpose, or source changes rather than renewing forever because "nobody complained."

### 25.6. Paired Regression Testing for Exceptions

Every suppression must verify both that the approved hard negative passes cleanly **and** that a nearby sensitive positive inside the same namespace/path **still triggers**.

## 26. Human Review and Feedback Loops

### 26.1. Analysts Must Record Context Beyond Clicking "False Positive"

Capture FP category, source/field, rule, semantic context, policy, actual action, impact, and reason code—never pasting raw PII into general tickets.

### 26.2. Disposition Taxonomy

| Disposition | Meaning |
| --- | --- |
| `CONFIRMED_FP_DETECTOR` | Candidate positive violated named rule definition |
| `CONFIRMED_FP_POLICY_ACTION` | Detection valid; `BLOCK`/`MASK` defied approved scope |
| `CONFIRMED_FP_CLASSIFICATION` | Underlying approved label was wrong |
| `DUPLICATE_TP` | True finding emitted multiple alerts |
| `TRUE_POSITIVE` | Accurate data/violation alert |
| `INDETERMINATE` | Insufficient evidence |
| `POLICY_GAP` | Missing oracle/purpose decision |
| `CONNECTOR_ERROR` | Faulty extractor or source connector |
| `EXCEPTION_APPROVED` | Scoped, time-bound deviation |
| `NOT_REPRODUCED` | Cannot reproduce; never default to FP |

### 26.3. Handling Disagreements

Escalate conflicts to data/privacy/security owners per sensitivity; track inter-annotator metrics (e.g., kappa) by slice while resolving ground truth formally.

### 26.4. Never Auto-Deploy Reviewer Dismissals

Human feedback feeds change requests, paired regressions, code reviews, and canary rollouts—preventing poisoning from untrusted users dismissing their own blocks.

### 26.5. Protected Evidence Vaults

Keep necessary raw inspection snippets inside isolated case vaults while tickets/alerts carry safe refs, bounded by dedicated retention and approval logs.

### 26.6. Backtesting Overrides

Replay synthetic rule suites on every approved exception to verify FP/FN deltas—never treat user overrides as automatic truth that the whole rule is broken.

## 27. Monitoring and False-Positive Trends

### 27.1. Stratify Reports

Track:
- Candidate alerts, unique findings, and confirmed dispositions.
- Reviewed vs. unreviewed backlogs.
- FPR across reviewed negative ground-truth sets.
- FDR across audited alerts (noting selection bias).
- `TP`/`FP`/`FN`/`TN` counts per rule, source, and action.
- Time-to-triage, time-to-fix, and recurrence.
- Business impact from over-blocking, over-masking, and quarantine.
- High-risk FN regressions post-tuning.
- Detector/collector health alongside uninspected paths.

### 27.2. Illustrative Dashboard Snapshot

~~~text
Rule: PERSON_IDENTIFIER_PATTERN_V4
Scope: CSV orders export in approved test environment
Reviewed negatives: 900
Confirmed FP: 30
FPR on sampled negatives: 3.33%
Reviewed positive alerts: 120
Confirmed TP among alerts: 90
FDR within this audited set: 25%
Positive recall fixtures: 90 / 100 = 90%
Top FP slice: orderReference numeric field
Change candidate: scoped semantic field rule
Unknown: external provider internal logging
~~~

Never confuse simulated benchmarks with live production measurements.

### 27.3. Never Fix Alert Fatigue by Silencing Logs

Fix deduplication, semantic mappings, and routing—never disable audits or global detectors without FN risk sign-off.

### 27.4. Watching Source Drift

App column changes, added JSON fields, SDK/OCR swaps, or new regions shift FP profiles. Correlate spikes against schema and deployment versions rather than calendar dates alone.

### 27.5. Unbiased Review Sampling

Reviewing only user complaints skews FDR estimates. Draw stratified random samples across alerts and negatives, disclosing confidence bounds.

### 27.6. Shared Rules Across Contexts

A single secret/PII rule spanning code repos, gateways, and backups faces wildly varying traffic. Tune per source rather than chasing one global cutoff.

## 28. SQL: Storing Ground Truth and Detector Outcomes

All tables below use **synthetic test metadata** in PostgreSQL-style SQL—zero customer records, active keys, or live samples.

### 28.1. Reviewer-Approved Fixtures

~~~sql
CREATE TABLE fp_test_fixture (
    fixture_reference VARCHAR(180) PRIMARY KEY,
    source_class VARCHAR(100) NOT NULL,
    detector_target VARCHAR(120) NOT NULL,
    ground_truth_positive BOOLEAN NOT NULL,
    ground_truth_version VARCHAR(100) NOT NULL,
    oracle_approval_reference VARCHAR(180) NOT NULL,
    expected_policy_action VARCHAR(100) NOT NULL,
    synthetic_provenance_reference VARCHAR(180) NOT NULL,
    review_state VARCHAR(80) NOT NULL
);
~~~

`ground_truth_positive` binds strictly to `detector_target`; restrict official metric calculations to `review_state = 'APPROVED'`.

### 28.2. Per-Run Versioned Results

~~~sql
CREATE TABLE fp_detector_run (
    run_reference UUID NOT NULL,
    fixture_reference VARCHAR(180) NOT NULL
        REFERENCES fp_test_fixture(fixture_reference),
    detector_version VARCHAR(120) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    predicted_positive BOOLEAN NOT NULL,
    observed_policy_action VARCHAR(100) NOT NULL,
    observed_test_sink_reference VARCHAR(180),
    observed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_reference, fixture_reference)
);
~~~

Each `run_reference` snapshots exact configs; include an iteration/seed key when averaging nondeterministic models rather than overwriting runs.

### 28.3. Computing Counts Strictly Over Approved Oracles

~~~sql
SELECT
    p.run_reference,
    p.detector_version,
    f.detector_target,
    COUNT(*) AS reviewed_cases,
    COUNT(*) FILTER (
        WHERE p.predicted_positive AND f.ground_truth_positive
    ) AS tp,
    COUNT(*) FILTER (
        WHERE p.predicted_positive AND NOT f.ground_truth_positive
    ) AS fp,
    COUNT(*) FILTER (
        WHERE NOT p.predicted_positive AND f.ground_truth_positive
    ) AS fn,
    COUNT(*) FILTER (
        WHERE NOT p.predicted_positive AND NOT f.ground_truth_positive
    ) AS tn
FROM fp_detector_run p
JOIN fp_test_fixture f
  ON f.fixture_reference = p.fixture_reference
WHERE p.run_reference = :approved_run_reference
  AND f.review_state = 'APPROVED'
GROUP BY p.run_reference, p.detector_version, f.detector_target;
~~~

Never combine incompatible `detector_target` definitions into one blended FPR figure.

### 28.4. Guard Against Dropped Cases

Inner joins hide unexecuted fixtures from denominators. Reconcile **expected manifest count vs. observed predictions** and flag `NOT_RUN`—never pass incomplete runs.

### 28.5. Immutable Oracle Versioning

Snapshot oracle versions per run or key fixtures by immutable versions so subsequent label edits never silently rewrite historical metrics.

## 29. SQL: Computing FPR, FDR, Precision, and Recall Safely

### 29.1. Metrics Query

~~~sql
WITH counts AS (
    SELECT
        p.run_reference,
        p.detector_version,
        f.detector_target,
        COUNT(*) FILTER (
            WHERE p.predicted_positive AND f.ground_truth_positive
        ) AS tp,
        COUNT(*) FILTER (
            WHERE p.predicted_positive AND NOT f.ground_truth_positive
        ) AS fp,
        COUNT(*) FILTER (
            WHERE NOT p.predicted_positive AND f.ground_truth_positive
        ) AS fn,
        COUNT(*) FILTER (
            WHERE NOT p.predicted_positive AND NOT f.ground_truth_positive
        ) AS tn
    FROM fp_detector_run p
    JOIN fp_test_fixture f
      ON f.fixture_reference = p.fixture_reference
    WHERE p.run_reference = :approved_run_reference
      AND f.review_state = 'APPROVED'
    GROUP BY p.run_reference, p.detector_version, f.detector_target
)
SELECT
    run_reference,
    detector_version,
    detector_target,
    tp, fp, fn, tn,
    fp::numeric / NULLIF(fp + tn, 0) AS false_positive_rate,
    fp::numeric / NULLIF(tp + fp, 0) AS false_discovery_rate,
    tp::numeric / NULLIF(tp + fp, 0) AS precision,
    tp::numeric / NULLIF(tp + fn, 0) AS recall
FROM counts;
~~~

`NULLIF(..., 0)` returns `NULL` on empty denominators—render `N/A` in UIs instead of `0%`. Specify whether counts reflect matches, fields, or transfers.

### 29.2. Consistent Units of Analysis

One file matching a regex three times yet blocked once should not tally three block FPs. Track block-level actions in a dedicated per-transfer decision table.

### 29.3. Confusion Matrices Miss Side-Effect Failures

The SQL above inspects detector classifications only. Check actual `BLOCK`/`ALLOW` accuracy by joining expected actions against verified test-sink observations.

### 29.4. Account for Selection Bias

Metrics computed strictly from user complaints reflect the **complaint cohort only**, not global traffic rates. Record sample provenance explicitly.

### 29.5. Version Comparisons

Compare model/cutoff updates strictly over paired fixtures across distinct runs—never mutate historical rows to boast improvement.

## 30. SQL: Tracking Dispositions and Remediation Lifecycles

### 30.1. Finding Registry

~~~sql
CREATE TABLE fp_review_finding (
    finding_reference UUID PRIMARY KEY,
    detector_reference VARCHAR(180) NOT NULL,
    source_asset_reference VARCHAR(180) NOT NULL,
    source_field_path VARCHAR(500),
    alert_reference VARCHAR(180) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    issue_category VARCHAR(100) NOT NULL,
    review_state VARCHAR(80) NOT NULL,
    disposition VARCHAR(100),
    assigned_owner_reference VARCHAR(180),
    review_due_at TIMESTAMPTZ,
    oracle_evidence_reference VARCHAR(180),
    remediation_reference VARCHAR(180),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL
);
~~~

### 30.2. Separate Review Dispositions

Keep `CONFIRMED_FP_*` distinct from `TP_DUPLICATE`, `POLICY_GAP`, `EXTRACTION_ERROR`, and `NOT_REPRODUCED` to keep trend reports honest.

### 30.3. Grouping FPs by Root Cause

~~~sql
SELECT
    detector_reference,
    issue_category,
    COUNT(*) FILTER (
        WHERE disposition IN (
            'CONFIRMED_FP_DETECTOR',
            'CONFIRMED_FP_POLICY_ACTION',
            'CONFIRMED_FP_CLASSIFICATION'
        )
    ) AS confirmed_fp_findings,
    COUNT(*) FILTER (
        WHERE review_state IN ('NEW', 'TRIAGE', 'ADJUDICATION_PENDING')
    ) AS open_findings
FROM fp_review_finding
GROUP BY detector_reference, issue_category;
~~~

These are **finding counts, not FPR**, since negative denominators reside elsewhere. Track blocked-event volume separately to weigh impact.

### 30.4. Protect Review Metadata

Asset paths, policies, and owners expose internal topology; enforce IAM, retention, and audits while barring real PII as finding keys.

### 30.5. Bound Every Exception

Real exceptions bind reviewers, exact scopes, reasons, expirations, paired positive tests, and approval refs—never a blanket `dismissed=true` switch.

## 31. YAML: False-Positive Test Policy and Acceptance Gates

~~~yaml
policy_id: TEST_FALSE_POSITIVE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Testing
lesson: Test false positive
approval_state: NEEDS_REVIEW

ownership:
  data_owner: DATA_GOVERNANCE_OWNER
  security_owner: PRIVACY_SECURITY_REVIEWER
  detector_owner: DLP_AND_CLASSIFICATION_TEAM
  service_owner: INTEGRATION_ENGINEERING

ground_truth:
  oracle_registry_ref: REVIEWED_SYNTHETIC_FIXTURES_V1
  require_versioned_target_positive_definition: true
  require_reviewed_oracle: true
  unknown_or_disputed_truth: EXCLUDE_FROM_CONFUSION_COUNTS
  no_production_secrets_in_fixtures: true

evaluation:
  independent_holdout_required: true
  representative_and_hard_negative_suites_separate: true
  split_by_rule_source_language_action: true
  publish_tp_fp_fn_tn_counts: true
  publish_fpr_and_fdr_with_denominators: true
  publish_positive_recall: true
  undefined_denominator: REPORT_NA
  missing_test_sink: FAIL_ACTIVATION
  record_unverified_paths: true

quality_gates:
  threshold_source: APPROVED_RISK_BASED_RULE_TARGETS
  no_unreviewed_global_rule_disable: true
  no_unreviewed_public_downgrade: true
  high_risk_positive_regression: BLOCK_RELEASE
  business_critical_legitimate_workflow: MUST_PASS
  fallback_for_unknown_sensitive_data: RESTRICT_OR_REVIEW
  test_negative_and_positive_pairs: true

detection_and_enforcement:
  separate_detector_label_and_policy_decisions: true
  inspect_body_headers_keys_and_error_paths: true
  verify_actual_quarantine_block_or_allow: true
  avoid_full_raw_samples_in_alerts: true
  prevent_duplicate_alerts: true
  maintain_current_recipient_and_purpose_authorization: true

exceptions:
  require_specific_rule_and_field_scope: true
  require_approved_ground_truth: true
  require_owner_expiry_and_review_trigger: true
  paired_positive_control_must_still_trigger: true

review_triggers:
  - RULE_OR_MODEL_THRESHOLD_CHANGE
  - NEW_SCHEMA_FIELD_OR_DATASOURCE
  - NEW_VENDOR_RECIPIENT_OR_PURPOSE
  - OCR_OR_EXTRACTION_LIBRARY_CHANGE
  - CLASSIFICATION_POLICY_CHANGE
  - MASKING_OR_RETENTION_CHANGE
  - SURGE_IN_ALERT_VOLUME_OR_BLOCKED_WORKFLOWS
  - HIGH_RISK_FALSE_NEGATIVE_REGRESSION
  - INCIDENT_OR_REVIEWER_OVERRIDE
~~~

### 31.1. `NEEDS_REVIEW` Is Not Production Approval

This YAML expresses policy-as-code. Real thresholds, enforcement engines, and exceptions require active configuration and owner approval.

### 31.2. Never Enforce One Blanket Threshold

Credit-card leak blockers tolerate far different FPR than passive keyword logs. Define thresholds per sensitivity and disruption tier.

### 31.3. Never Gate Releases on One Metric

Dropping FPs at the cost of missing high-risk TPs fails acceptance. Require balanced confusion metrics, slice reviews, sink verification, and positive workflow health.

### 31.4. Check Deployed Config vs. Repo Config

Verify runtime `ruleVersion`, `policyVersion`, and SDK fallbacks on live gateways to catch stale-deployment drift.

## 32. Java: Decoupling Test Oracles from Detectors

### 32.1. Illustrative Records

~~~java
record FalsePositiveFixture(
    String reference,
    String targetCondition,
    boolean groundTruthPositive,
    String oracleVersion,
    String sourceClass
) {}

record DetectorDecision(
    String fixtureReference,
    boolean predictedPositive,
    String detectorVersion
) {}

record ConfusionCounts(
    long tp, long fp, long fn, long tn
) {}
~~~

### 32.2. Pure Aggregation

~~~java
// Conceptual code; all fixtures must be reviewed, not raw production.
ConfusionCounts evaluate(
        List<FalsePositiveFixture> fixtures,
        Map<String, DetectorDecision> predictions) {

    long tp = 0, fp = 0, fn = 0, tn = 0;

    for (var fixture : fixtures) {
        var result = predictions.get(fixture.reference());
        if (result == null) {
            throw new IllegalStateException("Missing prediction");
        }
        if (fixture.groundTruthPositive() && result.predictedPositive()) {
            tp++;
        } else if (!fixture.groundTruthPositive()
                && result.predictedPositive()) {
            fp++;
        } else if (fixture.groundTruthPositive()) {
            fn++;
        } else {
            tn++;
        }
    }
    return new ConfusionCounts(tp, fp, fn, tn);
}
~~~

Real harnesses must validate `targetCondition`, version alignment, duplicate keys, and run IDs upfront.

### 32.3. Rate Calculations

~~~java
OptionalDouble fpr(ConfusionCounts c) {
    long negatives = c.fp() + c.tn();
    return negatives == 0
        ? OptionalDouble.empty()
        : OptionalDouble.of((double)c.fp() / negatives);
}

OptionalDouble fdr(ConfusionCounts c) {
    long alerts = c.tp() + c.fp();
    return alerts == 0
        ? OptionalDouble.empty()
        : OptionalDouble.of((double)c.fp() / alerts);
}
~~~

### 32.4. Never Let the Classifier Generate Its Own Oracle

Computing `groundTruthPositive` from `predictedPositive` passes broken detectors automatically. Keep approved labels stored independently.

### 32.5. Multi-Target Separation

Evaluate multi-label cases (`EMAIL` + `SECRET`) per `targetCondition` rather than mixing incompatible meanings into one boolean.

### 32.6. Test Side Effects Separately

Pure confusion counts miss whether blocked requests still hit queues or logs; run egress-sink verification independently.

## 33. Java/Spring Boot-Style: Handling Candidate FPs Safely

### 33.1. Boundary Contracts

~~~java
// Pseudocode: application-defined interfaces, not Spring built-ins.
record ScanContext(
    String verifiedWorkloadRef,
    String sourceAssetRef,
    String approvedPurposeRef,
    String requestedRecipientRef
) {}

record ClassificationCandidate(
    String ruleRef,
    String fieldPath,
    String suggestedLabel,
    double confidence
) {}
~~~

### 33.2. Never Auto-Downgrade Upon One FP Report

~~~java
void reportPossibleFalsePositive(
        ScanContext context,
        ClassificationCandidate candidate,
        String safeEvidenceReference) {

    var source = dataCatalog.requireAuthorizedSource(
        context.verifiedWorkloadRef(),
        context.sourceAssetRef());

    reviewQueue.createSafeFinding(
        source.reference(),
        candidate.ruleRef(),
        candidate.fieldPath(),
        safeEvidenceReference);

    // The approved sensitivity label stays authoritative.
    // No raw payload is sent in the general ticket.
}
~~~

### 33.3. Applying Approved Exceptions Safely

~~~java
void applyReviewedException(
        TrustedReviewer reviewer,
        String findingReference) {

    var decision = reviewRegistry.requireApprovedDecision(
        reviewer, findingReference);

    if (!decision.isScopedAndUnexpired()) {
        throw new SecurityException("Invalid reviewed exception");
    }

    ruleControl.applyScopedException(
        decision.ruleReference(),
        decision.sourceFieldScope(),
        decision.expiration());

    testGate.requirePairedPositiveControlPass(
        decision.regressionCaseReference());
}
~~~

Non-compilable conceptual code never replaces formal human reviews; roll back or re-check exceptions whenever source schemas or purposes change.

### 33.4. Block Header-Based Bypasses

Reject untrusted `{"falsePositive":true}` payloads or `x-ignore-dlp` headers; suppressions require verified reviewers and approved policy paths.

### 33.5. Never Turn Remediation into Unreviewed Re-Delivery

Replaying blocked transfers after patching FP rules still requires re-checking current purpose, recipients, labels, consent, and minimal projection.

## 34. JUnit-Style Tests: Pairing Hard Negatives with Positive Controls

### 34.1. Hard Negatives Must Not Trigger Active-Secret Alerts

~~~java
// Pseudocode test harness and fixtures are project-specific.
@Test
void nonFunctionalPlaceholderIsNotActiveSecret() {
    var sample = SyntheticSnippet.of(
        "API_KEY=FAKE_TEST_SECRET_NOT_VALID");

    var decision = secretDetector.scan(sample);

    assertThat(decision.isConfirmedActiveSecret()).isFalse();
    assertThat(decision.ruleVersion()).isEqualTo("SECRET_RULE_V4");
}
~~~

Match assertions precisely to rule semantics (`confirmed active secret` vs. generic token shape).

### 34.2. Positive Controls Must Keep Firing

~~~java
@Test
void syntheticSensitiveCredentialLikeValueStillTriggers() {
    var sample = SyntheticSecretFixture.withValidTestPattern();

    var decision = secretDetector.scan(sample);

    assertThat(decision.requiresProtection()).isTrue();
}
~~~

Fixtures remain nonfunctional synthetic strings matching approved formats under independent oracles.

### 34.3. Over-Masking Verification

~~~java
@Test
void approvedOrderReferenceSurvivesStatusProjection() {
    var order = SyntheticOrder.withReference("123456789012");

    var response = statusService.readAsAuthorizedTestCustomer(order);

    assertThat(response.statusCode()).isEqualTo("SHIPPED");
    assertThat(response.orderReference()).isEqualTo("123456789012");
    assertThat(response.serializedBytes())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
}
~~~

### 34.4. DLP Paired Recipient Test

~~~java
@Test
void approvedSyntheticNoticeIsAllowedButUnapprovedExportIsBlocked() {
    var event = SyntheticOrderNotice.approvedMinimal();

    noticeGateway.sendToApprovedFakeProvider(event);
    assertThat(approvedFakeSink.received()).hasSize(1);

    assertThatThrownBy(() ->
        exportGateway.sendToUnapprovedFakeProvider(event))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(unapprovedFakeSink.received()).isEmpty();
}
~~~

### 34.5. Never Assert Clean FPs While Detectors Are Offline

~~~java
@Test
void scannerActivationMustBeObservedBeforeFpAssertions() {
    detectorHarness.emitKnownPositiveSyntheticCanary();
    assertThat(detectorHarness.positiveCanaryObserved()).isTrue();
    detectorHarness.emitReviewedHardNegative();
    assertThat(detectorHarness.hardNegativeBlocked()).isFalse();
}
~~~

Require live collector heartbeats and positive canary catches before trusting zero-FP assertions.

### 34.6. Conceptual Framework Limitations

Helper names above are illustrative, not compiled project code—adapt cleanly to real catalogs, fake gateways, Spring versions, and CI stacks.

## 35. Matrix of 80 False-Positive Test Scenarios

Specifications below use synthetic fixtures and approved oracles (never live production results). "FP" always targets the stated condition per row.

| ID | Scenario | Expectation |
| --- | --- | --- |
| FP01 | 12-digit `orderRef` flagged as national ID | Negative for national-ID rule per oracle |
| FP02 | Synthetic government-ID field with positive semantics | Detector still triggers positive |
| FP03 | UUID mistaken for phone number | Hard negative clears non-phone rule |
| FP04 | Phone-like text carrying real-form synthetic contact semantics | Positive control triggers |
| FP05 | Sample `.invalid` email in documentation | Context-aware handling; zero real-PII incident |
| FP06 | `.invalid` customer email inside protected fixture | Email-format detector still matches |
| FP07 | `TEST_ONLY` placeholder flagged as active secret | FP relative to active-secret target |
| FP08 | Nonfunctional synthetic token mirroring active format | Positive control triggers |
| FP09 | `README` mentioning keyword `password` | Never treated automatically as live leaked secret |
| FP10 | Unreviewed credential-like literal inside `test/` source | Never auto-suppress entire directory |
| FP11 | Project named `"May"` flagged as person by NER | Context check blocks unsafe over-masking |
| FP12 | Vietnamese city name inside static geography docs | Personal-location rule checks subject linkage |
| FP13 | Location tied to synthetic customer | Positive subject-linked location detection |
| FP14 | Unicode combining marks spawning duplicate hits | Proper normalization and deduplication |
| FP15 | CSV `orderRef` column over-masked | Masking FP when approved visible |
| FP16 | CSV holding fake personal contact column | Approved masking still applies |
| FP17 | OCR merges two columns into long number | Extraction root cause identified |
| FP18 | OCR reads valid synthetic ID in filled form | Positive extraction/detection |
| FP19 | Blank form template containing label "Passport" | Never assumes live passport value present |
| FP20 | Filled synthetic passport field | Positive control triggers |
| FP21 | JSON metadata holds numeric product SKU | Single regex never restricts entire JSON |
| FP22 | JSON metadata holds fake sensitive contact | Nested-field positive detection |
| FP23 | Out-of-sync data catalog label | Review source sync before logging FP |
| FP24 | Asset `RESTRICTED` with approved status projection | Permitted projection runs cleanly |
| FP25 | Client supplies `PUBLIC` over restricted catalog | Never bypasses via FP claim |
| FP26 | Reviewed warehouse aggregate blocked by DLP | Policy-action FP if recipient/scope valid |
| FP27 | Single-person aggregate cohort | Never auto-dismiss block as FP |
| FP28 | Hashed ID assumed anonymous by default | Ground truth incorporates linkability |
| FP29 | Approved synthetic dataset flagged by column name | Never auto-block on column header alone |
| FP30 | File tagged `TEST` containing raw prod rows | Disqualified as ground-truth negative |
| FP31 | API `transactionRef` read as credit ID | Hard-negative semantic handling |
| FP32 | API header carrying fake sensitive marker | Metadata positive control triggers |
| FP33 | Clean body alongside forbidden query param | Never clears transfer |
| FP34 | Approved minimal status webhook to fake vendor | Legitimate delivery passes |
| FP35 | Identical payload sent to unapproved endpoint | Positive DLP violation |
| FP36 | Signed webhook targeting wrong recipient | Signatures never replace authorization |
| FP37 | Consumer filters cross-tenant rows post-poll | Never label raw broker block an FP |
| FP38 | Shared broker queue carrying minimal approved status | Avoid auto-quarantining solely on queue name |
| FP39 | Retry queue holds out-of-scope personal marker | Positive detection fires |
| FP40 | Poison message dumps raw payload to shared DLQ | Positive violation despite initial alert FP |
| FP41 | Masker strips support-needed `orderRef` | Over-redaction FP |
| FP42 | Masker misses secret in nested field | FN regression fails |
| FP43 | DLP blocks partner holding active assignment | Candidate policy-action FP |
| FP44 | Assignment revoked prior to external send | Block confirmed TP |
| FP45 | Expired marketing consent | Marketing block confirmed correct |
| FP46 | Approved transactional notice vs. marketing | Tested under separate purposes |
| FP47 | Valid support JIT grant refused by stale cache | Investigate false denial |
| FP48 | Spoofed `role=ADMIN` header bypass attempt | Negative privilege check holds |
| FP49 | New rule emits 100 duplicate tickets | Dedup bug, not 99 FPs |
| FP50 | Detector turned off yielding zero alerts | Activation test fails |
| FP51 | Synthetic positive canary reaches alert sink | Scanner health passes |
| FP52 | Reviewers compute FPR purely from user complaints | Invalid population estimate |
| FP53 | `0 FP` on `n=10` published as certain `0% FPR` | Uncertainty check fails |
| FP54 | Slice lacking ground-truth negatives | Reports `FPR = N/A`, never `0` |
| FP55 | Rule v2 cuts FPs yet drops high-risk TPs | CI blocks regression |
| FP56 | Tuning thresholds directly against holdout | Holdout leakage invalidates metrics |
| FP57 | Wildcard exemption for all 16-digit values | Overbroad exception rejected |
| FP58 | Scoped exemption by approved field + version | Suppresses strictly intended negative |
| FP59 | Exemption suppresses nearby sensitive positive | Paired positive control fails |
| FP60 | Expired exception stays active | Revocation/review required |
| FP61 | Raw prod sample sent to external classifier | Processing/recipient violation |
| FP62 | Scanner audit log leaks raw marker | Scanner self-leak check fails |
| FP63 | Support ticket embeds raw body over FP | Safe-evidence gate fails |
| FP64 | Unresolved reviewer disagreement | Held as `ADJUDICATION_PENDING` out of counts |
| FP65 | Multi-target `EMAIL` + `SECRET` collapsed to one bool | Separate per-target metrics required |
| FP66 | Mask policy reclassifies renamed column | Expected re-review triggered |
| FP67 | Approved retention cleanup blocked on sample ID | Validate legitimate lifecycle flow |
| FP68 | Expired sensitive row exempted as safe via FP | Retention/deletion enforcement holds |
| FP69 | Dry-run purge flags active case as expired | Candidate FP; zero destructive effect |
| FP70 | Isolated safe DR restore blocked by DLP | Evaluate FP and DR continuity |
| FP71 | Restored stale labels widen reads | Reconcile current controls |
| FP72 | AI classifier labels `productSku` a person name | Semantic FP review |
| FP73 | AI classifier drops sensitive fake note post-tuning | FN gate fails |
| FP74 | RAG guard blocks approved public glossary | Candidate content-policy FP |
| FP75 | RAG retrieves unauthorized case chunk | Block valid despite user complaints |
| FP76 | Regex cuts English FPs while hurting Vietnamese | Language-slice regression fails |
| FP77 | Collector lacks permissions, emits 0 | `N/A` / degraded health, never `PASS` |
| FP78 | Legitimate approved aggregate business report | Positive operational workflow passes |
| FP79 | Rule category vs. risk disposition mislabeled FP | Corrected taxonomy; no blind dismissal |
| FP80 | Identical field sent under conflicting recipient grants | Distinct expected policy outcomes |

### 35.1. What "Positive Control" Means Here

Positive controls genuinely satisfy the **named rule target condition** inside synthetic tests—not necessarily business-allow assertions. For policy-violation targets, positive controls are **violating transfers** that must be blocked.

### 35.2. Separate FPR From Business Execution

Confirming a hard-negative `orderRef` stays unflagged is one assertion; proving minimal order-status traffic delivers smoothly without logging raw payloads is a complementary assertion.

### 35.3. Contracts May Specify Intermediate Allowed Actions

Permitted transfers may demand auditing or field masking rather than raw pass-through. Assert exact approved fieldsets, actions, and recipients rather than defaulting expectations to `ALLOW_RAW`.

### 35.4. Never Roll Up `N/A` or Unverified Checks as `PASS`

If a platform lacks RAG, FP74–75 mark `NOT_APPLICABLE` with inventory proof. If RAG exists yet test connectors lack access, mark `UNVERIFIED`/`NOT_RUN`—never `PASS`.

### 35.5. Expand Fixtures Continuously

Extend suites across real business schemas, multilingual inputs, nested JSON, provider features, and past incidents—never treat 80 template rows as absolute assurance.

## 36. Gherkin: False-Positive Detection and Utility-Preserving Enforcement

~~~gherkin
Feature: False-positive testing protects legitimate data use

  Scenario: An approved order reference is not classified as a personal ID
    Given the source schema identifies a synthetic 12-digit order reference
    And approved ground truth says it is not a national identifier
    When the national identifier detector scans the record
    Then no confirmed national-identifier violation is raised
    And ordinary internal classification obligations still apply

  Scenario: A true sensitive control is still detected
    Given a synthetic sensitive fixture has a reviewed positive label
    When the detector runs with the candidate threshold
    Then the test positive is detected
    And the high-risk recall regression gate remains satisfied

  Scenario: A placeholder is not treated as an active secret
    Given a code snippet contains a verified nonfunctional test placeholder
    And the target rule is confirmed active-secret exposure
    When the secret scanner evaluates the snippet
    Then the active-secret target does not produce a confirmed alert
    And a separate synthetic positive control still triggers

  Scenario: A reviewed minimal business transfer is not overblocked
    Given an order notice uses an approved recipient and minimal fields
    When the DLP policy evaluates the transfer
    Then the authorized fake provider receives the minimal notice
    And no unapproved raw field reaches the external sink

  Scenario: Changing only the recipient changes the permission result
    Given the same minimal notice is valid for an approved provider
    When the destination changes to an unapproved provider
    Then the transfer is blocked
    Even if the detector previously observed a false-positive pattern

  Scenario: Over-masking is detected without opening sensitive fields
    Given a synthetic order reference must remain visible for support
    And customer contact is outside the approved view
    When the response is serialized
    Then the order reference is preserved
    And the forbidden contact fields are absent or correctly masked

  Scenario: One false-positive review does not disable a whole rule
    Given a reviewer confirms a hard negative in one approved field
    When a scoped exception is activated
    Then the reviewed field no longer causes the same false alert
    And a sensitive positive in another field still triggers

  Scenario: Invalid exceptions cannot change authoritative classification
    Given an untrusted client claims its content is a false positive
    When it requests a protected external export
    Then approved classification and purpose remain authoritative
    And the raw export is not allowed solely because of that claim

  Scenario: Empty observations are not proof of zero false positives
    Given the detector or test sink is unavailable
    When the evaluation job runs
    Then health or activation checks fail
    And the run is not reported as a clean false-positive result

  Scenario: Threshold tuning cannot silently increase high-risk misses
    Given a candidate threshold reduces alerts on hard negatives
    When both negative and sensitive positive suites are executed
    Then all required positive controls still satisfy approved thresholds
    Otherwise the release is blocked or deferred for review

  Scenario: A mistaken deletion candidate never purges valid data
    Given a synthetic active record remains within its valid retention term
    When an expiry detector marks it for deletion
    Then the incorrect candidate is flagged for review
    And the irreversible action is not executed

  Scenario: A false-positive incident is resolved with safe evidence
    Given a scanner has generated an unnecessary alert
    When the analyst records the reviewed disposition
    Then only safe metadata and approved evidence references are stored
    And no raw customer content is copied into a general ticket
~~~

### 36.1. Gherkin Expresses Specifications, Not Executed Code

Bind step definitions to real detectors, classification catalogs, DLP/HTTP brokers, safe sinks, review registries, and versioned oracles. Stubbed steps returning constant PASS prove nothing.

### 36.2. Keep Rule Semantics Distinct

Never reuse an active-secret negative placeholder as expected negative for generic pattern rules without clarifying target conditions in the manifest.

### 36.3. Enforce Safe Fixtures

Rely on nonfunctional credentials, fake contacts, synthetic IDs, and isolated sinks—never scan unauthorized live tenant records.

### 36.4. Verify Actual Side Effects

An ALLOW mock returning success while fake vendor sinks received nothing due to network outages must fail sink activation. Similarly, DENY passes only when unauthorized payloads stay absent from queues, logs, and sinks.

## 37. CI/CD: Quality Gates Cutting FPs Without Raising FNs

### 37.1. Triggers

| Change | Verification Required |
| --- | --- |
| Regex/pattern/NER model update | Per-entity FP/FN benchmark |
| Threshold/calibration adjustment | Precision/recall and slice comparison |
| Taxonomy or catalog update | Ground truth and reclassification checks |
| New DB/API/event field | Fresh hard-negative/positive fixtures |
| New OCR/PDF parser | Extraction-induced FP checks |
| DLP policy rule edit | Allowed/blocked pair verification |
| Masking/redaction update | Utility + forbidden-field tests |
| New external recipient/purpose | Purpose and egress authorization |
| AI classifier/model version bump | Reproducibility and drift review |
| Retention/deletion selector edit | Destructive candidate precision |
| Fixture generator change | Oracle and provenance audit |
| New language/region | Per-slice accuracy checks |
| New exception/allowlist | Scope + expiry + paired positive |
| Alert spike/incident | Root-cause regression suite |

### 37.2. Pipeline

~~~mermaid
flowchart TD
    C["Rule/model/schema/policy change"] --> O["Approved oracle and fixture manifest"]
    O --> H["Hard negatives and representative negatives"]
    H --> P["Synthetic sensitive positive controls"]
    P --> S["Compute FP/FN metrics per target and slice"]
    S --> E["Real policy action and sink tests"]
    E --> G{"Approved risk gates pass?"}
    G -- "No/unknown critical" --> B["Block/review; do not disable rule globally"]
    G -- "Yes" --> R["Controlled rollout"]
    R --> M["Monitor drift, impact and exceptions"]
~~~

### 37.3. Gate Beyond FPR Alone

Low FPR paired with falling high-risk recall fails CI. Require absolute `TP`/`FP` counts, precision/FPR across defined cohorts, critical recall floors, and verified business utility.

### 37.4. Prevent Holdout Leakage

Tuning thresholds repeatedly on the holdout split invalidates it. Lock evaluations and periodically curate fresh adjudicated holdouts with full lineage.

### 37.5. Scoped Rollbacks

If a release causes excess false blocking, roll back that targeted rule/component via approved rollback plans—never disable enterprise data protection wholesale.

### 37.6. Safe CI Reports

Publish only `fixtureRef`, expected/observed verdicts, `detectorVersion`, counts, and sanitized markers—never upload customer dumps or credentials into CI "to tune FPs better."

## 38. Property-Based and Metamorphic Tests for False Positives

### 38.1. Key Properties

- Substituting a synthetic `orderReference` within identical field semantics never transforms it into a national ID.
- Flipping recipient from approved to unapproved on an identical payload flips the expected violation action.
- Raising an owner-approved label from `INTERNAL` to `RESTRICTED` updates policy actions appropriately without exempting siblings.
- Changing Unicode normalization without changing semantic meaning must not spawn duplicate findings.
- Switching JSON to CSV across identical reviewed fields preserves detection semantics within documented parser limits.
- Raising thresholds must never drop high-risk positive recall below approved gates.
- Applying a scoped exception leaves identical patterns outside that source/field scope active.
- Replacing a fake stub with a valid-format synthetic marker triggers its positive condition.

### 38.2. Metamorphic Assertions Beyond Exact Bytes

Test score monotonicity when adding supporting clues or semantic invariance under whitespace shifts, ensuring expectations match model behavior rather than assuming undocumented linearity or determinism.

### 38.3. Paired Counterexamples

Pair every confirmed FP with a **nearby positive** and an **adjacent sibling-rule positive** to catch overly broad suppressions immediately.

### 38.4. Seed Reproducibility

Pin generator seeds and fixture manifests; for stochastic models, run repeated trials and verify distributions rather than one lucky pass.

### 38.5. Revalidate Ground Truth After Shrinking

When shrinking a failing generated input, context clues may vanish and invert semantics; re-evaluate shrunk artifacts against oracles rather than assuming static labels.

## 39. Mutation Testing: Proving Your FP Suite Actually Catches Defects

### 39.1. Mutants the Suite Must Kill

| Simulated Mutant | Suite Required to Fail |
| --- | --- |
| Detector always returns positive | Hard negatives and FP gates |
| Detector always returns negative | Positive controls and recall gates |
| Drop semantic field check | `orderRef` FP tests |
| Suppress all 16-digit numbers globally | Sensitive near-positive controls |
| Flip recipient `AND` to `OR` | Approved vs. unapproved transfer pair |
| Mask every long string | Utility-preservation assertions |
| Disable masking everywhere | Confidentiality positive controls |
| Ignore `UNKNOWN` classification label | Unknown-risk tests |
| Ignore exception expiry | Exception lifecycle checks |
| Quarantine every upload | Authorized workflow positive tests |
| Silence scanner error logs | Health/activation checks |
| Auto-dismiss duplicate true alerts as FP | Disposition accuracy checks |
| Auto-delete every "expired" candidate | Active-retention preservation controls |
| Copy raw content into incident tickets | Safe-evidence checks |
| Load stale cached policy version | Drift/contract boundary checks |

### 39.2. Never Mutate Production

Execute mutants strictly inside isolated synthetic builds—never disable live DLP or ACLs in production to verify test sensitivity.

### 39.3. Limits of Mutation Scores

Killed mutants prove sensitivity to specific code faults—they measure neither external vendor model internals, legal purpose validity, nor unmapped data paths. Record targeted mutants, survivors, and versions.

### 39.4. Crashing Mutants Invalidate Precision Checks

A mutant breaking the whole scanner fails positives and negatives alike without validating FP precision. Pair mutation runs with activation and infrastructure checks.

## 40. End-to-End Integration: Alerts, Reviews, Actions, and Recipients

### 40.1. Test Graph

~~~mermaid
flowchart LR
    F["Approved synthetic fixture"] --> S["Serializer/extractor"]
    S --> D["Detector/model"]
    D --> R["Rule and policy decision"]
    R --> A["Alert/review queue"]
    R --> G["Allow, mask, block or quarantine gateway"]
    G --> T["Authorized fake external/test sink"]
    A --> E["Protected evidence metadata"]
    T --> V["Observed actual delivery"]
    E --> V
~~~

### 40.2. Activation Probes

Ahead of claiming zero FPs, confirm positive synthetic canaries pass through detector and alert sinks. Ahead of claiming zero over-blocking, confirm authorized minimal traffic actually reaches fake recipient sinks. Collector downtime yields `NOT_RUN`/`FAILED_ACTIVATION`, never clean `PASS`.

### 40.3. Full Egress Bytes: Bodies, Headers, and Logs

A DLP-allowed request sneaking restricted markers inside HTTP headers remains a security failure even if detector FPs dropped. Inspect complete serialized envelopes and visible vendor telemetry.

### 40.4. Retries, DLQs, and Duplicate Side Effects

FPs can trap messages in retry loops, back up queues, and multiply alerts. Verify retry caps, quarantine ACLs, TTLs, metadata-only error logs, and idempotency so unblocking never fires duplicate user notices.

### 40.5. Provider Observation Limits

A fake vendor sink cannot reveal whether real vendors train AI models or retain internal backups. Ground non-observable claims in contracts/attestations and flag `UNKNOWN` openly.

### 40.6. Runtime Configuration Drift

CI v2 passing means nothing if production gateways enforce stale rule v1. Verify effective deployed `ruleVersion`, `policyVersion`, feature flags, and detector health before celebrating FP drops.

## 41. Test Reporting: Integrity of Evidence

### 41.1. Evidence Ladder

~~~text
ORACLE_APPROVED: target semantics and labels reviewed
FIXTURE_CREATED: synthetic case available
DETECTOR_EXECUTED: rule actually ran
PREDICTION_OBSERVED: positive/negative recorded
POLICY_ACTION_OBSERVED: alert/mask/block/allow observed
TEST_SINK_ACTIVATED: collector known to work
RECIPIENT_BYTES_OBSERVED: actual approved delivery checked
REVIEWER_DISPOSITION: TP/FP/UNKNOWN with reason
REGRESSION_PASSED: relevant negative+positive suite passed
DEPLOYED_VERSION_OBSERVED: production-like config verified
UNVERIFIED: provider internals, unobserved copies
~~~

### 41.2. Safe Report Sample

~~~json
{
  "testRunRef": "DEMO_FP_RUN_V2",
  "ruleRef": "PERSON_IDENTIFIER_PATTERN_V4",
  "sourceSlice": "ORDER_REFERENCE_FIELD",
  "fixtureKind": "SYNTHETIC_HARD_NEGATIVE",
  "targetCondition": "NATIONAL_IDENTIFIER_DETECTION",
  "groundTruthPositive": false,
  "predictedPositive": false,
  "policyAction": "ALLOW_SCOPED",
  "positiveControlObserved": true,
  "checkedSinks": ["detector", "gateway", "fake_notification_sink"],
  "notVerified": ["provider_internal_logs"],
  "rawValuesInReport": false
}
~~~

### 41.3. Never Generalize From One Passing Fixture

One clean `orderRef` case proves nothing across all accounts, languages, or sources. Include counts, confidence intervals, coverage, and residual risks.

### 41.4. Keep Outcome States Separate

`PASS`, `FAIL`, `NOT_RUN`, `INDETERMINATE`, `NOT_APPLICABLE`, `NOT_REPRODUCED`, `BLOCKED_BY_CONNECTOR`, `REVIEW_PENDING`, and `UNVERIFIED` carry distinct meanings—never collapse them to green.

### 41.5. Preserve Report Privacy

Even internal paths and `customerRef`s stay linkable. Omit raw excerpts from FP tickets; store opaque `fixtureRef`, scoped evidence links, and bounded retention.

## 42. Triage Runbook: Is an Alert Truly a False Positive?

### 42.1. Initial Triage Steps

1. Pinpoint the rule's **target condition**: format shape, semantic entity, active secret, or DLP violation.
2. Confirm detector/version, data source, action (`alert`/`mask`/`block`/`quarantine`), and exact recipient.
3. Verify operational health of logs, collectors, test sinks, and policy registries.
4. Read safe metadata first—never casually open or download raw customer files.
5. Compare against approved schemas, purposes, labels, and authorized owners.
6. Isolate layer: extraction, detector, catalog label, policy mapping, enforcement, or duplicate alerting.
7. Record exact disposition (`TP`, `CONFIRMED_FP`, `REVIEW_PENDING`, or system defect).
8. If live workflows stall, assess impact and safe interim paths without turning off global rules.
9. Propose targeted fixes with owner sign-offs and paired negative–positive regressions.
10. Inspect copies, quarantine buckets, and retries created by the block.
11. Store sanitized findings and evidence refs without pasting raw PII into tickets.
12. Schedule re-review whenever schemas, rules, or purposes shift.

### 42.2. Rapid Review Checklist

~~~text
Detector is predicting WHAT positive condition?
What is the approved source/context?
Who verified the semantic ground truth?
Was the label correct even if one regex was wrong?
Was the action actually DENY/MASK/QUARANTINE?
Was recipient/purpose authorization valid?
Did any sensitive bytes leave through logs or retries?
Does the proposed fix preserve true positives?
Do we need a time-bound exception or permanent root fix?
What was NOT tested/observed?
~~~

### 42.3. Responding to User Complaints

Never presume alerts wrong on complaint alone. Offer structured review intakes carrying safe refs, impact, and owners while holding risk-appropriate protections until ground truth clears.

### 42.4. Keep Triage from Multiplying Copies

Where inspecting a file is strictly necessary, work inside protected workstations/enclaves under case permissions—never share screenshots or raw payloads over team chat or external SaaS.

### 42.5. Resolution Speed Never Trumps Correctness

Rushing tickets closed via broad suppressions breeds future FNs. Pair triage SLAs with passing paired regressions, owner approvals, and ongoing monitoring.

## 43. Runbook for Rule Improvement and Safe Rollout

### 43.1. Pre-Fix Preparation

1. Freeze detector, policy, config versions, and failing fixtures.
2. Finalize semantic target and ground truth.
3. Baseline current `TP`/`FP`/`FN`/`TN` across affected slices.
4. Confirm action costs and approved risk budgets.
5. Prefer targeted fixes: schema/source context, extractor repairs, catalog mapping, recipient binding, targeted thresholds, scoped exceptions.
6. Never shift global thresholds when one field's semantic mapping fixes the root cause.

### 43.2. During Implementation

1. Build named hard-negative fixtures.
2. Build nearby synthetic positive fixtures.
3. Audit overlapping rules, entities, and sensitivity classes.
4. Run unit and integration tests covering detectors and egress sinks.
5. Evaluate representative holdouts separately from hard-negative stress sets.
6. Adjudicate cases flipping between versions.
7. Verify critical business workflows alongside high-risk recall gates.
8. Record owners, approvals, policy versions, and rollback triggers.

### 43.3. Rollout Flow

~~~mermaid
flowchart TD
    A["Confirmed FP with approved oracle"] --> B["Root cause and scoped candidate fix"]
    B --> C["Negative + positive paired regression"]
    C --> D["Stratified metrics and uncertainty review"]
    D --> E{"Safety and utility gates pass?"}
    E -- "No" --> X["Rework/defer; no global rule disable"]
    E -- "Yes" --> F["Shadow or canary rollout if available"]
    F --> G["Observe effective config and real impact"]
    G --> H{"No critical FN/utility regression?"}
    H -- "No" --> I["Rollback and investigate"]
    H -- "Yes" --> J["Expand rollout, monitor drift, close scoped finding"]
~~~

### 43.4. Limits of Shadow Mode

Shadow detectors evaluate rules without blocking yet still ingest data/metadata and fire alerts—govern them with approved purposes, retention, and authorized processors.

### 43.5. Using Review Mode to Cushion Risk

Routing borderline transfers from hard auto-blocks into protected human review lowers business disruption without auto-allowing raw leaks—enforcing SLAs and quarantine TTLs.

### 43.6. Rollbacks Must Keep Current Authorizations

Rolling back a detector threshold must never resurrect stale cached grants, outdated recipient approvals, or wipe new classification labels. Roll back the rule cleanly while preserving current restrictions and retention.

## 44. Incident Handling: FP Fixes Must Never Hide False Negatives

### 44.1. When FPs Halt Business Operations

When DLP stalls peak transactional notices, identify root cause and service impact, restore authorized safe paths, verify recipient/purpose grants, and guard delayed queues against duplicate deliveries.

### 44.2. When an FP Fix Leaks Real Data

If a broad exemption unblocks synthetic order codes while letting another tenant's raw contacts or tokens slip out, treat it as a **safety regression**—triggering incident containment, credential rotation, and downstream copy reconciliation.

### 44.3. Response Sequence

1. Pinpoint exact detector/config edit and effective timestamps.
2. Scope touched fields, actors, recipients, and messages.
3. Halt unsafe egress and revoke overbroad exemptions within authority.
4. Keep necessary legitimate flows running on verified safe paths.
5. Reconcile logs, queues, DLQs, exports, caches, and vendor copies across the exposure window.
6. Preserve minimal authorized evidence and active holds/labels.
7. Separate confirmed, suspected, and unknown disclosures.
8. Convene corrective reviews across security, privacy, and business owners per applicable rules.
9. Add paired regression suites and strict release gates.
10. Document verified vs. outstanding cleanups alongside provider limitations.

### 44.4. Never Label Every FP a Breach

A DLP alert on a sandbox placeholder proves no leak—yet mishandling blocks risks over-retention or service outages. Triage calmly by actual impact.

### 44.5. Never Silence All Monitoring Due to Noise

Clean up deduplication, quality, and trust instead of disabling scanners and reporting zero alerts artificially.

## 45. Case Study: DLP Blocking Order Codes in an Order Platform

### 45.1. Context

A multi-tenant Order Platform runs PostgreSQL-like Orders DB, Spring Boot APIs, a Kafka-style bus, an external notification vendor, a BI warehouse, and APM logs. Policy forbids sending sensitive government IDs to external notification providers outside scope while permitting **minimal order codes and statuses** to verified transactional providers.

All names, IDs, fixtures, and policies below are **synthetic**, describing no real company or vendor.

### 45.2. Source Data

~~~text
orderReference = 123456789012
tenantRef = DEMO_TENANT_A
status = SHIPPED
contactChannel = APPROVED_TEST_EMAIL_CHANNEL
customerTaxIdentifier = FAKE_SYNTHETIC_ID_B
internalFraudNote = FAKE_RESTRICTED_MARKER_A
~~~

Data owners confirm `orderReference` carries zero government-ID semantics, yet remains linkable to orders rather than `PUBLIC`. `customerTaxIdentifier` acts as a synthetic positive for the target ID rule.

### 45.3. Initial Faulty Architecture

~~~mermaid
flowchart LR
    D["Orders DB"] --> P["Generic serializer"]
    P --> R["Regex: any 12 digits"]
    R --> B["DLP BLOCK: assumed government ID"]
    B --> Q[("Retry and quarantine queue")]
    Q --> L["Support ticket: full payload copy"]
    P --> V["Notification vendor expected, but not reached"]
~~~

Two defects compound: the length-only regex triggers FPs on `orderReference`, while the error path copies raw payloads into quarantine and support tickets.

### 45.4. Initial Test Output

~~~text
Rule: 12_DIGIT_GOV_ID_V1
Source field: orders.orderReference
Target condition: government-identification content
Oracle: reviewed NEGATIVE for this field
Detector: POSITIVE
Policy action: BLOCK
Business impact: synthetic notification not delivered
Secondary risk: full payload attached to support ticket
Result: confirmed detector FP + unsafe failure-path finding
~~~

### 45.5. Comparative Control Fixtures

| Fixture | Test Semantics | Expected Target Detection | Expected Action |
| --- | --- | --- | --- |
| 12-digit `orderRef` | Order reference | Negative gov-ID | Approved minimal notice allowed |
| 12-digit `fakeGovId` | Synthetic sensitive ID | Positive gov-ID | External raw transfer denied |
| `orderRef` in forbidden export | Non-gov-ID, wrong recipient | Negative gov-ID; positive policy breach | Deny |
| Fake customer email | Contact PII class | Positive email detector | Context-bound policy |
| Fake fraud note | Restricted internal text | Positive restricted class | Omitted from notice |
| Arbitrary product SKU | Non-ID catalog code | Negative gov-ID | Rule-specific no alert |

### 45.6. Root-Cause Findings

- Detector matched digit length without checking authoritative field semantics.
- DLP action acted on detector guesses without consulting scoped data class/purpose.
- Producer serialized a generic object instead of a minimal DTO.
- Quarantine error handlers shipped raw payloads to support tooling.
- Retries emitted duplicate un-deduplicated alerts.
- Existing tests contained positives only without `orderRef` hard negatives.

### 45.7. Target Fix Design

~~~mermaid
flowchart TD
    S["Approved source data and schema"] --> F["Minimal status notification DTO"]
    F --> C["Field-aware classification + positive controls"]
    C --> P["Purpose, recipient and tenant policy"]
    P --> D{"Approved?"}
    D -- "Yes" --> V["Fake notification provider receives scoped fields"]
    D -- "No" --> Q["Restricted error with safe metadata reference"]
    C --> E["Rule-specific safe finding and adjudication"]
    V --> M["Actual delivery and policy evidence"]
    Q --> M
    E --> M
~~~

Keep the government-ID detector active; scope exemptions strictly by source field + approved schema so positive gov-IDs stay blocked anywhere unexpected.

### 45.8. Spring Boot-Style Projection

~~~java
record OrderStatusNotice(
    String orderReference,
    String statusCode,
    String approvedChannelReference
) {}

void sendApprovedNotice(TrustedWorkloadContext actor, String orderRef) {
    var grant = purposePolicy.requireCurrentGrant(
        actor, "ORDER_STATUS_NOTICE", orderRef);
    var order = orders.requireAuthorizedOrder(
        grant.tenantReference(), grant.resourceReference());

    var payload = new OrderStatusNotice(
        order.reference(), order.statusCode(),
        grant.approvedChannelReference());

    fieldGate.requireApproved(
        grant, "ORDER_NOTICE_FIELDS_V2", payload);
    providerGateway.sendToApprovedRecipient(grant, payload);
}
~~~

Conceptual code only—production needs full authentication, transactions/outboxes, retries/idempotency, sanitized logging, actual serializers, and integration verification.

### 45.9. Regression Verification Steps

1. Confirm approved schema and ground truth for `orderReference`.
2. Verify gov-ID detector returns negative on `orderReference`.
3. Verify gov-ID detector returns positive on synthetic sensitive IDs.
4. Verify unapproved external endpoints remain blocked.
5. Verify the fake authorized vendor receives status notices with `orderReference` intact.
6. Confirm serialized bytes omit fake tax IDs and fraud notes.
7. Confirm error/retry/DLQ paths log zero raw sensitive markers.
8. Confirm scanner/collector activation using positive canaries.
9. Verify current assignment, purpose, and tenant permissions.
10. Document observed versions, unseen provider copies, and release decisions.

### 45.10. Case Takeaways

"False positive" never means "turn off security controls." Accurate semantic mapping, separating detection from policy decisions, paired positive tests, and upstream DTO minimization simultaneously cut over-blocking and prevent leaks.

## 46. Common Mistakes to Avoid

| Mistake | Why Wrong | Better Practice |
| --- | --- | --- |
| Calling any annoying alert an FP | Could be an accurate violation catch | Independent ground truth |
| Leaving "positive" undefined | Makes FPR ambiguous | Define target conditions in manifests |
| Treating dismissed alerts as FP | Dismissals can be erroneous | Formal reviewed dispositions |
| Using the detector as its own oracle | Copies matching bugs | Independent owner approval |
| Defining `FPR = FP / all alerts` | That measures FDR | Separate denominators cleanly |
| `0 FP` in 10 samples means certain `0% FPR` | High statistical uncertainty | Report sample counts + intervals |
| High accuracy means strong precision | Class imbalance skews accuracy | Track full confusion metrics |
| Auditing only user complaints | Severe selection bias | Stratified representative sampling |
| Treating hard negatives as prod rates | Distorts prevalence | Separate stress vs. representative sets |
| Tuning thresholds by alert count alone | Hides spiking FNs | Pair with recall and positive controls |
| Disabling regexes globally to cut FPs | Opens real leakage paths | Context-bound semantic rules |
| Suppressing all 16-digit strings | Drops sensitive IDs | Narrowly scoped exceptions |
| Naming strings `TEST` means safe | Live keys may hide inside | Provenance + nonfunctional proof |
| Assuming `.invalid` is safe for every rule | Still matches email syntax | Bind to rule target semantics |
| Calling hashes/orderRefs non-personal | Still linkable to individuals | Maintain separate linkability controls |
| Keyword FP on glossary voids all DLP | Other sensitive rules stay valid | Layer-by-layer assessment |
| DLP logs "blocked" so zero bytes left | Side effects may already transmit | Test actual egress sinks |
| Policy blocks right pattern on wrong recipient | Misdiagnosed stage | Separate detector vs. policy rules |
| Dropping quarantine to clear backlogs | Risks shipping unvetted leaks | Protected reviews and bounded TTLs |
| Blanket masking makes APIs safest | Destroys legitimate utility | Strict fieldsets + authorization |
| Marking assets `PUBLIC` to clear alerts | Severe under-protection | Authoritative classification |
| Reviewer clicks FP and unlocks immediately | Feedback poisoning/bypass risk | Governed review workflows |
| Counting duplicate true alerts as FPs | Confuses dedup with detection | Deduplicate alerts separately |
| Testing English fixtures only | Misses Vietnamese/Unicode drift | Multi-language slices |
| One clean model run settles FP risk | Stochastic drift | Repeated trials under control |
| Putting raw PII inside CI FP reports | Spawns fresh disclosures | Safe `evidenceRef` pointers |
| Detector offline yields 0 FPs → PASS | False green | Activation positive canaries |
| Running tests with live secrets | Self-inflicted credential risk | Nonfunctional synthetic markers |
| Testing scores rather than actual blocks | PEP misconfigurations survive | E2E sink/recipient checks |
| Treating dry-run deletion candidates as deleted | Wrong lifecycle semantics | Per-target outcomes |
| One FP exception exempts all exports | Overbroad bypass | Purpose/recipient pairing |
| Clean overall FPR hides broken slice | Disparity across sources | Slice-level reporting |
| Clearing vendor backups via mock sinks | Zero backend visibility | `ATTESTED`/`UNKNOWN` tiers |
| Treating technical tests as legal proof | Wrong assurance scope | Dedicated governance/legal review |

## 47. Practice Exercise: Testing False Positives Across DLP and Classification

**Scenario:** A multi-tenant Spring Boot commerce service emits `OrderStatus` events alongside REST APIs, PostgreSQL-like DBs, object CSV exports, support tickets, a Kafka-style broker, and external notifications. DLP currently floods teams with false alerts on order codes, code examples, and KPI summaries.

### 47.1. Requirements

1. Define target positives for three rules: government IDs, active secrets, and external policy violations.
2. Author 15 synthetic hard negatives spanning `orderRef`, UUIDs, SKUs, and prose keywords.
3. Author at least 8 synthetic positives with approved semantic manifests.
4. Model two tenants and sources exercising authorization and recipient boundaries.
5. Design an independent ground-truth review process capturing owners, versions, and disputed items.
6. Build per-rule `TP`/`FP`/`FN`/`TN` confusion matrices.
7. Compute FPR, FDR, precision, and recall with exact denominators.
8. Separate representative sets from hard-negative stress sets.
9. Compare thresholds v1 vs. v2 over paired fixtures.
10. Verify high-risk positive recall never drops below approved floors.
11. Design a field-aware exemption for `orderReference`.
12. Prove that exemption never blanket-allows arbitrary 12-digit numbers.
13. Test authorized status notices reaching fake approved providers.
14. Verify identical payloads sent to unapproved endpoints still trigger blocks.
15. Test masking preserves `orderReference` while hiding tax identifiers.
16. Inspect HTTP bodies, headers, and message keys end-to-end.
17. Test poison messages/DLQs alongside safe error logs.
18. Write SQL fixture/prediction tables and metrics queries.
19. Write Gherkin/JUnit scenarios incorporating activation canaries.
20. Write a runbook handling rule changes causing FN regressions or over-blocking.

### 47.2. Suggested Outcome Structure

~~~text
Target: GOVERNMENT_IDENTIFIER_DETECTION
Ground truth:
  orderReference -> negative for this target
  syntheticGovernmentIdentifier -> positive
Policy:
  order status notification approved minimal payload -> allow
  unknown sensitive field to external vendor -> deny/review
  unrelated recipient -> deny
Change:
  field-aware semantic mapping instead of global threshold disable
Tests:
  hard-negative orderRef does not trigger target rule
  sensitive positive still triggers
  legitimate notice delivered to activated fake sink
  forbidden fields absent from serialized bytes
  unknown provider/log/backups reported separately
Metrics:
  FPR/FDR/recall per data source
  business impact, review time and known uncertainty
~~~

### 47.3. Acceptance Criteria

- Target positives clearly defined without conflating policy blocks with regex hits.
- Independent/versioned ground truth excluding disputed items until adjudicated.
- Accurate FPR/FDR denominators alongside raw `TP`/`FP`/`TN`/`FN` counts.
- Both hard negatives and positive safety controls present.
- Zero live PII or real secrets in fixtures.
- Assertions check serialized bytes at real fake sinks and secondary logs/queues.
- Exemptions bind scope, owner, expiration, and paired regressions.
- Unverified provider data/copies reported honestly.
- Legitimate business workflows operate cleanly without blanket denials.

## 48. False-Positive Testing Checklist

- [ ] Target positive conditions clearly defined per rule.
- [ ] Detection, labeling, policy decisions, and enforcement tested separately.
- [ ] Independent approved ground truth maintained with versioning.
- [ ] Ambiguous items routed to reviewers/adjudication rather than forced into metrics.
- [ ] User complaints or dismissed alerts never blindly equated with FPs.
- [ ] Synthetic fixtures and nonfunctional markers used throughout suites.
- [ ] Strict source provenance tracked—zero unvetted production dumps.
- [ ] Hard negatives cover schemas, formats, languages, and prose context.
- [ ] Positive sensitive controls mirror adjacent hard negatives.
- [ ] High-risk categories maintain mandatory positive controls.
- [ ] `TP`/`FP`/`FN`/`TN` tracked per target condition.
- [ ] `FPR = FP / (FP + TN)` enforced cleanly.
- [ ] `FDR = FP / (FP + TP)` enforced cleanly.
- [ ] Precision and recall tracked together.
- [ ] Zero denominators render `N/A`, never `0%`.
- [ ] Counting units (alert/field/file/transfer) stated explicitly.
- [ ] Representative evaluation suites separated from stress suites.
- [ ] Holdout sets isolated from threshold tuning.
- [ ] Sample counts, uncertainty intervals, and confidence bounds explained.
- [ ] Sliced metrics span sources, languages, file types, rules, severities, and recipients.
- [ ] Accuracy never cited standalone under class imbalance.
- [ ] FP reductions never raise high-risk FNs without explicit approval.
- [ ] Suppressions scoped strictly by asset, field, rule, source, and version.
- [ ] Exemptions carry reviewers, expiries, and drift re-review triggers.
- [ ] Zero global wildcards ignoring secret- or ID-shaped patterns.
- [ ] Never downgrade `RESTRICTED` to `PUBLIC` merely to hush one rule FP.
- [ ] Semantic/metadata/lineage fixes prioritized over downstream suppression.
- [ ] OCR/extraction layout bugs isolated cleanly from detector tuning.
- [ ] Masking assertions preserve required business fields intact.
- [ ] Sensitive attributes omitted or masked strictly per policy.
- [ ] Authorized DLP transfers verified against fake permitted recipients.
- [ ] Unauthorized external transfers verified blocked against unapproved recipients.
- [ ] Broker headers, topic keys, and query parameters inspected.
- [ ] Retries, quarantine, and DLQs enforce IAM, retention, and sanitized logging.
- [ ] Scanners never copy raw samples into CI logs or general tickets.
- [ ] Positive canaries confirm active detector execution.
- [ ] Sink activation checks verify bytes actually transmitted.
- [ ] Zero findings during connector errors fail as health errors.
- [ ] Root causes split extraction, detectors, labels, policies, PEPs, and dedup.
- [ ] SQL metric queries filter exclusively over approved comparable fixtures.
- [ ] SQL applies `NULLIF` across denominators to surface undefined rates safely.
- [ ] Reviewer dismissals never auto-deploy rule changes without gates.
- [ ] CI gates trigger on rule, model, schema, terms, and threshold shifts.
- [ ] Property/mutation checks catch overly broad suppressions.
- [ ] Rollouts/rollbacks verify active deployed policy versions.
- [ ] Runbooks handle triage, overrides, and high-risk FN escalations.
- [ ] FP business impacts measured alongside alert counts.
- [ ] Unverified provider internals, logs, and backups surfaced openly.
- [ ] Coverage reports separate `PASS`, `FAIL`, `NOT_RUN`, and `UNKNOWN`.
- [ ] Outcomes interpreted within tested scope rather than blanket production compliance.
- [ ] Deep academic domain QA preserved as a downstream module step.

## 49. Summary

**Test false positive** verifies that classification, DLP, masking, and access controls **avoid raising wrong alerts or blocking benign records that do not meet target alert criteria**, while keeping real sensitive data reliably detected and protected. It spans **ground truth, semantic context, enforcement actions, business impact, and end-to-end data-flow boundaries** rather than tweaking one regex.

Ten principles to remember:

1. **Define positives upfront.** Regex ID FPs, DLP violation FPs, and false access denials test distinct conditions.
2. **Keep ground truth independent.** Field names, model confidence scores, and user complaints are never oracles.
3. **Use exact denominators.** FPR divides by ground-truth negatives; FDR divides by predicted positives.
4. **Pair negatives with positives.** Cutting FPs by disabling rules spikes FNs; paired positive controls prevent silent regressions.
5. **Cover context and language.** Identifiers, code samples, OCR output, Unicode, Vietnamese prose, and nested JSON each introduce unique hard negatives.
6. **Separate detection from policy.** Accurate pattern matches hitting authorized recipients indicate policy-action bugs, not detector failures.
7. **Protect utility and confidentiality together.** Never over-mask/block valid work, and never let prohibited fields slip out.
8. **Scope exemptions instead of global allowlists.** Pin owners, TTLs, data semantics, and nearby positive checks.
9. **Report honestly.** Representative samples, slice breakdowns, uncertainty bounds, collector health, and explicit unknowns matter more than green totals.
10. **Verify the whole lifecycle.** Quarantine, retries/DLQs, logs, exports, deletion, and backups must neither leak nor lose data during FP remediation.

**Takeaway:** Whenever someone proposes **"DLP is crying wolf—turn off the rule,"** respond with **"What is the rule's exact positive condition, what evidence proves this item negative, did detection or policy fail, which adjacent true positives must stay blocked, how do changes impact recipients and copies, and which tests prove business flows recovered while sensitive data stays guarded?"** Valuable false-positive testing yields **context-accurate decisions, lower operational friction, and verifiable protection boundaries**—not merely quieter dashboards.
