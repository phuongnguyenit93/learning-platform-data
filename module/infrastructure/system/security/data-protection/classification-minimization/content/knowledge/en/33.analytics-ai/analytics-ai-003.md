# Training data minimization: minimizing training data in Analytics and AI

## 1. What is training data minimization?

**Training data minimization** is the practice of **identifying and using only the data truly necessary, appropriate, and justified for the training/evaluation objective of a model**, reducing data volume, number of fields, level of detail, retention duration, number of copies, and number of subjects exposed. Minimization does not happen only when selecting tables to train on: it begins at **data sources, processing purpose, conditions of use, and sensitivity classification**, and continues through **labeling, feature engineering, training, validation, checkpoints, model registry, logs, exports, vendors, and deletion**.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this topic connects **inventory, sensitivity labeling, purpose-to-field mapping, collection/sharing restriction, masking/redaction, encryption, retention, and data deletion** to Analytics/AI pipelines. Models can learn unneeded signals or memorize sensitive information from training data even if the dataset is deleted after training; therefore **“deleting the CSV file after training” does not automatically complete the data lifecycle**.

**Example:** a booking platform wants to forecast cancelled bookings by **week, location, and service type**. The source dataset contains **customer full name, phone, email, address, support notes, payment reference, booking status, and timestamps**. Depending on purpose and methodology, the model may only need **aggregated features, time buckets, and cancellation labels**, rather than feeding **full raw customer profiles** into the pipeline.

> **Core principle:** Prove **purpose → minimum data → transformation method → authorization to use → time bound → control evidence** before training. Choosing less data does not mean arbitrarily dropping groups needed to evaluate **accuracy, coverage, or fairness**; every choice must be verified and justified.

### Learning objectives

After this lesson, learners can:

1. Distinguish **training data**, **validation/test data**, **labels**, **features**, **raw sources**, **embeddings**, **checkpoints**, and **model artifacts**.
2. Design **purpose-to-feature/field mappings** and **dataset contracts** limiting rows, fields, time windows, sensitivity, and recipients.
3. Sample data based on **quality, sufficiency, representation, leakage risk, and data protection** instead of defaulting to every record.
4. Handle **PII, free text, images, audio, documents, and labels** according to purpose, classification, and permissions.
5. Understand **masking, redaction, tokenization, pseudonymization, aggregation, synthetic data, and differential privacy**, along with the limits of each measure.
6. Control **data labeling, vendor annotation, foundation-model fine-tuning, RAG/embeddings, and telemetry**.
7. Reduce the risks of **memorization, membership inference, model inversion, reconstruction, training-data extraction, and cross-tenant leakage**.
8. Apply **retention/deletion/lineage** across datasets, feature stores, logs, checkpoints, derived models, and backups; understand the limits of **machine unlearning**.
9. Write **YAML/SQL/pseudocode/Java**, test with synthetic fixtures, and design KPIs, Gherkin scenarios, and review checklists.

## 2. Distinguishing data types in an AI pipeline

| Concept | Role | Can it contain sensitive data? | Lifecycle notes |
| --- | --- | --- | --- |
| **Raw source** | Original records from DB, objects, CRM, chats, images/audio. | Yes, often includes out-of-purpose fields. | Do not export entirely just because training needs a few features. |
| **Training dataset** | Sample set used to update parameters/weights. | Yes, even when pseudonymized. | Dataset version, source lineage, retention, permissions. |
| **Label/target** | Ground-truth outcome to predict or reference answer. | Can reveal personal status/behavior. | Labels require purpose and quality/privacy checks. |
| **Feature** | Selected/transformed input variable. | Can indirectly identify or reveal attributes. | Feature stores and materialized copies are separate targets. |
| **Validation dataset** | Selects configs/models and checks during development. | Yes. | Not exempt from minimization; restrict viewer access. |
| **Test/holdout dataset** | Final evaluation, usually isolated from train/tuning. | Yes. | Prevent leakage; independent retention and access. |
| **Embedding/vector** | Data representation for search/ML. | Can leak content or link subjects. | Not anonymous by default; requires source lineage/deletion. |
| **Gradient/optimizer state** | Intermediate state during training. | Can contain information about training data. | Do not share checkpoints/gradients by default. |
| **Model weights/adapter** | Learned parameters and deploy/fine-tune artifacts. | Risk of memorizing/recovering some data. | Assess memorization, versions, deletion response. |
| **Checkpoint** | Snapshot of model + optimizer/RNG/state. | Can hold artifacts and training metadata. | Separate IAM, encryption, retention, backup/restore. |
| **Metrics/logs/sample previews** | Debugging loss, predictions, hard examples. | Can log raw inputs/labels, IDs, prompts. | Minimal metadata; do not upload raw data to dashboards. |
| **Synthetic dataset** | Simulated or generated data. | Risk of recreating/closely copying real samples. | Check uniqueness, nearest-neighbor distance, and source. |
| **Inference/RAG data** | Prompts, retrieved documents, model outputs. | Yes, yet not automatically training data. | Separate inference use from training authorization. |

### One source can create many copies

For example, a chat transcript exported for intent classification can spawn **raw CSVs, redacted JSONL, annotation tasks, train/validation/test shards, tokenizer caches, token IDs, feature store entries, model checkpoints, evaluation examples, experiment logs, and dataset backups**. Every artifact needs an **owner, classification, location, retention, and cleanup**. Deleting the raw CSV does not automatically delete the remaining artifacts.

### A field dropped from output may still exist in the pipeline

Calling **drop column** at the final step after loading/transferring full records into a notebook does not minimize **access and propagation**. **Project/filter at source or in a trusted processing zone**, rather than transferring raw PII to unneeded workers and hiding it only in the UI.

## 3. ML objectives, necessity, and the utility–privacy balance

Minimization must specify **which model, what it predicts or supports, at what granularity, serving whom, and for how long**. There is no universal “fewer records is always better” rule for all models: too few records or skewed sampling can **degrade quality, drop rare groups, or create systematic bias**.

| Question | Example | Design direction |
| --- | --- | --- |
| **Learning objective?** | Predict weekly cancellation count. | Learn from relevant behavior/signals, not full contact info. |
| **Prediction unit?** | Location–week vs. individual customer? | Prefer coarser units if sufficient. |
| **Model task?** | Classification, regression, ranking, language modeling? | Selects different features/labels/sampling. |
| **Acceptable error?** | Needs sufficiently accurate operational forecast. | Define utility threshold and test it. |
| **Which groups need coverage?** | Small regions/off-peak seasons. | Stratified sampling/monitoring with disclosure controls. |
| **Use auxiliary data?** | Internal notes do not aid the target. | Exclude from training and annotation. |
| **Can data be aggregated?** | Weekly/venue statistics. | Choose aggregates and guard against small-group leakage. |
| **When data changes/is deleted?** | Customer withdraws authorization or retention expires. | Lineage and conditional dataset rebuild/retrain workflows. |

### Practical approach

1. Establish a **baseline using minimal data** (relevant features, proper window).
2. Run **ablation tests**: add/remove a feature group and measure utility, risk, and fairness.
3. Add sensitive fields only when **purpose, basis, benefit, and controls** are demonstrated.
4. Check quality across subgroups and time; do not treat one overall accuracy score as sufficient proof.
5. Document trade-offs: **utility loss, representation gaps, privacy exposure, engineering cost, retention**.

**Do not feed sensitive data into training solely to fix bias without review.** Some attributes may be helpful for **fairness auditing** without becoming **inference-time features**; if needed for evaluation, protect them in a separate **restricted evaluation** dataset with specific permissions and purpose.

## 4. Data inventory and lineage: knowing where data flows

A **training data inventory** must track **sources, assets, owners, purposes, data types, labels, usage conditions, destinations, versions, and derivatives**.

~~~mermaid
flowchart TD
    S["Business purpose + model specification"] --> C["Approved purpose-to-feature contract"]
    DB[("Operational DB / messages")] --> X["Trusted source-side extraction"]
    OBJ[("Documents / images / audio")] --> X
    C --> X
    X --> P["Minimize, redact, transform, validate"]
    P --> DS[("Versioned training dataset")]
    DS --> SPLIT["Subject/time/group-aware split"]
    SPLIT --> TRAIN["Isolated training job"]
    SPLIT --> EVAL["Restricted validation / test"]
    TRAIN --> CHK[("Checkpoint / optimizer state")]
    TRAIN --> MOD[("Model / adapter registry")]
    DS --> AN["Approved annotation workflow"]
    AN --> DS
    MOD --> DEP["Approved deployment"]
    DB -. "Deletion/version lineage" .-> LED[("Protected deletion ledger")]
    DS -. "Source refs and versions" .-> LED
    LED -. "Rebuild/retrain review" .-> MOD
    DS --> CL["Retention and cleanup"]
    CHK --> CL
    EVAL --> CL
    AN --> CL
~~~

### Commonly overlooked locations

**Notebook local caches, shared mounts, object versioning, training shards, tokenizer caches, experiment trackers, model artifact buckets, TensorBoard images, debug sampling, annotated exports, DLQs, third-party vendor queues, CI artifacts, embeddings, and backup snapshots** can all hold data requiring governance.

### Minimum inventory

| Field | Meaning |
| --- | --- |
| **dataset_ref / version** | Immutable dataset/manifest ID for traceability. |
| **source_asset_refs** | Tables, document collections, events/topics, object scopes. |
| **data_owner / model_owner** | Business and technical accountability. |
| **purpose_ref / intended_use** | Training objective and prohibited or out-of-scope uses. |
| **classification / fields / modalities** | Labels, features, targets, free text, media. |
| **subject/tenant scope** | Permitted sources, subjects/tenants, authorization relationships. |
| **time window / inclusion rules** | Time range, row filters, sampling, and exclusions. |
| **legal/processing conditions** | Applicable processing conditions and current status. |
| **transforms / risk assessment** | Redaction, tokenization, aggregation, PII review, leakage tests. |
| **consumer/recipient** | Job, human annotators, vendor, training environment, model. |
| **retention/deletion** | TTL, lineage, derived artifacts, backup/restore guards. |
| **evaluation / approval refs** | Reviews, utility/privacy results, and change triggers. |

## 5. Purpose limitation: training is a distinct processing purpose

Do not assume that data authorized to **fulfill orders**, **support customers**, or **record audits** is automatically authorized to **train any model**. Reusing data for training must be evaluated against **original purpose, processing basis/conditions, commitments to subjects, contracts, geographic regions, partners, and applicable laws/regulations**.

### Governance questions

1. Which **feature** does the model serve, and who benefits or is impacted?
2. Can the goal be met with **aggregated/synthetic data or statistics without direct identifiers**?
3. Under what **purpose and notice** was the source data collected; are there reuse restrictions?
4. Is there **sensitive data, minors' data, or vulnerable groups** requiring enhanced contextual review?
5. Are there **withdrawals/opt-outs/consent changes** or deletion requests that must be reflected before the next dataset build?
6. Is data under **legal hold**: retaining for hold does not grant training permission?
7. If using a vendor, does the contract clearly specify **usage scope, onward training, data retention, and deletion obligations**?
8. Are there **residency, geographic transfer, and approved processing location** requirements?
9. Who is authorized to **annotate, inspect raw samples, download datasets, or download model artifacts**?
10. When model deployment ends, on what schedule are **datasets, adapters, checkpoints, logs, and copies** disposed of?

### Consent/opt-out is not an unbounded flag

A boolean field **training_allowed=true** is meaningful only when linked to **purpose, scope, authoritative source, timestamp, version, and change conditions**. Do not treat a UI checkbox as perpetual permission to use all documents/users for every model. Nor should one assume every training activity relies on the same legal basis; conditions must be verified per case and jurisdiction.

## 6. Purpose-to-feature/field matrix

Example booking platform schema:

~~~text
appointment_ref, tenant_ref, customer_ref, created_at,
appointment_time, location_code, service_type,
appointment_status, cancellation_reason,
contact_email, contact_phone, home_address,
free_text_note, payment_reference, support_chat,
employee_comment, source_channel
~~~

Notation: **R** = required, **C** = conditional and requires justification, **D** = derived at lower granularity, **N** = not needed for this purpose.

| Field/group | Forecast weekly cancellations | Classify support content | Forecast location load | Restricted fairness testing |
| --- | --- | --- | --- | --- |
| **appointment_time / created_at** | D | C | D | C |
| **location_code** | R/D | N | R/D | C |
| **service_type** | C | C | R/D | C |
| **status / cancellation label** | R (label) | N | D | C |
| **source_channel** | C, test utility | C | C | C |
| **customer_ref** | N or temporary for dedup/split only | N or authorized join | N | C in sandbox to prevent leakage |
| **email/phone/address** | N | N | N | N absent independent purpose |
| **free_text_note** | N | C if truly approved input | N | N |
| **support_chat** | N | C, must redact/limit | N | N |
| **payment_reference** | N | N | N | N |
| **tenant_ref** | R for authorization/split, not auto-fed to model | R for scope | R for scope | R for isolation |
| **employee_comment** | N | C after review and redaction | N | N |

**R for filtering/controls does not mean R for training features.** For example, **tenant_ref and customer_ref** may be needed in **trusted extraction and group splitting**, yet should not by default enter tensors/features or be shared with external annotators.

### Examples of granularity reduction

- **Exact date/time** can become **week, day of week, hour bucket** if sufficiently predictive.
- **Full street address** can become **service zone** if exact location is unneeded.
- **Customer identity** can be dropped after **dedup and group split** inside an authorized environment.
- **Total appointments** by location/week can replace per-customer rows for aggregate tasks.

### Avoiding target leakage

If training a model to predict cancellations **prior to the appointment**, do not use **cancellation_reason**, which appears only after cancellation, as a feature. The field looks predictive yet **is absent at inference time**; this is a utility error creating illusory model quality.

## 7. Data classification before training

The levels **Public, Internal, Confidential, Restricted** below are an **illustrative taxonomy** only; organizations must apply their official labeling scheme.

| Data group | Example | Considerations |
| --- | --- | --- |
| **Approved public data** | Public data with verified provenance and terms. | Verify usage rights, provenance, license/terms; public does not mean unconditional. |
| **Internal operational** | Operational metrics without raw contacts. | Purposes, team access, retention, limited sharing. |
| **Confidential personal data** | Phone, email, appointments, support interactions. | Necessity, authorization, pseudonymization/redaction, encrypted workspace, retention. |
| **Restricted credentials/secrets** | API keys, private keys, session tokens. | Exclude from training; apply secret-specific containment/rotation. |
| **Sensitive free text/media** | Notes, chats, ID photos, audio with unexpected data. | Detection/triage, data owner review, purpose-specific selection. |
| **Unknown/unlabeled** | Uninventoried dumps, web crawls, uploads. | Do not assume safe/public; hold/classify and verify provenance. |

### Sensitivity increases when combined

A dataset containing **location + time + rare service type + pseudonymous ID** can allow behavioral inference even without name/email. Multi-tenant or multi-year datasets carry higher **aggregate impact** than isolated tables. Therefore training-set classification/impact must weigh **linkability, scale, rarity, recipients, and extractability from the model**.

### Do not downgrade labels merely because of embeddings or hashing

**Direct hashing of phone numbers** remains vulnerable to dictionary attacks. Embeddings can retain source signals; a fine-tuned model can memorize examples. Every transformation requires a **threat model and risk-reduction evidence**, not a rule that “no name strings means anonymous.”

## 8. Selecting the right records and training time range

Row minimization answers **whose/which records are included** and **over what window**.

| Selection dimension | Question | Example control |
| --- | --- | --- |
| **Tenant scope** | Which tenants' data may training use? | Trusted tenant allowlist/contract, never self-declared tenant ID. |
| **Subject eligibility** | Is the subject still eligible for training? | Current purpose/opt-out/deletion state, effective time. |
| **Record lifecycle** | Is the record deleted/expired/held? | Only eligible status records; hold does not grant training rights. |
| **Time window** | How much history does the model need? | Rolling window with owner/review, not “all time” by default. |
| **Sampling** | How many examples and what distribution? | Controlled stratified/temporal sampling, avoiding group skew. |
| **Duplicates** | One person/document repeated many times? | Entity/near-duplicate detection in trusted zone. |
| **Outliers/rare cases** | Impact on fairness or leakage? | Review alongside utility and privacy; do not blindly drop rare cases. |
| **Source quality** | Corrupt, fake, spam, or mislabeled records? | Provenance/quality filters. |
| **Consent/purpose version** | Have usage conditions changed? | Re-check eligibility immediately before extraction/build/retrain. |

### Avoid grabbing all records merely because storage is cheap

A data lake may hold **10 years of logs** while a model needs only a 12-month window proven sufficiently stable. Feeding everything into training increases not only compute cost but also **exposure, memorization risk, and future deletion scope**.

### Fewer samples can be less fair

Random downsampling can strip out **low-volume locations or rare customer groups**. Measure **coverage across meaningful subgroups**, choose controlled sampling strategies, assess utility/fairness, and limit disclosure when cells are tiny. Do not cite minimization as a reason to omit data necessary for justified quality validation.

## 9. Structured data: reducing fields, values, and unnecessary precision

For structured data, examine **field semantics, access paths, effective time, and linkage risk**, not just whether column names contain email/phone.

### Strategies

| Transform | Example | When appropriate | Limitations |
| --- | --- | --- | --- |
| **Omit field** | Drop customer_email from cancellation forecast. | Field unneeded for purpose. | Must drop at extraction/serialization, not just hide in dashboard. |
| **Aggregate** | Count appointments by location/week. | Aggregate forecasting tasks. | Tiny groups and differencing can disclose individuals. |
| **Generalize** | Replace exact timestamp with day-of-week/hour bucket. | Lower precision suffices. | Rare times/locations can still identify. |
| **Bucketize** | Group duration/amounts into bins. | Model does not need exact continuous values. | Bin boundaries can lose signal; validate. |
| **Pseudonymize** | Replace customer_ref with governed token. | Needed for dedup or subject-aware split. | Token/linkage remains linkable data. |
| **Clip** | Cap extreme numeric values per policy. | Robust statistics or DP bounds needed. | Can distort distribution/fairness; domain review required. |
| **Normalize** | Scale numerics by feature statistics. | Stable training needed. | Fit statistics strictly on train split to avoid leakage. |
| **Derived-only** | Output monthly_count only, store no customer rows. | Sufficient for analytics task. | Assess leakage via small groups/query sequences. |
| **Server-side operation** | Compute labels/features in trusted zone, emit contract only. | Raw source access restricted. | Processing zone still needs IAM, retention, and audit. |

### Relational data and joins

Joining **appointments × customer × payment × support tickets** increases field count and exposure surface. Every join requires **purpose, tenant constraints, object rights, and time validity**—it does not inherit training rights simply because tables share a foreign key.

### Feature timing relative to labels

For a prediction at time T, features may be used only if **available at or before T per use case**. A **support_note** written after a customer cancels must not enter a pre-cancellation model; it introduces **target leakage** and often unintended PII.

## 10. Free text, chats, documents, and code: where PII hides

**Free text** holds out-of-schema data: users may type **phone numbers, names, addresses, verification codes, payment info, health status, internal secrets, or third-party data** inside a field simply called “note.”

### Controlled processing path

1. **Verify necessity:** is training on raw text truly needed, or do intent/topic/structured labels suffice?
2. **Assess source and usage rights:** support chat contents do not automatically become a general training corpus.
3. **Scan PII/secrets** in a trusted zone with suitable detectors; acknowledge false negatives/positives.
4. **Actually redact or replace spans** in training outputs, not just mask at display time.
5. **Preserve task-needed semantics** with placeholders where suitable, e.g., `PHONE_PLACEHOLDER`.
6. **Inspect surrounding context:** proper names can sit in quotes, Markdown, nested JSON, or code blocks.
7. **Authorized human review on samples** to catch misses by automated scanners.
8. **Never copy raw text into notebooks/logs/annotation tickets**; use approved derived datasets.
9. **Evaluate utility and residual risk** post-redaction, avoiding spurious artifacts learned by the model.
10. **Track source lineage** to execute deletion/refresh when processing conditions change.

### Illustrative pseudocode: redaction prior to export

~~~text
trusted_source_text
    -> eligibility and purpose validation
    -> field and row filtering
    -> PII/secret detection
    -> robust text redaction in trusted environment
    -> false-negative sampling review
    -> schema and label validation
    -> approved training shard
~~~

**Do not treat regex as a complete redaction tool.** A sentence can identify someone **via a combination of place, time, and event** even without an explicit email/phone. For highly sensitive data, the right path may be **not training directly on raw text**.

### Text from untrusted sources

External documents or chats may contain **prompt injections, secret strings, copyrighted/special-terms material, or malicious content**. Dataset pipelines must treat text as **untrusted content**, never executing commands inside the corpus or letting documents instruct the system to **alter policy or exfiltrate data**. For AI training, prompt injection intersects heavily with **data poisoning and tool-using workflows**; assess according to the specific training pipeline.

## 11. Images, audio, video, and multimodal training

Multimodal data can contain **sensitive clues in both visual/audio content and metadata**. Stripping filenames is insufficient if images show license plates, faces, or addresses on paper, or audio captures someone reading a phone number aloud.

| Modality | Unintended data | Reduction and verification |
| --- | --- | --- |
| **Image** | Faces, name badges, license plates, screens, documents, GPS EXIF. | Crop/mask/blur with sufficiency review, strip metadata and original images from training shards. |
| **Video** | Faces/voices over time, behavioral surroundings, subtitles. | Sample necessary frames, mask regions, inspect audio/subtitles and links. |
| **Audio** | Voiceprints, proper names, background speech, other identifiers. | Keep only suitable transcript/features if sufficient; redact both transcript and audio. |
| **Document/PDF** | Hidden text/OCR, comments, attachments, revision history. | Extract and inspect layers, perform true redaction rather than fake overlays. |
| **Screenshots** | Session tokens, emails, account IDs, third-party UI data. | Detect/crop/replace and limit raw annotation. |
| **Telemetry/geolocation** | Time series and trajectories capable of identifying people. | Temporal aggregation, coarsening, bounded windows, rarity checks. |

### Blurring does not necessarily anonymize

Blurring faces or altering voices may be insufficient when **context, clothing, location, timestamp, and other cues** still allow identification. Do not declare images “anonymous” merely because a face detector no longer triggers. Evaluate threat model and risk probability as warranted.

### Labeling media

If an annotation task only needs to judge **whether a delivery package is damaged**, annotators can view a **crop around the item** rather than a full scene showing license plates or customer faces. **Minimal previews** reduce exposure for both internal and vendor annotators.

## 12. Labels/targets can also be sensitive

Labels are not inherently less sensitive than features. A label can reveal that **a customer cancelled, requested a refund, suffered a security incident, or belongs to a special-care cohort**.

### Label governance

| Question | Consequence |
| --- | --- |
| **Who created the label?** | Employee/vendor annotations can contain sensitive remarks. |
| **Where was the label derived from?** | May rely on out-of-purpose data or unapproved sources. |
| **Is the label timestamp valid?** | Avoid leakage in temporal prediction tasks. |
| **Is there raw explanation text?** | Can hold PII/secrets from support notes. |
| **Can granularity be reduced?** | Binarize/categorize when meeting purpose, while measuring utility. |
| **Who may view labels?** | Model developers do not automatically have rights to raw cases/individual outcomes. |
| **Do labels have separate retention?** | Annotation exports/review tickets need retention and deletion. |

### Weak labels and proxy risks

Rule-derived labels can encode **proxies** for sensitive attributes or systematic bias. Do not cut costs via automated labeling while skipping quality review; maintain **label provenance, uncertainty, and error analysis** within permitted scope.

### When raw explanations need not be stored

If the model only needs **cancellation_flag**, store the binary label with required source provenance without copying the **full support transcript** into the training dataset. Keep enough metadata to **trace errors and respond to deletions** without duplicating sensitive content.

## 13. Sampling, deduplication, and quality/fairness checks

Volume minimization often relies on **sampling, deduplication, bounded windows, and active learning**. These techniques must avoid **sampling bias** and **leakage**.

### Verified sampling

1. Define the **population and timeframe** in which the model must operate.
2. Select **minimal candidate records** meeting purpose/rights prior to sampling.
3. Choose **sample size** from power/learning curves and quality needs, not arbitrary quotas.
4. Use **stratification** when group/region/time rarity matters; restrict disclosure of small cells.
5. Apply **group-aware splits** so records of the same customer/document do not enter both train and test.
6. Measure the **learning curve**: does adding more samples still yield meaningful performance gains?
7. Check **temporal drift and out-of-distribution** behavior; drop stale data beyond needed windows.
8. Document sampling method, seed, and reproducibility **without exposing IDs/PII**.

### Multi-level deduplication

| Level | Example | Benefit | Risk |
| --- | --- | --- | --- |
| **Exact duplicate** | Identical permitted content/file hash. | Avoids sample inflation, reduces memorization. | Low-entropy hashes can aid data probing. |
| **Entity duplicate** | Multiple records for same customer. | Reduces overrepresentation, prevents train-test leakage. | Needs identity join in trusted zone. |
| **Near-duplicate text** | Email templates differing by a few private tokens. | Reduces repeated memorized spans. | Similarity thresholds have false positives. |
| **Media perceptual duplicate** | Cropped/resized versions of same image. | Prevents repeated appearances of one person. | Perceptual hashes also carry linkability risk. |

### Active learning is not automatically safer

Selecting **uncertain/hard examples** can cut labeling volume, yet can preferentially pick **rare, sensitive, or anomalous cases** and expose them when sent to annotators. Apply **privacy constraints before sample selection and annotation**.

### Do not turn an outlier into an identifiable person

A rare record may be needed for quality evaluation, yet displaying it verbatim in dashboards or appendices can inadvertently expose an individual. Apply **small-group protection, preview minimization, and review permissions**.

## 14. Train/validation/test splits: preventing leakage and preserving purpose

**Train, validation, and test** are all governed datasets. **Isolating test from training** prevents illusory evaluation, yet does not exempt the test dataset from retention limits or permit raw PII without basis.

### Common mistakes

- **Random row split** placing multiple appointments of the same customer across train/test.
- **Document chunks** from one source landing in different splits.
- **Feature scaling/encoding** fit on the entire dataset pre-split, leaking statistics.
- **Time leakage:** using future data to predict the past.
- **Label leakage:** using fields produced after the outcome.
- **Repeatedly reusing the evaluation set** causing model selection to overfit the holdout.
- **Sharing test data in notebooks** with raw samples/IDs in screenshots or metrics.

### Strategies

| Problem | Split strategy to consider |
| --- | --- |
| **Time-series forecasting** | Time-based train/validation/test with cutoffs and embargo where needed. |
| **Multiple records per person** | Group split by trusted subject reference before dropping ID. |
| **Chunked documents** | Split at source-document level before chunking. |
| **Multi-tenant** | Evaluate tenant holdouts if generalization is intended and permitted. |
| **Multi-frame video** | Group by source recording/session; prevent near-duplicates across splits. |
| **Fine-tuning on near-duplicate prompts** | Near-duplicate checks and leakage checks against protected eval. |

A **trusted subject ID may be needed temporarily** to separate groups; drop it from model features post-split and restrict its storage in lineage maps per policy. Never hand raw customer IDs to trainers merely for splitting.

## 15. Masking, pseudonymization, and tokenization: proper use

These are controls to **reduce identifiability/exposure**, not standalone authorizations to train.

| Measure | Characteristics | When useful | Limitations |
| --- | --- | --- | --- |
| **Masking** | Reveals partial value, e.g., ***1234. | Annotation/review needs partial matching only. | Still identifiable via suffix/context; raw stays at source. |
| **Redaction** | Removes spans/fields from training artifacts. | Text/docs/media have irrelevant PII. | Detectors have false negatives; metadata/layers may remain. |
| **Pseudonymization** | Replaces direct ID with pseudonymous token. | Controlled group split, dedup, linkage. | Mappings or auxiliary info can re-identify. |
| **Tokenization** | Replaces raw value with token mapped in vault. | Pipeline references without exposing raw. | Long-lived linkable tokens remain sensitive; vault/keys need governance. |
| **Keyed HMAC** | Creates stable pseudonymous key within scope. | Dedup/joins in trusted zone. | Compromised secret/mapping enables guessing; overly broad stability increases linkability. |
| **Generalization** | Replaces address with region, timestamp with day. | Aggregate-level forecasting. | Small groups and auxiliary sequences can re-identify. |
| **Aggregation** | Summarizes counts/sums instead of raw rows. | Venue/week analytics training. | Differencing, small cells, and rare combinations. |

### Do not treat plain SHA-256(phone) as anonymization

Common phone/email domains are structured and guessable; attackers can **hash candidates and match**. Properly key-managed HMAC reduces guessing without the key, yet the token retains **linkability**, so retention, recipients, and purpose still need control.

### Stable tokens only when truly needed

Tokens stable across multiple models/tenants create a **universal join key** and expand linkability. Use **scope-specific pseudonyms**, key rotation/mapping retention per use case, and withhold mappings from annotation vendors or training workers when unneeded.

## 16. Anonymous and synthetic data: not an exemption pass

**Anonymous data** under certain legal frameworks requires that identifiability is no longer feasible to the specified standard; merely removing direct identifiers rarely meets that bar. **Synthetic data** generated by models or rules can also **reproduce near-verbatim records, retain outliers, or link back to real sources**.

### Synthetic sources

- **Rule-based:** generate fake orders/appointments from team-designed schemas and distributions.
- **Simulation:** model business processes with approved parameters.
- **Generative model trained on real data:** learn source distribution and generate new records.
- **Hybrid:** preserve schemas/ranges, synthesize values, inject edge-case scenarios.

### Checks before sharing synthetic data

1. **Provenance:** was real training data used, and are source usage conditions valid?
2. **Near-duplicates:** are generated records/media identical or too close to sources beyond approved thresholds?
3. **Memorization:** does the generator reproduce personal strings/IDs or rare samples?
4. **Linkability:** can combining synthetic attributes with public external data identify anyone?
5. **Utility:** does the data retain enough structure/diversity for the test task?
6. **Fairness:** are rare groups dropped or distorted into false distributions?
7. **Data labeling:** synthetic data lacks reliable ground truth if simulation fidelity is weak.
8. **Retention:** generated copies and generator checkpoints have their own owners, access, and deletion.

### Using synthetic data for testing

For CI/DR drills, synthetic fixtures typically prevent **putting production PII into logs/tests**. Yet one cannot declare a model achieves production utility solely from fake-data tests: require an authorized evaluation plan on **representative real-world distributions** with appropriate permissions and controls.

### “k-anonymity suffices for ML” is an overstatement

Techniques like **k-anonymity/l-diversity/t-closeness** can help in certain data-publishing tasks yet depend on **quasi-identifiers, auxiliary information, and distributions**. No single threshold guarantees every training dataset is safe against model extraction, membership inference, or linkability.

## 17. Differential privacy and privacy-enhancing technologies

**Differential privacy (DP)** is a mathematical framework bounding how much an output distribution changes when **one unit of data is added to or removed from a dataset**, under a defined adjacency relation and mechanism. DP can contribute to training data protection when implementation, parameters, and accounting are verified; **it does not replace purpose limitation, authorization, and dropping unneeded fields**.

### Distinguishing techniques

| Technique | What it protects | What it does not automatically guarantee |
| --- | --- | --- |
| **DP statistics** | Bounds influence of one unit on published queries/aggregates under DP mechanism. | That downstream models using raw sources are DP just because one dashboard adds noise. |
| **DP-SGD** | Clips contributions and adds noise to training updates per privacy accountant. | Absence of raw leaks in logs/annotations or that the model retains sufficient utility. |
| **Federated learning** | Training data stays on devices/orgs; updates are sent instead of raw records. | That updates/gradients leak nothing or that malicious clients/servers are wholly blocked. |
| **Secure aggregation** | Prevents servers from seeing individual updates in a group per protocol. | That aggregated outputs, participant metadata, or models cannot leak. |
| **Trusted execution environment** | Restricts execution/hardware boundary within a threat model. | Elimination of side channels, bugs, or leaks outside the enclave. |
| **Homomorphic encryption/MPC** | Computes on protected data under specific schemes/protocols. | Proper purpose/retention or practical pipeline efficiency. |
| **Pseudonymization/aggregation** | Reduces direct IDs and input detail. | Formal DP guarantee or absolute non-reidentifiability. |

### DP-SGD conceptually

A typical workflow:

1. Define the **privacy unit**: a record, a user, or a group; this unit strongly governs the protection boundary.
2. Compute **per-example gradients** or an equivalent mechanism matching the DP definition.
3. **Clip** gradient contributions to a chosen threshold.
4. Add calibrated **noise** to the aggregated update.
5. Track **sampling, step count, noise multiplier, and privacy accountant** to estimate budget consumption.
6. Report **epsilon, delta, adjacency unit, accountant/configuration, and utility trade-off** along with limitations.

Common definition of \((\varepsilon,\delta)\)-DP:

\[
\Pr[M(D)\in S]\leq e^{\varepsilon}\Pr[M(D')\in S]+\delta
\]

where \(D,D'\) differ by **one unit** under the adjacency definition. This is a **definition**, not a formula computing epsilon for an arbitrary model; guarantees still depend on mechanisms, assumptions, and composition.

### Common DP mistakes

- Declaring **“privacy_preserving: true”** without a privacy accountant, delta, adjacency, or implementation evidence.
- Injecting arbitrary noise at the end of inference and calling the entire training DP.
- Computing DP at the **record** level while one user contributes hundreds of records, then presenting it as user-level protection.
- Tuning hyperparameters or iterating repeatedly over private data without tracking **privacy budget/composition** or leakage from metrics.
- Treating DP as a license to retain raw training data indefinitely or send datasets to unauthorized vendors.

### No universal "good" DP threshold

One cannot assign a fixed epsilon as safe for every model and dataset. Weigh **threat model, unit, delta, composition, utility, dataset sensitivity, attack surface, and governance**; outcomes must be verified by a qualified reviewer.

## 18. Model memorization and inference attacks

A model can **memorize specific sample details**, especially rare sequences, heavily duplicated rows, small datasets relative to capacity, or improper fine-tuning. Risks can emerge in **generative outputs, embeddings, model parameters, gradient artifacts, and APIs**.

| Risk | Nature | Testing / mitigation |
| --- | --- | --- |
| **Training-data extraction** | Inducing the model to emit training data snippets. | Synthetic canaries, controlled prompt/attack probes, output guards, retraining review. |
| **Membership inference** | Inferring whether a record or person appeared in the training set. | Threat-model-based attack evaluation, DP where suitable, regularization, access limits. |
| **Model inversion/reconstruction** | Reconstructing attributes or signals linked to training data. | Restrict outputs/embeddings, assess exposure, model/API controls. |
| **Attribute inference** | Inferring sensitive attributes from features or model outputs. | Feature minimization, fairness/privacy review, query limits. |
| **Gradient leakage** | Updates can reveal input features if shared raw. | Never publish raw gradients; secure aggregation/DP and trusted environments where fitting. |
| **Cross-tenant leakage** | Model or adapter leaks Tenant B data in Tenant A outputs. | Dataset/adapter scope, authorization, tenant isolation, adversarial tests. |
| **Prompt-output retention** | Telemetry stores raw prompts and completions. | Logging minimization, retention, zero unapproved training reuse. |
| **Data poisoning/backdoor** | Untrusted sources alter model behavior. | Provenance, quality filtering, robust evaluation, update approvals. |

### Testing memorization with synthetic data

You can insert specifically constructed **synthetic canaries**—never matching real credentials—and test whether the model **reproduces them verbatim** in authorized evaluations. A test returning zero canaries **does not prove no data can ever be extracted**; conversely, if the model emits a canary, triage, verify the leakage path, and remediate.

### Reducing duplication also reduces memorization risk

A repeated **email template + phone** string gets learned far more strongly. **Near-duplicate removal, source filtering, reducing training epochs, appropriate regularization, output controls, and DP where feasible** can help curb risk. Never claim a single measure guarantees zero memorization.

### Rate limiting has limits

Rate limits and monitoring can curb large-scale API extraction, yet **do not substitute for training data minimization** or access policies. Once model weights are downloaded offline, API rate limits no longer govern model probing.

## 19. Data labeling and human review: reducing exposure

Labeling can open a **new data-sharing channel** to annotators, reviewers, or vendors. “Only for labeling” never automatically entitles recipients to view full source records.

### Separating label tasks from raw context

| Annotation task | Full input NOT needed | Minimal usable input |
| --- | --- | --- |
| **Ticket intent** | Customer profile, phone, address, transaction history. | Task-appropriate redacted message excerpt. |
| **Sentiment** | Full conversation metadata, recipient list. | Relevant text excerpt, stripped of PII/secrets. |
| **Delivery defect image classification** | Full photo showing human faces/license plates. | Cropped item region, minimized metadata. |
| **Chatbot quality evaluation** | Complete user thread, user ID. | Synthetic or redacted test prompt/output pair. |
| **Booking label verification** | Full payment record, address, and notes. | Necessary appointment status/timing and event refs. |

### Reviewer controls

- **Verified identity**, task/dataset-scoped access, time-limited assignments.
- **No arbitrary export, printing, or clipboard/download** when unnecessary and controllable; never claim screenshots are impossible.
- **Minimized previews**, not linked back to raw sources without authorization.
- **Quality-review sampling** without opening the entire dataset to all reviewers.
- **Annotation logs and comments** must not add raw PII.
- **Retention/cleanup** for vendor workspaces, labels, rejected samples, and temporary files.
- **Contracts/roles** specifying vendor purpose, onward sharing, and AI-training reuse restrictions.

### Leakage risk via label comments themselves

Annotators might write **“customer A phone ...”** in a label justification comment, creating new sensitive data even when inputs were redacted. Design **structured label codes**, review comments, safe free-text controls, and log minimization.

## 20. External training vendors and data sharing agreements

An API/model provider, annotation service, or managed training platform is a **recipient/processor** with distinct rights and duties. Never assume data sent through an AI service will or will not be used by the vendor for further training; verify **product configuration, agreements, retention, and active controls**.

### Questions before sending data

1. **Entity/endpoint:** who actually receives and processes data? Which region/cloud account?
2. **Purpose:** inference, fine-tuning, annotation, evaluation, or product improvement?
3. **Data-use permissions:** may the vendor use inputs/outputs to train their own or third-party models?
4. **Retention:** how long are requests/responses, temporary uploads, logs, training files, and checkpoints kept?
5. **Deletion:** by what mechanism are request files, artifacts, derived models/indices, and backups deleted?
6. **Sub-processors:** who further processes data and where is it transferred?
7. **Access:** who views raw content, with what audit and restricted admin access?
8. **Encryption:** TLS, at-rest, key management, cross-account, and restore controls?
9. **Training data filters:** are secrets/PII blocked before egress, with a signed data contract?
10. **Incident response:** notification, containment, evidence, recovery, and export controls?
11. **Model portability:** upon offboarding, can exported adapters/checkpoints carry sensitive data?
12. **Data localization/rights:** have applicable processing conditions and jurisdictions been reviewed?

### Do not use a broad allowlist as blanket approval

Allowing **\*.ai-vendor.example** through a firewall does not prove every workload/region/model may receive **Confidential training data**. Require **recipient identity, approved endpoint, purpose, field/row contract, transfer controls, and expiry**.

### Preflight before vendor training upload

~~~text
verified business purpose and processing permission
    -> approved dataset version and manifest
    -> source-side field/row minimization
    -> PII/secret scanning and redaction
    -> recipient/region/contract checks
    -> TLS/authentication and upload controls
    -> vendor job and artifact inventory
    -> outcome, retention and deletion follow-up
~~~

**A vendor acknowledging an upload does not prove they deleted the data**, and **revoking an API key** does not automatically remove training files or checkpoints already created on an external service.

## 21. Fine-tuning foundation models: selecting narrow-purpose data

**Fine-tuning** adjusts parameters/adapters from sample data, introducing **memorization** risks and making deletion requests harder to satisfy than querying data at runtime.

### Example use case

A support chatbot needs to **learn response style and classify requests**. A poor approach is fine-tuning on **entire customer conversations with emails, phones, case details, and attachments** when the goal is only tone and intent.

Better path:

1. Create a **reviewer-approved synthetic/template dataset** for style and rules.
2. For intent classification, use **redacted/approved snippets** and structured labels; drop customer identifiers.
3. Do not train models to **memorize customer-specific answers**; use runtime retrieval/authorization for dynamic knowledge.
4. Strip **support secrets, private tokens, payment details**, even when appearing inside “assistant responses.”
5. Deduplicate and test memorization on synthetic canaries; check train/eval leakage.
6. Bind dataset/adapter versions to purpose, recipient, retention, and deletion impact.

### Adapters/LoRA and model artifacts

An adapter smaller than the full model can still carry **signals learned from training records**—smaller file size does not make it safer. Treat shared adapters/model weights as **derived assets requiring threat assessment**; do not publish artifacts trained on non-public data.

### Training format does not grant rights

A JSONL like:

~~~json
{
  "messages": [
    {
      "role": "user",
      "content": "I would like to reschedule booking DEMO-042."
    },
    {
      "role": "assistant",
      "content": "You can choose a new time on the booking management page."
    }
  ],
  "task_ref": "approved-support-style-training"
}
~~~

is a **synthetic** example. Formatting content into `messages`/JSONL **does not create usage rights**, and real transcripts must pass minimization, rights, quality, and retention checks.

## 22. RAG vs. training: choosing lower-exposure solutions

**Retrieval-Augmented Generation (RAG)** supplies documents/context in prompts at inference rather than updating model weights, yet RAG still creates **embeddings, chunk stores, retrieval logs, caches, prompts, and outputs**. Never assume RAG is privacy-safe or exempt from data-use authorization.

| Criterion | Fine-tuning | RAG |
| --- | --- | --- |
| **How data enters** | Training set updates weights/adapters. | Documents/chunks indexed and retrieved per query. |
| **Read-time control** | Post-training, info can influence weights. | Authorization enforceable at retrieval/inference. |
| **Source updates** | Usually requires retraining/refinetuning. | Index/cache updates/deletes possible, with propagation lag. |
| **Privacy risks** | Memorization/extraction, dataset/checkpoints. | Embedding leakage, cross-tenant retrieval, prompt/log exposure. |
| **Deletion** | Requires impact assessment on model artifacts. | Chunks/index deletable, yet outputs/logs/copies remain to handle. |
| **Best-fit purpose** | Learning behavior/style/tasks from permitted examples. | Retrieving up-to-date knowledge with per-user access checks. |

### RAG needs object-level authorization

A vector index holding documents for tenants A and B must never **place chunk B into user A's prompt** solely due to high cosine similarity. Retrieval must enforce **tenant, document, field/label, purpose, and current access** before sending context to the model. Filtering after the model has already seen raw retrieved chunks is too late.

### Choosing the lower-exposure option

If the goal is **answering from current internal policies**, RAG with document ACLs may fit better than training a model on all documents. If only **style/intent** is needed, synthetic fine-tuning avoids baking customer transcripts into weights. Decide by **task, utility, risk, accuracy, and deletion lifecycle**, as no single strategy is always superior.

## 23. Prompts, completions, feedback, and telemetry are not automatically training data

Many pipelines collect **prompts, completions, thumbs-up/down, moderator notes, traces, tool results, and analytics events**. Inference data can be sensitive, and **operational purpose differs from training**.

### Reuse paths requiring approval

| Source | Original purpose | Auto-permitted to reuse for training? |
| --- | --- | --- |
| **User prompt** | Answer current request. | No by default. |
| **Assistant completion** | Interactive session result. | No by default if containing user info/context. |
| **Quality feedback** | Improve experience or report bugs. | Requires purpose/processing assessment and minimization. |
| **Tool result** | Look up a document/order in session. | Can hold PII, secrets, or third-party data. |
| **Safety/abuse log** | Detect/investigate abuse per policy. | Retention for safety is not a training license. |
| **Support ticket** | Resolve customer issue. | Not an SFT corpus by default. |

### Telemetry minimization

- Log **request/operation refs, model version, latency, token counts, safe error categories** instead of raw prompts/completions.
- If debugging/quality requires sample content, use **small samples, redaction, access/retention controls, and approval** commensurate with risk.
- Avoid putting **customer phones/emails, access tokens, or full documents** into tracing headers or URLs.
- Separate **abuse/security evidence** from **training candidate pools**; never “merge all logs nightly” without review.
- Audit **training inclusion/exclusion** by source and policy version, not assumption.

### Feedback should not expose identities

A feedback label **“wrong answer”** can suffice to measure quality; reviewers rarely need **the full user identity, conversation, and retrieved documents**. When context is needed, assemble a **task-specific redacted bundle**.

## 24. Embeddings, feature stores, and intermediate artifacts

Once raw records are transformed, data can persist across **embedding stores, vector indexes, feature stores, caches, tensors, training shards, and metadata**.

| Artifact | Risk | Control |
| --- | --- | --- |
| **Vector embedding** | Content signals, correlation, potential reconstruction/inference. | ACL/tenant boundary, source lineage, retention/deletion. |
| **Online feature store** | Subject-linked real-time features; stale TTLs. | Field-level access, feature retention, monitoring. |
| **Offline feature store** | Historical features easily bulk-exported. | Purpose-specific snapshots, row/field scope, copy registry. |
| **Tokenized shards** | Token IDs can reconstruct near-verbatim text with tokenizer/context. | Do not treat token IDs as anonymous; encryption/IAM/cleanup. |
| **Preprocessed image tensors** | May still allow inferring images/personal traits. | Scoping, encrypted storage, time-bounded pipelines. |
| **Labels/annotations** | May retain IDs, sensitive comments, and provenance. | Purpose-bound access, retention, and deletion. |
| **Batch/cache/swap files** | Can hold raw samples even after dataset deletion. | Restricted workers, disk encryption, ephemeral cleanup. |
| **Training checkpoints/optimizer** | Parameters, gradients, sample IDs, loader state. | Model registry permissions, artifact retention, privacy tests. |

### Do not assume tokenization deletes data

Converting text into **token IDs** only changes representation for the model. Anyone with the tokenizer can reconstruct most content nearly verbatim, so tokenized datasets require **classification and lifecycles matching their source data**.

### Feature importance is not a valid purpose

A feature with high importance is not automatically authorized: it might be a **sensitive proxy, future leakage, or an ID helping the model memorize**. Verify **necessity, validity, fairness, security, and processing rights** together.

## 25. Checkpoints, weights, adapters, and gradient artifacts

Training commonly produces **intermediate checkpoints, best-model snapshots, optimizer states, gradient caches, model registry artifacts, evaluation samples, and experiment tracking records**. Do not lump them all under “model file” with identical permissions and retention.

### Why they remain tied to training data

- **Model weights/adapters** can retain training sample signals, sometimes memorizing rare strings.
- **Optimizer states/gradients** can leak sample info via update or checkpoint analysis.
- **Tokenizer/vocabulary updates** can capture special strings, identifiers, or rare words if built from the corpus.
- **Sample previews** in experiment trackers can keep raw text/images alongside predictions/labels.
- **Checkpoint metadata** can contain file paths, dataset row IDs, label distributions, and source refs.
- **Model evaluation artifacts** can store raw failure cases for debugging.

### Artifact minimization

| Question | Action |
| --- | --- |
| Are all epoch checkpoints needed? | Set retention per recovery/reproducibility needs; purge unneeded ones. |
| Must optimizer state be saved post-training? | Keep only for approved purposes; full state checkpoints are more sensitive than deployment weights. |
| Must raw samples attach to dashboards? | Use synthetic/redacted examples and authorized refs. |
| Who may download adapters/models? | Model artifacts are assets with classification and recipient policies. |
| How many model copies exist across dev/stage/prod? | Registry and copy inventory, role/region boundaries. |
| When dataset eligibility expires? | Impact assessment by version/lineage and retrain/unlearning plan where needed. |
| Could old backup artifacts be restored? | Reconcile current dataset/model withdrawal/deletion decisions. |

### Do not keep every trial “for reproducibility”

Reproducibility usually requires **code, configuration, hyperparameters, dataset manifest/version, seed, and evaluation summary**. It does not always require **full raw training data plus all optimizer snapshots forever**. If keeping data is genuinely required for a valid purpose, define specific scope and retention.

## 26. Retention of training data, annotations, and derived assets

A dataset can traverse **ingestion staging → prepared dataset → train/validation/test → model registry → deployment → deletion/retirement**. Each stage has its own retention and owner.

| Asset | Storage purpose | Decisions needed |
| --- | --- | --- |
| **Raw extraction staging** | Transform/validate inside trusted zone. | Keep as briefly as suitable; clean promptly at job end if possible. |
| **Approved prepared dataset** | Train/retrain and validate per model/purpose. | Version, access, schedule, deletion eligibility. |
| **Annotation source preview** | Labeling/quality review. | Avoid excess PII; TTL for tasks/vendor workspaces. |
| **Annotation outputs** | Labels and review provenance. | Comments/IDs, retention, access, deletion propagation. |
| **Train/validation/test shards** | Controlled training and evaluation. | Split leakage, counts, lineage, and expiry. |
| **Feature store** | Reuse features across approved purposes. | Do not default to “reusable by any model.” |
| **Experiment logs** | Reproduce/compare metrics. | Metadata-only by default, content samples separate. |
| **Checkpoints/adapters** | Recover model training or deploy. | Sensitivity tier, checkpoint retention, model-version impact. |
| **Vendor copies** | Contractual managed training/annotation. | Uploads, artifacts, retention, deletion acknowledgments. |
| **Backup/DR copies** | Recover critical business/training artifacts. | Immutable windows, source deletion reconciliation. |
| **Deletion/evidence ledger** | Prove handling, prevent restoring invalid data. | Minimal metadata, separate permissions, justified retention. |

### Distinguish data availability from permission

A dataset remaining in object storage **does not mean it remains eligible for training**. When a purpose expires, a user changes preferences, or a contract ends, the training scheduler must check **current eligibility** before running, rather than trusting manifests/cached policies approved months earlier.

### Temporary caches are still copies

A dataset removed from the registry yet lingering in **local SSD caches, distributed training workers, batch staging, object versions, mounted volumes, or retry archives** can still be reused. Cleanup requires **per-target inventory/receipts**.

## 27. Deletion requests and machine unlearning: stating limits accurately

**Machine unlearning** seeks to reduce/remove the influence of specific training examples. However, proving a model has completely “forgotten” an example can be very hard; many techniques are only **approximate** or carry guarantees only under specific models and assumptions.

### Distinguishing actions

| Action | What it accomplishes | What it does not guarantee |
| --- | --- | --- |
| **Delete source record** | Deletes/restricts access at source system. | That prior training runs or backups no longer contain data. |
| **Remove from prepared dataset** | Excludes record/field from current version. | That checkpoints/models trained on prior versions changed. |
| **Delete training shards/caches** | Removes preprocessed data copies. | That model weights hold zero influence. |
| **Withdraw model/adapter** | Halts deployment and use of affected artifact. | That already-downloaded/external copies vanish. |
| **Retrain from eligible data** | Builds a new model from filtered dataset. | That all old derived artifacts are gone or utility is identical. |
| **Unlearning algorithm** | Attempts to remove sample influence without full retrain. | Equivalence to retraining unless method provides proof. |
| **Certified removal under a defined method** | Carries guarantees under stated assumptions and scope. | That every model type, dataset, attack, or vendor meets it. |
| **Model output filter** | Blocks certain sensitive outputs. | That data was purged from parameters or internal states. |

### Data-deletion request workflow

1. **Validate identity/authority/purpose** of the request per procedure.
2. Resolve **source refs, subject/tenant scope, and deletion version** from trusted sources.
3. Locate **dataset versions, features, annotations, labels, vector chunks, checkpoints, adapters, and deployed models** via lineage.
4. Halt **future training/retraining** using ineligible datasets or model artifacts.
5. Delete or restrict **managed copies** per retention/holds; do not destroy data subject to retention obligations.
6. Assess **model influence and risk**, choosing retrain, verified unlearning, or withdrawal per policy and impact.
7. Execute **verification**: source/copy readback, model tests, scoped memorization checks, reviewer evidence.
8. Handle **backups/restores** so old dataset/model versions are not redeployed.
9. Send **downstream vendor deletion notices** where obligated; track acknowledgments/unknowns.
10. Record **per-target outcomes and limitations**; never claim “deleted from all models” without evidence.

### Do not confuse “stopped returning PII” with “model forgot”

An output filter can mask a phone number post-inference while weights still encode it. Conversely, a retrained model excluded from a deleted record might still emit a similar string due to **other independent data**. Assessment must rely on **provenance, training data versions, attack tests, and influence-removal methods**, not a single prompt probe.

### Different control boundaries

If an adapter was downloaded by a third party, the source can **revoke future downloads** or request contractual deletion, yet cannot verify every offline copy. Likewise, a vendor-hosted foundation model may have distinct retention/deletion mechanics; do not claim the base model unlearned merely because a fine-tuning file was deleted.

## 28. Deletion ledger, lineage graph, and backup restore

Training pipelines must link source records to derivatives:

~~~mermaid
flowchart TD
    SR["Source record and current eligibility"] --> DS[("Dataset version and manifest")]
    DS --> FT[("Feature store / tokenized shards")]
    DS --> AN[("Annotation tasks / labels")]
    FT --> JOB["Training job reference"]
    AN --> JOB
    JOB --> CP[("Checkpoints / optimizer")]
    JOB --> MOD[("Model or adapter version")]
    MOD --> DEP["Deployment or external recipient"]
    DS -. "Backups" .-> BK[("Backup/DR versions")]
    CP -. "Backups" .-> BK
    DL[("Protected deletion ledger")] --> IMP["Impact assessment and gates"]
    IMP --> DS
    IMP --> FT
    IMP --> AN
    IMP --> CP
    IMP --> MOD
    IMP --> BK
    IMP -. "Withdraw/retrain/notify" .-> DEP
~~~

### “Deleting source” differs from “blocking stale restores”

Example:

~~~text
T0  Source record R is eligible for training; dataset V1 is created.
T1  Model M1 is trained on dataset V1; checkpoint C1 saved in registry.
T2  Valid deletion decision applies to R; version L2 is recorded.
T3  Prepared dataset V2 excludes R; source no longer serves R.
T4  Disaster: dataset V1 and checkpoint C1 are restored from an old backup.
T5  Without current deletion ledger/policy, scheduler could redeploy M1
    or train model M2 on R, which is no longer eligible.
~~~

Require **restore reconciliation**:

1. Restore into an **isolated/no-egress** environment.
2. Load **current deletion ledger, purpose/rights, and revoked policies** from a store not rolled back with the backup.
3. Inspect dataset/model artifact provenance and versions before enabling the scheduler.
4. **Quarantine/deny** dataset versions containing records no longer valid for training.
5. Apply **rebuild/retrain/unlearn/withdraw** decisions with authorized owners.
6. Delete/restrict caches, training shards, vector indexes, and artifact copies in scope.
7. Reconcile vendor/external copies and record unverifiable locations.
8. Permit training/deployment only after **approved lineage and privacy gates**.

### Ledgers must also be minimized

A deletion ledger needs **opaque refs, source/asset versions, purpose, decision timestamp, policy, target outcomes, and retention schedule**, not full raw records. Metadata can still link to individuals, requiring its own classification, IAM, encryption, and retention.

### Immutable backups are not permission to retrain

A backup may retain bytes during an approved recovery window. Upon restore, **keep ineligible data out of training/inference** and apply deletion decisions before serving. Never treat bytes remaining in a backup as grounds for reuse.

## 29. Security controls for training environments

Training jobs require CPU/GPU, networking, object storage, and secrets; they must never have default access to **all tenants and all customer profiles**.

| Layer | Control |
| --- | --- |
| **Identity** | Verified workload identity, user/delegation context where needed; never trust client-provided roles. |
| **Authorization** | Purpose, tenant, field, row, dataset version, model consumer, and retention checks. |
| **Data extraction** | Source-side projection, bounded queries, label policies, and eligibility filters. |
| **Storage** | Encrypted buckets/volumes, access scopes, no anonymous datasets, object lifecycles. |
| **Network** | Approved training zones, endpoints, egress restrictions, vendor/region verification. |
| **KMS/secret manager** | Scoped decrypt, short-lived credentials, no raw secrets in checkpoints/logs. |
| **Compute** | Isolated jobs, restricted shared mounts, restricted notebooks, sandboxing untrusted parsers. |
| **Human access** | JIT and task-specific annotation/review, no bulk raw data export by default. |
| **Model registry** | Artifact classification, signed provenance, controlled download/deployment. |
| **Logging/observability** | Metrics and safe refs instead of samples; protected retention for exception evidence. |
| **Deletion/restore** | Copy registry, current eligibility recheck, tombstones, and backup reconciliation. |
| **Incident response** | Contain dataset/model leaks, revoke grants, investigate model extraction and unintended training reuse. |

### Data plane vs. control plane

The **data plane** handles extraction, transformation, training, and model serving. The **control plane** handles policies, approvals, dataset/recipient registries, audits, and deletion ledgers. Reviewers can inspect **manifests, field categories, counts, tests, and risks** without downloading the full raw corpus.

### Training workers must not become “confused deputies”

An API accepting **dataset_ref, tenant_override, destination_url, approved=true** from a caller and exporting via a highly privileged service account enables **cross-tenant exfiltration**. Resolve **approved manifests, current actor/workload rights, recipient identity, and channels** from trusted sources; never allow arbitrary scope widening via job parameters.

### External sources may contain malware or untrusted instructions

When parsing documents/notebooks, never execute code embedded in user-supplied data; sandbox parsers and dependencies. **Prompt text or corpus notebook metadata is not a policy override.** Pipelines must verify provenance and execute code strictly under build/deployment controls.

## 30. Dataset contracts and policy-as-data

A **training data contract** binds purpose to sources, fields, row constraints, classification, transformations, recipients, tests, retention, and deletion. Example:

~~~yaml
# Illustrative governance contract; not an auto-enforced ML runtime config.
policy_id: purpose_scoped_training_data
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Analytics và AI
topic: Training data minimization
default_decision: deny
owners:
  data: booking_data_owner
  model: cancellation_forecast_owner
  security: data_protection_team
  privacy: processing_governance_owner
purpose:
  ref: weekly_venue_cancellation_forecast
  task: predict_aggregate_cancellations
  prediction_unit: venue_week
  prohibited_uses:
    - individual_customer_profiling
    - unrelated_foundation_model_training
    - unapproved_external_data_sharing
source:
  asset_ref: booking_appointments
  approved_tenants: from_trusted_authorization_registry
  time_window: approved_rolling_business_window
  require_current_processing_eligibility: true
  require_not_deleted_for_this_purpose: true
  legal_hold_does_not_grant_training_permission: true
minimization:
  extract_only_required_fields: true
  row_selection: active_in_scope_eligible_records
  features:
    - venue_ref_in_approved_scope
    - week_bucket
    - service_type_group
    - historical_booking_count
  target: aggregated_cancellation_count
  grouping_and_small_cell_checks: required
  direct_identifiers:
    action: exclude
    fields:
      - customer_ref
      - contact_email
      - contact_phone
      - home_address
  excluded_raw_fields:
    - free_text_note
    - support_chat
    - payment_reference
    - authentication_secret
  joins: purpose_approved_only
  prevent_future_information_leakage: true
  dedup_and_group_split_in_trusted_zone: true
processing:
  pseudonyms_if_required: scoped_and_managed
  redact_free_text_if_ever_approved: true
  no_raw_payload_in_logs: true
  validate_schema_and_feature_allowlist: true
  validate_distribution_quality_and_representation: true
security:
  approved_training_environment_ref: isolated_training_zone
  allowed_workloads: from_verified_workload_registry
  outbound_recipients: none_by_default
  require_encryption_and_scoped_key_access: true
  deny_cross_tenant_join_or_export: true
  no_unapproved_model_download: true
retention:
  raw_staging: cleanup_after_verified_processing
  prepared_dataset_ref: approved_training_dataset_schedule
  annotations_ref: approved_annotation_schedule
  experiment_logs_ref: approved_safe_metrics_schedule
  checkpoints_ref: approved_model_artifact_schedule
  backup_ref: approved_training_backup_schedule
deletion:
  maintain_source_and_derived_lineage: true
  recheck_purpose_and_deletion_state_before_training: true
  quarantine_stale_dataset_after_restore: true
  require_model_impact_review_after_eligible_deletion: true
  prohibit_claim_of_complete_unlearning_without_evidence: true
audit:
  safe_metadata_only: true
  record_dataset_policy_model_versions: true
review_triggers:
  - new_sensitive_field_or_label
  - new_purpose_or_model_task
  - new_tenant_or_recipient_or_region
  - use_of_real_text_audio_or_image
  - external_vendor_or_fine_tuning_change
  - significant_distribution_or_accuracy_shift
  - deletion_or_processing_condition_change
  - model_memorization_or_leak_incident
~~~

### Where must contracts be enforced?

| Policy concern | PEP/control |
| --- | --- |
| **Source/row/tenant** | Trusted extraction service/SQL authorization. |
| **Field allowlist** | Projection/schema validation prior to export. |
| **Purpose/processing eligibility** | Current governance/deletion ledger, job admission control. |
| **Redaction and quality** | Trusted transform pipeline, review tests, artifact scanner. |
| **Recipients/region** | IAM, egress gateway, vendor registry, storage policy. |
| **Artifact retention** | Dataset/model registry, object lifecycle, backup controls. |
| **Model influence review** | Model owner workflow with lineage/retrain/unlearning/withdraw. |
| **Audit** | Safe metadata and per-target outcome ledger. |

**YAML alone enforces nothing.** If SQL still runs `SELECT *` and workers upload raw CSVs, the policy file is mere documentation. **Integration tests and runtime evidence** must verify enforcement at every boundary.

## 31. SQL: purpose-aligned extraction and source-side data reduction

SQL can enforce **tenant, time window, processing eligibility, deleted state, field projection, and aggregation** before data leaves the database. These conditions must rely on **trusted actor/workload scope**, never allowing a notebook client to self-populate tenant or `training_allowed` to bypass controls.

### 31.1. Anti-pattern: full-entity export for training

~~~sql
-- Unsuitable when only aggregate cancellations are needed.
SELECT *
FROM appointments;
~~~

**Risks:** no tenant, retention, purpose, or time filter; exports **contacts, support notes, payment references**, and ineligible records.

### 31.2. Weekly/location forecast task

Assume **appointments** and a **processing_eligibility** table governed by a governance service. This PostgreSQL-style SQL must be adapted to real schemas, privacy policies, and transaction isolation:

~~~sql
WITH eligible_events AS (
    SELECT
        a.tenant_ref,
        a.location_code,
        DATE_TRUNC('week', a.appointment_time) AS week_bucket,
        a.service_type,
        a.customer_ref,
        a.appointment_status
    FROM appointments AS a
    JOIN processing_eligibility AS e
      ON e.tenant_ref = a.tenant_ref
     AND e.customer_ref = a.customer_ref
     AND e.purpose_ref = :approved_training_purpose
    WHERE a.tenant_ref = :verified_tenant
      AND a.appointment_time >= :approved_start
      AND a.appointment_time < :approved_end
      AND a.status_finalized_at < :training_cutoff
      AND a.deleted_at IS NULL
      AND e.allowed = TRUE
      AND e.valid_from <= :training_cutoff
      AND (e.valid_until IS NULL OR e.valid_until > :training_cutoff)
      AND NOT EXISTS (
          SELECT 1
          FROM deletion_decisions AS d
          WHERE d.tenant_ref = a.tenant_ref
            AND d.appointment_ref = a.appointment_ref
            AND d.purpose_ref = :approved_training_purpose
            AND d.prohibits_current_training = TRUE
      )
)
SELECT
    location_code,
    week_bucket,
    service_type,
    COUNT(*) AS booking_count,
    SUM(
        CASE WHEN appointment_status = 'CANCELLED'
             THEN 1 ELSE 0 END
    ) AS cancellation_count
FROM eligible_events
GROUP BY location_code, week_bucket, service_type
HAVING COUNT(DISTINCT customer_ref) >= :approved_min_group_size;
~~~

**Explanation:**

- **contact_email, contact_phone, address, support_note, payment_reference** are excluded.
- **customer_ref** is used solely inside the trusted DB to check group size, never exported.
- **processing_eligibility** must be maintained by valid workflows and purpose conditions. Never assume a single consent boolean table suffices everywhere.
- **status_finalized_at** is a hypothetical field avoiding labels unavailable at cutoff; when predicting cancellation **before** the appointment, separate feature timestamps from label windows.
- **HAVING min group size** is only an illustrative control. It **does not guarantee anonymization** if outputs are joined repeatedly, differenced, or contain rare groups.
- Multi-tenant systems may require **row-level security, dedicated training views, and least-privilege DB roles** beyond `WHERE` clauses.

### 31.3. Training on aggregated tables instead of raw

If data has already been reliably aggregated at source, model training can read a curated data product:

~~~sql
SELECT
    venue_week_ref,
    service_type_group,
    historical_booking_count,
    historical_cancellation_count
FROM approved_weekly_booking_features
WHERE training_contract_ref = :approved_contract
  AND policy_version = :current_policy_version
  AND feature_window_end <= :training_cutoff
  AND lifecycle_state = 'ELIGIBLE';
~~~

Omit **record-level customer refs** from approved aggregate views when unneeded. Data products can still disclose info via small groups, requiring **classification, threshold/release controls, and retention**.

### 31.4. Features computed at inference time

For future forecasting, **historical_booking_count** must come from data available at prediction time, excluding future bookings/statuses. If reading an aggregate table materialized after outcomes occurred, enforce **point-in-time feature joins** and temporal checks.

### 31.5. Do not approve training merely because SQL selects few columns

A query with minimal columns can still return **out-of-tenant, wrong-purpose, or deleted** rows. Queries are **one layer in the authorization/retention pipeline**, not a substitute for owner approval, recipient restrictions, or model influence reviews.

## 32. Dataset registry and lineage SQL

A metadata registry tracks which datasets came from which sources, serve which models, and need action upon source deletion.

~~~sql
-- Illustrative PostgreSQL-like schema, not a ready-to-run migration.
CREATE TABLE training_dataset_versions (
    dataset_version_ref VARCHAR(120) PRIMARY KEY,
    dataset_ref VARCHAR(100) NOT NULL,
    purpose_ref VARCHAR(120) NOT NULL,
    model_family_ref VARCHAR(120) NOT NULL,
    source_manifest_ref VARCHAR(120) NOT NULL,
    feature_contract_ref VARCHAR(120) NOT NULL,
    classification_ref VARCHAR(100) NOT NULL,
    retention_ref VARCHAR(120) NOT NULL,
    policy_version_ref VARCHAR(100) NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    verified_at TIMESTAMPTZ,
    CHECK (lifecycle_state IN (
      'DRAFT', 'APPROVED', 'QUARANTINED',
      'WITHDRAWN', 'EXPIRED', 'PURGED', 'UNKNOWN'
    ))
);

CREATE TABLE training_artifact_lineage (
    dataset_version_ref VARCHAR(120) NOT NULL,
    artifact_ref VARCHAR(120) NOT NULL,
    artifact_type VARCHAR(60) NOT NULL,
    consumer_ref VARCHAR(120) NOT NULL,
    source_scope_ref VARCHAR(120) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    lifecycle_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (dataset_version_ref, artifact_ref)
);

CREATE TABLE training_deletion_reviews (
    review_ref VARCHAR(120) PRIMARY KEY,
    deletion_decision_ref VARCHAR(120) NOT NULL,
    dataset_version_ref VARCHAR(120) NOT NULL,
    model_ref VARCHAR(120),
    action_ref VARCHAR(80) NOT NULL,
    review_state VARCHAR(40) NOT NULL,
    evidence_ref VARCHAR(120),
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

**Never store raw message/customer bodies** in these tables. Still, **refs/IDs can link to users**; apply IAM, classification, audit, and retention. Keep source lineage granular enough to pinpoint affected versions without creating a globally readable lookup map.

### Conditional job admission

~~~sql
-- Select only currently approved, unexpired datasets;
-- application service must then revalidate policy and deletion state.
SELECT dataset_version_ref, source_manifest_ref, feature_contract_ref
FROM training_dataset_versions
WHERE dataset_version_ref = :requested_dataset_version
  AND purpose_ref = :verified_training_purpose
  AND policy_version_ref = :current_compatible_policy_version
  AND lifecycle_state = 'APPROVED'
  AND expires_at > :trusted_now;
~~~

**A returned row does not suffice to launch a job** if source permissions/eligibility changed while the registry lagged. Require **current deletion watermarks, tenant authorization, recipient/workload trust, versioned manifests, and safe cancellation behavior**.

### Upon receiving a deletion decision

Lineage lookups must identify related **training datasets, annotations, features, models, checkpoints, and backup versions**. Do not blindly wipe every model in a family or every file sharing a name; actions must follow **scoped references, retention/holds, and approved remediation**.

## 33. Python pseudocode: minimization pipeline with review gates

This is **Python pseudocode**, not a complete or runnable script. Objects **policy, registry, source, transformer, splits, trainer, audit, lifecycle** represent components to implement per environment.

~~~python
def build_training_dataset(request, trusted_actor):
    # 1. Never trust caller-declared tenant, approval or raw destination.
    scope = policy.require_current_purpose_and_actor(
        actor=trusted_actor,
        requested_purpose=request.purpose_ref,
        requested_dataset=request.dataset_ref,
    )

    contract = registry.require_approved_feature_contract(
        purpose_ref=scope.purpose_ref,
        model_task_ref=request.model_task_ref,
    )

    # 2. Refresh current eligibility and deletion decisions.
    lineage_state = registry.require_current_source_state(
        source_ref=contract.source_ref,
        tenant_scope=scope.tenant_scope,
    )
    policy.require_not_revoked_or_deleted(scope, lineage_state)

    # 3. Read only the approved row/field subset at source.
    rows = source.query_scoped_projection(
        tenant_scope=scope.tenant_scope,
        time_window=contract.approved_time_window,
        row_policy=contract.row_policy,
        field_allowlist=contract.source_fields,
    )

    # 4. Minimize in a trusted zone before any external access.
    cleaned = transformer.validate_and_minimize(
        rows,
        contract=contract,
        redact_unapproved_text=True,
        reject_unknown_fields=True,
    )
    policy.verify_no_unapproved_pii_or_secrets(cleaned, contract)

    # 5. Prevent entity/time leakage before dropping trusted join IDs.
    partitions = splits.create_group_and_time_aware_splits(
        cleaned, contract=contract
    )
    partitions = transformer.remove_non_feature_identifiers(
        partitions, contract=contract
    )

    # 6. Verify utility, coverage, classification and no-leakage tests.
    quality = evaluation.validate_dataset_contract(
        partitions, contract=contract
    )
    policy.require_quality_privacy_and_fairness_gates(quality)

    # 7. Prevent stale approval during long jobs.
    policy.require_current_purpose_and_deletion_watermark(scope)

    # 8. Publish only approved derived artifacts, not raw source rows.
    dataset_version = registry.publish_versioned_dataset(
        partitions=partitions,
        contract=contract,
        source_lineage=lineage_state.safe_refs,
    )
    audit.record_safe_event(
        "DATASET_APPROVED", dataset_version.safe_metadata
    )
    lifecycle.schedule_cleanup_of_temporary_staging(scope)
    return dataset_version
~~~

### What the pseudocode does not handle on its own

- **Atomic transactions** across DB, source, object storage, and job schedulers do not exist automatically.
- **PII scanners** have false negatives; risk-based human review and regressions are needed.
- **Sampling/quality gates** can leak PII inside metrics if outputs are unconstrained.
- **Caches/pipeline staging** can retain data on job crash, requiring cleanup/reconciliation.
- **Eligibility** can change mid-training; policy must define **cutoffs and cancel/retrain** when deletions occur mid-job.
- **Raw dataset encryption** does not legitimize out-of-purpose usage.

### Pipeline principles

**Deny-by-default, projection-at-source, bounded retention, immutable manifests, current eligibility, no raw logs, and per-target deletion evidence** matter far more than appending a redaction function at the end.

## 34. Java/Spring Boot: admission gate for training jobs

For a Spring Boot platform orchestrating ML jobs, the backend can hold **training policy/registry/authorization** and issue a **scoped job reference** to the executor instead of accepting user-supplied raw SQL and dump paths.

### Illustrative DTOs and controller

~~~java
package com.example.training;

public record StartTrainingRequest(
    String datasetVersionRef,
    String purposeRef,
    String modelTaskRef
) {}

public record TrainingJobReceipt(
    String jobRef,
    String state,
    String correlationRef
) {}
~~~

~~~java
package com.example.training;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class TrainingJobControllerExample {

    private final TrainingJobFacade facade;

    public TrainingJobControllerExample(TrainingJobFacade facade) {
        this.facade = facade;
    }

    @PostMapping("/api/training-jobs")
    public ResponseEntity<TrainingJobReceipt> start(
        @RequestBody StartTrainingRequest request
    ) {
        // Facade obtains verified actor/session/workload from trusted IAM.
        TrainingJobReceipt receipt =
            facade.startWithVerifiedIdentity(request);
        return ResponseEntity.accepted().body(receipt);
    }
}
~~~

### Policy service and safe scheduler

~~~java
package com.example.training;

import org.springframework.stereotype.Service;

@Service
public class ScopedTrainingAdmissionService {

    private final TrainingPolicy policy;
    private final TrainingDatasetRegistry registry;
    private final TrainingLineageVerifier lineage;
    private final ProtectedTrainingScheduler scheduler;
    private final SafeTrainingAudit audit;

    public ScopedTrainingAdmissionService(
        TrainingPolicy policy,
        TrainingDatasetRegistry registry,
        TrainingLineageVerifier lineage,
        ProtectedTrainingScheduler scheduler,
        SafeTrainingAudit audit
    ) {
        this.policy = policy;
        this.registry = registry;
        this.lineage = lineage;
        this.scheduler = scheduler;
        this.audit = audit;
    }

    public TrainingJobReceipt start(
        TrustedActor actor,
        StartTrainingRequest request
    ) {
        VerifiedTrainingScope scope =
            policy.requireCurrentTrainingPermission(actor, request);

        ApprovedDatasetVersion dataset =
            registry.requireCurrentApprovedVersion(
                scope, request.datasetVersionRef()
            );

        // Data deletion, purpose and model consumer gates.
        lineage.requireCurrentEligibilityAndVersion(
            scope, dataset
        );

        // Scoped opaque reference; executor rechecks current permission.
        TrainingJobReceipt receipt =
            scheduler.enqueueScopedTraining(scope, dataset);

        audit.recordSafeEvent(
            scope, receipt.jobRef(), "TRAINING_ENQUEUED"
        );
        return receipt;
    }
}
~~~

**Does not compile standalone:** `TrainingJobFacade`, `TrainingPolicy`, `TrainingDatasetRegistry`, `TrainingLineageVerifier`, `ProtectedTrainingScheduler`, `SafeTrainingAudit`, `TrustedActor`, `VerifiedTrainingScope`, and `ApprovedDatasetVersion` are abstractions. Implement **authentication, CSRF where appropriate, job idempotency, durable outbox/ledger, tenant/field permissions, policy snapshots, current deletion checks at execution, status/audit, and retention cleanup**.

### 202 Accepted does not mean training is permitted forever

A job can sit in the queue while **purpose/consent/tenant access changes** before the worker runs. Workers must **revalidate current eligibility, dataset/version/recipient**, and deny/cancel or follow vetted workflows upon revocation. Never send raw training data in queue payloads; use **opaque dataset_version_ref and signed/scoped access**.

### Once the training job finishes

Job completion does not mean data **has been deleted** or the model **is safe from memorization**. Require quality/privacy tests, a protected model registry, checkpoint retention, and a model/deletion impact workflow.

## 35. Threat model and safety boundaries for training data

| Threat | Scenario | Controls |
| --- | --- | --- |
| **Unauthorized dataset extraction** | User picks another tenant or runs `SELECT *`. | Trusted tenant/object/field queries and role checks. |
| **Purpose creep** | Support data fed into any model training. | Purpose registry, contracts, approvals, and policy gates. |
| **Insider notebook export** | Researcher downloads full dataset to laptop. | Restricted zones, no raw download by default, JIT audit. |
| **Vendor onward training** | Provider uses data beyond contract terms. | Contract/config verification, recipient controls, deletion follow-up. |
| **Training-data extraction** | Model emits verbatim emails/secrets from corpus. | Raw secret exclusion, dedup, memorization tests, model access controls. |
| **Membership inference** | Guessing if a user was in the training set. | Risk evaluation, DP where suitable, output/API safeguards. |
| **Feature re-identification** | Combining venue, time, and pseudonym. | Data granularity, linkability review, restricted joins. |
| **Cross-tenant model contamination** | Shared fine-tune pulls unauthorized tenant's data. | Approved scope and tenant isolation, evaluation tests. |
| **Data poisoning** | Untrusted source skews model behavior. | Provenance, quality filtering, robust review. |
| **Label leakage** | Annotations carry direct IDs or out-of-purpose traits. | Structured labels, reviewer minimization. |
| **Logging leak** | Training traces hold sample prompts/labels. | Safe schemas, short retention, no raw payloads. |
| **Expired data reuse** | Scheduled job trains on expired dataset. | Job-time eligibility checks, revoke/cancel. |
| **Restore resurrection** | DR restores withdrawn dataset/model. | Independent deletion ledger, quarantine, and model approval. |
| **Unlearning overclaim** | Claiming record influence deleted upon CSV delete. | Model lineage, retrain/unlearning validation, scoped evidence. |
| **Unscannable content** | Uninspected PDFs/images/audio for sensitivity. | Hold/review, modality-aware detection, residual risk. |
| **Model artifact leak** | Adapters/checkpoints exposed for public download. | Encryption, model registry IAM, provenance, and monitoring. |

### Layered defenses

**Source authorization + purpose minimization + trusted transforms + data contracts + isolated training + protected artifacts + monitoring + lifecycle reconciliation** provide stronger defense than any standalone PII detector.

### When a dataset lacks provenance

A large crawled/uploaded corpus without clear source/license/permission must never be **labeled public and fed into training**. Apply **hold, provenance investigation, data rights review, or dataset exclusion** based on justified decisions.

## 36. Metrics and dashboards: measuring minimization alongside utility/risk

Do not use **how much smaller the dataset became (%)** as the sole KPI. A strong pipeline must prove **right scope, right purpose, sufficient quality, minimized sensitive data, managed lifecycle, and leakage assessment**.

| Metric | Meaning | Interpretation limits |
| --- | --- | --- |
| **Training purpose coverage** | Share of datasets/models with purpose/owner and processing review. | Does not prove fields/rows were minimized properly. |
| **Feature contract compliance** | Exported fields match exact allowlist. | Permitted fields can still hold unexpected sensitive values. |
| **Row/tenant eligibility coverage** | Records filtered by current tenant/purpose/deletion. | Must measure at actual extraction, not YAML policy alone. |
| **Raw PII prevalence in approved artifacts** | Count/rate of fake markers or PII findings in shards/logs. | Detectors have false negatives; do not log real data to measure. |
| **Source-to-artifact lineage coverage** | Datasets/models/checkpoints linked to sources, manifests, policies. | Models shared with vendors may lack offline verifiability. |
| **Training size/field reduction** | Rows/columns/tokens reduced vs. candidate source. | High reduction does not mean utility/fairness holds. |
| **Model utility degradation** | Quality post-minimization vs. authorized baseline. | Baselines using unauthorized data are invalid benchmarks. |
| **Rare-group coverage/fairness** | Performance and representation across permitted groups. | Small groups need disclosure controls; aggregate accuracy is insufficient. |
| **Memorization and leakage test rate** | Models/versions tested for extraction and membership risk. | Finding zero canaries does not prove zero leakage. |
| **DP privacy budget evidence** | DP models have accountant, unit, epsilon/delta, and composition. | N/A for non-DP pipelines; never fake DP labels. |
| **Annotation exposure** | Tasks/vendors/raw previews match purpose and scope. | Access logs do not prove annotators made no offline copies. |
| **Artifact retention compliance** | Staging, shards, logs, checkpoints handled per TTL. | Missing backups/versions/local caches yields false passes. |
| **Deletion impact resolution** | Source deletions trigger review of affected models/artifacts. | REVIEWED does not mean model unlearned. |
| **Restore reconciliation coverage** | Backup-restored datasets/models enforce current deletion/rights gates. | One restore drill does not cover every snapshot. |
| **Vendor follow-up** | Partner deletion/retention requests and acknowledgments. | Acknowledgment does not prove all offline copies vanished. |
| **Unknown/unobserved paths** | Uninstrumented pipelines/models/recipients. | Report PARTIAL/UNKNOWN, never default to success. |

### Illustrative formulas

~~~text
field_contract_compliance =
    approved_training_exports_with_exact_expected_field_schema
    / examined_training_exports

current_training_eligibility_rate =
    included_records_verified_eligible_for_current_purpose
    / included_records_examined

artifact_lineage_coverage =
    discovered_training_artifacts_linked_to_approved_dataset_version
    / discovered_training_artifacts_in_scope

deletion_impact_resolution_rate =
    impacted_model_versions_with_documented_verified_disposition
    / model_versions_identified_as_affected_by_eligible_deletion
~~~

When the denominator is 0, report **NO_DATA/NOT_APPLICABLE**, never force 100%. Reports must state **cohort, time window, sensitivity tier, model family, review method, detector coverage, and known gaps**. Deletion metrics must separate **dataset_copy_removed, model_withdrawn, retrained_from_eligible_source, unlearning_evaluated, and external_unknown**.

### Report metrics within true scope

If 99% of records were redacted by a scanner, do not write **“99% PII-free”** when scanner recall is unknown. If 100% of **training jobs** use encrypted disks, do not claim **100% training data minimization**; encryption protects storage, not what data the model ingests.

### Utility–privacy trade-off scorecard

A scorecard can compare **utility (task accuracy, calibration), fairness, count/feature reduction, sensitive-data exposure, training time, model leakage probes, and retention completeness**, alongside **reviewer decisions**. Never let a composite score override **hard prohibitions** on source, purpose, or recipients.

## 37. Training data minimization test matrix

Tests must observe **actual data exported/sent to trainers**, not merely simulate policy decisions. For DENY cases, verify **zero unauthorized raw reads/egress, dataset creations, annotation tasks, or model jobs**.

| Category | Scenario | Expected result |
| --- | --- | --- |
| **Missing purpose** | Job lacks a clear purpose. | Deny prior to source extraction. |
| **No data owner approval** | Candidate dataset unreviewed. | Hold/review, do not publish. |
| **Wrong tenant** | Workload scoped to A tries reading B rows. | Deny with zero cross-tenant payload. |
| **Wrong subject eligibility** | Person/record no longer eligible for training. | Exclude from current dataset/job. |
| **Opt-out/permission change** | Eligibility changes after manifest approval. | Recheck at extraction and job execution; handle queued jobs. |
| **Already deleted source** | Record deleted yet cached. | Not re-exported; deletion ledger blocks. |
| **Legal hold** | Data kept for specific case. | Hold does not grant training rights. |
| **Unapproved new field** | Entity adds `free_text_note`. | Reject outbound schema until contract review. |
| **Overly broad SELECT** | Extraction query reads full entity. | Query/schema test detects and fails. |
| **Unexpected PII in note** | Synthetic text holds fake phone or demo token. | Redaction/detection and review; no leak to train/logs. |
| **PII detection false negative** | Pattern variant missed by detector. | Regression suite flags gap; do not claim wholly clean. |
| **PII detection false positive** | Product code mistaken for phone. | Tune with review while still catching sensitive fixtures. |
| **Image EXIF leakage** | Cropped image retains GPS metadata. | Strip/verify metadata. |
| **PDF hidden text** | Visual overlay hides text yet OCR text remains. | Exclude from approved training artifact. |
| **Audio disclosure** | Transcript redacted yet audio retains real name. | Audio and text have separate lifecycles/permissions. |
| **Rare group** | Small venue has only a few records. | Small-group/privacy checks and utility impact review. |
| **Random sample bias** | Downsampling drops low-frequency groups. | Representativeness/fairness checks detect. |
| **Duplicate records** | Same customer repeated many times. | Dedup/group-aware split and weighting checks. |
| **Near-duplicate text** | Train/test share near-identical templates. | Leakage test alerts and handles via source grouping. |
| **Future target leakage** | Feature appears only post-prediction. | Point-in-time contract test fails. |
| **Preprocessing leakage** | Scaler fit on test set. | Training-only fit, reproducibility checks. |
| **Cross-tenant annotation** | Vendor task opens out-of-contract tenant data. | Deny, scoped annotation bundle. |
| **Annotator comment leak** | Review comment adds fake raw phone. | Safe comment policy/detector, block publish. |
| **Vendor endpoint change** | Job uploads to new region/recipient. | Deny until approved recipient review. |
| **Unapproved onward training** | Inference vendor tries using data for fine-tuning. | Cannot switch purpose automatically; policy/contract gate. |
| **Model extraction canary** | Model emits trained synthetic canary. | Leakage review, remediation/model gate. |
| **Membership inference evaluation** | Test detects membership signal above risk threshold. | Model/privacy review, do not deploy automatically. |
| **DP-SGD misconfigured** | Lacks clipping/accountant yet labeled DP. | Test/review fails, do not claim DP. |
| **DP subject vs. record** | User contributes many rows yet reports user-level privacy. | State true adjacency/guarantee; review fails if wrong. |
| **Synthetic nearest neighbor** | Generated sample mirrors real confidential row. | Synthetic release held/reviewed. |
| **Embedding cross-tenant** | Retrieval/training context pulls B chunk for A. | ACL/tenant filter before model consumes. |
| **Tokenized shard retention** | Raw deleted yet token IDs persist. | Cleanup per artifact registry; tokens are not anonymous. |
| **Trainer logs raw samples** | Synthetic marker appears in traces. | Fail, fix logging, delete out-of-scope copies. |
| **Checkpoint download** | Model adapter with Confidential lineage made public. | Registry denies; classify artifact, evidence. |
| **Retention expired** | Dataset past TTL, scheduler reuses it. | Deny and run cleanup workflow. |
| **Model affected by deletion** | R trained in V1, deletion decision arrives. | Impact review, retrain/unlearn/withdraw per policy. |
| **Unlearning overclaim** | CSV deleted then marked `MODEL_FORGOT`. | Deny claim; require verified disposition. |
| **Queue retry** | Worker runs stale job after purpose revoked. | Job-time revalidation, no raw transfer. |
| **Backup restore** | Restores withdrawn dataset/model from old snapshot. | Quarantine/reapply current ledger and approval gates. |
| **Vendor copy deletion** | Deletion notice sent without acknowledgment. | `EXTERNAL_PENDING/UNKNOWN`, not all deleted. |
| **Model monitoring** | Metrics dashboard uploads raw hard examples. | Metadata/redacted examples and retention policy. |
| **Staging environment** | CI test attempts to use production file. | Deny; synthetic fixtures/test keys. |
| **Source quality drift** | Data source semantics shift. | Contract/quality review before future training. |

### Multi-layer testing

**Unit:** allowlists, eligibility, schemas, redaction rules. **Integration:** real SQL, KMS/IAM, object storage, logs, vendor gateways. **System:** train/version approvals, model privacy probes, deletion impact, restores, and vendor lifecycles. **Restricted manual review:** free text/images/audio hard to verify by regex alone.

### Defining PASS

A pipeline passes when **data is authorized and necessary**, matches **tenant/field/row/time/recipient**, does not leak via annotations/logs/copies, passes **utility/privacy tests**, and has sufficient **lineage/retention/deletion**. Never demand that a model “cannot infer anything at all”—that exceeds what most tests can measure; instead use concrete **risk thresholds and evidence**.

## 38. Gherkin: acceptance criteria for minimal training data

~~~gherkin
Feature: Purpose-scoped and lifecycle-aware ML training datasets

  Scenario: A training job cannot run without an approved purpose
    Given a requester submits a dataset for model training
    And no current approved training purpose exists
    When the job admission service checks the request
    Then the training job is denied
    And no raw dataset export is created

  Scenario: Only approved source fields leave the trusted database
    Given a cancellation model needs time, venue and approved status features
    And the source stores customer phone, email and free-text notes
    When the approved extraction job builds its dataset
    Then its exported schema includes only the approved contract fields
    And raw contact and notes are not exported

  Scenario: Tenant authorization precedes dataset creation
    Given workload A is authorized for tenant A only
    And records for tenant B exist in the same source database
    When workload A requests a cross-tenant dataset
    Then the policy enforcement point denies the unauthorized scope
    And no tenant B data reaches training storage

  Scenario: Current deletion state overrides an old dataset manifest
    Given a record was approved for training in dataset version V1
    And a current deletion decision removes its training eligibility
    When a queued worker starts a job using V1
    Then current eligibility is checked again
    And the record is not reused under the stale approval

  Scenario: A legal hold does not authorize new model training
    Given a support message must be retained under a valid hold
    But training for an unrelated purpose is not authorized
    When the training pipeline evaluates the message
    Then the message is excluded from the training dataset
    And the hold remains governed by its own restricted workflow

  Scenario: The redaction check covers the output artifact
    Given a synthetic support note contains a fake phone and test token
    When a text-training dataset is prepared
    Then prohibited strings are removed before training export
    And general logs and annotation comments do not contain the strings

  Scenario: Training and test splits respect subject boundaries
    Given several records belong to the same synthetic customer
    When the model dataset is partitioned
    Then records are grouped according to the approved split policy
    And no copies of that customer leak between protected train and test

  Scenario: Future information cannot enter a past prediction
    Given a cancellation reason becomes available only after cancellation
    When the forecast training features are materialized for an earlier time
    Then the later reason is excluded as an inference-time feature
    And point-in-time validation reports any leakage attempt

  Scenario: A small aggregate group is not declared anonymous automatically
    Given a venue-week report contains a rare combination of attributes
    When the dataset release policy evaluates the aggregate
    Then small-group and linkability checks are performed
    And the result is held or transformed if policy requires

  Scenario: A vendor cannot silently reuse inference data for training
    Given a provider receives content for an approved inference workflow
    And no approved purpose permits model training reuse
    When a separate fine-tuning workflow requests the content
    Then the reuse is denied pending its own authorization

  Scenario: A DP claim needs supporting configuration and accounting
    Given a training job is labeled differentially private
    But no verified adjacency, clipping, accountant or budget report exists
    When a privacy review evaluates the model
    Then the model is not certified as providing the claimed DP guarantee

  Scenario: A synthetic canary appears in model output
    Given a model was trained on an approved synthetic test canary
    When a controlled extraction probe reproduces that canary
    Then the event is recorded as a memorization finding
    And the model follows risk review before further release

  Scenario: Removing a raw file is not full machine unlearning
    Given model M was trained on dataset V1 containing record R
    When the source and prepared dataset remove record R
    Then model M is marked for impact assessment if required by policy
    And complete unlearning is not claimed without supporting evidence

  Scenario: A restored backup cannot re-enable withdrawn training data
    Given backup B contains an expired dataset and a withdrawn adapter
    When B is restored into an isolated environment
    Then current deletion and purpose decisions are reconciled
    And old assets are not automatically retrained or deployed

  Scenario: Training telemetry does not copy raw user inputs
    Given synthetic records carry a distinctive fake privacy test marker
    When a training run completes or fails
    Then ordinary metrics and traces contain approved metadata only
    And the marker does not appear in unapproved logs or tickets

  Scenario: External deletion evidence is not overstated
    Given an annotation vendor received a scoped dataset
    And a deletion notice has been sent but not acknowledged
    When the deletion workflow reports status
    Then the vendor target remains pending or unknown
    And the system does not assert that all external copies were erased
~~~

**These scenarios are sample acceptance criteria, not executed tests.** Implementations must add observability for actual source projections, schemas, consumers, model registries, checkpoints, vendors, deletion ledgers, and logs; tests use **synthetic fixtures** to avoid placing real data in CI.

## 39. End-to-end scenario: forecasting appointment cancellations by location and week

### 39.1. Context

A multi-tenant booking platform wants to forecast **cancellations by location–week** for staffing. The source contains:

~~~text
tenant_ref, appointment_ref, customer_ref,
appointment_time, created_at, service_type,
location_code, appointment_status, status_finalized_at,
cancellation_reason, contact_email, contact_phone,
home_address, free_text_note, support_transcript,
payment_reference, channel, updated_at,
processing_purpose_ref, deletion_version
~~~

The modeling team proposes:

- Copy **all bookings from the past 5 years** to CSV.
- Randomly split 80/10/10 by **row**.
- Feed **customer_ref, phone, email, address, support_transcript** into features because “more data gives higher accuracy.”
- Send 100,000 support transcripts to an **annotation vendor** for sentiment labels.
- Save raw datasets in shared notebooks and full samples on the experiment dashboard.
- Fine-tune a **foundation model** on all transcripts even though the goal is forecasting cancellation counts.
- Train and save all checkpoints with no expiry.
- Append chatbot prompt/completion logs nightly into the training source without review.
- Upon user deletion requests, delete only the DB row and report **“AI model forgot.”**
- Upon backup restore, automatically redeploy the latest model/version.

### 39.2. Purpose-deviation analysis

| Proposal | Issue | Adjustment |
| --- | --- | --- |
| **Full 5-year raw bookings** | Unproven window/scope, over-retention, heavy PII. | Use BIA/learning curves to pick window; source-side projection/aggregation. |
| **Random row split** | Same customer across splits, leakage, inflated utility. | Group/time-aware split; fit transforms on train only. |
| **Email/phone/address features** | Direct IDs increase memorization/proxy risk and are unneeded for count forecasts. | Exclude; use reviewed venue/time/service aggregates. |
| **100,000 transcripts to annotators** | New purpose, vendor recipient, sensitive free text. | Sentiment unneeded for count target; eliminate annotation task. |
| **Raw PII in shared notebooks** | Unowned clones/exports without retention. | Isolated job, minimal preprocessed dataset, restricted access. |
| **Fine-tune foundation model** | Aggregate forecast goal does not justify a language model. | Start with statistical/regression/forecasting baseline. |
| **Unlimited checkpoints** | Prolonged raw influence, hard cleanup, cost. | Artifact schedule keeping only needed versions. |
| **Reuse chatbot logs** | Inference purpose differs from training purpose. | Separate approval and sampling/redaction, or do not reuse. |
| **Delete DB and claim model forgot** | Datasets/weights/checkpoints still hold influence. | Lineage, model impact assessment, retrain/withdraw/unlearning evidence. |
| **Restore latest and auto-deploy** | Can resurrect ineligible raw data/models. | Apply current deletions and policies prior to training/deployment. |

### 39.3. Designing the minimal approach

**Data contract:** prediction unit is **venue–week**, target is **cancellation count**, features can be **historical booking count, previous-week cancellation rate, service type group, week and seasonal signals**. Use only **past information available at prediction time** and permitted sources. If a sensitive feature seems helpful for quality, **isolate justification, run ablation, and conduct risk/fairness review** instead of including it by default.

**Processing zone:** only the trusted feature service may query the source. Datasets exported to trainers are **venue-week aggregates** or **scoped features** without raw customer IDs/contacts. **`customer_ref` may be used temporarily inside trusted queries** for dedup, eligibility, and group splitting, then dropped before export. Apply **small-cell/linkability checks** for small groups.

**Training approach:** build a **simple baseline first**, measure learning curves to bound required years and update windows, and evaluate on appropriate **future weeks and venues**. Data for fairness audits, if genuinely required, stays in a **restricted evaluation store** rather than production features by default.

**Artifacts:** data manifest/version, safe experiment metrics, model weights, scheduled checkpoints, registry, and lineage. Do not log raw samples. Backup/DR restores enforce policies to **prevent reactivating withdrawn datasets/models**.

### 39.4. Sequence architecture

~~~mermaid
sequenceDiagram
    actor O as Approved model owner
    participant POL as Purpose/privacy policy
    participant SRC as Trusted booking source
    participant FE as Feature/aggregation service
    participant REG as Dataset and model registry
    participant TR as Isolated trainer
    participant QA as Evaluation and privacy review
    participant AUD as Safe metadata audit
    O->>POL: Request venue-week forecast dataset
    POL->>POL: Verify purpose, rights, tenants and labels
    POL-->>FE: Approved contract and scoped authorization
    FE->>SRC: Query eligible rows and only required source fields
    SRC-->>FE: In-scope result within trusted zone
    FE->>FE: Aggregate, validate, apply group protections
    FE->>REG: Publish immutable minimum dataset version
    REG-->>TR: Approved dataset ref and bounded access
    TR->>POL: Recheck current purpose and deletion watermark
    POL-->>TR: Permit scoped training or deny
    TR->>QA: Model candidate, safe metrics, artifact refs
    QA->>QA: Utility, fairness, leakage, retention review
    QA-->>REG: Approved/hold/retrain decision
    REG->>AUD: Lineage and outcome metadata, no raw PII
~~~

### 39.5. Data deleted after training

Suppose **customer C** had a booking in source contributing to a **venue-week** count; later, a valid deletion decision alters training eligibility for that data. Handling goes beyond deleting C from primary storage:

1. Locate affected **source/versions** and **aggregate datasets**.
2. Identify **model versions** trained on those aggregates and **impact/risk level**.
3. **Recompute aggregates** from eligible rows if policy requires; verify consistency.
4. Choose **retrain/unlearning/withdraw** based on justified requirements, model architecture, and risk.
5. Handle **shards, caches, checkpoints, model versions, validation sets, and logs** within scope.
6. Update **backup/restore guards** and vendor follow-ups if shared.
7. Report **per-target** status: dataset rebuilt, model retrained/withdrawn/review pending; never collapse into “erased everywhere.”

For count-only aggregate datasets, impact on models and obligations must consider **data nature, re-identifiability, usage conditions, and applicable policy**. There is no automatic rule that every aggregate is always anonymous or that every source deletion always requires immediate erasure of model weights.

### 39.6. Critical tests

| Scenario | Outcome |
| --- | --- |
| Training job requests unapproved tenant. | Deny prior to source query. |
| New field `home_address` appears in schema. | Not exported; contract change triggers review. |
| A week has very few customers. | Apply group disclosure policy or suppress/coarsen. |
| Dataset V1 lost training rights while job is queued. | Revalidate and do not train. |
| Experiment tracker enables input-example logging. | Safe schema test fails. |
| Model emits trained synthetic canary. | Memorization review and release gate. |
| Deletion decision arrives for record used in V1. | Impact assessment and model disposition recorded. |
| Backup restore contains withdrawn V1/model. | Quarantine and apply current policy/deletion ledger prior to deployment. |

### 39.7. Intended outcome

A sound design does more than drop columns. It can explain **why each feature is needed, which groups the dataset covers, where tenant/purpose controls reside, how data was aggregated pre-sharing, what information the model could still infer, and which artifacts must be handled upon deletion or restore**.

## 40. Practical exercise: training data minimization for support-ticket classification

### 40.1. Problem statement

An e-commerce platform wants to train a **support-ticket intent classifier** with labels **DELIVERY_STATUS, RETURN_REQUEST, PAYMENT_QUESTION, OTHER**. Multi-tenant source:

~~~text
ticket_ref, tenant_ref, customer_ref, sender_email,
sender_phone, shipping_address, subject_text,
message_body, message_attachments, support_chat,
order_ref, payment_reference, agent_note,
created_at, resolved_at, intent_label,
resolution_details, processing_state, deletion_version
~~~

Some free-text messages may hold **fake exercise tokens, third-party info, and various PII**. The environment includes an **annotation vendor**, model registry, vector search, experiment dashboard, object storage, backup snapshots, and an external model provider.

The team proposes:

~~~text
1. SELECT * from support tickets across all tenants without checking purpose.
2. Send full message bodies and attachments to annotators.
3. Hash phone with SHA-256 and declare the entire dataset anonymous.
4. Use ticket_ref directly as a model feature.
5. Randomly split by individual message even when tickets have multiple replies.
6. Upload raw transcripts to any vendor over API.
7. Log every failed training sample to logs and notebooks.
8. Retain full optimizer checkpoints and raw CSVs indefinitely.
9. Append production chatbot prompts/completions nightly without review.
10. Upon deletion, delete the source row and close the request as MODEL_FORGOT.
11. After backup restore, let the trainer rerun all queued jobs.
12. Measure overall accuracy only, ignoring rare groups/PII leakage.
~~~

### 40.2. Learner tasks

1. Write a **purpose statement** for the ticket-intent classifier, distinct from the original ticket-handling purpose.
2. Build a **source inventory/data map** covering ticket DB, attachments, annotation vendor, training shards, checkpoints, model, logs, vector index, and backups.
3. Classify **direct identifiers, quasi-identifiers, free text, secrets, business labels, derived embeddings**.
4. Build a **purpose-to-field matrix** with Required/Conditional/Derived/Not Needed.
5. Propose a **contract** passing only **redacted relevant subject/message snippets** and approved intent labels to the model.
6. Specify where **tenant and object-level authorization** is needed before extraction/join/annotation.
7. Design a **PII detection/redaction pipeline** and review plan for false negatives/positives using synthetic fixtures.
8. Distinguish **masking, redaction, pseudonymization, tokenization, aggregation, synthetic data**; explain why simple hashing fails anonymization.
9. Define a **sampling/active learning** strategy with quality and group coverage.
10. Design a **group split by ticket/customer** and time-based holdout where suitable, avoiding leakage across replies of the same ticket.
11. Define **label provenance, noisy labels, reviewer authority, and annotation comment controls**.
12. Propose a **vendor contract/recipient registry**: purpose, region, onward training, retention, deletion, access.
13. Compare **fine-tuning a classifier**, embedding + classifier, and RAG/inference per task without training unneeded foundation models.
14. Design **training environment IAM/KMS/network/logging** with no raw exports by default.
15. Write a **SQL projection** selecting only eligible rows by tenant/time/deletion and approved fields.
16. Write a **pipeline pseudocode** covering eligibility, transformation, splitting, QA, and version publishing.
17. Create a **YAML training data contract** with purpose, source, field allowlist, model consumer, retention, and deletion.
18. Design a **dataset/model/checkpoint lineage graph** for traceability upon source deletion.
19. Explain why **deleting a dataset does not equal machine unlearning**, and when retrain/withdraw/impact review is needed.
20. Design **backup restore reconciliation** preventing use of revoked dataset/model versions.
21. Write **at least 15 test cases**, covering cross-tenant, unknown fields, train-test leakage, vendor/region changes, PII scanner misses, canary extraction, stale queued jobs, and restores.
22. Define **metrics** for feature minimization, privacy findings, model utility/fairness, artifacts/retention, and deletion impact.
23. Describe an **incident runbook** when a model is found emitting a real customer note excerpt.
24. Propose how to **reduce annotator exposure** via snippets/crops/structured labels instead of bulk raw transcripts.

### 40.3. Suggested solution table

| Component | Recommended design | Avoid |
| --- | --- | --- |
| **Training input** | Minimal redacted ticket content sufficient for intent. | Full customer profiles, payment references, entire attachments. |
| **Dataset join** | Tenant/object policy at trusted source. | SELECT across all tenants because trainer has admin rights. |
| **Subject ID** | Temporary use for group split/dedup, then drop from features. | Feeding direct IDs into model to boost accuracy. |
| **Label** | Approved intent label, provenance, and quality review. | Copying raw free-text agent reasons containing PII. |
| **Annotator** | Task-scoped permissions, safe snippets, retention. | Vendor downloading all tickets indefinitely. |
| **Training/eval** | Group/time-aware splits, leakage tests, utility/fairness checks. | Random row split + aggregate accuracy only. |
| **Provider** | Verified purpose/contract/region and data-use permissions. | Sending raw data to arbitrary endpoints just because TLS is used. |
| **Artifact** | Model registry, checkpoint schedule, restricted downloads. | Public weights/adapters or keeping full optimizer state forever. |
| **Deletion** | Lineage, per-artifact impact, retrain/unlearn/withdraw review. | Deleting CSV and claiming the model forgot. |
| **Restore** | Current eligibility/deletion/rights gates before training/deploy. | Auto-enabling old datasets/models post-restore. |

### 40.4. Deliverables

Learners should prepare **a Mermaid lineage diagram, purpose-to-field table, training contract YAML, SQL/pseudocode extraction, annotation protocol, train–validation–test plan, data retention matrix, threat model, test matrix, model-deletion impact flow, and dashboard metrics**.

A passing submission does more than shrink storage or record counts. It demonstrates that **every sample is authorized, every feature is needed for the goal, sensitive data is removed before sharing, the model is evaluated for sufficient quality, and copies/model artifacts have verifiable lifecycle accountability**.

## 41. Common anti-patterns in training data minimization

| Anti-pattern | Why wrong/risky | Improvement |
| --- | --- | --- |
| **“More data is always better.”** | Over-collection, over-retention, and memorization. | Purpose-to-feature mapping, learning curves, scoped datasets. |
| **“Already used for support, so okay to train.”** | Purpose creep and exceeds source conditions. | Separate training purpose review and source eligibility. |
| **“consent=true means any model can train.”** | Ignores purpose/version/scope/withdrawal. | Task-specific current processing decision. |
| Using **SELECT \*** then dropping PII in notebooks. | Raw data already loaded/shared to unneeded workers. | Source-side projection, trusted transformation. |
| Removing email/phone yet keeping full address, times, rare IDs. | Easy inference/linkability. | Quasi-identifier/aggregate impact review. |
| Plain-hashing phone numbers and calling it **anonymous**. | Dictionary attacks, stable linkability. | Managed pseudonyms/HMAC when needed; limit recipients and retention. |
| Treating token IDs as non-sensitive data. | Can decode/reconstruct substantial content. | Classify and control like source-related data. |
| Treating embeddings as “PII removed.” | Can leak source or attributes. | Source lineage, ACLs, retention, tests. |
| Small model adapters assumed safe by default. | Weights can still memorize. | Model artifact classification and leakage review. |
| Keeping all-time records just because the data lake has them. | Unproven time window, drift, over-retention. | Window and sufficiency tests. |
| Random sampling erases rare groups. | Utility/fairness fails reality. | Representative sampling and protected-group metrics. |
| Using raw outliers to debug on dashboards. | Rare samples easily identify individuals. | Synthetic/redacted examples, controlled review. |
| Using future outcomes as features. | Target leakage, illusory metrics. | Point-in-time constraints and feature timestamps. |
| Random row split across messages in the same ticket. | Near-duplicate train/test, distorted accuracy. | Group/document/time-aware splits. |
| Fitting scalers on combined train + test. | Preprocessing leakage. | Fit on train, then transform validation/test. |
| Measuring aggregate accuracy alone. | Hides weak groups, false negatives, and risk. | Authorized subgroup metrics and disclosure controls. |
| Annotation vendor receives full customer profiles. | Unneeded exposure surface. | Redacted task-specific snippets/crops. |
| Reviewer comments record raw phone numbers. | Introduces PII into annotations despite clean input. | Structured labels and safe comment controls. |
| Regex scanner pass = **100% PII-free**. | Detectors miss variants and contextual leaks. | Modality-aware review/regression, residual risk reporting. |
| Blurring faces and calling images anonymous. | Metadata, location, context still identify. | Threat review, metadata scrub, limit exposure. |
| Synthetic data from real data assumed anonymous. | Can copy rare records or PII. | Nearest-neighbor/memorization/linkability tests. |
| DP label solely from inference noise. | No verified training DP guarantee. | Explicit DP mechanism/accounting/adjacency, expert validation. |
| Reporting user-level DP when only per-row protected. | Multi-row users make guarantee misstated. | Unit definition and composition/utility review. |
| Calling federated learning **leak-proof**. | Updates/gradients or metadata still leak. | Secure aggregation/DP/controls per threat model. |
| Many train/test rounds without privacy budget tracking. | Composition and leakage across evaluations. | Accounting, controlled experiments, and release policy. |
| Inferring vendor data-use terms from product name. | Actual onward training/retention unknown. | Verify contract/configuration/region and vendor controls. |
| Allowlisting an entire AI vendor domain. | Vague recipient/purpose. | Approved endpoint, workload, contract, egress PEP. |
| Sending production prompts to fine-tuning by default. | Inference purpose differs from training. | Separate review, sample/redact or synthetic. |
| Fine-tuning foundation models to memorize customer docs. | Weights hard to update/delete, high leakage. | Consider RAG with ACLs or source-side retrieval where suitable. |
| Treating RAG as free of sensitive data issues. | Chunks, vectors, prompts, and logs keep content. | Authorization at retrieval, lifecycle for copies. |
| Caches/training shards without TTL. | Raw data persists after registry deletion. | Copy inventory, cleanup, and per-target evidence. |
| Keeping full optimizer checkpoints forever. | Gradients/metadata/influence persist long. | Purpose-bound artifact retention and IAM. |
| Making weights public despite Confidential training source. | Extraction or onward distribution risk. | Model asset labels, release review, and monitoring. |
| Deleting source CSV and claiming **model forgot**. | Model/checkpoints retain data influence. | Lineage, retrain/unlearning/withdraw with evidence. |
| Output filter pass = model influence erased. | Blocking one string does not alter weights. | Model-data influence assessment. |
| Vendor notice sent = vendor deleted. | Lacks acknowledgment and scope. | Separate external target status, contract follow-up. |
| Backup restore auto-deploys old models. | Revives withdrawn data/permissions/models. | Independent ledger, quarantine, and reapproval gates. |
| Queued training job uses stale approval. | Purpose, tenant, retention may have changed. | Job-time revalidation and cancellation. |
| Shared service account with all-tenant rights. | Confused deputy and data exfiltration. | Trusted scope, narrow IAM, object authorization. |
| Logging failed samples verbatim. | Telemetry becomes a second sensitive corpus. | Safe reason codes, references, synthetic debugging. |
| Using production snapshots in CI. | Leaks via test artifacts, logs, and developers. | Synthetic fixtures, isolated protected drills when genuinely needed. |
| Security review checks encryption only. | Encrypted yet wrong fields/purpose/recipient. | Defense-in-depth: minimization, auth, lifecycle, model privacy. |
| Marking deletion impact COMPLETED upon opening ticket. | Model/artifacts/downstream unhandled. | Per-target statuses, partial/unknown outcomes. |
| Skipping review when model task or schema changes. | Silent field/recipient scope creep. | Contract versioning and review triggers. |

## 42. Design and operations checklist for Training data minimization

### A. Purpose, sources, and conditions of use

1. **Are model task and inference point clear?** Are benefiting users/tasks accurately described?
2. **Was training purpose evaluated separately from sources?** No automatic reuse of support/payment/chat logs?
3. **Are data owner, model owner, and authorized reviewers assigned?**
4. **Have tables, documents, logs, media, and external sources been inventoried?**
5. **Are classifications of raw, derived, and aggregate datasets defined?**
6. **Is third-party data checked within free text or media?**
7. **Is current subject/record/tenant eligibility verified?**
8. **Are retention, legal holds, and deletion states evaluated within proper scope?**
9. **Does public/web data have valid provenance, rights/terms, and usage periods?**
10. **Does the training contract state prohibited or out-of-scope uses?**

### B. Data minimization and quality

11. **Does an R/C/D/N purpose-to-feature matrix exist?** Is every feature justified?
12. **Can aggregates, generalization, or synthetic data be used instead?**
13. **Does SQL/ETL project only needed fields right at the source?**
14. **Are tenant, time window, row filters, and sample-size strategy defined?**
15. **Are direct identifiers excluded from model features unless needed?**
16. **Have quasi-identifiers/linkability and small-group risks been evaluated?**
17. **Are free text/images/audio/OCR/metadata handled per modality?**
18. **Are secrets excluded with incident response if credentials appear?**
19. **Do pseudonyms have bounded keys/scope/retention?**
20. **Does synthetic data have near-duplicate/memorization/linkability tests?**
21. **Does sampling check rare-group representation and utility/fairness?**
22. **Does deduplication cover entity/document/media grouping?**
23. **Do train–validation–test splits prevent subject/time/source leakage?**
24. **Does feature engineering enforce point-in-time availability and avoid label leakage?**
25. **If DP applies, are unit, accountant, epsilon/delta, composition, and evidence documented?**
26. **Are residual privacy risks and false-negative detector coverage reported clearly?**

### C. Sharing, training, and artifacts

27. **Is trusted actor/workload/tenant authorization enforced?**
28. **Are training zones, object stores, KMS, and network egress restricted?**
29. **Are dataset versions/manifests/feature schemas immutable post-approval?**
30. **Do annotation tasks minimize previews and scope access appropriately?**
31. **Have vendors/recipients/regions/contracts and onward training been verified?**
32. **Do reused prompts/completions/feedback have their own training purpose?**
33. **Do RAG/embeddings enforce retrieval ACLs and deletion lineage?**
34. **Do models/adapters/checkpoints have classification, download controls, and versioning?**
35. **Do logs/APM/experiment tracking avoid raw samples/IDs/keys?**
36. **Are training/test keys separate from production keys, with real data kept out of CI?**
37. **Do model leakage/memorization probes test using synthetic canaries?**
38. **Do output/release gates separate privacy findings from utility/fairness?**
39. **Do dataset/model backups have owners and retention?**

### D. Retention, deletion, restore, and evidence

40. **Do raw staging, shards, labels, checkpoints, and logs have TTLs and cleanup owners?**
41. **Do datasets recheck current eligibility prior to queued jobs/retraining?**
42. **Can source-to-dataset-to-model lineage trace affected versions?**
43. **Do deletion workflows distinguish deleting sources, shards, model artifacts, and influence?**
44. **When retraining/unlearning/withdrawal is needed, are reviewers and verification methods defined?**
45. **Is full machine unlearning never claimed without supporting evidence?**
46. **Are vendor deletions/acknowledgments tracked without forcing unknowns into success?**
47. **Do restores from old backups reconcile current deletions/rights before training/deployment?**
48. **Are stale events/queued jobs blocked from recreating withdrawn datasets?**
49. **Do audits record safe refs/outcomes instead of raw PII or full training samples?**
50. **Have cross-tenant, schema drift, scanner miss, train-test leakage, DP claim, canaries, and restores been tested?**
51. **Do dashboards cover utility, risk, fairness, lineage, retention, and unknown coverage?**
52. **Do dataset/vendor/model-task/region/new-field changes have review triggers and version gating?**

## 43. Summary

**Training data minimization** in **Analytics and AI** is the practice of **turning a broad, high-risk dataset into a set of examples/features/labels sufficient for an approved ML goal**, while bounding **records, fields, timeframes, granularity, recipients, access, and lifespan**. A model may need many examples to learn well, yet **never needs every direct identifier, full transcript, raw attachment, or indefinite history** merely because the data exists.

A sound process begins with **purpose and data inventory**, establishes a **purpose-to-field/feature contract**, narrows **rows/tenants/time windows**, handles **PII/secrets, media, and free text**, validates **sampling, deduplication, representation, and train-test leakage**, and trains inside an **isolated environment** with **dataset/model versioning**. Controls like **redaction, pseudonymization, synthetic data, DP, RAG, and encryption** each carry distinct **assumptions, scope, and limits**; none replaces authorization, rights reviews, or retention.

Minimization does not end when a job reports **training completed**. **Feature stores, tokenized shards, annotations, embeddings, optimizer checkpoints, model weights, adapters, experiment logs, vendors, and backup copies** can all retain source data or influence. Upon deletion/withdrawal, require **lineage and a model impact assessment**; deleting a raw CSV does not prove the model forgot, and restoring an old backup must never auto-enable ineligible datasets or models.

Within the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, success is measured by **purpose-aligned, sufficient, justified data protected from source to model**, alongside **verified quality/fairness, leak-free metadata evidence, and clear deletion/restore lifecycles**. Whenever a derived artifact, vendor copy, or level of influence removal from a model cannot be verified, report **PARTIAL/UNKNOWN and an action plan** rather than making unsubstantiated absolute privacy claims.
