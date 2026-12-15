# K-anonymity and Limitations of Application

## 1. Objectives and Context

In personal data protection, a dataset does not become anonymous merely because full names, phone numbers, or customer IDs have been removed. Seemingly ordinary attributes—age, residential area, gender, occupation, transaction timestamp—can be combined with external data to identify a person. **K-anonymity** is a model that helps reduce the ability to distinguish individual records based on such attributes, but it addresses only **part** of privacy risks.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, k-anonymity should be viewed as a **Privacy by Design** measure, weighed alongside purpose of use, data collection minimization, transparent notice, data subject rights, third-party sharing, data retention, and deletion. Achieving a value of `k` does not automatically prove that data has been safely anonymized or satisfies all legal requirements.

After this lesson, learners will be able to:

- Distinguish between direct identifiers, **quasi-identifiers** (attributes capable of identifying when combined), and sensitive attributes.
- Interpret the k-anonymity condition via **equivalence classes** and independently inspect a sample dataset.
- Recognize limitations: attribute inference, background knowledge, linkage across multiple releases, and membership disclosure.
- Choose ways to reduce granularity, evaluate utility loss, and combine other controls appropriate to the data publication goal.

## 2. Understanding k-anonymity Properly

### 2.1. Three Types of Attributes to Distinguish

| Type | Examples | Role in Risk Assessment |
| --- | --- | --- |
| **Direct identifier** | Full name, identification number, personal email, phone number | Can point directly to a person; usually must be removed or protected with an appropriate mechanism before sharing. |
| **Quasi-identifier (QID)** | Age group, region, occupation, gender, appointment date, transaction time | Can distinguish or link an individual when combined with one another or cross-referenced against other sources. |
| **Sensitive attribute / attribute requiring protection** | Health status, income, evaluation results, a private transaction type | Can be inferred even without knowing exactly which record belongs to the person in question. |

Whether a column is a QID **depends on context**. For example, a broad postal code may have low distinguishing power in a large dataset, yet a postal code combined with age, a rare job title, and an exact timestamp can form a unique combination. Free-text fields, coordinates, and detailed timestamps may also contain identifying details overlooked by an initial QID list.

### 2.2. Equivalence Classes and the `k` Condition

Suppose a custodian chooses the QID set `Q = {age_group, region}`. Two records belong to the same **equivalence class** when all their values in `Q` are identical after transformation.

Given a released set of records `D` and a defined QID set `Q`, the data satisfies **k-anonymity** if every equivalence class contains at least `k` records:

\[
\forall E \in D/Q,\quad |E| \geq k.
\]

Where `D/Q` is the set of equivalence classes and `|E|` is the number of records in class `E`. Simply put, considering **only the selected QIDs**, no row has a combination of values appearing fewer than `k` times in the release.

**Interpreting limitations:** When `k = 3`, a QID combination matches at least three rows. This does **not** prove that re-identification probability is always `≤ 1/3`: records may have unequal probabilities, an attacker may hold auxiliary information, and sensitive attributes can still be inferred. Nor does the model verify that the QID set is complete.

## 3. Hands-on Example with Synthetic Data

An organization wants to share health survey data with an analytics team. The table below uses **completely fictional data** and does not represent real individuals. The internal source has 12 rows, where `Age` and `Region` are treated as QIDs, and `Condition` is the attribute requiring protection.

| Internal Row | Age | Region | Condition |
| --- | ---: | --- | --- |
| 01 | 27 | KV1-A | Insomnia |
| 02 | 28 | KV1-B | Rhinitis |
| 03 | 29 | KV1-C | Gastritis |
| 04 | 33 | KV2-A | Diabetes |
| 05 | 34 | KV2-B | Diabetes |
| 06 | 36 | KV2-C | Diabetes |
| 07 | 42 | KV3-A | Insomnia |
| 08 | 45 | KV3-B | Rhinitis |
| 09 | 47 | KV3-C | Gastritis |
| 10 | 52 | KV4-A | Rhinitis |
| 11 | 55 | KV4-B | Insomnia |
| 12 | 58 | KV4-C | Rhinitis |

Example transformations:

1. **Age generalization**: replace exact age with groups `20–29`, `30–39`, `40–49`, `50–59`.
2. **Region generalization**: replace `KV1-A`, `KV1-B`, `KV1-C` with `KV1-*`; do similarly for `KV2`, `KV3`, `KV4`.
3. **Drop internal identifier column** from the released data. The row numbers in the source table are solely for explanation, not a linkage ID retained in the release.

After transformation, the **microdata** release still retains 12 rows; the table below merely **summarizes** the resulting equivalence classes:

| QID: Age Group | QID: Region | Row Count | Condition Values in Group |
| --- | --- | ---: | --- |
| 20–29 | KV1-* | 3 | Insomnia; rhinitis; gastritis |
| 30–39 | KV2-* | 3 | Diabetes; diabetes; diabetes |
| 40–49 | KV3-* | 3 | Insomnia; rhinitis; gastritis |
| 50–59 | KV4-* | 3 | Rhinitis; insomnia; rhinitis |

Each `(age group, region)` pair appears three times, so the transformed microdata **achieves 3-anonymity for the two declared QIDs**. It does not achieve `4-anonymity`, since no group has at least four rows. In the microdata, the three people in group `30–39, KV2-*` are still represented by three rows all sharing the same condition `Diabetes`.

Suppose the recipient knows an individual is in the `30–39` age group, resides in `KV2-*`, **and** has a record in the survey dataset. Even without knowing the specific row, they can infer that individual's recorded condition. This is a **homogeneity attack**, showing that k-anonymity reduces QID uniqueness without inherently concealing sensitive attributes.

> Distinguish two outputs: if only counts per group are published, that is **aggregated data** with its own risk model; if generalized individual rows are published, that remains **microdata** capable of being linked. Never use a group summary table to conclude that another microdata release is safe.

## 4. Common Techniques to Achieve k-anonymity

| Technique | Approach | Costs and Risks to Consider |
| --- | --- | --- |
| **Generalization** | `27` → `20–29`; exact date → month; detailed address → broad region | Loss of resolution; rare groups may still be small or identifiable from other information. |
| **Suppression** | Replace a field with a missing marker or remove rows with rare combinations | Reduces coverage and may introduce sample bias; disclosing which rows were removed can also leak information. |
| **Recoding / grouping** | Merge rare occupation categories into broad groups; set consistent age intervals | Rules must stay consistent across releases, avoiding overlapping intervals that enable cross-version inference. |
| **Attribute reduction** | Keep only variables genuinely needed for the analytical purpose | Improves data minimization, though may drop variables important to research questions. |

A larger `k` usually requires more generalization or record suppression; analytical accuracy may drop. However, **there is no universal `k` threshold** guaranteeing sufficient privacy for every dataset. `k = 3`, `5`, or `10` is meaningful only alongside analysis of the QID set, linkability, recipients, population size, and sensitivity level.

For example, a group with three records sharing a very rare occupation may satisfy `3-anonymity` on the chosen QIDs yet remain easy to guess if the specific job title appears in another column. In that case, raising `k` on the old two columns does not address the root problem; **all potentially identifying attributes** must be re-evaluated.

## 5. Limitations and Attack Vectors

### 5.1. Sensitive Attribute Inference

- **Attribute homogeneity:** Every row in a group shares the same sensitive value, like group `30–39, KV2-*` in the example; knowing someone belongs to the group and is in the dataset can suffice to infer the value.
- **Background knowledge:** An observer knows additional facts such as occupation, clinic visit time, or a life detail; even if the QID group has multiple rows, other candidates can be ruled out.
- **Skewed distribution:** A group contains many identical values and only one different value. Guessing risk remains high even when the group is not completely homogeneous.

### 5.2. Linkage, Intersection, and Repeated Releases

- **External source linkage:** Public data, social media profiles, or transaction histories can supply more detailed QIDs than anticipated. Simply removing names does not stop linkage.
- **Intersection / composition across releases:** Two releases that each independently satisfy `k` may use different age bands or regions. Intersecting the groups containing the same person can shrink the candidate set below `k`, even down to one individual.
- **Longitudinal tracking:** Weekly data updates, membership changes, or the appearance of a rare event can reveal new information when comparing releases.
- **Persistent codes across datasets:** Pseudonyms, hashed identifiers, or tokens kept identical across multiple datasets create join points, even when each dataset was generalized separately.

### 5.3. Conditions the Model Does Not Protect Against

**K-anonymity does not inherently prevent membership disclosure.** If a dataset consists solely of patients treated for a specific condition, confirming that someone is in the dataset can itself be sensitive information even without knowing which row is theirs.

The model is also weak when datasets are high-dimensional, contain rare values, free text, or granular coordinates/timestamps. Under-specifying QIDs produces overly optimistic checks. Furthermore, a group of `k` **rows** does not necessarily represent `k` **distinct individuals** if one person generates multiple events or records.

Finally, k-anonymity does not govern access control, copying, source data leaks, attacks on mapping keys, or misuse of data beyond purpose. Those risks require complementary security and governance controls.

## 6. k-anonymity, Pseudonymization, and Anonymization

| Concept | Primary Goal | Misunderstandings to Avoid |
| --- | --- | --- |
| **Pseudonymization** | Replace direct identifiers with codes or aliases while retaining additional information to allow authorized re-linking | Data typically remains personal data if identifiability or linkability persists; hashing does not automatically guarantee anonymity. |
| **k-anonymity** | Ensure each selected QID combination corresponds to at least `k` rows in a dataset | This is a **structural property** of a dataset for chosen QIDs, not a certification of complete anonymization. |
| **Anonymization** | Reduce identifiability to an appropriate level considering means reasonably likely to be used for re-identification and specific context | Deleting names or achieving a value of `k` is not enough to conclude data is no longer re-identifiable. |

A system may **pseudonymize first** to restrict direct identifier access, then apply **generalization/k-anonymity** to a dataset shared for analytics. If the alias mapping table still exists, it must be protected separately via least privilege, separation of duties, and retention controls. When evaluating anonymization, one must consider the released data, auxiliary data, linkability, and usage context; never draw legal conclusions from the number `k` alone.

## 7. Complementary Models and Choosing Measures

| Model / Measure | What Does It Add? | Notable Limitations |
| --- | --- | --- |
| **l-diversity** | Requires diversity of sensitive attributes within each equivalence class, aiming to mitigate single-value groups | Can fail under heavily skewed distributions, distinct values with similar meanings, or when attackers have background knowledge. Multiple definitions of `l-diversity` exist; specify which is used. |
| **t-closeness** | Limits the difference between the sensitive attribute distribution in each group and the overall dataset distribution, under a chosen distance metric | Requires choosing a threshold and distance metric; may reduce utility and does not eliminate all linkage or identification risks. |
| **Aggregated data and cell-size limits** | Publishes counts, rates, or statistics instead of individual rows and suppresses overly small cells | Multiple tables, overlapping queries, and differences between counts can still disclose information. |
| **Differential privacy** | Provides a mathematical guarantee on an individual's influence over outputs under a properly designed mechanism, privacy unit, and parameters | Requires managing privacy budget, accuracy, and repeated queries; one cannot label arbitrary rounding or noise addition as "differential privacy". |
| **Sharing and access controls** | Restricts who can view, for what purpose, and for how long; logs and monitors usage | Does not replace data minimization and inference risk assessment once a recipient has authorized access. |

None of the models in the table is the default choice for every scenario. For public statistical reports, aggregated data or a properly designed differential privacy mechanism may be more appropriate than releasing k-anonymous microdata. For restricted-access internal analytics, k-anonymity can serve as **one control layer**, combined with pseudonymization, field minimization, auditing, and retention limits.

## 8. Lifecycle Application Process

```mermaid
flowchart TD
    A[Define analytical purpose and minimal data] --> B[Inventory QIDs, sensitive data, and linkage sources]
    B --> C[Assess recipients, attack scenarios, and risks]
    C --> D[Choose k and appropriate transformations]
    D --> E[Check equivalence classes, attribute leakage, utility]
    E --> F{Are risk and quality acceptable?}
    F -- No --> D
    F -- Yes --> G[Approve sharing channel and usage conditions]
    G --> H[Monitor releases, retention limits, and changes]
```

**Step 1 — Define purpose.** Specify which analytical questions need answers, who will use the data, and whether statistics can replace microdata rows. Collect and retain the fewest fields needed for the stated purpose.

**Step 2 — Build a risk model.** Classify direct identifiers, QIDs, and sensitive attributes; account for public sources, data recipients already possess, prior releases, and data likely to emerge in the future. Define the unit of protection as **person** or **record**, especially for event logs with multiple rows per individual.

**Step 3 — Choose transformations and `k`.** Generalize along meaningful domains, drop unnecessary fields, and consider how to handle rare cases. Set `k` based on sensitivity, sharing scenario, dataset scale, and analytical requirements; document the rationale.

**Step 4 — Validate both privacy and utility.** Inspect sizes of all groups, groups homogeneous in sensitive attributes, leakage via auxiliary sources, and intersection effects across releases. Simultaneously measure row suppression rate, lost granularity, metric distortion, and disproportionate impact on demographic subgroups.

**Step 5 — Govern the release.** Approve recipients and purposes, restrict access permissions, establish non-re-identification terms where appropriate, log access, set retention/deletion schedules, and define incident response procedures. Conduct a privacy impact assessment when processing nature and risk warrant it; provide notice and handle data subject rights under applicable laws.

**Step 6 — Re-assess upon change.** Whenever columns are added, generalization formulas change, recipient scope expands, or a new edition is published, evaluate the cumulative set of shared releases. Never assume a one-time `k` check remains valid permanently.

### Metrics to Track

- **Minimum group size:** `min(|E|)` across all equivalence classes; this directly answers the `k` condition for the selected QIDs.
- **Suppression rate:** number of dropped rows divided by total initial rows; inspect effects on sample coverage.
- **Information loss:** width of age/region intervals and deviation of analytical outputs compared to source data, such as distortion in group rates.
- **Sensitive attribute homogeneity / concentration:** number of groups containing only one value or one dominant value.
- **Multi-release linkage risk:** narrowing of candidate sets when comparing multiple releases and auxiliary sources accessible to recipients.

## 9. Checking the `k` Condition with Python

The snippet below is solely a **structural check** on already-generalized data. It does not perform generalization, does not automatically detect QIDs, and does not certify safe anonymization.

```python
from collections import Counter, defaultdict

# 12 synthetic generalized microdata rows without identifiers.
rows = [
    {"age_band": "20-29", "area": "KV1-*", "condition": v}
    for v in ["Insomnia", "Rhinitis", "Gastritis"]
] + [
    {"age_band": "30-39", "area": "KV2-*", "condition": v}
    for v in ["Diabetes"] * 3
] + [
    {"age_band": "40-49", "area": "KV3-*", "condition": v}
    for v in ["Insomnia", "Rhinitis", "Gastritis"]
] + [
    {"age_band": "50-59", "area": "KV4-*", "condition": v}
    for v in ["Rhinitis", "Insomnia", "Rhinitis"]
]

qid = ("age_band", "area")
target_k = 3
groups = defaultdict(list)
for row in rows:
    key = tuple(row[column] for column in qid)
    groups[key].append(row["condition"])

if not groups:
    raise ValueError("No rows to evaluate")

group_sizes = Counter({key: len(values) for key, values in groups.items()})
minimum_group_size = min(group_sizes.values())
small_groups = {key: n for key, n in group_sizes.items() if n < target_k}
homogeneous_groups = {
    key: values[0]
    for key, values in groups.items()
    if len(set(values)) == 1
}

print("Observed k:", minimum_group_size)  # 3
print("Groups below required k:", small_groups)  # {}
print("Homogeneous groups:", homogeneous_groups)
# {('30-39', 'KV2-*'): 'Diabetes'}
```

The result `minimum_group_size = 3` proves only that the rows in `rows` satisfy the stated condition for `qid = ("age_band", "area")`. If the released data also includes a rare occupation column, exact timestamps, or a linkage code, omitting those columns from the check can lead to a false safety conclusion. Nor does the output account for prior releases, background knowledge, or inference risk from the `condition` attribute.

## 10. Decision Scenarios

**Scenario A — Public report of case counts by locality.** The goal is comparing monthly totals, without needing individual patient rows. Prefer aggregated outputs with small-cell protection and appropriate query/overlap controls. Converting the entire microdata list to `5-anonymity` may introduce unnecessary risk because public readers do not need that level of detail.

**Scenario B — Sharing microdata with a research partner.** The study requires age groups, region, and health characteristics. Evaluate k-anonymity, l-diversity/t-closeness if appropriate, reduce fields, restrict download rights, protect source records, and agree on deletion timelines. Test linkage against information the partner might know, and re-assess when research papers are published or data is updated.

**Scenario C — User activity logs.** Each user generates thousands of events with timestamps and access paths. Pseudonymizing IDs and achieving `k` on `age × region` is insufficient: the event sequence itself may be unique. Reduce timestamp precision, strip paths containing personal data, consider aggregated statistics, and enforce controls per **user** rather than merely counting rows.

### Self-check Questions

1. A dataset has QID group sizes of `8, 5, 3, 6`. For that QID set, what is the largest `k` currently satisfied?
2. A group of five rows all share the same medical condition. Can that group contribute toward achieving `5-anonymity`? Why is it still risky?
3. If two separate releases each achieve `k = 5`, can we conclude that combining them also preserves five candidates per person?

**Suggested answers:** (1) `k = 3`, because the smallest group has three rows. (2) Yes, considering QID row count alone; however, the sensitive attribute can be inferred if someone is known to belong to the group and appear in the dataset. (3) No; intersecting equivalence classes across releases can narrow the candidate set and expose further information.

## 11. Implementation Takeaways

K-anonymity is a check on **the non-uniqueness of selected quasi-identifiers** within **a single dataset**, useful when reducing the distinguishability of microdata. A level `k` does not directly represent re-identification probability, does not prevent all attribute inference, and does not guarantee safety across multiple shares.

Decisions on whether to publish data must be grounded in **purpose of use, data minimization, threat model, linkage risk, inference potential, analytical utility, and controls throughout the data lifecycle**. If the objective requires only statistical results, avoiding the release of microdata rows altogether prevents many risks from the outset.
