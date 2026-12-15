# Verifying That Data Has Actually Reduced Risk

In the **Pseudonymization and Anonymization** chapter, replacing names with codes, dropping an email column, or rounding ages is only **implementing protective measures**. To know whether those measures work, an organization must verify: to what extent can a person still be recognized, linked to other data, or have sensitive information inferred? Who can do so, under what access conditions, and what consequences could follow?

This is an essential step of **Privacy by Design** across the entire personal data lifecycle: defining purpose of use, collecting and retaining only what is necessary, limiting recipients, verifying before sharing, maintaining deletion capability under applicable rules, and providing transparent notice to data subjects.

## 1. Desired Outcomes and "Risk Reduction" Criteria

After this lesson, learners will be able to:

- Distinguish between **having applied a technique** and **having demonstrated risk reduction**.
- Model adversaries, identify auxiliary data usable for re-identification, and choose appropriate tests.
- Compute, interpret, and point out limitations of metrics such as unique record rate, equivalence class size, linkage precision, and sensitive attribute inference levels.
- Build an evidence record, make sharing or release decisions, and establish re-assessment triggers.

A valid assessment must answer four questions simultaneously:

1. **Before transformation:** What risks did the raw data expose data subjects to?
2. **After transformation:** What risks remain, considering real-world adversaries and usage environments?
3. **Comparison:** What evidence shows risks decreased under the same assumptions and measurement methods?
4. **Acceptance:** Is the residual risk appropriate for the purpose, access scope, and potential impact?

No single reduction percentage or technical threshold suffices to confirm that every dataset is "safely anonymized".

### 1.1. Distinguishing Two Protection Targets

| Criterion | Pseudonymization | Anonymization |
|---|---|---|
| Processing approach | Replace direct identifiers with codes/aliases; additional information for re-linking is managed separately. | Transform data and processing context so identifying individuals is no longer reasonably feasible under applicable criteria, laws, and circumstances. |
| Can identity be recovered? | Yes, if holding the mapping table, keys, or sufficiently strong auxiliary data. | There should be no feasible identification path under the evaluated risk model; environmental and auxiliary data changes must still be weighed. |
| Core risks | Key/mapping exposure, code guessing, cross-system linkage, access abuse. | Identification via attribute combinations, joining external sources, sensitive inference, attacks on aggregated data. |
| Valid conclusion statement | "Pseudonymized and applied supplementary controls; residual risk is..." | "Within the tested scope and adversary model, residual identification risk is assessed as..." |

**Legal note:** Pseudonymized data may still be personal data. Labeling a dataset "anonymous" does not automatically remove data protection obligations. Identifiability must be assessed against means reasonably likely to be used in the real context and under applicable laws.

## 2. Building a Risk Model Before Measuring

Risk is not an immutable property of a CSV file. The exact same file carries different risks when used inside a permissioned internal system, shared with a vendor, or posted publicly.

### 2.1. Four Elements Must Be Clearly Described

| Factor | Verification Questions | Examples |
|---|---|---|
| **Subjects and harm** | Who could be affected? Could identity, medical status, behavior, location, relationships, or group membership be exposed? | Customers having transactions exposed; employees having health conditions inferred. |
| **Adversaries** | Data recipients, privileged insiders, outsiders, or someone combining multiple roles? | Partner with a customer list; staff with log-reading permissions. |
| **Capabilities and auxiliary data** | Can the adversary search public data, purchase data, observe multiple releases, gather background knowledge, or obtain mapping keys? | Directories, social networks, public records, order histories. |
| **Exposure context** | Is data accessed at row level, via API, aggregated dashboard, isolated enclave, or downloadable file? How long does it persist? | Public data can be copied without limit; internal data has logs and retention limits. |

At least two scenarios should be modeled: **intended data usage** and **reasonably foreseeable misuse**. For public sharing, never assume every recipient obeys internal policies.

### 2.2. Correctly Identifying the Exposure Surface

- **Direct identifiers:** full name, phone number, email, account, ID document number, exact street address.
- **Indirect identifiers / quasi-identifiers:** age, gender, region, occupation, timestamps, travel sequences, device traits. Individual fields may be common, yet their **combination** can be rare.
- **Sensitive attributes:** medical conditions, income, disciplinary records, transaction history, personal behavior.
- **Overlooked auxiliary metadata:** file names, hidden columns, IDs in URLs, image metadata, millisecond timestamps, access logs, backup copies, periodic refreshes.
- **Data join paths:** persistent pseudonyms, mapping keys/tables, device IDs, device fingerprints, hashes of identifiers with small guessable domains.

**Principle:** the post-transformation field list is only the starting point. You must consider what recipients can *learn additionally* from other sources.

## 3. Failure Modes Requiring Testing

| Risk Type | Typical Test | Evidence to Inspect |
|---|---|---|
| **Singling out** | Find rows or quasi-identifier combinations appearing exactly once; inspect very small groups. | Count/percentage of unique records, minimum group size, group size distribution. |
| **Linkability** | Attempt joining the transformed dataset with an authorized auxiliary source in a test environment. | Proposed match count, true match precision, false match rate; measurement method and auxiliary source. |
| **Inference** | Predict sensitive attributes from quasi-identifiers and compare against guessing from the overall distribution. | Increase in inference accuracy, vulnerable subgroups, potential harm caused. |
| **Membership inference** | Test whether queries, statistics, or model outputs reveal a person's presence in the dataset. | Gap in distinguishing members vs. non-members in tests; access conditions. |
| **Pseudonym recovery** | Audit permissions on mapping tables and keys; check predictable IDs and identical codes across exports. | List of authorized principals, access logs, key rotation scope, cross-release linkability. |
| **Aggregation leakage** | Attempt combining multiple filters or subtracting two statistics to isolate one person. | Disclosive query sets, small-cell thresholds, query limits, privacy budget controls. |

Re-identification tests should run in an approved environment using synthetic or authorized test datasets, with access controls and recorded results. Test results should measure both **true matches** and **false matches**: a high false-match rate can harm misattributed individuals even without accurately re-identifying the real subject.

## 4. Verification Process from Raw Data to Release Decision

```mermaid
flowchart TD
    A["Define purpose, recipients, context"] --> B["Inventory identifiers and join paths"]
    B --> C["Measure pre-transformation risk"]
    C --> D["Apply pseudonymization / generalization / anonymization"]
    D --> E["Re-measure and run controlled attack tests"]
    E --> F{"Is residual risk acceptable?"}
    F -- "No" --> G["Adjust data or restrict access"]
    G --> E
    F -- "Yes" --> H["Check alignment with purpose, utility, and legal rules"]
    H --> I["Approve with evidence and usage conditions"]
    I --> J["Monitor and re-assess when context changes"]
```

### Step 1 — Lock Scope and Baseline

Record dataset version, extraction date, scale, purpose, recipients, and retention policy. Choose a **realistic set of quasi-identifiers** based on what an adversary could know, rather than merely convenient columns.

Measure pre-processing risks: count of uniquely identifiable records, rare combinations, joinability with external sources, predictability of sensitive attributes, and potential identity recovery paths. Save results as a baseline for comparison.

### Step 2 — Verify After Transformation

Re-run **the same adversary model, test suite, and calculation methods** on the transformed version. Report at least overall metrics and breakdowns for vulnerable subgroups, such as small cohorts, small geographic areas, or rare behaviors. A "clean" overall average can mask a high-risk subgroup.

For pseudonymized data, add independent checks on mapping table governance, keys, access control, and cross-export linkability. For data intended to be anonymous, you must also test linkage paths that do not rely on a mapping table.

### Step 3 — Simulate How Risk Emerges in Practice

Test scenarios with known auxiliary data, altered ordering or data scope, combining multiple release editions, and subset queries. Ask: "If the recipient knows age, locality, and one transaction date, how many candidates remain?"; "If another table is added, how do results change?"

In linkage testing, document:

- **Precision:** true links divided by total predicted links.
- **Recall:** true links divided by total identifiable true pairs in the labeled test set.
- **Baseline rate:** result without the transformed set or guessing purely from overall distribution.
- **Test limitations:** which auxiliary datasets were inaccessible, which assumptions could shift.

Do not interpret "no links found in this test" as "impossible to re-identify under any circumstances".

### Step 4 — Evaluate Consequences and Utility

Risk involves both **likelihood** and **severity of harm**. A single record exposing a medical diagnosis can be far more severe than many records exposing only an age band. Conversely, overly aggressive transformations can distort reporting, especially for minority groups.

Quantify utility loss strictly for the declared purpose: distortion in statistical metrics, loss of representativeness, dropped row rate, model quality, subgroup bias. Data that is well-protected yet no longer serves its lawful purpose should be redesigned rather than released at all costs.

### Step 5 — Evidence-Based Decision Making

Conclusions should fall into one of three categories:

| Decision | Conditions |
|---|---|
| **Accepted within defined scope** | Appropriate tests were run, residual risk sits within approved criteria, utility is sufficient, and operational controls are ready. |
| **Conditionally accepted** | Permitted only with added restrictions on recipients, query-only access, monitoring, time limits, data-joining bans, or processing agreements. |
| **Not accepted** | Reasonable re-identification path exists, severe inference risk remains, evidence is lacking, or necessary controls are not in place. Must adjust and re-test. |

Acceptance thresholds must be defined by the organization according to sensitivity, purpose, recipients, and legal requirements; never infer a universal threshold solely from k-anonymity or a single test.

## 5. Useful Metrics and Their Limitations

| Metric | How to Read | What Cannot Be Concluded Alone |
|---|---|---|
| **Unique record rate** | Rows whose quasi-identifier combination appears once divided by total rows. | A low rate does not rule out linkage from external sources or other auxiliary information. |
| **k-anonymity** | For chosen quasi-identifiers, every combination is shared by at least **k** records; dataset k is the smallest group size. | Does not prevent sensitive attribute inference, external data joins, or multi-release attacks. |
| **l-diversity** | Examines sensitive attribute diversity inside each equivalence class under a chosen l-diversity definition. | Counting distinct values alone does not solve skewed distributions or semantically similar values. |
| **t-closeness** | Compares sensitive attribute distribution in each group against the overall distribution using a chosen distance metric. | Not an absolute guarantee if the adversary model, sample, or background variables are incomplete. |
| **Linkage test precision/recall** | Measures how accurately an adversary identifies matches on a labeled test sample. | Depends on auxiliary data, sample selection, and attack strategy. |
| **Inference gain** | Compares sensitive attribute prediction accuracy before vs. after seeing shared outputs. | Average rates can hide a high-risk subgroup. |
| **Differential privacy metrics** | For mechanisms satisfying differential privacy, parameters epsilon, delta, sensitivity, contribution bounds, and cumulative budget describe the *mechanism's* guarantee. | Stating epsilon without proving the mechanism, privacy unit, and budget composition is insufficient; also does not protect leaks outside the mechanism. |

A metric can be **quantitative** and still have blind spots. For example, evaluating a dataset solely on age and district misses risk when recipients also have check-in timestamps or travel histories.

## 6. End-to-End Example: "k = 4" Can Still Leak Information

Consider eight completely **synthetic** records for illustration. The recipient knows the approximate age and residential area of some individuals. The health condition label is information requiring protection.

| Record | Age | District (Fictional) | Condition |
|---|---:|---|---|
| P01 | 22 | A | Influenza |
| P02 | 24 | A | Influenza |
| P03 | 26 | B | Influenza |
| P04 | 27 | B | Diabetes |
| P05 | 35 | C | Influenza |
| P06 | 38 | C | Diabetes |
| P07 | 39 | D | Diabetes |
| P08 | 41 | D | Diabetes |

If quasi-identifiers are **exact age + district**, all eight combinations occur once: unique record rate equals **8/8 = 100%**. Dropping column P01–P08 does not eliminate singling-out risk.

Suppose the provider generalizes into two groups, while **still releasing record-level data**:

| Age Band | Merged Region | Record Count | Influenza | Diabetes |
|---|---|---:|---:|---:|
| 20–29 | North (A, B) | 4 | 3 | 1 |
| 30–49 | South (C, D) | 4 | 1 | 3 |

Considering only the two new quasi-identifiers (age band and merged region), every record belongs to a group of **4 people**, so the illustrative set achieves **k = 4** for the selected attributes. However:

- If an adversary knows the target is in group 20–29/North, **75%** of records in that group carry the label "Influenza".
- If they know the person is in group 30–49/South, **75%** carry the label "Diabetes".
- Across the entire dataset, each label has 4/8 records, or **50%**. Thus group knowledge raises the dominant label's probability from **50% to 75%** in this example.

This is **attribute inference risk**, even though no row is unique across the two generalized quasi-identifiers. When additional linkage sources exist, assumptions about k may also fail to reflect the real context.

**Distinguishing outputs:** the two-row summary table above is not itself a record-level table; the example uses those counts to show intra-group distribution. If only releasing the summary table, you must still inspect small cell sizes, multi-table combinations, update deltas, and additionally published attributes.

### 6.1. Illustrative Code Checking Equivalence Classes

The Python snippet below runs on those eight generalized **synthetic** records; it neither connects to nor processes real personal data.

```python
from collections import Counter, defaultdict

rows = [
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Cam cum"),
    ("20-29", "Bac", "Tieu duong"),
    ("30-49", "Nam", "Cam cum"),
    ("30-49", "Nam", "Tieu duong"),
    ("30-49", "Nam", "Tieu duong"),
    ("30-49", "Nam", "Tieu duong"),
]

groups = defaultdict(list)
for age_band, region, sensitive_value in rows:
    groups[(age_band, region)].append(sensitive_value)

for group, values in sorted(groups.items()):
    frequencies = Counter(values)
    print(
        group,
        "k =", len(values),
        "distinct sensitive values =", len(frequencies),
        "largest sensitive share =", max(frequencies.values()) / len(values),
    )

print("minimum k =", min(len(values) for values in groups.values()))
```

Expected output: each group has **k = 4**, **2 distinct sensitive labels**, and a dominant label share of **0.75**; the dataset's minimum k is **4**. Distinct label count is merely a simple diversity check, **insufficient to claim compliance with every l-diversity definition** or certify anonymity.

For real evaluations, vary assumptions about auxiliary data, sample rare groups, test cross-period linkage, and document whatever the metric fails to cover.

## 7. Specific Verification for Pseudonymization

Pseudonymization reduces direct identifier exposure, yet does not inherently eliminate identifiability. A table bearing `customer_token` may still reveal the journey, purchase frequency, or medical profile of the same person.

At minimum, verify:

1. **Separation of additional information:** are mapping tables or token-generation secrets genuinely separated from the analytics set, access-restricted, and access-monitored?
2. **Code generation mechanism:** are codes guessable, enumerable, or brute-forceable from a small input space? Direct hashing of emails or phone numbers is typically insufficient against guessing.
3. **Cross-source linkability:** does the token stay identical across multiple customers, exports, or organizations? Persistent codes support longitudinal analysis while increasing linkability.
4. **Re-identification permissions:** who can recover identities, for what purpose, under what approvals, and are there logs and anomaly reviews?
5. **Operational leakage:** do logs, monitoring systems, backups, pipelines, or reports inadvertently store tokens alongside identities?
6. **Retention and deletion:** how are mapping destruction policies, backups, token lifecycles, and data subject rights requests handled?

A design may use **HMAC with a separately managed secret key** to generate persistent tokens for an authorized purpose; however, tokens can still link records, and anyone holding the key can recompute codes. This is a pseudonymization control requiring supplementary safeguards, not proof that data is anonymous. Unkeyed hashing, reversible encryption, or dropping names do not automatically create anonymity.

## 8. Testing Aggregated Data, Statistics, and Model Outputs

Data without individual rows can still leak information.

**Differencing query example:** one report gives total patients in a ward; the next report filters "excluding people in occupation group X". If only one person belongs to occupation group X, subtracting the two results can reveal that person's value. Checking a single query in isolation is insufficient: you must test **query combinations** and publication history.

Selectable controls depending on the case include minimum cell thresholds, rounding/coarsening, grouping restrictions, query throttling, delayed updates, or **differential privacy** mechanisms where appropriate. Evaluate both utility and disclosure risk from repeated exports. Using differential privacy requires specifying the unit of protection (record or individual), contribution bounds, parameters, noise mechanism, and cumulative privacy budget; adding arbitrary noise alone does not provide that guarantee.

For machine learning models, also consider training-set membership inference risk and memorization of rare patterns. Model outputs are likewise a **release channel** that must be evaluated independently of input files.

## 9. Evidence Record and Approval Conditions

A verification record can use the following structure:

| Record Item | Minimum Content |
|---|---|
| **Purpose and data** | Processing problem, lawful basis, minimal data scope, version, owner, retention limit. |
| **Release scope** | Recipients, granularity, storage location, download/export ability, access rights, usage restrictions. |
| **Adversary model** | Capabilities, assumed auxiliary sources, attack types evaluated, untested assumptions. |
| **Transformations** | Dropped fields, generalized fields, coding algorithms, keys/mappings, technical and operational controls. |
| **Before/after results** | Metrics, sample sets, calculation methods, high-risk subgroups, linkage/inference simulation results, error, and limitations. |
| **Residual risk** | Threats, likelihood, severity, potentially affected subjects, and compensating controls. |
| **Utility** | Degree of purpose fulfillment, distortion of key results, and impact on low-data groups. |
| **Decision** | Approver, date, status, authorized sharing scope, and mandatory conditions. |
| **Re-assessment** | Timeline, triggering events, accountable person, escalation path if new risks emerge. |

Events that should trigger re-assessment: adding data sources, changing recipients or purposes, expanding download rights, publishing extra editions, discovering new auxiliary sources, losing keys/mappings, increased linkage power due to technology, or regulatory changes.

**Release stop criteria:** presence of an uncontrolled reasonable identification path, missing sharing authority, tests showing high harm potential, missing critical evidence, or unimplemented protective conditions. For data that remains personal data, obligations regarding transparency, data subject rights, sharing governance, retention, and deletion continue to apply under the organization's legal context.

## 10. Common Erroneous Conclusions

| Hasty Conclusion | Problem | How to Fix |
|---|---|---|
| "Names were removed so no one can tell who it is." | Age + region + timestamp can pinpoint an individual. | Inspect quasi-identifiers and auxiliary data. |
| "IDs were hashed, data is anonymous." | Hashes can be guessed; persistent IDs still link behaviors. | Check input domain, key protection, and linkability. |
| "Achieving k = 4 is safe." | Groups can still leak sensitive attributes; k depends on chosen attributes. | Measure attribute inference, inspect distributions, test auxiliary sources. |
| "No re-identification happened in this test." | Test sets, tools, and auxiliary sources may have been insufficient. | Document limitations and re-test when data/context changes. |
| "Only aggregated metrics are exported so there is no risk." | Small cells and differencing queries can expose information. | Test query combinations and multiple releases. |
| "Average risk dropped so everyone is safe." | Rare groups may face far higher risk than the rest. | Report small groups separately and assess severity of consequences. |
| "Once transformed, it can be used for other purposes." | Purpose, usage rights, and legal obligations may still restrict processing. | Re-verify purpose, minimization, and sharing conditions. |

## 11. Self-check Scenarios

**Scenario A.** A partner receives a table containing random customer codes, purchase timestamps accurate to the second, and store codes. There are no names. The partner also holds payment logs recording timestamps and stores. Can the table be called anonymous?

*Suggested answer:* There is no basis to do so. Timestamps and stores can serve as join keys to payment logs. Test linkage in an authorized environment, measure precision/recall, inspect rare groups, then consider bucketing timestamps, restricting fields, or changing the sharing mechanism.

**Scenario B.** An analytics team generalizes age and district, measuring k = 5. Every equivalence class shares the exact same medical condition. Is the data sufficiently safe?

*Suggested answer:* No. Knowing someone belongs to a group allows inferring their medical condition with very high confidence. Inspect sensitive attributes within each group, alter grouping granularity, or release less detailed outputs.

**Scenario C.** A statistical table was previously approved for internal use. Now the team wants to publish the same table on a website and update it weekly. Can the old assessment result be reused?

*Suggested answer:* Insufficient. Adversaries, recipient scope, and the ability to combine multiple versions have changed. You must update the risk model, check cross-period differencing, re-evaluate release conditions, and record new approval evidence.

## 12. Implementation Takeaways

**"Data has reduced risk" is a conditional, evidence-backed conclusion.** It must specify reduced relative to which baseline, for which adversary, under which tests, what residual harm remains, and which usage scope is approved. Pseudonymization, anonymization, access control, retention limits, and transparency are all coordinated components of privacy governance across the data lifecycle.

### Further Reading Guidance

- **NIST SP 800-188 — De-Identifying Government Datasets:** process for identifying and managing risks during de-identification.
- **ISO/IEC 20889 — Privacy enhancing data de-identification terminology and classification of techniques:** terminology and taxonomy of de-identification techniques.
- **GDPR, Article 4(5), Article 25, and Recital 26:** concepts of pseudonymization, data protection by design, and assessing identifiability in context; legal applicability depends on jurisdiction.

These documents serve as methodological references. Implementation decisions must still rely on real-world risks, applicable legal requirements, and organizational data governance processes.
