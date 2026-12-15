# False negatives in automated data classification: detecting misses and controlling risks

## Learning objectives

After this lesson, learners can:

1. Define **false negative (FN)** when an automated classification system fails to recognize data that actually belongs to a sensitive group or a category requiring protection.
2. Read a **confusion matrix** and compute **recall, false negative rate (FNR), precision, specificity**; explain why high accuracy does not mean sensitive data has been adequately identified.
3. Distinguish **FN caused by model/rule misrecognition** from **coverage gaps** caused by unscanned files, data streams, or environments.
4. Identify FN sources in database columns, nested JSON, free text, images, attachments, logs, queues, derived data, and source-code assets.
5. Design **ground-truth evaluation datasets**, negative-sample checks, risk stratification, and per-category quality tracking.
6. Apply risk-mitigation controls such as safe default labels, multi-layered detection, human verification, field allowlists, sharing restrictions, masking, retention, and deletion.
7. Organize feedback loops when FNs surface in production: scoping, relabeling, checking lineage and copies, handling out-of-purpose incidents if any, and preventing recurrence.

> **Core principle:** **Not detecting sensitive data** differs from **proving data is non-sensitive**. When a scanner or model misses a field, handling policies can become overly permissive across APIs, logs, reports, copies, and external recipients.

This lesson belongs to the **Automated Classification** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, covering classification policies, sensitivity labeling, and data minimization from inventory, processing purpose, masking, and collection/sharing limits to retention, deletion, logs, backups, and test data throughout the entire lifecycle.

## 1. What is a false negative in automated classification?

In a binary **sensitive vs. not-sensitive** detection task, by convention:

- **Positive (P):** data genuinely requiring sensitive recognition under the definition of the policy/category under evaluation.
- **Negative (N):** data genuinely outside that positive group.
- **Predicted positive:** automated system concludes the target sensitive data category is present.
- **Predicted negative:** system concludes that data category is absent, or fails to trigger the corresponding label.

A **false negative (FN)** occurs when **ground truth is positive** yet **the classifier predicts negative**.

For example, a field containing **real recipient addresses** confirmed by its owner as category **PERSONAL_LOCATION** is scanned only by column name **delivery_note**; finding no address patterns, the scanner marks **NO_PERSONAL_DATA**. For the PERSONAL_LOCATION category, that is a false negative if the data fell within scan scope and had trusted ground-truth labeling.

Another example: a JSON test file holds an active token, yet the tool scans only Java source code and concludes the repository is "secret-free." That case may involve a **coverage gap** (JSON went unscanned) rather than lumping every failure into the error rate of the executed algorithm.

### 1.1. The four cells of a confusion matrix

| Ground truth / Prediction | Predicted **Sensitive** | Predicted **Not sensitive** |
|---|---:|---:|
| **Actually Sensitive** | **TP — True Positive:** caught properly | **FN — False Negative:** missed |
| **Actually Not sensitive** | **FP — False Positive:** false alarm | **TN — True Negative:** passed properly |

**Never invert positive labels arbitrarily.** If measuring **PERSONAL_CONTACT** detection, positive means fields genuinely holding that contact info. If switching to "safe to publish," positive/negative must be redefined clearly, because FN's meaning flips accordingly.

### 1.2. Typical impact of an FN

Suppose a pipeline selects policies via labels:

~~~text
Field classification -> Access policy -> API projection
                     -> Event consumers
                     -> Logs / monitoring
                     -> Analytics / exports
                     -> Retention and deletion handling
~~~

If **customer_contact** is truly sensitive yet labeled **PUBLIC**, the system may:

1. Skip masking in responses.
2. Grant plaintext read access to broader roles/consumers than intended.
3. Export data unnecessarily into reporting tables or data dumps.
4. Bypass log- or sharing-restriction policies.
5. Map incorrect retention, leaving data lingering in copies.
6. Skip reviews when repurposing data for secondary uses.

These are **potential consequences**, not an absolute law that every FN causes a breach. Actual harm depends on policy engine design, defense-in-depth controls, and real data paths.

## 2. Distinguishing FNs from closely related failures

| Scenario | Proper term | Why distinguish them |
|---|---|---|
| Scanner processes file and predicts non-sensitive when ground truth is sensitive | **Detector false negative** | Yields data for recall/FNR |
| Scanner lacks scanned-PDF support and skips the file | **Coverage gap / unsupported format** | No actual prediction occurred for the file |
| Scan job never ran after adding a new table | **Inventory/coverage gap** | Cannot claim the model evaluated the table |
| Detector catches **PERSONAL_CONTACT**, yet policy engine fails to block export | **Policy enforcement failure** | Failure at enforcement layer, not detector |
| Detector labels **CONFIDENTIAL**, reviewer wrongly downgrades to **PUBLIC** | **Label governance/review failure** | Human decision and approval trail issue |
| Label is right yet retention job fails to delete copies | **Lifecycle control failure** | Labels do not guarantee execution |
| Detector predicts sensitive on valid dummy data | **False positive** if ground truth is negative | Raises needless reviews, distinct from FN |
| Ground truth is wrong or outdated | **Evaluation data quality issue** | FN counts may be invalid; needs adjudication |

In governance, **all of these can leave data under-protected**. Yet folding everything into a single FNR number hides whether to fix the model, scan coverage, or policy enforcement.

## 3. Metrics for measuring false negatives

Let:

- **TP:** true positives predicted positive.
- **FN:** true positives predicted negative.
- **FP:** true negatives predicted positive.
- **TN:** true negatives predicted negative.

Formulas:

\[
\text{Recall (Sensitivity, TPR)} = \frac{TP}{TP + FN}
\]

\[
\text{False Negative Rate (FNR)} = \frac{FN}{TP + FN} = 1 - \text{Recall}
\]

\[
\text{Precision} = \frac{TP}{TP + FP}
\]

\[
\text{Specificity (TNR)} = \frac{TN}{TN + FP}
\]

\[
\text{False Positive Rate (FPR)} = \frac{FP}{TN + FP}
\]

\[
\text{Accuracy} = \frac{TP + TN}{TP + FN + FP + TN}
\]

Define the evaluation unit clearly: **field, record, document, file, token, paragraph, or dataset**. Metrics across granularities **cannot be compared directly** if counting units differ.

### 3.1. Worked calculation across 1,000 fields

A verified test set has:

- **200 truly sensitive fields**.
- **800 truly non-sensitive fields**.

System outcomes:

| Outcome | Field count |
|---|---:|
| TP | 170 |
| FN | 30 |
| FP | 50 |
| TN | 750 |
| **Total** | **1,000** |

Giving:

- **Recall** = 170 / (170 + 30) = **85%**.
- **FNR** = 30 / (170 + 30) = **15%**.
- **Precision** = 170 / (170 + 50) ≈ **77.27%**.
- **Specificity** = 750 / (750 + 50) = **93.75%**.
- **FPR** = 50 / (750 + 50) = **6.25%**.
- **Accuracy** = (170 + 750) / 1,000 = **92%**.

**Key point:** **92% accuracy** sounds reassuring, yet **30 out of 200 sensitive fields were missed**. If even one holds an active secret or the location of a protected individual, the harm is disproportionate to the small count.

### 3.2. Never use accuracy as the sole metric

When sensitive data is rare, a model always predicting **not sensitive** scores huge accuracy while achieving **0% recall** on the target group.

For instance, with 990 non-sensitive fields and 10 sensitive fields: predicting all negative yields **99% accuracy**, yet **10 FNs**, **0 TPs**, and **FNR = 100%**.

Report **per-category and impact-weighted recall/FNR**, alongside precision/FPR, coverage, and policy enforcement quality.

### 3.3. What if the sample has zero positives?

When **TP + FN = 0**, **recall and FNR are undefined** on that sample; never report FNR=0% or recall=100%.

Similarly, when **TP + FP = 0**, precision is undefined if the model made zero positive predictions. Dashboards should show **N/A, insufficient samples** instead of fabricating favorable numbers.

### 3.4. False negatives in multi-label tasks

One field can simultaneously be:

- **FREE_TEXT**.
- **PERSONAL_CONTACT**.
- **PERSONAL_LOCATION**.
- **POTENTIALLY_SENSITIVE**.

If a detector predicts **PERSONAL_CONTACT** while missing **PERSONAL_LOCATION**, that counts as **TP for CONTACT** and **FN for LOCATION**. Never treat "the field was flagged sensitive" as proof every category was detected.

For multi-label classification:

1. Build a confusion matrix **for each category**.
2. Compute per-category recall/FNR.
3. Report macro and micro aggregates if needed, while preserving visibility into rare, high-impact categories.
4. Track missing **sensitivity levels** separately from missing **data categories**.
5. Evaluate accuracy of **field + purpose + recipient** combinations if those drive policies.

**Macro average** weights classes equally; **micro average** pools decisions before taking ratios. Both can hide FNs in small critical classes, so neither replaces per-class reporting.

## 4. Why automated classification misses data

### 4.1. Data does not match expected formats

Detectors using regular expressions or field names may handle **emails** well yet miss:

- Phone numbers written with spaces, dots, or local prefixes.
- Free-form addresses, abbreviations, or multilingual prose.
- Tokens/secrets using novel or unmodeled formats.
- Text split across multiple fields and reassembled downstream.
- Encrypted, compressed, or encoded layers unreadable by the tool.

Vietnamese text processing requires attention to **diacritics, address abbreviations, Unicode normalization, and linguistic context**, rather than relying solely on English corpora.

### 4.2. Relying solely on column names

`user_email` suggests contact info. However:

- **notes** may hold emails, addresses, or health details.
- **payload** may hold JSON with mixed data categories.
- **identifier** may be a linkable key pointing to personal profiles.
- **location_hint** may reveal home addresses.
- **hash** may remain a stable, cross-referenceable identifier.

Column names are only **one signal**. Combine schemas, source metadata, controlled value sampling, data owner knowledge, and lineage.

### 4.3. Skipping unstructured content

Data may reside in:

- Support notes, tickets, and chats.
- PDFs, images, scans, and attachments.
- Notebooks with cell outputs.
- Docs, source-code comments, fixtures.
- Audio/video or transcripts.
- Deeply nested JSON/XML files.
- Archives, compressed files, or unsupported formats.

If tools read only CSV/SQL text, these sources remain **uncovered**. Never treat **unscanned files** as **scanned negative**.

### 4.4. Overly small or skewed sampling

A scanner sampling only the **first 100 rows** can miss fields where sensitive values appear rarely or during specific operational periods.

Hard-to-spot cases arise when:

- Samples come from daytime runs while sensitive records arrive in overnight jobs.
- Datasets span multiple regions/formats.
- Tables hold legacy rows differing from current structure.
- Test data lacks realistic edge cases.
- Sensitive data sits in **null/empty-heavy fields** with sparse positives.

Hence, **sampling strategy** is core to classifier quality, not merely a performance tweak.

### 4.5. Schema and data distribution drift

Initially, `event_details` might store only event codes. After an upgrade, a service starts placing **recipient addresses** into that same field.

If older classification rules are not re-run, labels go stale. The same happens when:

- New APIs or event types appear.
- New providers or token formats are added.
- Data is joined with external sources.
- Deployment languages or regions shift.
- New AI models generate inferred details.
- Purposes, recipients, or retention policies change.

This is why automated classification needs **trigger-based re-scanning and review**, not a one-time run at table creation.

### 4.6. Thresholds and classifier design

Confidence-scoring models may have **detection thresholds set too high**, missing sensitive fields. Lowering thresholds boosts recall yet raises FPs and review volume.

For high-impact categories, organizations may pick **more sensitive thresholds** paired with review and safe defaults. However, **never set thresholds purely to cut alert counts**, as doing so silently drives up FNs.

### 4.7. Wrong ground truth and reviewer disagreement

If reference annotators misunderstand a category, valid detections get scored as FPs or FNs go unrecorded.

For example, `device_identifier` might be marked "non-personal" simply for lacking a name, even though context links it to a person. Clear **criteria, scope, and examples** plus disagreement resolution are essential.

## 5. Consequences of false negatives for classification and minimization

An FN creates impact beyond the **classification model**.

| Lifecycle point | How FN creates risk | Needed control |
|---|---|---|
| **Collection** | Unrecognized sensitive field gets collected needlessly by default | Check purpose/necessity independently of scanners |
| **Classification** | Wrong PUBLIC/INTERNAL label on data needing restriction | Review uncertain assets; risk-based defaults |
| **Labeling** | Wrong metadata propagates to catalogs and APIs | Versioning, lineage, change approval |
| **Authorization** | Roles read data they do not need | Purpose, record-scope, and allowlist policies |
| **Masking** | Plaintext goes unmasked when required | Test responses and field projections |
| **Sharing** | Events/ETL/partners receive unnecessary fields | Per-consumer contracts, field limits |
| **Logging** | Request bodies/secrets enter traces or logs | Independent log allowlists/redaction |
| **Analytics** | Warehouses hold plaintext or derived info | Isolate sources, aggregate, check re-identification |
| **Test** | Production data mistaken for synthetic | Synthetic data, provenance checks, access control |
| **Retention** | Fails to enforce proper retention/deletion | Map purpose/assets, jobs, evidence |
| **Backup/restore** | Copies hold stale labels, resurrecting old data | Matching protection and post-restore reconciliation |
| **AI pipelines** | Prompts, embeddings, or training sets absorb missed data | Govern sources, recipients, purposes, outputs |

**The fix is not raising all data to the highest level.** Make sound decisions grounded in content and purpose while keeping **independent controls** so a single FN never directly causes unauthorized raw release.

## 6. Building ground-truth evaluation datasets reliably

An evaluation set must measure **which sensitive data gets missed**, not just alerts the detector raised.

### 6.1. Define policy before labeling

Example:

> **PERSONAL_LOCATION** is location or position data enabling contact with or contextualizing an individual as used by the system, including detailed delivery addresses and account-linked location histories.

Definitions must specify:

- Evaluation unit (field/document/record).
- Categories and positive criteria.
- Handling of indirect identifiers, derived data, free text.
- When a sample is **unknown/needs review**.
- Exceptions or synthetic test data.
- Who holds adjudication authority when reviewers disagree.

You cannot compare FNR across two runs if ground-truth criteria changed without versioning.

### 6.2. Creating representative and challenging samples

An evaluation set should span multiple dimensions:

| Dimension | Examples |
|---|---|
| Source | RDBMS, JSON, CSV, object storage, logs, code/fixtures |
| Structure | Well-named columns, nested fields, free text, scanned files |
| Category | Contact, location, financial, secrets, context-sensitive data |
| Language | Vietnamese, English, mixed, abbreviations, Unicode |
| Scale | Single fields, large tables, multi-record histories |
| Origin | User-entered, system-generated, partner-supplied, inferred data |
| Environment | Production, analytics, test, logs, backups |
| Risk | Routine fields, high-level assets, broadly shared assets |
| Change | Before and after schema drift or provider switches |

**Synthetic data** builds edge cases safely. Yet relying solely on tidy dummy data gives overly rosy metrics. If real production samples are required for evaluation, bound purpose, access, volume, duration, and approved safeguards; never put raw samples into public reports.

### 6.3. Labeling and adjudication workflow

Illustrative steps:

1. Sample from inventoried assets, including **predicted negatives**.
2. Provide category criteria and handling rules to reviewers.
3. Have two independent reviewers label risky or contested subsets.
4. Resolve disagreements via data owners or designated specialists.
5. Record ground truth, concise rationale, and policy version.
6. Lock a **holdout set** to track regression while adding fresh sets reflecting drift.
7. Restrict access and delete evaluation data per dedicated purpose limits.

Reviewing only **scanner-flagged** items measures FP yet **reveals nothing about positives missed inside the negative pool**.

## 7. Evaluating false negatives via negative sampling

### 7.1. Why inspect negative outputs?

To find FNs, you must inspect a slice of **predicted negatives**, because FNs live there. Confirming 10,000 true alerts **proves nothing about high recall** without knowing how much sensitive data went unflagged.

### 7.2. Usable sampling designs

- Random sampling from predicted negatives to estimate miss rates.
- Stratified sampling by **source, suspected category, format, system, risk, and time**.
- Targeted checks on high-FN regions: free text, new files, undocumented columns, logs, exports.
- Maintain a repeatable regression cohort across versions.
- Avoid testing only "easy" well-named columns or vendor-supplied sample files.

**Statistical caution:** Oversampling high-risk groups means observed miss rates **cannot be cited directly as global system FNR** without proper sampling weights. Report per stratum, stating sampling methodology and inference limits.

### 7.3. Two distinct measurements

1. **FNR on a ground-truth test set:** FN/(TP+FN), where true positives are known.
2. **Positive rate discovered in predicted-negative samples:** share of sensitive fields uncovered when auditing negative outputs.

The second metric is great for hunting blind spots yet **is not equivalent to true FNR** unless total population positives and sampling weights are known.

### 7.4. Sample size and uncertainty

Never claim "FNR=0" after checking 20 samples and finding zero FNs. That proves only **no FNs were observed across 20 samples under the applied inspection workflow**.

To compare versions or certify thresholds, ensure:

- Adequate sample size and sufficient positives per category.
- Explicit sampling methodology.
- Uncertainty/confidence intervals or equivalent reporting.
- Groups lacking evaluation data and coverage limits.
- Historical trend tracking across cycles.

Never fabricate real-world statistics or assume test-set figures automatically match production.

## 8. Precision–recall trade-offs and control principles

### 8.1. Lowering thresholds can reduce FNs

For confidence-scoring models, a **lower** threshold typically flags more positives and cuts FNs, while increasing FPs. Actual shifts must be measured on appropriate data.

No single threshold fits every category:

- For **active credentials**, missing one secret demands very high detection sensitivity.
- For **free text across millions of tickets**, overly sensitive thresholds create unreviewable alert floods drowning real findings.
- For **inferred location data**, pair rules with context rather than regex alone.
- For **aggregated reports**, risks stem from combinations and small groups—unsolvable via single-column detection thresholds.

### 8.2. Do not "cut alerts" by hiding FNs

A team targeting a 90% alert reduction might raise thresholds, boosting precision while cutting recall. Without FN tracking, dashboards look cleaner while sensitive data slips through.

Track at minimum:

- Recall/FNR for high-impact categories.
- Precision and actionable alert counts.
- Coverage by source and format.
- Positive rate found in audited negative samples.
- Review backlog volume and turnaround time.
- Post-labeling policy violation rates.

### 8.3. Choose controls by risk cost

Do not rely solely on technical scores. Determine:

1. What harm can an FN in that category cause?
2. How severely does an FP delay workflows or strain reviews?
3. Can **NEEDS_REVIEW** hold items instead of defaulting immediately to PUBLIC?
4. Can secondary detectors or lineage rules be layered in?
5. Can egress paths be constrained independently of predictions?

A common effective pattern is **high-recall detection + review + purpose-based independent enforcement**, rather than demanding perfection from classifiers alone.

## 9. Multi-layered architecture to mitigate FN risk

~~~mermaid
flowchart TD
    A["Inventory: asset, schema, owner, source"] --> B["Coverage check: source type, file, scan schedule"]
    B --> C["Rules / regex / secret scanner"]
    B --> D["Schema + metadata + lineage inference"]
    B --> E["NLP / document content review where appropriate"]
    C --> F["Combine findings, confidence, evidence"]
    D --> F
    E --> F
    F --> G{"Confidence sufficient and approved?"}
    G -- "Not yet" --> H["NEEDS_REVIEW / safe restricted default"]
    G -- "Yes" --> I["Approved category + sensitivity + purpose"]
    H --> J["Human adjudication, rule improvement"]
    J --> I
    I --> K["Policy enforcement: access, projection, masking, export"]
    K --> L["Monitoring, negative sampling, schema drift"]
    L --> B
~~~

This diagram is a **reference architecture**, not a claim that any single tool satisfies every control.

### 9.1. Inventory/coverage comes before conclusions

Scanners detect only what they **actually see**. Maintain coverage records per asset:

| Attribute | Example |
|---|---|
| asset_id | support.ticket_attachment |
| source_type | OBJECT_STORAGE |
| format | PDF_IMAGE |
| scan_state | UNSUPPORTED_FORMAT |
| content_inspected | false |
| last_successful_scan | null |
| classification_state | NEEDS_REVIEW |
| review_owner | support_data_owner |
| downstream_export_policy | RESTRICT_UNTIL_REVIEW |

**UNSUPPORTED_FORMAT** must never flip to **NOT_SENSITIVE** just to populate a label column. Nor does **scan job success** prove every asset was classified.

### 9.2. Layers have distinct strengths and blind spots

| Method | Helps detect | Limitations |
|---|---|---|
| Field names + schema | Clear structured categories | Misses free-form/implicit content |
| Regex/patterns | Emails, known code/secret formats | Unfamiliar formats, languages, split data |
| Secret scanners | Patterned credentials, suspicious strings | Has FPs/FNs; may skip binaries/history |
| NLP/ML | Contextual text, unstructured notes | Dependent on training data, thresholds, drift |
| OCR/doc readers | Text in images/PDFs when properly deployed | Image quality, layout, cost, unsupported regions |
| DLP policies | Certain data forms in transit/export | Depends on enforcement-point integration |
| Lineage/metadata | Traces data derived from sensitive sources | Cannot measure re-identifiability post-transform |
| Human review | Grasps context, handles edge cases | Cannot scale infinitely; subject to disagreement |
| Contracts/allowlists | Blocks out-of-purpose field exports | Does not replace free-text content classification |

**Layering detectors** improves coverage, yet can still produce correlated errors if layers share training data or rules. Measure real outcomes rather than assuming multiple models automatically outperform.

## 10. Label states and safe default policies

Illustrative state model:

| State | Meaning | Recommended behavior |
|---|---|---|
| **DISCOVERED** | Asset/field discovered | Insufficient to conclude non-sensitive |
| **SCAN_PENDING** | Awaiting analysis | Block broad sharing per policy |
| **INFERRED_SENSITIVE** | Detector flagged sensitive | Apply provisional controls and review |
| **INFERRED_NEGATIVE** | Detector missed target category | Do not auto-mark PUBLIC |
| **NEEDS_REVIEW** | Missing evidence or conflict | Narrow access and owner review |
| **APPROVED** | Owner verified and policy decided | Enforce matching level and purpose |
| **RETIRED** | Asset lacks active purpose | Process retention/deletion and copies |

Note that **INFERRED_NEGATIVE** does not guarantee no legal or sensitive category applies. Recipients, purposes, context, and other data classes may still require inspection.

### 10.1. Example sharing policy

~~~text
function mayExport(asset, field, recipient, purpose, context):
    inventory = catalog.get(asset)
    label = inventory.fieldLabel(field, context.schemaVersion)
    purposeDecision = purposeRegistry.get(purpose)

    if not inventory.scanCoverageIsAcceptable():
        return DENY_OR_REQUIRE_REVIEW

    if label is missing or label.state not in [APPROVED]:
        return DENY_OR_REQUIRE_REVIEW

    if purposeDecision is missing or purposeDecision.state != APPROVED:
        return DENY

    if not recipient.isApprovedFor(purpose, asset):
        return DENY

    if not policy.permitsField(field, recipient, purpose, context):
        return DENY

    return ALLOW_MINIMAL_FIELD_PROJECTION
~~~

This is **pseudocode**, not a complete authorization system. Unclassified fields **must never transfer in bulk**; real implementations also need safe handling when critical systems lack metadata without sacrificing safety.

### 10.2. Separating classification from policy enforcement

Even when detectors fail, a **task-scoped API contract** still blocks exporting fields outside the allowlist. For example, a delivery partner receives only **order_reference, destination for that order, contact when required**; even if a scanner misses an email in **support_note**, the note field is barred from delivery payloads.

This is **defense in depth**: never let a single classification outcome govern every egress path.

## 11. Metadata for FNs and inspection evidence

**Illustrative** YAML for a finding:

~~~yaml
finding_id: FN_EXAMPLE_001
asset_id: support.tickets.free_text
field_path: body.message
category_under_test: PERSONAL_LOCATION
ground_truth:
  status: VERIFIED_POSITIVE
  source: CONTROLLED_REVIEW
classification_result:
  predicted_label: NOT_DETECTED
  classifier_version: "demo-2.1"
  scan_timestamp: "2026-01-01T00:00:00Z"
  coverage:
    inspected: true
    format: TEXT
false_negative:
  confirmed: true
  reason_group: CONTEXTUAL_ADDRESS_PATTERN_MISSED
  severity: REVIEW_REQUIRED
remediation:
  owner: privacy_data_owner
  status: OPEN
  actions:
    - UPDATE_CLASSIFIER_RULE
    - REVIEW_AFFECTED_DATA_ASSETS
    - VERIFY_DOWNSTREAM_RECIPIENTS
  raw_sensitive_value_stored_in_finding: false
policy:
  default_handling: RESTRICT_UNTIL_REVIEW
~~~

The file **contains no real addresses or real secrets**. Evaluation sets and reports should carry only references to separately permissioned evidence, avoiding a new personal-data store inside bug trackers.

### 11.1. Metadata to capture when tracking detectors

- **asset_id, field_path, schema_version**.
- **category_under_test** and positive definition.
- **scanner_version, rule/version, threshold**.
- **scan coverage, format, timestamp**.
- **predicted label, confidence** if applicable.
- **ground_truth status, reviewer, and policy version**.
- **FN/FP finding type**, rationale, severity/risk context.
- **remediation owner, due date, evidence**.
- **purpose, recipient, handling_policy_id** involved.
- **lineage and copies needing inspection**.

Never put sensitive contents into a **finding title** or paste real secrets into general bug reports to prove a scanner missed them.

## 12. End-to-end example: order data classification pipeline

Suppose an e-commerce platform has:

- Orders DB with **customer_email**, **shipping_address**, and **order_status**.
- Support tickets with free-text **message**.
- Event bus streaming order status updates.
- Error logs recording selected request parameters.
- Warehouse aggregating order counts by region.
- Staging holding test fixtures.

Business purposes cover order processing, delivery, support, and reporting, each with distinct data needs.

### 12.1. Initial scanner outcomes

| Asset/field | Ground truth | Scanner prediction | Conclusion |
|---|---|---|---|
| orders.customer_email | PERSONAL_CONTACT | PERSONAL_CONTACT | TP for CONTACT |
| orders.shipping_address | PERSONAL_LOCATION | PERSONAL_LOCATION | TP for LOCATION |
| orders.order_status | NOT_PERSONAL_LOCATION | NOT_PERSONAL_LOCATION | TN for LOCATION |
| tickets.message (contextual address) | PERSONAL_LOCATION | NOT_DETECTED | **FN for LOCATION** |
| test.fixture (real email present) | PERSONAL_CONTACT | NOT_DETECTED | **FN for CONTACT** if scanned; coverage gap if skipped |
| logs.request_dump (raw token present) | AUTHENTICATION_SECRET | NOT_DETECTED | **FN for SECRET** if scanned |
| analytics.region_count | AGGREGATED_METRIC | AGGREGATED_METRIC | Needs small-group/re-identification check |
| scanned_pdf_attachment | PERSONAL_IDENTITY | UNSUPPORTED_FORMAT | **Coverage gap**, never counted as TN |

Examples must be verified against ground truth in real settings. Field names and labels here illustrate diagnostic logic.

### 12.2. Impact of an FN in tickets

If **message=INTERNAL/NOT_SENSITIVE**, the system might feed messages into:

- Support error-analysis dashboards.
- Broadly accessible staff search indexes.
- AI prompts summarizing tickets.
- External events or exports.
- Error logs/tracing.

One initial FN can route data across **diverse recipients and lifecycles**. Trace actual paths rather than assuming exposure occurred without evidence.

### 12.3. Architectural impact reduction

1. **Exclude ticket bodies from events** if consumers need only IDs and status.
2. **Search indexes** enforce per-ticket permissions and field projections.
3. **Log allowlists** omit raw bodies and tokens.
4. **AI pipelines** enforce separate purpose, input minimization, and recipient reviews.
5. **Staging** uses synthetic fixtures, never real customer data by default.
6. **Warehouses** receive vetted aggregates, not raw notes.
7. **Catalog** marks free-text fields potentially sensitive until verified.
8. **Retention** governs by purpose and copies, not scanner labels alone.

**Do not wait for 100% model recall** before deploying these independent data-minimization controls.

## 13. Procedure when a false negative surfaces in production

### Step 1 — Confirm the finding without spawning extra sensitive copies

Authorized personnel inspect samples per workflow, confirming category and context. Record redacted findings and references. If real credentials appear, follow secret-exposure procedures; **never paste raw credentials into tickets**.

### Step 2 — Scope scanner versions and time windows

Determine:

- Which rule/model version ran.
- Which assets/fields and schema versions are impacted.
- The timeframe during which flawed patterns likely existed.
- Whether similar datasets/sources share the risk.
- Which jobs went unrun or scanned incompletely.

Never relabel one column and close the finding when the gap spans an **entire file format** or **unsupported connector**.

### Step 3 — Temporarily constrain permissions and flows

Depending on impact, temporarily:

- Move assets to NEEDS_REVIEW or appropriate protection levels.
- Pause new exports or disable consumers receiving unneeded fields.
- Narrow read/search permissions and enable masking.
- Stop plaintext logging.
- Quarantine test sets or derived outputs holding out-of-scope content.

Consider continuity of critical services with accountable owners; yet never leave high-risk flows open merely because scanner fixes take time.

### Step 4 — Trace lineage and copies

Systematically audit:

- Databases and replicas.
- API payloads, events, queues, DLQs.
- Logs, traces, APM, search indexes.
- BI/warehouses, exports, notebooks.
- Backups, snapshots, restores.
- Staging, test fixtures, evaluation datasets.
- Partners, vendors, AI pipelines, derived data.

The goal is identifying **where data went**, **who can access it**, and **which purposes/retention apply**, not merely fixing the source field.

### Step 5 — Fix root cause and test

Options include:

1. Adding rules/context or improving models.
2. Fixing connector coverage.
3. Enriching labels from schemas/data owners.
4. Updating default policies for free text and unknown formats.
5. Separating sensitive data from logs/tests/BI.
6. Adding regression tests from redacted or synthetic cases.
7. Re-evaluating recall/FNR on independent test sets.

When exposed secrets surface, prioritize **revocation or rotation** per operational procedures; relabeling never invalidates credentials.

### Step 6 — Review processing conditions, retention, and obligations

If data was used or shared beyond permitted purposes/conditions, escalate to security/privacy/legal/compliance roles. Assess incident-handling or notification obligations under applicable rules; **never decide solely from an FNR score**.

Data lacking valid retention grounds must undergo deletion/de-identification workflows, including controllable copies. For backups, enforce lifecycle policies and post-restore reconciliation.

### Step 7 — Close the finding with evidence

An FN closes only with:

- Accurate classification/labels and updated policies.
- Fixed rules/models/coverage backed by regression tests.
- High-risk pipelines verified.
- Permissions, logs, sharing, retention, and copies remediated.
- Residual risks and authorized sign-offs recorded.

**Closed finding** does not mean zero risk; document remaining limitations explicitly.

## 14. Testing to uncover FNs and prevent consequences

### 14.1. Testing detectors per category

~~~text
GIVEN a labeled evaluation set contains positive and negative samples
WHEN  classifier version v2 runs over all supported inputs
THEN  compute TP, FN, FP and TN per category
AND   report recall, FNR, precision and coverage
AND   report missing denominators as N/A
~~~

### 14.2. Testing unstructured and negative sources

~~~text
GIVEN a ticket includes a synthetic address hidden in free text
WHEN  data discovery scans the ticket
THEN  the expected PERSONAL_LOCATION category is detected
OR    the asset is routed to restricted review when detection is uncertain

GIVEN a file format is unsupported by the scanner
WHEN  classification workflow evaluates the file
THEN  state is UNSCANNED_OR_NEEDS_REVIEW
AND   not PUBLIC or VERIFIED_NOT_SENSITIVE
~~~

Use **deliberately synthetic** addresses/tokens in tests; never place production personal data into public test suites.

### 14.3. Testing policy defense despite scanner misses

~~~text
GIVEN a new unreviewed field arrives in an order event
WHEN  a consumer requests the field
THEN  the contract allowlist excludes it
AND   no external export occurs before review

GIVEN purpose = OPERATIONS_REPORTING
WHEN  reporting job reads order data
THEN  result contains only approved aggregates
AND   raw customer contact and support notes are not included
~~~

### 14.4. Testing logs and test environments

~~~text
GIVEN an application processes a fake secret and fake personal marker
WHEN  normal and error logging is exercised
THEN  marker values do not appear in approved log sinks

GIVEN non-production data is prepared
WHEN  provenance validation runs
THEN  no unapproved production-derived sensitive values are present
~~~

### 14.5. Regression and schema-change testing

~~~text
GIVEN schema v3 introduces field "delivery_comment"
WHEN  schema review and scan run
THEN  field receives a reviewed or restricted pending label
AND   consumers cannot automatically export it

GIVEN a previous FN example has been remediated
WHEN  the classifier pipeline is upgraded
THEN  the example remains in the regression suite
AND   category-level recall is compared against the previous baseline
~~~

These tests illustrate requirements; systems hold compliance evidence only once executed in suitable environments with verified runtime results.

## 15. Monitoring classification quality and coverage

Dashboards must separate **detector quality metrics** from **policy enforcement status**.

| Group | Metric | Meaning |
|---|---|---|
| **Detection** | Recall/FNR by category | Share of positives missed in evaluation samples |
| **Detection** | Precision/FPR by category | False alarms and review overhead |
| **Detection** | High-impact FNs | Priority counts, not just average rates |
| **Coverage** | Share of assets/fields scanned successfully | How many assets were actually inspected |
| **Coverage** | Unsupported format/source counts | Blind spots outside model scope |
| **Coverage** | Share of new unscanned assets | Lag during schema/system changes |
| **Ground truth** | Share of reviewer-verified samples | Quality of evaluation datasets |
| **Ground truth** | Disagreement and label-policy changes | Stability of positive criteria |
| **Operational** | FN remediation time and review backlog | Accumulation risk |
| **Policy** | Export flows failing allowlist checks | Independent protection effectiveness |
| **Lifecycle** | Copies lacking retention/owner | Out-of-purpose data exposure |
| **Change** | Recall post-classifier upgrade | Catches degradation and drift |

### 15.1. When re-evaluation is mandatory

- Adding new file types, connectors, or sources.
- Adding schema fields, DTOs, events, or free-text inputs.
- Changing countries/languages or recognition rules.
- Changing purposes or recipients.
- Updating rule/model/threshold versions.
- Adding AI products, analytics, vector stores, or vendors.
- Severe false negatives or surges in hard samples.
- Discovering scanners skipping large files, binaries, or stale assets.

Never assume a single annual scan suffices for every system; cadence must match real risk and change velocity.

## 16. False negatives in unstructured data, source code, and AI

### 16.1. Free text and customer content

A notes field can hold **unanticipated data types**. A pattern-only email scanner misses contextual addresses or sensitive prose.

Mitigations:

- Bound collected fields and guide user input.
- Consider input-point content detection where appropriate.
- Restrict access per ticket or record.
- Never serialize raw notes into logs/events/BI.
- Mark unreviewed free text **POTENTIALLY_SENSITIVE**.
- Audit negative samples and add regression cases.

### 16.2. Source code, configs, and fixtures

Secret scanners can miss:

- Secrets in unknown formats.
- Info inside binaries or archives.
- Content in historical branches/commits.
- Fixtures holding real customer data disguised as tests.
- PR comments, CI logs, and artifacts outside scanner scope.

Beyond detectors, enforce **secret management**, repo permissions, CI artifact allowlists, synthetic fixtures, and exposure remediation. An FN never authorizes leaving production secrets in Git.

### 16.3. AI-generated outputs and embeddings

Models can infer sensitive facts from combinations of fields that individually never triggered detectors. Data can surface in prompts, pipeline logs, feature stores, embeddings, checkpoints, or responses.

Never equate **embeddings** with guaranteed anonymous data. Where individuals can be linked or inferred, evaluate purpose, access, classification, and retention appropriately.

Detectors trained on standard prose often miss derived data or contextual strings. Combine **lineage and impact assessment**.

## 17. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| "Scan passed, so data isn't sensitive" | Ignores FNs and unsupported formats | Separate coverage, predictions, and approval |
| Measuring only accuracy | Hides low recall on rare sensitive data | Track per-category recall/FNR |
| Reviewing only positive alerts | Misses sensitive data inside predicted negatives | Sample and audit negatives |
| Counting unscanned assets as TN | Skews metrics and breeds false confidence | Report UNSCANNED/coverage gaps separately |
| Leaving positive undefined | TP/FN meanings clash across teams | Document category, ground truth, and unit |
| Unrepresentative negative sampling | Misestimates production miss rates | Stratified sampling with stated limits |
| Ignoring unstructured data | Misses notes, PDFs, images, tickets | Inventory file types and appropriate reviews |
| Relying solely on field names | Misses sensitive prose inside "notes" | Combine content, owner, schema, and lineage |
| Raising thresholds just to cut alerts | FNs climb untracked | Choose by risk and recall |
| Assuming all unlabeled fields are PUBLIC | New fields export out of scope | Safe defaults and reviews |
| Labeling right without enforcing policy | APIs/SQL/logs still emit raw data | Field allowlists, authorization, testing |
| Fixing scanner without tracing copies | Data already spread via logs, BI, partners | Audit lineage and downstream |
| Pasting real secrets into bug tickets | Spawns new copies during FN fixes | Redaction and separate evidence permissions |
| Keeping detected data indefinitely for "debug" | Overcollection and broken retention | Purpose-based minimization and deletion |
| Running models with zero review | Errors/exceptions lack accountable owners | Risk-based human review |
| Eliminating FNR by labeling everything sensitive | High FP, loses signal, blocks real needs | Improve detectors and layer controls |
| Forgetting data/category drift | Labels go stale after schema/workflow edits | Re-scan, version, change triggers |
| Reporting FNR=0 with 0 test positives | Misapplies formula | Report N/A; add proper samples |

## 18. Practical exercise: detecting and handling FNs in a data system

An application has four streams:

1. **Order DB:** email, delivery address, order status columns.
2. **Support:** free-text ticket bodies and attachments.
3. **Observability:** API logs holding metadata and some request bodies.
4. **Analytics:** regional summary datasets and analysis notebooks.

Automated scanners inspect only databases and CSVs. In a reviewer-verified test set with **150 positives** and **850 negatives**, the scanner scores **TP=120, FN=30, FP=40, TN=810**.

Additionally, a scanned file in support goes unread due to unsupported format. The reporting team wants to treat all unlabeled fields as **PUBLIC** to speed up BI integration.

### 18.1. Requirements

1. Compute recall, FNR, precision, specificity, FPR, and accuracy from the confusion matrix.
2. Explain why the unscanned image file **cannot count as TN**.
3. Distinguish an FN in support messages from lacking a connector for scanned files.
4. Give two examples why missing labels must never default to PUBLIC.
5. Design checks on **predicted negatives** to uncover missed sensitive data.
6. Build a risk matrix for logs, support, BI, and staging if metadata is wrong.
7. Propose 4–6 risk-reduction controls **not wholly reliant on classifiers**.
8. Outline response steps if an active credential surfaces in logs.
9. Write two regression tests and one export-policy test.
10. Describe how to re-evaluate once detectors add PDF/image support or schemas change.

### 18.2. Metric solution guide

Total = 120 + 30 + 40 + 810 = **1,000**.

| Metric | Calculation | Result |
|---|---:|---:|
| **Recall** | 120 / (120 + 30) | **80%** |
| **FNR** | 30 / (120 + 30) | **20%** |
| **Precision** | 120 / (120 + 40) | **75%** |
| **Specificity** | 810 / (810 + 40) | **≈95.29%** |
| **FPR** | 40 / (810 + 40) | **≈4.71%** |
| **Accuracy** | (120 + 810) / 1,000 | **93%** |

Even at **93% accuracy**, the system missed **20% of positives in the test set**. These numbers apply to the defined evaluation set; never extrapolate directly as full production FNR.

**Unscanned file:** mark **UNSCANNED/UNSUPPORTED_FORMAT**, require review, and control exports. Never count it as evidence of a "correct negative prediction."

### 18.3. Risk-reduction suggestions

| Stream | Action |
|---|---|
| **Support** | Default restrictions on unreviewed free text/files; per-ticket access; avoid needless raw note exports |
| **Logging** | Prohibit unnecessary tokens, credentials, raw bodies; sanitize and audit log sinks |
| **Analytics** | Field allowlists and aggregates; deny BI raw free-text reads |
| **Staging/Test** | Synthetic data and provenance checks; governed production exceptions |
| **Catalog** | Missing or conflicting labels → NEEDS_REVIEW, never default PUBLIC |
| **Detector** | Expand coverage, audit negatives, add regressions, track per-category FNR |

If an **active credential surfaces in logs**, prioritize **disabling/rotating per workflow**, scoping access and copies, fixing logging, and retesting; merely labeling logs HIGHLY_SENSITIVE fails to neutralize live credentials.

### 18.4. Illustrative tests

~~~text
GIVEN controlled synthetic free-text contains an address variation
WHEN  sensitive-data classifier runs
THEN  expected category is detected
OR    asset enters restricted manual review according to policy

GIVEN an unsupported document format is encountered
WHEN  inventory scan runs
THEN  coverage_state = UNSCANNED
AND   classification_state is not APPROVED_PUBLIC

GIVEN analytics purpose only needs regional order counts
WHEN  reporting job exports data
THEN  output excludes raw email, shipping address and support notes
AND   export respects recipient field allowlist
~~~

To certify improved quality, re-run on ground-truth sets and verify copies that received data prior to the fix.

## 19. False negative control implementation checklist

- [ ] Defined evaluated categories, sample units, and positive/negative rules.
- [ ] Maintained confusion matrices, recall/FNR, and precision/FPR per key category.
- [ ] Avoided single-metric accuracy reliance, especially on rare sensitive data.
- [ ] Maintained ground truth and adjudication workflows for hard cases.
- [ ] Test suites cover common formats, hard contexts, languages, and schema shifts.
- [ ] Planned audits of **predicted negative** samples, not just flagged alerts.
- [ ] Tracked coverage across sources, file types, timestamps, and new assets.
- [ ] Separated **detector FNs**, **coverage gaps**, **label-approval errors**, and **policy enforcement failures**.
- [ ] Unknown/unsupported/unreviewed items never become PUBLIC automatically.
- [ ] Thresholds chosen by impact and FN/FP costs, verified empirically.
- [ ] Independent minimization controls exist: API/event allowlists, roles, record scope, masking.
- [ ] Logs, traces, queues, BI, exports, backups, and tests mapped in data inventory.
- [ ] Sensitive data in source code or fixtures handled by type, not merely higher labels.
- [ ] Lineage and copy-audit workflows exist when FNs occur.
- [ ] Retention/deletion enforced and verified by purpose, not merely stored as metadata.
- [ ] Exposed secrets revoked/rotated appropriately, not merely reclassified.
- [ ] Regression tests built from resolved FNs and re-evaluated on model/schema/source changes.
- [ ] Each finding records owner, severity, decision, evidence, and review timestamp.
- [ ] Never report FNR=0 when test positives equal zero or verification is lacking.
- [ ] Explicitly reported sampling limits, coverage gaps, and residual risk.

**Key takeaway:** A **false negative** in automated classification occurs when **data truly needing detection is predicted negative**, raising the risk of under-protection. Controlling FNs requires **defining ground truth, measuring recall/FNR, auditing negative samples, governing unscanned zones, detecting drift, and deploying layered defenses**. Good classifiers aid decisions; **data minimization, processing purpose, field allowlists, permissions, masking, retention, deletion, and copy audits** limit damage when classifiers inevitably err.
