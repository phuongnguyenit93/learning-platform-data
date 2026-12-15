# Re-identification Risks in Pseudonymization and Anonymization

> **Chapter:** Pseudonymization and Anonymization  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy throughout the personal data lifecycle, from purpose specification, collection minimization, transparent notice, and exercising data subject rights to sharing, retention, deletion, and privacy impact assessments.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

- Explain what **re-identification** is and why removing names, replacing identifiers, or masking certain data fields is not enough to guarantee anonymity.
- Distinguish between **pseudonymized** data and **anonymized** data, particularly regarding the ability to link back to an individual.
- Recognize common attack vectors: dataset linkage, singling out an individual in a crowd, attribute inference, membership inference, and differencing attacks via repeated queries.
- Assess risk based on the data, publication context, recipient capabilities, and auxiliary data sources; select appropriate mitigation measures.
- Integrate re-identification risk assessment into Privacy by Design and decisions across data collection, analytics, sharing, retention, and deletion.

## 2. Core Concept: Removing Names Does Not Mean Unidentifiable

**Re-identification** is the process of identifying or linking a record whose identity was concealed back to a specific individual, through the record itself, other records, additional information, or combining multiple sources. An attacker does not necessarily have to recover a full name: merely distinguishing a person, linking that person's records across multiple appearances, or inferring sensitive personal information can already create privacy risks.

Three types of fields commonly found in a dataset:

| Information Type | Illustrative Examples | Risk |
|---|---|---|
| **Direct identifier** | Full name, email, phone number, identification number | Can typically identify an individual immediately upon inspection. |
| **Indirect identifier / quasi-identifier** | Age group, residential area, occupation, timestamp, travel route | Each field alone may look ordinary, but combining multiple fields can narrow down to exactly one person. |
| **Attributes requiring protection** | Health information, financial status, performance evaluations, service usage behavior | May be inferred once a record is linked to a person. |

Two techniques must be understood differently:

- **Pseudonymization:** Replacing identifying information with a code, token, or alternative identifier; linking data back to a specific person requires additional information managed separately. For example, an analytics table uses code `KH-482` while the mapping table between codes and customers resides in another system. The data typically **remains personal data** because the ability to link or identify may still exist.
- **Anonymization:** Processing data so that the relevant individual can no longer be identified by means reasonably likely to be used, taking into account both context and the availability of auxiliary information. This is **an outcome that must be evaluated**, not a label that can simply be attached after a single technical operation.

Under the GDPR approach (Article 4(5) and Recital 26), pseudonymized data may still fall within the scope of personal data; assessing identifiability must consider the means reasonably likely to be used by the controller or another person, including cost, time, available technology, and technological developments. In practical application, the laws in force at the place of data processing must be verified.

**Key takeaway:** Having no "full name" column only shows that **one direct identifier was removed**; it does not prove that a person cannot be re-identified.

## 3. Example: A Table "Without Names" Still Reveals Participants

Suppose a product research team wants to share user feedback. Names, emails, and phone numbers have been removed; the following data is strictly a **fictional scenario**:

| Record ID | Age Group | Region | Participation Week | Feedback Topic |
|---|---|---|---|---|
| R-101 | 25–29 | A | 40 | Financial hardship |
| R-102 | 30–34 | A | 40 | Service quality |
| R-103 | 25–29 | B | 41 | Health |
| R-104 | 40–44 | A | 41 | Service quality |
| R-105 | 30–34 | B | 42 | Financial hardship |

In this small table, each row's combination of **age group + region + participation week** appears only once. If an outsider knows their colleague is aged 25–29, lives in region B, and publicly mentioned taking part in the survey in week 41, they can link that person to R-103 and infer the feedback topic "Health".

Issues arise even though no one possesses a mapping table from R-103 to full names:

1. **Uniqueness:** A distinctive combination makes a single row stand out.
2. **Auxiliary data:** Social media posts, event rosters, public records, or leaked data can supply additional clues.
3. **Attribute disclosure:** After linking the record, an outsider learns or infers information the individual did not intend to make public.
4. **Changing context:** A table currently considered low-risk can become dangerous when new auxiliary data sources emerge.

This example only illustrates the mechanism; in practice, the certainty of linkage also depends on auxiliary data quality, population size, data noise/error, and access permissions.

## 4. Pathways Leading to Re-identification

| Mechanism | How It Happens | Indicators to Check |
|---|---|---|
| **Linkage attack** | Joining shared fields across two or more datasets: region, time, age, device, activity history. | Fields overlapping with public data, partner data, or other internal datasets. |
| **Singling out** | A rare combination identifies a unique row or activity sequence, even without knowing the real name. | Groups with very few records; exposure of routes, time series, or rare events. |
| **Attribute inference** | Inferring undisclosed information from a group or linked relationship. | All records in a group share the same sensitive attribute. |
| **Membership inference** | Deducing whether a person is present in a training dataset, survey, or customer list. | Belonging to the dataset itself reveals something private, such as participating in a specialized program. |
| **Differencing** | Comparing outputs of two queries or two report versions that differ by only one person or a small group. | Flexible filtering allowed, repeated exports permitted, or comparing multiple reports with overlapping groups. |
| **Longitudinal linkage** | Tracking a persistent code, location trace, or timestamps across multiple periods to connect records. | A single pseudonym reused long-term across multiple products or multiple partners. |
| **Leakage from models and synthetic data** | A machine learning model or synthetic data inadvertently memorizes and reproduces rare examples. | Highly detailed outputs; ability to query the model repeatedly; lack of leakage testing. |

Mechanisms can be combined. For instance, an attacker singles out a very rare travel sequence, cross-references public work hours, and infers the locations that person visited.

### 4.1. Risks from Hashes and Tokens

Suppose a system replaces emails with **SHA-256(email)**. Emails can often be guessed from common lists or public data. Others can hash candidate emails to compare, so plain hashing **is not equivalent to anonymization**. If the same hash value appears across multiple datasets, it also acts as a join key linking those datasets.

Random tokens or codes generated with HMAC using a secret key can reduce guessing risk compared to direct hashing, but still require controls over the mapping table or key, access permissions, and linkability. If a token remains fixed across multiple shares, the recipient can build a longitudinal profile even without knowing the individual's name.

### 4.2. Risks from Aggregated Reports

Having no record-level data does not guarantee safety either. For example, Report A states that 12 people in a department use a service; Report B states 11 people when excluding a specific job role. If other conditions remain unchanged, the difference between the two reports can reveal information about the 12th person.

A rule like "do not display cells with fewer than 5 people" is only one layer of protection: multiple tables with row/column totals and overlapping filters can still expose small cells. You must evaluate the **combination of outputs**, query permissions, and publication frequency.

## 5. Risk Assessment: Looking at Potential Attackers and What They Know

Re-identification risk is not a static property of a dataset. The same dataset can carry vastly different risks when placed in a controlled internal environment, shared with a vendor, or uploaded publicly to the Internet.

A practical assessment needs to answer:

1. **What is the purpose?** Are only overall trends needed, or is tracking individuals across periods genuinely required?
2. **Who receives the data?** Authorized internal staff, contracted partners, independent researchers, or the general public?
3. **Who might possess additional information?** Administrators holding the mapping table, partners with customer data, parties with public data, or people within a small community.
4. **What can be combined?** Persistent keys, exact timestamps, granular locations, rare categories, system logs, file metadata.
5. **What is disclosed if linkage succeeds?** Dataset membership, sensitive information, ability to track behavior, discrimination, or reputational harm.
6. **How do attack opportunities change?** Newly published data, smaller populations, better analytical tools, additional releases over time.

A working model **Risk = Likelihood × Impact** can be used for discussion and prioritization, but this is only a qualitative evaluation framework; it does not produce an exact probability or certify data as "anonymized".

| Sharing Environment | Example | Considerations Required |
|---|---|---|
| Internal, few authorized users | Operational analytics with pseudonyms | Separate mapping table, access controls, access logs, restrict linkage beyond intended purpose. |
| Contracted partner | Vendor computing statistics | Minimize data fields, contractual restrictions on use/onward sharing, access and output controls. |
| Public report | Internet dashboard | Higher risk of linkage with external sources; requires aggregation, small-cell suppression, and overlap assessment across releases. |
| Publicly downloadable data | Record-level research file | Very hard to recall after release; requires thorough pre-release assessment and consideration of less-disclosive alternatives. |

## 6. Measurement Techniques: Useful but No Single Absolute Safety Threshold

### 6.1. k-anonymity and Uniqueness

Let **Q** be the chosen set of quasi-identifiers (e.g., age group, region, week). Records sharing the same values for Q form an *equivalence class*. A dataset satisfies **k-anonymity** with respect to Q if every equivalence class contains at least k records.

\[
k(x)=\left|\{r\in D:Q(r)=Q(x)\}\right|
\]

If k(x) = 1, record x is **unique with respect to fields Q** in the dataset under consideration. In the Section 3 example, every record has k(x) = 1.

SQL can be used to find small groups in data **before export**:

~~~sql
WITH nhom AS (
    SELECT
        age_band,
        area,
        activity_week,
        COUNT(*) AS group_size
    FROM survey_export
    GROUP BY age_band, area, activity_week
)
SELECT age_band, area, activity_week, group_size
FROM nhom
WHERE group_size < 5
ORDER BY group_size ASC;
~~~

The number **5** here is merely an **illustrative review threshold**, not a legal standard or a guarantee against re-identification. Choosing Q, accounting for external population distribution, the power of auxiliary sources, and release format matter just as much as the value of k. Moreover, k-anonymity **does not guarantee** protection against attribute inference: all 10 people in a group could share the exact same sensitive outcome.

### 6.2. l-diversity and t-closeness

- **l-diversity** requires sufficient diversity of the protected attribute within each equivalence class. It helps address cases where a group contains multiple people who all share the same sensitive attribute. Different definitions of l-diversity vary in how they measure diversity and carry their own limitations.
- **t-closeness** controls the distance between the distribution of a sensitive attribute within each group and its distribution across the entire dataset. This technique aims to limit disclosure via sharp distributional differences, though an appropriate distance metric and threshold parameter must be chosen.

Neither fully resolves risks over time series, unforeseen auxiliary data, or overlapping data exports.

### 6.3. Differential Privacy

Differential privacy is a **conditional mathematical guarantee** on how much an output changes when one individual's data is added or removed, under a defined neighboring relation between datasets. It is typically implemented via controlled randomization mechanisms and **privacy budget** management (e.g., parameter epsilon). A lower epsilon generally provides stronger protection within the same setup, though it may reduce statistical accuracy.

Differential privacy is well-suited for many statistical publication or model training tasks, but **does not automatically guarantee safety** if parameters are chosen arbitrarily, too many queries are published, or outputs are combined with unprotected releases. You must understand the unit of protection (person, account, or event), how budget accumulates across releases, and data outside the mechanism's scope.

### 6.4. Conclusion on Using Metrics

Measuring k-anonymity, l-diversity, t-closeness, or applying differential privacy serves as **supporting evidence for decisions**, not a substitute for context analysis, impact assessment, access governance, and output review. No universal value of k or epsilon suffices to declare every dataset "anonymous".

## 7. Reducing Risk with Privacy by Design

Choose safeguards at design time, because once data is shared publicly it is very difficult to retract.

| Measure | When to Apply | Limitations or Notes |
|---|---|---|
| **Data minimization** | Right when defining purpose and forms | If only monthly totals are needed, do not collect per-second timestamps or exact GPS coordinates. |
| **Aggregation** | Trend reports, dashboards | Must prevent small cells, query differencing, and cross-report combinations. |
| **Generalization** | Record-level data for statistics | Replace exact age with age band, detailed address with broad region, timestamp with week/month; re-evaluate rare combinations. |
| **Suppression / top-coding** | Records or categories that could single out a person | May lose analytical signal and introduce sample bias; revealing which rows were removed can itself leak information. |
| **Tokenization, keyed pseudonyms** | When linking records across authorized workflows is needed | Separate keys/mapping tables, enforce access controls, rotate when appropriate; persistent codes still allow tracking. |
| **Controlled statistical noise** | Statistical releases, query results | Design for accuracy and risk; consider differential privacy when appropriate. |
| **Synthetic data** | Testing, demos, certain research | Can memorize or copy rare records; must test for leakage and not assume anonymity by default. |
| **Access and sharing controls** | Pseudonymized data, partners, and analytics environments | Reduces exploitation opportunity; does not by itself turn data into anonymous data. |
| **Retention limits and deletion** | When purpose is fulfilled or retention period expires | Handle exports, copies, logs, and backups per policy; govern data already shared with recipients. |

### 7.1. Data Usage Decision Flowchart

~~~mermaid
flowchart TD
    A["Define purpose, lawful basis, and minimal data"] --> B{"Is individual-level data needed?"}
    B -->|No| C["Aggregation or statistical outputs"]
    B -->|Yes| D["Pseudonymization; separate additional information"]
    C --> E["Check small cells, overlapping queries, auxiliary data"]
    D --> F["Restrict fields, access permissions, retention period"]
    E --> G{"Does re-identification risk assessment pass?"}
    F --> G
    G -->|No| H["Reduce granularity / change sharing method / halt release"]
    H --> E
    G -->|Yes| I["Approve per purpose and context"]
    I --> J["Monitor and re-assess when data or recipients change"]
~~~

This diagram only illustrates a decision-making process. The "pass" branch is an assessment outcome based on organizational criteria and risk appetite, **not an absolute proof that re-identification is impossible**.

### 7.2. Specifically for Pseudonymized Data

Treat mapping tables, token keys, HMAC keys, and data-joining permissions as sensitive assets. Minimum controls typically include separating the system storing additional information, restricting authorized personnel, key management, logging, defining legitimate re-linking workflows, and reviewing partner access. Pseudonyms are not a way to evade transparency obligations, data subject rights, or retention rules applicable to personal data.

### 7.3. Specifically for Data Intended for Public Release

Do not evaluate only the current file. Consider **previously published files**, dashboard filters, easily searchable public sources, periodic releases, and the fact that the public can copy data indefinitely. If record-level publication is unnecessary, prefer aggregated reports, controlled-access environments, or risk-bounded query mechanisms.

## 8. Pre-sharing or Pre-publication Assessment Process

A practical process can follow eight steps:

1. **Define purpose and unit of protection.** What decision does the data support? Are we protecting a person, an account, or an event? Confirm the processing basis and notice obligations.
2. **Inventory data and transfer flows.** List direct, quasi-identifying, and sensitive fields; where additional information resides; which people and systems have access; including exports and metadata.
3. **Describe adversary scenarios.** Legitimate recipients misusing data, staff with broad permissions, outsiders with public sources, users querying reports repeatedly.
4. **Identify linkage paths.** Check rare quasi-identifier combinations, persistent keys, exact locations and timestamps, cross-period relationships, sensitive variables, row/column totals.
5. **Assess likelihood and impact.** Consider reasonably accessible auxiliary data, reasonable adversary cost and skill, impact on individuals, and how long the data remains useful.
6. **Design and test safeguards.** Drop fields, aggregate, coarsen time/location, suppress rare groups, use outputs with appropriate statistical guarantees, or restrict access location.
7. **Document and approve.** Record assumptions, data version, assessment method, residual risk, controls, accountable owner, and release conditions. If processing is likely to result in high risk, determine whether a privacy/data protection impact assessment is required under applicable regulations.
8. **Monitor and re-assess.** Perform when adding fields, changing partners, releasing the next edition, new auxiliary sources appear, or technology evolves. Periodically audit access permissions, retention periods, and deletion.

**Stop decision:** If residual risk cannot be demonstrated to be appropriate for the purpose and context, do not release under the proposed plan. Substitute aggregated metrics, controlled-environment access, or narrow the recipient scope.

## 9. Applied Scenario: Sharing Research Metrics with a Partner

A company wants to analyze service churn rate by region, age group, and month of usage. The initial proposal sends the partner a person-level table containing hashed customer IDs, exact registration dates, detailed postal codes, individual transaction histories, and churn status.

**Risk analysis:**

- Hashes derived from emails can be guessed using candidate email lists; persistent codes can also be linked with other datasets.
- Registration date, locality, and transaction behavior form very rare combinations; history across multiple months may suffice to distinguish an individual.
- If the partner holds its own customer dataset, it can attempt to match features or usage frequency.
- Churn status could be inferred from a very small group, even after removing identifier columns.

**Option better aligned with the purpose:** First consider sending an aggregated table by **broad age band × broad region × month**, combined with small-cell suppression thresholds and cross-table inference checks. If person-level predictive modeling is needed, clarify processing conditions and share only strictly necessary features inside a controlled environment; use separately managed tokens and restrict access/re-linking capability. Re-evaluate model outputs before export.

**Decision point:** The purpose of "understanding churn trends by group" does not inherently require the recipient to have enough transaction history to distinguish individual customers.

## 10. Integration Across the Entire Data Lifecycle

| Stage | Re-identification Risk Reduction Decision |
|---|---|
| **Purpose specification and notice** | Clearly state why processing is needed, which fields are necessary, with whom data will be shared, and the required level of granularity. |
| **Collection** | Avoid keeping detailed identifiers, locations, and timestamps when the purpose does not require them; use value buckets where appropriate. |
| **Storage and processing** | Separate mapping tables, keys, and analytics environments; restrict privileges, log access, and limit copying. |
| **Analytics and model training** | Review risks from rare features, model memorization, and joins across data sources. |
| **Sharing / publication** | Check linkage attacks, small cells, query differencing, release history, and whether recipients hold auxiliary data. |
| **Retention and deletion** | Set retention periods for source data, pseudonymized data, mapping tables, exports, and backups; track recipient obligations. |
| **Exercising data subject rights** | Define how to locate relevant data while legitimate re-linking remains possible; do not assume pseudonymized data falls outside rights scope. |
| **Impact assessment and auditing** | Maintain evidence of residual risk assessments, dataset changes, assumptions, and approval accountability. |

## 11. Misconceptions to Avoid

- **"Names and emails were removed, so the data is anonymous."** False: combinations of quasi-identifiers can still be unique or joined with other sources.
- **"Using hashes is safe."** False: predictable values can be brute-forced/dictionary-checked; persistent hashes create cross-system linkage.
- **"Groups of at least 5 people cannot leak data."** False: group size alone does not prevent attribute inference, report differencing, or auxiliary source linkage.
- **"Aggregated data and synthetic data are always harmless."** False: granular outputs, repeated queries, or examples memorized by a model can still disclose information.
- **"You only need to assess once before sharing."** False: recipients, public data, technology, and subsequent releases alter the risk.
- **"Pseudonymization ends privacy responsibilities."** False: when data can still be linked back to an individual, obligations applicable to personal data must still be examined and fulfilled.

## 12. Pre-approval Checklist

- [ ] Purpose of use is defined; every retained field is justified.
- [ ] Direct identifiers, quasi-identifiers, and protected attributes have been classified.
- [ ] Rare combinations, auxiliary data sources, and history of prior shares/releases have been considered.
- [ ] Relevant linkage, singling-out, attribute inference, and query differencing scenarios have been tested.
- [ ] Technical and governance safeguards match the recipient and how they access the data.
- [ ] Keys/mapping tables and re-linking permissions are controlled if pseudonymization is used.
- [ ] Residual risk, potential impact on individuals, and release conditions have been evaluated.
- [ ] Approver, retention period, deletion plan, and re-assessment schedule have been documented.

## 13. Key Takeaways

**Re-identification risk lies in the ability to link data to people in a specific context**, not merely whether a file still contains full names. Pseudonymization helps limit direct identification when properly designed and governed, but typically still requires protection as personal data. Anonymization requires evaluating singling out, linkability, and inference using means reasonably likely to be used. A sound privacy program minimizes data from the start, verifies before release, and re-evaluates throughout the data lifecycle.

### Guiding References

- **Regulation (EU) 2016/679 (GDPR)**, Article 4(1), Article 4(5), and Recital 26: concepts of personal data, pseudonymization, and factors to consider when assessing identifiability. https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **Article 29 Data Protection Working Party, Opinion 05/2014 on Anonymisation Techniques (WP216):** analysis of *singling out*, *linkability*, *inference* criteria and limitations of anonymization techniques.
- **NIST Special Publication 800-188, De-Identifying Government Datasets:** methodology and risk management for de-identifying and sharing datasets. https://doi.org/10.6028/NIST.SP.800-188

These documents serve as conceptual and methodological references; practical application must be checked against legal obligations currently in force in the relevant jurisdiction and industry.
