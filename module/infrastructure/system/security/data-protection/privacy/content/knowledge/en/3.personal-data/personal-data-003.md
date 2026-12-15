# Indirect Identifiers

In digital products, a record without a full name, email, or phone number can still reveal that it belongs to **a specific individual**. For instance, a dataset containing only device IDs, access times, approximate locations, and learning activities can become identifying when combined with a class schedule or data from another source. Therefore, “removing names” is not sufficient to conclude that data has become anonymous.

This lesson belongs to the **Personal Data** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, helping learners recognize data capable of **indirect identification**, assess linkage and re-identification risks, and apply *Privacy by Design* to purpose specification, collection minimization, transparent notice, sharing governance, retention limits, data deletion, and privacy impact assessments.

> **Main point:** An attribute may appear harmless on its own yet become identifying data when combined with other attributes or with data the processor can reasonably access. Evaluate **context, linkability, and purpose of use**, rather than merely checking whether a record has a `name` or `email` field.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain indirect identifiers and distinguish them from direct identifiers in real-world processing contexts.
2. Recognize types of **quasi-identifiers** (attributes combinable for identification), persistent identifiers, behavioral traces, and location information.
3. Describe how linking multiple datasets can identify a person, even when each individual dataset contains no names.
4. Distinguish **pseudonymization**, **anonymization**, **encryption**, **hashing**, **data aggregation**, and the limits of each measure.
5. Propose privacy protections across collection, analytics, sharing, access control, retention, and deletion of indirectly identifying data.
6. Design test criteria to verify reduced identification risk and prevent out-of-purpose data access.

## 2. Direct Identification and Indirect Identification

### 2.1. Direct identification

**Direct identification** is recognizing an individual from an attribute with clear identifying power in a specific context. Common examples include national ID numbers, passport numbers, verified personal emails, account numbers tied to a subject, or full names with sufficiently clear context.

However, one should not assume every field named “ID” is always directly identifying, or that every full name is unique. Directness depends on the system and the information held by the processor.

### 2.2. Indirect identification

**Indirect identification** occurs when a person can be recognized by **linking or inferring** from one or more other pieces of information, either within the same system or from external sources.

Examples:

- A learner ID like `stu_8f3a` contains no name, yet administrators hold a `student_id → account` mapping table.
- The combination of **age bracket, small geographic area, class schedule, and activity time** appears for only one person.
- A cookie or device ID repeats across sessions, allowing actions to be stitched together to the same user.
- Location data and repeated commuting times can suggest home address, workplace, or identity when cross-referenced with another source.
- A very distinctive sequence of learning behaviors can be matched with publicly posted course completion announcements.

These fields do not necessarily establish identity “at a single glance”. The issue lies in **the ability to determine, distinguish, or link back to a person using means reasonably likely to be used** in those circumstances.

### 2.3. Why does classification depend on context?

| Data Field | On Its Own | When Combined or with a Mapping Table |
| --- | --- | --- |
| Random learner ID | Does not reveal name visually | Linkable to registration profile and learning history |
| Public IP | May point to a shared network, NAT, or subscriber; not necessarily one person | Combined with timestamps, login logs, and other info can pinpoint the subject |
| Date of birth | Many people may share the same date | Combined with small area, gender, or rare activity shrinks the matching group drastically |
| Rounded coordinates | Many people may remain in a region | Multiple coordinates over time can trace an individual trajectory |
| Cookie ID | Does not display full name | Links sessions, devices, accounts, or analytics data |
| Learning outcome group | Not necessarily a single person | If the group has only one or two members, individual scores can be inferred |

**Legal note:** “Direct/indirect identification” is a useful lens for spotting risks; how personal data and specific protected categories are defined depends on applicable law and context. It is also not the same classification as “basic/sensitive personal data”: data capable of indirect identification can still be highly sensitive.

## 3. Four Mechanisms That Make Data Identifiable

The problem can be viewed through four mechanisms, which often appear together:

| Mechanism | Meaning | Illustration in a Learning Platform |
| --- | --- | --- |
| **Singling out** | A data sequence isolates one person from the crowd even without knowing their name | A unique device ID holds an entire interaction history |
| **Linkability** | Two or more records are joined into a history belonging to the same person | Session ID joined to learner ID via API logs |
| **Inference** | Deducing new attributes from available observations | Predicting work hours from study login schedules |
| **Re-identification** | Re-attaching data stripped of explicit identifiers back to a specific person | Joining an “unnamed” assignment table with the public roster of a small class |

These four mechanisms show that risk does not stop at identity exposure. Even without finding a real name, the ability to **consistently track one person**, build behavioral profiles, or deduce personal information can impact privacy.

### 3.1. Quasi-identifiers: individual columns aren't unique, combinations can be

A *quasi-identifier* is an attribute that typically does not designate a unique individual on its own, yet can help identify an individual when combined with other attributes.

Example:

- Many people are in the 25–29 age group.
- Many people live in a given district.
- Many people attend a 6:30 AM study slot.
- Yet the combination **age 25–29 + specific district + rare study slot + a specialized course** may leave only one person.

There is no universal list of quasi-identifiers valid for all cases: the same attribute may carry low risk in nationwide data yet very high risk in a 12-person class.

### 3.2. Persistent identifiers

Random strings like UUIDs, cookie IDs, advertising IDs, or user IDs look “unreadable”. However, if an ID remains unchanged across many events, it enables stitching actions into a personal profile.

Characteristics to watch include:

- Is the ID **unique**?
- Is the ID **long-lived** and reused across multiple sessions?
- Is the ID **shared across multiple purposes/systems**?
- Is there a **mapping table** anywhere linking it to an account, email, or device?
- Can the recipient join that ID with their own data sources?

Not displaying a name and not being human-reversible **does not mean** an ID is anonymous.

### 3.3. Behavioral and location traces

Interaction patterns also carry identifying potential: online times, travel routes, quiz frequency, access sequences, browser settings, and device characteristics. Behavioral trace analysis can relate to *fingerprinting* (device/browser fingerprinting), even when the product assigns no explicit user ID.

A single low-info event row might seem unremarkable, whereas a **long and precise sequence of events** can form a nearly unique signature.

## 4. Example of Linking Two Datasets

Suppose a learning platform generates an analytics report to track course completion. Names and emails have been removed:

**Dataset A — analytics data**

| Analytics ID | Age Group | Region | Study Slot | Course | Completion |
| --- | --- | --- | --- | --- | --- |
| a91 | 25–29 | North Region | 06:30 | Data Protection | 100% |
| b24 | 30–34 | North Region | 20:00 | Data Protection | 70% |
| c08 | 25–29 | South Region | 20:00 | Data Protection | 85% |
| d67 | 25–29 | North Region | 20:00 | Data Protection | 65% |

Externally, a learner posts publicly: “I'm 27, live in the North Region, study in the 6:30 session, and just finished the entire Data Protection course.”

**Linkage point:** The combination of age group, region, study slot, and course in this example matches only record `a91`. A viewer can deduce completion rate and other attributes in the report, even though it contains no names.

This case is illustrative. In practice, attribute matching may yield **probabilistic guesses** rather than absolute proof of identity every time. Still, if data is released at high granularity, many records can become strongly linkable as new external information emerges.

### 4.1. Why dropping one column is sometimes still not enough

- Dropping `Analytics ID`: the combination of study slot and course can still be nearly unique.
- Dropping `Region`: someone knowing activity schedule and age can still narrow down the group.
- Replacing `a91` with a hash value: remaining attributes do not change; a persistent hash still helps link records.
- Providing only total completion counts: reduces risk, yet filtering down to a one-person group or comparing two queries differing by one person can deduce individual information.

What needs protection is **identifiability**, not just a single data column.

## 5. Data Types Frequently Capable of Indirect Identification

| Category | Examples | Typical Risks | Controls to Consider |
| --- | --- | --- | --- |
| Technical identifiers | Cookie ID, session ID, device ID, pseudonymous user ID | Linking across sessions or systems | Limit lifetime, scope IDs by purpose, restrict permissions |
| Network data | IP, access traces, user-agent and device config | Combining into a fingerprint or joining with logs | Limit fields, reduce precision, shorten retention where appropriate |
| Location | Coordinates, travel routes, habitual connection zones | Inferring home, workplace, and schedule | Collect only when needed; coarsen location; limit location sequences |
| Timestamps | Login timestamps, submission times, travel times | Correlating with public timestamps to narrow down an individual | Bucket time intervals, drop unneeded timestamps |
| Demographics | Age group, region, occupation, education level | Rare combinations in small datasets | Widen age/region bands, restrict data exports |
| Behavior | Clickstream, study duration, search queries | Personal profiling, inferring interests or private circumstances | Minimize collection, separate purposes, aggregate appropriately |
| Free text | Open-ended answers, class feedback, support messages | Users self-disclose names, contact IDs, workplaces | Filter and review prior to sharing/exporting |
| Learning outcomes | Scores, learning pace, submission history | Identification in small groups or inferring personal traits | Restrict access, control small-group reporting |
| Transformed data | Email hashes, tokens, linkable embeddings | Dictionary recovery, matching attacks, inference | Assess reversibility/linkability, manage keys and permissions |

**One should not automatically assert** that an IP address, timestamp, or score always uniquely identifies one person. Yet neither should they be assumed harmless merely because no full name is present. Risk level depends on combined data, purpose, access permissions, environment, and usable external sources.

## 6. Pseudonymization, Anonymization, and Related Techniques

These concepts are frequently confused in requirement docs and code reviews.

| Measure | What Does It Do? | Can It Still Link to an Individual? | Takeaway to Remember |
| --- | --- | --- | --- |
| **Direct identifier removal** | Drops name, email, phone number from table | Possible, via remaining columns or other sources | Insufficient to prove anonymity |
| **Pseudonymization** | Replaces identifiers with tokens/codes; protects mapping info | Possible, especially if mapping table persists | Usually still needs treatment as personal data |
| **Encryption** | Transforms data into ciphertext requiring a key to read | Yes, upon decryption or via metadata | Is a security measure, not synonymous with anonymization |
| **Hashing** | Generates a digest using a hash function | Common values can be probed and same-value sequences linked | Raw hashing does not guarantee anonymity |
| **Aggregation** | Combines figures across multiple people | Depends on group size and differencing queries | Overly small groups can still disclose data |
| **Anonymization** | Transforms data so individuals are no longer identifiable under applicable evaluation criteria and circumstances | Goal is reducing identifiability below reasonable execution | Requires evaluating re-identification risk, not just deleting names |
| **Differential privacy** | Uses calibrated randomness to bound an individual's influence on statistical results | Provides statistical guarantees under defined conditions and parameters | Requires design, privacy budget management, and accuracy evaluation |

The concept of **anonymization** requires contextual evaluation: granularity, dataset size, external sources, linkability, recipient capabilities, and technological change over time. No single operation guarantees every dataset is anonymous in every situation.

### 6.1. Why `SHA256(email)` is not anonymization

If a system computes the same hash for the same email:

```text
email                  ->  SHA-256(email)
user@example.test      ->  consistent hash value X
user@example.test      ->  consistent hash value X
```

then two records remain linkable to each other. If an adversary holds a list of candidate emails, they can hash that list and compare to match records. Plain hashing does not eliminate value predictability or link correlation.

If the business needs an **internally matchable pseudonym**, consider HMAC with a securely managed secret key and **keys separated by purpose**. This is a risk-reduction measure, not proof that the output is anonymous.

Illustrative TypeScript (Node.js) example:

```ts
import { createHmac } from "node:crypto";

// Illustrative only: key fetched from a secrets manager,
// never hard-coded in source code or written to logs.
function pseudonymForAnalytics(
  internalUserId: string,
  analyticsSecretKey: Buffer,
): string {
  return createHmac("sha256", analyticsSecretKey)
    .update("learning-analytics:v1:")
    .update(internalUserId, "utf8")
    .digest("hex");
}
```

Implementation notes:

1. Manage keys in a dedicated secret/key management system; restrict and audit usage permissions.
2. Do not reuse the same key and identifier across purposes that do not need to be linked.
3. Consider key version rotation and ID rotation, balanced against business reconciliation needs.
4. Do not export mapping tables or keys to partners without valid justification and appropriate controls.
5. Continue protecting accompanying quasi-identifiers; changing `user_id` alone does not fix overly granular datasets.
6. Assess linkability of the output to the same individual and treat outputs as identifiable data when those conditions hold.

### 6.2. Pseudonymity does not mean permission to use for other purposes

For example, converting an email into an HMAC code to analyze learning progress **does not automatically authorize** using that same profile for ad targeting. Purposes, access scope, and recipients must be separated; evaluate legal bases alongside appropriate notices or choices. Identifier transformation technologies reduce certain risks, but do not replace purpose governance.

## 7. Group Analytics: When Aggregated Numbers Still Disclose Individuals

Suppose a dashboard displays: “Among 1 learner in Class C studying Subject X, the completion rate is 100%.” Even with statistics alone, anyone knowing the sole learner knows their outcome.

### 7.1. Coarsening granularity and minimum group sizes

Common practical measures include:

- Group ages into age brackets rather than exact age when analytics do not need that detail.
- Group locations into sufficiently broad regions; avoid combining too many narrow filter dimensions.
- Round or bucket timestamps to reduce linkability with external events.
- Publish metrics only for groups containing enough distinct individuals; thresholds must be determined by risk assessment.
- Control **repeated filtering, subtracting two results, sequential queries**, and adding conditions to isolate an individual.
- Prefer server-side aggregation, returning necessary metrics rather than detailed records.

Illustrative SQL example of a minimal control:

```sql
SELECT
    course_id,
    cohort_group,
    COUNT(DISTINCT student_id) AS learner_count,
    ROUND(AVG(completion_percent), 1) AS avg_completion
FROM learning_progress
WHERE report_month = :report_month
GROUP BY course_id, cohort_group
HAVING COUNT(DISTINCT student_id) >= :minimum_group_size;
```

`:minimum_group_size` is an **illustrative threshold evaluated and decided by the organization**; there is no single safe value for every application. The `HAVING` clause only blocks small groups in a single query; it **does not guarantee anonymity** if users can compare differencing reports, access other data, or combine rare attributes. Query permissions, query budgets, export restrictions, and inference risk assessments must be designed appropriately.

### 7.2. K-anonymity is useful but has limits

*K-anonymity* is the idea that the combination of quasi-identifier attributes for each record in a released dataset must match at least `k-1` other records. The goal is to prevent a person from standing out uniquely on the examined attributes.

However:

- K-anonymity depends on the **chosen quasi-identifier set**; omitting important attributes skews the assessment.
- Records in an equivalence class may all share the same sensitive value, letting an observer deduce that value without knowing which record belongs to whom.
- External data, repeated releases, or changes over time can increase linkability.
- A dataset achieving k-anonymity under a specific configuration still does not guarantee anonymity under all criteria.

Thus, it is a risk-analysis/data-release technique, not an absolute certification that data is safe.

## 8. Data Flows in a Learning Platform: Where Does Identification Occur?

Consider the following learning analytics flow:

```mermaid
flowchart TD
    U["Learner logs in"] --> APP["Learning app"]
    APP --> API["Progress API"]
    API --> DB[("Account and progress data")]
    API --> E["Interaction events"]
    E --> P["Field filter and purpose separation"]
    P --> A[("Analytics warehouse with pseudonymous IDs")]
    A --> S["Minimum-group-size aggregation"]
    S --> D["Role-restricted dashboard"]
    DB -. "Controlled ID mapping" .-> A
    A --> R["Retention and deletion workflow"]
    DB --> R
```

To read this diagram from a privacy-protection perspective, answer:

1. **On APP → API:** is collecting IP, device fingerprint, and precise location genuinely needed for the feature in question?
2. **On API → Event:** do events carry full account objects, emails, or free text? Are fields allowlisted?
3. **In the analytics warehouse:** is the pseudonymous ID stable across too many purposes? Is there a mapping table and who can use it?
4. **At the Dashboard:** can viewers filter down to a tiny class or export all records?
5. **In the deletion workflow:** does data reside in logs, caches, queues, backups, support tools, or other recipients?
6. **At an analytics partner:** do they possess their own data sources to stitch device IDs or access schedules into profiles?

Control points are not limited to the **account database**. Any copy enabling tracking an individual over time must be evaluated.

## 9. Privacy by Design: Controlling from Purpose Specification

### 9.1. Ask questions before collecting

For every new field, document:

| Question | Example for Learning Data |
| --- | --- |
| Which specific purpose requires this field? | Computing course completion rate |
| Is individual-level data needed or are group metrics enough? | Instructor dashboards often need group aggregates; learner support may need individual records |
| Does an ID need to persist across sessions? | A course-scoped identifier might suffice |
| How precise must time/location be? | Weekly reports may not need millisecond timestamps |
| Who can link the data to an identity profile? | Only authorized services or personnel |
| How long will it be kept and where must it be deleted? | Primary store, analytics store, events, exports, and related logs |
| Can the recipient re-identify individuals? | Assess data sources the recipient may already hold |

Every field “collected just in case for later” widens the linkage surface and increases the volume of data to protect, govern, and delete.

### 9.2. Restrictive design by default

- Collect the **fewest fields** meeting the purpose; prefer statistics or grouped data where feasible.
- Create persistent IDs only when genuinely necessary, separating namespaces/keys by purpose.
- Do not use learning analytics data for marketing or individual evaluation outside the defined scope without a separate assessment.
- Restrict query, download, filtering, and raw-record viewing capabilities.
- Conduct privacy reviews at design time, when adding events/fields, when changing recipients, and when combining new data sources.

### 9.3. Transparent notice and appropriate choices

Users must be informed under applicable regulations about **categories of processed data**, purposes, recipients, retention periods or criteria, rights, and contact channels; notices must reflect actual operations. Do not state “no personal information is collected” if the system stores persistent cookie IDs and event histories linkable to accounts.

Not all processing rests on the same legal basis. Depending on context, determine the appropriate processing basis and choice/consent mechanisms where applicable; do not use an “Agree” button as a blanket excuse for expanding purposes.

## 10. Protecting Indirectly Identifying Data Across Lifecycle Stages

| Stage | Risk | Recommended Measures | Verification Evidence |
| --- | --- | --- | --- |
| Purpose specification | Collecting more than needed | List fields, sources, purposes, and lower-data alternatives | Specs, scope approval decisions |
| Collection | Collecting fingerprints, logging full requests, detailed locations | Explicit field selection, SDK limits, mask/drop unneeded fields | API schemas, SDK configs, log tests |
| Storage | Unrestricted ID joining, mapping tables, and behavioral profiles | Separate stores/keys/permission groups, appropriate encryption, least privilege | Data diagrams, permission matrices, access audits |
| Use and analysis | Small-group filtering or joining external sources | Query limits, aggregation, inference risk assessments | Dashboard tests, query governance |
| Sharing | Recipient able to join with other sources | Recipient assessment, field and purpose limits, usage restrictions | Recipient catalog, contracts, contract tests |
| Retention | Behavioral data accumulating into overly detailed profiles | Appropriate retention periods and expiration mechanisms; limit copies | Retention policy, deletion job reports |
| Deletion & rights | Deleting main profile while keeping linkable IDs, events, or exports | Lookup across related IDs, process each store, verify requests | Audit trail, deletion results, exception reviews |
| Operations | Overly broad permissions, raw export logs, failed jobs | Periodic reviews, anomaly alerts, incident handling | Audit reports, minimized access logs |

### 10.1. Access control by both identity and purpose

Granting an analyst dashboard access does not mean letting them query the `user_id → email` table or export every event. Separate roles:

- General report viewers: see only protected group metrics.
- Authorized analytics staff: may access detailed data matching an approved purpose within a controlled environment.
- Identity mapping service: narrow permissions, access logging, restricted from unnecessary users/apps.
- Infrastructure administrators: operational privileges do not inherently include permission to exploit data for other purposes.

Permission checks must occur at the backend and data layers, not rely on hiding an “Export CSV” button on the frontend.

### 10.2. Sharing and transferring data to third parties

Assess before sharing:

1. Does the recipient need individual-level data or only aggregated metrics?
2. Can exact timestamps, location info, IPs, or persistent IDs be removed?
3. Can the recipient combine the data with their own datasets to re-identify?
4. Are they permitted to use data for their own purposes, retain it, or pass it on to others?
5. Who is responsible when valid correction/deletion requests, incidents, or scope changes occur?
6. What legal, contractual, and impact assessment requirements must be met before transfer/sharing?

If the purpose changes, scope must be re-evaluated before allowing the system to transfer data. Replacing column names with pseudonyms does not remove this assessment requirement.

### 10.3. Retaining and deleting linkable data

Indirect identifiers often reside across multiple stores under different IDs. When a valid request must be handled or data expires, the workflow must:

1. Identify **linking anchor points** and mapping tables needed to find related records, under strict access control.
2. Locate records in primary stores, analytics, events, search indexes, caches, logs, exports, third-party services, and other copies per applicable policy.
3. Execute deletion, de-identification, or processing restriction per valid requests; manage justified retention exceptions.
4. Handle cases where pseudonyms changed across versions to avoid missing old records.
5. Record outcomes, failures, retries, and backup-handling rules.
6. Verify final state and respond according to workflow.

**The tricky point:** Destroying the mapping table too early may prevent locating all events that need handling. Keeping the mapping table indefinitely perpetuates identification risk. Lifecycle and execution order must be designed from the start.

## 11. Assessing Contextual Re-Identification Potential

No single formula fits every product. A practical assessment model asks questions across five dimensions:

| Dimension | Core Question | Elevated Risk Signals |
| --- | --- | --- |
| **Uniqueness** | How many people share a combination of attributes? | Small sets, rare combinations, highly precise info |
| **Linkability** | Are there persistent keys/codes or shared data across stores? | Shared IDs, exact timestamps, same token across parties |
| **Auxiliary sources** | What other data does the processor/recipient hold? | Public lists, account data, partner datasets |
| **Accessibility** | Who can read, download, join, and run repeated queries? | Broad permissions, raw CSVs, arbitrary queries |
| **Time and scale** | How long-term, multi-session, or cross-domain is the data? | Continuous history, multi-year, multiple touchpoints |

Simple workflow:

```mermaid
flowchart TD
    A["List data and purposes"] --> B["Identify direct identifiers, persistent IDs, quasi-identifiers"]
    B --> C["Map flows and linkable data sources"]
    C --> D["Assess uniqueness and inference potential"]
    D --> E{"Is risk acceptable?"}
    E -->|Not yet| F["Reduce fields/precision, group data, separate purposes, restrict access"]
    F --> C
    E -->|Conditionally| G["Document safeguards, owner, tests, and review date"]
```

Notably, **risk changes over time**: records once hard to identify can become easier to link when new public sources emerge, systems integrate, or behavioral data accumulates sufficiently. Thus, assessment should not happen only once at launch.

### 11.1. When is a privacy impact assessment needed?

Consider a Privacy Impact Assessment (PIA) or equivalent process per applicable rules and risk levels when:

- Planning to combine multiple data sources to track activity or build user behavioral profiles.
- Using detailed location/device data, sensitive info, or datasets from which sensitive traits can be inferred.
- Sharing record-level data with a new recipient, especially when they can link it with other data.
- Adding data export features, individual lookups, or multi-filter dashboards.
- Changing processing purposes, retention periods, or access scope.

A PIA should describe purpose, necessity, data flows, auxiliary sources, risks to individuals, mitigations, residual risk, and approval/oversight accountability.

## 12. Practice Scenario: Learner Progress Report by Branch

An organization operates a learning platform with 20 branches. The training team wants to share a progress report by branch and age group with managers. Some branches only have 3–4 learners in a course, and managers possess the participant roster.

**Initial proposal:** export a CSV with `anonymous_student_id`, exact age, branch, per-lesson timestamps, and quiz scores.

Despite the column name `anonymous_student_id`, this remains high-identification-risk data because managers know the learner roster; timestamps and scores create clear differentiation in small groups. Calling it “anonymous” does not alter its actual linkability.

**Revised design after review:**

| Decision | Rationale |
| --- | --- |
| Confirm the report needs completion rate comparison and group support, not individual analysis in default exports | Reduce processing scope from the start |
| Display stats by broad age brackets and regions/branches with sufficient learners | Reduce rare combinations |
| Omit student IDs and detailed event histories from general reports | Reduce linkability |
| Enforce minimum group thresholds and restrict repeated differencing queries | Reduce small-group inference |
| If business genuinely needs to view specific learners, open a separate flow with explicit permissions and purpose | Separate individual processing from aggregate reports |
| Restrict exports, log access appropriately, and define retention | Control copy proliferation |
| Test with the smallest branch and rare filter combinations | Verify real-world risk scenarios |

### 12.1. Deployment acceptance criteria

- [ ] Design doc states the purpose of every field in the report; redundant fields removed.
- [ ] Regular viewers cannot access raw records simply by altering URLs or API parameters.
- [ ] Cannot filter down to small-group figures outside approved control thresholds.
- [ ] Repeated or differencing queries have been assessed for inference risks.
- [ ] Exports omit persistent linkable IDs and detailed timestamps if unneeded for the purpose.
- [ ] Staff needing to support individual learners use a separately authorized workflow.
- [ ] Recipient data sources and re-identification risks have been assessed.
- [ ] Retention limits, owner, copy-handling rules, and purpose-change mechanisms are in place.

## 13. Anti-Patterns and Remediation

| Anti-Pattern | Why Insufficient | Practical Remediation |
| --- | --- | --- |
| “Name removed, so it's anonymous” | Other fields can still link back | Evaluate quasi-identifiers and auxiliary sources |
| “Random UUID is not personal data” | Persistent ID still tracks the same person | Shorten lifetime, separate purposes, restrict mapping |
| “Email hash can't be reversed so it's safe” | Emails are predictable and stable hashes enable probing/joining | Consider HMAC if pseudonymization is needed; continue data controls |
| “IP isn't a person's name so it's always harmless” | Can combine with logs, timestamps, accounts, and other sources | Evaluate field by context and purpose |
| “Table only has totals so it can't expose individuals” | Overly small groups and differencing queries can leak values | Control group sizes, filters, and queries |
| “Encryption equals anonymization” | Key holders can still read it, metadata persists | Control keys and permissions; assess identifiability |
| “Partner only gets pseudonymized data so no controls needed” | Partner can join own sources or share further | Assess identifiability and bind recipients |
| “Account deleted means no personal data left” | Logs, events, IDs, and copies may remain tied to the person | Design deletion across the full lifecycle |
| “One-time risk assessment is enough” | New data sources and accumulated behavior alter risk | Re-assess upon integration, schema changes, or data releases |

## 14. Traceability Matrix from Requirements to Verification

| ID | Privacy Requirement | Control Point | Evidence |
| --- | --- | --- | --- |
| IDR-01 | Analytics events use essential fields only | Event schema, API/SDK allowlist | Contract tests showing no email or unneeded location |
| IDR-02 | No shared persistent IDs across purposes not requiring linkage | ID issuance and key management service | Config review, namespace separation tests |
| IDR-03 | Dashboard viewers cannot identify learners from small groups | Aggregation backend and filters | Filter tests, differencing query inference tests |
| IDR-04 | Access to detailed data restricted to specific business needs | Authorization middleware, data queries | Unauthorized access tests, appropriate audits |
| IDR-05 | Expiration or valid requests handled across linked records | Catalog, mapping tables, deletion jobs | Reconciliation of deletion results across stores |
| IDR-06 | Data sharing evaluated before opening new flows | Integration review process | Recipient catalog, assessment and approval records |

A traceability matrix is most useful when it includes **an accountable owner**, verification date, and actual test results. Without evidence at a control point, the requirement risks existing only on paper.

## 15. Self-Check Questions

1. An event contains only `anonymous_id`, timestamp, and lesson ID. Under what conditions can it still be data relating to an identifiable individual?
2. Why can the combination “age group + study slot + branch” be riskier than each column individually?
3. A dataset has emails hashed with SHA-256. Can it be concluded anonymous? Explain linkage and dictionary probing risks.
4. A dashboard does not show learners, yet allows filtering by branch, study slot, and age group. Which scenarios would you test to evaluate inference risk?
5. If a partner receives pseudonymized data, why is it still necessary to know which auxiliary datasets the partner owns?
6. Why must mapping table handling be planned before deleting or destroying linking keys?
7. When adding a `device_id` field to an analytics event, which parts of specs, data flows, tests, and privacy assessments must be updated?

### Applied exercise

Choose a simulated learning platform dataset containing `user_id`, `course_id`, `login_time`, `district`, `age_group`, and `completion_percent`. Do not use real learner data for practice.

Perform four steps:

1. Classify which attributes clearly identify in context and which can become quasi-identifiers; point out at least two linkage paths.
2. Describe a specific recipient, their permissions, and auxiliary data sources they could combine.
3. Design a new dataset serving the goal “compare monthly completion rates by course”, keeping only necessary granularity.
4. Write three tests with clear pass/fail outcomes, including one small-group test and one data-export permission test.

**Evaluation criteria:** A good solution must demonstrate **which data is necessary, where linkage risks arise, which controls block the risks, and what test evidence confirms it**.

## 16. Key Takeaways

- **No name does not guarantee anonymity.** An individual can still be identified through attribute combinations, persistent IDs, behavioral data, location, and auxiliary sources.
- **Evaluate in context.** Linkability and re-identification depend on group size, duration, granularity, recipient, and the data they hold.
- **Pseudonymization reduces risk but often remains linkable.** Hashing, encryption, and renaming columns do not automatically turn data into anonymous data.
- **Apply Privacy by Design across the lifecycle.** Minimize collection, separate purposes, protect mapping tables, enforce permissions, restrict exports, govern recipients, and build verifiable retention/deletion mechanisms.
- **Monitor risk as the system evolves.** Adding fields, data sources, partners, or dashboard filters can make existing data more identifiable.

In every personal data processing design, ask: **“Can a person be singled out, tracked, linked, or re-identified with this information; who has the capability to do so, and do we genuinely need that level of detail?”**
