# Anonymization Instead of Deletion Where Appropriate

> **Chapter:** Data Deletion and Disposal  
> **Scope:** Determining when and how personal data can be **transformed into data that no longer identifies an individual** instead of completely deleting a processing output; distinguishing genuine anonymization from masking, pseudonymization, encryption, or unsafe aggregation. Content connects to Privacy by Design/Default, purpose limitation, minimization, transparency, subject rights, retention, sharing, privacy impact assessments, and copy control.
>
> **Limitation:** This is a technical and governance lesson, not legal advice for a specific system. **Meeting the standard of “anonymized data” and whether anonymization may substitute for deletion** depend on applicable law, data categories, who can link records, receiving environments, and real-world context. Thresholds like `k`, `epsilon`, timeframes, or criteria in examples are **illustrative parameters only**, not mandatory protection levels or compliance certifications.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the nature of **anonymization** and distinguish it from deletion, pseudonymization, masking, hashing, tokenization, encryption, aggregation, and redaction.
2. Recognize three risk modes—**singling out**, **linkability**, and **inference**—alongside auxiliary-data linkage attacks, small-group data, multi-report differencing, and technological drift over time.
3. Evaluate when an aggregated/anonymized output can support a valid purpose **after source identifying data is no longer needed**, and when data must be deleted or restricted instead of merely “relabeled anonymous.”
4. Design a workflow: **source inventory → purpose/retention/legal review → threat model → transformation → re-identification assessment → approval → publication/use → ongoing monitoring**, including `REVIEW_REQUIRED` outcomes when evidence is insufficient.
5. Understand techniques such as identifier removal, generalization, suppression, k-anonymity, l-diversity, t-closeness, noise addition, and differential privacy, accurately stating each method's **limitations**.
6. Assess temporal, spatial, behavioral, log, free-text, image, embedding, and ML model data—not just tables with an email column.
7. Design output data contracts per **purpose, recipients, statistical groupings, frequency, retention, and joinability**, avoiding public releases merely because names were dropped.
8. Write illustrative PostgreSQL SQL and Java 17/Spring Boot code for contribution-bounded aggregation, small-group checks, release gates, and source handling, knowing which code **does not automatically guarantee anonymity**.
9. Handle copies, join keys, backups, search, CDC, warehouses, vendors, and subject rights; distinguish creating an anonymized output from **deleting source data**.
10. Build tests, evidence, RACI, risk registers, and re-review triggers when new auxiliary data, algorithms, recipients, or purposes emerge.

## 1. Opening Scenario: “Dropping Email Makes It Anonymous”

An e-learning platform stores:

```text
learner_id, email, course_id, start_time,
completed_at, quiz_score, city, device_id
```

The analytics team wants to keep data for years to study which courses have high completion rates. Once learners close accounts and raw data hits disposition, the team proposes dropping the `email` column, moving the table to the data warehouse, and keeping it indefinitely.

The exported table looks like:

```text
learner_id          course_id   completed_at         city     score
b7c9...             C-004       2026-08-17 07:31     Town-X   97
d3a2...             C-812       2026-08-19 02:19     Town-Y   62
```

In reality, `learner_id` can still link back to accounts, `completed_at` can cross-reference public events, and rare courses plus locations can single out an individual. If a class has only one learner, the entire table without emails still reveals that person's score.

**Removing a direct identifier column does not automatically create anonymous data.** It may be only **pseudonymization or reduced identification**, still requiring personal data protections.

### 1.1. A Potentially Sounder Alternative Design

If the goal is “count weekly completions per course,” consider:

1. Count distinct learners at the source without exporting individual profiles.
2. Strip email, persistent IDs, individual scores, and exact timestamps from the **output**.
3. Assess small groups, overlapping queries, and individual inference risks.
4. Restrict recipients, queries, permissions, and release frequency.
5. Assess in which contexts the output remains identifiable.
6. Only if genuinely qualified as non-identifying under law and assessment, govern output for statistical purposes.
7. **Handle source data under separate retention and rights workflows**; producing an aggregate output never proves source deletion.

In some scenarios, risk remains high enough that you must **withhold publication** or delete detailed outcomes rather than labeling them “anonymous.”

## 2. Distinguishing Six Frequently Confused Concepts

| Practice | What Happens? | Could It Still Be Personal Data? | What Must Not Be Concluded |
| --- | --- | --- | --- |
| **Deletion** | Removes data from processing locations per scope; copies follow lifecycle | May remain in backups, downstream, or evidence | One SQL `DELETE` wipes all bytes instantly |
| **True anonymization** | Transforms data so individuals are no longer identifiable by reasonable means in legal context | If genuinely meeting applicable thresholds, output may exit personal-data scope | Self-labeling `anonymous=true` suffices |
| **Pseudonymization** | Replaces direct IDs with codes, mappings, or similar techniques | Usually remains linkable or identifiable | UUIDs/hashes are anonymous |
| **Masking/redaction** | Masks partial characters, fields, or regions | Often identifiable from remaining fields | `a***@domain` hides everyone |
| **Encryption** | Converts data into ciphertext via keys | Remains personal data while decryptable or linkable | TLS/TDE equals deleted/anonymous |
| **Aggregation** | Rolls records into counts/averages/stats | Small groups, repeated queries, or auxiliary data expose people | `GROUP BY` guarantees anonymity |

**Anonymity is a property of the output in an identification context, not the name of an algorithm.**

### 2.1. Anonymization and Pseudonymization Differ on Reversibility

If the organization retains a table:

```text
learner_id ↔ pseudo_id
```

then `pseudo_id` is merely an alias. Even if the mapping table is deleted, if behavior, locations, timestamps, or external datasets still link records, losing the mapping **does not automatically prove** the output is anonymous.

Assessment must consider **means reasonably likely to be used** by relevant parties—not merely whether current developers remember a secret.

### 2.2. Hashing Emails Is Insufficient for Anonymization

```text
email: learner@example.test
SHA-256(email): a long deterministic string
```

When inputs come from a guessable or testable set of emails, an attacker holding a reference list can re-hash and match. Deterministic hashes also link every event carrying the same digest.

Even protected salted/keyed hashes do not erase links created by other fields or metadata. It may serve as a **link-reduction** safeguard in a specific threat model, never universal proof of anonymity.

### 2.3. Understanding “Irreversibility” Properly

A mathematically one-way transform **does not guarantee** eliminating individual inference.

Example: A `rare_disease=true` value on a one-person group still exposes that individual to anyone knowing group membership, even after stripping names and IDs.

**Inability to invert a formula** differs from **inability to identify an individual by reasonable means**.

## 3. Legal and Governance Boundaries: When May Anonymization Substitute for Deletion?

No universal rule says **every deletion request** can be satisfied by anonymization. Organizations must examine:

- **Why keep the output:** statistics, service quality, research, proving obligations, operations, or a new purpose?
- **Under what condition is source personal data still held/used?** Creating outputs does not legitimize keeping raw source data past retention.
- **Applicable law and anonymity definitions:** reasonably likely means, linkability, assurance levels, and output requirements.
- **Subject rights:** do erasure, consent withdrawal, restriction, objection, or other rights apply? Evaluate impacts at every stage.
- **Retention exceptions:** is there a scoped recordkeeping duty? Would anonymizing destroy required evidence?
- **Sensitive / children's data:** impacts may be severe, requiring deeper review.
- **Output recipients and uses:** internal vs. public, and what external sources can be joined?
- **Provability:** do tests, threat models, residual-risk analyses, and proper approvals exist?

### 3.1. A Safe Rule of Thumb

> Until an output is proven non-identifying in its applicable context, **continue treating it as personal data** with full controls over purpose, access, retention, sharing, and rights.

**Never treat `anonymized_at` as a license for indefinite use** while persistent codes, tiny groups, or linkability remain.

### 3.2. GDPR and Vietnam's Legal Framework

Under GDPR, Recital 26 is commonly referenced when evaluating whether data has been anonymized such that individuals are no longer identifiable, accounting for means reasonably likely to be used. Pseudonymized data does not automatically leave regulatory scope.

In Vietnam and other jurisdictions, **definitions of personal data, rights, deletion/destruction or anonymization, and related conditions** must be verified against laws currently active for the activity. **Never mechanically convert a GDPR criterion into a legal ruling in Vietnam**, nor claim a technical method waives obligations under another statute.

Always check **laws in force at processing time, subject categories, purposes, data, and party duties**. This lesson sets no universal rule such as “delete in N days” or “k≥N always equals anonymous.”

### 3.3. Three Options When Personal Purposes End

| Option | When to Consider | What Must Be Proven |
| --- | --- | --- |
| **Delete source data and in-scope copies** | No remaining need, retention duty, or erasure right applies | End-to-end disposition plan and evidence |
| **Anonymize output then handle/delete source per policy** | Valid statistical purpose exists and output meets non-identification criteria | Re-identification assessment, pipeline, source and downstream deletion |
| **Retain restricted personal data within exact scope** | Verified active duty, right, or purpose remains | Basis, scope, access, retention, reviews; zero out-of-scope use |

Combinations work—for instance, keeping mandatory receipts in a restricted store, deleting expired marketing data, and publishing vetted aggregate reports. **No single `DELETE_OR_ANONYMIZE_ALL` button fits every dataset.**

## 4. Identifiability Is a Spectrum: Consider Auxiliary Data and Linkers

A nameless record can still:

- Distinguish one person from all others (**singling out**).
- Connect multiple activities of the same person (**linkability**).
- Deduce an undisclosed attribute (**inference**).
- Join against public class, event, occupation, or schedule data.
- Match against datasets held by vendors/partners or staff.
- Identify via rare patterns, especially temporal/location traces.
- Be “probed” across multiple queries to isolate an individual value.

### 4.1. Small-Group and External-Data Example

A report states:

```text
Course A, Week 42, completed_count = 1,
average_score = 98
```

If a public event page notes “only learner Minh enrolled in Course A in Week 42,” anyone knowing that deduces Minh's score. The report has no names **yet becomes identifiable via external sources**.

### 4.2. Three Attacks to Test

| Attack | Question | Example |
| --- | --- | --- |
| **Singling out** | Can one individual be isolated from the dataset? | An age–region–course combination appears only once |
| **Linkability** | Can two appearances or two datasets be joined? | Persistent UUID joins learning, location, and transactions |
| **Inference** | Can private information about a person be deduced? | Everyone in a small cohort shares the same health outcome |

Evaluate both **record-level re-identification** and **group-level inference harms**, depending on legal frameworks and protection needs.

### 4.3. Who Might Attempt Re-Identification?

Threat models may include:

- Ordinary users knowing class/event details.
- Report recipients holding their own databases.
- Data analysts querying overlapping dashboards.
- Staff with privileges to join internal tables.
- Vendors/subprocessors retaining mappings or logs.
- Attackers holding public data or leaked breach datasets.
- Callers querying API outputs repeatedly.

You need not assume an omniscient adversary knowing every secret, yet **never assume attackers lack auxiliary data**. Document assumptions and revisit them over time.

## 5. Two Risk Axes: Identifiability and Individual Impact

```mermaid
flowchart TD
    SOURCE[Original dataset with personal data] --> PURPOSE[Purpose & retention/rights/legal review]
    PURPOSE --> ALTERNATIVE{Need to keep output?}
    ALTERNATIVE -->|No| DELETE[Delete / restrict per policy]
    ALTERNATIVE -->|Yes| MIN[Minimize fields and granularity]
    MIN --> TRANSFORM[Transform: aggregate, suppress, noise...]
    TRANSFORM --> ATTACK[Re-identification & disclosure testing]
    ATTACK --> SAFE{Sufficient context-fit evidence?}
    SAFE -->|No| REDESIGN[Redesign / coarsen / do not release]
    REDESIGN --> MIN
    SAFE -->|Yes per review| APPROVE[Approve use case + audience + version]
    APPROVE --> OUTPUT[Controlled output store]
    OUTPUT --> RECHECK[Re-review before new sharing or aux-data shifts]
    SOURCE --> SCOPE[Source DSAR / retention disposition]
    SCOPE --> REPLICAS[Downstream, caches, backups, vendors]
    REPLICAS --> EVIDENCE[Evidence and exceptions]
    OUTPUT --> EVIDENCE
```

The workflow runs **two parallel tracks**:

1. Evaluating and producing low-identifiability outputs.
2. Disposing of source data and copies per retention, rights, and duties.

Never wire `APPROVE OUTPUT` straight to `SOURCE DELETION COMPLETED` as if they were one task.

### 5.1. Low-Risk Internal Outputs May Be Unsafe Publicly

Internal releases to a small permissioned team limit recipients and linkage opportunities. Posting the same output on the public Internet widens access to auxiliary datasets and redistribution.

Never assume “anonymous for one audience means anonymous for every audience.” **Purpose, recipient, and environment** are integral to any conclusion.

## 6. Structure of an Auditable Anonymization Assessment

A record should answer:

1. **Dataset/source:** table names, fields, schema version, storage locations, data lineage.
2. **Subject groups:** learners, children, employees, guardians, and third-party data.
3. **Source and output purposes:** which activity is ending vs. remaining statistical need.
4. **Legal conditions and rights:** legal basis, notices, retention, DSARs, exceptions, processing roles.
5. **Proposed transformation:** removal, aggregation, rounding, suppression, noise, key separation.
6. **Recipients/audience:** internal, customer groups, public, vendors, APIs, file downloads.
7. **Auxiliary data:** sources recipients could join, public info, prior releases.
8. **Attack scenarios:** singling out, linkage, inference, differencing, membership.
9. **Evaluation protocol:** environment, independent testers, criteria, outcomes, and limits.
10. **Utility:** granularity required for purpose; impact of suppression/noise.
11. **Residual risk:** remaining risk and response plan if conditions shift.
12. **Source disposition:** deletion, restriction, legal holds, and copies—separate from output.
13. **Owner/approval/version:** accountable party, review date, expiry conditions.
14. **Monitoring/change triggers:** new outputs, public exposure, auxiliary data, algorithms, vendors, laws.
15. **Evidence:** test results, queries, code commits, policy versions, protected audits.

A record stating merely `method=remove_email`, `status=APPROVED` is **insufficient** to assess identifiability.

## 7. Technique 1: Removing Direct Identifiers and Reducing Granularity

Helpful initial steps:

- Drop names, emails, phone numbers, ID numbers, exact addresses, tokens.
- Drop persistent IDs or mappings when unneeded; do not mint pseudo-IDs merely for join convenience.
- Round or bucket timestamps (seconds → weeks/months) where purpose allows.
- Coarsen locations (GPS → broad region) if genuinely sufficient and safe.
- Group ages into bands instead of keeping birthdates.
- Drop rare events or easily identifiable combinations.
- Select only columns genuinely necessary for the report.
- Bound timeframes and statistical scopes instead of keeping personal histories.

All of these are **risk-reduction candidates**; post-transform outputs still require evaluation.

### 7.1. Insufficient Example: Dropping Email While Keeping ID and Timestamp

```sql
-- Not anonymization yet:
SELECT learner_id, course_id, completed_at, quiz_score
FROM learning_completion;
```

`learner_id` remains a linkage key, and exact `completed_at` can enable identification. Naming a variable `export_anonymous_progress` changes nothing.

### 7.2. Potentially Risk-Reducing Example: Weekly Statistics

```sql
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS week_bucket,
       COUNT(DISTINCT learner_id) AS completed_learners
FROM learning_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

This output is **not yet proven anonymous**, because cohorts of size 1, rare courses, or overlapping comparisons may exist. It is a starting point for review, not a legal conclusion.

### 7.3. Omit Persistent IDs from Outputs When Unneeded

A weekly course completion dashboard does not need `learner_id`, `email_hash`, or `device_fingerprint`. Leaving them in expands linkage risk and defeats anonymization.

## 8. Technique 2: Suppression and Group Thresholds

**Suppression** withholds high-risk cells or groups, such as cohorts containing too few people.

Example of an **illustrative** internal policy withholding cohorts under 10 contributors:

```sql
WITH one_contribution_per_learner AS (
    SELECT DISTINCT
           course_id,
           DATE_TRUNC('week', completed_at) AS week_bucket,
           learner_id
    FROM learning_completion
    WHERE completed_at IS NOT NULL
),
grouped AS (
    SELECT course_id,
           week_bucket,
           COUNT(*) AS contributor_count
    FROM one_contribution_per_learner
    GROUP BY course_id, week_bucket
)
SELECT course_id, week_bucket, contributor_count
FROM grouped
WHERE contributor_count >= 10;
```

**10 is neither a statutory threshold nor an anonymity guarantee.** Even in a group of 10, someone knowing 9 participants or holding auxiliary data can infer the 10th; suppressed cells can also be deduced via subtraction across totals.

### 8.1. Primary and Complementary Suppression

Suppose a report states:

```text
Total people: 100
Group A: 95
Group B: suppressed (< 10)
```

Readers deduce **B = 5** by subtraction. Suppressing cell B alone fails; **complementary suppression** or alternative reporting is needed.

### 8.2. Threshold by Contributor, Not Just Events

If one user generates 100 events and another generates 1, `COUNT(*)=101` does not mean 101 independent people. Small-group protection must count **distinct contributing subjects**, bounding multi-row contributions and statistical exposure.

### 8.3. Do Not Release Overlapping Breakdowns That Undo Suppression

A dashboard may suppress small age cells yet allow filtering by region, course, date, gender, and device. Combining filters can isolate a single individual.

Control the **entire query surface**, not just one tested `SELECT`.

## 9. Technique 3: k-Anonymity and Its Limits

Intuitively, **k-anonymity** requires every combination of selected **quasi-identifiers** to appear in at least `k` records of a released dataset.

Example quasi-identifiers:

```text
age_band + city_region + enrollment_month + course_type
```

To meet an illustrative `k=5`, systems group ages, widen regions, and merge rare months. However:

1. Chosen quasi-identifiers may **miss** other linkable variables.
2. Records in a group may share **identical** sensitive values.
3. Attackers may hold auxiliary data shrinking the candidate set.
4. Multiple releases can be intersected to re-identify individuals.
5. Counting rows for `k=5` when one person has multiple rows misrepresents protection.
6. High-dimensional behavioral, location, and temporal data rarely achieves `k`-anonymity while staying useful.
7. Satisfying a `k` metric does not automatically mean **meeting legal definitions of anonymity**.

### 9.1. Homogeneity Attack

Ten records share identical quasi-identifiers, yet **all 10 carry the same sensitive value**. Anyone knowing a person sits in that group deduces their sensitive value without pinning down a specific row.

### 9.2. Background-Knowledge Attack

An outsider knows a learner takes a rare course and lives in a small town. Those two facts narrow down the record even after age banding.

### 9.3. Related Tools

- **l-diversity:** requires groups to contain diverse sensitive values; still vulnerable to skewed distributions or semantically similar values.
- **t-closeness:** bounds the distribution gap of sensitive attributes between a group and the overall population; does not automatically address multi-release attacks, auxiliary data, purposes, or law.
- **Generalization:** reduces precision.
- **Suppression:** drops risky rows/cells/combinations.
- **Microaggregation:** clusters records and publishes group summaries; requires utility and risk evaluation.

Never pick a technique solely because “a library exists.” Each addresses specific threat models and requires **testing on the concrete dataset, purpose, and audience**.

## 10. Technique 4: Differential Privacy and Using It Properly

**Differential privacy (DP)** is a mathematical framework bounding how output distributions shift when one individual's data is added or removed under a defined neighboring relation. It is typically applied to **controlled statistics or release mechanisms**, never automatically turning arbitrary raw tables anonymous.

Required specifications:

- **Unit of privacy:** one event, one record, or **one person**?
- **Neighboring datasets:** adding/removing an entire person's contributions or just one row?
- **Sensitivity:** how much can one person shift the statistic?
- **Contribution bounding:** how many times can one person contribute?
- **Mechanism:** Laplace, Gaussian, or suitably analyzed mechanism.
- **Privacy parameters:** `ε` (epsilon), `δ` (delta) where applicable, and mechanism semantics.
- **Composition / privacy budget:** how multiple queries/releases consume privacy guarantees?
- **Trusted computation boundary:** who sees raw data prior to noise addition?
- **Disclosure channel:** only DP outputs, or do debug logs and raw exports leak?
- **Utility/privacy trade-off:** do results stay useful, and is error understood and disclosed?

### 10.1. DP Outputs Do Not Delete Source Data

Even with a sound DP count endpoint, servers may keep full source tables, backups, event logs, and training data. Maintain **separate retention policies and deletion/rights workflows for sources**.

### 10.2. “Adding Random Noise” Is Not DP

Computing:

```text
released_count = raw_count + randomNoise()
```

does not establish DP guarantees. You need **analyzed mechanisms**, sensitivity, contribution bounds, randomness quality, parameters, query budgets, and verified implementations.

### 10.3. Differential Privacy Does Not Mean Zero Risk

DP bounds per-individual disclosure under a modeled definition, yet does not:

- Delete records in source systems.
- Exempt an activity from legal duties via an epsilon number alone.
- Prevent statistical inference about groups.
- Address vendors reusing raw records for new purposes.
- Stop debug APIs or other endpoints from returning raw rows.
- Guarantee statistical utility if noise is poorly calibrated.

**No universal “industry-standard `ε`” fits every case.** Statistical/privacy specialists must review parameters given population size, release count, sensitivity, and potential harm.

## 11. Synthetic Data and ML Models: Never Anonymous by Default

**Synthetic data** is generated by modeling/sampling distributions. Helpful for software testing or analysis, yet never self-provingly anonymous:

- Generative models may **memorize** rare records.
- Outputs may reproduce exact text strings, images, or traits.
- Membership inference can determine whether someone was in the training set.
- Model inversion or extraction can leak training details.
- Metadata, prompt logs, labels, and embeddings can link identities.
- Training a synthetic generator on source personal data remains processing requiring purpose, legal basis, and retention.
- Models, checkpoints, datasets, and backups carry separate lifecycles.

### 11.1. Three Layers to Assess with AI

| Layer | Questions | Risks |
| --- | --- | --- |
| **Training/input data** | Is personal data used for training? | Purpose, consent where needed, retention, vendors |
| **Model artifact** | Does the model memorize or leak individuals? | Extraction, membership, inversion |
| **Output/synthetic data** | Can recipients deduce real people or join records? | Re-identification, excessive detail, secondary reuse |

Never claim “deleting training data clears all info from the model” or “machine unlearning wiped every trace.” Proving removal of model influence depends on architecture and task; it demands specialized research, verification, and governance.

## 12. Unstructured Data: Logs, Images, Audio, Text, Vectors

Running `DROP COLUMN email` misses:

- Emails inside `support_note`.
- Names/addresses inside screenshots or PDFs.
- Location coordinates inside image metadata (EXIF).
- Voices and spoken details in recordings.
- Tokens and IP addresses in logs.
- Private details inside AI prompts/responses.
- Identifying signals inside embeddings or vector databases.
- Free text containing rare details even after replacing names.

### 12.1. Redaction Requires Semantic Review

An NER tool may catch names and phone numbers while missing:

> “I was the only student attending Course X on the night of August 12 at Campus Y.”

Even nameless, rare combinations enable identification.

Test redaction against domain, language, document type, dataset, and threat model—not just regex unit tests.

### 12.2. Images, Audio, and Video

Blurring faces or distorting voices reduces identifiability, yet:

- Clothing, backgrounds, events, and companions may still identify people.
- Metadata or original versions may sit in object storage.
- Thumbnails, CDNs, caches, and backups hold copies.
- Face-recognition embeddings or speaker fingerprints may remain stored.
- Externally shared exports are hard to recall.

In many cases, **not retaining or not publishing media** is safer than attempting anonymization.

## 13. Time and Location: High-Dimensional Data Links Easily

Mobility traces, clickstreams, or study timestamps carry high uniqueness. Even after replacing names with `anon_user_001`, patterns may be unique.

### 13.1. Example

```text
pseudo_id, lesson_id, event_time, geohash
A1, lesson-7, 2026-09-09T01:02:04Z, ...
A1, lesson-9, 2026-09-09T01:07:11Z, ...
```

Public class schedules or workplace attendance can link directly to exact timestamps. Coarsening timestamps to days/weeks and locations to large regions **may** cut risk, yet rare cohorts, release counts, and linkage still need testing.

### 13.2. Never Keep Persistent IDs Merely to Join Years of Events

If the goal is weekly completions, omit persistent `pseudo_id` from exports intended solely for easy future joins. Long-term joinability is a primary **privacy risk**.

### 13.3. Granularity vs. Utility

Over-coarsening can destroy report utility. State **purpose**, statistical quality criteria, and risk bounds rather than forcing every dataset through a hard threshold unchecked.

## 14. When Might Choosing Anonymization Be Appropriate?

| Scenario | Option to Consider | Necessary Conditions |
| --- | --- | --- |
| Course completion totals after detailed records expire | Assessed aggregates; delete source per policy | No inference of individuals from small groups/overlapping reports |
| Long-term product trend statistics | Coarsened/assessed series | No linking IDs/patterns; query surface controlled |
| Infrastructure capacity analytics | Non-user metrics or assessed stats | No unnecessary IPs, device IDs, or raw logs |
| Test datasets | Synthetic or checked fake data | Zero copied/memorized real cases |
| Research publications | Safe outputs per deep assessment | Ethics, law, disclosure testing, audience limits |
| Cohort learning efficacy evaluation | Aggregated stats with suppression/noise | Never reveal individual scores in small groups |
| Receipts under mandatory retention | Restricted retention of needed subset; not replacing deletion | Do not destroy mandatory evidence or repurpose |
| Erasure request for all personal data, no retention basis | Delete/handle per verified rights/exceptions | Never keep pseudonymized profiles labeled anonymous |
| Health, children's, or rare behavioral data | Often withhold detailed outputs | Especially strict harm and identifiability review |
| AI training datasets | Separate data/model assessment and plan | Never treat embeddings or weights as anonymized |

**A valid assessment outcome can be “cannot anonymize safely enough for the intended purpose; delete or do not release.”** That is sound governance, not engineering failure.

## 15. Full Case Study: Course Completion Reports After Detailed Data Expires

**Context:** A platform wants ongoing **weekly course completion trends** to improve content. Source systems hold emails, learner IDs, coursework, scores, events, and timestamps. Individual profile retention is purpose-governed; reporting teams wish to keep aggregate trends longer where permitted.

### 15.1. Decomposing Questions

| Question | Analysis Required |
| --- | --- |
| Output purpose? | Count weekly completions per course, not rank individuals |
| Need emails? | No, if solely counting without contacting learners |
| Need learner IDs? | May be needed **temporarily inside protected compute** for distinct counts; omitted from output |
| Need scores and exact timestamps? | No, if only weekly completion counts are needed |
| What about small groups? | Withhold until risk is mitigated |
| Source data expired? | Do not keep source late just to compute aggregates; handle per policy/rights |
| Recipients? | Internal BI or external; each audience alters threat models |
| Public release? | Only after reviewing the exact **artifact** and cross-checkability |
| Evidence? | Query/schema versions, tests, risk review, release approval, source disposition |
| Multiple releases? | Assess subtraction and cumulative exposure |

### 15.2. Proposed Dataflow

```mermaid
flowchart TD
    SOURCE[(Learning completion source / PII)] --> GATE[Purpose, retention, rights gate]
    GATE -->|Ineligible for processing| HOLD[Do not generate new report]
    GATE -->|Eligible| QUERY[Scoped aggregate in secure boundary]
    QUERY --> BOUND[Count distinct contributors; omit IDs]
    BOUND --> SMALL[Small-group / differencing review]
    SMALL -->|Unresolved risk| NO[Do not publish / redesign]
    SMALL -->|Sufficient evidence| ARTIFACT[Immutable aggregate artifact]
    ARTIFACT --> REVIEW[Privacy risk review / digest-bound approval]
    REVIEW -->|Insufficient| NO
    REVIEW -->|Scoped approval| RELEASE[Approved recipient / report]
    SOURCE --> RETENTION[Retention & deletion workflow]
    RETENTION --> COPY[Replicas / caches / warehouse / backups]
    COPY --> VERIFY[Disposition evidence]
    RELEASE --> RECHECK[Monitor disclosure and re-identification]
    RECHECK --> REVIEW
```

**Subtle point:** The pipeline still processes personal data during computation; that stage requires an active lawful purpose/basis. Producing non-identifying outputs grants zero right to process source data indefinitely.

### 15.3. PostgreSQL: Hypothetical Input Table

```sql
CREATE TABLE learning_completion (
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    course_id UUID NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL,
    attempt_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, attempt_id)
);

CREATE INDEX learning_completion_weekly_idx
ON learning_completion (tenant_id, course_id, completed_at);
```

This schema is simplified; production requires **object/tenant authorization, retention metadata, constraints, and access controls**. `learner_id` remains identifying and must never leak into output artifacts.

### 15.4. SQL: Bounding One Contribution per Person per Group

Example report scoped to an authenticated tenant and approved time window:

```sql
WITH one_row_per_person_per_group AS (
    SELECT DISTINCT
        tenant_id,
        course_id,
        DATE_TRUNC('week', completed_at) AS week_bucket,
        learner_id
    FROM learning_completion
    WHERE tenant_id = :trusted_tenant
      AND completed_at >= :authorized_window_start
      AND completed_at <  :authorized_window_end
),
weekly_counts AS (
    SELECT
        tenant_id,
        course_id,
        week_bucket,
        COUNT(*) AS distinct_learners
    FROM one_row_per_person_per_group
    GROUP BY tenant_id, course_id, week_bucket
)
SELECT course_id, week_bucket, distinct_learners
FROM weekly_counts
WHERE distinct_learners >= :illustrative_threshold;
```

Explanation:

- `DISTINCT` in the first CTE limits one learner to **one contribution per course/week pair**, without assuming a person only appears in one group overall. Protecting **one person across multiple groups** additionally requires bounding total groups and releases.
- `:trusted_tenant`, window bounds, and threshold come from server-side policy sources—never client-supplied to prevent probing groups.
- `COUNT(*)` in step two counts **distinct people per group** because the CTE deduplicated.
- SQL omits `learner_id` from output, yet inputs/CTEs still process personal data.
- `>= :illustrative_threshold` is **simple suppression**, leaving complementary disclosure, differencing, and broader re-identification unaddressed.
- Outputs still expose `course_id` and `week_bucket`, which can reveal low-enrollment class status given auxiliary knowledge.
- Broader aggregation, complementary suppression, or other evaluated controls may be needed.

### 15.5. Data-Minimized Output Artifact

```json
{
  "artifactReference": "weekly-course-report-v12",
  "courseReference": "course-category-ref",
  "weekBucket": "2026-W47",
  "distinctLearners": 148,
  "aggregationPolicyVersion": "weekly-v3"
}
```

This JSON is an **illustrative structure**, not a claim of full anonymity. If `courseReference` maps publicly to a one-person cohort or recipients hold auxiliary data, risk persists. Govern `artifactReference` and `aggregationPolicyVersion` without embedding learner identifiers.

### 15.6. Crucial: Source Deletion Cannot Become an Afterthought

When law or rights require disposing of source records, completing an aggregate report **does not replace**:

- Deleting/restricting raw `learning_completion` records within valid scope.
- Cleaning caches, search, history, CDC, ETL, and warehouses.
- Following up with providers/subprocessors holding copies if any.
- Enforcing backup lifecycles and preventing restores from reactivating deleted data.
- Keeping minimal disposition evidence.
- Separating subsets retained under verified duties.

**An artifact may stay for another purpose only if it genuinely attains evaluated legal/technical status and its creation/use is permitted.**

## 16. Cross-Referencing Multiple Releases: Differencing Attacks

A weekly total report may appear harmless. Yet if a system outputs:

```text
Report 1: 20 learners completed before Day 10
Report 2: 21 learners completed before Day 11
```

and it is publicly known that only one learner took the exam on Day 11, readers deduce that person's completion status.

### 16.1. Common Differencing Vectors

- `count(all)` minus `count(group)`.
- Before-and-after reports when one person joins/withdraws.
- Filtering `course`, `city`, and `time` down to a cohort of one.
- Dashboards and CSVs exposing slightly different groupings.
- APIs permitting arbitrary minute-level `from`/`to` windows.
- Multiple reports sharing totals while slicing details differently.
- Combining aggregates with third-party stats.

### 16.2. Necessary Controls

1. Map all **publication surfaces**: APIs, dashboards, PDFs, CSVs, partner exports.
2. Maintain a catalog of releases and audiences rather than reviewing files in isolation.
3. Restrict filter/dimension combinations and time granularity by purpose.
4. Restrict overlapping queries, consider query budgets, and design safe stats.
5. Avoid publishing totals alongside breakdowns that expose suppressed cells.
6. Assess **before/after** releases when underlying data changes.
7. Never rely on rate limiting alone: viewers can save and combine outputs over time.
8. For DP, track composition budgets and contributor definitions.
9. Test re-identification attacks using external data and prior published reports.
10. When risk cannot be sufficiently mitigated, **do not release** at that granularity.

### 16.3. “Internal-Only” Still Requires Access Control

Internal analysis suits small authorized teams, yet admins or analysts can join against other DBs. **Anonymization does not replace RBAC, ABAC, least privilege, audits, retention, or purpose limits**, especially before assessments prove non-identifiability.

## 17. Artifact Approval Criteria: More Than Transformation Methods

Avoid policies like:

```text
if (removedEmail) releaseToEveryone();
```

Artifacts require metadata:

| Metadata Group | Example |
| --- | --- |
| `source_dataset_version` | Source dataset and schema version |
| `processing_purpose` | Reason for generating aggregate |
| `transformation_version` | Query/code + parameters |
| `output_artifact_digest` | Integrity digest of reviewed content |
| `risk_review_ref` | Threat model and test results |
| `legal_review_ref` | Assessment under applicable law |
| `approved_audience` | Permitted recipient group or public if vetted |
| `allowed_operation` | View, download, API share, publish |
| `approved_content_type` | Exact reviewed artifact format |
| `release_window` | Validity period and re-review deadline |
| `reidentification_assumptions` | Assumed external sources, tech, recipients |
| `source_disposition_ref` | Separate source disposition workflow |
| `approval_owner` | Authorized decision-maker |
| `change_triggers` | Schema, audience, dimensions, aux data, policy, law |

### 17.1. Digest-Bound Approval Is a Control Layer, Not Proof of Anonymity

Hashing a reviewed artifact blocks **different content** from reusing old approvals. However:

- Digests only prove **bytes remained unchanged** per hash function.
- They do not prove data lost identifiability.
- If recipients or auxiliary data shift, **the exact same artifact** can become riskier.
- Rerunning for a different time window changes impact.
- Requires trusted policy stores, authority, versioning, expiry, and revocation.

**Artifact approvals bind to use cases and audiences, not bytes alone.**

## 18. Intermediate Data: Often the Highest-Risk Stage

Before producing final aggregates, pipelines handle:

- Raw records with IDs/emails.
- Joined intermediates holding newly inferred attributes.
- Temp files like `/tmp/report.csv`.
- Staging tables for `GROUP BY`.
- In-memory caches or notebooks.
- Logs printing SQL parameters.
- Container snapshots and crash dumps.
- Traces and error reports.
- ETL checkpoints.
- Files sent to vendors to “evaluate anonymization.”

These intermediate copies frequently leak even when final outputs lack names.

### 18.1. Principles for Temporary Processing

- Run transforms inside governed identity, network, and permission boundaries.
- Avoid full exports to workstations or vendors when in-place computation works.
- Load only columns/records required by the algorithm.
- Minimize lifespan of staging tables and temp files.
- Apply proper encryption and key management to temporary storage.
- Never log row-level payloads or key mappings.
- Separate pipeline service accounts from approval accounts.
- Ensure failures/rollbacks leave zero unowned temp files.
- Govern backups/snapshots of staging under separate lifecycles.
- Test lineage permissions across CDC, warehouse, and analytics.
- Verify **source data is never held past retention** simply due to failed pipelines.

### 18.2. Mapping Tables and Salts/Secrets

When using tokenization/pseudonymization mid-pipeline, mapping tables or secrets are **critical re-identification assets**.

Verify:

- Is a mapping genuinely needed?
- Who can create/read/alter mappings?
- Are dedicated TTLs/retentions and valid purposes enforced?
- Could backups backfill data after mappings are deleted?
- Are secret protections, rotation, audits, and access controls sufficient?
- Once mappings are gone, do other linkage paths remain?

**Deleting a mapping table does not certify all datasets are anonymous.**

## 19. Deleting Sources and Copies: Parallel Workflow to Anonymization

Example flow:

```text
1. Source Data Retention Reviewer flags expired data.
2. If valid statistical output is needed, produce/review output within permitted window.
3. Freeze reviewed artifact; forbid post-approval content edits.
4. Record separate source-disposition decisions per dataset and rights.
5. Delete/restrict raw data in operational DB per policy.
6. Propagate to caches, search, warehouses, SDK/event copies, vendors.
7. Manage backups/snapshots and restore reconciliation.
8. Track statuses and evidence; never mark completed on enqueue.
9. Re-review outputs when recipients, external data, or purposes shift.
```

### 19.1. Never Reorder for “One-Pass Convenience”

When source data hits deletion due dates, never stall erasure indefinitely awaiting unfinished analytics. Conversely, if records must stay under retention duties, never wipe them carelessly just to keep clean aggregates.

Schedules, deadlines, and exceptions require **pre-approval**, never ad-hoc operator choices at runtime.

### 19.2. Outbox for Downstream Cleanup

```mermaid
sequenceDiagram
    participant P as Retention/Privacy Workflow
    participant DB as Source Database
    participant OB as Transactional Outbox
    participant DW as Warehouse / Search
    participant V as Recipient / Vendor
    participant A as Disposition Audit
    P->>DB: Check purpose, expiry, rights, holds
    DB->>DB: Delete or restrict per scope
    DB->>OB: Write cleanup event in same transaction
    OB-->>A: Record logical deletion committed
    OB->>DW: Propagate remove/restrict (idempotent)
    DW-->>A: Success/failure/evidence
    OB->>V: Request scoped copy handling
    V-->>A: ACK / action evidence / exception
    A->>P: Verified / partial / pending
```

Outbox reduces the gap where source commits yet downstream misses commands; it **does not make vendor deletion atomic** with DB transactions. Retries, idempotency, ordering, DLQs, versioned tombstones, and verification states remain required.

### 19.3. Backups and Restores

Old backups hold full pre-transform source records. On restore:

1. Isolate outbound flows during reconciliation where needed.
2. Reapply latest deletion, restriction, choice withdrawal, and policy versions.
3. Verify whether raw source may still stay or needs re-disposition.
4. Confirm published artifacts match reviewed versions without regenerating finer details.
5. Block ETL/AI jobs from retraining on expired data.
6. Reconcile caches, search, warehouses, and recipients.
7. Reopen services only after critical-scope verification.

**Generating an anonymized report never deletes data from WALs, snapshots, or physical copies**, and restores can resurrect logically deleted branches.

## 20. Illustrative YAML: An Unapproved Anonymization Proposal

```yaml
anonymization_activity_id: weekly-learning-completion-v1
status: DRAFT
source:
  data_owner: learning-data-owner
  system: operational-learning-db
  dataset: learning_completion
  source_schema_version: pending
  personal_data_categories:
    - learner_identifier
    - course_completion_timestamps
  source_purpose: deliver_and_track_learning_progress
  source_retention_policy_ref: PENDING
  source_disposition_workflow_ref: PENDING
output:
  proposed_purpose: aggregate_course_quality_analysis
  recipient_category: approved-internal-reporting
  allowed_operations:
    - VIEW_AGGREGATE
  proposed_fields:
    - course_category
    - week_bucket
    - distinct_learners
  prohibited_fields:
    - email
    - learner_id
    - device_id
    - precise_event_timestamp
  public_release_allowed: false
transformation:
  method: grouped_counts_with_suppression
  contributor_unit: distinct_person
  contribution_bound_review: PENDING
  illustrative_small_group_threshold: 10
  multi_release_differencing_review: PENDING
  quasi_identifier_review: PENDING
  output_schema_version: proposed-v1
risk_assessment:
  singling_out_test_ref: PENDING
  linkage_test_ref: PENDING
  inference_test_ref: PENDING
  auxiliary_data_review_ref: PENDING
  privacy_harm_review_ref: PENDING
  residual_risk_decision_ref: PENDING
  legal_classification_review_ref: PENDING
retention_and_rights:
  input_disposition_is_independent: true
  legal_hold_review_ref: PENDING
  rights_workflow_ref: learner-privacy-rights
  staging_cleanup_ref: PENDING
  backup_restore_test_ref: PENDING
  downstream_cleanup_ref: PENDING
approval:
  state: NOT_APPROVED
  artifact_digest: null
  approving_owner: null
  reviewed_at: null
  valid_until: null
  release_enabled: false
review_triggers:
  - new_output_dimension
  - new_recipient_or_public_release
  - new_auxiliary_data_source
  - new_report_version
  - changed_source_schema_or_purpose
  - change_in_reidentification_methods
  - privacy_incident
  - applicable_law_or_rights_change
```

`PENDING`, `DRAFT`, and `NOT_APPROVED` mark **incomplete eligibility**; engines must never treat them as permits. The threshold `10` and stat types are educational examples with **no default legal force**.

## 21. PostgreSQL: Registry Controlling Artifacts and Evidence

Separate **output proposal/approval tables** from source personal data. Registries should store only governance metadata, never duplicating raw datasets.

```sql
CREATE TABLE anonymization_release (
    release_id TEXT PRIMARY KEY,
    source_dataset_reference TEXT NOT NULL,
    source_schema_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    output_artifact_reference TEXT NOT NULL,
    output_artifact_digest TEXT NOT NULL,
    output_purpose TEXT NOT NULL,
    approved_recipient TEXT NOT NULL,
    approved_operation TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
      approval_state IN (
        'DRAFT', 'UNDER_REVIEW', 'APPROVED',
        'SUSPENDED', 'RETIRED'
      )
    ),
    legal_review_ref TEXT,
    reidentification_review_ref TEXT,
    residual_risk_review_ref TEXT,
    source_disposition_ref TEXT,
    approval_owner TEXT,
    approved_at TIMESTAMPTZ,
    valid_until TIMESTAMPTZ
);

CREATE TABLE anonymization_release_evidence (
    evidence_id UUID PRIMARY KEY,
    release_id TEXT NOT NULL
      REFERENCES anonymization_release(release_id),
    test_kind TEXT NOT NULL,
    artifact_reference TEXT NOT NULL,
    tested_at TIMESTAMPTZ NOT NULL,
    reviewer_reference TEXT,
    outcome TEXT NOT NULL CHECK (
      outcome IN (
        'PASS_WITH_LIMITATIONS', 'FAIL',
        'PENDING', 'NOT_APPLICABLE_REVIEWED'
      )
    )
);

CREATE TABLE anonymization_release_event (
    event_id UUID PRIMARY KEY,
    release_id TEXT NOT NULL,
    policy_version TEXT,
    artifact_digest TEXT NOT NULL,
    recipient_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
      decision_code IN (
        'PERMIT_SCOPED', 'DENY', 'REVIEW_REQUIRED'
      )
    ),
    occurred_at TIMESTAMPTZ NOT NULL
);
```

### 21.1. Schema Limitations

- `approval_state='APPROVED'` alone is insufficient; enforce edit authorization, approval versioning, and integrity.
- Data at `artifact_reference` itself still needs protection, not just the registry.
- `output_artifact_digest` must be computed on defined bytes/canonical forms from trusted storage.
- `source_disposition_ref` is only a reference; **it does not prove source deletion**.
- Multiple audiences or versions may apply; never cram vague recipient strings enabling wildcard access.
- Protect registry references linkable to personal data.
- Never let clients decide public release status.

### 21.2. Detecting APPROVED Artifacts Missing Reviews

```sql
SELECT release_id, output_artifact_reference,
       approved_recipient, approved_operation
FROM anonymization_release
WHERE approval_state = 'APPROVED'
  AND (
    reidentification_review_ref IS NULL
    OR residual_risk_review_ref IS NULL
    OR approved_at IS NULL
    OR approval_owner IS NULL
  );
```

This finds **metadata defects**, not automatic proof of re-identification or illegality. Production systems should govern scoped `NOT_APPLICABLE` justifications where appropriate.

### 21.3. Detecting Expired Approvals

```sql
SELECT release_id, output_artifact_reference, valid_until
FROM anonymization_release
WHERE approval_state = 'APPROVED'
  AND valid_until IS NOT NULL
  AND valid_until <= CURRENT_TIMESTAMP;
```

Ensure egress/publication services **read active current state**, avoiding cached permits or `signedUrl` lifespans outliving approvals.

### 21.4. Detecting Artifacts with Failing Evidence

```sql
SELECT DISTINCT r.release_id, r.approved_recipient
FROM anonymization_release AS r
JOIN anonymization_release_evidence AS e
  ON e.release_id = r.release_id
WHERE r.approval_state = 'APPROVED'
  AND e.outcome IN ('FAIL', 'PENDING');
```

Never treat one raw hit as an absolute verdict: an old superseded test may no longer apply; track **version and applicability** per test rather than flattening history in an untimed query.

## 22. Sample Risk Register for Anonymization Transforms

| Risk ID | Scenario and Harm | Proposed Control | Required Evidence | Residual |
| --- | --- | --- | --- | --- |
| A1 | Single-person course cohort reveals score | Suppression; roll up to broader modules | Linkage & small-group tests | Pending review |
| A2 | Sequential reports allow subtracting new learner | Release catalog, differencing tests, query limits | Multi-release assessment | Pending |
| A3 | Stable UUID joins across data marts | Omit stable IDs from outputs | Schema diff & egress tests | Context-reduced |
| A4 | Recipient holds mappings/aux data to re-identify | Audience limits, recipient-specific analysis | Sharing inventory, tests | Pending |
| A5 | Staging keeps full data post-transform | TTL/cleanup, access, logging controls | Job evidence & staging scans | Pending |
| A6 | Source DB retains expired data | Independent retention job & downstream purge | Deletion evidence & backlog | Pending |
| A7 | Backup restore recreates source PII | Rights/retention replay | Restore drill & tests | Pending |
| A8 | AI data labeled synthetic memorizes records | Extraction/membership tests & input minimization | Independent ML privacy review | Pending |
| A9 | Approved output gains new filters | Versioned artifact approvals, UI/API gates | Negative API tests | Pending |
| A10 | Public release boosts aux-data re-identification | Public-audience review; withhold fine detail | Threat model & disclosure tests | Pending |

Risk registers should capture **subject groups, harms, likelihood/severity if used, evidence sources, owners, versions, and review dates**. Internal risk scores never waive statutory requirements or legal prohibitions.

### 22.1. A Risk Assessment Without “Unknown” Is Suspect

If vendor auxiliary datasets are unknown, never guess `reidentificationRisk=LOW`. Mark unverified areas `UNKNOWN` or `REVIEW_REQUIRED`; withhold publication or restrict audiences while investigating.

### 22.2. Technological Drift Can Increase Risk

Outputs safe under old assumptions become riskier upon:

- New public datasets.
- Reference data acquired/received by partners.
- Improved re-identification algorithms.
- Overlapping new releases.
- New usage purposes.
- Publishing previously internal reports.
- Misconfigurations exposing hidden fields or raw datasets.

Maintain **re-review triggers** rather than treating anonymity rulings as permanent.

## 23. Java 17 / Spring Boot: Gate for Releasing Reviewed Artifacts

Code below **only enforces release gates matching expert-approved decisions**. It does not compute “data anonymous” from fields, is not a standalone compilable project, and never replaces legal, statistical, or threat-model assessments.

### 23.1. Release Request Types

```java
import java.time.Instant;
import java.util.Set;

public enum AnonymizedReleaseDecision {
    PERMIT_SCOPED,
    DENY,
    REVIEW_REQUIRED
}

public record AnonymizedReleaseRequest(
    String releaseId,
    String immutableArtifactDigest,
    String recipientId,
    String purposeId,
    String operation
) {}

public record AnonymizedReleaseResult(
    AnonymizedReleaseDecision decision,
    String reasonCode,
    String approvedPolicyVersion
) {}
```

Never let clients supply `recipientId` or `immutableArtifactDigest` as proof. Server code must resolve these from **trusted principals, artifact stores, and policy registries**.

### 23.2. Policy with Completed Review and Evidence

```java
import java.time.Instant;
import java.util.Set;
import java.util.Optional;

public record ReviewedAnonymizedArtifact(
    String releaseId,
    String artifactDigest,
    String purposeId,
    Set<String> allowedRecipients,
    Set<String> allowedOperations,
    Instant validUntil,
    boolean approvalEffective,
    boolean reidentificationAssessmentVerified,
    String policyVersion
) {}

public interface AnonymizedReleaseCatalog {
    Optional<ReviewedAnonymizedArtifact> findCurrent(
        String releaseId);
}
```

`reidentificationAssessmentVerified` represents a **completed review workflow state**, not a magic boolean proving anonymity. Production systems must track reviewers, scopes, methods, evidence, limitations, and modification authority.

### 23.3. Fail-Closed Guard When Approvals Are Missing or Artifacts Shift

```java
import java.time.Instant;
import org.springframework.stereotype.Service;

@Service
public class AnonymizedReleaseGuard {
    private final AnonymizedReleaseCatalog catalog;

    public AnonymizedReleaseGuard(
            AnonymizedReleaseCatalog catalog) {
        this.catalog = catalog;
    }

    public AnonymizedReleaseResult evaluate(
            AnonymizedReleaseRequest req,
            Instant now) {

        if (req == null || now == null
                || isBlank(req.releaseId())
                || isBlank(req.immutableArtifactDigest())
                || isBlank(req.recipientId())
                || isBlank(req.purposeId())
                || isBlank(req.operation())) {
            return deny("INVALID_REQUEST");
        }

        var policy = catalog.findCurrent(
            req.releaseId()).orElse(null);

        if (policy == null) {
            return new AnonymizedReleaseResult(
                AnonymizedReleaseDecision.REVIEW_REQUIRED,
                "NO_REVIEWED_ARTIFACT", "none");
        }

        if (!policy.approvalEffective()
                || !policy.reidentificationAssessmentVerified()
                || policy.validUntil() == null
                || !now.isBefore(policy.validUntil())) {
            return new AnonymizedReleaseResult(
                AnonymizedReleaseDecision.REVIEW_REQUIRED,
                "ASSESSMENT_OR_APPROVAL_NOT_CURRENT",
                policy.policyVersion());
        }

        if (!req.immutableArtifactDigest().equals(
                policy.artifactDigest())) {
            return deny("ARTIFACT_DIGEST_CHANGED");
        }

        if (!req.purposeId().equals(policy.purposeId())
                || !policy.allowedRecipients().contains(
                    req.recipientId())
                || !policy.allowedOperations().contains(
                    req.operation())) {
            return deny("PURPOSE_RECIPIENT_OPERATION_OUT_OF_SCOPE");
        }

        return new AnonymizedReleaseResult(
            AnonymizedReleaseDecision.PERMIT_SCOPED,
            "REVIEWED_ARTIFACT_SCOPE_MATCHED",
            policy.policyVersion());
    }

    private static boolean isBlank(String s) {
        return s == null || s.isBlank();
    }

    private static AnonymizedReleaseResult deny(
            String reason) {
        return new AnonymizedReleaseResult(
            AnonymizedReleaseDecision.DENY, reason, "none");
    }
}
```

**Production gaps to address:**

1. `findCurrent` must return only **authorized, currently effective** policies, never `DRAFT`.
2. Recompute/verify artifact byte digests at release time; never trust client digests.
3. Bind recipients and operations to trusted identities/roles and endpoints, not request bodies.
4. Anonymity assessments can expire even if bytes stay identical; support revocation/re-review on legal, audience, or aux-data shifts.
5. If a table only pseudonymizes personal data, this gate **never turns it into anonymous data**.
6. Block SDK, BI export, or public URL bypasses around the guard.
7. Handle policy caching, TOCTOU, concurrency, expiring URLs, and outbound audits.
8. Enforce source disposition/retention independently; never couple `PERMIT` with `sourceDeleted=true`.
9. Route subject rights requests through dedicated workflows at each stage.
10. For high-risk datasets, default to non-release until full evidence passes review.

### 23.4. Publisher Sends Only Verified Immutable Artifacts

```java
import org.springframework.stereotype.Service;

public record VerifiedReportArtifact(
    String sha256Digest,
    byte[] content
) {}

public interface ImmutableReportArtifactStore {
    // In practice, recompute hash and verify bytes here.
    VerifiedReportArtifact readAndVerify(
        String releaseId);
}

public interface ApprovedReportRecipient {
    // Adapter selects endpoint from trusted registry.
    void send(
        String recipientId, byte[] artifactContent);
}

public interface AuthenticatedReleaseActor {
    boolean mayPublish(
        String releaseId,
        String recipientId,
        String operation);
}

@Service
public class AnonymizedReportPublisher {
    private final ImmutableReportArtifactStore store;
    private final AnonymizedReleaseGuard guard;
    private final ApprovedReportRecipient outbound;

    public AnonymizedReportPublisher(
            ImmutableReportArtifactStore store,
            AnonymizedReleaseGuard guard,
            ApprovedReportRecipient outbound) {
        this.store = store;
        this.guard = guard;
        this.outbound = outbound;
    }

    public void publish(
            AuthenticatedReleaseActor actor,
            String releaseId,
            String reviewedRecipientId,
            java.time.Instant now) {

        if (actor == null || !actor.mayPublish(
                releaseId, reviewedRecipientId,
                "SEND_REVIEWED_REPORT")) {
            throw new SecurityException(
                "Actor not authorized to release");
        }

        // Digest is computed from real bytes by the store,
        // never accepted from client JSON.
        VerifiedReportArtifact artifact =
            store.readAndVerify(releaseId);

        var decision = guard.evaluate(
            new AnonymizedReleaseRequest(
                releaseId,
                artifact.sha256Digest(),
                reviewedRecipientId,
                "aggregate_course_quality_analysis",
                "SEND_REVIEWED_REPORT"
            ),
            now);

        if (decision.decision()
                != AnonymizedReleaseDecision.PERMIT_SCOPED) {
            throw new SecurityException(
                "Artifact release not approved");
        }

        // Recipient adapter must prevent arbitrary URL/redirect attacks.
        outbound.send(
            reviewedRecipientId, artifact.content());
    }
}
```

**Security and correctness notes:** Still only one slice. The artifact store must read an **immutable version**, verify real digests (e.g., SHA-256 on canonical bytes), bind `releaseId` to approved objects, and protect integrity. Avoid keeping large sensitive `byte[]` buffers longer than necessary or logging them. Address **send-time revocation and TOCTOU** if policies change mid-flight. Resolve recipient endpoints from server-side registries. Never assume an artifact is anonymous merely because the class is named `Anonymized`.

### 23.5. Never Auto-Regenerate Artifacts After Source Data Expires

An approved `releaseId` for last week's report **grants zero authority** to re-scan source data scheduled for deletion. Rerunning from backups risks:

- Violating source usage limits under active purposes or rights.
- Generating a report with a shifted digest or new tiny cohorts.
- Creating a fresh dataset combinable with past releases.
- Re-introducing deleted sources into pipelines.

Separate **approval to run transformations** from **approval to release verified artifacts**, each with dedicated conditions and evidence.

## 24. JUnit 5 and Mockito: Tests Blocking Out-of-Scope Releases

### 24.1. Missing Approval Must Yield REVIEW_REQUIRED

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import java.time.Instant;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class AnonymizedReleaseGuardTest {
    private static final Instant NOW =
        Instant.parse("2026-12-01T00:00:00Z");

    private AnonymizedReleaseRequest request(
            String digest, String recipient) {
        return new AnonymizedReleaseRequest(
            "weekly-completion-v12",
            digest,
            recipient,
            "aggregate_course_quality_analysis",
            "SEND_REVIEWED_REPORT");
    }

    @Test
    void missingReviewNeverPermits() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.empty());

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.REVIEW_REQUIRED,
            result.decision());
    }

    private ReviewedAnonymizedArtifact approved() {
        return new ReviewedAnonymizedArtifact(
            "weekly-completion-v12",
            "digest-v12",
            "aggregate_course_quality_analysis",
            java.util.Set.of("approved-bi"),
            java.util.Set.of("SEND_REVIEWED_REPORT"),
            NOW.plusSeconds(3600),
            true,
            true,
            "review-version-7");
    }

    @Test
    void changedArtifactDigestIsDenied() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-changed", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.DENY,
            result.decision());
        assertEquals(
            "ARTIFACT_DIGEST_CHANGED", result.reasonCode());
    }

    @Test
    void unreviewedRecipientIsDenied() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "public-internet"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.DENY,
            result.decision());
    }

    @Test
    void expiredApprovalNeedsFreshAssessment() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(
                request("digest-v12", "approved-bi"),
                NOW.plusSeconds(7200));

        assertEquals(
            AnonymizedReleaseDecision.REVIEW_REQUIRED,
            result.decision());
    }

    @Test
    void exactReviewedScopeCanBePermitted() {
        var catalog = mock(AnonymizedReleaseCatalog.class);
        when(catalog.findCurrent("weekly-completion-v12"))
            .thenReturn(Optional.of(approved()));

        var result = new AnonymizedReleaseGuard(catalog)
            .evaluate(request("digest-v12", "approved-bi"), NOW);

        assertEquals(
            AnonymizedReleaseDecision.PERMIT_SCOPED,
            result.decision());
    }
}
```

**Simulated tests do not prove anonymity.** They verify only a handful of release-gate branches. Add tests for `approvalEffective=false`, `reidentificationAssessmentVerified=false`, mismatched operations/purposes, blank inputs, revoked versions, storage digest mismatches, and policy races.

### 24.2. More Important Test: Zero Outbound on DENY

In integration tests, when gates return `DENY` or `REVIEW_REQUIRED`, verify:

- Zero HTTP calls to recipients.
- Zero uploads to public object storage.
- Zero signed URLs generated to download artifacts.
- Zero queued jobs sending to vendors.
- Zero events emitted containing row-level data.
- Zero BI export grants via bypass paths.
- Zero false “report exported” notifications.

A unit test checking `result.decision() == DENY` does not prove the **PEP (Policy Enforcement Point)** truly blocks egress.

### 24.3. Test Matrix for Data, Attacks, and Lifecycle

| Scenario | What Must Be Tested |
| --- | --- |
| Output retains `learner_id` or hashed email | Must not be marked anonymous; schema test fails |
| Group of size one | Suppression/review blocks normal release |
| One person triggers multiple events | Contribution bounds / `COUNT DISTINCT` uses person unit |
| Two reports allow subtraction inference | Multi-release assessment catches it |
| Overly fine date/location filters | Prevents single-person cohorts |
| New auxiliary dataset emerges | Triggers re-review despite unchanged artifact bytes |
| Recipient shifts from internal to public | Old approval cannot be reused |
| Artifact digest mismatch | `DENY`, never sent |
| Approval expired/suspended | `REVIEW_REQUIRED`/`DENY`, never sent |
| Report builder crashes mid-run | Staging artifacts cleaned; no indefinite raw PII |
| Pipeline exception log prints raw row | Log privacy test fails |
| Raw data expires | Independent disposition job executes per policy |
| DSAR requests source deletion | Workflow does not confuse with reviewed output |
| Vendor ACKs deletion | Never equated with verified deletion |
| Old backup restored | Does not recreate raw exports or re-enable old senders |
| AI output memorizes training record | Membership/extraction review; not auto-labeled synthetic-anonymous |
| Downloaded report unexpectedly published | Access/incident workflow triggers |
| SQL query omits tenant check | Object/tenant isolation negative test fails |
| Subject withdraws choice needed for new transform | Does not run on stale consent snapshot |
| Review sheet merely writes `k=10` | Demands aux data, output, and multi-release checks |
| DP adds random noise without sensitivity | Never claims DP proven |
| Aggregate counts multiple events from one contributor | Test catches wrong privacy unit |
| Client sends `anonymized=true` | Backend ignores flag for gate bypass |
| Source deleted while materialized view lingers | `PARTIAL` status, continued cleanup |
| Legal hold retains receipts | No wrongful deletion or out-of-scope reuse |

### 24.4. Test Data Also Requires Governance

Use **synthetic fixtures** whenever possible. Never copy real production databases onto laptops or external tools to test re-identification. Where real data is genuinely needed for risk evaluation, require proper purpose, permissions, environments, retention, evidence, and approvers.

## 25. Subject Rights and Timing of Anonymization

Separate three stages:

1. **Before transformation:** source personal data is processed; legal conditions and rights apply.
2. **During transformation:** pipelines read/copy personal info; purpose limits and rights still hold.
3. **After transformation:** is output truly non-identifying in legal/contextual scope? Until proven, govern as personal data.

### 25.1. Erasure Request Arrives Before Aggregate Creation

If a subject validly requests deletion/restriction and the system is reviewing or obliged to act, never ignore that state to **feed their data into a new purpose** merely because the planned output will be aggregated.

Verify processing basis for creating the output, rights scope, deadlines, and exceptions. Never substitute “we'll anonymize it shortly” for legal analysis.

### 25.2. Request Arrives After Vetted Output Exists

If outputs truly lack person-linkability under applicable standards, **isolating one individual's contribution** inside aggregates without re-identifying them may be impossible. However:

- Never assume “anonymous” without evidence.
- Un-deleted source data and copies still require rights/retention handling.
- Outputs still qualifying as personal data remain subject to applicable rights and feasibility.
- Never rebuild unnecessary personal mappings merely to “prove” output anonymity.
- Respond to subjects accurately regarding status, rights, and actual duties.

**Never promise to strip one contribution from a genuinely non-linkable aggregate**, nor use that as an excuse to keep un-disposed source profiles.

### 25.3. When Statutory Retention or Legal Holds Apply

Where identifiable records must be kept as evidence, anonymization would destroy required evidentiary value. Specify:

- Exact record/field types and preservation purposes.
- Restricted access to evidence stores; forbid free marketing/AI use.
- Case references, scopes, authorized readers, reviews, and release conditions.
- Re-evaluating disposition upon expiry instead of keeping indefinitely.
- Creating separate aggregate outputs only when independently justified.

A blanket `legal_hold=true` across everyone's data is an anti-pattern lacking valid scope.

## 26. Technique Comparison and Purpose-Based Selection

| Technique | Typical Use Case | Residual Risk | When Not to Use Alone |
| --- | --- | --- | --- |
| Drop name/email | Cut direct identifiers | Quasi-identifiers, persistent IDs | When claiming anonymity |
| Swap ID for UUID/token | Internal tracking hiding names | Linkability and mappings | When data must unlink |
| Hash identifiers | Compare while hiding plaintext | Dictionary/linkage attacks | Emails or small input spaces |
| `COUNT`/`AVG` aggregation | Trend reporting | Small groups, differencing | When arbitrary filters exist |
| Generalization | Lower precision | Rare combinations, aux data | High-dimensional datasets |
| Suppression | Hide risky cells/rows | Complementary disclosure | When other reports expose totals |
| k-anonymity | Bound rare quasi-ID combos | Homogeneity/background/multi-release | Sensitive data & joinable sources |
| l-diversity | Diversify group sensitive values | Skewed/similar distributions | Lacking threat models |
| t-closeness | Bound group-vs-global skew | Utility & multi-release | Treating thresholds as law |
| Differential privacy | Analyzed query/stat guarantees | Budgets, composition, impl bugs | Adding arbitrary noise |
| Synthetic data | Designed testing/analysis | Memorization, membership | Unverified generators/outputs |
| Cryptographic erasure | Scoped decryption removal | Plaintext copies, key backups | Multi-subject shared keys |
| Hard deletion | Expired source disposal | WALs, replicas, backups | Wiping one table yet promising everywhere |

### 26.1. Designs Often Layer Multiple Safeguards

An internal reporting system might:

1. Minimize data at the source.
2. Compute stats with clear contributor units.
3. Bucket months instead of days, regions instead of addresses.
4. Suppress small groups and test differencing.
5. Apply DP where needed and properly engineered/verified.
6. Restrict audiences and query surfaces.
7. Review residual risk and utility.
8. Dispose of sources and copies under separate retention.
9. Monitor external data and purpose changes.

Even layered controls **do not self-prove anonymity**; assess holistically against real release contexts.

## 27. Practical Re-Identification Assessment Workflow

An assessment should apply fitting tests:

### Step 1 — Define Dataset and Audience

Distinguish source, staging, output, artifact version, and recipients. “Internal report” differs fundamentally from “public release.”

### Step 2 — Identify Potential Adversaries and Auxiliary Data

Consider analysts, vendors, public users, organizations holding class rosters, or holders of external datasets. Ground assumptions on capability, time, cost, and motivation realistically.

### Step 3 — Check Direct and Quasi-Identifiers

Scan for names, addresses, stable IDs, unique combinations, free text, rare values, timestamps, locations, and metadata. Inspect nested JSON and files too.

### Step 4 — Singling Out and Linkage Tests

Count small cohorts; test linking via accessible public combinations; check permitted evaluation sources. Never upload raw datasets to unvetted external tools.

### Step 5 — Inference and Homogeneity Tests

Check whether groups share private values or whether combining outputs with recipient-known info reveals secrets.

### Step 6 — Multi-Release and Differencing Tests

Check totals vs. breakdowns, filters, time series, CSV/PDF/API formats, and cumulative publication counts.

### Step 7 — Residual Risk and Utility

Document residual risks, individual harms, confidence levels, utility trade-offs, and justified acceptance/rejection under authority and law.

### Step 8 — Decision and Evidence

Select `APPROVE_SCOPED`, `REVIEW_REQUIRED`, `REDESIGN`, or `DO_NOT_RELEASE`. Archive reports, query versions, data contracts, reviewers, limitations, and re-assessment triggers.

### Step 9 — Post-Release Monitoring

If new re-identification risks emerge, evaluate halting reports, revoking URLs/configs where feasible, incident notifications if triggered, assessing received data, and redesigning. Never promise to recall every copy of a published output.

## 28. RACI for Anonymization Instead of Deletion Decisions

| Task | Product / Processing Owner | Data Owner | Privacy Owner | Legal / DPO per Role | Data Science / Analytics | Engineering / Security |
| --- | --- | --- | --- | --- | --- | --- |
| Define need to keep output | **A/R** | C | C | C | R use case | C |
| Inventory raw data and copies | C | **A/R** | C | I | R fields | R lineage |
| Assess legal conditions and rights | C | C | R workflow | **A/C specialist** per authority | C | I |
| Analyze subject groups and harms | C | R data scope | **A/R** privacy risk | C | R statistical evidence | R threat evidence |
| Design transforms and queries | C | R fields | C | I | **A/R** method | R implementation |
| Test re-identification/multi-release | C | C | **A** risk workflow | C | **R** statistical tests | **R** red-team/security |
| Approve artifact + audience | **A** business per authority | R scope | R privacy review | C legal conditions | R utility | R release controls |
| Delete/restrict source data | C | **A** dataset/purpose | R rights/retention | C obligations | I | **R** DB/downstream |
| Backups/restores and copies | I | C | R privacy check | C | C | **A/R** operations |
| Vendors/subprocessors and onward | C | R data map | R privacy | C | C | R technical, Vendor Owner manages contract |
| Re-identification incident | I | R scope | R privacy impact | C obligations | R analysis | **A/R** containment |
| Periodic and trigger-based reviews | R purpose | R data | **A/R** workflow | C on law change | R re-test | R evidence |

RACI is an **internal template**; it never rewrites statutory controller/processor roles or DPO independence. Product “accepting risk” cannot override mandatory legal rules or turn identifiable data into anonymous data.

### 28.1. When Teams Disagree

Suppose analytics wants per-minute location data long-term; Privacy sees high re-identification risk; Product says “we dropped email.”

Process:

1. Document exact research goals and genuine necessity.
2. Specify recipients, subject groups, regions, and durations.
3. Run uniqueness, linkage, inference, and multi-release tests.
4. Compare aggregation, coarsening, local compute, and non-transfer.
5. Check laws, rights, and source processing grounds.
6. Escalate residual risk and utility to competent decision authority.
7. Never declare anonymous without sufficient evidence.
8. If no safe option exists, **withhold retention or detailed publication** regardless of project deadlines.

## 29. KPIs and Evidence: Do Not Measure by Fields Dropped

| Metric | Indicates | Limitation |
| --- | --- | --- |
| % artifacts with valid assessments | Are scopes reviewed? | Paperwork does not replace tests |
| % outputs free of direct/stable IDs | Field minimization | Quasi-IDs remain risky |
| Small groups detected/suppressed | Exposure risk | Complementary disclosure still possible |
| Multi-release differencing findings | Cross-report risk | Covers known releases only |
| % releases bound to exact artifact digests | Blocks stale approvals on new bytes | Digests do not prove anonymity |
| % outputs with explicit recipients/purposes | Audience control | Does not measure recipient aux-data joins |
| New aux sources triggering re-review | Identification context shift | Zero findings ≠ absolute safety |
| % source disposition completed | Source retention | Omits backups/vendors if DB-only |
| Unfinished downstream cleanups | Lingering copies | ACKs ≠ verified actions |
| % restore drills replaying rights | Anti-resurrection | Must cover jobs, vendors, indexes |
| Incidents mislabeling data anonymous | Classification control | Encourage honest reporting, not hiding |
| % AI/synthetic reviews with extraction tests | Model data checks | Tests cannot prove zero leakage |
| Pre-publication review turnaround | Governance capacity | Never optimize by skipping checks |

### 29.1. Audits Are Themselves a Risky Dataset

`subject_ref`, `user_id`, `artifact_access_log`, and decision histories can link to real individuals. Never let anonymity reviews build a richer personal dataset than the source. Audits should hold **policy versions, release IDs, digests, recipient refs, reason codes, timestamps, test outcomes**, and minimal necessary references under matching access/retention controls.

## 30. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Dropping email makes it anonymous” | IDs/quasi-IDs still link | Assess singling out, linkage, and inference |
| “Email hashes can't be reversed” | Dictionary/hash-join attacks | Assess input space, keys, aux data |
| “Random UUIDs contain no PII” | Stable IDs link across events | Drop unneeded IDs; scope usage |
| “Encryption is anonymization” | Apps/vendors still hold plaintext | Separate confidentiality from identifiability |
| “Soft delete satisfies erasure” | Data persists | Real disposition/retention and evidence |
| “Any `GROUP BY` is safe” | Cohorts of 1, subtraction | Suppression, multi-release reviews |
| “Groups ≥10 are surely anonymous” | Thresholds are heuristics only | Context-specific attack tests |
| “`COUNT(*)` equals people count” | One person creates many events | Define contributor units explicitly |
| “k-anonymity blocks attribute inference” | Homogeneity attacks | Check l-diversity/t-closeness/risks |
| “Adding noise equals DP” | Zero guarantee lacking sensitivity | Analyzed DP mechanisms and tests |
| “Small epsilon automatically meets law” | Laws/sources/parties involve more | Independent legal review |
| “Synthetic data has no real people” | Memorization/extraction | ML privacy tests and source governance |
| “Embeddings lack names so anonymous” | Linkable and inferable | Risk assessments and controls |
| “Safe internally means safe publicly” | Audience/aux data changes | Separate review before public release |
| “One approved report approves all future runs” | Schemas/filters/datasets shift | Digests/versions/expiry |
| “Suppressing one small cell hides info” | Totals minus public cells expose it | Complementary suppression |
| “Rate limits block probing” | Viewers save and combine runs | Query/release design and budgets |
| “Anonymized data keeps forever” | May not be anonymous; purpose differs | Explicit retention and reviews |
| “Anonymization replaces all deletion duties” | Source/backup/vendor PII stays | Two independent workflows |
| “Source deleted so output must be anonymous” | Output can remain identifiable | Separate artifact reviews |
| “Still generate new reports right after erasure request” | May violate rights/conditions | Rights/process gates |
| “Vendor ACK equals deleted” | Copies linger | Track `verified`/`partial` |
| “Legal hold means keep everything” | Over-retention and misuse | Scope by case/data |
| “Backup restores don't matter” | Resurrects source PII and jobs | Replay deletions/rights/permissions |
| “Report lacks PII so log full details” | Audits/refs create new dataset | Log minimization and TTLs |
| “Anonymization library passed = done” | Threat models and aux data shift | Layered assessments and reviewers |
| “No attacks found means zero risk” | Tests have limits | Document uncertainty and re-review |
| “Nameless children's data is safe” | Rare cohorts and severe harm | Enhanced risk reviews |
| “Test AI tools on real data without review” | Creates new recipient/disclosure | Authorized test environments |

## 31. Scenario Exercises

### Exercise 1 — Dropping Email While Keeping Learner ID

**Context:** Reporting team drops `email` from events yet keeps `learner_id`, timestamps, and scores.

**Tasks:** Identify remaining identifiability risks, distinguish pseudonymization vs. anonymization, and redesign the output.

*Hint:* Stable IDs and timestamps link against external sources.

### Exercise 2 — Single-Person Class

**Context:** Report for `course_id + week` shows `count=1` and `average_score=97`.

**Tasks:** Describe an inference attack when outsiders know enrollment. Propose grouping/suppression and extra tests.

*Hint:* `GROUP BY` does not make outputs anonymous.

### Exercise 3 — Complementary Suppression

**Context:** Dashboard publishes total 80 people, Group A 74, and suppresses Group B (<10).

**Tasks:** Prove why hiding B fails; propose alternative reporting or complementary suppression.

*Hint:* Subtract components from totals.

### Exercise 4 — Multiple Events per Person

**Context:** `COUNT(*)=1,500` across just 27 learners generating multiple logs each.

**Tasks:** Write a distinct-contributor query and explain privacy units/contribution bounding, especially across multiple groups.

*Hint:* One event does not equal one individual.

### Exercise 5 — Hashing Emails for Vendor Export

**Context:** A partner asks for `SHA256(email)` and learning/purchase history, claiming “hashes are one-way so not personal data.”

**Tasks:** Analyze dictionary attacks, linkability, recipient purposes, contracts, and minimization/non-transfer options.

*Hint:* Consider what data the vendor already holds.

### Exercise 6 — High-Dimensional Mobility Data

**Context:** A nameless dataset logs per-minute GPS coordinates and lesson access timestamps.

**Tasks:** Propose threat models and uniqueness/linkage tests; weigh deletion, regional aggregation, or dropping location.

*Hint:* Rare point sequences uniquely identify people.

### Exercise 7 — Flawed Differential Privacy

**Context:** Developer adds `Math.random()` to counts and sets `dp=true`.

**Tasks:** List missing elements: neighboring relation, sensitivity, contribution bounds, mechanism, `ε`/`δ`, composition, seeds, and verification.

*Hint:* “Has noise” does not mean DP.

### Exercise 8 — Synthetic Data for Testing

**Context:** Vendor synthesizes 10,000 profiles from learner data, yet several samples contain notes closely matching real records.

**Tasks:** Design memorization, membership/extraction tests, and handling for sources, vendors, logs, and checkpoints.

*Hint:* Model artifacts can retain personal info.

### Exercise 9 — Retention Expired, Report Pending

**Context:** Source hits disposition, yet analytics asks to keep raw data six extra months to experiment with aggregates.

**Tasks:** Evaluate purpose/retention, minimization options, approval accountability, and why indefinite delays are unacceptable.

*Hint:* Future wishes do not justify retention.

### Exercise 10 — Erasure Request After Report Generation

**Context:** Source keeps IDs/emails; vetted output is considered non-identifying, while caches and warehouses hold source copies.

**Tasks:** Map source deletion, downstream, backups, DSARs, and triggers forcing output re-review.

*Hint:* Do not merge source and output statuses.

### Exercise 11 — Artifact Digest Changes

**Context:** Approved report reruns, adds a `city` dimension, yet keeps the old `releaseId`.

**Tasks:** Design version/digest/recipient gates; list tests blocking the new artifact under old approvals.

*Hint:* Stable release names do not guarantee identical content.

### Exercise 12 — Publishing an Internal Dashboard

**Context:** Training wants to publish a dashboard built only for Data Analysts.

**Tasks:** Compare audience threat models, external data, filters/differencing, permissions, and release decisions.

*Hint:* Identical bytes carry different risk under public audiences.

### Exercise 13 — Backups Resurrect Detailed Data

**Context:** After deleting sources and keeping aggregate outputs, an old snapshot restore recreates raw tables and old ETL jobs.

**Tasks:** Write a quarantine runbook, rights/deletion replay, lineage checks, and reactivation criteria.

*Hint:* Restores recover current policy state, not just raw tables.

### Exercise 14 — Sharing Small-Class Statistics

**Context:** A partner claims to receive only `course`, `month`, `number_of_children`. Some rare courses enroll exactly two children.

**Tasks:** Analyze harms, public auxiliary knowledge, coarsening/withholding options, privacy impact reviews, and transparency.

*Hint:* Children's data demands evaluating harm, not just identifier columns.

### Exercise 15 — Choosing Between Deletion and Anonymization

**Context:** Three datasets: unneeded session logs; mandatory receipts; vetted group metrics useful for statistics.

**Tasks:** Build separate decision rows per dataset/purpose, owner, legal source, risk/evidence, retention, and copies.

*Hint:* No single command or algorithm fits all three.

## 32. Checklist for Evaluating Anonymization Instead of Deletion

### Purposes and Conditions

- [ ] Output retention purpose documented explicitly; never “just in case.”
- [ ] Data categories, subject groups, sensitivity, age, and context identified.
- [ ] Source, transformation, and output purposes distinguished.
- [ ] Applicable laws, processing conditions, retention, and rights verified.
- [ ] Planned anonymization never treated as grounds to hold source past expiry.
- [ ] Scoped legal holds/record obligations checked to avoid accidental deletion.
- [ ] Plan exists to **delete or withhold publication** if outputs remain unsafe.
- [ ] PIA/DPIA or equivalent impact assessment reviewed where needed.

### Data Mapping and Threat Modeling

- [ ] Lineage traced to fields, sources, temp files, and receiving systems.
- [ ] Direct IDs, quasi-identifiers, stable tokens, free text, and metadata identified.
- [ ] Auxiliary data sources accessible to recipients mapped.
- [ ] Singling out, linkability, inference, and group harm risks assessed.
- [ ] Rare cohorts, public info, and overlapping releases tested.
- [ ] Rising re-identification risk over time evaluated.
- [ ] Internal, vendor, and public audiences reviewed **separately**.
- [ ] Never assumed hashes, UUIDs, encryption, or masking equal anonymity.

### Transformation Design

- [ ] Only fields and granularity needed for output purpose retained.
- [ ] Emails, IDs, or persistent codes omitted from aggregates unless justified.
- [ ] Counts **distinct contributing subjects**, not confused with events.
- [ ] Contribution bounds and multi-group participation checked where suited.
- [ ] Small-group thresholds treated as one control, not legal guarantees.
- [ ] Complementary suppression and multi-release differencing tested.
- [ ] For k-anonymity, homogeneity/background knowledge checked.
- [ ] For DP, privacy unit, sensitivity, `ε`/`δ`, composition, and code reviewed.
- [ ] For synthetic/AI, memorization, membership, and extraction tested.
- [ ] For text/media redaction, semantics and metadata checked.
- [ ] Utility, error bounds, and residual privacy risk measured.
- [ ] Independent reviewers and evidence aligned with risk level.

### Implementation and Release

- [ ] Artifacts carry schema/transform versions, digests, and audience-bound approvals.
- [ ] Releases require verifying **exact bytes, purpose, recipient, operation, and validity**.
- [ ] `DRAFT`, `PENDING`, and `REVIEW_REQUIRED` never treated as permits.
- [ ] Clients cannot set `anonymous=true` or pick recipient URLs to bypass gates.
- [ ] Enforcement spans APIs, SDKs, BI, CSVs, and public links—not one endpoint.
- [ ] Staging/temp/ETL/logs/checkpoints carry separate access and retention.
- [ ] No raw PII copied to vendors/AI to test anonymization lacking basis.
- [ ] Negative tests cover direct IDs, small groups, differencing, and digest mismatches.
- [ ] Outbound tests confirm `DENY` triggers zero requests or signed URLs.
- [ ] Monitoring catches recipient drift and triggers reviews when aux data/methods change.

### Source Deletion and Copy Lifecycle

- [ ] Source retention/rights workflows run **independently** of outputs.
- [ ] Plans cover indexes, caches, CDC, warehouses, vendors, logs, and backups.
- [ ] Outbox/cleanup accurately distinguishes queued, ACK, verified/partial.
- [ ] Never report “deleted everywhere” upon source `DELETE` or vendor ACK alone.
- [ ] Backups/restores replay active deletions, withdrawals, holds, and policies.
- [ ] Mappings/keys/tokens and temp files carry bounds and controls.
- [ ] Checked whether outputs still qualify as personal data in context/law.
- [ ] Owners, approval dates, review expiries, and re-assessment triggers set.
- [ ] Audits prove controls without storing unnecessary full PII.
- [ ] Incident procedures exist to halt sharing and assess duties if re-identification emerges.

## 33. Summary

1. **Anonymization does not mean dropping name columns or hashing emails.** Outputs must be evaluated by actual direct and indirect identifiability.
2. **Anonymized outputs and source data are two separate problems.** Producing aggregate reports never deletes, restricts, or legitimizes keeping expired sources.
3. **No single algorithm or threshold fits all cases.** Suppression, k-anonymity, l-diversity, t-closeness, and differential privacy each carry assumptions and limits.
4. **Assess singling out, linkability, and inference**, plus auxiliary data, small groups, and overlapping releases.
5. **Distinguish audiences:** an internally safe artifact changes risk profiles once released publicly or to partners with joinable data.
6. **For AI and unstructured data**, synthetic outputs, embeddings, audio, images, and model artifacts can still leak personal details.
7. **Privacy by Design begins with purpose and data minimization**, rather than scrubbing after over-collecting.
8. **Approve by artifact, version, recipient, and evidence**, retaining revocation and re-review mechanisms as contexts evolve.
9. **Source and copy deletion require end-to-end evidence**: DBs, CDC, search, caches, vendors, backups, restores, and subject rights.
10. **When unable to prove sufficient reduction of identifiability under legal and risk context, continue treating data as personal data or choose non-release/deletion** instead of relabeling it.

> **Closing Design Question:** “If names, emails, and IDs are removed, **who can still identify or infer what about an individual from remaining fields and external sources**, does keeping the output match valid purposes/conditions, **how is source data disposed of**, and what evidence ensures releases stay safe after adding recipients, adding reports, or shifting context?”
