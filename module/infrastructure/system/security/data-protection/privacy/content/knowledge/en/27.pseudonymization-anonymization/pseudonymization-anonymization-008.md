# Synthetic Data and Information Loss

> **Chapter:** Pseudonymization and Anonymization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the entire personal data lifecycle, from purpose specification and collection minimization to transparent notice, data subject rights, sharing, retention, deletion, and privacy impact assessments.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between **synthetic data**, **aggregated data**, **pseudonymization**, and **anonymization**.
2. Explain why reducing granularity can strengthen privacy protection while losing the ability to answer certain analytical questions.
3. Recognize re-identification risks via small groups, differencing queries, data linkage, and generative models memorizing source records.
4. Select transformations aligned with the purpose of use and evaluate **both utility and disclosure risk** before sharing data.
5. Make decisions on access restrictions, transparency, retention, deletion, and privacy impact assessments within a Privacy by Design workflow.

## 2. Which Kind of "Synthetic/Aggregated Data" Is Meant?

In Vietnamese, the phrase "dữ liệu tổng hợp" can refer to **two different concepts**. This distinction must be clarified from the start to avoid misjudging risk:

- **Synthetic data (artificial generated data):** newly created records generated via rules, simulation, or models trained on real data. They may share the structure and distribution of the source data, but should not be treated as records of real people.
- **Aggregated data (group-level summary metrics):** results computed across multiple real records, such as weekly order counts, average spending by age band, or patient counts by district. Outputs are typically group metrics rather than individual-level rows.

Both techniques can help reduce information disclosure, but **neither inherently produces anonymized data**. Pseudonymized, anonymized, aggregated, and synthetic data differ in mechanism and residual risk.

| Concept | How It Is Created | Typical Utility | Residual Risk |
|---|---|---|---|
| **Pseudonymization** | Replace names/direct IDs with codes, separate mapping table or keys | Tracking the same individual over time under proper authorization | Identity can be recovered via mapping tables, auxiliary info, or data linkage |
| **Aggregation** | Compute sums, counts, averages, percentiles, etc. by group | Dashboards, trend reports, operational statistics | Small groups, differencing queries, or multiple published tables can disclose individuals |
| **Synthetic data** | Generate new records based on constraints or models learned from data | Testing, demos, simulation, model experimentation | Models may memorize, repeat, or leak attributes of training data |
| **Anonymization** | Apply measures making re-identification not reasonably feasible in the context of use | Data analysis or sharing with controlled identification risk | Risk shifts with auxiliary data, technology, recipients, and time; must be re-evaluated |

**Key point:** "Names were removed" is only a single action. "Fake data was generated" likewise only describes record origin. To conclude the level of protection, you must examine **what anyone with access knows, which sources they can combine, and what they can infer**. Whether a dataset qualifies as legally anonymous also depends on applicable laws and context.

## 3. What Is Information Loss and Why Does It Happen?

Let `D` be the original dataset and `T(D)` the transformed result. **Information loss** occurs when `T(D)` can no longer answer certain characteristics that `D` could answer. What is lost depends on **the question to be solved**, not just file size or the number of columns dropped.

Common forms include:

- **Generalization:** age 27 becomes band 20–29; GPS coordinates become district; exact timestamp becomes date. Loses fine-grained precision.
- **Suppression:** dropping a column, deleting rare records, or hiding small-group cells. Loses the ability to look up suppressed portions.
- **Aggregation:** keeping counts, averages, or totals instead of individual records. Loses internal distribution, ordering, individual-level correlations, or traceability.
- **Perturbation:** controlled alteration of values. Can reduce statistical accuracy and disproportionately affect small groups.
- **Synthetic generation:** preserves certain statistical patterns but may lose outliers, rare relationships, or high-dimensional correlations; conversely, a generator fitting too closely to source data can increase privacy risk.

Not all information loss is harmful. If the goal is merely estimating **total monthly orders**, dropping customer names and per-second timestamps may cause virtually zero loss of utility. However, if the goal is detecting per-second anomalous transactions, that same transformation can render the output useless.

### 3.1. Example: Preserving Averages While Losing Individual Characteristics

Completely fictional illustrative data:

| Person ID | Age | Region | Monthly Spend (million VND) |
|---|---:|---|---:|
| P01 | 23 | A | 9 |
| P02 | 27 | A | 11 |
| P03 | 28 | A | 13 |
| P04 | 41 | B | 20 |
| P05 | 43 | B | 22 |
| P06 | 45 | B | 24 |

After aggregating by age band and region:

| Age Band | Region | Person Count | Average Spend (million VND) |
|---|---|---:|---:|
| 20–29 | A | 3 | 11 |
| 40–49 | B | 3 | 22 |

The aggregated table **preserves exact** counts and averages for each group. However, it does not show who spent 9 or 13 million, whether a person increased spending over time, or which factors co-occur at the individual level. If every value in group A were replaced with 11, the actual spread 9–11–13 would also disappear.

This is **intentional information loss**: suitable when only average reports are needed; insufficient for individual-level behavioral analysis. Nevertheless, a group of only three people remains too small to be considered safe in many contexts.

### 3.2. Irreversibility of Aggregation Does Not Mean Individuals Cannot Be Inferred

Suppose there are exactly **two** people in a group, with an average spend of **17 million**. If a viewer already knows one person spent **13 million**, they deduce the other spent **21 million**:

`(13 + x) / 2 = 17 ⇒ x = 21.`

Similarly, if one report publishes the total for everyone and another publishes the total for that same group **minus one person**, subtracting the two results can reveal the excluded person's value. This is a **differencing attack**. It can occur even when each individual table appears broadly aggregated.

Therefore, you must evaluate the **entire set of published results**, query permissions, available public data, and how groups intersect—not just a single table at export time.

## 4. Trade-offs Between Privacy and Utility

The goal of privacy design is not maximizing information loss. The goal is **retaining enough information needed for a legitimate purpose while reducing identification or attribute-disclosure risk to an acceptable level**.

| Transformation | Information Typically Retained | Information Typically Lost or Distorted | Question to Verify |
|---|---|---|---|
| Exact age → age band | Trends by generation / age group | Differences between ages within the same band | Does the decision require exact year-of-age precision? |
| Specific location → broad region | Regional distribution | Street-level or coordinate-level analysis | How many people remain in that region? |
| Transaction rows → monthly totals | Total revenue and monthly seasonality | Event sequences, intra-day spikes, per-person linkage | Is short-term anomaly detection required? |
| Suppressing rare groups | Trends of common groups | Outliers, rare events, data on minority groups | Does suppression create bias or hide risks? |
| Synthetic generation | Schema, learned patterns, some correlations | Rare relationships, special records, exact statistics | Did the generator memorize training data? |
| Statistics with DP-designed noise | Population estimates with measurable error | Some accuracy; especially noticeable in small groups | Are privacy budget and bias acceptable? |

One transformation may deliver **high utility for overall reporting** yet **low utility for investigating rare cases**. Consequently, a generic label like "10% information loss" cannot be assigned without stating the goal and measurement method.

### 4.1. Trade-off Along a Frontier, Not a Fixed Threshold

Consider multiple transformation configurations: 5-year / 10-year / 20-year age bands; daily / weekly / monthly statistics; low / high noise levels. For each configuration, measure:

- **Utility:** accuracy of required statistics or target tasks.
- **Privacy risk:** ability of a party with auxiliary knowledge to infer identity, attributes, or whether someone is present in the source data.

A configuration is worth selecting when further granularity no longer yields benefits commensurate with added risk. The trade-off point depends on purpose, recipients, and data sensitivity; no single configuration fits all situations.

## 5. Synthetic Data: Mechanisms, Benefits, and Limitations

Synthetic data can be generated in several ways:

1. **Rule- or scenario-based:** creating fake customers/orders with pre-designed values and relationships. Ideal for demos, unit tests, and input validation; may not reflect real-world distributions.
2. **Statistical model-based:** sampling from estimated distributions of real data. Preserves marginal trends but can easily lose complex correlations.
3. **Machine learning model-based:** learning high-dimensional relationships to generate new records. Can preserve many traits for training/testing, but requires dedicated checks for memorization and information leakage.

For instance, a synthetic table for testing a commerce app may contain `customer_id`, `age_bucket`, `region`, `order_value`; records are generated to represent realistic spend tiers and order frequencies. Having columns similar to production **does not require** using real personal data: if only testing UI and business constraints, rule-based synthetic data is usually sufficient.

### 5.1. Why Can Synthetic Data Still Leak Real Information?

A model trained on few records, especially those with rare values, may **memorize nearly verbatim** a real data row. Typical risk forms include:

- **Memorization / replication:** generated records match or closely resemble training records; text data may even repeat emails, phone numbers, or free-form strings.
- **Membership inference:** from the model or its outputs, an attacker infers whether a person was in the training set.
- **Attribute inference:** knowing some public attributes and inferring a sensitive attribute.
- **Linkage:** combining synthetic or statistical records with external sources to highlight rare cases.

Maintaining distance from individual training records is a useful check signal, but **is not sufficient to prove safety**: large distances can still accompany attribute leakage or membership inference. Conversely, valid synthetic records may naturally resemble real ones without containing anyone's private data.

### 5.2. How Does Differential Privacy Help?

**Differential privacy (DP)** is a mathematical guarantee for a **randomized mechanism**: the mechanism's output does not change excessively when one individual's contribution is added or removed, under defined settings and parameters. DP can be applied when releasing statistics or training a synthetic data generator.

Clear distinctions must be drawn:

- **Adding arbitrary noise is not automatically DP.** It requires a mechanism, contribution bounding / sensitivity, privacy parameters, and proper accounting.
- Parameters `ε` (epsilon) and, for certain mechanisms, `δ` (delta) characterize the design's privacy guarantee. No single `ε` value fits every case.
- Repeated training, querying, or releasing **cumulatively consumes privacy budget**; each export must not be evaluated in isolation.
- DP helps quantify limits on an individual's influence over outputs, yet **does not guarantee sufficient data quality**, nor does it automatically determine whether a dataset is legally anonymous.

Choosing DP for statistics or generators is an architectural decision requiring **error measurement, threat assessment, and release management**.

## 6. Measuring Information Loss and Disclosure Risk

One cannot conclude "data is safe and useful" by glancing at a few sample rows. Two independent check suites should be run and evaluated together.

### 6.1. Measuring Utility

| Check Group | Suggested Metrics | How to Interpret |
|---|---|---|
| Baseline statistics | Error in counts, sums, means, medians, percentiles | Does it accurately answer the intended business report? |
| Distributions | Group proportion differences, distribution divergence | Were distribution tails or rare groups dropped? |
| Multi-dimensional relationships | Correlation matrices, cross-tabs, time trends | Were key relationships fabricated or erased? |
| Task effectiveness | Model/algorithm metrics on a protected real evaluation set | Is transformed data usable for the downstream task? |
| Fairness and coverage | Error broken down by group, representation of minority groups | Which groups lose more utility than others? |

If synthetic data is used to train models, **Train on Synthetic, Test on Real (TSTR)** can be evaluated: train on synthetic data, test on a held-out, protected real dataset. The evaluation set must never leak into generator training. TSTR measures model quality only for that task; it does not prove privacy.

For group-published metrics, absolute error of means can be measured: `|published value − original value|`. If using percentage error, handle zero or very small denominators separately.

### 6.2. Measuring Privacy Risk

Adopt the perspective of the **data recipient** or anyone able to query, including external sources they could find:

- **Small groups and uniqueness:** individuals with nearly unique attribute combinations; statistical cells with very few people.
- **Linkage / re-identification:** attempt joining remaining fields with reasonably accessible auxiliary sources.
- **Cross-output differencing:** could multiple filters, report versions, or regional totals allow inferring an individual?
- **Synthetic data:** search for duplicate/near-neighbor records, run membership inference and attribute inference under a defined threat model.
- **Lifecycle risks:** temporary exports, logs, cache files, copies, trained models, access permissions, and retention periods.

Techniques such as **k-anonymity** (each quasi-identifier combination appears at least `k` times), **l-diversity**, and **t-closeness** help examine specific risk forms. However, achieving some value of `k` does not mean absolute safety: a group can be homogeneous in sensitive attributes, linked to external sources, or attacked via repeated queries. Thresholds like `k = 5` or `n ≥ 10` should be viewed solely as **illustrative examples**, not universal standards.

**Decision criteria:** release when defined utility metrics are met, major attack scenarios are tested, and residual risk is accepted by an authorized owner in the exact context of recipient, purpose, and retention duration.

## 7. Technical Example: Publishing Group Statistics

Suppose an analytics team needs to report **average service cost by age group and region**, without individual customer records. Below is an illustrative SQL example coarsening age and **suppressing small groups**:

```sql
WITH prepared AS (
    SELECT
        CASE
            WHEN age BETWEEN 18 AND 29 THEN '18-29'
            WHEN age BETWEEN 30 AND 49 THEN '30-49'
            WHEN age >= 50 THEN '50+'
            ELSE 'unknown'
        END AS age_band,
        region,
        cost
    FROM private_service_records
),
summarized AS (
    SELECT
        age_band,
        region,
        COUNT(*) AS person_count,
        AVG(cost) AS mean_cost
    FROM prepared
    GROUP BY age_band, region
)
SELECT
    age_band,
    region,
    person_count,
    ROUND(mean_cost, 2) AS mean_cost
FROM summarized
WHERE person_count >= 10;
```

**What the example accomplishes:** removes IDs and individual rows from output; returns metrics only for groups meeting the illustrative threshold of 10 records.

**What the example does not guarantee:** if one person has multiple records, `COUNT(*)` counts rows **not people**; distinct counting on a controlled internal identifier is required prior to export. The query also needs contribution bounding, overlapping group checks, prior release comparison, and **complementary suppression** so hidden cells cannot be deduced by subtracting from totals. If arbitrary filters are permitted, consider controlled queries or a properly designed DP mechanism. The threshold 10 is a teaching figure, not an anonymity certification.

For sensitive statistical outputs, arbitrary grouping columns must also be reviewed. A `region` containing very small location codes can undermine generalization even when age is bucketed.

## 8. Controlled Synthetic Data Generation Workflow

A reference workflow for using real data to generate datasets for analytics or testing:

```mermaid
flowchart TD
    A["Define purpose and minimal data"] --> B["Classify data, identify recipients and threats"]
    B --> C{"Are real data patterns required?"}
    C -- "No" --> D["Generate rule-based fake data"]
    C -- "Yes" --> E["Prepare, bound contributions, and split evaluation set"]
    E --> F["Train controlled generator; consider DP"]
    D --> G["Evaluate utility and privacy leakage"]
    F --> G
    G --> H{"Meets criteria?"}
    H -- "No" --> I["Adjust transformations, objective, or sharing scope"]
    I --> G
    H -- "Yes" --> J["Approve, attach usage conditions, and publish"]
    J --> K["Monitor, retain, delete, and re-assess"]
```

Implementation steps:

1. **Lock purpose and minimum scope:** if only testing UI filters, generate rule-based fake data instead of feeding customer data into a generative model.
2. **Define trust boundaries:** operators, internal analysts, partner recipients, and outsiders have different permissions; resources, datasets, and outputs must be permissioned accordingly.
3. **Prepare and train:** drop unneeded fields, control copies and free-text strings; split evaluation sets without leakage between splits; bound individual contributions if DP is needed.
4. **Evaluate utility and attacks:** measure purpose-aligned statistics, inspect rare groups, and test memorization/linkage/membership inference scenarios. Never equate "no exact row duplicates" with safe privacy.
5. **Sharing decision:** specify version, attribute set, permitted purpose, retention duration, prohibition on external linkage, transfer channel, and access permissions.
6. **Track lifecycle:** store decisions and evaluation results; manage the generator, source data, test exports, logs, and copies; delete when purpose ends or per active schedule/policy; re-assess if auxiliary data or new recipients are added.

A generator verified as sound today still requires re-checking whenever **training data, model, purpose, recipients, or release format change**.

## 9. Practical Scenario: Sharing Customer Support Data

**Context:** a product team wants to send customer support requests to an external vendor to test topic classification. Source records contain free-form text, submission timestamps, account IDs, and details that can identify customers.

**Option A — drop names, keep content as-is:** replace account IDs with `USER_001` while keeping sentences like "I just paid order ... using phone number ...". This may still be **pseudonymized personal data**, since the text and auxiliary metadata can identify the sender. Separating the mapping table is necessary for internal linking needs, yet does not solve the risk of exporting text externally.

**Option B — share topic reports only:** a "topic × week × count" table measures support trends, but **lacks detailed sentences** to test the classifier. Any cell with a single rare request must be reviewed prior to publication, even if weekly totals are large.

**Option C — generate synthetic requests:** craft fake sentences labeled with topics by scenario to test the pipeline. When realistic natural language is required, train or fine-tune a generator inside a controlled data zone, then test for sensitive data repetition. If only testing technical flow, human-written samples or rule-generated data are usually preferable.

A sound decision may be **using synthetic data for testing**, aggregated reports for frequency monitoring, and keeping source data inside a restricted environment for internal accuracy evaluation. There is no business justification to hand full original content to a partner simply because IDs were replaced.

Before sharing, data subjects and the organization must still be handled under appropriate lawful bases, transparent notices, retention/deletion policies, contracts, or data processing terms. For high-risk activities, conduct a **privacy impact assessment** following applicable procedures and legal requirements; this is part of **Privacy by Design**, not merely a final technical step.

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Removing names makes data anonymous." | Age, location, occupation, time, and external data can still identify an individual. |
| "Synthetic data relates to no real person so it is always safe." | Training data can be memorized or inferred via generator outputs. |
| "Aggregating into averages prevents exposing anyone." | Small groups, published totals, and differencing queries can disclose individual values. |
| "Just set `k` high enough and you are done." | `k` does not cover all attack types, sensitive attributes, or auxiliary sources. |
| "More information loss is always better." | The goal is removing unnecessary data and managing risk while preserving enough utility for the stated purpose. |
| "Using differential privacy removes the need for other controls." | You must still protect input data, keys, models, access, publication budget, and data lifecycle. |
| "Once anonymized, always anonymized." | External data sources, analytical capabilities, and sharing contexts can change. |

## 11. Pre-publication or Pre-sharing Decision Checklist

- [ ] Purpose and who genuinely needs the data are defined; is there an option using less data?
- [ ] Is it clear whether the output is **aggregated**, **synthetic**, **pseudonymized**, or backed by grounds to evaluate **anonymized** status?
- [ ] Direct fields, quasi-identifiers, sensitive attributes, and potentially linkable external sources have been identified?
- [ ] Key utility metrics, including error and impact on underrepresented groups, have been measured?
- [ ] Small groups, cross-report differencing, and threat-model-appropriate attacks have been checked?
- [ ] If using a generator, memorization, membership inference, duplication, and access to the model/outputs have been checked?
- [ ] Recipients, usage scope, export frequency, retention period, deletion, and re-assessment triggers are governed?
- [ ] Decision, appropriate approvals, and notice/impact assessment requirements have been documented?

## 12. Self-check

**Question 1.** A department shares a revenue table by district, where one district has only a single customer. The table removed names and phone numbers. Can it be declared anonymous?

**Hint:** No. In a district with a single customer, the metric may be that exact person's transaction; recipients may hold additional customer information or cross-reference other reports.

**Question 2.** To test validation on a registration form with age, area code, and selection fields, is it necessary to train a generator on real customer data?

**Hint:** Usually no. Generating fake records matching defined input constraints suffices for the purpose, avoiding unnecessary exposure of personal data.

**Question 3.** A synthetic dataset reproduces averages and correlations very accurately, yet contains several records identical to rare profiles in the training set. Should it be released immediately?

**Hint:** No. High utility does not replace privacy evaluation. You must test memorization, linkage, and membership inference risks, adjust the generator, or restrict release based on risk.

**Question 4.** Why can two individual aggregated reports each satisfy a minimum count threshold yet still leak information when combined?

**Hint:** Two result sets may differ by exactly one individual; taking the difference of totals, counts, or averages can deduce that person's contribution.

### Core Takeaway

**Pseudonymization** manages identity linkage; **aggregation** condenses data into statistics; **synthetic data** creates new records; **anonymization** is an outcome of reduced identifiability requiring context-specific assessment. **Information loss** is an intentional cost that must be measured against the task. A data product is ready for sharing only when it simultaneously meets utility goals, controls privacy risks, and maintains accountability across the entire data lifecycle.
