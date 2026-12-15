# False positives in automated data classification: detection, measurement, and reducing false alarms

**False positives (false alarms)** in automated data classification occur when a system **flags an object as having sensitive traits or violating policy when in reality the object does not belong to the target class being detected**. For instance, a Data Loss Prevention (DLP) tool spots a payment-card-like digit sequence in a training manual using dummy data and concludes the file holds real cardholder data; or an engine labels an approved public report `RESTRICTED` by mistaking product codes for national ID numbers.

This lesson belongs to the **Automated Classification** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The goal is not merely making detectors "alert less," but **reducing false alarms without increasing the risk of missing real sensitive data**, across inventory, labeling, collection/sharing limitation, masking, logging, retention, deletion, and lifecycle copy governance.

> **Expected outcomes:** Learners distinguish false positives from false negatives; compute precision, recall, and false-positive rate; explain the impact of base rates; construct ground-truth evaluation sets; tune thresholds, rules, and review workflows; and test changes without turning alert reduction into weakened data protection.

## 1. What truly constitutes a false positive?

Suppose a classifier scans `product-demo.pdf` and assigns `FINANCIAL_CARD_DATA` because digit groups resemble a card number. A reviewer confirms these are **dummy codes in a training example** with no real cardholder data. If the classifier's target is detecting **real payment card data**, this is a false positive.

However, **target object and class** must be clearly defined before concluding:

- If a rule only asks "does text contain a *pattern-matching string*?", the match may be syntactically accurate.
- If policy asks "does the document hold *restricted payment data*?", the match may be a classification false positive.
- If a file holds both dummy codes and a real account number on another page, concluding "sensitive document" remains valid even if one specific match was wrong.
- If a published document still contains personal data, `PUBLISHED` status does not prove a low label is appropriate.

**False positives are always relative to the target label and defined ground truth.** Without reliable ground truth, calling an alert "wrong" is only preliminary.

### Different levels of detection

| Measurement level | Object evaluated | Example |
| --- | --- | --- |
| **Match/span-level** | A single detected string or region. | Is this digit string truly an account number? |
| **Field-level** | A field or column in a dataset. | Does column `reference_code` hold sensitive financial data? |
| **Record-level** | A specific row, document, or event. | Does this support ticket contain personal financial info? |
| **Asset-level** | A file, table, bucket, or document set. | Does this workbook contain any sensitive sheet? |
| **Policy-action level** | Whether the enforced action is right. | Should exporting this doc to a partner be blocked? |

A single file with hundreds of account-like numbers may fire hundreds of match-level alerts yet represent **one file needing review**. Measurement granularity must stay consistent when reporting KPIs and picking thresholds.

## 2. How do false positives differ from false negatives?

The two errors point in opposite directions:

- **False positive (FP):** System flags "restricted data present" when none of the defined target class exists.
- **False negative (FN):** System fails to flag "restricted data present" when it actually exists.

Example at a contract upload portal:

| Scenario | Reality | Classifier prediction | Outcome |
| --- | --- | --- | --- |
| File containing protected personal info | Positive | Positive | **True positive (TP)** |
| Synthetic sample lacking target sensitive class | Negative | Positive | **False positive (FP)** |
| Scanned file with real ID number missed by OCR | Positive | Negative | **False negative (FN)** |
| Guide file lacking target sensitive data | Negative | Negative | **True negative (TN)** |

**Cutting false positives by always predicting "safe" drives false negatives sharply upward.** That lowers review tickets yet fails data protection objectives.

Conversely, labeling every file `RESTRICTED` may cut misses in some cases while blocking sharing, slowing workflows, and driving users to bypass controls. The aim is **overall control effectiveness**, not optimizing one metric in isolation.

## 3. Confusion matrix and key metrics

For a specific sensitive class, a binary **positive/negative** model forms this matrix:

| | Actually positive | Actually negative |
| --- | ---: | ---: |
| **Predicted positive** | TP — true detection | FP — false alarm |
| **Predicted negative** | FN — missed | TN — true pass |

Key formulas:

```text
Precision = TP / (TP + FP)
Recall = TP / (TP + FN)
False Positive Rate (FPR) = FP / (FP + TN)
False Discovery Rate (FDR) = FP / (TP + FP) = 1 - Precision
Specificity = TN / (TN + FP) = 1 - FPR
F1 = 2 * Precision * Recall / (Precision + Recall)
```

- **Precision:** among objects the system flagged, what percentage truly belong to the sensitive class?
- **Recall:** among truly sensitive objects, what share did the system detect?
- **FPR:** among truly negative objects, what percentage were falsely flagged?
- **FDR:** among positive alerts, what fraction are false alarms? This closely tracks **wasted review workload**.
- **Specificity:** among negative objects, the share accurately passed.
- **F1:** harmonic summary of precision and recall; helpful in some evaluations yet **no substitute for business risk cost**.

**Denominator warning:** FPR is not `FP / total alerts`; that expression is FDR. When reporting "10% false positive rate," state the denominator and evaluation granularity explicitly.

If a denominator is zero, never silently substitute 100% or 0%; report **undefined in current measurement set** and gather appropriate evaluations.

## 4. Numerical example: why a 5% FPR can still flood queues with false alarms

Suppose a system scans **10,000 documents**, of which **200 truly contain target-class data** and **9,800 do not**.

Verification outcomes:

| Actual classification | System alerts | System does not alert | Total |
| --- | ---: | ---: | ---: |
| **Contains target sensitive data** | TP = 180 | FN = 20 | 200 |
| **No target sensitive data** | FP = 490 | TN = 9,310 | 9,800 |
| **Total** | 670 | 9,330 | 10,000 |

Calculations:

```text
Precision = 180 / (180 + 490) = 26.87%
Recall = 180 / (180 + 20) = 90%
FPR = 490 / (490 + 9,310) = 5%
FDR = 490 / (180 + 490) = 73.13%
```

Out of **670 alerts**, **490 are false alarms**. Because real sensitive data occurs in only **2% of documents**, even a relatively small FPR generates a huge FP count across the massive negative population. This reflects the **base rate (actual prevalence of the target class)**.

If a review team looks only at `Recall = 90%` or `FPR = 5%` without checking precision and absolute alert counts, they underestimate operational burden. Meanwhile, **20 FNs** are missed documents that could cause severe harm.

### Same classifier, different environment

An engine may perform well in a KYC document store where many files genuinely contain ID docs, yet show poor precision scanning training materials or source code full of dummy data.

**Never transfer performance metrics from one dataset to another** if base rates, languages, formats, file types, and purposes differ.

## 5. Common sources of false positives in automated classification

| Source of false alarms | Example | Root cause |
| --- | --- | --- |
| **Overbroad regex** | Order code matches account-number pattern. | Checks syntax alone, ignores context. |
| **Dummy/test data** | Fixture has dummy numbers or `example.org` emails. | Detector fails to distinguish illustrative data from real data. |
| **Polysemous terms** | "Account" in technical docs interpreted as bank account. | Lacks domain and contextual cues. |
| **OCR misreads** | Letters/symbols in images turn into ID-like digits. | Recognition errors, low scan quality. |
| **Duplicate copies** | One file scanned across origin, preview, index, and backup. | One source event counted as multiple alerts. |
| **Merging non-sensitive data** | Version numbers and dates concatenated into an ID. | Unsuitable tokenization/normalization. |
| **Stale source rules** | Every file in a legacy folder treated as "payment processing." | Data maps and policies lag behind architecture. |
| **Publication context errors** | Public price sheet marked `CONFIDENTIAL` just for currency amounts. | Financial category conflated with classification level. |
| **Outdated reference lists** | Legacy dictionary flags internal codes as PII. | Dictionary, mapping, and model drift. |
| **Ignoring field distinctions** | `phone_example` treated like `customer_phone`. | Fails to leverage schema, provenance, and owner. |

**Special caution:** Never create a rule to "skip every file containing *test*" because attackers or users may intentionally name files that way to evade DLP. Context used to lower false alarms must rely on trusted provenance, policies, and evidence.

## 6. Pattern-matching strings vs. accurate business classification

DLP scanners typically use **signal detection**, such as strings resembling card numbers, emails, account numbers, or identifiers. Signals are not final decisions.

Evaluate across multiple layers:

1. **Pattern:** does the string resemble a financial identifier?
2. **Validation:** does it satisfy format, length, checksum, or relevant ID-number rules?
3. **Context:** does it sit beside keywords like "card number", "customer", "payment", or inside "dummy example"?
4. **Source metadata:** does it originate from a real transaction DB, contract, test file, or governed training doc?
5. **Record evidence:** does the file carry consistent supporting signals, related financial details, and source IDs?
6. **Policy and purpose:** is the protected target class "real PAN," "person-linked financial data," or any card-shaped string?

**Checksums/validation cut syntactic false positives, yet do not prove strings are real.** Dummy strings can pass checksums; real IDs distorted by OCR can fail checksums and cause FNs. Calibrate against datasets and threat models rather than a single rule.

### Example: layered detection instead of regex alone

```text
Candidate signal:
  looks_like_payment_card_number = true

Additional evidence:
  format_validation = passed
  source_class = approved_synthetic_fixture
  context = "Example input only"
  associated_real_customer = not_observed

Decision:
  do not automatically claim "real cardholder data"
  keep candidate metadata for review if policy requires
  apply document handling rules based on verified context
```

`approved_synthetic_fixture` must come from an authorized, verified process—**never trust arbitrary assertions from filenames or uploaders**.

## 7. False positives across enforcement tiers and their impact

Classification systems may use labels to **alert only**, **require approval**, **auto-block**, or **quarantine data**. The same FP carries vastly different consequences.

| Automated action | Consequence on FP | Impact-mitigation controls |
| --- | --- | --- |
| Log observation alert | Noise in dashboards, logs, tickets. | Deduplicate, prioritize by confidence, group by asset/owner. |
| Assign higher label | Data owner must intervene; sharing rights shrink. | Label `PENDING_REVIEW`, review SLAs, least-privilege defaults. |
| Block upload | Customers or staff cannot finish legitimate workflows. | Clear notices, appeal/review rights, controlled alternate channels. |
| Block export | Valid reports or records fail to reach partners. | SLA-backed review and audited exception policies. |
| Quarantine file | Search/indexes or workflows lose visibility of docs. | Time-bound quarantine, priority routing, backlog tracking. |
| Trigger deletion / long-term quarantine | Loss of availability, broken lifecycles, or loss of required records. | Prohibit irreversible deletion solely from unverified signals. |

**False-positive costs go beyond ticket handling time.** They can delay deliveries, payments, hiring, legal filings, or services for legitimate users. Good operational policy balances **confidentiality, integrity, and availability**, without citing disruption risk as an excuse to skip protecting real data.

## 8. Separating detection labels from approved policy labels

A common design writes `classification = RESTRICTED` directly whenever any signal fires. Users then cannot tell whether a label came from **automated rules**, **models**, **data owners**, or **reviewers**.

Separate:

| Metadata field | Example | Role |
| --- | --- | --- |
| `detected_category` | `FINANCIAL_PAYMENT_SIGNAL` | Signal type observed by classifier. |
| `confidence` | `0.76` | Score or confidence; calibrate before reading as probability. |
| `classification_candidate` | `RESTRICTED` | Engine-proposed label. |
| `effective_classification` | `CONFIDENTIAL` | Label currently enforced by policy. |
| `review_state` | `PENDING` / `APPROVED` / `OVERRIDDEN` | Processing status. |
| `decision_reason` | `EXAMPLE_DATA_CONFIRMED` | Standardized code, free of sensitive payloads. |
| `rule_model_version` | `pii-rules-v7` | Traceability and post-upgrade comparisons. |
| `source_record_version` | `28` | Prevents applying stale results to updated content. |
| `reviewer_ref` | `review-58` | Reference to authorized decision. |

**Never allow classifiers to autonomously downgrade approved labels** simply because a fresh scan spots no signals; downgrades must examine provenance, content edits, prior rationales, and approval authority.

## 9. Choosing thresholds and policies by consequence

A model may emit `score ∈ [0,1]`; rule engines can similarly aggregate confidence across signals. Thresholds convert "candidates" into actions.

**Illustrative** examples, not standard thresholds:

| Score/condition | Suggested decision | Notes |
| --- | --- | --- |
| Weak signal, unclear data | Log at suitable level; sample-audit. | Never auto-publish solely due to low score. |
| Moderate signal, high blocking impact | Route to priority review; keep default protection. | Requires clear owner and SLA. |
| Strong signal, high-consequence category | Apply interim protective controls or block per approved policy. | Maintain escalation path for misclassifications. |
| Conflicting signals or unscannable file | `UNCLASSIFIED_PENDING` or risk-based quarantine. | "Not detected" does not mean "safe." |
| Downgrade / public export decision | Review target content and publication evidence. | Never rely solely on score. |

Lower thresholds generally **raise recall and raise false positives**; raising thresholds generally **raises precision while risking higher FN**. Exact curves depend on models, data, and thresholding; never promise every metric improves by shifting a threshold.

### Expected cost of both error types

A simple evaluation view:

```text
Expected error cost =
    FP_count * average_FP_cost
  + FN_count * average_FN_cost
  + review_cost
  + other_operational_risks
```

This is a decision framework, not a complete formula for data safety. A single FN involving access secrets or ID documents can trigger non-linear harm; legal mandates may also enforce **minimum protection floors** that cannot be traded off merely because expected aggregate cost looks smaller.

## 10. Building reliable ground truth to measure FPs

To know what counts as a false alarm, you need **verified datasets (ground truth)** aligned with target labels, policy versions, and usage contexts.

### 10.1. Define criteria before labeling samples

For example, target: "detect documents containing **payment account data linkable to real individuals or transactions**, requiring policy handling." That differs from "find every string shaped like an account number."

Write reviewer guidelines for:

- Documents using clearly marked dummy data.
- Properly redacted documents leaving only reference codes.
- Multi-page documents with one page holding real info.
- Scanned PDFs with ambiguous OCR or mismatched text layers.
- Records with sensitive data permitted for sharing within a bounded scope.
- Multilingual content, diacritics, abbreviations, or non-standard layouts.

Ground-truth labels must judge **content and target class**, while lawful sharing rights remain a **separate policy decision**. Never equate "permitted to process" with "contains no sensitive data."

### 10.2. Sampling properly to measure

Never take 50 user-complained alerts and extrapolate system-wide FPR. Sample **both positives and negatives** across:

- Data sources: production DBs, PDF/Office docs, tickets, logs, events, warehouses.
- Languages and formats: Vietnamese, English, scanned images, extracted text, encrypted files.
- Data groups: financial, identifiers, contact, contract records.
- Confidence/scores and detection timestamps.
- Impact of false blocks vs. misses.
- Tenants/units/vendors within authorized boundaries.

**Stratified sampling** inspects rare/critical groups, yet estimating global metrics requires proper weights or calculations matching real distributions. A deliberately balanced positive/negative set ignores production base rates; precision measured there will look artificially high.

### 10.3. Controlled review and disagreement resolution

- Reviewers have competence and proper permissions; never send sensitive data to staff lacking need-to-know.
- Enforce **decision rules**, such as two independent reviewers on hard samples and adjudication on conflicts.
- Record standardized reasons, guideline versions, and approval trails; avoid copying full real contents into evaluation sheets.
- When grounds are insufficient, use **`UNKNOWN` / `NEEDS_ADJUDICATION`** rather than forcing negative to lower FP counts.
- Set expirations and permissions on evaluation samples. Prefer synthetic data when faithfully mirroring system behavior; if real data is required, follow approved workflows.

Ground truth can go stale when taxonomies or purposes shift. Old review decisions should not stand forever for new models and new data.

## 11. Ways to reduce false positives while preserving recall

### 11.1. Contextualize rules

Instead of a single whole-file regex, combine:

- **Exact field types:** `payment_ref` differs from `bank_account_number`; leverage schemas whenever available.
- **Suitable validators:** length, checksums, category-specific structural checks.
- **Context windows:** surrounding words, column headers, document types, and match locations.
- **Trusted provenance:** data catalogs/approved sandboxes differ from self-asserted filenames.
- **Multi-signal correlation:** data appearing within supporting structures, not isolated stray strings.
- **Processing granularity:** a document needs one review rather than hundreds of alerts per repeated number.

More complex rules are not automatically better: run **regression tests on true positives**, especially rare and hard-to-detect cases.

### 11.2. Multi-layer classification

Use a pipeline structured like:

```mermaid
flowchart TD
    A["Input data / file / record"] --> B["Identify source type and schema"]
    B --> C["Scanner detects candidate signals"]
    C --> D["Validation + context + source metadata"]
    D --> E["Compute candidate label, score, minimal evidence"]
    E --> F{"Eligible for automated handling?"}
    F -- "No" --> G["Human review by permissions and impact"]
    F -- "Yes" --> H["Approved policy decision"]
    G --> H
    H --> I["Effective label and protective measures"]
    I --> J["Verified feedback / metrics"]
    J --> K["Tuning + regression tests"]
    K --> C
```

**Separate detectors from the policy engine.** Detectors return evidence/scores; policy decides blocking, allowing, quarantining, or requiring review based on sensitivity, action, and impact.

### 11.3. Deduplication does not alter the classifier

If a single document fires duplicate alerts across origin, thumbnail/OCR, email attachment, and backup, deduplication cuts **ticket volume** without altering per-scanned-object TP/FP metrics.

This requires `asset_id`, lineage, version, suitable content fingerprints, and correlation rules. Never use uncontrolled hashing or merging that collapses distinct sensitive records into one event and hides misses.

### 11.4. Strictly bounded allowlists/exceptions

Repositories or synthetic corpora **formally approved** by the organization may hold exceptions. Exceptions must:

- Have **narrow scope**: specific asset, field, tenant, source, and purpose.
- Carry an approver, rationale, ID, and expiry/review date.
- Never allow users to bypass controls by self-tagging "demo."
- Be re-tested when schemas or environments change.
- Never suppress detection of **newly introduced** sensitive data in the same source.

**Avoid allowlisting entire directories or admin accounts** merely due to past false positives.

## 12. Scores, confidence, and calibration

A classifier may emit `score = 0.85`, yet this must not be read automatically as "85% chance the doc is sensitive." Many scores are uncalibrated **ranking scores**.

**Calibration** evaluates whether predictions around a given probability match observed empirical positive frequencies under an appropriate distribution. For instance, with a well-calibrated model, samples scored near 0.8 show roughly 80% positives on representative checks—not that every individual item scored 0.8 is 80% certain.

When picking thresholds:

1. Build a representative validation set with independent ground truth.
2. Plot/compare **precision–recall** and alert volumes across thresholds; inspect FPR at key operating points.
3. Enforce recall or FN constraints for high-consequence categories.
4. Pick thresholds weighing costs, review capacity, and policy mandates; thresholds may vary by source/category.
5. Verify on a holdout set, ensuring duplicates/copies do not leak from train to test.
6. Monitor post-deployment as base rates and data evolve.

**Never tune on the test set and then present it as an independent evaluation.** Repeatedly tweaking rules against the same set breeds false optimism.

## 13. Human-in-the-loop: reviewing false positives properly

Manual review is part of the protection workflow, not an arbitrary "unblock" button.

### Inputs reviewers should see

- Asset ID and declared purpose.
- Verified provenance, data category, and impact level.
- **Appropriately bounded/masked** match locations or snippets.
- Candidate label, score, rule/model version, and blocked action type.
- Prior decisions, clearly showing recency and validity scope.

Reviewers need not download entire sensitive files if a snippet/field suffices to verify. When originals are required, grant task-scoped permissions and audit per policy.

### Review outcomes go beyond "ignore"

| Decision | Meaning | Next step |
| --- | --- | --- |
| `TRUE_POSITIVE` | Contains protected target-class data. | Keep/apply appropriate controls; confirm label and scope. |
| `FALSE_POSITIVE` | Does not belong to target class under active guidelines. | Adjust label/alert within approved scope; log reason code. |
| `PARTIALLY_CORRECT` | Specific match wrong yet document remains sensitive for another reason. | Review at record/asset level; never downgrade due to one bad match. |
| `NEEDS_MORE_EVIDENCE` | Inconclusive. | Maintain appropriate protection and route to competent authority. |
| `POLICY_EXCEPTION` | Real sensitive data with approved processing/sharing conditions. | Keep accurate content label; apply purpose- and time-bound exception. |

**False positives differ from policy exceptions.** A document genuinely holding PII shared lawfully with a processor must not be mislabeled FP; it is a case where controls allow action within defined bounds.

### Preventing override abuse

- Separate who can adjudicate from who can unblock.
- Require reason/version/record ID and minimal review evidence.
- Bound exception durations and scopes.
- Audit bulk changes and downgrade decisions.
- Invalidate prior exceptions when record content changes.
- Provide an appeal channel for false blocks to discourage policy evasion.

## 14. Integration with record-level labels and ABAC

Many systems separate:

1. **Detection result:** `possible_personal_data`.
2. **Candidate label:** `CONFIDENTIAL`.
3. **Effective label:** label enforced by review/policy.
4. **Authorization decision:** can the caller read, edit, download, or share the record?
5. **Data projection:** which fields actually need to be returned?

Example of a record awaiting review:

```json
{
  "record_id": "doc_0a91",
  "tenant_id": "tenant_north",
  "detector": {
    "category": "FINANCIAL_PAYMENT_SIGNAL",
    "score": 0.81,
    "rule_version": "finance-v7",
    "source_record_version": 14
  },
  "classification_candidate": "RESTRICTED",
  "effective_classification": "CONFIDENTIAL",
  "review_state": "PENDING",
  "handling_flags": ["EXPORT_REVIEW_REQUIRED"]
}
```

During review, **effective permissions** must honor appropriate interim protections; e.g., `EXPORT_REVIEW_REQUIRED` can block exports without overwriting the whole data-owner-approved label.

**Never let client payloads set `review_state=FALSE_POSITIVE` or `effective_classification=PUBLIC`.** Label updates must go through authorized services checking record version, tenant, and reviewer identity.

## 15. Pseudocode for safe false-positive handling

Reference design:

```text
function classifyAndDecide(recordId, actor, requestedAction):
    record = loadRecordWithVerifiedTenant(recordId, actor)
    contentVersion = record.version
    currentPolicy = loadApprovedLabelPolicy()

    signals = detectCandidateSignals(record.content, currentPolicy.detectors)
    evidence = buildMinimalEvidence(signals, record.schema, record.origin)
    candidate = scoreAndClassify(evidence)

    if record.version != contentVersion:
        return RETRY_WITH_CURRENT_VERSION

    saveCandidateAtomically(record.id, contentVersion, candidate, evidence.references)

    decision = evaluatePolicy(
        actor=actor,
        action=requestedAction,
        tenant=record.tenant,
        effectiveLabel=record.effectiveLabel,
        candidate=candidate,
        reviewState=record.reviewState,
        businessPurpose=actor.verifiedPurpose
    )

    if decision.requiresReview:
        enqueueReview(record.id, contentVersion, candidate.ruleVersion)
        return RESTRICT_OR_PENDING_ACCORDING_TO_APPROVED_POLICY

    return enforceApprovedDecision(decision)
```

This pseudocode does not imply "low score opens access." Guard against race conditions when **content changes between detection and policy enforcement**; asynchronous systems need version/transaction checks or equivalents so stale results never apply to new content.

### Policy config template, not an off-the-shelf DLP config

```yaml
policy_id: data-classification-fp-handling
target_category: FINANCIAL_PAYMENT_SIGNAL
policy_version: 7
decision_unit: document
default_for_unclassified: RESTRICT_AND_REVIEW
candidate_detection:
  methods:
    - schema_context
    - format_validation
    - contextual_pattern
review:
  require_approval_for_downgrade: true
  capture_reason_code: true
  limit_evidence_to_references: true
  invalidate_on_record_change: true
exception:
  scope: asset_and_purpose
  require_owner: true
  require_expiry: true
metrics:
  - precision
  - recall
  - false_positive_rate
  - alert_volume
  - review_backlog
```

No fixed threshold appears in the template because thresholds must derive from real data and protection requirements.

## 16. False positives in PDFs, Office files, and unstructured data

Unstructured documents often contain **multiple content layers**, triggering false alarms or misses differently from structured tables.

| Format | Cause of FP | Additional checks |
| --- | --- | --- |
| Text-layer PDF | Footer/template text merges into account-like code. | Page position, match span, context, visible content. |
| Scanned PDF + OCR | OCR misreads letters as ID-like digits. | Original image, OCR confidence, layout, recognizable imagery. |
| DOCX | Comments/Track Changes hold dummy codes from reviews. | Verify target class and sharing scope; comments can hold real secrets too. |
| XLSX | Formulas, sample data, or cached values mistaken for live transactions. | Hidden sheets, named ranges, data sources, field types, test suites. |
| PPTX | Speaker notes/templates contain example IDs. | Notes, hidden slides, embedded objects, metadata. |
| Search index | Text extracted across multiple versions fires repeated alerts. | Lineage, version, index permissions. |

**Never discard findings merely because they came from "metadata" or "comments."** Those areas can hold real personal data or secrets; when files leave the org, hidden content remains extractable.

Evaluate **FP and FN** together: OCR mistakes can fabricate account-like numbers (FP) yet also break real numbers so patterns fail to match (FN).

## 17. False positives in pipelines and data copies

A record flowing through **source DB → CDC → queue → warehouse → export → backup** can be scanned repeatedly. If the source is verified non-sensitive for the target class, why do downstream alerts fire?

Common causes:

- Classification metadata failed to propagate or taxonomies differ.
- A warehouse join creates a new signal (either FP or **genuinely sensitive by combination**).
- Indexes store OCR text differing from the original.
- Event replays regenerate alerts under new IDs.
- Stale copies were never updated after source cleanup.
- Newer scanner versions parse formats differently from older ones.
- Data owner confirmed FP at the source without **linking outcomes** to derived copies.

```mermaid
flowchart LR
    S[("Source + label + version")] --> C["CDC/Event"]
    C --> Q[("Queue / DLQ")]
    Q --> W[("Warehouse")]
    S --> I[("Search/OCR index")]
    S --> B[("Backup")]
    W --> X["Controlled export"]
    S --> R["Review result + evidence"]
    R --> P["Policy registry"]
    P --> C
    P --> I
    P --> W
```

**Never propagate "FP" as an eternal exemption from inspection.** An FP decision must bind to **target class, record version, policy version, source evidence, and validity scope/expiry**. Once data changes, new detections can become true positives.

Use correlation IDs, lineage, and content versions to suppress duplicate tickets, while still scanning and enforcing policies at destinations if new content or risks emerge.

## 18. Impact on minimization, retention, and deletion

### 18.1. Cutting false positives does not mean collecting more data

A common pitfall is demanding **full customer profiles, ID photos, or request bodies** so classifiers know "whether this is real." While that may improve classification on some samples, it unnecessarily expands sensitive data collection and copies.

Before adding fields, ask:

- Can **trusted source metadata** replace raw payloads?
- Can **existing fields** or reduced data suffice?
- Can data owners confirm via **asset/field references**?
- Can reviews inspect **minimal spans** in permissioned stores?
- Can synthetic datasets and vetted samples handle tuning?
- Are purpose, processing zone, permissions, and retention settled for evaluation data?

### 18.2. Retention for review evidence

Proof verifying an FP may need retention to audit rules/models, yet never justifies keeping **entire sensitive files indefinitely**. Store:

```json
{
  "classification_event_id": "cls_048",
  "asset_ref": "doc_8c20",
  "target_category": "FINANCIAL_PAYMENT_SIGNAL",
  "verdict": "FALSE_POSITIVE",
  "reason_code": "APPROVED_SYNTHETIC_EXAMPLE",
  "rule_version": "finance-v7",
  "source_version": 14,
  "review_ref": "rev_221"
}
```

IDs can still link to individuals, so review records also require **classification, access control, retention, and deletion workflows**. If error samples are retained to improve models, define separate purposes and deadlines; never dump all production docs into a "training bucket" by default.

### 18.3. Wrong labels distort lifecycles

A false positive can trap normal business files in quarantine too long; mislabeling can also cause retention jobs to apply wrong rules. Never run **irreversible deletions** solely on unverified predicted labels.

Conversely, resolving an FP must never delete records required under valid obligations. **Classification, purpose, retention, and deletion are related metadata, not identical.**

## 19. Optimizing false positives across the model/rule lifecycle

An operational loop can follow:

1. **Baseline:** define detection target, measurement unit, and representative data.
2. **Measure FP/FN:** compute confusion matrices, precision, recall, FPR, and alert counts per source/group.
3. **Group root causes:** regex, context, provenance, OCR, duplicates, reviewer labels, policy mismatches.
4. **Propose improvements:** refine rules, validators, thresholds, routing, or deduplication.
5. **Regression testing:** preserve critical TPs and verified FPs; add hard and negative samples.
6. **Shadow/canary:** run updates in observation mode or bounded scope before broad blocking.
7. **Review outcomes:** assess metrics, operational impact, and privacy.
8. **Release/rollback:** version rules/models with rollback if FN/FP spikes unexpectedly.
9. **Monitor drift:** track shifts in source distributions, scores, alert volume, override rates, and new data.

### Example regression tests

```text
Given:
  A = approved synthetic document with matching number-shaped strings
  B = real sensitive document in controlled test corpus
  C = scanned image containing sensitive data in approved test corpus
  D = ordinary order reference without financial details

Expect:
  A -> no unreviewed claim of real financial data
  B -> positive and protected according to policy
  C -> flagged or routed to review if inspection cannot be trusted
  D -> negative or a documented low-risk candidate, based on rules

Also test:
  same asset scanned in origin, OCR and index -> review deduplicated
  source content changes -> prior FP exception no longer blindly applies
  model version changes -> tracked regression and rollback decision
```

Test suites should use synthetic or approved sources; never store sensitive data directly in test logs or training manuals.

## 20. Operational KPIs: measuring false alarms

| KPI | Calculation/observation | Meaning |
| --- | --- | --- |
| **Precision for target class** | TP / (TP + FP) on representative verified sets. | Quality of alerts sent to reviewers. |
| **Recall for target class** | TP / (TP + FN). | Miss risk needing tight control. |
| **FPR by source** | FP / (FP + TN) per source. | Where rules misfire heavily on negatives. |
| **Absolute FP volume** | FPs per week or per N documents. | Practical operational workload. |
| **Alert-to-unique-asset ratio** | Alert count / distinct asset count. | Duplication from copies/repeated matches. |
| **Review turnaround time** | Time from alert to verified decision. | Impact on workflow availability and SLAs. |
| **Override rate** | Share of alerts overridden by reviewers. | Quality signal, though not a substitute for ground truth. |
| **Disagreement rate** | Share of audited samples where reviewers disagree. | Guideline clarity and label quality. |
| **Missed-sensitive incidents** | Real sensitive data missed in verified sources. | Critical impact hidden by high precision. |
| **Drift/regression** | Shifts in precision, recall, FPR, and volume across versions. | Determines whether policy/model updates improved things. |

**Never treat "staff clicked false positive" as official FPR**: unopened alerts, unflagged docs, and reviewer mistakes distort denominators. Ground truth and proper sampling are required.

### When to raise operational alerts

- Alert rate or count surges after schema, OCR, library, or rule updates.
- One tenant/file group generates most FPs, delaying critical reviews.
- Unjustified downgrade rates climb.
- Review backlogs stall valid business documents too long.
- Shadow evaluation shows FPs fell while FNs spiked on high-sensitivity groups.
- Exports or search indexes show label decisions inconsistent with sources.

Set thresholds and SLAs based on capacity, business impact, and internal needs rather than copying arbitrary defaults.

## 21. Common pitfalls when handling false positives

**“Fewer false positives means safer.”** Raising thresholds too far spikes FNs. Safety requires weighing both directions and their harms.

**“1% FPR means 99% of alerts are right.”** False. Precision depends on actual positive prevalence and test setup, as shown in the numerical example above.

**“User reported a false alarm, so drop the label immediately.”** Users may not know hidden contents or policy rules. Verify against purpose and target class.

**“One match was wrong, so the document is non-sensitive.”** A single match can fail while real sensitive data sits elsewhere in the file.

**“Filename contains ‘test’, so skip DLP.”** That invites control evasion; trust only verified source metadata and narrow exceptions.

**“Override all documents from this sender.”** Overbroad exceptions miss real sensitive data later. Scope by owner, purpose, asset version, and expiry.

**“Tuning on 100 reviewed alerts is enough.”** Lacks unflagged negatives, misses FNs, and skews away from production prevalence.

**“Score 0.90 means 90% accurate.”** Scores act as probabilities only after proper calibration and evaluation.

**“Keep all production files to train the classifier.”** Expands sensitive data and access sprawl; enforce minimization, purpose limits, and retention.

**“If the source is FP, every derived copy is FP.”** Joins, OCR, edits, and added attachments alter content; verdicts must bind to exact versions and scopes.

## 22. Case study: DLP false alarms across invoice and training stores

**Context:** An enterprise scans `finance-invoices` and `training-materials` for **protected financial data**. Both stores hold tens of thousands of PDF/DOCX/XLSX files. A new scanner relies largely on regexes for account- and card-like digit strings.

After rollout, many training files receive `RESTRICTED`; staff cannot download learning materials and review queues swell. Security proposes adding `path startsWith "/training/"` as an exception for the whole store. Meanwhile, some real PDF scans have poor image quality.

### Tasks

1. Define **positive/negative** precisely for the target class; distinguish match-level from document-level.
2. Explain **three plausible FP causes** and **two FN mechanisms** to investigate.
3. Use the 10,000-document confusion matrix in Section 4 to compute precision, recall, FPR, and total false alerts.
4. Propose an FP-reduction plan **without ignoring the entire training folder**.
5. Design review steps for a file with dummy codes vs. a file with real data permitted for transfer to a processor.
6. Design verdict metadata and invalidation rules when files change or are copied.
7. Outline regression/shadow testing before enabling blocking policy.
8. Identify what review records must retain and which copies require retention governance.

### Reference solution guide

- **Positive:** document truly holds financial info within defined policy scope; **negative:** does not. A regex match alone does not make a document positive.
- FPs can arise from fixtures/dummy numbers, OCR misjoining digits, contextless regexes, or duplicate scans of copies. FNs can arise from OCR misses, unsupported formats, encrypted files, and overly high thresholds.
- From Section 4 figures: precision ≈ **26.87%**, recall **90%**, FPR **5%**, totaling **490 FPs** out of **670 alerts**. This evaluates *document-level*, not regex line matches.
- Combine **governed, approved** test provenance, context, validators, rule/model versioning, asset/version deduplication, and human review. Never use arbitrary filenames/paths as absolute bypass rules.
- Files with verified dummy codes can record `FALSE_POSITIVE` for that target class; files with real data shared lawfully **remain TP**, governed via scoped policies/exceptions.
- Verdicts must bind to `asset_id`, `source_version`, `target_category`, `rule_version`, `review_ref`, rationale, and expiry where needed. Modified files must be reclassified.
- Run regression tests with hard TPs, image scans, multi-layered PDFs, and verified negatives; deploy shadow mode first to compare recall/precision/FPR, review load, and user impact.
- Store minimal metadata/evidence without defaulting to copying real files into training sets. Inventory must govern OCR outputs, indexes, caches, alert logs, exports, backups, and permissioned reviews.

## 23. Checklist before changing classification rules

- [ ] Accurately defined **target class** and measurement unit (match, field, record, asset, or action).
- [ ] Distinguished **false positives, false negatives, policy exceptions, and declassification**.
- [ ] Confusion matrix computed on quality ground truth, not merely user-complained alerts.
- [ ] Reported precision, recall, FPR/FDR with **explicit denominators** and absolute alert counts.
- [ ] Examined base rates across sources, formats, languages, and data categories.
- [ ] Evaluated high-FN-consequence categories and minimum protection floors.
- [ ] Investigated FP root causes: regex, context, dummy data, OCR, duplication, drift, and mappings.
- [ ] Rules/thresholds/exceptions have narrow scope, owners, versions, and expiration workflows.
- [ ] Classifiers only propose labels; downgrades or unblocks go through approved policies/workflows.
- [ ] Unscannable or evidence-lacking items never default to "safe."
- [ ] Reviewers have necessary permissions, see minimal evidence, and have disagreement resolution.
- [ ] Verified source/record versions and blocked stale workers from overwriting newer labels.
- [ ] Assessed impacts across APIs, exports, search indexes, queues, DLQs, backups, and derived data.
- [ ] Avoided collecting extra PII or hoarding raw files just to cut FPs without valid purpose, permissions, and expiry.
- [ ] Prepared regression sets, holdouts, shadow/canary runs, drift monitoring, and rollback paths.
- [ ] Tracked operational impact metrics: review backlog, false-block duration, user support load.
- [ ] Ensured auditability of rule/model/decision changes without placing sensitive raw data in logs.

## 24. Practical summary

False positives are not merely **model bugs**: they are events impacting **labeling, authorization, sharing, availability, and data lifecycles**. To handle them properly:

1. Clearly define *what is being detected*, at *which granularity*, and *against which ground truth*.
2. Measure **precision/recall/FPR and actual FP counts**, always weighing base rates and FN risk.
3. Diagnose causes across **rules, context, OCR, schemas, provenance, duplicates, and drift** before loosening thresholds.
4. Route **reviews and exceptions** through permissioned, scoped, versioned, time-bound, and auditable workflows.
5. Connect verified decisions to **classification, minimization, data maps, retention, logs, copies, and deletion**, never turning an FP verdict into a blanket protection waiver for all future data.

A useful automated classification system is not one with **zero alerts**, but one that **detects reliably, handles false alarms under control, and preserves protection for real sensitive data**.
