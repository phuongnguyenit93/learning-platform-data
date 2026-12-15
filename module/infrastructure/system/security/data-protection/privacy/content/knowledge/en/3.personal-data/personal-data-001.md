# Definition of Personal Data

**Chapter:** Personal Data  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire data lifecycle, from purpose specification, collection minimization, transparent notice, and upholding data subject rights to sharing, retention, deletion, and privacy impact assessments.

When building a system, it is easy to recognize full names, phone numbers, or ID document numbers as personal data. But what about a learner ID, an IP address, lecture viewing history, the output of a prediction model, or a summary table with only three people? The answer does not depend on whether a data field is named “full_name”. What matters is **whether the information relates to an identified or identifiable individual, considered in the actual processing context**.

## 1. Learning Objectives

After this lesson, learners can:

1. Interpret the definition of personal data using criteria applicable during product design and data inventory.
2. Distinguish between **direct** and **indirect** identification data, along with the role of additional information in identifiability.
3. Identify personal data in scenarios such as logs, cookies, pseudonymous IDs, user profiles, inferred data, public data, and aggregated statistics.
4. Distinguish general personal information from categories of data that may require enhanced protection; understand the limits of removing names, hashing, encryption, and pseudonymization.
5. Apply classification criteria to minimize collected data, select access mechanisms, set retention periods, and handle data subject requests.

> **Legal scope note:** Laws in different countries, sectors, and periods may use different wording, categories, and exceptions. This lesson presents a foundational and practical understanding. In real-world processing, you must verify the definitions, classifications, legal bases, and obligations under applicable regulations; do not treat examples in this lesson as a legal conclusion for every case.

## 2. Working Definition: Three Elements to Consider Together

**Personal data** is information **relating to an individual** who is identified or **identifiable**, directly or indirectly, in the context and by means of identification that may reasonably be used. Information may exist in the form of text, numbers, images, audio, device traces, system events, or inferred outputs.

The following three questions help analyze a data item:

| Question | Explanation | Example |
|---|---|---|
| **1. Does it relate to a person?** | Does the information describe, evaluate, affect, or serve as input to a decision about an individual? | Test scores, support tickets, remarks on a learner's study capability. |
| **2. Is that person already identified?** | Does the information point to a specific person directly in the record or in a related system? | A personal email linked to an account; a score record with a learner ID that has a mapping table. |
| **3. If not, are they reasonably identifiable?** | Can identifiers, other data, access permissions, linkage capabilities, or analytics be used to determine who the person is? | An activity sequence with a persistent browser ID that can be linked to an account when the user logs in. |

These elements are not three independent conditions that must all evaluate to “yes”. The second and third questions are two branches of **identified or identifiable**; the overarching element is relation to an individual.

### “Relating to” is broader than naming a person

Information can relate to an individual because of:

- **Content:** data directly about them, such as name, contact address, exam scores, purchase history.
- **Purpose of use:** the organization collects or analyzes information to evaluate, monitor, or influence them; for example, a clickstream used to predict dropout risk.
- **Result/Impact:** data is used to make decisions affecting that person, even if the initial record only contains an ID.

For example, the course title “Basic Data Security” in a course catalog is not information about a specific individual. However, the record “learner #572 enrolled in Basic Data Security” may be personal data if ID #572 is tied to a person.

### “Identifiable” does not require knowing the real name immediately

A person can be **consistently distinguished** from others via a device identifier, customer code, or account, even if the analytics system does not know their full name. Identifiability must consider reasonably usable additional data sources, cost, time, technical capabilities, and actual access conditions. One should not claim a dataset is anonymous merely because the team viewing it has not been granted access to the mapping table.

Conversely, one should not automatically conclude every random string is personal data: it is necessary to examine whether that string is tied to a person or can reasonably be linked to someone in the context of use.

## 3. Direct and Indirect Identification

| Indicator Type | Example | What to Check |
|---|---|---|
| **Direct identifiers** | Full name combined with distinguishing information, personal email, personal phone number, ID document number, clear facial recognition photo. | Is a single field sufficient to distinguish a person; does the data belong to a category requiring special protection? |
| **Account identifiers** | user_id, learner_id, customer code, registration ID, username. | Is there a mapping table, login system, or contact point capable of tracing back to an individual? |
| **Device and network identifiers** | Cookie ID, advertising ID, IP address, device ID, or session ID. | Is it tied to a user or household, tracked over time, or linked to login credentials? |
| **Location / time / behavioral indicators** | Precise location, movement history, access times, rare combinations of learning events. | When combined across multiple fields, can they distinguish, re-locate, or infer a person's identity? |
| **Biometric indicators** | Face, voice, fingerprint templates used for recognition; extracted biometric features. | Is it being used for verification/identification; which regulations govern its processing? |
| **Model-generated information** | Dropout risk score, interest segment, predicted focus profile tied to an account. | Does the output describe or affect a specific person? |

**Direct** and **indirect** describe how information links to an individual, not two tiers of “protected” versus “unprotected”. Indirect data can still be personal data and still requires appropriate processing principles.

### Scenario: a learner ID

Suppose a system records:

~~~json
{
  "learner_id": "LRN-82F4",
  "course_id": "PRIV-101",
  "completed": true,
  "last_access": "2026-11-12T09:20:00Z"
}
~~~

If the account management system has a record linking **LRN-82F4** to learner An, the entire progress record above relates to an identifiable individual. Not sending the full name to the learning service is a useful risk-reduction measure, but it does not automatically turn learning history into anonymous data.

Even when the mapping table resides in another service, it is necessary to look at who has the capability to join the data, the joining process, and other reference sources. Identification is a matter of **the relationship between data, individual, and context**, not a fixed property of each column.

## 4. Classification Examples in Products and Infrastructure

| Information | Initial Assessment | Reason |
|---|---|---|
| Learner's personal email address | **Personal data** | Directly tied to or helps contact/identify an individual. |
| Full name with student ID | **Personal data** | Identifies or helps identify a specific person. |
| Quiz score tied to learner_id | **Personal data** | Describes a learner identifiable via an account. |
| IP address stored with timestamp and user_id | **Personal data** | Capable of associating activity with a user. |
| Persistent browser Cookie ID | **Needs to be evaluated as personal data** if it enables tracking or linking behavior to a user | Even without a full name, it can distinguish and link a person over time. |
| Support ticket content | **May contain personal data** | Contains email, personal situations, attachments, or third-party information. |
| UI screenshot containing username | **Personal data** for portions linkable to an individual | Image files and copies in bug-tracking tools require control. |
| Instructor's name published on website | **May be personal data** | Being public does not sever the link to the individual. |
| Generic email \`support@example.org\` not tied to an individual | **Not necessarily personal data** | Check whether the actual mailbox represents or gets linked to a specific person. |
| Company name and business registration number | **Not inherently personal data** | Information about a legal entity; however, personal data of representatives or owners may appear alongside it. |
| Number of people completing Course A: 1,284 | **Usually aggregated statistics** | Does not identify individuals if there is no reasonable way to link back to them. |
| Number of passers in a special class with exactly one learner | **At risk of being personal data** | Class context can reveal the outcome of the sole individual. |
| Server configuration \`max_connections=200\` | **Normally not personal data** | Describes the system, not tied to a specific person. |
| Learner feedback text, name removed but occupation and rare events remain | **May still be personal data** | Risk of re-identification from content cues. |

In inventory practice, one should not evaluate a group of fields solely by column names. It is necessary to inspect **actual values**, **accompanying data**, **business context**, **linkability**, and **who has access**.

## 5. Basic Personal Data and Data Requiring Enhanced Protection

The concept of **personal data** answers the question “does it relate to an identified or identifiable person?”. Categorization by **sensitivity level** further answers “if misused or disclosed, how significantly could the information cause harm and what additional obligations must be met?”.

Categories that typically require closer scrutiny, depending on applicable law, include:

- Health data, medical records, or disability information.
- Biometric data used to uniquely identify a person.
- Financial, account, or transaction history data in regulated contexts.
- Information on private life, beliefs, opinions, or attributes classified as sensitive by law.
- Precise location data or detailed movement history.
- Data about children or vulnerable groups, which may require specific protections and consent/representation mechanisms.

The list above represents **categories requiring review**, not a closed legal list applicable across all jurisdictions. A “date of birth” or “IP address” field may carry different requirements depending on context; sensitivity sometimes emerges when **combining** multiple fields or inferring private characteristics.

**Example:** learning progress in a technical course is usually personal data if tied to a learner. However, course titles and behavioral patterns can also inadvertently reveal health information or a learner's private circumstances. Therefore, classifying solely based on database table titles is insufficient.

## 6. Pseudonymization, Anonymization, Encryption, and Aggregated Data

These concepts must be distinguished when assessing whether a system processes personal data.

| Concept | Example | Implication for Classification |
|---|---|---|
| **Pseudonymization** | Replacing email with a learner ID and keeping the mapping table in another system with restricted access. | Reduces direct identifiability, but usually **remains personal data** because it can be linked back. |
| **Anonymization** | Processing and assessing so individuals can no longer be re-identified by means reasonably likely to be used in context. | If truly anonymized meeting applicable criteria, the resulting data may no longer be personal data; linkage and re-identification risks must be evaluated. |
| **Encryption** | Encrypting the database, storing decryption keys in a dedicated service. | Parties capable of decrypting still process information relating to individuals; **encryption does not equal anonymization**. |
| **Hashing** | Hashing email into a fixed hex value for table joins. | Emails have predictable value spaces or can be matched; **simple hashing does not guarantee anonymity**. |
| **Masking** | Displaying \`a***@example.org\` to support staff. | Limits exposure on the UI; underlying data still exists and may still identify the person. |
| **Aggregation** | Statistics on completion rates for a cohort of 500 learners. | Can reduce identifiability, but small groups, intersecting filters, and reverse inference must be reviewed. |

### What makes “good enough anonymization”?

One cannot simply delete the full name column and declare the data anonymized. At least three risks must be examined:

1. **Singling out:** can a record or sequence of activities be isolated as belonging to the same person?
2. **Linkability:** can records be joined across multiple datasets or with external data?
3. **Inference:** can information about a specific person be deduced, even from statistics?

Re-identification capability depends on technology, available data, sample size, and who can access the data. Therefore, assessment does not stop at the initial transformation technique; it may need to be revisited when data sources, technologies, or sharing practices change.

### Example: learning outcome report

The analytics team exports a report by department:

| Department | Learners | Course Completions |
|---|---:|---:|
| A | 128 | 95 |
| B | 1 | 1 |
| C | 76 | 49 |

Even without names, row **B** can reveal the outcome of that single person if the reader knows the staff of that department. Exporting an aggregated report does not automatically guarantee anonymity. One can consider grouping, reducing granularity, setting minimum thresholds, and restricting filters that produce overly small groups, depending on actual analytical needs.

## 7. Inferred Data and Newly Generated Data Can Still Be Personal Data

Not all personal data is self-entered by users. A system can **observe**, **compute**, or **infer** information about a person:

- From login logs: “this person usually studies at night”.
- From coursework: “learner may be struggling with security content”.
- From a predictive model: “dropout probability is 0.82”.
- From text feedback: “user appears frustrated with the service”.

If these conclusions are tied to an identified or identifiable individual, they generally need to be treated as personal data. They do not fall outside the scope of protection merely because they are **algorithmic outputs**, differ from input data, or appear probabilistic.

Further distinctions should be made:

- **Observed data:** system-recorded events, such as lecture viewing timestamps.
- **User-provided data:** profile details, survey responses.
- **Inferred data:** labels, scores, or predictions derived from other information.
- **Derived data:** computed metrics such as consecutive study days or completion rate.

Different origins may affect requirements for transparency, accuracy, retention periods, and individual rights, but do not independently determine whether data is personal data.

## 8. Contextual Classification: A Data Field Can Change Meaning

Consider the string \`2026-11-12 09:20\`:

- In a system release schedule, it is just a point in time.
- When inside the record “learner LRN-82F4 logged in at 09:20”, it becomes part of an individual's activity history.
- When inside a report “130 logins occurred between 9–10 AM” and users cannot be distinguished by reasonable means, it may remain purely statistical.

Similarly, a company name may be information about a legal entity; yet the name, personal phone number, and activities of the company's **representative** can still be personal data. A shared email address might not identify an individual, whereas an email formatted with a person's name can easily link to a specific person.

Assessment must examine the **entire processing flow**, not just the perspective of a single microservice. An analytics service that only sees pseudonymous IDs may still build personal profiles when the operational system maps those IDs back to accounts; another party with auxiliary data may re-identify data once considered “de-identified”.

~~~mermaid
flowchart TD
    A["A field or dataset"] --> B{"Does it describe / impact an individual?"}
    B -->|"No"| C["Usually not personal data in this context"]
    B -->|"Yes"| D{"Is a person already identified?"}
    D -->|"Yes"| E["Treat as personal data"]
    D -->|"Not yet"| F{"Reasonably identifiable via linkage / context?"}
    F -->|"Yes"| E
    F -->|"No evidence yet"| G["Assess auxiliary sources, re-identification risk, and document classification"]
    G --> H["Re-review when context changes"]
~~~

The diagram is a **preliminary identification workflow**, not a substitute for assessment against specific legal definitions. When uncertain, do not rush to label something “not personal data” just because a field looks technical.

## 9. Direct Implications for Design and Data Governance

Properly classifying personal data is the first step for lifecycle-wide decisions:

| Stage | Actions Needed After Identifying Personal Data | Example |
|---|---|---|
| **Purpose specification** | Describe what the data is used for and the processing basis under applicable rules. | Collecting email for an account differs from using email for marketing newsletters. |
| **Design (Privacy by Design)** | Assess necessity and less intrusive options before designing schemas/APIs. | Store progress only by learner ID; do not add date of birth if the feature does not need it. |
| **Defaults (Privacy by Default)** | Limit access and sharing scope from the start. | Do not publicly display individual scores on a default leaderboard. |
| **Collection / Notice** | Minimize fields collected and explain processing activities clearly. | Notify users that behavioral logs are used for course recommendations if such processing occurs. |
| **Storage / Use** | Apply access control, security, data quality, and necessary activity logging. | Only staff with appropriate duties can view learning history tied to identity. |
| **Sharing** | Identify recipients, roles, appropriate contracts/instructions, data transfer conditions, and information users need to know. | Analytics providers receive only fields needed for the specified purpose. |
| **Retention / Deletion** | Set retention periods or criteria; manage copies, delete or otherwise dispose of data when appropriate. | Enforce expiration rules for access logs and copies in analytics warehouses. |
| **Subject rights** | Enable locating, correcting, exporting, restricting, or deleting data within valid request scope. | When a learner requests access to data, query both learning history and corresponding recommendation profiles. |
| **Impact assessment** | Identify risks to individuals, evaluate need for PIA/DPIA based on processing nature and law. | Standard learning recommendations differ from a model using health data to classify learners. |

### Data mapping is an essential tool

A personal data inventory in a system should record: **data name**, **purpose**, **collection source**, **data subjects**, **identifiability**, **sensitivity level under applicable framework**, **storage location**, **accessing/receiving parties**, **retention period**, **deletion process**, and **responsible owner**.

Example of a minimal description, purely to illustrate structure:

~~~yaml
data_element: learner_progress
subject: learner
personal_data: true
identification: indirect_via_learner_id
purpose: track_course_completion
fields:
  - learner_id
  - course_id
  - completion_status
controls:
  - role_based_access
  - separation_of_identity_mapping
  - retention_review
notes: "Determine legal basis, retention period, and actual obligations under applicable regulations."
~~~

The key names and values here are technical examples, **not a legal compliance schema**. They should not be copied as production configuration without defining concrete policies and control decisions.

## 10. Common Misconceptions

**“No full name means it is anonymous.”** False. Account IDs, location-time combinations, cookies, and behavioral indicators can still identify indirectly.

**“Public information is not personal data.”** False. A person may publish their identity, yet data about them still relates to them; publicity does not automatically grant unlimited usage rights.

**“Data inferred by AI is not personal data because the user didn't provide it.”** False. If a prediction describes an identifiable learner, that output can still be personal data.

**“Encrypting or hashing turns data into anonymous data.”** False. Encrypted data can be decrypted; hashes of predictable values can be matched; pseudonyms can be linked back to identities.

**“All personal data is equally sensitive.”** False. Risk levels and legal classifications may vary, though less sensitive data still requires lawful purpose-bound processing and proportionate safeguards.

**“Statistical data is always anonymous.”** False. Reports with overly small groups or many filter dimensions can expose a single person's data.

**“The service provider only sees user IDs, so it processes no personal data at all.”** Not necessarily. Linkability, roles, instructions, and the full system context must be examined.

**“If it can be collected technically, it can be used for any purpose.”** False. Data classification is only the first step; valid use also requires a clear purpose, processing basis, transparency, and related obligations.

## 11. Practice Scenario with Solutions

An online learning platform wants to send tailored learning recommendations to each learner. The data team is reviewing five sources:

1. Table \`users\` containing email, name, and learner ID.
2. Table \`lesson_events\` containing only learner ID, lesson, timestamp, and completion status.
3. HTTP logs containing IP address, user agent, lesson path, timestamp; some logs include session ID.
4. System-wide report: “12,400 lesson completions this month”.
5. Report for a class where only one person earned a certificate.

**Question A — Which sources contain or risk containing personal data?**

- **(1): Yes.** Data tied to learners, containing direct identifiers.
- **(2): Yes.** Learner ID can be joined with \`users\`, and progress history describes a specific person.
- **(3): Likely yes; handle cautiously as personal data in a linkage context.** Session ID, IP, timestamp, and path can distinguish or identify a learner's behavior when combined with login data.
- **(4): Likely aggregated statistics only.** If there is no reasonable identifiability through other information, this report may no longer be personal data.
- **(5): Risks disclosing personal data.** Anyone knowing the class roster can deduce the outcome of the sole individual.

**Question B — Is changing the learner ID in source (2) to a random string enough for anonymization?**

**Not enough.** If a mapping table remains or records can be joined to accounts, it may only be **pseudonymization**. Linkability and re-identification must be checked across the entire system context.

**Question C — Should all of (1), (2), (3), (4), and (5) be sent to the recommendation service?**

**Not by default.** First define the exact purpose. For progress-based recommendations, learner ID and relevant learning data from (2) might suffice depending on design; emails, full HTTP logs, and tiny class results are unlikely necessary. Legal basis, notice, sharing terms, retention, and access controls must be established before deployment.

**Question D — If the recommendation service generates a “dropout risk” score, what kind of data is this?**

It is **inferred data**; when tied to an identifiable learner, it can be **personal data**. The product team must consider bias risks, learner rights, transparency, and how the score is used in decisions.

## 12. Self-Check List When Classifying a Dataset

Before concluding, the responsible owner can check:

- [ ] Does the dataset describe, evaluate, track, or affect **an individual**?
- [ ] Are there direct identifiers or IDs linkable to accounts, devices, or sessions?
- [ ] Are there other systems, mapping tables, administrators, or auxiliary data sources that can trace back to an individual?
- [ ] Is there a risk of deducing an individual from rare attribute combinations, timestamps, locations, or overly small statistical groups?
- [ ] Have **pseudonymized**, **encrypted**, **hashed**, and **aggregated** data been distinguished from **truly anonymized** data?
- [ ] Have sensitivity levels and specific obligations under applicable regulations been identified?
- [ ] Have purpose, necessity, recipients, retention periods, and mechanisms for handling data subject rights been documented?
- [ ] Is someone assigned to review classification when new data, features, or partners are added?

**Key takeaway:** The definition of personal data is not bounded by a field list like name, email, or phone number. Information falls within this scope when it relates to an **identified or reasonably identifiable individual in the processing context**. Accurate identification is the prerequisite for consistently implementing collection minimization, Privacy by Design, transparency, sharing governance, retention, deletion, and protection of data subject rights.
