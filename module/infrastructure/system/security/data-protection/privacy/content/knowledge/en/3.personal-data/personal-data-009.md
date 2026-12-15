# Distinguishing Personal Data from Non-Personal Data

A system may store full names, account IDs, IP addresses, visit counts, total revenue, or server temperature readings. Among these fields, which are **personal data** and which are **non-personal data**? The answer does not depend solely on field names. It also depends on whether a person can be identified, directly or indirectly, when placing the data in its real-world processing context.

This lesson belongs to the **Personal Data** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Accurate classification is the first step to protecting privacy across the entire data lifecycle: defining purpose, minimizing collection, providing transparent notice, upholding data subject rights, applying *Privacy by Design*, governing sharing, retaining, deleting data, and conducting impact assessments.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the difference between personal data and non-personal data based on **linkability to an identifiable individual**.
2. Recognize forms of direct identification, indirect identification, behavioral, inferred, and person-related data.
3. Distinguish **pseudonymization**, **anonymization**, and **data aggregation**; understand why deleting names does not guarantee removing personal nature.
4. Evaluate borderline cases based on context, auxiliary data, re-identification potential, and who holds the data.
5. Propose appropriate data governance across product design, analytics, partner sharing, and deletion.

## 2. Two Core Concepts

### 2.1. What is personal data?

Under general privacy governance understanding, **personal data** is information relating to an **identified or identifiable individual**, directly or indirectly. A record can relate to a person even when it contains no full name.

Identifiability can arise from several sources:

- **Direct:** name paired with distinguishing info, ID number, personal email address.
- **Indirect:** account ID, device ID, cookie identifier, IP address, location data, or attribute combinations.
- **Through linkage:** a learner ID table can join to an employee roster, or a dataset can combine with public data.
- **Through inference:** behavior can be used to estimate preferences, circumstances, traits, or states of an individual.

For example, the data row \`learner_481 | completed | 2026-11-30\` contains no name. Yet if the platform holds a table linking \`learner_481\` to a learner's account, it remains data relating to an identifiable individual.

> **Practical principle:** Do not merely ask “Does this data row have a name or phone number?”. Ask “Can a person be determined, contacted, distinguished, or tracked from this data and other information reasonably usable alongside it?”.

Detailed legal definitions, special/sensitive categories, and corresponding obligations depend on country, sector, organizational role, and applicable regulations. This lesson provides an identification methodology to aid design and governance; in real-world practice, consult current applicable rules.

### 2.2. What is non-personal data?

**Non-personal data** is information not relating to an identified or identifiable individual in the evaluation context. Typical examples include temperature measured on an industrial machine not tied to a person, inventory count of a product, or data effectively anonymized to the point that individuals are no longer identifiable by reasonable means in the relevant context.

One should not conclude that data “without names” is naturally non-personal. Even statistical data can disclose information about people if groups are too small, contain rare attributes, or can combine with external sources.

### 2.3. Quick comparison table

| Criterion | Personal Data | Non-Personal Data |
| --- | --- | --- |
| Relation to a person | Relates to an identified or identifiable person. | Does not relate to an identifiable person in the evaluation context. |
| Direct identification | May exist, though not mandatory. | No applicable mechanism identifying individuals. |
| Indirect identification | Possible via IDs, traces, combinations, or inference. | Cannot be linked to individuals by reasonable identification means in context. |
| Examples | Learning account, transaction history tied to customer ID. | Available seats in a room, effectively anonymized statistics. |
| Design requirements | Must assess purpose, legal basis, transparency, individual rights, retention, sharing, and safeguards. | May still require security, trade secret protection, data quality, and other duties. |
| Potential for classification shift | Can become non-personal data after sufficiently effective anonymization. | Can become personal data when linked with new information. |

A dataset may **mix** personal and non-personal data. For example, a technical log table containing CPU, memory, and a user ID. One cannot treat the entire table as non-personal merely because most columns describe the system.

## 3. Commonly Misunderstood Data Types

### 3.1. Direct identification information

Full names, personal emails, ID document numbers, and certain account details are familiar identifying markers. However, names can collide; pinpointing a person often requires extra context. In classification, what matters is **the capability to determine a specific person** in the real situation, rather than claiming a single field is always sufficient or always insufficient.

### 3.2. Pseudonyms, internal codes, and online identifiers

Employee code \`EMP-071\`, learner code \`L-1094\`, device identifiers, and tracking cookies can link activities of the same person. They generally require treatment as personal data when linkable to an individual or capable of tracking them across interactions.

An IP address may be shared, dynamically assigned, or belong to a shared network; it does not always self-identify a person. Yet an IP combined with access timestamps, account logs, or other info can enable linking to an individual. Thus evaluate IP in **processing activity context**, not purely by the address format.

### 3.3. Behavioral, location, and device data

Repeated sequences of data can reveal far more than isolated events:

- Lesson access history can reflect study rhythm and topics of interest.
- Detailed location history can show residence or workplace.
- Device fingerprints (*device fingerprint*) can support re-recognizing users even without names.
- App usage times can expose daily routines when analyzed long-term.

Evaluating only a single data row risks missing **risks from event sequences and linkability**.

### 3.4. Inferred data and scores

An assessment like “at risk of dropping out”, creditworthiness score, interest segment, or purchase propensity can be personal data when attached to an identifiable person. They can still impact that person even though machine-generated and even if the prediction is inaccurate.

Do not equate **user-provided data** with **all personal data**. Observed, combined, or inferred data can also fall within scope.

### 3.5. Public data and work-related data

A work email formatted as \`first.last@company.example\` can still relate to a specific person. Publicly appearing personal profiles also do not automatically become non-personal data or fair game for every purpose.

Conversely, machine telemetry, aggregate revenue figures, or product SKUs are typically non-personal when no plausible link to individuals exists. Context still matters—for instance, **revenue of a single-person sole proprietorship** can relate directly to that individual.

### 3.6. Sensitive data and risk levels

Within personal data, certain types can lead to more severe consequences when misused or exposed, such as health data, biometrics, or deeply private info. Which categories qualify as “sensitive” and what heightened obligations apply depend on applicable law.

**Sensitivity is not the sole criterion for determining whether data is personal data.** Ordinary learning history can still be personal data even if not categorized as sensitive under every legal framework.

## 4. Classification Must Rely on Identifiability in Context

The key test is **identifiability or linkability to an individual**. Evaluation must weigh reasonable means likely to be used by relevant parties, including auxiliary data, cost, time, technology, and access scope. Not every extreme theoretical possibility carries equal weight, yet realistic linkage paths cannot be ignored.

### 4.1. Five classification questions

1. **Who or what is the data about?** Does it describe a device, an organization, or a person's behavior, traits, or decisions?
2. **Is direct identification possible?** Are there names, accounts, or identifiers tied to an individual?
3. **Is indirect identification possible?** Can join keys, logs, rare attributes, public data, or another source link it?
4. **Who has the capability to link?** What auxiliary info can the processing team, other departments, vendors, recipients, or others access?
5. **What if context changes?** Would sharing, adding data sources, upgrading tech, or increasing granularity change identifiability?

### 4.2. Preliminary decision flow

~~~mermaid
flowchart TD
    A["Inspect a field or dataset"] --> B{"Relates to an individual?"}
    B -- "No" --> C["Check contextual linkage risk"]
    B -- "Yes / Unclear" --> D{"Directly or indirectly identifiable?"}
    C --> E{"Are there sources or attributes enabling link to a person?"}
    E -- "Yes / Uncertain" --> D
    E -- "No, per sound assessment" --> F["May classify as non-personal; document rationale"]
    D -- "Yes / Reasonable risk not ruled out" --> G["Govern per personal data requirements"]
    D -- "No, identifiability evaluated" --> F
    G --> H["Re-assess when purpose, data, or recipients change"]
    F --> H
~~~

This is a **thinking framework**, not an algorithm replacing legal analysis. Uncertain cases should retain appropriate safeguards during verification rather than hastily receiving a “non-personal” label.

## 5. Pseudonymization, Anonymization, and Data Aggregation

These three techniques are often lumped together as “stripping personal info”, yet yield different outcomes.

### 5.1. Pseudonymization

Pseudonymization replaces directly identifying info with a code or separates identifying info from operational datasets. Example:

~~~text
Accounts table (kept separate, strictly authorized):
learner_id    full_name
L-842         Nguyen A

Progress table:
learner_id    lesson_id    completed
L-842         PD-009       true
~~~

The progress table has no names yet can still join to the accounts table. **Pseudonymization lowers identity exposure risk; data usually remains personal data** if linkable back.

Hash functions (*hash*) also do not guarantee anonymity. If emails are hashed in a guessable or deterministically matchable way, parties holding auxiliary data can re-identify them. Effectiveness depends on technical design, key/secret management, and realistic attack capabilities.

### 5.2. Anonymization

Anonymization processes information so it can no longer be attached to an identifiable individual by reasonable means in the evaluation context. Achieving this requires careful review: stripping direct identifiers, curbing rare attributes, cutting joinability, and testing re-identification risks.

For example, instead of providing per-person study histories, an organization publishes overall completion rates for a course with sufficient enrollment and without filters exposing individuals. That is an **anonymous data candidate**, not an absolute guarantee merely because it shows percentages.

No fixed group-size threshold guarantees anonymity for all data. Risk also depends on data distribution, rare attributes, external information, and multi-query combinations.

### 5.3. Data aggregation

Aggregation transforms detailed records into counts, averages, sums, or rates. It is a **processing technique**, not a legal verdict of anonymity. A statistic “100% of Team members in a one-person team haven't finished the lesson” can still expose an individual's status.

| Processing Method | Example | Cautious Conclusion |
| --- | --- | --- |
| Delete name field | Keep user ID and access timestamps | Can still be personal data. |
| Replace name with code | Separate identity mapping table | Pseudonymization; linkability remains. |
| Hash email | Store fixed \`hash(email)\` | Probing/matching risk; not inherently anonymous. |
| Aggregate by group | Completion rate by unit | Must check group size, rare traits, and filters. |
| Fully assessed anonymization | Strip or reduce identifying info, check join risks | Can be non-personal in evaluation context if anonymization meets criteria. |

### 5.4. Example: the same data in three forms

Suppose the system initially stores:

~~~json
{
  "full_name": "Nguyen A",
  "learner_id": "L-842",
  "department": "Operations",
  "lesson": "Privacy",
  "completed": true
}
~~~

**Raw record:** contains information relating to a specific person, hence personal data.

**Pseudonymized record:** drops \`full_name\` yet keeps \`learner_id\`; since the organization retains the mapping table, it remains linkable to the individual.

**Aggregated report:** “82% of learners completed the course” can drastically lower identifiability if drawn from an appropriate cohort and not reversible to individuals via accompanying data or queries. Assess before treating the report as non-personal.

## 6. Borderline Workplace Scenarios

| Scenario | Identifiability Analysis | Handling Approach |
| --- | --- | --- |
| Log \`user_id=123\` and login time | System can join \`user_id\` to a person. | Treat as personal data; limit access and retention. |
| File with IP address and access timestamps | Can combine with logs or auxiliary data to link to a person. | Assess specifically; avoid assuming non-personal. |
| Server average CPU stats | Usually describes system resources. | Can be non-personal if free of user IDs/activities. |
| Quiz score without name but with employee ID | ID can join back to HR profile. | Personal data; govern report recipients. |
| Total 500 visits in one day | Does not necessarily pinpoint anyone. | Can be non-personal if no traceable audit trail is kept alongside. |
| Class outcome report with only two people | Simple auxiliary info can deduce each person. | Assess small-group disclosure risk; consider merging groups or suppressing. |
| Publicly posted personal email | Still relates to a person. | Evaluate basis, purpose, and usage limits. |
| Sales count by product SKU | Usually business data. | Can be non-personal, though check single-person merchant contexts. |
| AI-generated suggestion score per account | Inferred output tied to identifiable person. | Govern as personal data; verify accuracy and impacts. |
| Anonymized dataset joined with new location data | Joining sources can re-identify some individuals. | Re-classify and evaluate safeguards. |

### Scenario A: Analytics wants to share learning data

The data team prepares to send a vendor a table with \`employee_code\`, \`lesson_code\`, \`score\`, and \`completed_at\`. They stripped names so they call it non-personal.

**Issue:** \`employee_code\` maps to an employee; score history over time can also distinguish an individual. Removing names is insufficient.

**Approach:** clarify recipient purpose, verify whether individual-level data is truly needed, minimize fields, restrict permissions, and apply appropriate protection agreements. If only comparing course effectiveness, consider aggregate reports checked for re-identification risk.

### Scenario B: Overly small group report

Training posts a stat: “100% of Team A members (1 person) have not completed the course”. Presented as an aggregate, anyone knowing Team A's roster identifies the person referenced.

**Lesson:** a record does not need an identifier to disclose something about an individual. Group size, rarity, and knowledge of group membership all impact privacy.

### Scenario C: Technical data tied to an account

A system records device temperature to detect overheating. If tied only to shared equipment, it can be non-personal. Yet when a device is dedicated to one employee and temperature logs carry the user's ID, the dataset can become linkable to that individual in that context.

**Lesson:** technical data can change classification when combined with other attributes.

## 7. Proper Classification Protects Privacy at Every Stage

Data classification is not a one-time sticker applied forever. It is a governance activity tied to **purpose, data flows, processors, and time**.

| Lifecycle Stage | Classification-Related Actions |
| --- | --- |
| **Purpose specification** | List information to process, affected people, and rationale for each data group. |
| **Collection** | Avoid collecting unneeded personal data; design transparent forms and notices. |
| **Storage and use** | Apply accurate labels, restrict permissions, protect linking keys, curb out-of-purpose use. |
| **Analytics and inference** | Check if new inferred data links to individuals; evaluate impacts of analytical conclusions. |
| **Aggregation or anonymization** | Check identification risks, document methods, and validate effectiveness before downgrading classification. |
| **Sharing** | Determine what auxiliary data recipients hold; limit data, purpose, access, and related obligations. |
| **Retention and deletion** | Enforce limits and deletion or anonymization workflows; account for copies, analytics warehouses, and recipients. |
| **Context change** | Re-classify when joining sources, adding fields, swapping processors, shifting purposes, or changing tech. |

For personal data, organizations must evaluate processing bases, notice duties, and data subject rights under applicable regulations. Non-personal data does not mean “unprotected”: it may still contain trade secrets, proprietary info, or data critical to operational security.

## 8. Privacy by Design: Designing to Need Less Personal Data

Several design choices consistently lower risk:

1. **Design from the business question.** If only course completion rates are needed, see if aggregates can be computed and exported without sharing individual records.
2. **Reduce granularity.** Knowing a learner finished may not require saving every mouse move or per-second duration.
3. **Separate identifiers from usage data.** Where per-learner records are required, use suitable IDs, tightly control mapping tables, and enforce permissions.
4. **Limit cross-context tracking.** Avoid reusing one shared identifier across multiple purposes unnecessarily.
5. **Inspect data before export.** Screen for direct identifiers, join keys, rare traits, tiny groups, metadata, and recipient auxiliary data.
6. **Choose retention and deletion early.** Do not keep identifiable records merely because storage is cheap or future use is uncertain.
7. **Assess impact when risk rises.** If data drives inferences, scoring, broad sharing, or consequential decisions affecting individuals, consider privacy impact assessments per risk level and legal rules.

For example, a “recommend next lesson” feature can run on a minimal behavioral feature set inside the account. Copying full personal histories to every analytics store is unnecessary. To track recommendation effectiveness product-wide, properly evaluated aggregate reports beat exporting detailed records.

## 9. Practical Classification Workflow for a Dataset

Suppose you receive a table containing:

~~~text
session_id | learner_id | course | minutes_watched | app_version
s01        | L-842      | PD009  | 18              | 5.2
s02        | L-151      | PD009  | 21              | 5.2
~~~

Follow this workflow:

**Step 1 — Describe purpose.** Example: “Measure lesson completion to support learners”. If purpose only needs completion status, \`minutes_watched\` may be unnecessary.

**Step 2 — Find linkability.** \`learner_id\` is a key joinable to learner accounts; \`session_id\` can link to session logs. Hence the table carries indirect identifiability.

**Step 3 — Classify at field and dataset levels.** \`app_version\` alone may not relate to an individual, yet appearing in a table tied to \`learner_id\` keeps the record carrying personal data. Never declare an entire dataset non-personal just because a few columns are non-identifying.

**Step 4 — Choose handling.** For operations needing per-person records, protect access and retain only as long as the purpose requires. For overall course effectiveness analytics, build less granular reports and check identification risks.

**Step 5 — Re-evaluate when sharing.** Before sending the table to a partner, verify whether the partner can join \`session_id\` or rare attributes with other data. Sending data can alter risk scope and responsibilities.

**Step 6 — Record decisions.** Log owner, purpose, classification basis, auxiliary data examined, safeguards, and re-review triggers. Escalate to privacy/legal teams upon major changes or uncertainty.

### Short check sheet

| Question | Required Answer |
| --- | --- |
| Which purpose does the dataset support? | Specific, verifiable purpose. |
| Which fields tie to individuals? | Direct fields, join keys, behavioral/inferred attributes. |
| What linking sources exist? | Mapping keys, logs, other datasets, and parties with access. |
| Can data be reduced? | Unneeded columns, granularity, frequency, duration. |
| Do exported reports carry re-identification risk? | Group size, rare combinations, repeated queries, auxiliary data. |
| Who receives and uses the data? | Roles, purposes, permissions, protection requirements. |
| When is re-assessment needed? | Purpose shift, data join, new sharing, new technology. |

## 10. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “No name means non-personal data.” | IDs and attribute combinations can still pinpoint a person. |
| “Hashes or random IDs are always anonymous data.” | Mapping tables, probing, or linkability may exist. |
| “Public data needs no privacy protection.” | Public data can still be personal data; usage purpose must be evaluated. |
| “Aggregated data is always safe.” | Small groups, cross-filtering, and rare traits can expose personal info. |
| “Only sensitive info is personal data.” | Ordinary learning, account, and activity histories can also be personal data. |
| “The company owns the data so it can use it arbitrarily.” | Organizations must still uphold purposes, legal bases, duties, and individual rights. |
| “Once non-personal, always non-personal.” | New data or linking technologies can reverse that conclusion. |
| “Non-personal data needs no controls.” | Security, commercial, quality, and other safety requirements may still apply. |

## 11. Self-Check Questions

**Question 1.** A table stores \`user_id\` and purchase history without full names. Is it definitely non-personal data?

**Suggested answer:** No. If \`user_id\` links to a customer or enables tracking that person, the table can be personal data.

**Question 2.** Why is hashing email addresses insufficient to conclude data is anonymized?

**Suggested answer:** Hashes can be probed, matched against email lists, or re-linked using other information. Realistic re-identification capability must be evaluated.

**Question 3.** A report says “1 out of 1 members of Department X has not completed training”. Why can this aggregate report pose a privacy risk?

**Suggested answer:** The group has only one person, so the aggregate still discloses that individual's status.

**Question 4.** You need to analyze completion rates for 10,000 learners. Which design choices reduce the personal data needing to be shared?

**Suggested answer:** Compute rates inside an authorized system; export only aggregated stats by appropriate cohorts; strip unneeded columns and granularity; check for individual inference risks.

**Question 5.** A dataset was previously assessed as anonymous. Later, the organization acquires a highly detailed auxiliary warehouse. Must it be re-reviewed?

**Suggested answer:** Yes. Linkability and re-identification potential may have shifted; re-assess and adjust classification or safeguards as needed.

## 12. Summary

The boundary between personal data and non-personal data lies in **relationship and identifiability of a human being in concrete context**. An unnamed record can still be personal data; an aggregate report can still expose personal info; and a dataset can shift classification when joined with new sources.

For the **SECURITY_DATA_PROTECTION_PRIVACY** module, accurate classification underpins subsequent decisions: specifying purpose and processing basis, minimizing collection, providing transparent notice, supporting data subject rights, applying *Privacy by Design*, governing sharing, setting retention limits, and deleting data. When impact or risk grows, consider privacy impact assessments and document decision rationales.

**Evaluate identifiability before applying a “non-personal” label, and re-evaluate whenever data or processing context changes.**
