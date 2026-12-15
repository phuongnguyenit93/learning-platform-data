# Sensitive data discovery rate

## 1. What is Sensitive data discovery rate?

**Sensitive data discovery rate** is a metric measuring **the degree to which a system finds assets, fields, or copies containing sensitive data** within a defined scope and time window. This metric helps an organization understand **where data needing classification, protection, collection reduction, or lifecycle handling is appearing**, especially as data flows across undeclared locations such as object storage, logs, developer environments, ticket attachments, queues, AI context, and third-party services.

However, "discovery rate" **has no single standardized formula across every product or organization**. Dashboard designers must explicitly state **whether they are measuring new discoveries, the proportion of scanned samples containing sensitive data, finding generation speed, or progress identifying unclassified assets**. Using one metric name without specifying **counting unit, numerator, denominator, eligible population, observation scope, timestamp, and verification conditions** invites misinterpretation.

This lesson adopts a **primary operational definition**: **the proportion of data assets newly verified as sensitive among eligible assets successfully inspected during the period**, where **new-to-catalog** is determined by a trusted registry and deduplication rules. Variants such as **verified sensitive prevalence**, **raw candidate yield**, and **discovery velocity** are reported separately; never swap formulas while keeping the same name.

The lesson **"Sensitive data discovery rate"**, in the **Metrics** chapter, is part of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, where learners design policies for **data classification and minimization**, from **inventory, sensitivity labeling, purpose definition, and sharing scope** to **masking, collection restriction, retention, deletion, and protection of logs, copies, and test data across the full lifecycle**. Discovery metrics are not just for security dashboards: they serve as signals to **prevent sensitive data from entering unneeded locations and verify policy effectiveness over time**.

**First principle:** a low discovery rate **does not automatically prove a system holds little sensitive data**. It could mean data was properly cleaned up, the catalog stabilized, scanners lack coverage, rules are broken, metadata is unreadable, or the inventory misses many sources. Always read discovery rate alongside **coverage, freshness, validation quality, unknowns, risk severity, and remediation outcomes**.

### Learning outcomes

After this lesson, learners can:

1. Define **sensitive asset**, **candidate finding**, **verified finding**, **newly discovered asset**, and **in-scope eligible scan**.
2. Accurately compute **sensitive data discovery rate** with explicit numerator, denominator, dedup keys, and time windows.
3. Distinguish **discovery rate, sensitive prevalence, precision, recall, coverage, freshness, risk-weighted findings, and remediation rate**.
4. Build a **data inventory/taxonomy** for PII, financial, identity, credentials, confidential business data, and derived linkable data.
5. Explain the impact of **sampling, classifiers, OCR, regex, encrypted assets, schema drift, and false positives/negatives**.
6. Avoid **double-counting findings**, hiding UNKNOWN data, or turning detection counts into perverse KPI competitions.
7. Design multi-source monitoring across **DBs, APIs, files, logs, streams, backups, AI/RAG, CI/test, and SaaS**.
8. Build **policy-as-code, SQL, pseudocode, and audit evidence** to compute verifiable, reproducible metrics.
9. Design **dashboards and alerts** with context on sensitivity, storage location, owner, purpose, and lifecycle.
10. Connect metrics to **classification, minimization, masking, retention, deletion, and access control**.
11. Build **negative/positive tests**, analyze edge cases, and propose rollouts that curb shadow workflows.
12. Solve case studies and practical exercises using explicitly declared assumptions.

## 2. Counting unit: asset, record, field, object, copy, or finding?

A major error is adding **regex-matched fields** to **files** and calling the sum a discovery rate. Choose a clear **canonical counting unit**.

| Unit | Example | Meaning | Interpretation risk |
| --- | --- | --- | --- |
| **Data asset** | An SQL table, collection, bucket prefix, or owned dataset | Governance target | One table can hold a billion records |
| **Field/column** | `email`, `phone`, `identity_document_ref` | Schema classification breadth | Does not show how much real data appears |
| **Record/row** | A customer profile | Sensitive record density | Difficult/unlawful to scan everything |
| **Object/file** | PDF, CSV, image, or blob | Specific copy needing lifecycle | File sizes and contents vary |
| **Event/message** | Kafka order event | Data movement in stream | Retries create duplicates |
| **Copy instance** | Snapshot, DLQ, search document, vector chunk | Exposure/retention | One source spawns many copies |
| **Finding** | One pattern match by a detector | Detection signal | Easily duplicated and false-positive prone |
| **Canonical subject** | A customer/learner | Rights/impact | A subject spans many records; privacy risks |
| **Scanner execution** | One scan run on an asset | Scanner operations | Re-scanning does not mean a new asset |

### 2.1. Default definition in this lesson

For the **primary KPI**, the unit is a **unique canonical data asset with an explicit scope** successfully inspected once during the period. For **copy-level dashboards**, use a separate KPI: **unique discovered sensitive copy instances**. Never add those two ratios directly.

### 2.2. Canonical identity must be stable

Keys can rely on **trusted tenant/project + store/account + asset identifier + dataset lineage/version** per policy, not on mutable **display filenames** or raw customer emails. If a file is renamed, the KPI must decide whether it is **same asset moved** or **new copy** via provenance, without inflating new discoveries.

### 2.3. Copy differs from finding

A PDF with 25 email matches and one ID scan can count as **1 sensitive file**, **26 candidate matches**, **2 field categories**, and **1 source-to-copy artifact**. Counting "26 sensitive assets" is wrong. Supplemental metrics are useful under distinct labels.

### 2.4. Asset definitions must serve governance

A multi-project bucket should not be treated as one asset if it holds thousands of datasets with distinct owners/purposes/retentions. Conversely, each object version need not be a new asset in the business catalog KPI, yet should be tracked as a **copy instance** for retention/deletion evaluation.

## 3. What data is classified as sensitive?

**Sensitive data** in an enterprise can extend beyond **PII**. Each organization defines its taxonomy by law, contract, IP, security risk, and data usage context.

| Category | Examples | Why discovery is needed |
| --- | --- | --- |
| Personal identifiers/contact | Email, phone, address, full name in context | Privacy/linkability |
| Government/identity evidence | Identity number, passport/scan, verified ID | Identity misuse |
| Financial/payment | Account details, card-related data, invoices | Regulated, loss/fraud |
| Authentication secrets | API key, refresh token, password/private key | Credential compromise |
| Health/special-category | Diagnoses, disability data in context | High sensitivity |
| Employee/HR | Salary, performance, disciplinary records | Confidentiality/privacy |
| Customer support free text | Chat logs, screenshots, attachments | Hidden PII/secrets |
| Business confidential | Source code, formulas, commercial terms | IP/business risks |
| Operational metadata | Device IDs, URL paths, correlation IDs | Potentially linkable |
| Pseudonymous identifiers | Hashed email, tokenized customer ref | Re-identification |
| AI-derived | Embeddings, model summaries, tool context | Source linkage/inference |
| Audit/forensics | Security incident artifacts, access logs | Sensitive purpose/retention |
| Unknown/unscannable | Encrypted archives, unsupported media | Insufficient clean evidence |

### 3.1. Labels differ from categories

An illustrative taxonomy includes **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN**. **Category** explains what kind of data it is; **label** expresses the protection level under policy. One dataset can have multiple categories; the effective label usually depends on **category, context, access, aggregation, and combination risk**.

### 3.2. Match does not equal verified category

A regex matching a 10-digit string does not confirm it is a real identity number. Require **context, appropriate format/validation, data source, schema metadata, and authorized sampled review**. Never paste raw matched values into shared dashboards or reports.

### 3.3. False negatives are harder to see than false positives

If a classifier misses a passport image because OCR failed, discovery KPIs drop while risk does not. Hence pair detection counts with **quality benchmarks** and **UNKNOWN/unscannable coverage**.

### 3.4. Labels on derivatives

Embeddings, masked IDs, and exports can remain sensitive if still re-identifiable or linkable to sources. Scanners need **lineage/context-aware rules**, rather than treating every transformed output as PUBLIC.

## 4. Mathematical definitions of core metrics

Notation for observation window **W** and scope **S**:

- **U** = number of unique eligible inventoried assets in scope at evaluation time; includes unscanned or UNKNOWN assets.
- **E** = number of unique assets in U **successfully inspected** by scanners per contract (supported method, authorized access, freshness, and complete evaluation status) in W.
- **C** = number of unique assets with at least one **candidate sensitive finding**.
- **V** = number of unique assets **verified to contain sensitive data** in E.
- **N** = number of unique assets in V newly confirmed sensitive by the catalog in W (new-to-catalog); excludes previously confirmed assets merely re-scanned.
- **F** = number of assets attempted where scanning failed, lacked permissions, or could not inspect content.
- **I** = assets not yet attempted in W or queued.
- **T** = number of individual candidate **findings** sent to validation, and **TP** = findings confirmed true positive; pending findings must not automatically count as false.
- **B** = total verified sensitive findings on an independent **ground-truth benchmark**, and **D** = benchmark positives caught by the scanner.

In an example with disjoint sets U, E, F, I: **U = E + F + I**, though in practice an asset may have multiple attempts; classify solely by **final effective state** for the evaluation window to prevent double-counting.

### 4.1. New discovery rate — primary definition

\[
\operatorname{SDDR}_{new}(W,S)=\frac{N}{E}\times100\%.
\]

Read as: **Out of 100 unique eligible assets successfully inspected this period, how many were newly verified as containing sensitive data?** If E equals 0, the metric is **N/A**, not 0%.

### 4.2. Sensitive prevalence within inspected scope

\[
\operatorname{VerifiedSensitivePrevalence}=\frac{V}{E}\times100\%.
\]

This is **prevalence within the inspected set**, not an enterprise-wide estimate when sampling/scanner access is biased. V includes **both previously known and newly discovered**, not just N.

### 4.3. Scan coverage

\[
\operatorname{ScanCoverage}=\frac{E}{U}\times100\%.
\]

Pair with **freshness-conditioned coverage** and report F/I/UNKNOWN. 100% across sources that happen to have connectors does not prove coverage of uninventoried sources.

### 4.4. Candidate yield and validation precision

\[
\operatorname{CandidateAssetYield}=\frac{C}{E}\times100\%;
\qquad
\operatorname{FindingPrecision}=\frac{TP}{T_{reviewed}}\times100\%.
\]

Here precision is measured over **reviewed candidate findings**, not automatically the full pipeline if validation only inspects convenient samples. If many cases are pending, report **review coverage and selection bias** separately.

### 4.5. Benchmark recall

\[
\operatorname{BenchmarkRecall}=\frac{D}{B}\times100\%.
\]

Ground truth must include **missed positives** (e.g., PDFs/OCR/nested JSON/coded secrets), never taking scanner output itself as truth. Recall applies strictly to the **tested benchmark/strata**, without claiming enterprise-wide detection rate for all real production sensitive data.

### 4.6. Discovery velocity

\[
\operatorname{DiscoveryVelocity}=\frac{N}{\text{observed days in }W}.
\]

Measuring **newly confirmed assets/day** helps track workload, though it is sensitive to scan cadence, source onboarding, and taxonomy changes.

## 5. Calculation example with an honest denominator

Suppose in one week an organization has **1,200 unique inventoried in-scope assets**:

| Observation status | Assets |
| --- | ---: |
| Successfully inspected with accepted visibility (**E**) | 900 |
| Scan failed/unreadable/lacking permissions (**F**) | 120 |
| Not yet scanned in period (**I**) | 180 |
| **Total in-scope inventoried (U)** | **1,200** |

Among the **900** successfully inspected assets: **240** receive candidate sensitive flags; after validation, **180** are genuinely sensitive (**V**), of which **36** are newly confirmed by the catalog (**N**) and **144** were already known sensitive; **60** candidates are false positives in this example (assuming all 240 were reviewed). True positives in undiscovered sources **cannot be known from these numbers alone**.

### 5.1. Results

| KPI | Calculation | Value |
| --- | --- | ---: |
| **New verified sensitive discovery rate** | 36 / 900 | **4.0%** |
| Verified sensitive prevalence among scanned assets | 180 / 900 | **20.0%** |
| Candidate asset yield | 240 / 900 | **26.7%** |
| Asset-level candidate precision on fully reviewed sample | 180 / 240 | **75.0%** |
| Successful scan coverage | 900 / 1,200 | **75.0%** |
| Failed/unscannable share | 120 / 1,200 | **10.0%** |
| Unattempted share | 180 / 1,200 | **15.0%** |
| Discovery velocity (7 days) | 36 / 7 | **≈ 5.14 assets/day** |

**Note:** 180/240 is **asset-level candidate precision** assuming all candidates were reviewed without ambiguity. It is not finding-level precision when an asset has multiple matches. Never label 4.0% as "only 4% of company data is sensitive," because the denominator is only **900 scanned assets** and the numerator is only **new-to-catalog**.

### 5.2. Recall cannot be inferred from 240 candidates

If an **independent benchmark** of 100 verified sensitive fixtures across formats sees 85 detected by the scanner, benchmark recall = **85%** on that benchmark. That does not mean 15% of production assets are missed or true recall equals 85% if the test set is unrepresentative.

### 5.3. When 300 assets go unobserved

**F+I = 300** must appear on the dashboard. Do not turn 36/1,200 into the "primary discovery rate" if the metric is defined over **successfully inspected**; equally, do not drop those 300 assets from **coverage KPIs and risk reviews**. You may add **new verified assets / all inventoried** (36/1,200 = 3%) under a **distinct name** like inventory-normalized discovery, without replacing the standard metric.

### 5.4. Why can discovery rate drop as a system improves?

Once the catalog matures, **new-to-catalog** counts can shrink even with healthy scanners; meanwhile, remediation reduces real sensitive data in logs/dev files. To interpret trends, examine **newly onboarded assets, rescan share, coverage/freshness, benchmark recall, validated findings, and remediation** together.

## 6. "Discovery" differs from "exposure" and "violation"

A sensitive finding is not automatically a violation; holding sensitive data in an authorized location with valid purpose/retention/access is normal. Discovery is **identifying data**, not judging legality.

| State | Meaning | Action |
| --- | --- | --- |
| DISCOVERY_CANDIDATE | Detector saw a signal | Validate/context |
| VERIFIED_SENSITIVE | Has category/label/source evidence | Register/controls |
| NEW_TO_CATALOG | First verified in catalog | Count toward period N |
| KNOWN_SENSITIVE | Previously verified | Do not recount in N |
| POLICY_ALLOWED | Asset has valid purpose/access/retention | Monitor |
| MISPLACED_OR_OVERSHARED | Sensitive data in unpermitted location | Remediate/incident review |
| EXCESS_RETENTION | Exceeds approved schedule/hold rules | Restrict/dispose review |
| UNKNOWN_OR_UNSCANNABLE | Insufficient evidence | Quarantine/review/coverage |
| FALSE_POSITIVE | Review rejected sensitivity | Tune detector, keep safe evidence |
| DISPOSED_VERIFIED_IN_SCOPE | Copy handled with readback | Track remaining copies |

### 6.1. Do not set a goal of "discovery rate must equal 0"

If the target is reducing detections, teams may **disable scanners, shrink scope, rename fields, or scan less**. Manage **coverage, validation, risk reduction, minimization, and unresolved findings**, rather than rewarding seeing less data.

### 6.2. Risk findings require additional conditions

A customer email in a CRM may match purpose; that same email in a CI log, public AI prompt, export bucket, or developer screenshot may not. Risk = **category × location/access × purpose × retention × recipient × controls**, not pattern matching alone.

### 6.3. Discovery exists to drive controlled action

Use findings to **register owners, label assets, approve source handling, minimize fields, block new exports, mask logs, clean up copies, and verify deletion/retention**. The dashboard is not the end goal.

## 7. Scope and sample frame: where does the denominator come from?

Before computing E/U, define **asset population rules**. "Has a connector" often differs from **what actually exists across enterprise infrastructure and services**.

### 7.1. Scope layers

1. **Enterprise known estate:** known databases, buckets, repos, brokers, SaaS, CI, AI, logs.
2. **In-scope monitored asset types:** per agreed governance/purpose/law.
3. **Eligible asset population U:** unique assets eligible/intended for inspection in the period by definition, including unsupported ones if in scope.
4. **Attempted assets:** scanner scheduled/invoked.
5. **Successfully inspected E:** scan meets method, permission, and freshness/coverage thresholds.
6. **Reviewed candidates:** underwent appropriate validation.
7. **Confirmed sensitive:** supported by accepted confidence evidence.

### 7.2. Unknowns outside the inventory must be acknowledged

You cannot construct a denominator of **all unknown assets**. When cloud discovery finds 300 buckets/collections missing from the registry, U must be **updated and versioned**, alongside **inventory completeness confidence**. Never claim 100% enterprise coverage based solely on assets known to one connector.

### 7.3. Eligible does not mean "readable by scanner"

If an object is encrypted, uses an unsupported format, or lacks permissions, the asset remains in-scope in U when policy requires inspection. It falls into **F/UNKNOWN**, never silently dropped from the denominator just to boost ScanCoverage.

### 7.4. Scope changes over time

Onboarding a new cloud provider, SaaS, AI knowledge base, or log archive changes U, making discovery rate and coverage fluctuate. Dashboards must record **scope versions, onboarding events, source counts, asset class mix, and method changes** to avoid comparing non-comparable weeks.

## 8. Deduplication and "newly discovered" with provenance

One sensitive customer record can travel across **source DB → Kafka → DLQ → search → BI → AI index → backup**. Counting must reflect both **distinct source assets** and **distinct risky copies**, without turning one subject into seven "new users."

### 8.1. Two required identifiers

- **Canonical source asset ref:** identifier of the known business source/dataset.
- **Copy instance ref:** identifier of a specific copy by store, recipient, location, version, and owner.

A record whose source is known, found in a **newly discovered unapproved DLQ copy**, is a **new sensitive copy discovery**, not a **new source asset discovery**.

### 8.2. New-to-catalog requires temporal comparison

An asset is "new" when it **had no verified sensitive state in the catalog before the period start** and becomes verified during the period; not every time a re-scan returns positive. For already-known assets gaining a **new category** (e.g., adding `identity_document`), track **new category discovery** separately.

### 8.3. Rename/move/version

If an asset changes folder/name while lineage and identity remain intact, govern it as an **asset move** or **new copy** depending on semantics. A versioned object may be a new copy instance for lifecycle checks without becoming a new business dataset. Record **resolution strategy** and confidence.

### 8.4. Multiple detectors

Regex, ML, schema classifiers, and OCR all flagging one field do not create four verified sensitive assets. Use **finding groups/normalized category and asset refs**; retain detector-level matches for quality analysis without multiplying the numerator.

## 9. Time windows: event time, scan time, and validation time

Discovery spans multiple timestamps: asset created, scanner observed, candidate emitted, reviewer confirmed, catalog updated, ticket opened, and remediation completed. Picking the wrong clock causes "this week's discoveries" to shift as backlogs clear.

### 9.1. Which timestamp anchors the metric?

In this lesson, **new discovery** is attributed to the period of **`first_verified_at` in UTC**, with explicit **as-of cutoffs** and revision rules. Candidates awaiting review must not count as verified in the prior period just to look good.

### 9.2. Late-arriving validation

If scanned in Week 1 and verified in Week 2, Week 2's count increases. Another dashboard might restate Week 1 by event time; pick **one versioned convention** and show validation lag. Never mix two conventions on the same chart.

### 9.3. Scan cadence bias

A service scanned hourly detects faster than one scanned monthly. When comparing business units, normalizing by **E scanned unique assets** does not eliminate all onboarding and review-delay bias. Pair with **coverage, time-to-detect, and stratification**.

### 9.4. Freshness

An asset successfully scanned last year does not automatically count in E this month if policy requires a current scan. Enforce **risk/category/asset-type freshness windows**, tracking pending/stale separately.

## 10. Multi-layer discovery architecture

No single detector sees all data. Discovery architecture must combine **schema metadata, authorized content inspection, classification labels, behavior/network events, and lineage**.

~~~mermaid
flowchart TD
    ESTATE[Assets: DB, files, logs, queue, AI, SaaS, backups] --> INV[Trusted inventory and scope registry]
    INV --> PLAN[Scan plan: methods, permissions, freshness]
    PLAN --> SCHEMA[Schema, catalog, labels]
    PLAN --> CONTENT[Scoped regex, ML, OCR, format inspection]
    PLAN --> EVENTS[Data-flow/access/copy events]
    SCHEMA --> NORM[Normalize candidates per asset/category]
    CONTENT --> NORM
    EVENTS --> NORM
    NORM --> VALIDATE[Automated validation and human review]
    VALIDATE -->|Verified| CATALOG[Versioned sensitive data catalog]
    VALIDATE -->|False| TUNE[Detector tuning]
    VALIDATE -->|Unknown| UNKNOWN[Coverage and uncertainty ledger]
    CATALOG --> METRIC[SDDR new, prevalence, coverage and quality]
    UNKNOWN --> METRIC
    METRIC --> ACTION[Owner: label, minimize, mask, restrict or dispose]
    ACTION --> VERIFY[Observed remediation and source-copy reconciliation]
~~~

### 10.1. Schema inspection

DB column names, OpenAPI/JSON Schema, Protobuf, and event contracts suggest categories yet **do not verify every row value**. Use category annotations with provenance, schema evolution checks, and validation when new categories appear.

### 10.2. Content inspection

Regexes for contact/secret shapes, format validators, ML entity extraction, and OCR help detect unstructured data. Enforce **scoped sampling, permissions, no raw payload telemetry, and low-risk execution**; never scan all personal data and copy it indiscriminately into a monitoring lake.

### 10.3. Flow inspection

API gateways, broker events, DLP egress, and SaaS share changes reveal **sensitive data moving to new places** even when sources are already classified. Policies must map **verified destinations, purposes, recipients, and copied field classes**, not just file content.

## 11. Data sources to measure and their limitations

| Source | Discovery method | Blind spots / caveats |
| --- | --- | --- |
| Relational DB | Schema + safe sampling + owner labels | JSON, binary, RLS, views |
| NoSQL | Document paths, typed inference | Schema drift, nested arrays |
| Object storage | Inventory + file metadata + restricted content/OCR | Noncurrent versions, encrypted archives |
| Data lake/warehouse | Table partitions, metadata, samples | Historical copies, long-tail files |
| Kafka/broker | Schema registry + sampled payload/headers | DLQs, retries, compacted history |
| Logs/SIEM | Structured event schemas + safe pattern checks | Pre-redaction collector copies |
| Search index | Mappings/doc metadata | Stale/derived source copies |
| Redis/cache | Key schemas + selected safe inspection | Short TTLs and volatile keys |
| API exports | Contract fields, egress events | Direct SDK/service bypasses |
| Git/CI | Secret/fixture scanning | Git history, LFS, artifacts |
| Developer endpoints | Approved managed workspace scanning | BYOD, local history, sync |
| SaaS/CRM | Connector metadata, provider attestations | Effective tenants/subprocessors |
| AI/RAG | Prompt/tool schemas, vector metadata/source lineage | Provider logs, memorization, encrypted context |
| Backup/DR | Snapshot inventory, restore-test scope | Historical encrypted copies |
| Images/audio/PDF | OCR/transcription in approved environments | Languages, low quality, unsupported formats |

### 11.1. Asset class paired with method

A metadata scan of an S3 bucket verifies only **bucket existence, region, and object classes** — not that all file contents were inspected. `scan_status=SUCCESS` must bind **supported method/inspection depth**, never acting as a context-free boolean.

### 11.2. Do not use OCR output as ground truth

OCR has false negatives/positives, especially on blurry images, accented languages, watermarks, and rotated pages. Flag **confidence, supported languages, and inspection failures**, and run risk-based sample reviews.

### 11.3. Scanning must not leak data

DLP detectors can inadvertently log **matched tokens/raw PII** for debugging. Log **match class, count bucket, safe asset ref, and rule version**; store raw excerpts, if strictly necessary, only in a restricted evidence store with explicit purpose/retention.

## 12. Data lineage, purpose, and label propagation

Discovery rate is useful only when findings connect to **owners and remediation capability**. An unowned file containing PII leaves unclear whether to keep, delete, mask, or restrict it.

### 12.1. Field-to-copy lineage

An email field captured from a form can flow into **DBs, search, support events, message keys, SIEM URLs, data warehouses, AI prompts, and backups**. Discovery should create **source → copy edges, parent versions, recipients, categories, and purposes** in the inventory.

### 12.2. Category propagation is not permanent inference

A derived aggregate can be less sensitive than its source if handled properly; a full-entity log can carry identical risk. Derivative categories require **verified transformations, re-identification reviews, and context** — never auto-downgrade because a file is named `summary`.

### 12.3. Source-of-truth labels

Client-supplied `classification=PUBLIC` is insufficient. Rely on a trusted data catalog, approved labeling owners, validated schemas/versions, and classification evidence. A mismatch between actual content and declared label is a separate **misclassification finding**.

### 12.4. Sensitive data discovery is an input to minimization

When customer phone numbers appear in `ShipmentStatusChanged` events, the next questions are: does the recipient need phone, did the user authorize the purpose, can the field be dropped/tokenized, and what is the message copy retention? KPIs must connect to **business remediation**, not just "PII found count."

## 13. Asset scope, exclusions, and UNKNOWN states

A measurement program must clearly separate **approved exclusions** from **uninspected gaps**, because the two are not alike.

### 13.1. Justified exclusions

A public website asset may sit outside **sensitive discovery scans** if verified under policy to hold no user data. Exclusions require **owner, rationale, scope version, reevaluation triggers, and evidence**. Never let teams exclude folders simply because scanners find too much PII there.

### 13.2. UNKNOWN is not excluded

Encrypted files that cannot be inspected, unknown media, connectors missing permissions, or offline endpoints remain in-scope yet **unobserved/unsupported**. Report **UNKNOWN/FAILED**, assign an owner and review deadline; exclude from successful E and keep in U.

### 13.3. Missing owner does not make an asset clean

An unowned bucket may hold personal data; root cause might be shadow SaaS or legacy exports. Inventory/reconciliation must flag **unowned asset at-risk** and establish source/purpose/recipients prior to remediation.

### 13.4. Quarantine before inspecting

An unknown risky unstructured file must be inspected in an **approved isolated environment** when required — never downloaded to a laptop or uploaded to an external web tool just because the primary classifier couldn't read it.

## 14. Precision, recall, and detector quality calibration

A scanner may emit many findings that are mostly wrong, or few findings because it misses real data. **Discovery rate must never be read alone**; pair it with detection quality metrics.

### 14.1. Confusion matrix on an independent benchmark

| Ground truth / scanner | Predicted sensitive | Predicted not sensitive |
| --- | ---: | ---: |
| **Actually sensitive** | TP — true positives | FN — false negatives |
| **Actually non-sensitive** | FP — false positives | TN — true negatives |

From this table:

- **Precision = TP/(TP+FP):** share of sensitive predictions that are accurate on the ground-truth set.
- **Recall = TP/(TP+FN):** share of known sensitive assets in the benchmark caught by the scanner.
- **Specificity = TN/(TN+FP):** share of non-sensitive items not falsely flagged.
- **F1 = 2×Precision×Recall/(Precision+Recall):** an illustrative balance, not a substitute for evaluating the cost of missed RESTRICTED findings.

Metrics must yield **N/A when denominator is 0**. With multiple categories and matches per asset, define the confusion matrix at **asset-level, field-level, or finding-level** first.

### 14.2. Reviewed-subset precision is not overall precision

If reviewers only check high-confidence candidates, 95% precision there does not apply to unreviewed low-confidence candidates. Estimating pipeline-wide precision requires **stratified sampling, selection weighting, and confidence intervals** where valid.

### 14.3. Recall from test fixtures has limits

A benchmark containing sample emails and credit-card shapes can yield high recall while missing **rare Vietnamese names, unstructured support notes, obfuscated tokens, OCR PDFs, image text, nested JSON, compressed archives, and multi-language or encrypted files**. Maintain a **versioned test suite + production-safe adjudicated samples** with strict access limits.

### 14.4. When to prioritize recall?

For **valid authentication secrets or identity documents in unauthorized places**, missed positives carry severe impact; tune rules/thresholds to favor recall and route extra false positives to review. Never use one uniform threshold across every label/category.

### 14.5. Quality drift

A new model version, schema field rename, localization change, or source API format change can degrade precision/recall. Track **detector version, category, source, language, confidence bin, and calibration results**, not just monthly finding totals.

## 15. Ground truth quality control

"Verified" requires standards, not merely a reviewer clicking **Confirm**.

### 15.1. Acceptable verification evidence

- **Trusted schema/owner classification** with explicit, validated metadata.
- **Secure content evidence** inspected by an authorized reviewer in a restricted store, without exporting raw values to reports.
- **Format-aware validation** of the category, handling edge cases.
- **Approved lineage** from a classified source when transformations preserve effective category.
- **Review decision** with actor/role, category, reason code, timestamp, and policy/detector version.
- **Disagreement resolution** or sampled second-review for high-risk findings.

### 15.2. Do not put raw strings into the evidence store

A decision "contains valid API key" need not store the secret itself. Store **safe asset ref, secret detector class, confirmation reason, key owner status, and incident ref if needed**, with evidence access and retention controls. When manual inspection of patterns is necessary, perform it inside a **restricted review tool**.

### 15.3. Re-evaluate when sources change

A column once holding fake test phone numbers may later hold real phones, or a notes field may gain new content. Verification state must bind **asset/source version and observation window**, never acting as a permanent claim that data is non-sensitive.

### 15.4. Challenge labels and disagreement

For ambiguous cases, never force reviewers into artificial agreement for KPIs. Record **PENDING_ADJUDICATION/UNKNOWN**, escalate per policy, and run review calibration rather than flipping to true negative at deadline.

## 16. Sampling, census, and selection bias

When assets/records are large, organizations may scan **all metadata** while **content-sampling**. This introduces **uncertainty** that must be reported separately.

### 16.1. Separate "asset inspected" from "content exhaustively scanned"

A DB table whose schema and 1,000/100M rows were checked is **sampled**, not exhaustively inspected. If the scan contract requires only schema/sampling to classify, E counts as inspected under **method-specific policy**, yet must record **inspection depth, sampling fraction, and blind spots**. Never write "all records scanned."

### 16.2. Random sampling is not always representative

New rows/hot partitions can hold different categories than history; free text hides rare secrets; DLQs have few messages yet are 100% sensitive. Use **stratified sampling by source, tenant, field type, time partition, language, data owner, new schema, and severity**, plus **targeted high-risk inspections**.

### 16.3. Selection probability

When extrapolating prevalence, samples need explicit **inclusion probabilities**; do not find 20 sensitive assets in the top-risk 100 and claim 20% across the entire estate. Report **observed prevalence by stratum** or model assumptions/confidence bands.

### 16.4. Changes in sample frame

After onboarding a sensitive source, a discovery spike may reflect **new coverage** rather than business creating more PII. Separate **new scope vs same-scope recurring scans** to support apples-to-apples cohort comparisons.

### 16.5. Sampling and privacy

Content inspection on real records must obey **purpose/need-to-know**, minimal excerpts, restricted executors, and no raw scanner logs. Use **synthetic fixtures** to test classifier quality, reserving production sample reviews strictly for approved cases.

## 17. Detector design: regex, ML, context, OCR, and structured rules

A detector should emit **candidate category, source ref, field/path class, confidence, method/version, and safe reason**, avoiding returning raw matched values in general outputs.

### 17.1. Regex/format validators

Regexes excel at **email-like strings, token patterns, account formats, and checksummed identifiers**. Yet they produce false positives on fake test data or random IDs, and false negatives on encoding, whitespace, or Unicode obfuscation. Combine with **validations and context labels**.

### 17.2. Entity recognition and ML

NER/ML can detect **person names, addresses, health-related text, and financial phrases** in context. Monitor **model language coverage, thresholds, confidence calibration, data processing locations/retention, and model version drift**.

### 17.3. OCR/unstructured media

Images, scans, PDFs, audio transcriptions, and office docs carry multiple payload layers. A scanned PDF needs **rendering/OCR, embedded metadata/attachments, and file format inspection** under proper authorization. "OCR no match" is not clean if image decoding failed or the file is password-protected.

### 17.4. Source/schema-aware discovery

Column names like `student_id`, `case_notes`, `token_value` and data contract annotations aid contextual classification. For nested JSON/Avro/Protobuf/GraphQL, inspect **unknown fields, maps, oneofs, headers, tracing baggage, and schema evolution**, not just top-level fields.

### 17.5. Semantic/relationship-based findings

A field `risk_flag` or `health_eligibility` can be sensitive by inference despite matching no regex. Here **data owner review, semantic category registries, downstream purpose, and relationships** matter more than pattern frequency.

## 18. Monitoring the scan pipeline and evidence states

To calculate accurately, the pipeline must separate **scan attempt, scan success, finding candidate, validation, catalog write, and remediation**.

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> ELIGIBLE: scope and policy verified
    INVENTORIED --> UNKNOWN: no owner/source
    ELIGIBLE --> SCHEDULED
    SCHEDULED --> ATTEMPTED
    ATTEMPTED --> INSPECTED: supported method and fresh observation
    ATTEMPTED --> FAILED: auth/timeout/unsupported
    FAILED --> UNKNOWN: visibility gap
    INSPECTED --> NO_CANDIDATE
    INSPECTED --> CANDIDATE
    CANDIDATE --> VALIDATED_SENSITIVE: evidence confirmed
    CANDIDATE --> FALSE_POSITIVE: reviewed and rejected
    CANDIDATE --> PENDING: validation outstanding
    VALIDATED_SENSITIVE --> NEW_TO_CATALOG: no prior verified state
    VALIDATED_SENSITIVE --> KNOWN_SENSITIVE: prior verified
    NEW_TO_CATALOG --> REGISTERED
    KNOWN_SENSITIVE --> REGISTERED
    REGISTERED --> CONTROL_REVIEW
    CONTROL_REVIEW --> REMEDIATED_VERIFIED: scoped action and readback
    CONTROL_REVIEW --> PRESERVED_AUTHORIZED: policy permits
    CONTROL_REVIEW --> UNKNOWN: missing recipient evidence
~~~

### 18.1. Scan success requires a contract

Scanners must verify **supported method and target, correct tenant, authorized access, inspection depth, and complete result receipt**, not merely HTTP 200. If 100/100 API endpoints return success yet the connector only lists metadata without inspecting content, record **metadata-only**.

### 18.2. Re-scans must be idempotent

An asset with 10 completed scans must not count as 10 unique eligible assets E. Select the **latest valid observation in W** (or policy-defined window), retaining other attempts for scanner reliability metrics.

### 18.3. Validation delay must not drop candidates

If 10,000 candidates sit in the review queue, a low N does not prove scanners are weak; measure **time-to-verify, pending backlog age, validation capacity, and source priority**. Never auto-treat unreviewed candidates as negatives.

### 18.4. Catalog updates are a separate transaction

A validated finding whose catalog write failed must not be marked registered/controlled. Track **verified-awaiting-catalog** in a work queue; anchor primary N on **persisted verified catalog entries** for auditability, with reconciliation retries using stable idempotency keys.

## 19. Metrics for databases and structured sources

Relational/NoSQL assets have clear structure, yet **sensitive fields hide inside JSON, binaries, join combinations, and audit tables**.

### 19.1. Using schema and scoped content

- Collect **catalog/schema metadata**, nullability/types, and column-level labels.
- Apply **approved sampling strategies** for high-risk fields.
- Classify linkable **system-generated IDs**.
- Identify **multi-tenant joins, RLS permissions, and view materializations**.
- Locate **history/temporal tables, staging schemas, snapshots, and exports**.
- Store **field category evidence**, not raw SQL rows.

### 19.2. Asset-level vs column-level

A table with 80 columns where 3 are sensitive has asset-level prevalence "1 sensitive table" and column-level "3/80 sensitive columns in that table." Never compare one app's sensitive column ratio directly with another app's sensitive table ratio as the same metric.

### 19.3. JSON/BLOB blind spots

A `payload JSONB` column holding `identity_document` at a deep path goes unnoticed if scanners only inspect top-level schemas. Report **nested path inspection coverage** and effective categories.

### 19.4. Query access and operational impact

Scanning entire DBs directly risks load, privacy exposure, and replica lag. Use **read-only metadata, bounded query budgets, sampling, rate limits, and owner-approved windows**; never bypass production privacy controls just to obtain KPIs.

## 20. Logs, telemetry, CI, and developer copies

The discovery rate of sensitive data in **places where sensitive data should not exist** often matters more than total sensitive DB tables, because it signals unnecessary-copy risk.

### 20.1. Sensitive-in-log discovery

Check event schemas for **raw request bodies, SQL bind values, session cookies, bearer tokens, and emails in URLs/metric labels**. Do not ship all raw logs to a central discovery service: use **source-side sampling/redacted signals**, while auditing logging defaults and pre-redaction collectors.

### 20.2. Data in CI/repos

Scan **tracked/untracked paths where authorized, Git history/LFS, test fixtures, generated docs, build reports, screenshots, and artifact stores**. `.gitignore` only limits default commits; it does not protect files from IDEs, backups, or AI assistants.

### 20.3. Secrets follow a different workflow than PII

An active API key/refresh token found in a CI artifact requires **incident/revoke/rotate/access review**, not just incrementing a discovery KPI. If scanners write raw secrets into tickets, the scanner itself creates new risk.

### 20.4. Synthetic test fixtures

A file holding card-like or ID-like strings may be a synthetic marker. Verify **provenance and non-live values** rather than flagging every fake fixture as a false positive or treating every artifact named "test" as clean.

## 21. AI/RAG, SaaS, processors, and third-party copies

AI and SaaS proliferate hard-to-track copies such as **prompt traces, tool outputs, vector embeddings, cloud sync versions, support attachments, and provider backups**.

### 21.1. AI model inputs as a discovery surface

An agent tool query returns `CustomerEntity` with email, phone, and KYC reference, then sends it to the model. This is a **sensitive-in-AI-transfer finding**, even if the source DB was already classified. For primary KPIs, a known source asset does not add to N, yet **new destination copy instances** count in copy-discovery.

### 21.2. Embeddings are not guaranteed anonymous

Vectors and associated chunks can link back to sources/customers; discovery rules must rely on **source lineage, linkability, derived categories, and destination controls**. Zero regex matches on float vectors do not prove a vector store is non-sensitive.

### 21.3. Vendor observations and provider attestations

External providers may supply only **API inventories, contract evidence, audit reports, and deletion acknowledgments**, without byte-level inspection. Record **observed vs provider-attested vs unknown**, never pooling everything into content-inspected E.

### 21.4. Data residency and onward copies

Selecting a SaaS region does not automatically govern support access, control-plane logs, or cross-region backups. Third-party sensitive discovery requires **recipient/account/tenant, categories, jurisdictions, subprocessors, and retention**. Legal transfer review is a separate workflow; never infer compliance from detection.

### 21.5. Do not violate privacy while inventorying

Scanning SaaS, users/devices, messages, and AI logs must obey **authorization, contracts, employee/privacy policies, and purpose**. Avoid pulling raw personal data of employees or customers into dashboards just to count "findings."

## 22. Risk stratification and prioritization

A verified sensitive asset stored for its approved purpose differs from a live credential in a public object. Therefore reporting must pair discovery rate with **sensitivity, exposure, and remediation**.

### 22.1. Illustrative triage model

Risk signals:
- **Category/effective label**: identity evidence, live secrets, contacts, inferred status.
- **Location/purpose**: approved production DB, overly broad CI artifact, ticket screenshot, external model.
- **Access/reachability**: public, cross-tenant, broad internal, task-scoped.
- **Copies/volume**: one file, entire DB dump, repeated events, and backups.
- **Lifecycle**: active purpose, expired retention, data subject revocation, legal hold.
- **Confidence**: verified vs candidate/unknown.

Do not turn an arbitrary score formula into a **legal violation ruling**, and do not let duplicate match counts overshadow high-risk categories.

### 22.2. Verified critical findings take priority

One newly discovered valid production secret in a public CI log can outweigh 1,000 email fields inside an authorized CRM. Dashboards should provide a **risk-based queue** and incident routing, not merely top sources by match count.

### 22.3. High-risk targeting must be disclosed

If a team increases scanning of high-risk sources, discovery rates can rise even as posture improves because unknown copies are uncovered. Report **scan targeting strategy, risk-mix shifts, and new source onboarding** to avoid punishing detection.

### 22.4. The ultimate goal is risk reduction

Measure **misplaced sensitive assets remediated, data minimized, secrets revoked, unauthorized shares closed, and retention closed** alongside newly discovered counts. Higher early discovery signals improved visibility, not necessarily rising risk.

## 23. Policy-as-code for Sensitive data discovery rate

The YAML example is an **illustrative governance and metric-calculation model**. It is not out-of-the-box config for DLP, AWS Macie, Google Cloud DLP/Sensitive Data Protection, Purview, BigID, database scanners, or any regulation. Map fields to **actual data catalogs, scan executors, validation workflows, metrics backends, and privacy policies**.

~~~yaml
policy_id: sensitive-data-discovery-rate-v3
policy_version: 3
state: APPROVED_METRIC_CONTRACT
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Sensitive data discovery rate

scope:
  estate_ref: approved-data-asset-population-v4
  unit_primary: UNIQUE_CANONICAL_DATA_ASSET
  unit_copy_secondary: UNIQUE_COPY_INSTANCE
  scope_version_required: true
  include:
    - relational-and-nosql-datasets
    - object-and-document-repositories
    - api-message-and-event-data-contracts
    - logs-observability-and-analytics-artifacts
    - ci-development-and-approved-endpoint-copies
    - ai-rag-prompt-and-derived-data-stores
    - third-party-processor-and-backup-registries
  exclusions:
    require_owner_approval: true
    require_rationale_and_review_date: true
    cannot_exclude_for_scan_failure: true
  unknown:
    stays_in_inventoried_population: true
    separate_metric_and_owner_required: true

classification:
  labels: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN]
  categories:
    - personal_contact
    - personal_identifier
    - identity_document
    - financial_record
    - authentication_secret
    - health_or_special_category_contextual
    - confidential_business_data
    - unstructured_personal_content
    - linkable_derived_data
  verified_source: owner-approved-catalog-and-validation-ledger
  client_declared_public_label: NOT_TRUSTED
  encrypted_or_unsupported: UNKNOWN_NOT_CLEAN
  min_validation_evidence: category-and-source-version-confirmed

metric_contracts:
  primary:
    name: newly_verified_sensitive_asset_discovery_rate
    numerator: unique_new_to_catalog_verified_sensitive_assets_in_window
    denominator: unique_eligible_assets_successfully_inspected_in_window
    units: percent
    window: calendar_week_utc
    recorded_at: first_verified_catalog_persisted_at
    zero_denominator: N_A
    dedup_key: canonical_asset_safe_ref
    count_existing_known_sensitive_as_new: false
    include_pending_review: false
    include_unscannable_as_success: false

  prevalence:
    name: verified_sensitive_prevalence_of_inspected_assets
    numerator: unique_inspected_assets_verified_sensitive_in_window
    denominator: unique_successfully_inspected_assets_in_window
    units: percent

  coverage:
    name: successful_scan_coverage
    numerator: unique_eligible_assets_successfully_inspected_in_window
    denominator: all_unique_in_scope_inventoried_eligible_assets
    units: percent
    publish_unknown_and_unattempted: true

  candidate_yield:
    name: candidate_sensitive_asset_yield
    numerator: unique_inspected_assets_with_sensitive_candidate
    denominator: unique_successfully_inspected_assets_in_window
    units: percent

  quality:
    finding_precision:
      denominator: adjudicated_candidate_findings_only
      require_review_sampling_notes: true
    benchmark_recall:
      denominator: independent_verified_positive_benchmark_examples
      require_strata_and_benchmark_version: true
    pending_validation_rate:
      denominator: all_candidate_findings_in_window
      track_age_distribution: true

  discovery_velocity:
    numerator: new_verified_asset_count
    denominator: observed_calendar_days
    units: assets_per_day

scan_success:
  require:
    - authenticated_authorized_executor
    - exact_eligible_asset_and_tenant
    - supported_inspection_method_and_depth
    - current_source_version_or_accepted_snapshot
    - no_truncated_or_partial_inspection_if_contract_forbids
    - fresh_observation_within_approved_window
    - normalized_result_persisted
  disallow_as_success:
    - connector_permission_denied
    - unsupported_encrypted_content
    - metadata_only_misreported_as_content_scan
    - timeout_or_incomplete_worker
    - provider_attestation_without_observed_inspection

identity_and_dedup:
  primary_key: trusted-canonical-asset-safe-ref
  copy_key: trusted-source-plus-destination-copy-instance-ref
  revisions: source-version-and-move-events
  one_asset_many_detectors: deduplicate_for-primary
  one_source_many_copies: keep-copy-level-metric-separate
  new_category_on_known_asset: separate-category-discovery

validation:
  review_states:
    - CANDIDATE
    - PENDING
    - VERIFIED_SENSITIVE
    - FALSE_POSITIVE
    - INSUFFICIENT_EVIDENCE
  require:
    - evidence_type
    - safe_rule_and_detector_version
    - validator_or_approved_automated_provenance
    - confirmed_category_and-effective-label
    - versioned-catalog-persistence
  no_raw_secret_or_pii_in_metric_events: true

quality_assurance:
  benchmark_version_required: true
  strata:
    - structured
    - nested_and_semi_structured
    - text_documents
    - images_ocr
    - source_and_message_logs
    - AI_derived
    - encrypted_or_unscannable
  track_detector_drift_and_unsupported_formats: true
  human_review_when_required_by-risk: true

telemetry:
  allowed:
    - safe_asset_ref
    - safe_copy_ref
    - source_class
    - source_version_ref
    - classification_category_codes
    - effective_label
    - scope_and_policy_version
    - scan_method_and_depth_code
    - result_state
    - reviewer_decision_code
    - detector_version
    - observed_at_and_verified_at
    - owner_safe_ref
    - recipient_class_and-risk-tier
  prohibited:
    - raw_matched_customer_value
    - live_authentication_secret
    - full_request_body
    - unredacted_identity_document
    - raw_sql_bind_values
    - signed_data_url
    - full_sensitive_prompt

remediation_links:
  outputs:
    - owner-and-classification-registration
    - purpose-and-access-review
    - source-side-minimization-review
    - mask-and-log-field-removal
    - secret-revocation-assessment
    - oversharing-and-unapproved-export-review
    - retention-and-deletion-copy-reconciliation
    - third-party-recipient-review
  report_closed_only_with_scoped_evidence: true

governance:
  review_triggers:
    - new-data-source-schema-or-category
    - new-scan-method-or-detector-threshold
    - new-cloud-account-saas-ai-provider-or-connector
    - scope-population-or-dedup-key-change
    - change-in-sampling-or-validation-process
    - new-sensitive-incident-or-data-breach
    - source-deletion-retention-or-hold-change
    - connector-freshness-or-coverage-loss
  metric_changes_require_version_and-backfill-policy: true
~~~

### 23.1. YAML has value only when implemented

Writing `scan_success.require` in a registry does not make cloud connectors inspect all object versions. Require **adapter validation, exact method checks, runtime observation, and audits** rather than treating policy declarations as 100% coverage proof.

### 23.2. Versioning metric contracts

When changing from **unique files** to **unique data assets** or altering how "new" is attributed to verification time, change the metric version/series and document backfilling. Never splice two ratio series together as if using the same formula.

### 23.3. Unowned assets in source-scope still belong

A dataset holding personal data without an owner **must not be dropped from U**. It is an inventory governance issue that can still be scanned under authorization; track classification/ownership gaps separately.

## 24. Illustrative SQL: computing numerator/denominator without pulling raw PII

Examples reference governed **metadata-only** tables:
- `eligible_asset_snapshot`: `scope_version`, `window_ref`, `canonical_asset_safe_ref`, `in_scope`, `approved_exclusion`, method requirements.
- `scan_effective_observation`: `asset_ref`, `window_ref`, final `scan_state`, method/depth, `observed_at`, `successful`.
- `classification_verification`: `asset_ref`, `category`, `verified_at`, `first_verified_at`, `source_version`, `evidence_state`.
- `candidate_finding`: `asset_ref`, `finding_ref`, `detector_ref`, adjudication state.

This is a **hypothetical schema** and illustrative PostgreSQL SQL; it does not run raw production scans.

### 24.1. Eligible and scanned denominator

~~~sql
-- Normalized and deduplicated to one row per asset per window.
WITH population AS (
    SELECT DISTINCT canonical_asset_safe_ref AS asset_ref
    FROM eligible_asset_snapshot
    WHERE window_ref = :window_ref
      AND scope_version = :scope_version
      AND in_scope = TRUE
      AND approved_exclusion = FALSE
),
inspected AS (
    SELECT DISTINCT o.canonical_asset_safe_ref AS asset_ref
    FROM scan_effective_observation o
    JOIN population p
      ON p.asset_ref = o.canonical_asset_safe_ref
    WHERE o.window_ref = :window_ref
      AND o.final_scan_state = 'SUCCESS'
      AND o.inspection_contract_satisfied = TRUE
      AND o.observation_fresh = TRUE
),
newly_verified AS (
    SELECT DISTINCT v.canonical_asset_safe_ref AS asset_ref
    FROM classification_verification v
    JOIN inspected i
      ON i.asset_ref = v.canonical_asset_safe_ref
    WHERE v.evidence_state = 'VERIFIED_SENSITIVE'
      AND v.first_verified_at >= :window_start_utc
      AND v.first_verified_at < :window_end_utc
      AND v.metric_contract_version = :metric_version
)
SELECT
    (SELECT COUNT(*) FROM population) AS eligible_assets,
    (SELECT COUNT(*) FROM inspected) AS inspected_assets,
    (SELECT COUNT(*) FROM newly_verified) AS new_sensitive_assets;
~~~

**Important:** `first_verified_at` must be established by the trusted catalog, not the latest scan timestamp. The query assumes verified entries match the evaluated scope/source version; real systems require **as-of snapshots and version fencing** so future state does not restate old reports outside convention.

### 24.2. Computing ratios while guarding against divide-by-zero

~~~sql
WITH counts AS (
    SELECT
      :eligible_count::numeric AS eligible_assets,
      :inspected_count::numeric AS inspected_assets,
      :new_verified_count::numeric AS new_assets
)
SELECT
    CASE WHEN inspected_assets = 0 THEN NULL
         ELSE ROUND(100.0 * new_assets / inspected_assets, 2)
    END AS newly_verified_sensitive_discovery_pct,
    CASE WHEN eligible_assets = 0 THEN NULL
         ELSE ROUND(100.0 * inspected_assets / eligible_assets, 2)
    END AS scan_coverage_pct
FROM counts;
~~~

Bound parameters here are **trusted count outputs from the prior query**, never client-supplied dashboard inputs. `NULL` displays as **N/A**, never coerced to 0%.

### 24.3. Separating FAILED/UNKNOWN

~~~sql
SELECT
    final_scan_state,
    COUNT(DISTINCT canonical_asset_safe_ref) AS unique_assets
FROM scan_effective_observation
WHERE window_ref = :window_ref
  AND scope_version = :scope_version
GROUP BY final_scan_state
ORDER BY final_scan_state;
~~~

If scan attempts emit multiple rows per asset, select the **effective latest policy-valid observation** first rather than counting raw attempts. Also anti-join against `population` to display **UNATTEMPTED** assets lacking observations.

## 25. Pseudocode: computing stable metrics and handling UNKNOWN

Python-like pseudocode using hypothetical services/interfaces without calling production data. It intentionally never reads raw PII, using **protected catalog/scan metadata**.

~~~python
def calculate_sensitive_discovery_metrics(window, scope_ref, services):
    scope = services.scopes.verified_snapshot(scope_ref, window)
    if scope is None:
        return {"state": "UNAVAILABLE", "reason": "scope_missing"}

    eligible = services.assets.unique_in_scope_eligible_assets(scope)
    counted = set()
    examined = set()
    candidate_assets = set()
    verified_assets = set()
    new_assets = set()
    failed_assets = set()
    unattempted_assets = set()

    for asset in eligible:
        asset_ref = asset.canonical_safe_ref
        if asset_ref in counted:
            continue
        counted.add(asset_ref)

        observation = services.scans.effective_observation(
            asset_ref, window, required_method=asset.inspection_contract
        )
        if observation is None:
            unattempted_assets.add(asset_ref)
            continue

        if not services.scans.is_successful_fresh_complete(
            observation, asset, window
        ):
            failed_assets.add(asset_ref)
            continue

        examined.add(asset_ref)
        findings = services.findings.normalized_by_asset_category(
            asset_ref=asset_ref,
            source_version=observation.source_version,
            window=window,
        )

        if any(f.state in ("CANDIDATE", "PENDING") for f in findings):
            candidate_assets.add(asset_ref)
        if any(f.state == "VERIFIED_SENSITIVE" for f in findings):
            verified_assets.add(asset_ref)

        first_verified = services.classification.first_verified_sensitive_at(
            asset_ref, source_version=observation.source_version
        )
        if first_verified is not None and window.includes(first_verified):
            if asset_ref in verified_assets:
                new_assets.add(asset_ref)

    def safe_percent(numerator, denominator):
        return None if denominator == 0 else 100.0 * numerator / denominator

    return {
        "metric_contract_version": scope.metric_contract_version,
        "scope_version": scope.version,
        "eligible_assets": len(counted),
        "inspected_assets": len(examined),
        "failed_or_unknown_assets": len(failed_assets),
        "unattempted_assets": len(unattempted_assets),
        "new_verified_sensitive_assets": len(new_assets),
        "verified_sensitive_assets": len(verified_assets),
        "candidate_assets_observed": len(candidate_assets),
        "new_discovery_rate_pct": safe_percent(
            len(new_assets), len(examined)
        ),
        "verified_sensitive_prevalence_pct": safe_percent(
            len(verified_assets), len(examined)
        ),
        "successful_scan_coverage_pct": safe_percent(
            len(examined), len(counted)
        ),
        "status": "COMPUTED_WITH_VISIBLE_UNCERTAINTY",
    }
~~~

### 25.1. A nuance on candidate assets

In the pseudocode, `candidate_assets` covers findings still in **CANDIDATE/PENDING**, so it misses findings that already transitioned to VERIFIED if the system keeps only latest state. For an accurate historical **candidate yield**, track `ever_candidate_in_window` lineage or immutable candidate events. Never use the current pending queue count as C.

### 25.2. Definition of N must be consistent

In real implementations, `first_verified_sensitive_at` must return the **first verification event durably stored by the catalog**; if an asset was verified last week and reclassified this week, do not count it in N unless the contract defines a separate **new category** metric.

### 25.3. Do not drop unknowns from the denominator

If 120 assets fail scanning, they remain in `eligible_assets` U and **failed/unknown**, without shrinking U. If scanners lack read permission on BYOD/private SaaS, record the asset **UNOBSERVABLE** and govern per authority — never escalate privileges just to hit KPIs.

### 25.4. Code illustrates logic only

This pseudocode omits concurrency, late events, source-version changes, dataset merges/splits, scope shifts, and audit signatures; production requires **transactional snapshots, deterministic dedup, metric-event idempotency, and correctness tests**.

## 26. Dashboards: answering the right questions before charting

A discovery dashboard should not show only one SDDR curve. Leaders need to answer: **how much of the estate are we seeing; what is newly discovered; how many findings are real; where is the risk; who owns remediation; and how much redundant data was reduced?**

### 26.1. Metrics displayed side by side

| Dashboard panel | Metrics | Question |
| --- | --- | --- |
| Scope | In-scope inventoried assets U, scope version | Does the denominator include new estates? |
| Observation | Successful E, failed F, unattempted I | Are blind spots hidden? |
| Discovery | New verified N, SDDR N/E | How many sensitive assets were newly found? |
| Prevalence | V/E | How many inspected assets are verified sensitive? |
| Candidate quality | C/E, precision, benchmark recall | Is the scanner trustworthy? |
| Triage | Critical/high/low by asset/location/purpose | Which risks come first? |
| Remediation | New risk findings, resolved, verified, pending | Has exposure dropped? |
| Age | Time-to-detect, time-to-verify, time-to-fix | Is the backlog aging? |
| Lineage | Source vs new destination copies | Where has data been copied? |
| Freshness | Last scan, stale assets, scanner health | Are results still valid? |
| External | Provider-attested vs observed/unknown | What sits out of sight? |
| Business utility | Safe operations completed after minimization | Protected without breaking workflows? |

### 26.2. Comparable cohorts

Break down by **database, object store, log, CI, AI, SaaS, new vs existing asset, effective label, category, and owner**. Never compare "Team A's 2% SDDR is better than Team B's 10%" if one team manages sensitive documents and the other runs static infrastructure.

### 26.3. Confidence and footnotes

Each chart should display **metric definition/version, scope version, unique counting unit, validation policy, coverage/freshness, and sample/benchmark limits**. If N/E spikes because scanners newly support PDFs, annotate **method-change effect**.

### 26.4. Do not rank employees by detection counts

A developer proactively reporting a sensitive CI copy raises SDDR — that is positive behavior. Systems rewarding "fewest PII detections" incentivize skipping scans or hiding assets. Measure **quality/response/controls** rather than competing on raw finding counts.

## 27. Alert design and context-aware thresholds

A 5% discovery rate is neither good nor bad without baseline, coverage, source mix, and category context. Universal absolute thresholds trigger false alarms.

### 27.1. Alert categories

1. **Critical content/location:** valid credentials, identity evidence, or high-risk sensitive copies in public/unapproved locations.
2. **Coverage regression:** scanner/connector lost permissions, UNKNOWN rose, freshness fell.
3. **Discovery spike:** abnormal N/E surge within the same stratum under stable scope/methods.
4. **Quality regression:** false positive/negative rates and benchmark recall breach approved bounds.
5. **Validation backlog:** aging pending candidates, unreviewed high-risk findings.
6. **Remediation stall:** verified sensitive assets in wrong purpose/retention remaining open.
7. **Schema/feature changes:** new fields, SaaS integrations, AI tool routes, or log schemas spawning copies.
8. **Unexpected drop:** N/E drops abruptly alongside coverage, detector version, or permission changes.

### 27.2. Set illustrative triggers, not legal standards

For example, a team might review when **coverage falls from 92% to 78%** or new high-risk copies jump within a cohort. These thresholds are **team-specific operational baselines**, calibrated using historical data, sample uncertainty, seasonality, and severity — never mechanically applied to every enterprise.

### 27.3. Minimum alert payload

~~~json
{
  "event_code": "SENSITIVE_DISCOVERY_VERIFIED",
  "safe_asset_ref": "asset-opaque-062",
  "safe_copy_ref": "copy-opaque-321",
  "source_class": "ci-build-artifact",
  "category_code": "authentication_secret",
  "effective_label": "RESTRICTED",
  "scope_version": "scope-v4",
  "metric_contract_version": "sddr-v3",
  "detector_rule_ref": "secret-rule-v6",
  "validation_state": "VERIFIED_SENSITIVE",
  "location_policy_state": "UNAPPROVED_RECIPIENT",
  "owner_safe_ref": "engineering-security-owner",
  "required_action": "SECRET_REVOKE_AND_COPY_REVIEW",
  "raw_sensitive_value_included": false
}
~~~

Event refs can remain sensitive if joinable to sources; enforce RBAC and retention on monitoring evidence.

### 27.4. Never alert solely on match count

A large production CRM dataset holding millions of customer emails may match purpose and controls. One live token in a public log is far riskier. Alerts require **category + location + purpose + reachability + status**, not just `sensitive_match_count`.

## 28. From discovery to remediation and data minimization

Discovery must generate work with an **owner, scope, and verified outcome**. Stopping at finding counts only builds an alert warehouse.

### 28.1. Actions by scenario

| Finding | Investigation | Potentially appropriate action |
| --- | --- | --- |
| Email in approved CRM | Purpose/notice/retention/access | Register/monitor; do not delete arbitrarily |
| Full phone in status event | Recipient necessity, schema | Source-side projection/tokenization |
| Raw request body in SIEM | Logging pipeline and vendor copies | Stop source logging, review retention |
| Customer CSV in CI | Fixture provenance/role/incident | Remove/restrict copy, use synthetic fixtures |
| Live API token in repo | Credential issuer, usage, clones | Revoke/rotate, investigate copies |
| Passport PDF in shared drive | Owner, ACL, jurisdiction, hold | Restrict, relocate/dispose as authorized |
| Sensitive RAG vector | Source, ACL, purpose, owner | Filter, link retention/deletion |
| Old backup copy | DR schedule, keys, holds | Govern lifecycle/restore; no auto-purge |
| External SaaS duplicate | Contract/recipient/region | Processor follow-up, curb over-sharing |
| Hashed email labeled PUBLIC | Linkability/re-ID assessment | Reclassify and restrict access |

### 28.2. Do not equate finding closure with data disposition

Closing a ticket after verifying an asset is authorized for retention is not data deletion. Conversely, deleting a source file does not prove **backups, indexes, Git, or vendors** were handled. Use states **ALLOWED_CONTROLLED, REMEDIATED_VERIFIED_IN_SCOPE, RESTRICTED_PRESERVATION, PENDING_EXTERNAL, UNKNOWN_RESIDUAL**.

### 28.3. Source-side data minimization

If raw contacts appear in AI prompts, a stronger fix than output redaction alone is limiting **tool queries/projections at the source** so models never receive full profiles. If logs carry SQL bind params, fix logging at the source instead of waiting for SIEM filtering after bytes leave.

### 28.4. Remediation measurement

Track **newly verified risk findings → accepted actions → validated control changes → copy readback outcomes**, separating business-allowed from unapproved. Do not cite falling N/E as remediation proof; N/E can fall simply because fewer new assets appear.

## 29. Detection latency, validation latency, and remediation latency

Separate at least three intervals:
- **Time-to-discovery:** from asset/copy creation or first exposure to first candidate observation (when trusted timestamps exist).
- **Time-to-verification:** from first candidate to verified classification/catalog persistence.
- **Time-to-risk-closure:** from verified risk finding to validated control/remediation in scope.

### 29.1. Do not pretend to know start times

An object discovered today may have been created three years ago while storage metadata migrated; timestamps may be unreliable. When origin provenance is missing, `time_to_discover` is **UNKNOWN** — never fill 0 or time since last scan.

### 29.2. Risk-based SLOs

A public live secret demands rapid response; a confidential approved archive follows a different review cadence. SLOs are **approved operational rules**, never claimed as universal legal deadlines; combine category, location, accessibility, and business impact.

### 29.3. Long-tail latency

A 1-day average can mask 10% of high-risk findings taking 60 days. Report **median/P90/P95, unresolved backlog age, and high-risk outliers**, separating human validation delays from scanner downtime.

## 30. Impact of scope changes, classifiers, and migrations

An SDDR time series can "break" when discovery methods change. Versioning is required so readers do not draw false conclusions.

### 30.1. Changes that commonly cause spikes

- Onboarding a previously unscanned data lake.
- Enabling PDF OCR or improved Vietnamese recognition.
- Adding Kafka DLQ/AI prompt traces as sources.
- Changing **hash/PII detectors**, thresholds, or field-level taxonomies.
- Raising scan coverage from 50% to 90%.
- Clearing a monthly review backlog within one week.
- Changing canonical asset keys during bucket/repo migrations.
- Switching from field-level to asset-level counts.
- Adding external SaaS or new provider regions.

### 30.2. Same-scope cohorts

Report **newly onboarded vs stable source cohorts**. Comparing SDDR across the same 800 assets scanned last week and this week differs from 1,200 total assets after onboarding 400 new sources. Never draw one unbroken line and conclude posture worsened.

### 30.3. Dual-run when changing classifiers

Run **old and new detectors on synthetic benchmarks and approved reference sets**, logging per-category confusion matrices/coverage and reviewing added/missed findings before rollout. Never silently swap rules and call a detection count shift "data quality improvement."

### 30.4. Backfill governance

If late validation is permitted to update past periods, dashboards must report **revision timestamps, old/new values, reasons, and metric versions**. Some organizations enforce immutable reporting snapshots; either approach works if never mixed.

## 31. Protecting the privacy of the metrics pipeline itself

Discovery can become a central sensitive-data store if scanners collect all raw matches. Apply **privacy by design** to the measurement system.

### 31.1. Data collection minimization

Collect only **safe asset/copy refs, source classes, categories/labels, detector versions, confidence, validation outcomes, owners, observed times, and action states**. Never store phones, passports, support text, credentials, or model prompts in the metrics database.

### 31.2. Least privilege

Scanners use **metadata-only or limited sample access per source approval**. Validators view raw sensitive snippets (only if strictly needed) inside a restricted enclave. Dashboard viewers cannot inspect content or download raw files.

### 31.3. Safe references can still be linkable

An "opaque ID" joined with an internal catalog can still identify customers/cases; enforce **IAM, auditing, retention, and join permissions** on registries and dashboards. Never expose safe IDs in public analytics/exports arbitrarily.

### 31.4. Evidence retention and legal holds

Audit evidence also has a lifecycle; an incident-related finding may sit under a scoped hold, yet raw scanner match payloads must not live forever. Separate **normal metric events** from **restricted case evidence**.

### 31.5. Monitoring employees/BYOD

Discovery on developer laptops, messaging, or SaaS must comply with **approved device/employee privacy policies, legal basis, and role permissions**. Never scan private devices or pull home-folder contents indiscriminately just to raise coverage. Document **scope limitations and alternative safeguards**.

## 32. False assurance, metric gaming, and Goodhart-like effects

When one metric becomes the sole target, teams optimize **the reported number** instead of actual risk reduction.

### 32.1. Anti-patterns

| Anti-pattern | How fake-good metrics arise | Countermeasure |
| --- | --- | --- |
| Shrinking scope | Drop hard-to-scan sources | Scope registry + population denominator |
| Turning off OCR | Fewer findings | Benchmark recall/unsupported formats |
| Scanning only known-clean data | Low SDDR | Risk-stratified source coverage |
| Leaving candidates unreviewed | Low verified N | Validation backlog/age |
| Counting matches instead of assets | Inflated SDDR | Canonical dedup |
| Re-scanning frequently | Inflated velocity | New-to-catalog timestamp |
| Resetting asset IDs | Old assets appear new | Provenance/migration mapping |
| Flipping labels to PUBLIC | Sensitive count drops falsely | Trusted owner validation |
| Omitting third-party copies | Zero SaaS sensitive findings | Vendor/copy registry |
| Treating UNKNOWN as negative | Prettier prevalence | Explicit UNKNOWN buckets |
| Counting ACK as remediated | Inflated closure | Per-store readback |
| Measuring only false positives | Hides false negatives | Independent benchmarks |
| Moving cutoff after review blitz | Skips late verification | Fixed windows/revisions |
| Flooding low-risk file scans | Empty coverage growth | Stratified coverage/risk priorities |

### 32.2. Governance metrics must resist gaming

Metric contracts require **stable population snapshots, dedup keys, method completeness, independent QA, and raw query audits**. Scope/exclusion changes require review; business units cannot alter formulas unilaterally.

### 32.3. A good metric drives right action

Proper incentives encourage **broad detection, accurate verification, fewer unnecessary copies, and sustaining legitimate data uses** — never hiding lawful PII processing or deleting records under legal hold just to hit zero.

## 33. Positive/negative test matrix for Sensitive data discovery rate

Tests use **synthetic records/markers and isolated test stores**, without creating real personal data, live credentials, or sending production data to external detectors.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T01 | E=0, N=0 | SDDR N/A, not 0% |
| T02 | U=0 | Coverage N/A, clarify scope |
| T03 | 900 success / 1,200 eligible | Coverage 75% |
| T04 | 36 new / 900 success | New SDDR 4% |
| T05 | 180 verified / 900 | Prevalence 20% |
| T06 | 240 candidate / 900 | Candidate yield 26.7% |
| T07 | Same asset scanned 10 times | Count in E once |
| T08 | Same email matches regex 40 times in file | Count asset once |
| T09 | Regex and ML detect same category | Asset/category dedup |
| T10 | Asset verified last week re-scans positive | Do not count as new N |
| T11 | Known asset gains `identity_document` category | Separate new-category metric |
| T12 | Asset renamed while keeping lineage | Does not spawn new asset |
| T13 | Source DB known, new DLQ copy found | Copy discovery, not source-new |
| T14 | New object version with same lineage | Record separate copy instance |
| T15 | Scanner HTTP success yet metadata-only | Not content-success if contract requires content |
| T16 | Scanner 403 permission error | F/UNKNOWN, not E |
| T17 | Encrypted unsupported file | F/UNKNOWN |
| T18 | Empty OCR output due to decode failure | UNKNOWN, not clean |
| T19 | Large file truncated without reporting | Scan incomplete |
| T20 | Scan stale past freshness window | Excluded from current E |
| T21 | Eligible asset never attempted | I in coverage denominator |
| T22 | Asset excluded without owner approval | Remains in scope |
| T23 | New inventory source uncovered | U grows, version scope |
| T24 | Out-of-scope asset genuinely exempt with evidence | Separate approved exclusion |
| T25 | Candidate finding pending | Excluded from verified N |
| T26 | Reviewer rejects candidate | False positive, not N |
| T27 | Finding verified yet catalog write failed | Pending catalog, no persisted N |
| T28 | Late review next week | Attribution consistent with verification window |
| T29 | Late event backfill | Versioned/report revision |
| T30 | NER false positive on fictional name | Calibration and review |
| T31 | Real sensitive free text missed by regex | Benchmark FN |
| T32 | Scanner recall tested only on known positives | Invalid benchmark |
| T33 | Precision computed on high-confidence subset only | Report selection bias |
| T34 | Two reviewers disagree | Pending adjudication |
| T35 | Positive detector drift after model update | Version/benchmark alert |
| T36 | Nested JSON sensitive field | Inspection depth test |
| T37 | Unknown Protobuf field forwarded in event | Schema/copy discovery |
| T38 | Logs contain fake email marker | Validate synthetic provenance |
| T39 | Logs contain valid token pattern in test fixture | Test-only marker vs live secret distinction |
| T40 | Live credential in real CI artifact | Incident + rotate, not metric only |
| T41 | `Hash(email)` labeled anonymous | Re-identification review |
| T42 | Vector chunk holds source record PII | Classify derived copy |
| T43 | AI tool prompt holds unnecessary `CustomerEntity` | Finding on AI-transfer copy |
| T44 | Vendor attests copy without direct scan | Distinct attested state |
| T45 | Cloud bucket full of old noncurrent versions | Copy-level coverage |
| T46 | Scanner ignores backup archive | Inventory gap |
| T47 | Staging contains production dump renamed sample | Content/provenance detection |
| T48 | BYOD unsupported/unauthorized for scan | Govern scope/unknown, no intrusion |
| T49 | Scanner logs raw matched password | Security/privacy failure |
| T50 | Dashboard exposes direct phone on drill-down | RBAC/minimization failure |
| T51 | Scan from wrong tenant falsely joins IDs | Deny/segregation test |
| T52 | Denominator shifted from fields to files mid-series | Metric version change required |
| T53 | Week with 400 new source onboardings | Cohort annotations |
| T54 | Detector threshold change reduces matches | Quality comparison required |
| T55 | False-negative risk in image OCR language | Stratified benchmark |
| T56 | Metrics freshness drops while SDDR falls | Coverage warning, not celebration |
| T57 | Retention-expired copies discovered | Remediation/hold review |
| T58 | Properly held sensitive evidence found | Approved preservation ≠ violation |
| T59 | Source deleted while search copy persists | Copy discovery/reconciliation |
| T60 | Data owner verifies no sensitive data in synthetic fixture | Reviewed true negative |
| T61 | New verified secret in public repository | Critical action |
| T62 | Customer contact in properly authorized CRM | Register and monitor, not blanket delete |
| T63 | Unknown asset missing owner, scan succeeds | Finding remains owner governance issue |
| T64 | Deleted/remote copies exist beyond scan reach | Unknown residual and coverage |
| T65 | Active remediation closes access while raw backup remains | Partial scope, not fully disposed |
| T66 | Small-cohort aggregate leaks health status | Contextual sensitive finding |
| T67 | Retry job duplicates same finding event | Idempotent catalog write |
| T68 | Partial validation queue failure | Pending and retry without double-count |
| T69 | Special-category data misclassified as generic text | Semantic review |
| T70 | Benchmark from independent labeled synthetic cases | Positive reproducible QA |
| T71 | Verified scan on clean synthetic data | E succeeds, no candidate |
| T72 | Verified sensitive data with approved owner/purpose | Included in V, risk allowed |
| T73 | Complete endpoint scan finds unknown shadow export | New copy discovery |
| T74 | Remediation verified via store readback | Proper close status |
| T75 | Remediation ACK only | Pending state |
| T76 | Policy exclusion expires | Asset returns to eligible U |
| T77 | Duplicate bucket aliased by two connectors | Canonical asset dedup |
| T78 | Incremental scan misses older historical objects | Method/age coverage caveat |
| T79 | Dashboard reports 100% coverage with 200 unscanned | FAIL |
| T80 | Risk-weighted critical findings prioritized over raw match counts | Positive action quality |

### 33.1. What benchmark fixtures must cover

Structured data, nested JSON, SQL BLOBs, OCR PDFs, Vietnamese Unicode, rotated images, broker headers, source-code secrets, synthetic JWT-like strings, model prompts, small-group aggregates, hashed IDs, unreadable archives, and multiple tenants. Never use valid production secrets in tests.

### 33.2. Testing metric correctness differs from testing detector correctness

A scanner catching emails accurately can still yield wrong SDDR due to **broken dedup or wrong denominators**. Test independently:
- **Detection quality** on an independent benchmark.
- **Metric aggregation** on fabricated metadata populations.
- **Lifecycle/idempotency** with late events, re-scans, and version changes.
- **Governance** with scope exclusions, failed connectors, and unknown assets.
- **Privacy** with no raw PII in logs/dashboards.

### 33.3. Positive tests proving operational utility

Scanners identify the right source/copy, owners confirm categories, business purposes match, policies apply, and metrics trigger no false incidents. A remediation removing raw payloads from events preserves **functional status-only integration** alongside measured copy reduction.

## 34. Complementary KPI formulas for the Metrics chapter

No single ratio covers **inventory, detection, quality, prioritization, and remediation**. Systems need a suite of supporting indicators with **explicitly labeled units**.

| KPI | Formula/measurement | Correct reading |
| --- | --- | --- |
| New verified asset SDDR | N/E | New-to-catalog per successful scan |
| Sensitive prevalence inspected | V/E | Known + new sensitive among inspected |
| Scan coverage | E/U | Inspection scope, not recall |
| Unobserved/failed share | (F+I)/U | Coverage gap |
| Candidate yield | C/E | Suspicion only |
| Validation throughput | Reviewed findings / period | Review capacity |
| Validation backlog | Pending findings by age | Delayed truth |
| Review precision | TP / reviewed candidates | Sampling-dependent |
| Benchmark recall | Detected positives / independent positives | Benchmark-specific |
| Time to discovery | Candidate at − verified asset created at | Requires trustworthy anchor |
| Time to verification | Verified at − candidate at | Backlog |
| New critical copies | High-risk new sensitive copy instances / window | Risk emergence |
| Copy ownership coverage | Tracked sensitive copies with owner / discovered copies | Governance |
| Label completeness | Verified labels / eligible data assets | Classification maturity |
| Category drift | Newly detected categories in known assets / stable cohort | Schema/purpose change |
| Sensitive-in-logs share | Verified unsafe log assets / inspected log assets | Misplacement |
| Remediation verified rate | Verified closed high-risk findings / due high-risk findings | Scoped evidence only |
| Post-expiry exposure | Verified assets accessible after approved end | Lifecycle risk |
| Provider blind spots | Unknown external copy paths / inventoried external paths | Visibility limits |
| Detection cost | Compute/worker time per effective scan | Operational efficiency |
| Data minimization value | Fields/bytes removed in approved paths | Not legal compliance alone |

### 34.1. Metric units must be kept distinct

`F+I` in the table denotes **disjoint unique assets in failed/unattempted states**, not scan job counts. `Time to discovery` is computed only when **source creation/event timestamps are trusted**. When data is insufficient, return **N/A/UNKNOWN** rather than defaulting to 0.

### 34.2. Risk-weighted aggregation has limits

Weighted indicators can reflect severity/risk, provided **weights and policy versions** are disclosed; never treat subjective weights as objective truth or bury critical individual findings inside averages.

### 34.3. Leading and lagging indicators

**Leading:** inventory completeness, scan coverage/freshness, validation capacity, source contract tests. **Lagging:** verified risky copies, actual exposures, post-expiry access, remediation closure. Both belong together, avoiding KPIs that measure scanner activity alone.

## 35. Governance: who owns metric definitions and outcomes?

A metrics program must separate **who defines data assets, who detects, who verifies, who decides remediation, and who evaluates results**. Never hand everything to a scanner vendor and treat its numbers as ground truth.

| Role | Responsibility |
| --- | --- |
| **Data owner** | Defines purpose, sensitivity category, necessity, and control actions |
| **Data steward** | Inventory, canonical asset IDs, lineage, labels, unknown ownership |
| **Security/DLP team** | Detector strategy, high-risk findings, incident escalation |
| **Privacy/Legal/Records** | Processing constraints, sensitive categories, lawful retention/rights |
| **Data platform/DBA** | Source catalogs, schema discovery, inspection performance, replicas |
| **Cloud/Platform** | Asset inventory, accounts/regions, IAM/connector coverage |
| **SRE/Monitoring** | Scanner health/freshness, events, dashboards/SLOs, pipeline resilience |
| **Engineering/API owners** | Source-side projection/masking, logs, events, unit tests |
| **Analytics/AI owners** | Warehouse, feature data, model prompts/embeddings, tool outputs |
| **Vendor management** | SaaS/processor inventory, subprocessors, evidence, contract changes |
| **CI/Developer security** | Repo/secret/test-artifact discovery, synthetic data paths |
| **QA/Independent assessor** | Benchmark ground truth, sampling, confusion matrix, metric correctness |
| **Incident response** | Credential revoke/rotate, sensitive exposure containment, post-incident evidence |
| **Metric owner** | Stable formulas, denominators, scope versions, release/change notes |

### 35.1. Rules for changing metric contracts

Any change to **asset granularity, dedup keys, validation thresholds, scan success criteria, new-to-catalog definitions, or time attribution** requires **review, versioning, comparison, and dashboard annotations**. Never silently edit formulas to compare against prior quarters.

### 35.2. Human review must not become an infinite bottleneck

Configure **auto-verified** only for sources/formats/detectors with approved validation evidence; route risky/ambiguous cases to review. Measure **review capacity, backlog, quality, and time-to-verify**, prioritizing so business isn't blocked by requiring manual sign-off on every candidate.

### 35.3. Ownership of UNKNOWN

An encrypted ZIP or unsupported SaaS dataset lacking scan results must have an **asset owner and remediation path** (supported inspection, safe migration, restriction, or approved exception). Never treat UNKNOWN as a passive permanent state.

### 35.4. Change triggers

- New **sources, cloud accounts, regions, vendors, AI features, model providers/tenants**.
- New schemas, new types, added **free text, images, nested fields, tokens**.
- Changes to detector/ML/OCR thresholds or model versions.
- Changes to scope/version, sampling methods, scan cadence, or evidence standards.
- New **retention, legal hold, deletion, or third-party transfer** workflows.
- Audits uncovering critical false negatives/false positives in a category.
- New copy paths emerging in **APIs, Kafka, logs, CI, or vector/warehouse stores**.
- Scanner permission loss, unsupported formats, or significant coverage drops.

### 35.5. Access termination and retention of the metrics store

When a reviewer leaves a team, revoke access to classified asset evidence. Retain registry/metric events per **approved security/privacy audit purpose**, not storing raw findings forever; legal-hold cases carry separate scope.

## 36. Phased implementation plan

### 36.1. Phase 1 — Define and inventory

1. Lock the **canonical asset unit** and secondary copy unit.
2. Define **sensitive categories/labels** with owners.
3. Build **scope snapshot U** from multiple sources: DBs, cloud, SaaS, brokers, AI, CI, backups.
4. Track **approved exclusions** separately, never excluding failed/unknown items.
5. Select **new-to-catalog first verification** as numerator N.
6. Establish **time windows, freshness contracts, method depths, and metric versions**.
7. Build **safe metadata schemas and provenance IDs** before scanning content.
8. Test population/dedup correctness using synthetic assets.

### 36.2. Phase 2 — Scan visibility

1. Start with **source/schema metadata** and high-risk store groups.
2. Add **approved sampled content scanning** for relevant formats.
3. Run connectors with **least privilege, per-source rate limits, and no raw logs**.
4. Record **SUCCESS/FAILED/UNKNOWN/UNATTEMPTED** per canonical asset.
5. Annotate **inspection depth** so metadata-only scans are not called full content scans.
6. Maintain **sensor health, last observation, and account/region coverage**.
7. Run **independent benchmarks** by category and source stratum.
8. Report true coverage; avoid designing dashboards that display only green assets.

### 36.3. Phase 3 — Validate and catalog

1. Normalize candidates by asset/category, deduplicating across detectors.
2. Apply **approved automated validation or restricted human review** based on risk.
3. Persist **verified categories/labels, `first_verified_at`, and catalog versions** durably.
4. Separate **new source assets** from **new downstream copies**.
5. Keep **pending and false positives** separate, tracking review lag.
6. Check false negatives on synthetic benchmarks and controlled reference sets.
7. Connect findings to **purpose/access/retention/recipients**.
8. Test late reviews, retries/idempotency, and rename/move/version migrations.

### 36.4. Phase 4 — Remediate and prove impact

1. For **authorized sensitive data**, register/label and preserve normal business flows.
2. For **misplaced data**, restrict sharing and apply source-side minimization.
3. For **active secrets**, assess revoke/rotate and clone/copy exposure.
4. For **sensitive logs/CI/AI**, strip raw fields at the source and substitute synthetic fixtures.
5. For **retention/erasure**, propagate to derived copies/backups/vendors per policy.
6. Use **per-copy readbacks/attestations** and report verified/pending/unknown.
7. Measure **critical risk findings closed, copy count reduced, and post-expiry exposure**.
8. Run positive business tests to prevent shadow workarounds.

### 36.5. Phase 5 — Continuous assurance

1. Trigger reviews automatically when new sources, schemas, regions, or SaaS/AI routes change.
2. Track **stable cohorts** alongside newly onboarded assets.
3. Compare scanner versions via **dual-runs/benchmarks** before rollout.
4. Audit **denominators, exclusions, stale scans, unowned assets, and duplicate events**.
5. Periodically refresh retention/DSAR/source-to-copy lineage.
6. Publish **coverage, precision/recall limits, backlogs, and unknowns**.
7. Review **operational cost, privacy impact, and developer/business utility**.
8. Reassess risk-based thresholds and KPI incentives.

### 36.6. Rollback when a new detector misfires

If classifier v4 floods false positives, roll back thresholds/versions or route **high-risk items to manual review**. Never shut down all DLP/scanning and report "no sensitive data discovered." Document **rollback windows, affected cohorts, shadow counts, and re-scan plans**.

## 37. Case study: discovering new PII in logs, AI, and data copies

### 37.1. Context

An ordering platform runs **Spring Boot APIs, PostgreSQL, Kafka, Redis, object storage, CI, a warehouse, AI Support, and a CRM SaaS**. Previously, the data inventory knew only about customer/order tables in PostgreSQL. A new discovery program connects **HTTP logs, Kafka DLQs, CI artifacts, a vector store, and SaaS file exports**.

The team sees SDDR spike and leads worry "sensitive data in the system increased." We must determine whether the rate reflects **data growth, improved visibility, or copy drift**. Specifically:
- An HTTP debug logger writes **full customer requests** to SIEM.
- Kafka DLQ holds `CustomerEntity` even though status consumers need only order status.
- A CI test artifact contains a real screenshot from a support ticket.
- An AI Support tool output sends raw phone/address into the prompt provider.
- CRM SaaS contains a file export with payment metadata columns unnecessary for the task.
- S3 object versions retain an identity scan file whose current version was deleted.
- PostgreSQL CRM contact data is retained under valid purpose and permissions.

### 37.2. Illustrative campaign data

| Metric component | Value | Meaning |
| --- | ---: | --- |
| Eligible inventoried assets U | 1,200 | Includes all in-scope stores/copy paths |
| Successfully inspected unique E | 900 | Meets method/freshness |
| Failed/unscannable F | 120 | UNKNOWN needing owners |
| Unattempted I | 180 | Needs scan scheduling |
| Candidate assets C | 240 | Suspected sensitive |
| Verified sensitive V | 180 | Supported by category evidence |
| Newly verified N | 36 | New-to-catalog this week |
| Already known verified | 144 | Not recounted in N |
| Candidates rejected after complete review | 60 | Asset-level false positives |
| Independently benchmarked positives | 100 | Test set, not full production |
| Benchmark positives detected | 85 | 85% recall **on test set** |

Results: **SDDR = 36/900 = 4.0%**, **prevalence = 180/900 = 20%**, **coverage = 900/1,200 = 75%**, **asset-level reviewed precision = 180/240 = 75%**. Never report "only 4% of assets are sensitive" or "the scanner detects 85% of all company PII."

### 37.3. Analyzing new sources

~~~mermaid
flowchart TD
    SOURCE[(Customer/order source)] --> API[Spring Boot API]
    SOURCE --> BROKER[(Kafka DLQ)]
    SOURCE --> WAREHOUSE[(Warehouse)]
    SOURCE --> CRM[(CRM processor)]
    API --> LOGS[(HTTP logs / SIEM)]
    API --> AI[(AI tool context and prompt)]
    SOURCE --> FILE[(Identity scan versions)]
    FILE --> CI[(Debug screenshot/test artifact)]
    BROKER --> DISC[Discovery inventory]
    LOGS --> DISC
    WAREHOUSE --> DISC
    CRM --> DISC
    AI --> DISC
    CI --> DISC
    FILE --> DISC
    DISC --> VALID[Category validation, lineage and dedup]
    VALID --> METRIC[New assets vs new copies, coverage and quality]
    METRIC --> RISK[Purpose/recipient/access/retention review]
    RISK --> REMEDIATE[Minimize, restrict, rotate, dispose and verify]
~~~

### 37.4. Why did SDDR rise?

Last week, scanners inspected only **DBs and object metadata**; this week added **AI prompts, CI artifacts, and DLQs**, so many **already-existing** sensitive copies were verified for the first time. The SDDR rise represents **new visibility**, not proof that new PII was created this week. Display **source onboarding changes and copy-level discovery**.

### 37.5. Remediation by category/location

| Finding | Conclusion | Action |
| --- | --- | --- |
| Customer contact in approved CRM | Sensitive yet potentially valid | Verify purpose/contract/retention |
| HTTP body in SIEM | Overcollection/overexposure risk | Source-side log minimization |
| DLQ full `CustomerEntity` | Excess message payload | Status-only projection, DLQ TTL/review |
| Real CI screenshot | Misplaced sensitive test data | Synthetic fixtures, scope copies, and dispose |
| AI prompt raw customer profile | Model/tool oversharing | Minimal tool projection/provider controls |
| CRM export payment metadata | Unnecessary recipient fields | Strip fields and review external copies |
| Noncurrent identity scan version | Retention/version issue | Hold-aware version/backup handling |
| Unscannable encrypted archive | UNKNOWN | Restricted review, no clean assumption |

### 37.6. Post-campaign reporting

A strong report states: "The program expanded scope to 1,200 inventoried assets; 75% were successfully inspected, while 25% remain failed/unattempted. 36 assets were newly verified sensitive, partly representing **derived copies** from known sources. Loggers and webhook contracts were fixed in test routes, while SaaS/provider/backup copies require separate follow-up. Benchmark recall is currently 85% on a versioned test set, not representative of all production data." Never say "sensitivity quadrupled" from new discovery counts alone.

### 37.7. Separating closed states

Some findings are **classified as authorized** and kept, some copies are **remediated verified**, some are **held or pending external requests**, and some are **scan unknown**. Any composite "issues closed" chart must specify **closure reasons**, never lumping approved legitimate data with wiped data.

## 38. Practical exercise and guided answers

### 38.1. Problem statement

An online academy operates a Spring Boot application and an AI tutor. Its data estate consists of:
- **A:** student profiles (email, phone, age, identity documents);
- **B:** enrollments/progress (course status, assignment results);
- **C:** invoices/refunds and payment metadata;
- **D:** support notes/screenshots;
- **E:** Kafka events, headers, retry/DLQ;
- **F:** logs/APM/metrics labels;
- **G:** data lake/cohorts;
- **H:** AI tutor prompts/RAG/vector/agent memory;
- **I:** Git/CI/dev DB fixtures;
- **J:** external CRM/cloud backups/SaaS processors.

In the first scan sprint, the inventory holds **2,400 eligible unique assets**. **1,800** are successfully inspected, **360** failed/unsupported, and **240** unattempted. There are **500** candidate assets, **350** verified sensitive, **100** newly catalog-verified, and **250** already known sensitive. Assume all 500 candidates were reviewed and 150 lacked sufficient sensitivity evidence and were rejected. An independent benchmark holds 160 positive fixtures, of which the scanner detects 144.

**Tasks:**

1. Precisely define **asset-level new SDDR** and **verified prevalence**.
2. Compute SDDR N/E, prevalence V/E, and coverage E/U.
3. Compute failed and unattempted shares.
4. Compute **asset-level candidate precision** under the stated assumptions.
5. Compute **benchmark recall** and state its limitations.
6. Explain why **candidate yield** is not SDDR.
7. Propose how to measure **source-new vs new copy instances**.
8. Sketch canonical keys for tables/files/buckets/copies.
9. Describe the effect of **re-scans and renames** on N/E.
10. Propose sampling strata including Vietnamese OCR, nested JSON, API headers, and AI.
11. Design an alert when scanners lose read access to 120 archived objects.
12. Separate **new scope/onboarding** from changes in a stable cohort.
13. Analyze a support screenshot containing PII mislabeled as a test fixture.
14. Analyze `hash(student_email)` retaining linkability.
15. Classify vector embeddings/source chunks and provider copies.
16. Design remediation for raw JWTs/tokens in CI logs.
17. Design source-side projection so the AI Tutor receives only authorized course facts.
18. Define **review/quality evidence** without storing full raw matched values.
19. Write at least 20 test cases from Section 33 for the metrics pipeline.
20. Draft an executive report with **coverage gaps, quality limits, and risk mitigation**.

### 38.2. Guided answers

**Questions 1–5:** `N=100, E=1,800, V=350, U=2,400, C=500`. New SDDR = **100/1,800 ≈ 5.56%**; verified prevalence = **350/1,800 ≈ 19.44%**; coverage = **1,800/2,400 = 75%**. Failed share = **360/2,400 = 15%**, unattempted share = **240/2,400 = 10%**. Candidate asset precision assuming full review = **350/500 = 70%**. Benchmark recall = **144/160 = 90%** on the published benchmark.

**Questions 6–10:** Candidate yield = **500/1,800 ≈ 27.78%** indicates suspicion only. Source-new uses canonical source assets; copy-new uses store/destination copy identities. Re-scans/renames do not automatically create new sensitive sources; OCR/nested/AI need method-specific stratified QA.

**Questions 11–15:** 120 archived objects losing scan access become **FAILED/UNKNOWN** and reduce coverage rather than counting as negatives. A "test" screenshot remains real PII if its content is real. Hashed IDs can be linkable; embeddings/vector metadata require source-lineage classification.

**Questions 16–20:** Secrets in CI require incident response and revoke/rotate if active, not merely ticket counts. AI tools receive only scoped authorized course facts. Evidence stores **safe refs, categories, rules/versions, validation states, owners, and methods**; dashboards publish N/E + V/E + E/U + quality benchmarks + pending/unknown, never inferring compliance from the scanned subset alone.

## 39. Common misconceptions

| Misconception | Why it is wrong | What to do |
| --- | --- | --- |
| "Lower discovery rate is always better." | Could mean less scanning/validation | Read alongside coverage/quality |
| "4% SDDR means 4% of assets are sensitive." | New-to-catalog differs from prevalence | Separate N/E and V/E |
| "Candidate matches are verified data." | Regex/ML false positives | Validate with category evidence |
| "Scanner found 1,000 emails = 1,000 assets." | One file holds many matches | Canonical dedup |
| "Re-scans create new findings." | Already known sensitive | First verified timestamp |
| "File rename creates a new source." | Identity/lineage unchanged | Move/version mapping |
| "Backup copy and source are one asset." | Copy locations/retentions differ | Separate source/copy metrics |
| "100% connector coverage = 100% enterprise." | Unknown sources sit outside inventory | Estate discovery |
| "Unreadable encrypted ZIP means clean." | Unsupported is not negative | UNKNOWN |
| "Job HTTP 200 means content scan succeeded." | May only list metadata | Inspection-depth contract |
| "Metadata scan = full data scan." | Nested/unstructured content unseen | Report sampling/methods |
| "OCR no match means no PII." | Decode/language false negatives | QA/unknown |
| "Recall is known from candidate counts." | Needs independent ground truth | Benchmark |
| "Precision on high confidence applies to all candidates." | Selection bias | Stratified review |
| "90% benchmark recall means 90% in production." | Limited benchmark coverage | Scope-qualified claims |
| "New assets mean new sensitive data created." | Newly discovered/categorized only | Attribution caveats |
| "Rising SDDR means breaches increased." | May reflect better visibility | Source/metric cohorts |
| "Falling SDDR means lower risk." | May reflect sensor loss | Coverage and backlog |
| "Knowing email field means no copy hunting." | DLQs/AI/CI spawn new copies | Copy lineage |
| "Client-supplied PUBLIC label is trustworthy." | Clients can err or bypass | Trusted catalog |
| "Hashed email is anonymous." | Linkability/re-identification | Context review |
| "Embeddings contain no text so aren't sensitive." | Source-derived data | Lineage labels |
| "AI is just an out-of-scope processor." | Prompt/tool/trace copies | Provider discovery |
| "Test data is inherently non-sensitive." | May contain production dumps | Provenance |
| "`.gitignore` protects secrets." | Disk/history/CI still retain them | Scanners + revoke response |
| "Vendor region suffices to prove storage location." | Logs/support/backups differ | Exact copies/locations |
| "Byte size equals risk severity." | Tiny credentials are critical | Context and category |
| "0 findings in logs = safe logging." | Could reflect scan blind spots | Content/field contract QA |
| "Finding closed means data deleted." | May be approved/pending | Closure reason states |
| "Source delete means all copies deleted." | Indexes/backups/vendors remain | Per-copy reconciliation |
| "Dashboards need raw matches for auditing." | Builds a new PII lake | Safe metadata evidence |
| "Scan every laptop regardless of rights." | Employee privacy/authorization | Approved endpoint scope |
| "N/A should display as 0%." | Zero denominator | Explicit N/A |
| "Formulas can change between quarters freely." | Trends lose meaning | Metric versions/backfill |
| "Data owners may exclude any source." | Easy to game coverage | Governed exclusions |
| "Scanning many low-risk files makes KPIs look good." | High-risk blind spots stay | Stratified coverage |
| "New detection count equals incident count." | Authorized data is not a violation | Purpose/location review |
| "One-size-fits-all thresholds fit every source." | Risk/mix/seasonality differ | Risk-based baselines |
| "Only a good detector is needed." | Scope, validation, lifecycle matter too | End-to-end metric QA |

## 40. Implementation checklist and summary

### 40.1. Checklist before publishing Sensitive data discovery rate

- [ ] **Metric contract** and data governance have explicit owners.
- [ ] **Sensitive categories/labels** are defined with provenance and context.
- [ ] Canonical unit is defined: asset, field, copy, or finding.
- [ ] **New verified sensitive discovery rate = N/E** is explicitly stated.
- [ ] N is **new-to-catalog persisted verified** within the time window.
- [ ] E is unique assets **successfully inspected** per method contract.
- [ ] U is eligible in-scope inventoried assets, without dropping FAILED/UNKNOWN.
- [ ] Zero denominators display **N/A**.
- [ ] SDDR, prevalence, candidate yield, precision, recall, and coverage are separate series.
- [ ] **Scope version, window/UTC attribution, source strata, and owners** are attached.
- [ ] Late verification/backfill policies are versioned and audited.
- [ ] Asset re-scans are not double-counted in E or N.
- [ ] Source renames/moves/aliases have canonical mappings.
- [ ] New copy instances are distinguished from new source assets.
- [ ] Multiple detectors/categories undergo proper normalization and deduplication.
- [ ] Trusted inventories span DBs, files, logs, Kafka, CI, AI, SaaS, and backups.
- [ ] UNKNOWN/unsupported/encrypted assets are reported and assigned owners.
- [ ] Scanner SUCCESS checks permissions, source versions, methods, and freshness.
- [ ] Metadata-only and sampled scans are not labeled exhaustive content scans.
- [ ] Sampling strata/source mixes are disclosed without baseless extrapolation.
- [ ] Independent benchmarks include true negatives and missed positives.
- [ ] Precision/recall state units, categories, methods, and sample-selection limits.
- [ ] OCR/nested/unstructured/AI-derived formats have dedicated QA.
- [ ] Pending reviews do not count as verified and have backlog age metrics.
- [ ] Reviewer/owner validations carry safe evidence and policy versions.
- [ ] Metrics pipelines store no raw phones, identity scans, secrets, or prompts.
- [ ] Dashboard viewers have RBAC; safe asset refs remain protected.
- [ ] Scans on employee/dev endpoints/SaaS follow proper authority.
- [ ] Sensor failures/permission losses trigger coverage alerts.
- [ ] Discovery spikes/drops carry annotations on scope/classifier changes.
- [ ] New-to-catalog counts are not misinterpreted as newly created sensitive data.
- [ ] Sensitive findings are evaluated by purpose/access/recipient/retention.
- [ ] Authorized sensitive sources are separated from misplaced/overshared copies.
- [ ] Critical credential findings trigger incident/revocation workflows.
- [ ] Sensitive-in-logs/CI/AI findings link to source-side minimization.
- [ ] Derived copies and external processors track lineage/disposition states.
- [ ] Remediation closures mark verified only within readback-checked scope.
- [ ] Legal holds maintain restricted preservation and separate permissions.
- [ ] Dashboards display unknowns/pending rather than turning green from "no findings."
- [ ] KPIs are not used to reward disabling scans or hiding assets.
- [ ] SQL/pseudocode are tested with synthetic metadata and exact count cases.
- [ ] Negative tests cover zero denominators, duplicates, stale scans, and unknowns.
- [ ] Negative tests cover wrong tenants, new fields, false negatives, and OCR failures.
- [ ] Positive tests cover authorized sensitive data and verified remediation.
- [ ] Change control applies whenever detectors, schemas, sources, units, or formulas change.
- [ ] Reports include **detection quality, business utility, and risk reduction**.

### 40.2. Summary

**Sensitive data discovery rate** measures **the ability to locate sensitive data within a defined observation scope**, not an automatic proof of what percentage of all enterprise data is sensitive or whether the system is compliant.

Under the definition used in this lesson, **new SDDR = unique assets newly verified sensitive / unique eligible assets successfully inspected in the period**. To read it accurately, place it beside **verified sensitive prevalence, scan coverage, failed/unattempted/UNKNOWN shares, benchmark precision/recall, and source mix**. A rising rate can reflect expanding coverage; a falling rate can reflect effective data minimization or scanners losing visibility.

Every finding needs **category/label, owner, source and copy lineage, purpose, authorized recipients, retention, and verification evidence** to decide whether to **retain legitimately, restrict permissions, mask, drop redundant fields, revoke secrets, dispose of expired copies, or investigate**. Scanners must never become a new raw PII warehouse, nor should legal-hold records ever be deleted solely to make KPIs look good.

**Remember:** **Never equate detector match counts, newly verified asset counts, sensitive prevalence, and compliance.** Clearly **define N/E and scope/units/time, protect the denominator from missing assets, measure quality against independent ground truth, report UNKNOWNs honestly**, and connect discovery findings to **classification, minimization, access control, retention, and evidence-backed disposition**. Claim protection or deletion only within the **actual verified scope**.
