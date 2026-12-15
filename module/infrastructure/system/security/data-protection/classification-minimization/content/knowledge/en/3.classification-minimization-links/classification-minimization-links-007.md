# Minimization and privacy

## 1. Why is data minimization part of privacy protection?

Suppose a learning platform wants to know which courses are being completed by the most learners. The development team proposes collecting email, IP address, GPS coordinates, device ID, every page-open timestamp, and the text of every learner's answers. Meanwhile, the product report only needs **completion counts by course and by month**.

Even if all data is encrypted and readable only by authorized staff, the system still knows far too much about personal behavior relative to the reporting purpose. If the database leaks, access is abused, analytical goals shift, or data is joined with external sources, the impact can far exceed the original need.

**Data minimization** reduces those risks by limiting the data collected, used, shared, and retained to what is necessary for a specific purpose. It is a key mechanism of **privacy** (personal data protection), though privacy is broader: people must be treated appropriately regarding how information about them is processed, within context, expectations, and applicable rights.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, this connection lays the foundation for designing policies from **data inventory and classification**, defining purpose and sharing scope, to **masking, collection limits, retention, deletion**, and protecting logs, copies, and test data throughout the lifecycle.

After this lesson, learners can:

- Explain why reducing data volume lowers privacy impact even before any security incident occurs.
- Distinguish minimization, information security, data classification, purpose limitation, anonymization, and personal data rights.
- Embed minimization requirements at every point in a data flow: collection, processing, sharing, monitoring, analytics, backup, and deletion.
- Assess when user-level personal data is required and when aggregated metrics or verification outcomes suffice.
- Design sample APIs, analytics events, and control policies supporting privacy by design.
- Identify residual risks such as re-identification, sensitive inference, misuse of purpose, and overdue retention.

## 2. Three related but distinct concepts

### 2.1. What does privacy care about?

Privacy is not merely "keeping data secret." A system can protect data from hackers yet still cause harm by quietly collecting unrelated info, tracking users in excessive detail, sharing data beyond reasonable expectations, or keeping data after its purpose ends.

Privacy questions to answer:

1. Do users understand **which data** is processed and **why**?
2. Is that purpose specific, appropriate, and backed by an applicable processing basis?
3. Is the data genuinely necessary and proportionate to the purpose?
4. Could processing cause inference, discrimination, excessive surveillance, or out-of-context disclosure?
5. With whom is data shared, how is it reused, and until when does it persist?
6. Where applicable, can users exercise rights such as access, correction, deletion requests, or objection through proper workflows?

The specific questions and legal rights depend on legal frameworks, data types, context, and relationships between parties. Listing these questions here is a design methodology; do not assume every right or legal basis applies identically across all jurisdictions.

### 2.2. What does minimization care about?

Minimization answers a narrower yet high-leverage question: **to achieve the defined purpose, how much data does the system truly need, at what granularity, for how many recipients, and for how long?**

It covers these decisions:

- **Is the data needed?** Drop fields that do not support the purpose.
- **What granularity is needed?** Use "eligible" status, geographic region, or counts when appropriate, instead of full raw values.
- **When is it needed?** Collect when the need arises rather than accumulating indefinitely "just in case."
- **Who needs to use and receive it?** Trim fields in APIs, events, reports, and partner payloads.
- **How long must it be kept?** Once purpose and retention obligations end, delete/anonymize per policy.

"Less data" is not a goal independent of functionality. The system must still retain **sufficient data** for business operations, security, quality, and relevant obligations.

### 2.3. How do data classification and security complement this?

| Concept | Primary question | Example | Limitation if used alone |
| --- | --- | --- | --- |
| **Privacy** | Does handling info about people align with purpose, context, rights, and reasonable expectations? | Not tracking detailed study logs when only course completion rate is needed | Must be realized through concrete processes, design, and controls |
| **Data minimization** | Can the purpose be achieved with less data, lower granularity, less sharing, and shorter duration? | Collecting only completion counts per course | Does not by itself ensure lawfulness, fairness, or security of remaining data |
| **Data classification** | How sensitive is the data, and what special obligations apply? | `CONFIDENTIAL` label for email; higher label for special verification data | Labeling alone does not decide whether data should be collected |
| **Security** | Who may access, modify, or disrupt the data, and how? | Access control, encryption, access monitoring | Well-protected data can still be over-collected or over-used |
| **Purpose limitation** | How is data used strictly for the defined purpose? | Using email to send study materials, not implicitly for other purposes | Even for a valid purpose, data volume for that purpose can still be excessive |
| **Storage limitation/retention** | When must identifiable storage end? | Deleting expired temporary data | Data may already have been over-collected before retention takes effect |

For example, **encrypting 100% of GPS coordinates does not make continuous GPS collection necessary** if the product only groups users by province/city. Conversely, **dropping GPS** does not mean remaining email data can be sent publicly or stored indefinitely.

## 3. Which privacy risks does minimization reduce?

Privacy risks do not arise only from cyberattacks. They can also arise during normal operations if designs demand or propagate excessive personal data.

### 3.1. Four pathways to harm

| Pathway | Example risk | How minimization helps |
| --- | --- | --- |
| **Excessive observation** | App logs every exact location when only transaction city is needed | Reduces frequency, duration, or precision; eliminates unneeded data |
| **Inference and linkage** | Combining access times, IP addresses, and study history to deduce personal routines | Reduces linkable attributes, limits granularity and derived data |
| **Misuse or purpose creep** | Support records reused to evaluate staff or build marketing profiles | Separates data by purpose, limits recipients and lifespan |
| **Leakage or overbroad access** | Bulk exporting customer identifiers, exposing test copies | Collects and stores less; restricts exported fields, controls copies |

Minimization reduces the **exposed data surface**. Without detailed location data, parties cannot extract that location data from the system. Still, risk does not vanish: remaining info may still link to external sources or imply sensitive attributes.

### 3.2. Dimensions that expand the "data footprint"

Use the following mental model to assess risk, **not as a standardized risk-scoring formula**:

```text
The data footprint needing protection depends on:
  number of individuals/records
  x number of attribute types
  x granularity and linkability/re-identifiability
  x duration data persists
  x number of systems and recipients
  x ease of access, copying, and inference
```

The multiplication is purely intuitive, since factors are not independent and share no common unit. It reminds teams that dropping one field from a form is insufficient if that field is already logged across ten other systems or kept for extra years.

Examples:

- **Reduce granularity:** province/city instead of per-second coordinates.
- **Reduce linkability:** count reports carrying no personal identifiers, when purpose allows.
- **Reduce recipients:** email service receives only the address and template to send.
- **Reduce duration:** delete temporary files and tokens upon expiration.
- **Reduce copies:** emit minimal events instead of copying entire customer objects.

### 3.3. Relationship to privacy by design

**Privacy by design** embeds privacy requirements from the moment products, data, and architecture are specified. Minimization is especially effective here because it can **prevent data from being generated** rather than merely bolting protections onto already-collected data.

Suggested decision sequence:

1. Describe the purpose and desired outcome.
2. List the minimal data supporting that outcome.
3. Look for ways to substitute less sensitive data or compute at the source.
4. Define where processing occurs, who receives data, when, and retention.
5. Classify remaining data, define access permissions, logging, and security controls.
6. Check risks of inference, linkage, downstream reuse, and ability to fulfill relevant rights.
7. Monitor post-launch; update whenever functionality or purpose changes.

This is iterative. A system may collect the right amount at launch yet become excessive if a feature is retired or analytics goals shift.

## 4. Connecting minimization with privacy principles

### 4.1. Purpose limitation

Purpose must be stated specifically enough to evaluate necessity. "Improve the service" is far too broad if used to justify storing all learner behavior. Break it into verifiable purposes:

- Calculate completion rate for each course.
- Send schedule reminders to enrolled learners.
- Recommend the next lesson based on the learner's own progress.
- Detect anomalous access to protect accounts.

Each purpose may require a different dataset, duration, access level, and recipients. Do not merge every activity into one "master profile" shared across all teams.

### 4.2. Transparency and user expectations

Even when data volume is small, users can still be surprised or impacted if data is used outside expectations. For instance, a single "quiz score" field could be used to rank individuals or make decisions significantly affecting them.

Therefore, minimization must accompany explaining purpose, usage scope, and relevant changes per applicable requirements. **Collecting less does not replace transparency**; transparency is likewise not a license to collect everything.

### 4.3. Processing basis and consent

Processing personal data must rest on an appropriate basis under applicable law. **Consent** may be one basis in certain situations, yet it is not a universal mechanism for all processing and does not automatically make redundant data necessary. Conversely, processing under another legal basis still requires assessing data volume and purpose limitation.

Example: when shipping physical books, a delivery address may be needed to fulfill the order. That address does not automatically need to be retained for unbounded shopping behavior profiling. Using data for a new purpose requires re-evaluating the basis and appropriate notice/workflows.

### 4.4. Data accuracy and data rights

Collecting less reduces fields needing correction and management, yet remaining info must be **accurate enough for its purpose**. Truncating a shipping address until delivery fails is under-collection. If only checking whether a user meets an age requirement, storing an accurate verification status may be better than keeping an exact birth date indefinitely.

Depending on applicable rules, systems must support requests such as access, rectification, deletion, or processing restriction. The less scattered data is, the simpler locating and fulfilling requests can become. Still, data across copies, caches, reporting systems, and recipients must remain managed.

### 4.5. Storage limitation

Collecting little data at signup while keeping every interaction event forever is not good minimization practice. Many data types hold value only briefly: verification tokens, technical logs, session caches, or exports for a specific task.

**Retention** should tie to purpose, start triggers, retention exceptions, and expiration actions. Special obligations such as accounting, auditing, or dispute handling may require longer retention; scope and conditions for those exceptions must be defined separately.

## 5. Embedding minimization into data flows

Privacy must be enforced across multiple technical and operational layers. Shortening a form while still logging raw payloads or sending full profiles to partners leaves total data exposure and misuse risk virtually unchanged.

| Stage | Privacy question | Minimization measure | Supporting control |
| --- | --- | --- | --- |
| Collection | Is this field directly relevant and necessary? | Drop fields, collect just-in-time, reduce granularity | Purpose notice, validity checks |
| Processing | Can the result be produced without storing raw data? | Ephemeral processing, compute at source, keep only results | Access control, purpose monitoring |
| Storage | Which data types must persist? | Reduce fields, isolate sensitive stores, avoid temp copies | Encryption, classification, key management |
| Query/API | Does the caller need the entire object? | Projections, row filters, masking | Authentication, contextual authorization |
| Sharing | Which data does a third party need and for how long? | Minimal API contracts, reduce identifiers, limit exports | Agreements, recipient controls |
| Analytics | Can aggregated metrics meet the goal? | Aggregation, limit identifiers, suitable time windows | Re-identification checks, query limits |
| Logging/monitoring | Must the whole request be recorded? | Technical attribute allowlists, strip secrets and payloads | Controlled log access, retention |
| Backup/testing | Can synthetic aggregated data be used? | Synthetic test sets; limit snapshots | Encryption, access permissions, copy lifecycles |
| End of lifecycle | Is the data still necessary? | TTL, deletion schedules, anonymization if appropriate | Deletion verification and exception management |

### 5.1. From purpose to data contract

Suppose a product team needs a daily report of learners completing courses. Separate what **must be known to compute** from what **need not enter the final report**.

| Data | Needed in daily course report? | Notes |
| --- | --- | --- |
| `course_id` | Yes | Identifies the course |
| Completion date | Yes | Can normalize to date instead of millisecond-exact timestamp |
| Completion count or completer count | Yes | Must define counting rules clearly |
| Learner email | Not needed in report output | Avoid sending to analytics unless another approved purpose exists |
| IP address | No | Not needed to count completions |
| Exact GPS | No | Unrelated to the defined metric |
| Submission content | No | Not needed for completion statistics |
| Learner identifier | May be needed at a unique-count step | If deduplication is required, process at source or use a purpose-built counting mechanism |

Watch for one trap: reporting "total completion events" and reporting "unique learners completing" have different data requirements. Unique counting may require deduplication before aggregation. A reasonable solution performs deduplication inside the authorized operational system and emits only the **count** to analytics—without needing to transfer all identifiers to the analytics warehouse.

### 5.2. Illustrative architecture: compute at source, share only needed results

```mermaid
flowchart LR
    U["Learner"] --> APP["Learning app"]
    APP --> OP[("Operational store<br/>controlled granular data")]
    OP --> RULE["Completion processor<br/>checks access and purpose"]
    RULE --> AGG["Aggregate/deduplicate<br/>inside trusted zone"]
    AGG -->|"'course_id, date, count'"| BI["Product reporting"]
    OP --> LIFE["Retention, deletion requests,<br/>managed copies"]
    RULE -->|"'event_type, outcome, request_id'"| LOG["Data-minimized logs"]
```

This diagram is one option, not a mandatory reference architecture. The operational store may still need personal records for learning progress, certificates, or learner history. The check needed is whether **product analytics genuinely requires moving all personal data into reporting environments**.

If a chart publishes figures for overly small groups, viewers may infer a specific individual's outcome. Before sharing aggregated tables, assess group-size thresholds, filter dimensions, consecutive query chains, and auxiliary data. Do not label every table with a `count` column "anonymous."

## 6. Useful technical design patterns

### 6.1. Collect only fields serving the current function

Suppose a newsletter subscription endpoint only needs an email. A minimal request can be:

```json
{
  "email": "reader@example.test"
}
```

A request adding legal name, occupation, birth date, and coordinates requires review. **Purpose-split DTOs** limit input fields and avoid accidentally reusing a large "profile" object.

Java example:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record SubscribeNewsletterRequest(
    @NotBlank @Email String email
) {}
```

This is an illustrative DTO only; production systems still need address verification, abuse prevention, and matching controls. Email remains data requiring protection even in a single-field request.

### 6.2. Avoid sending full profiles in events

**Design prone to over-collection and over-sharing:**

```json
{
  "event": "course_completed",
  "user": {
    "email": "learner@example.test",
    "phone": "+84000000000",
    "birthDate": "1998-01-01",
    "homeAddress": "Example address"
  },
  "courseId": "COURSE-17",
  "completedAt": "2026-11-30T10:00:00Z"
}
```

If the purpose is a daily completion-count dashboard, events sent to reporting can be replaced by an aggregated summary:

```json
{
  "metric": "course_completions",
  "courseId": "COURSE-17",
  "date": "2026-11-30",
  "count": 48
}
```

This example assumes the source system counted accurately per business definition and the receiver needs no learner identifiers. If the product wants per-user content recommendations, another flow may need `learner_id` and progress data; define a separate policy for that purpose. **Do not break legitimate personalization by assuming all data must be aggregated.**

### 6.3. Purpose-based queries and field projections

For a learner's course list, the endpoint needs only UI-displayed fields:

```sql
SELECT course_id, course_title, completion_percent
FROM learner_course_progress
WHERE learner_id = :verified_learner_id;
```

`verified_learner_id` must come from verified identity and scope, never trusting client-asserted values. Field projection is minimization; the access condition is security. Both must work together, since a three-column query still violates privacy if a caller lacks permission to view someone else's progress.

### 6.4. Logs recording only operational essentials

Inappropriate example:

```java
// Avoid: may record personal data, tokens, or private content.
log.info("request: {}", request);
```

Option focused on technical info:

```java
log.info(
    "course_completion requestId={} courseId={} result={}",
    requestId,
    courseId,
    "accepted"
);
```

Even `requestId` and `courseId` require contextual review. Logs must have separate access and retention policies; avoid combining technical identifiers into per-user behavioral histories without an appropriate purpose.

### 6.5. Retaining less information from verification outcomes

Some workflows require eligibility verification, yet the requesting party does not necessarily need all source documents. For instance, to know if a learner meets an age threshold for a program, the app can receive:

```json
{
  "eligibility": "eligible",
  "verificationMethod": "approved-provider",
  "verifiedAt": "2026-11-30",
  "expiresAt": "2027-11-30"
}
```

This is an example structure. Specific verification procedures, evidence retention, auditability, and durations depend on applicable obligations; never assume every program can immediately discard verification documents or store only a boolean flag.

## 7. Minimization and other protection techniques

Minimization does not mean ignoring data protection technologies. Each measure solves a distinct problem:

| Technique | Primary effect | Does it replace minimization? |
| --- | --- | --- |
| **Encryption** | Protects data at rest/in transit against improper access | No; post-decryption data can still be overused |
| **Display masking** | Reduces value exposed to a viewer | No; backend may still store original data |
| **Tokenization** | Replaces sensitive values with reference tokens | Not automatically; mapping vaults and linkability still need protection |
| **Pseudonymization** | Reduces direct identifier visibility, remains linkable with auxiliary info | No; in many cases still constitutes personal data |
| **Aggregation** | Converts individual data into group metrics | Can reduce personal data sharing needs, yet inference risks require checks |
| **Differential privacy** | Provides statistical guarantees on single-record influence under properly designed assumptions and parameters | Complementary analytics mechanism; does not justify initial collection purpose |
| **RBAC/ABAC** | Restricts who may use resources under which conditions | No; an authorized user may still receive more data than needed |
| **Retention and deletion** | Limits how long data persists | Part of lifecycle minimization, yet cannot undo initial over-collection |

For differential privacy, never claim "privacy guaranteed" merely by adding random noise to counts. Guarantees depend on threat models, mechanisms, privacy budget management, release practices, and implementation assumptions.

### 7.1. Anonymization and re-identification

A dataset stripped of name, email, and phone number **is not necessarily anonymous**. Birth dates, addresses, activity timestamps, study histories, or rare values can link with public data to deduce identities.

Example: a group has exactly one learner completing a specialized course on a given day. A report stating "1 completion" can reveal that person's activity if viewers already know the roster. Thus, aggregation levels must be evaluated against group sizes, filters, other available data, and multi-report inference risks.

Data classification must be **re-evaluated after transformation**, rather than automatically downgraded because columns were renamed, hashed, or summarized into an aggregated report.

## 8. Practice scenario: analyzing course completion rates

### 8.1. Problem statement

A product team wants to measure:

1. Monthly learner completion rate per course.
2. Learning drop-off counts to prioritize UX improvements.
3. Next-lesson recommendations for logged-in users.

The team plans to send all clickstreams, IP addresses, device IDs, every page-open timestamp, locations, and exercise answers to a data lake and retain them indefinitely.

These three purposes **do not require the same dataset**.

### 8.2. Purpose and data analysis

| Purpose | Potentially needed data | Can be dropped/reduced | Suitable processing place |
| --- | --- | --- | --- |
| Completion rate by course/month | `course_id`, starter and completer counts per definition; month | Email, phone, GPS, exercise answers | Aggregate at source; reporting receives only results |
| Measure learning flow drop-offs | Step type, error code, timing at needed precision; session/flow counts per policy | Exercise content, contact details, precise location | Field- and retention-limited telemetry |
| Next-lesson recommendation for individuals | Learner ID and needed progress state | Home address, phone, IDs, GPS if unrelated | Authorized recommendation service within account scope |

The third purpose may require user-level data. That does not violate minimization if the data is necessary, justified, bounded, and users are handled properly under applicable requirements. Conversely, reusing progress history to infer health status or make assessments outside learning scope introduces new purposes and risks.

### 8.3. Redesigning the pipeline

**Step 1 — Inventory:** identify where `course_completed`, `lesson_opened`, and `quiz_submitted` are generated; list columns, storage locations, recipients, and durations.

**Step 2 — Separate purposes:** the reporting pipeline receives counts by course/day or month; the personalization pipeline accesses only needed progress state within user scope.

**Step 3 — Process at source:** the app may need to know who completed a course for certificates and deduplication. Retaining identity in the operational store does not mean the reporting data lake also needs all identities.

**Step 4 — Reduce metadata:** do not default to collecting GPS, device fingerprints, full IPs, or exercise answers in reporting events. Separate security signals with appropriate purpose and retention.

**Step 5 — Check inference:** small-group reports, consecutive time/region filters, and public learner info can lead to re-identification.

**Step 6 — Retention and deletion:** raw events, if genuinely needed, carry distinct lifespans; summary tables, caches, exports, logs, backups, and test data require lifecycle management.

**Step 7 — Re-assess on change:** when the team wants to use data to predict dropout risk or segment users, evaluate the new purpose, newly needed data, suitability, and privacy risks; never implicitly reuse all old data.

### 8.4. Two outcomes to verify

The system must satisfy both simultaneously:

- **Are business outcomes good enough?** Do reports calculate completion rates accurately, do error alerts give enough signal to fix issues, and do recommendations use accurate progress?
- **Is data appropriately bounded?** Does the reporting store still hold unneeded emails/GPS, do events send excess fields, and do copies have clear retention and permissions?

Dropping fields in a way that skews completion rates or loses critical bug detection signals is an incomplete design. Justified fields may need to be added, calculations adjusted, or source-side deduplication implemented—rather than reverting to collecting and storing everything.

## 9. Governance tools and evaluating a decision

### 9.1. Data decision record

For a dataset or feature, the product team can use the following template:

```yaml
data_decision:
  feature: course_completion_dashboard
  owner: learning-product
  purpose: report_monthly_completion_rate
  data_needed:
    - course_id
    - month
    - started_count
    - completed_count
  excluded:
    - email
    - precise_location
    - quiz_answer_text
  processing: aggregate_in_operational_system
  recipients:
    - reporting_service
  classification: INTERNAL
  retention_policy: monthly-report-policy
  review_trigger:
    - purpose_changed
    - new_data_recipient
    - new_linkability_risk
```

These values are **illustrative**, not formal policy. The `INTERNAL` label here cannot be applied mechanically to every report: if small-group metrics allow inferring private info, labels and controls may need to be stricter. Retention policy must be defined by actual obligations and context.

A decision record aids traceability: who needs data, why, at what granularity, who receives it, and when to re-evaluate. It also reduces the chance a field stays stored forever because nobody remembers why it was first collected.

### 9.2. When is a deeper privacy risk assessment needed?

Signs warranting deeper review under organizational processes—potentially including a privacy impact assessment where appropriate:

- Continuous behavioral tracking, combining multiple sources, or building personal profiles.
- Large-scale processing of sensitive information or data of vulnerable groups.
- Using data to make decisions with significant impact on individuals.
- Sharing data across multiple parties, platforms, or jurisdictions.
- Applying identification, inferential analytics, or novel rules hard for users to perceive.
- Inability to identify data-reduction options while preserving the purpose.

Minimization is one risk-reduction measure within this assessment. It is not sole proof that processing is safe or legally compliant.

### 9.3. Tracking metrics

| Metric | Interpretation |
| --- | --- |
| Percentage of fields with clear purpose, owner, and retention | Measures baseline governance; inspect reasoning quality, not just document count |
| Personal fields per API/event for each purpose | Identifies flows carrying unneeded data |
| Systems holding copies of raw data | Assesses dispersion and difficulty of deletion or incident response |
| Percentage of reporting needs met via aggregated results | Shows limitation of personal data sent to analytics environments |
| Sensitive data findings in logs/tests/exports | Detects out-of-design collection and leakage channels |
| Percentage of due records processed per retention | Assesses lifespan limitation execution |
| Business error rate after minimal schema changes | Ensures reducing data preserves functionality |
| Re-evaluated new purposes or recipients | Controls expansion of data usage scope |

No "lower is always better" target fits every metric. Sometimes field counts rise because valid security or legal requirements are discovered. Evaluate **purpose, risk, and real outcomes** rather than mechanically optimizing counts.

## 10. Common misconceptions

| Misconception | Problem | Appropriate approach |
| --- | --- | --- |
| "Data is encrypted, so we can collect as much as we want." | Encryption does not address over-collection or out-of-purpose use | Reduce data from design; encrypt what must still be collected |
| "Users consented, so minimization isn't needed." | Legal basis and necessity are separate questions | Check basis, purpose, and proportionality together |
| "Removing full names makes data anonymous." | Indirect attributes can re-identify | Assess linkability, small groups, and auxiliary data |
| "Just collect little in the UI form." | Logs, SDKs, APIs, caches, and test copies may still collect more | Inventory all data creation and sharing paths |
| "Counts/aggregations are always safe." | Small groups or sequential queries can reveal individual behavior | Check inference risk and control queries/releases |
| "Existing data can freely be reused for a new purpose." | Purpose creep may violate context and established basis | Re-evaluate purpose, basis, and needed data |
| "Collecting less means dropping auth or anti-fraud signals." | Causes business failures and security risks | Define necessary signals, frequencies, and matching retention |
| "Just delete the primary copy." | Copies, logs, backups, and partners may still hold data | Manage lineage, retention, and copy-handling processes |
| "Classification is security's job; minimization is product's job." | Policies fracture across design, data, and operations | Align product, data owners, engineering, security, and privacy |

## 11. Applied exercise

A customer support application wants to analyze ticket handling times. Each ticket holds ticket ID, open/close timestamps, support group, customer email, phone number, chat transcript, document photos (if any), and complaint description.

Analytics wants to copy all tickets to the data warehouse to compute average handling time per support group.

Analyze on your own:

1. Which attributes does the purpose of computing **average handling time** truly require?
2. Must email, phone, document photos, and chat transcripts be copied? If not, at which export point can they be excluded?
3. If computing by support group and week, can data be pre-aggregated or must individual tickets be retained? What verification conditions apply?
4. How should inference risk be controlled for groups with very few tickets?
5. Should source data and reporting data share the same retention period? What controls do CSV exports, logs, and test environments require?
6. If the team later wants to predict complaint-prone customers, what new assessments does using chat transcripts or personal history require?

**Reference solution guide:** to calculate average handling time by group and week, the system can compute from open/close timestamps, assigned group, and time unit. Aggregated results suffice for many dashboards; email, phone, documents, and chat need not enter reporting systems. If exception handling or reconciliation is needed, ticket-level data can remain in a purpose-controlled processing zone rather than spreading to every analytics tool. Small-group reports require inference checks and separate retention.

### Checklist when designing a data-processing flow

- [ ] Purpose is specifically described; owner and appropriate processing basis exist.
- [ ] Every field is justified as truly necessary for purpose, quality, and safety.
- [ ] Options to omit, collect later, lower granularity, or keep only results were evaluated.
- [ ] Remaining data is classified by sensitivity and obligations.
- [ ] Each API/event/export sends only fields and records needed by the recipient.
- [ ] Joinability, re-identification, and inference risks from derived data were assessed.
- [ ] Logs, caches, copies, backups, and test environments have defined scopes and retention.
- [ ] Handling plans exist for end-of-purpose data and valid requests.
- [ ] Verification criteria confirm business goals are still met after data reduction.
- [ ] Minimization decisions are reviewed whenever purpose, recipients, or technology change.

## 12. Conclusion

**Minimization is one of the most direct ways to embed privacy into product design and data architecture.** When a value is not collected or shared, the system does not have to keep protecting it in places where it need not exist. When personal data is genuinely needed, the system must still ensure appropriate purpose, classification, access control, security, transparency, and retention limits.

In the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, view the lifecycle chain of responsibility as: **inventory data sources → determine purpose and sufficient data level → classify remaining data → limit use and sharing → mask and reduce granularity → retention, deletion, and managing logs/copies/test data**. Each step clarifies why a field exists and the conditions permitting its continued processing.

**Guiding references:** the NIST Privacy Framework provides a privacy risk management methodology; the OECD Privacy Guidelines present principles such as collection limitation and purpose specification; the EU GDPR establishes the data minimisation principle under Article 5(1)(c) where applicable; and the OWASP Logging Cheat Sheet advises against placing unnecessary sensitive data into logs. These sources shape concepts and do not replace assessing rules and policies applicable within an organization.
