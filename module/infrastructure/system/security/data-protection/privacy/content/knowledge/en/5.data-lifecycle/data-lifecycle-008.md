# Data Derived from Source Data

## 1. Learning Objectives

After this lesson, you can:

1. Explain **data derived from source data** (derived data) and distinguish it from directly collected data, inferred data, aggregated data, pseudonymization, and anonymization.
2. Identify new data generated during cleaning, joining, computing, segmenting, profiling, or running analytical models over personal data.
3. Assess privacy risks of derived data, even when records no longer contain full names or phone numbers.
4. Manage processing purposes, data provenance, sharing, retention periods, deletion, and data subject rights across the **entire processing chain**.
5. Design a workflow for creating and using derived data following **Privacy by Design** principles, with controls and accountability.

> **Key takeaway:** Derived data does not automatically become anonymous data or free to use for any purpose. A score, classification label, interest profile, or representation vector built from personal data can still relate to an identifiable person, and may even reveal information they never directly provided. Privacy protection must follow data from its source to derived products and where they are used.

## 2. What Are Source Data and Derived Data?

### 2.1. Source Data

In a specific processing workflow, **source data** is the input information collected, received from another source, or fetched from an upstream system to serve subsequent processing. "Source" is a role **relative to the workflow under review**: an aggregated table created by System A can become input data for System B.

For instance, an e-commerce app has order records containing order timestamp, total amount, order status, and customer ID. For a job calculating order count over 30 days, those order records are the input data source. They may have undergone format validation or cleaning in earlier steps.

### 2.2. Derived Data

**Derived data** is information created by transforming, computing, joining, aggregating, inferring, or analyzing one or more data sources. It can be:

- A **computed value**, such as monthly total spend or usage count of a feature.
- A **behavioral metric**, such as purchase frequency, session duration, or activity level.
- A **segment label**, such as "returning customer," "new user," or "needs support."
- A **prediction or inference**, such as churn likelihood, interests, or risk of learning difficulties.
- A **summary, feature, or numerical representation**, such as extracted keywords, embedding vectors, similarity scores, or model outputs.
- A **multi-person statistic**, such as lesson completion rate per class, if constructed from individual-level events.

Not every derived artifact is personal data; that depends on whether the data remains **attached to, related to, or capable of identifying an individual** in real-world circumstances. However, dropping a name column, swapping in IDs, or summing several records does not suffice to claim data is anonymized.

### 2.3. Illustrative Examples

Suppose a customer has three completed orders in 30 days. The system can create the following values:

| Input Data | Processing Operation | Derived Data |
| --- | --- | --- |
| Three completed orders | Count orders in 30 days | `completed_orders_30d = 3` |
| Values of three orders | Sum total value | `spend_30d = 1_200_000` (VND, example) |
| Order timing and frequency | Apply segmentation rules | `segment = "frequent_buyer"` |
| Interaction history, orders, response levels | Prediction model | `churn_probability = 0.18` |
| Many customers with monthly orders | Count and aggregate | "4,820 completed orders" |

The first three metrics are computed or classified by rules; the predicted score is an inferred output that may be wrong; the final metric may be statistical data with lower identification risk if aggregation level and disclosure methods are genuinely appropriate. The degree of connection to individuals differs across outputs.

## 3. Common Types of Derived Data

| Type | How Formed | Example | Privacy Note |
| --- | --- | --- | --- |
| **Format transformation** | Normalize, split, merge, clean | Normalize phone numbers, split names, convert timezones | Usually remains the same personal data in another form; new copies must be governed |
| **Direct calculation** | Formula over records | Age inferred from birth date; login count | Remains person-related if attached to user ID |
| **Per-person aggregation** | Combine multiple events of one person | 90-day total spend, absence count | Can expose behavior that individual isolated events do not show |
| **Multi-source joining** | Join profiles via shared keys | Orders + app behavior + support history | Increases identifiability and profiling depth |
| **Inference and prediction** | Rules or models generating labels/scores | "Likely facing difficulties," risk score | Can be wrong, biased, or reveal sensitive information |
| **Recommendations/personalization** | Build preferences, rankings, suggestion lists | Preferred product groups, recommended content | Requires purpose limitation and tracking controls |
| **Feature representations** | Extract features, embeddings, biometric templates | Text vectors, facial features | May allow linking, matching, or re-identification |
| **Multi-person aggregation** | Statistics, grouping, reports | Daily lesson completers count | Overly small cells or granular breakdowns can still leak info |
| **Auto-generated content** | Summarize, classify, generate text from profiles | Support call summaries; profile evaluations | Can contain personal info, wrong inferences, or third-party info |

**Inferred data is a subset of derived data**, yet not all derived data is inferred. Calculating "total spend" follows clear arithmetic rules; concluding "this person likely faces financial hardship" is an inference requiring assessment of reliability, purpose, and impact.

## 4. How Does Derived Data Differ from Anonymous Data?

### 4.1. Removing Identifiers Does Not Equal Anonymity

A table retaining only `user_id`, `sleep_duration`, and `stress_score` may contain no names, yet still relates to a person if a `user_id → account` mapping table exists or if behavioral sequences suffice to identify them.

Distinguish four cases:

| Status | Description | How to Evaluate |
| --- | --- | --- |
| **Retains direct identifier** | Derived record attaches name, email, or lookup customer number | Clearly must be governed as personal data |
| **Pseudonymized** | Identifiers replaced by codes, linkage keys stored separately | Individuals remain re-identifiable; generally continues as personal data |
| **Derived data without visible identifiers** | No obvious names/codes, yet joinable via behavior, time, location, or auxiliary data | Must evaluate linkability and re-identification risk in context |
| **Suitably anonymized data** | No longer identifiable by means reasonably likely to be used in the relevant context | Must evaluate actual methods and re-identification risk; do not assume from field names |

### 4.2. Aggregated Data Can Also Disclose Information

Suppose a report states only **one person** in a group used a special support service. Anyone knowing the group membership list can deduce that person's identity or attribute. Breaking down by day, class, gender, region, and age too finely can create tiny statistical cells.

Measures depending on need include reducing grouping dimensions, coarsening time/region buckets, setting minimum publication thresholds, controlling repeated queries, or applying appropriate statistical disclosure controls. **No single universal count threshold guarantees anonymity in all cases.**

### 4.3. Embeddings, Hashes, and Models Are Not Inherently Safe

- **Embeddings** can represent text, voice, images, or behavior as vectors. Vectors can still enable individual matching, attribute inference, or profile linking depending on design.
- **Hashing** emails or phone numbers deterministically can be matched against predictable values. Hashing does not automatically produce anonymous data.
- **Trained models** are not simply equivalent to all input records, yet still require assessing memorization, extraction, training-set membership inference, and data in related artifacts.
- **Encryption** protects data from unauthorized access, yet does not sever the link to individuals if authorized parties can still decrypt or look it up.

## 5. Where in the Lifecycle Does Derived Data Form?

```mermaid
flowchart TD
    A["Data sources: forms, transactions, behavior, partners"] --> B["Normalization and quality checks"]
    B --> C["Joining and computation"]
    C --> D["Metrics, labels, profiles, predictions"]
    D --> E["Used in product / decisions"]
    D --> F["Reporting or restricted sharing"]
    D --> G["Storage, expiration, updates, or deletion"]
    A -. "Source changes / rights requests" .-> H["Review dependent derived data"]
    H --> C
    H --> G
```

A derived artifact can become the source for further processing. Example: learning events → completion rate metric → support-need prediction → learner segmentation → outreach campaign. **Each step changes the information type, audience, and impact on individuals**, so privacy cannot be evaluated solely at the initial form.

### 5.1. Data Provenance and Lineage Map

**Data lineage** describes where data comes from, how it transforms, what artifacts it spawns, and which systems receive them. This forms the basis for evaluating purpose, fixing errors, deleting data, and discovering unexpected consumers.

Example:

| Output | Dependent Sources | Workflow | Where Used |
| --- | --- | --- | --- |
| `orders_30d` | Orders table, status, timestamps | Count completed orders in 30 days | Account page; internal reports |
| `buyer_segment` | `orders_30d` and segmentation rules | Assign label by threshold | Experience personalization |
| `churn_score` | Usage history, purchases, support interactions | Run prediction model | Prioritized care, if valid purpose exists |
| `daily_completed_orders` | Multi-person transaction events | Aggregate daily order counts | Operational reporting |

If a customer's order history is corrected, at minimum dependent outputs like `orders_30d` and `buyer_segment` must be reviewed for accuracy; depending on the case, predicted scores may also need recalculation or invalidation.

### 5.2. Do Not Overlook Auxiliary Data

Derived data can live in **model feature stores, caches, search indexes, recommendation systems, analytics warehouses, logs, export files, backups, dashboards, customer support tools, and third parties**. One cannot govern the full lifecycle merely by deleting a column in the primary database.

## 6. Characteristic Privacy Risks

### 6.1. Unintended Purpose Creep

Users provide order history to complete deliveries. If an organization infers financial circumstances or personal traits from it for marketing, the processing now has a **different purpose and impact**. Valid initial collection does not automatically validate every subsequent derived purpose.

New purposes, processing bases, necessity, proportionality, transparency, and data subject rights/choices must be assessed under applicable regulations.

### 6.2. Inferring Information Users Never Directly Provided

Signals such as online hours, frequent places, purchased products, and search keywords can combine to predict health, family status, income bracket, or emotional state. Such conclusions can be highly private even when each individual input signal appears ordinary.

**Ability to infer does not mean the inference is accurate.** Distinguish facts, estimates, and predictions; record confidence levels and avoid assigning definitive labels to individuals.

### 6.3. Misclassification, Bias, and Impact on Opportunities

A model might label users "low engagement" merely because they share devices, face poor internet, or disabled tracking. If labels drive perks, support, or access decisions, bias can cause tangible harm.

Check input quality, error rates, disparate impacts across user groups, feedback avenues, and human review before decisions with significant effects.

### 6.4. Increased Linkability and Re-Identification

Joining order, location, app, and partner data can build a richer profile than any single system permits alone. Shared cross-source IDs lower joining cost while magnifying impact if leaked or overused.

### 6.5. Outliving Source Data

If source records are deleted while labels, scores, or feature sets persist in analytics systems, the organization may continue holding info about a person without a clear reason. Deleting source data **does not automatically** wipe all derived artifacts.

## 7. Privacy by Design When Creating Derived Data

### 7.1. Start from Genuine Purpose and Needed Outputs

Instead of asking "what additional attributes can we predict?", ask:

1. Which output does the product or business decision genuinely need?
2. To produce that output, exactly which fields, granularity, frequency, and time window are needed?
3. Can aggregation, local processing, or non-individualized methods still meet the goal?
4. How will outputs affect individuals if inaccurate or misused out of purpose?
5. When the purpose ends, how can computation, sharing, and deletion of derived data be halted?

| Need | Risk-Increasing Approach | Options to Consider |
| --- | --- | --- |
| Count lesson completions | Store all granular behavior and profiles per learner in analytics warehouse | Aggregate counts by lesson/day if sufficient |
| Cart reminders | Use full purchase history to guess life circumstances | Limit to current cart state and short durations |
| Detect anomalous transactions | Copy all account data across many departments | Build only needed features; control access and retention |
| Content recommendations | Retain persistent device IDs and track cross-service | Prefer user-selected interests, contextual signals, or on-device processing where suitable |
| Monthly activity reports | Export individual lists with emails | Aggregate per period at sufficient detail and check small-group risks |

### 7.2. Reduce Information Early

- **Minimize source data:** Do not feed every input field into pipelines merely because it exists.
- **Reduce resolution:** Use age brackets instead of full birth dates, regions instead of precise GPS, dates instead of millisecond timestamps when sufficient.
- **Reduce timeframe:** Process only needed data windows; avoid keeping intermediate data longer than needed.
- **Reduce linkability:** Use business-scoped IDs; isolate mapping tables; avoid one universal cross-product ID.
- **Reduce out-of-purpose reuse:** Restrict exports, sharing, query permissions, and data usage contracts.

### 7.3. Keep a Boundary Between Computation and Decisions

A predicted score is only a **supporting input**, not self-proving truth about an individual. For example, `support_need_score = 0.82` does not mean "the user definitely needs support," much less justify adverse automated treatment without assessing purpose, quality, and consequences.

For decisions significantly impacting rights or opportunities, consider reliability, appropriate explanations, error evaluation, authorized-viewer controls, and review request channels under applicable law.

## 8. Recording Provenance, Calculation Rules, and Accountability

To govern derived data verifiably, build a **derived data catalog** and dependency map. Each output needs an owner and clear operational rules.

| Item to Record | Example for `engagement_30d` |
| --- | --- |
| Name and meaning | Number of days with learning activity in the last 30 days |
| Purpose | Display progress to learners and appropriately authorized staff |
| Source data | Lesson completion events, timestamps, account ID |
| Processing operation | Count distinct active days within 30-day window |
| Link to individuals | Yes; attached to account, remains personal data |
| Owner | Progress feature team |
| Creating/storing system | Computation service and progress store |
| Consumers | Progress page, support system if needed |
| Update timing/method | Recalculate on schedule or when source events change |
| Retention period | Aligned with progress display purpose and applicable obligations |
| Source deletion/correction | Recalculate or invalidate dependent metric after source handling |
| Safeguards | Role-based access limits; export and log controls |

**Do not necessarily store all source data inside the same table as outputs** just to preserve auditability. Store references to calculation logic versions, data sources, and computation timestamps; design details should balance traceability against data minimization.

### 8.1. Illustrating Representation of a Derived Artifact

The JSON example below illustrates technical metadata; account IDs are synthetic:

```json
{
  "account_id": "ACC-1042",
  "metric": "engagement_30d",
  "value": 8,
  "computed_at": "2026-11-30T02:00:00Z",
  "window_days": 30,
  "calculation_version": "v2"
}
```

This record remains attached to `account_id`, so it typically remains person-identifiable in the system. Attaching formula version and computation time helps spot stale data, yet does not replace purpose, retention, and access controls.

### 8.2. Illustrating a Reproducible Calculation

```sql
-- Illustration: count of completed orders per account in 30 days.
SELECT
    customer_id,
    COUNT(*) AS completed_orders_30d
FROM orders
WHERE status = 'completed'
  AND completed_at >= :window_start
  AND completed_at < :window_end
GROUP BY customer_id;
```

Outputs containing `customer_id` are individual-level data, even without full names. If reports only need total completed orders in the period, consider **computing aggregated totals at the source** and transferring only the needed count to recipients. Calculation rules must standardize timezones, time windows, cancellations/refunds, and source usage rights to avoid generating false numbers.

## 9. Quality of Derived Data and Explainability

Derived data can err due to **wrong source data, faulty formulas, outdated assumptions, or model drift over time**. Privacy protection also involves not acting on inaccurate conclusions that harm individuals.

Operational workflows should distinguish:

- **Fact:** "Three completed transactions exist in 30 days per current source."
- **Derived metric:** "Average purchase frequency in period is X."
- **Rule-based label:** "Classified as 'frequent buyer' per threshold Y."
- **Prediction:** "Model estimates churn probability at 18%."

Organizations must know who sets thresholds, which data models use, when outputs are computed, and when refreshes occur. Never display a prediction as an indisputable fact, or reuse scores for another purpose without re-evaluation.

### 9.1. When Sources Are Modified

Suppose a customer receives a refund for an order previously counted as "completed." If `completed_orders_30d` drives segmentation, the system must clarify whether order state changes **trigger metric recalculation, label updates, and syncing recipients**.

Not every discrepancy can update instantaneously; workflows should define acceptable lag, owners, and ways to avoid using stale outputs in critical decisions.

## 10. Transparency and Data Subject Rights

### 10.1. Transparency Goes Beyond Entered Data

Privacy notices should reflect **actual processing activities**: whether the organization builds interest profiles, prediction scores, behavioral segments, or combines multi-source data; purposes and recipients; and how applicable rights and choices operate.

A user may know they submitted orders and addresses, yet not know the system infers interests or behavioral labels from that info. For inferences with significant impact, evaluate sufficiently clear explanations so individuals understand the nature of processing under applicable rules, while avoiding overstating precision.

### 10.2. Access, Correction, or Objection Requests Concerning Outputs

Depending on applicable rules, data subject rights may pertain to organization-generated data, not solely fields users typed directly. Thus workflows must be able to **identify which derived data relates to a person**, assess specific rights and conditions, and execute valid handling.

| Request or Scenario | What Needs Evaluation |
| --- | --- |
| User finds source birth date is wrong | Must age fields, age brackets, and eligibility rules be recalculated? |
| User corrects transaction history | Do total spend, segments, and predicted scores depend on edited data? |
| User requests access to info about them | Do derived profiles, labels, and scores fall within applicable rights? How to respond? |
| User objects to a processing purpose | Must computing, using, or sharing derived products for that purpose stop? |
| User requests deletion | Which derived records, copies, and recipients must be checked alongside retention grounds/exceptions? |
| User believes wrong predicted label caused harm | Does a mechanism exist to log complaints, review sources/rules/impacts, and adjust appropriately? |

**Do not assume** every label, score, or model weight must be disclosed, edited, or deleted identically across all scenarios. Scope of rights and exceptions depend on applicable law, data nature, processing purpose, and interests of involved parties. System designs should help organizations **find and evaluate** relevant data rather than losing track of where it lives.

## 11. Managing Retention, Updates, and Deletion of Derived Data

### 11.1. Each Derived Artifact Needs an Appropriate Retention Period

Do not assume that because source data has long retention, every derived score or label must share that duration; nor auto-delete data under valid retention obligations merely because a secondary use ended.

Examples:

| Data Product | Potential Retention Reason | Governance Rule to Define |
| --- | --- | --- |
| 7-day activity metric | Display current progress | Recalculate on window; expire old snapshots |
| Content recommendation interest tag | Suggest within a session/cycle | Expire or update as signals change; do not keep forever |
| Fraud risk prediction score | Support valid risk controls | Separate purpose, impact level, access, duration, and review mechanism |
| Suitably aggregated stats table | Long-term trend reporting | Check re-identification risk and disclosure purpose |
| Intermediate files/feature caches | Improve computation performance | Set short lifecycles, limit sharing, auto-clean |

### 11.2. "Delete Source" Does Not Automatically "Delete Derived"

When a source record is edited or deleted, trace dependency paths:

```mermaid
flowchart TD
    A["Source edited, deleted, or basis expired"] --> B["Locate dependent derived data"]
    B --> C{"Output still needed with valid processing basis?"}
    C -- "No" --> D["Stop using and delete / expire per policy"]
    C -- "Yes, yet stale" --> E["Recalculate, fix, or invalidate"]
    C -- "Yes and still valid" --> F["Retain within defined scope, period, and access limits"]
    D --> G["Review caches, reports, recipients, logs, copies"]
    E --> G
    F --> G
    G --> H["Record action and verify outcome"]
```

In practice, **not every deletion request requires immediate erasure of all data in all cases**: retention grounds or exceptions may apply under relevant rules. Clearly defining scope, outcomes, and technical boundaries avoids unverifiable promises.

### 11.3. Different Output Categories Need Different Handling

1. **Person-linked derived records:** May require deletion, correction, invalidation, recalculation, or cessation of use depending on applicable rights and obligations.
2. **Copies, caches, and indexes:** Require expiration or change-sync workflows to prevent stale data reappearing.
3. **Partner-exported reports:** Require managing recipient obligations, deadlines, and support for valid requests.
4. **Multi-person statistics:** Must assess whether individual linkability remains, aggregation quality, and retention need.
5. **Training sets, features, and model artifacts:** Must evaluate usage scope, linkability, memorization/recreation capability, risk-reduction controls, and applicable rules. Never claim deleting one source row automatically removes all its influence from a trained model.

### 11.4. Building Rights Handling into Architecture

If a system stores only `score` without knowing sources or linked people, correction/deletion becomes very hard. If it stores all source data alongside scores indefinitely for "easy traceability," over-collection risk rises.

Solutions must balance: **minimal provenance metadata, controlled IDs, calculation versions, expiration policies, and dependency lookup**. These elements allow locating outputs needing handling without forcing full personal data duplication into every pipeline.

## 12. Sharing Derived Data with Departments and Partners

A table of "purchase propensity scores," "predicted income brackets," or embeddings can still relate to individuals, even without names. Sharing should happen only with an appropriate purpose and basis, minimal scope, and matching controls.

Before sharing, answer:

- Does the recipient need **individual-level data** or just aggregated statistics?
- Can labels not serving the defined purpose be stripped?
- Can the recipient look up identities or join with other datasets?
- For what purposes may they use outputs, and may they reuse or onward-transfer them?
- How are retention periods, access controls, security, incident reporting, and subject-rights handling specified?
- If source data is fixed/deleted, how does the recipient stop using or update derived products when needed?

For instance, a partner running an admin dashboard needing only **total learner completions per lesson** does not inherently need `student_id`, predicted capability scores, and full study history. Encrypting the partner link secures transit; it does not answer which data truly needs sending.

## 13. Security Controls Supporting Privacy

Derived data often concentrates many signals about a person, warranting proportionate protection even without visible identifiers.

- **Purpose- and role-based authorization:** Who sees individual scores vs. aggregated figures; restrict bulk queries.
- **Environment and store separation:** Avoid moving real feature sets to test environments lacking adequate protection.
- **Protect mapping keys:** Restrict paths from pseudonyms or tokens back to identity.
- **Encryption and access control:** Protect data in transit and at rest; govern accounts, keys, secrets, and API permissions.
- **Statistical query controls:** Prevent users from repeating queries, tweaking filters, and deducing an individual's value from report differences.
- **Appropriate monitoring:** Track anomalous exports and unneeded access while avoiding over-logging personal info.
- **Check model/output leakage:** Assess whether models or APIs can echo raw source data, disclose dataset membership, or enable attribute inference.

Technical controls support privacy. If an inference activity is unnecessary or mismatched with purpose, **encryption, authorization, or masking names** will not fix that underlying flaw.

## 14. When Is a Privacy Impact Assessment Needed?

Computing a simple metric for a feature has a different impact than combining location, health, and transaction histories to predict individual behavior at scale. When outputs increase identifiability, sensitive inference, surveillance, classification, or significant user impact, consider a **Privacy Impact Assessment (PIA)** or equivalent form under applicable rules and policies.

Key questions:

1. **Purpose:** Why create this derived output? Does it serve a defined purpose or a new one?
2. **Source:** Where does source data come from, and what are its usage conditions and reliability?
3. **Processing:** What does joining, inferring, profiling, or model training reveal that raw data did not?
4. **Affected individuals:** Who is identifiable in outputs? Are children, vulnerable groups, or disproportionately affected groups involved?
5. **Consequences:** If labels are wrong, exposed, or drive flawed decisions, how are individuals harmed?
6. **Data reduction:** Can we avoid creating outputs, reduce precision, strip identifiers, aggregate, or process locally?
7. **Rights:** Can we locate, explain appropriately, fix, and handle requests regarding derived artifacts?
8. **Lifecycle:** How do outputs expire? Are there dependent tables, copies, partners, or models to review?
9. **Oversight:** Who monitors error rates, purpose drift, incidents, and re-assesses when models change?

Some legal frameworks mandate **DPIAs or equivalent evaluations** in certain scenarios. Obligations, documentation methods, and timing depend on jurisdiction and context; this lesson presents a mindset and does not replace identifying specific legal duties.

## 15. Practice Scenario: Learning Platform Analyzing Progress

An online learning platform collects lesson entry times, attempt counts, scores, and support messages. The product team wants to predict "dropout risk," store per-learner scores for three years, and share the predicted score table with an ad partner to "increase engagement." Data replaces names with `student_id` before transfer.

### 15.1. What Is Source Data vs. Derived Data?

| Component | Classification in Workflow | Points to Note |
| --- | --- | --- |
| Lesson open, submit, score events | Input data | Linkable to learners via timestamps and account IDs |
| Active days in 30 days | Derived metric | Computed from history; must update if source changes |
| "Dropout risk" score | Inferred/predicted data | Not certain fact; carries mislabeling risk |
| "Needs support" group | Derived classification label | Using the label can affect how learners are treated |
| Lesson completion count report | Aggregated data | Must check granularity and small-cell groups |
| `student_id` with internal lookup table | Linkable identifier | Replacing names with IDs does not guarantee anonymity |

### 15.2. Risk Analysis

**Purpose:** Predicting who needs study help differs from counting lesson completions; sharing that prediction for ads is yet another purpose. Each purpose, basis, and actual data necessity must be assessed.

**Quality:** Users may show low activity due to weak internet, shift work, or offline study, not necessarily "dropout risk." Model scores must be validated, interpretation bounded, and review mechanisms provided.

**Privacy and fairness:** An academic label can cause harm if used to restrict opportunities, discriminate, or spread to unneeded partners. Special scrutiny is needed if learners are children or vulnerable groups.

**Retention:** Three years should not be assumed necessary merely for modeling convenience. Each event, metric, predicted score, and report needs its own purpose, deadline, and handling plan.

**Identification:** `student_id` can still resolve identity internally, and partners can link it with other data. Data cannot be deemed anonymous solely from name replacement.

### 15.3. Proposed Design Adjustments

1. **Separate needs:** Lesson-improvement stats use aggregated reports; individual support creates only needed metrics for support-role personnel.
2. **Minimize data:** Do not feed private messages, contact info, locations, or full granular behavior into models unless necessity is demonstrated.
3. **Transparency:** Clearly explain analytics activities, output types, purposes, recipients, and applicable rights/choices in learner-friendly language.
4. **Limit decisions:** Do not treat "dropout risk" as fact; check quality, error rates, and how staff interpret results before significant impact.
5. **Limit sharing:** Do not send individual scores to ad partners solely for engagement; assess independent purposes and lower-data alternatives.
6. **Manage lineage:** Record which events create metrics, formula versions, recalculation, deletion, and synchronization when sources are edited.
7. **Retention periods:** Separate durations for source data, features, model scores, logs, and reports; keep only per valid need and obligation.
8. **Impact assessment:** Review labeling risks, inequity, linkability, and learner impacts prior to deployment.

### 15.4. Example De-Identified Payload

If the purpose is strictly counting **completions per lesson per day**:

```json
{
  "lesson_code": "LESSON-028",
  "date": "2026-11-30",
  "completed_count": 142
}
```

This output can be built from source data and converted into an aggregated report instead of sending full events with learner IDs to recipients. Still check inference risks from tiny groups, transmission metadata, logs, and other usage conditions.

## 16. Design and Operations Checklist

- [ ] Every derived data item clearly describes **inputs, operation, purpose, affected people, and owner**.
- [ ] Evaluated whether outputs remain person-related or identifiable, including via mapping keys, auxiliary data, or linkability.
- [ ] Appropriate processing basis and transparent notices exist for computing, inferring, joining, or repurposing under applicable rules.
- [ ] Considered **not creating**, aggregating, reducing granularity, or processing at source before saving individual profiles.
- [ ] Facts, computed values, labels, and predictions are distinguished; inferred outputs are not presented as certain truths.
- [ ] Accuracy, bias, update conditions, and output impacts on human-affecting decisions are tested.
- [ ] Storage inventoried: feature stores, caches, analytics tables, reports, logs, exports, backups, and recipient systems.
- [ ] Limits set on access, bulk queries, exports, and protecting identity-mapping keys.
- [ ] Sharing evaluated by **purpose, minimal data, recipient permissions, and retention limits**.
- [ ] Separate durations set for source data, intermediate data, and derived products where appropriate.
- [ ] Dependent outputs can be located when sources are edited, deleted, or lose basis; plans exist to recalculate, invalidate, or delete.
- [ ] Data subject rights workflows include reviewing relevant derived products within applicable rights and obligations.
- [ ] Risks of creating sensitive info, wrong inferences, re-identification, and disproportionate user impacts assessed.
- [ ] PIA/DPIA or equivalent reviewed when purpose, scale, linkability, or impact level changes.
- [ ] Accountable person assigned for periodic reviews when formulas, model versions, sources, or partners change.

## 17. Common Misconceptions

**"Only user-entered data is personal data."** Incorrect. Computed, inferred, or joined information can still relate to an identified or identifiable person.

**"Dropping names and keeping user IDs makes data anonymous."** Incorrect if mapping tables, behavioral sequences, or reasonable linkage means remain.

**"Prediction scores are objective results so need no verification."** Incorrect. Prediction scores depend on data, assumptions, and models; they can err and cause harm when used without controls.

**"Source data was validly collected so all derived data can be used for any purpose."** Incorrect. New inference, sharing, or decision purposes must be assessed separately under applicable conditions.

**"Aggregated data definitely cannot reveal individuals."** Incorrect. Small groups, overly detailed filters, or comparative queries can expose info.

**"Deleting source data means all derived data vanished."** Incorrect. Metrics, labels, caches, reports, copies, partner systems, and model artifacts require appropriate review.

**"Encryption alone solves privacy risks."** Incorrect. Encryption protects against some unauthorized access; it does not fix excessive collection, inappropriate inference, out-of-purpose use, or over-retention.

**"Model outputs lack names so no longer relate to a person."** Cannot conclude this. Identifiability, inference, linkability, and specific artifact types must be assessed.

## 18. Self-Check Questions

1. A table `user_id, total_spend_90d, churn_score` has no names. Why can it still be personal data?
2. Why must a "learner at risk of dropping out" label be governed differently from completed lesson counts?
3. Name four places derived data is stored outside the primary transactional database.
4. A person requests correcting their birth date. Which derived data might need updating? How do you find where it resides?
5. Why might removing names still be insufficient when publishing stats on a single-member group?
6. A system deletes all access history yet retains old behavioral prediction scores. What questions must be asked about purpose, retention, provenance, and individual rights?
7. When can aggregated reports replace individual-level tables sent to partners?
8. Why does deleting a record from a training set not necessarily mean its influence vanished from all model artifacts?

**Suggested answers:** (1) `user_id` can link to identity; metrics describe a specific person. (2) One is an arithmetic count, while the other is an inference that can err and affect treatment. (3) Feature stores, caches, analytics warehouses, logs, reports, backups, or partner systems. (4) Age brackets, eligibility statuses, metrics, and age-dependent labels; use data lineage to find them. (5) Someone knowing group membership can deduce the lone member's data. (6) Check whether retention is still needed, processing grounds, accuracy, derived copies, and ability to handle valid requests. (7) When the purpose needs only trend numbers or counts, not individual links. (8) Training artifacts emerged from optimization; memorization risks and corresponding mitigations must be evaluated.

## 19. Takeaways

- **Derived data** includes computed values, labels, profiles, predictions, feature representations, and statistics built from source data. Not all derived outputs are automatically anonymous.
- **Data lineage and dependencies** show where outputs come from, where they are used, and how to handle them when sources are corrected, expire, or require deletion.
- **Privacy by Design** requires reviewing purpose and necessity **before** creating individual-level metrics, inferences, or profiles; prefer aggregated/less-identifying outputs when sufficient.
- **Transparency, data subject rights, sharing limits, retention periods, and deletion** must cover both input data and derived products within appropriate scope.
- **Inference accuracy and impacts on people** are also part of privacy governance. Assess derived data by content, context, identifiability, and how it drives decisions.
