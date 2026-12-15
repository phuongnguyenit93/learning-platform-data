# Data anonymization

## 1. Goal of data anonymization in security requirements

Data anonymization aims to provide useful data for a defined purpose while reducing the ability to identify individuals to an acceptable level within the usage context. Conclusions about identifiability must consider the provided data, auxiliary information, who can access it, and how the data is used.

For example, a product team wants to know customer age distribution by region. That business requirement can be met with aggregated statistics; the team does not necessarily need individual transaction records, exact birth dates, and location histories.

In the security requirements module, the output should be a specification answering:

- What purpose does the data serve, for which recipients, and through what access form?
- Which attributes or attribute combinations could expose an individual?
- What extra information might an attacker know, and what impact could occur?
- How do transformations, access limits, and release controls address those risks?
- What evidence is sufficient to accept a data release, and what triggers re-evaluation?

NIST SP 800-188 situates de-identification in relation to intended use, sharing models, and disclosure risk assessment. It serves as a reference for building requirements, not an automatic certification for a dataset. See [NIST SP 800-188 — De-Identifying Government Datasets](https://csrc.nist.gov/pubs/sp/800/188/final).

A goal like “remove all personal information” is usually too vague to implement. One must know the rules for names, addresses, linking keys, free-form content, metadata, and attribute combinations, along with checks run on the actual data to be released.

## 2. Concepts that must be distinguished

| Concept | Design meaning | Limits to record in requirements |
|---|---|---|
| De-identification | Processes that remove or reduce linkage between data and subjects | Must state protection level and context; label does not prove anonymization goal is met |
| Anonymization | Aims at output with no remaining unacceptable identifiability in evaluated context | Must consider auxiliary sources, other releases, and changes over time |
| Pseudonymization | Replaces identifiers with aliases or codes, often retaining linkability via extra info | Stable codes, mapping tables, keys, or remaining attributes can aid identification |
| Masking | Hides or alters presentation of part of data | Must distinguish UI masking from exported-data transformation |
| Encryption | Protects content with keys, allowing recovery by authorized parties | Parties able to decrypt still access original data; must manage keys and permissions |
| Aggregation | Turns detailed records into group statistics | Small groups, subtotals, and combined queries can still leak info |

A screen displaying `ng***@example.test` might still return the full email in the API response. Checking screenshots does not prove exported data was transformed.

Similarly, replacing `customerId` with a stable UUID can satisfy pseudonymization and record linking. It does not address residual traces like rare transaction histories or combinations of time, location, and occupation.

This lesson uses these concepts to specify technical controls. Determining legal obligations requires consulting the project's applicable scope; never infer legal conclusions solely from algorithm or column names.

## 3. Survey data before selecting techniques

### 3.1. Identify attribute roles

| Role | Examples | Questions to ask |
|---|---|---|
| Direct identifiers | Full name, personal email, phone number, government ID | Needed at all? Present in nested fields or free text? |
| Quasi-identifiers | Age, residential area, job title, event timestamp | Combined with each other or external sources, do they single out someone? |
| Protected attributes | Income, employee feedback, health info, purchase behavior | What can recipients infer about an individual or group? |
| Linking keys | Account ID, device ID, stable alias | Can they join multiple datasets or reporting periods? |
| Other content and metadata | Notes, filenames, photo coordinates, file paths, hidden sheets | Do they contain identifying info outside the main schema? |

Roles are not mutually exclusive. A sensitive attribute can also act as a quasi-identifier when its value is rare and known from another source. Classification must reflect context, not just data types.

### 3.2. Cover data actually leaving the boundary

Consider a data package containing a CSV, a description file, and an error report. The CSV drops user names, yet the error report still holds raw input rows. The error channel undermines the whole package's protection goal.

The survey must document:

- Tables, nested JSON, foreign keys, time series, and records per individual.
- Free-text fields, attachments, images, audio, or location data if present.
- Headers, filenames, secondary sheets, comments, document properties, and auxiliary files.
- Temp files, staging, caches, logs, traces, backups, and recipient storage.
- Prior releases linkable to the new output.

Schema changes must be security-relevant events. A new column like `freeTextReason` must not flow automatically through the pipeline just because older columns were once approved.

## 4. Threat model: what can recipients learn?

Three helpful questions are whether someone can single out a person, link multiple records about that person, or infer protected attributes. The ICO highlights singling out and linkability in contextual identifiability assessments. See [ICO — How do we ensure anonymisation is effective?](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective/).

| Threat scenario | Information attacker may hold | Outcome to prevent or limit |
|---|---|---|
| Attribute-based linkage | Public directories, occupation, and approximate age | Tying a row to a specific person |
| Rare pattern recognition | A known movement or transaction history | Identifying an individual despite missing names |
| Group attribute inference | Knowing a person belongs to a small group | Learning income or feedback without identifying the exact row |
| Multi-release differencing | Two reports with nearly identical cohorts | Computing values for the newly added or removed person |
| Auxiliary-info abuse | Mapping tables, keys, or raw-data access | Linking aliases back to original subjects |
| Membership inference | Target identity plus analytics output or model | Determining whether that person was in a sensitive set |

Specifications must bound assumptions: whether data is published publicly or to one partner, which auxiliary sources recipients hold, whether full downloads are allowed, and how many releases can be combined.

Assuming “the recipient only has this single file” requires justification. For instance, HR typically already knows employees' ages, departments, and job titles. An assessment ignoring that knowledge understates risk.

Access restrictions, contracts, and monitoring are safeguards for controlled sharing models. They do not prove the same data is suitable for public release.

## 5. Choose transformations by purpose and risk

### 5.1. Common techniques

| Technique | Constructed example | Trade-offs to verify |
|---|---|---|
| Attribute removal | Omit email from output | Remaining columns may still identify in combination |
| Generalization | Age 34 becomes 30–39; address becomes broad region | Reduces granularity; check attribute combinations after transform |
| Suppression | Omit overly small groups | May skew results; measure suppression rate and characteristics |
| Top/bottom coding | Collapse very high incomes into an open-ended bracket | Reduces outlier traces while losing tail distribution detail |
| Aggregation | Output only counts and rates per group | Check small groups, subtotals, and differencing |
| Perturbation (designed noise) | Publish statistics via a specified privacy mechanism | Define guarantees, contribution bounds, and acceptable error |
| Synthetic data | Generate test datasets from rules | Assess record memorization and source-data leakage if using trained models |

Transformations must fit the actual need. If only monthly distributions are needed, keeping millisecond timestamps adds unused detail.

### 5.2. Hashes and aliases require separate decisions

Hashing emails or phone numbers does not eliminate linkability. Someone with candidate lists can hash and match them, while a stable hash still lets records be joined. Public salts do not turn small input domains into unguessable secrets.

HMAC with a protected key can fit certain controlled pseudonymization designs. Requirements must then state who uses the key, alias scope, cross-system linkage, and key-compromise handling. Other record attributes still need evaluation.

If the purpose is longitudinal research tracking the same individual over time, stable aliases may be necessary. Document this as a linkability requirement and control it under the risk model rather than labeling data “anonymized” merely because names are gone.

## 6. Example of k-anonymity and limits of a single metric

### 6.1. Simulated dataset

Suppose an internal survey has six people, one record each. All data below is fabricated for illustration.

| Source ID | Age | District | Income level |
|---|---:|---|---|
| NV-01 | 34 | A1 | Low |
| NV-02 | 36 | A2 | Low |
| NV-03 | 38 | A3 | Low |
| NV-04 | 44 | B1 | Medium |
| NV-05 | 46 | B2 | High |
| NV-06 | 48 | B3 | Medium |

In the example, chosen quasi-identifiers are age and district. The release team drops source IDs, groups age into 10-year bands, and groups A1–A3 into region A and B1–B3 into region B:

| Age band | Region | Income level |
|---|---|---|
| 30–39 | A | Low |
| 30–39 | A | Low |
| 30–39 | A | Low |
| 40–49 | B | Medium |
| 40–49 | B | High |
| 40–49 | B | Medium |

On the stated quasi-identifiers, each combination appears three times. Thus the table meets k = 3 under this check. Row order is only for display; real systems must also check whether row order or metadata leaks links back to the source.

k-anonymity requires each group of records sharing values across selected quasi-identifiers to contain at least k records. Omitting a quasi-identifier makes the metric fail to reflect real risk.

### 6.2. Meeting k can still leak attributes

Someone knowing a 35-year-old colleague lives in region A and took the survey can infer “Low” income, because everyone in that group shares that value. They do not need to know which row belongs to the colleague.

l-diversity adds requirements on sensitive-attribute diversity within each group; specify the exact variant and calculation. By simple distinct-value count, group A has only one income value.

t-closeness considers distance between the sensitive-attribute distribution in a group and the overall reference distribution under a chosen metric. It targets a different issue than merely counting distinct values.

These models have limits against auxiliary knowledge and multi-release linkage. Explanations and references for k-anonymity, l-diversity, and t-closeness appear in [NIST SP 800-188, section 2.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-188.pdf).

Do not turn “group has 3 records” into “re-identification probability is at most 1/3” without stating the attack model and assumptions. If the dataset holds multiple events per person, three rows may not even represent three distinct individuals.

### 6.3. Pseudocode for a clearly scoped check

```text
Input:
    candidateRelease
    approvedQuasiIdentifiers
    approvedMinimumK

groups = groupBy(candidateRelease, approvedQuasiIdentifiers)

for each group:
    if group.rowCount < approvedMinimumK:
        rejectRelease("GROUP_TOO_SMALL")

continueWithOtherPrivacyAndUtilityChecks()
```

This pseudocode checks only group sizes on the supplied list. It does not discover all quasi-identifiers, check attribute inference, or prove data is anonymous.

## 7. Aggregate statistics, multiple releases, and differential privacy

### 7.1. A small cell can be deduced from totals

Consider a simulated report: group total income is 100 units, while the same group's total after excluding one person is 70. Knowing who was excluded lets the recipient compute 30 units for that person.

Suppressing one small cell is insufficient if remaining totals and groups allow recomputing that cell. Designs must examine row totals, column totals, intersecting groups, and multi-period reports.

For query services, requirements must state allowed filters, output history management, and overlapping query handling. Rate limits constrain throughput without providing mathematical privacy guarantees.

### 7.2. When using differential privacy

Differential privacy offers a mathematical guarantee for an output-release mechanism by bounding the effect of changing data belonging to a protected unit. Specify at least:

- Privacy unit: individual, event, or another unit; definition of neighboring datasets.
- Contribution bounds for that unit and the mechanism used.
- Epsilon, delta if applicable, total budget, and accounting across releases.
- Ensuring all release paths go through the mechanism; behavior when budget is exhausted.

Identical epsilon values with different privacy units or deltas do not produce directly comparable guarantees. Reference: [NIST SP 800-226 — Guidelines for Evaluating Differential Privacy Guarantees](https://csrc.nist.gov/pubs/sp/800/226/final).

Adding arbitrary noise to a CSV is insufficient to claim differential privacy. Likewise, running empirical tests a few times does not prove a mathematical guarantee; verify the mechanism's basis and that implementation assumptions hold.

## 8. Pipeline architecture and permission boundaries

An illustrative architecture for periodic exports:

```mermaid
flowchart LR
    A["Source data store"] --> B["Restricted processing zone"]
    B --> C["Transform per policy"]
    C --> D["Candidate output"]
    D --> E{"Check and release decision"}
    E -->|Pass| F["Shareable output store"]
    E -->|Fail| G["Block release"]
    H["Versioned schema and policy"] --> C
    H --> E
```

The processing zone still holds original data or identifiable intermediate data. Thus, workload authentication, read/write permissions, at-rest protection, logging, and data cleanup are required for the pipeline itself.

Architectural decisions to include in specifications:

- Transformation jobs read only needed sources; output recipients must not inherit source read permissions.
- Output stores receive only artifacts passing the decision step; in-flight or failed files never appear to recipients.
- Each artifact binds to a specific source snapshot, schema, policy, and check result.
- The released file must be the exact file verified; use digests and appropriate immutability to bind the two steps.
- Pseudonymization keys or mapping tables have separate permissions and never sit in shared packages.
- Logs record job ID, versions, and outcomes, avoiding logging rejected rows in full.
- When policy, schema, or checks are invalid, the pipeline blocks release and records an investigable event.

If linkability back to individuals must be maintained, specify which component holds auxiliary info and which permissions allow that operation. Moving a mapping table to another folder is not a permission boundary.

## 9. Specifying measurable and verifiable requirements

### 9.1. Context and illustrative thresholds

Suppose an enterprise wants to provide HR survey data to an internal analytics team quarterly. Each person has one record in the export. Source data includes employee ID, email, age, department, region, and income band.

The hypothetical project chooses:

- Keep only columns in the approved output schema; drop email, employee ID, and notes.
- Band age into 10-year intervals; rare departments must be grouped or suppressed per policy.
- Each group on approved quasi-identifiers has at least 10 individuals.
- Suppressed record rate does not exceed 5%.
- Absolute error of listed analytics rates does not exceed 2 percentage points on the agreed evaluation suite.
- Intermediate data is purged within 24 hours after job completion, with copy scope and verification described in operations design.

**These are illustrative choices, not standard-mandated anonymity guarantees.** Meeting k = 10 or utility bounds is insufficient to conclude safe release. Each release still requires assessing inference risk and combination with other data.

If privacy and utility requirements cannot both be met, block the export and adjust the design or usage need. Do not silently lower protection thresholds just to let the job finish.

### 9.2. Traceability matrix

Risk IDs below apply only to the survey example:

| Requirement ID | Risk | Mandatory behavior | Acceptance criteria |
|---|---|---|---|
| AN-01 | R1: direct identifiers leak into export | Output only allowlisted columns; block unhandled source schema changes | Adding nested email column in test data blocks job; output has no extra columns |
| AN-02 | R2: attribute combinations create small groups | Apply age, region, and department rules per policy; enforce minimum 10 individuals per group | Group-size report on final artifact; a 9-person group causes release rejection |
| AN-03 | R3: homogeneous groups reveal income | Check sensitive-attribute distributions and evaluate inference scenarios before release | Test set with uniform-income group is flagged and blocked until handled or valid risk decision |
| AN-04 | R4: free text or metadata carries identifiers | Omit notes and auxiliary metadata outside approved structure | Test data with identifiers in notes, filenames, and error bundles never reaches shared store |
| AN-05 | R5: recipient accesses source | Separate source, staging, and output permissions; authenticate users and workloads | Analytics-only identity is denied reading source, staging, or mapping tables |
| AN-06 | R6: combining periods increases identifiability | Record history of shared artifacts and assess overlap before new releases | Scenario adding a single person to a group is detected; blocked without policy-compliant handling |
| AN-07 | R7: transformation distorts analytics conclusions | Measure max 5% suppression and max 2 percentage-point error across approved metrics | Report per metric; exceeding any limit prevents automatic publication |
| AN-08 | R8: shared file differs from verified file | Bind released artifact to decided version and digest | Altering content after verification causes release step to reject |
| AN-09 | R9: logs and intermediate data retain raw values | Logs exclude source rows; purge intermediate data within 24h across defined scope | Error paths log no test emails; inspect temp-file lifecycle and copy configs |
| AN-10 | R10: new risk discovered while sharing continues | Support halting distribution, identifying affected artifacts, and triggering re-evaluation | Drill simulating new auxiliary source blocks distribution of affected versions with handling record |

Each requirement also needs an owner, architectural enforcement point, exception decision maker, and retained evidence. Those elements keep change control intact across the development lifecycle.

### 9.3. Illustrative acceptance criteria

```gherkin
Given export schema and policy are approved
And test data has a quasi-identifier group of 9 individuals
When the pipeline builds the candidate artifact
Then the AN-02 check result is FAIL
And the artifact does not appear in the shared store
And logs record only job ID, rule code, and permitted reconciliation info
```

Another check must cover post-verification modification:

```gherkin
Given artifact A has been verified and bound to digest H
When artifact contents are altered before the release step
Then the release step rejects due to digest mismatch
And recipients cannot access the altered copy
```

These are criteria for building project tests, not claims that a real system has passed them.

## 10. Verifying effectiveness and utility

A verification plan should combine multiple kinds of evidence:

1. **Structural checks:** allowlists, data types, nested fields, free text, and metadata.
2. **Transformation checks:** age boundaries, missing values, rare values, exceptions, and duplicate records.
3. **Model-specific checks:** quasi-identifier groups, sensitive-attribute distributions, or privacy-mechanism configs.
4. **Authorized linkage testing:** use auxiliary data within evaluation scope to test stated attack scenarios.
5. **Utility evaluation:** measure business statistics and examine disparate impact on small subgroups.
6. **System boundary checks:** source permissions, temp files, error paths, release gates, and job-failure behavior.
7. **Combined checks:** examine the new artifact alongside prior versions the same recipients already hold.

Failing to identify someone in one test proves only that test's result. Document auxiliary sources, attacker resources, strategy, coverage, and assessment limits. A “0% re-identification” number lacking those details can mislead.

Similarly, scanning and finding no emails does not prove data is safe. A distinctive activity history can contain zero strings resembling direct identifiers.

Utility must be evaluated relative to purpose. If suppression drops most employees of a small department, low company-wide error can mask severe bias. Communicate analytical limitations to data consumers without disclosing more about small groups.

## 11. Lifecycle, incidents, and synthetic data for testing

### 11.1. Track each release

Records for an artifact should include version ID, source snapshot, purpose, recipients, schema, policy, parameters, check results, release decision, and usage limits. Store only needed metadata; inspection records can themselves hold sensitive info.

Re-evaluate when adding columns, increasing granularity, adding recipients, changing purpose, publishing another period, or discovering new auxiliary sources affecting the threat model.

Restoring from backup must not return a stopped artifact to the distribution store. Release-decision status and current restrictions must reconcile before opening access.

### 11.2. When re-identification risk is discovered

Procedures must define who receives reports, who halts distribution, and who assesses impact. First scope affected artifacts, recipients, and auxiliary sources; then decide whether to re-transform, change sharing models, or retire use per project accountability.

Revoking download permissions stops future fetches. It does not guarantee deletion of copies others already downloaded, especially publicly published data. Therefore, choose release models carefully before sharing.

### 11.3. Synthetic data for development environments

If testing needs only valid schemas and business relationships, generate synthetic data from rules without copying real individuals. Requirements should state constraints to preserve such as foreign keys, date ranges, and edge cases.

If data-generation models train on personal sources, evaluate memorization, reconstruction, or training-set disclosure risks. The “synthetic” label does not exempt data from protection checks.

Test datasets must also avoid emails, phone numbers, or addresses that could accidentally match real people when capable of triggering outbound emails, SMS, or external integrations. Projects must use test identifiers and configure integration sinks accordingly.

## 12. Common specification mistakes

| Incomplete statement | What to add |
|---|---|
| “Delete names to anonymize” | List of direct identifiers, quasi-identifiers, auxiliary content, and external sources |
| “Hash all IDs” | Linkage purpose, guessing and joining risks, handling of auxiliary info |
| “Achieving k = 10 is safe” | Quasi-identifier set, record unit, inference risks, and other releases |
| “Export aggregate reports only” | Small groups, subtotals, filters, and differencing |
| “Add privacy noise” | Mechanism, privacy unit, parameters, budget, release paths, and utility |
| “Approved once” | Specific version, purpose, recipients, and re-evaluation triggers |
| “Deleting source data is enough” | Lifecycle of staging, logs, backups, output artifacts, and recipient copies |
| “Cannot be re-identified” | Assessment method, assumption scope, evidence, and conclusion limits |

Data anonymization specifications must connect **intended use → threat model → transformations and access controls → privacy and utility criteria → release decisions → re-evaluation**. This chain lets engineering produce data meeting analytical needs within defined, verifiable risk bounds.
