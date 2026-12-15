# Use Only for Declared Purposes

> **Chapter:** Internal Data Use  
> **Scope:** Governing how employees, systems, APIs, analytics teams, and internal services use personal data **strictly for defined and appropriately communicated purposes**, without expanding to other needs simply because the data is available. This lesson connects purpose limitation, minimization, transparency, processing bases, Privacy by Design/Default, authorization, sharing, retention, deletion, data subject rights, and privacy risk assessment.

## Learning Objectives

After this lesson, learners can:

1. Explain the principle of **purpose limitation (use only for declared purposes)** and why possessing data or read permissions does not automatically grant permission to use data for any arbitrary purpose.
2. Distinguish between **defined purpose, communicated purpose, approved processing activity, legal basis, technical permission, and consent**; understand that these components must be linked but do not substitute for one another.
3. Describe scenarios of in-purpose internal data use, out-of-purpose use, secondary use, conditional use, and scenarios that must pause for evaluation.
4. Build a **purpose → activity → field → actor → operation → recipient → retention → rights** table for a real application.
5. Evaluate data reuse for analytics, reporting, marketing, machine learning/AI, testing, security, or research; recognize that purpose compatibility depends on legal frameworks and context.
6. Implement **purpose-aware authorization**, field allowlists, DTOs, scoped queries, policy registries, event/consent gates, and audit minimization in Java/Spring Boot/PostgreSQL.
7. Design review workflows when adding purposes, data sources, recipients, algorithms, retention periods, or data subject groups; coordinate Data Owner, Privacy Owner, Legal, Security, and Engineering.
8. Test purpose-compliant usage across UI, APIs, workers, analytics, logs, queues, vendors, and backups; handle rectification/erasure, objection, or consent withdrawal within applicable scope.

## 1. Having Access Does Not Mean Permission to Use for Every Purpose

A learning platform collects **email** to create accounts and send course information, stores **learning progress** so learners can resume lessons, and records **login logs** to detect anomalies.

Three internal teams want to use that data:

- The **Learning** team wants to display each learner's own progress.
- The **Marketing** team wants to combine progress and emails to send course advertisements.
- The **Analytics** team wants to export all login history, exam scores, and viewed lessons to a third-party tool to train a predictive model.

An engineer can write an SQL query pulling data from every table. Yet **physical or technical access does not prove the new purpose is permitted**. Progress data stored to support learning does not automatically become advertising data. Logs used to detect fraud do not automatically become tools to monitor individual employee productivity or build learner behavioral profiles.

**Core principle:**

> Every use of personal data must be tied to a **specific purpose and appropriate processing conditions**. The fact that data was already collected, exists in a database, or was validly viewed by an employee for another task **does not automatically authorize reuse for a new purpose**.

### 1.1. What Does “Declared” Mean?

Here, “declared” is not just typing a purpose name into a `purpose` column. In a responsible system, a purpose must be:

- **Defined:** clear, specific, and backed by a demonstrated need from the business owner.
- **Assessed:** having an appropriate processing basis and conditions under applicable law, without assuming every purpose relies on consent.
- **Transparent:** communicated to data subjects in the content, timing, and manner required by law; notices must match actual flows.
- **Bounded:** each data element, system, actor, recipient, and duration is proportionate to the purpose.
- **Enforced:** policies and code prevent out-of-scope use, including in background jobs.
- **Reviewed:** whenever purposes, technologies, recipients, or legal circumstances change.

**Publishing** a broad purpose does not automatically make every processing operation under it lawful or necessary. Nor can one quietly carry out a new purpose and retroactively update the notice to legitimize the past.

### 1.2. Desired Learning Outcome

After this lesson, when you hear “Our team already has that data,” ask:

> “For what purpose was the data collected, does the new activity fall within permitted scope, who will use which fields and why, how have data subjects been informed, and how are legal conditions and their rights safeguarded?”

## 2. Purpose Limitation Differs from Having Only One Single Purpose

A single data element can be processed for **multiple valid purposes**, provided each purpose has appropriate conditions and boundaries. The principle is not “an email can only be used once,” but rather **do not merge different purposes and bases into a blanket usage right**.

| Data | Example purpose | Same activity? | What to examine |
| --- | --- | --- | --- |
| Email | Account verification | An account-service purpose | Basis, necessity, notice, and retention |
| Email | Sending notifications for enrolled lessons | Related service activity, still needs separate definition | Recipients, frequency, and scope |
| Email | Sending ads for unrelated courses | Marketing purpose with separate conditions | Marketing rules, choice/objection where applicable |
| Learning progress | Displaying to the learner themselves | Service delivery purpose | Object authorization, accuracy |
| Learning progress | Counting completion totals | Analytical activity where identifiability can be reduced | Are personal IDs truly needed? |
| Learning progress | Scoring dropout likelihood | Creating new profiles/inferences | Purpose, impact, quality, rights, PIA/DPIA when needed |
| Login logs | Investigating anomalous logins | Security purpose | Minimal fields, retention, and permissions |
| Login logs | Evaluating learner productivity for ranking | Purpose distinct from security | Do not assume permitted just because logs exist |

**The boundary lies in the purpose and processing activity**, not merely in table names. A single email column can serve two distinct purposes with **different processing conditions and retention periods**.

### 2.1. Overly Vague Purposes Do Not Ensure Substantive Limits

Descriptions like “improve experience,” “business operations,” or “service development” may be too vague to decide:

- Is precise location truly needed, or only a region code?
- Can aggregated data be used instead of individual profiles?
- May data be sent to a new AI provider?
- Can use continue after a user closes their account?
- Does it generate inferred profiles that change how individuals are treated?

A more useful purpose is: “count lesson completion rates by course and week to adjust content, preferring aggregated data” rather than “analyze to improve.”

## 3. Distinguish Governance Layers to Avoid Formalistic “Declared” Labels

| Component | Function | What it does NOT prove |
| --- | --- | --- |
| **Business purpose** | Why the organization wants to process | Insufficient to confirm lawful processing or need for all data |
| **Processing activity** | Specific action: collect, store, use, analyze, export, share | Does not fully state who may execute and under what conditions |
| **Lawful basis/condition review** | Assessing relevant legal bases and conditions | Does not waive minimization, transparency, or security |
| **Privacy notice** | Informing subjects about processing and rights | Does not grant data-use rights or create consent |
| **Consent/preference**, if needed | Conditional choice with scope, evidence, and validity | Does not make every data element/activity permissible |
| **Purpose/data catalog** | Describing purposes, fields, sources, owners, recipients | Metadata alone does not prove code behaves properly |
| **Access control** | Who may read/edit which resources | Read access is not permission for secondary purposes |
| **Retention policy** | When data is no longer needed and end-of-life handling | Cannot cite “record retention” to keep marketing data forever |
| **PIA/DPIA**, when applicable | Assessing risks and safeguards | Does not create a legal basis if conditions are absent |

A mature workflow links these layers by **actual purpose and activity**, instead of filling in a generic `PRIVACY_APPROVED=true`.

### 3.1. Legal Scope

Under the European Union's GDPR, Article 5(1)(b) describes the principle of collecting data for specified, explicit, and legitimate purposes, and not further processing it in a manner incompatible with those purposes. Rules on further processing, including compatibility assessment where relevant, have their own structure and conditions—for example, Article 6(4) and related provisions.

**Do not mechanically apply GDPR to every system in Vietnam.** Applicable law, organizational roles, jurisdiction, data types, industry, and timing must be determined. Rules on research/archiving/statistics, special data categories, notices, consent, or rights restrictions can differ across legal frameworks. This lesson teaches **purpose-control methodology**, not legal judgments for a specific project.

## 4. How to Write a Purpose Well Enough for Governance

Each purpose should include at least:

1. **Specific outcome** sought: send tickets, maintain progress, prevent unauthorized access.
2. **Data subject groups**: learners, event registrants, employees, individual partners.
3. **Required data fields** and excluded fields.
4. **Operations**: read, update, aggregate, export, send, analyze, generate inferences.
5. **People/teams using the data** and required roles.
6. **Sources and systems** containing the data.
7. **Recipients or downstream users**, if any.
8. **Reviewed basis/conditions**, notice, and choice/consent if needed.
9. **Retention** and how data subject rights are fulfilled.
10. **Owner, version, effective date, and review triggers**.

### 4.1. From Generic Descriptions to Verifiable Purposes

**Vague description:** “Use learner data to optimize the platform.”

**More specific description:** “Count the number of learners completing each lesson per week, per course, to identify content with low completion rates; prefer aggregated reports containing no emails or identities when sufficient for the goal.”

The second description lets QA ask:

- Why is email needed if only counting people?
- Is there a minimum group size threshold in reports to prevent inferring identities?
- May analysts download detailed data or only view aggregates?
- Does the report need to retain learner IDs long term?
- Will this expand into individual profiling and ad targeting? If so, that is a new activity requiring review.

### 4.2. Do Not Confuse Purpose with Service Name

Service names like `analytics-service`, `crm-service`, or `ai-platform` are not purposes. One service can perform multiple activities with **distinct rules**. Conversely, one purpose can span multiple services and recipients.

Therefore, `purpose_id` should represent an **evaluated business objective**, not merely copy a repository or DB table name.

## 5. Data Flows Show Where Data Is Actually Used

```mermaid
flowchart TD
    USER[Learner] --> UI[Web / Mobile]
    UI --> API[Learning API]
    API --> DB[(Profile & Progress DB)]
    API --> LOG[(Security / Operations Logs)]
    DB --> PROGRESS[Display learner's own progress]
    DB --> REPORT[Aggregated course statistics]
    DB --> MODEL{New AI purpose?}
    MODEL -->|Not yet reviewed| BLOCK[Do not transfer data]
    MODEL -->|Conditions met| APPROVED[Approved pipeline]
    DB --> MAIL{Newsletter purpose?}
    MAIL -->|Conditions not met| STOP[Do not send]
    MAIL -->|Conditions met| SENDER[Scoped sender]
    DB --> BACKUP[(Backup / Archive)]
    DB --> RIGHTS[DSAR and lifecycle]
    PREG[Purpose + Data Catalog] -.-> API
    PREG -.-> REPORT
    PREG -.-> MODEL
    PREG -.-> MAIL
    PREG -.-> RIGHTS
```

Checking only the main database tables is insufficient:

- The UI or SDK may collect and send extra data before the API processes it.
- Queues may carry full payloads, and workers may reuse them after a user withdraws a choice.
- Warehouses hold data combined from multiple purposes.
- APM/logs may create copies of information outside operational purposes.
- Backups or archives may retain data after the primary activity ends.
- A vendor may use data for independent purposes if left uncontrolled.

A reliable purpose assessment must **cross-check diagrams against actual requests, events, schemas, queries, and vendors**, not just intended descriptions.

## 6. Classifying Internal Data Use

| Activity | Initial decision status to examine | Reason |
| --- | --- | --- |
| Learner views their own progress | May fall within assessed service scope | In-purpose, yet still requires authentication and object authorization |
| Assigned instructor views their class progress | Conditional by role and cohort | Requires real task, scoped to class/fields |
| Support agent opens a ticket they are resolving | May fall within support scope | Does not authorize viewing others' tickets |
| Ops team counts weekly completions | Review reporting scope and aggregation capability | Does not automatically need email, address, or device ID |
| Marketing downloads all customer emails for ads | Different purpose, requires separate assessment | Cannot be inferred from CRM permissions |
| Data Scientist puts logs in personal notebook | Review source, purpose, and processing location | Experimentation environments are still data use |
| AI vendor receives raw learning data | New purpose/recipient, assess accordingly | Cannot be enabled simply because the SDK has an import button |
| Security team analyzes IPs to detect attacks | May belong to an independent security purpose | Limit fields, permissions, and retention |
| Retaining records required under verified obligations | Separate purpose/obligation | Do not use statutory records for marketing |
| Employee views a friend's profile out of curiosity | Incompatible with task | Out-of-purpose access even if account has broad read rights |

**Do not use an “internal” label to assume everything is safe.** Internal describes the organizational position of the accessor, **not a processing basis**. Nor should every internal use case be assumed to require consent: conditions must be determined by purpose and applicable law.

## 7. Purpose-to-Field Matrix for a Learning Platform

This is a learning example, **not a legal basis conclusion** for a specific product.

| Purpose ID | Specific purpose | Data that may be needed | Actor/consumer | Data not automatically needed |
| --- | --- | --- | --- | --- |
| `account_sign_in` | Authenticate and manage sessions | Account identifier, credentials, session status | Auth Service | Progress, health info, contacts |
| `show_my_progress` | Display subject's own learning progress | `learner_ref`, `lesson_id`, `completion_status` | Learning API | Home address, other transaction history |
| `teacher_assigned_review` | Instructor supports learners in assigned class | Progress data for the relevant class | Assigned Teacher Service | All learners across all tenants |
| `weekly_course_report` | Count completions by course and week | `course_id`, time bucket, counts | Reporting Service | Email, phone number, address |
| `account_security` | Detect login anomalies | Timestamp, event, metadata per policy | Security Operations | Learning content, orders unless needed |
| `optional_newsletter` | Send updates outside service notifications | Email and separate choice/basis | Marketing Sender | Scores, sensitive info |
| `dropout_prediction` | Predict dropout risk | Undefined, necessity must be reviewed | Model Pipeline post-review | Do not automatically use all collected data |
| `vendor_course_statistics` | Provide contractual aggregate metrics | Approved aggregates only | Vendor Reporting API | Raw individual profile sets |

If the `/learning-progress` API serves both instructors and learners, **purpose and subject** must still be checked per caller. Do not reuse the same DTO containing all data for every consumer.

### 7.1. Same Field, Different Permissions and Retention

`learner_ref` may be needed in the progress DB to link lessons, yet not needed in statistical dashboard exports. `email` may be needed for service notifications, while a marketing campaign has its own basis, notice, choice, and retention.

Do not cite “this field is valid in purpose A” as a reason to automatically include it in purpose B.

## 8. Purpose Limitation Must Pair with Data Minimization

Purpose limitation answers **“used for what?”**; minimization answers **“how much and at what granularity?”** The two principles support each other.

For example, the purpose “evaluate lesson effectiveness” does not prove the need for:

- Every learner's email.
- GPS and device details.
- All search history.
- Payment data.
- Health data or sensitive information.
- Full identifiable assignment texts.

If only **the number of people completing each lesson** is needed, design an aggregated report instead of exporting raw personal data. Evaluate small groups and the risk of inferring identities if results will be widely shared.

### 8.1. Multi-Dimensional Data Reduction

| Dimension | Question | Appropriate reduction direction |
| --- | --- | --- |
| **Field type** | Is this field needed? | Drop or replace with a lower-information signal |
| **Precision** | Is second-level precision or GPS needed? | Group into time buckets or regions when sufficient |
| **Frequency** | Must every single click be collected? | Needed events or interval aggregates |
| **Subject count** | Is the entire user population needed? | Relevant cohort/assessed sample only |
| **Viewer scope** | Who needs raw details? | Projections, role/object permissions |
| **Retention** | How long is identifiable data needed? | TTL, disposition per purpose |
| **Recipients** | Must the whole table be transferred? | Contracts, DTOs, aggregates, or compute at source |

**Hiding names with UUIDs** does not automatically make data anonymous if the UUID links back to an individual. Evaluate re-identification risk before sharing or publishing results.

## 9. Purpose-Based Authorization: Access Control Beyond Roles Alone

A support agent may hold `ROLE_SUPPORT`, yet cannot read every learner profile because of it. A system may simultaneously need:

- **Actor:** real, authenticated person/service.
- **Purpose:** defined activity.
- **Operation:** read, edit, aggregate, export, send.
- **Resource:** specific ticket, class, learner, order.
- **Fields:** fields genuinely needed for the operation.
- **Context:** assigned task, tenant, time, status.
- **Condition:** privacy rules, currently active choices, specific requirements.
- **Recipient:** endpoint or receiving party if data moves externally.

### 9.1. Example: “Authorized Employee, Wrong Purpose”

A support agent has permission to read learner profiles to resolve tickets. After resolving them, they export emails and learning scores to build a private marketing list.

Here there may be no hacker incident; however, the activity **changed the purpose of use and exceeded task scope**.

Multi-layer controls are needed:

1. Allow opening profiles only when linked to an assigned task.
2. Return only fields matching the ticket type.
3. Do not grant bulk export rights to all support agents.
4. Separate reporting/marketing endpoints and enforce policies for separate purposes.
5. Audit appropriately to detect anomalous access without logging excess PII copies.
6. Disciplinary/remediation processes under internal policy for improper access.

### 9.2. A Role-Carrying JWT Does Not Prove Every Purpose

JWTs or OAuth scopes can support authorization, but **do not replace processing-purpose decisions**. `scope=read:users` does not know:

- Whether a real task exists.
- Whether reading this specific account is permitted.
- Which fields are needed.
- Whether exporting to a partner is permitted.
- Whether processing conditions changed or were withdrawn.

Do not treat a valid broad token as grounds to continue a flow whose purpose is no longer appropriate.

## 10. Secondary Use: Neither Prohibited nor Permitted by Default

**Secondary use/further processing** is using existing data for a purpose different from the original purpose. The new purpose must be examined against the **applicable legal framework and real conditions**.

Common scenarios:

- Transactional email → marketing newsletter.
- Learning data → dropout risk scoring.
- Payment data → customer ranking for ads.
- Security logs → monitoring employee productivity.
- Customer support transcripts → training language models.
- Store-locator location → building long-term travel histories.
- Survey-collected data → sharing with research partners.

There is no universal rule that “every new purpose requires consent” across all systems; nor is there a rule that “same company means reuse is allowed.” Where law provides a compatibility assessment or other basis for further processing, **the assessment must actually be performed**, rather than deciding based on a generic keyword.

### 10.1. Questions to Evaluate a New Purpose

1. How was the original purpose described and communicated?
2. How specific is the new purpose—substantively related or an independent purpose?
3. Given the relationship and collection context, to what extent could subjects **reasonably expect** further use?
4. Are there concerns regarding data types, especially sensitive data, children's data, or inferred data?
5. What potential impacts on individuals exist: surveillance, discrimination, loss of control, adverse decisions?
6. What safeguards exist: field reduction, appropriate pseudonymization, permissions, system separation, short retention, aggregation?
7. What are the applicable legal bases and conditions for further processing, and are there specific rules/exceptions?
8. Must notices be updated, new choices obtained, or related rights fulfilled prior to processing?
9. Are there new recipients, processing locations, subprocessors, or algorithms?
10. Who approved the decision and recorded the evidence?

**When answers are missing**, do not enable unapproved new processing flows, and do not insert a generic `improve_service` purpose ID to bypass the gate.

### 10.2. Note on Research and Statistics

In some legal frameworks, archiving in the public interest, scientific/historical research, or statistical purposes have specific rules, conditions, or safeguards. **Do not slap a “research” label on something to exempt it from all obligations.** Internal statistics used in dashboards do not inherently carry the right to retain identifiers indefinitely. Real purpose, needed data, aggregation plans, obligations, and appropriate protections must be defined.

## 11. Decision Workflow When Another Team Requests Data

```mermaid
flowchart TD
    REQ[Data usage request] --> SPEC[Describe actor, purpose, activity, fields, and subject group]
    SPEC --> OWNER[Data Owner checks need and lower-data alternatives]
    OWNER --> EXIST{Approved matching processing activity exists?}
    EXIST -->|Yes| MATCH[Verify scope/role/field/resource/retention]
    MATCH --> COND{Current conditions met?}
    COND -->|Yes| ENFORCE[Allow exact scope with runtime controls]
    COND -->|No| BLOCK[Do not execute; clarify or review]
    EXIST -->|No| PRIV[Privacy/Legal reviews new purpose, law, notice, rights, risk]
    PRIV --> RISK{Design adjustments or extra assessment needed?}
    RISK -->|Yes| REDUCE[Reduce data / purpose / recipients, PIA-DPIA if needed]
    REDUCE --> PRIV
    RISK -->|Conditions met| APPROVE[Authorized decision, version/effective date]
    APPROVE --> IMPLEMENT[Implement policy, DTO, authz, retention, and tests]
    IMPLEMENT --> ENFORCE
    BLOCK --> SPEC
    ENFORCE --> MONITOR[Minimal audit, rights, monitoring, and review]
```

The flowchart illustrates a governance workflow. **Having an existing policy** only allows processing within its exact scope and while **conditions at execution time remain valid**. An `APPROVED` decision is not a permanent license for every field added in the future.

### 11.1. Decision Outcomes Should Be Clear

| Status | Meaning | Action |
| --- | --- | --- |
| `PERMIT_SCOPED` | Used for approved purpose, data, users, and conditions | Execute with field limits, authz, and appropriate audit |
| `CONDITIONAL` | Requires extra conditions such as valid choice or task-scoped grant | Do not execute prior to verification |
| `REVIEW_REQUIRED` | Purpose, basis, scope, or recipient unclear | Route through assessment workflow; do not auto-allow |
| `DENY` | Out of scope, prohibited, or disallowed per applicable decision | Block and provide re-request path if appropriate |
| `SUSPENDED` | Existing flow suspended due to conditions/risk | Halt within exact scope, investigate, and remediate |

“Unclear” does not mean “allowed for convenience,” nor does it automatically prove a violation occurred. It is a signal to **resolve missing information before enabling a new flow**.

## 12. Consent, Preferences, and Independent Processing Bases

Purpose limitation is **not synonymous** with an “I agree” checkbox. A system may process data in situations governed by different legal bases under applicable law.

### 12.1. Three Scenarios to Separate

**Service notifications:** The system sends a course enrollment confirmation email within the selected functionality. Basis, notices, and related conditions must be assessed; do not rely on marketing consent.

**Optional newsletter:** If the activity is designed around consent, the system needs appropriate evidence for the **newsletter purpose**, not inferred from accepting account terms.

**Security logs:** Certain security processing may have an independent basis or obligation. Do not force attack detection to depend on newsletter consent; still minimize fields and enforce retention.

### 12.2. One Consent Flag Does Not Cover Every Purpose

```text
subject_ref + purpose_id + context + effective_state
```

is usually more useful than:

```text
subject_ref + consent=true
```

A bare `consent=true` does not specify which purpose the user permitted, which content version, what scope, or whether it was partially withdrawn.

However, **do not force every activity to record consent** if it has another verified processing basis. Per-activity **purpose gates** are needed rather than a single system-wide condition.

### 12.3. When a User Withdraws Choice, Workers Must Not Rely on Stale Cache

Example:

```text
09:00  User opts in to newsletter
09:05  System schedules campaign
10:00  User withdraws consent or exercises opt-out
10:10  Sender prepares to send from old queue
```

At 10:10, the worker must evaluate **the current active status and conditions** for the newsletter purpose; do not send because a snapshot was created before withdrawal. Sync mechanisms need appropriate freshness, retries, idempotency, and vendor reconciliation.

## 13. Data Use in Analytics, Warehouses, and BI

Data warehouses often combine multiple sources: CRM, learning activity, security logs, billing, and tickets. **Technical consolidation does not consolidate purposes.**

A team might only need weekly course completion rates, yet the warehouse lets them download emails, grades, and detailed interaction histories.

### 13.1. Rules for Aggregated Reports

Define purpose `weekly_completion_statistics`. If the goal is purely statistical, consider:

```sql
-- PostgreSQL illustration:
SELECT course_id,
       DATE_TRUNC('week', completed_at) AS completion_week,
       COUNT(*) AS completion_count
FROM lesson_completion
WHERE completed_at IS NOT NULL
GROUP BY course_id, DATE_TRUNC('week', completed_at);
```

The query outputs neither emails nor learner names. Still, **results for an extremely small group** can allow inferring an individual via other data. When publishing externally or sharing broadly, evaluate re-identification potential, purpose conditions, and appropriate aggregation thresholds.

### 13.2. Purpose-Scoped Data Marts

Measures to consider:

- Create **views/materialized views** containing only fields needed for approved reports.
- Separate identifying data from analytical metrics when the task does not need it.
- Restrict rows/tenants/courses an analyst may access.
- Do not let reporting service accounts query all raw PII by default.
- Control exports, notebooks, and copies to test environments.
- Monitor schema/ETL changes that introduce new sensitive fields.

**Authorization at the warehouse layer is insufficient** if a dataset labeled “analytics” is reused for multiple unassessed secondary purposes.

## 14. Data Use in Development, Testing, and Technical Support

An internal operational purpose does not justify putting production personal data into every environment.

### 14.1. Cases Prone to Purpose Drift

- Copying the production DB to a personal laptop to reproduce a bug.
- Sending tickets containing ID document photos to external AI tools or public forums.
- Using real records to seed staging environments.
- Enabling full request/response logging while debugging and forgetting to disable it.
- Sending errors containing tokens or emails to an unapproved vendor APM.
- Sharing screenshots of user profiles in overly broad group chats.
- Keeping CSV exports without owners or expiry dates.

### 14.2. Proportionate Measures by Need

1. Prefer **verified fake or synthetic data** whenever bugs can be reproduced with it.
2. If real records are unavoidable, define purpose, required fields, basis/conditions, permissions, and environment.
3. Mask/reduce data without losing characteristics needed for testing.
4. Grant access **by task and duration**, do not transfer files arbitrarily.
5. Track generated copies; keep data out of repositories and long-term logs.
6. Establish deletion processes upon completion and verify copy removal.
7. For remote vendor support, review permissions, jurisdiction, contracts, and audits.

A `testData=true` flag does not stop real data from being personal data. Pseudonymizing with IDs can still be linked back.

## 15. Data Use for AI, Profiling, and Automated Decisions

A model trained on learner data can generate **new inferred data**, such as dropout risk, course conversion likelihood, or interest level. This may still be personal data even if not directly entered by the learner.

### 15.1. Questions Before Running Training

| Question | Reason |
| --- | --- |
| What is the specific training purpose? | “Improve AI” is too broad |
| Does input data align with original purpose/further-processing conditions? | Avoid purpose creep |
| Are emails or persistent identifiers needed? | Reduce linkability and exposure |
| Can synthetic, fake, or on-device/source learning be used? | Reduce need to export PII |
| Is children's data or sensitive info involved? | Special conditions and risks |
| Does the vendor use training data for its own purposes? | Roles, contracts, onward transfer |
| Does the model significantly impact decisions affecting individuals? | Transparency, rights, and review under law |
| Is there a mechanism to correct inputs, contest, or review outcomes? | Limit harm from inaccurate data |
| How long are training data, embeddings, and prompt logs kept? | Retention per copy and purpose |
| Is a PIA/DPIA or in-depth review required? | Screening per law and risk level |

**Do not treat all AI processing as prohibited**, nor treat an AI service contract or import feature as sufficient proof of purpose and processing conditions.

### 15.2. Do Not Abuse the “Anonymous” Label

`SHA256(email)`, persistent UUIDs, vector embeddings, timestamp sequences, and learning histories can still enable identification/cross-source joining. Evaluate actual re-identification risk rather than relying on name removal.

## 16. Security Purpose Is Not Unlimited Surveillance Authority

Collecting IPs, session metadata, or failed-login events can serve security within an assessed scope. Yet **a security purpose does not justify keeping all user behavior indefinitely**.

Examples:

- Detecting suspicious logins may need timestamps and relevant metadata; it does not automatically need assignment text or private messages.
- An investigation-support log cannot be defaulted to evaluating employee productivity.
- Anti-fraud functionality does not automatically open access to address books, continuous location, or clearly unrelated data.
- Emergency/break-glass access must have appropriate scope, justification, authority, time limits, and review.

### 16.1. Emergencies and Exceptions

An internal `emergency_access` rule **is not a blanket legal exception**. When safety protection or service recovery is needed, review actually applicable conditions, enforce least privilege, audit, and revoke post-event. Do not hardcode `purpose=security` to bypass all privacy controls.

## 17. Data Retention Must Tie to Purpose, Not “Keep as Long as Account Exists”

Data can have **multiple end points** because each purpose differs.

| Data group/activity | When needed | What to define |
| --- | --- | --- |
| Learning progress | While learner continues using the service and related conditions remain active | Account scope, inactivity, retention per policy |
| Newsletter emails | While marketing activity has valid conditions | Stop when conditions lapse, suppression only when truly needed |
| Security logs | When needed to protect systems and per approved policy | Needed fields, access rights, log retention |
| Transaction records | Serving transactions and obligations that may exist independently | Retention and verified exceptions |
| Support records | Resolving requests and related valid needs | How long kept after ticket closure |
| Analytics data | Approved statistics or analysis | Can de-identify/aggregate earlier |
| Training sets/embeddings | Assessed model purpose | Versioning, copies, deletion/reduction, vendors |
| Backups/archives | Recovery or separate retention obligations | Lifecycle, use restrictions, post-restore handling |

A valid legal hold may require preserving **a specific set of evidence**. That does not automatically permit continuing to use other fields for marketing or analytics. Once the hold lifts, review remaining obligations and dispose appropriately.

### 17.1. When Backups Are Restored

If a deletion or purpose-cessation decision occurred after the backup date, restoring should not **put data back into out-of-scope active processing**. Mechanisms to record and replay relevant decisions or reconcile before letting restored systems execute flows on old data are required.

Do not use technical difficulty to invent legal exceptions; build practical controls, appropriate retention, and honest responses.

## 18. Data Subject Rights Can Change Ongoing Use

Purpose limitation is tightly coupled with data subject rights, depending on applicable legal conditions.

### 18.1. Real-World Scenario

A learner requests correction of contact details and objects to receiving ads. The system has multiple copies:

- Account DB.
- Newsletter email sender.
- Task cache.
- Reporting warehouse.
- Mail delivery partner.
- Archives and backups.

If only the account DB is updated, the sender may continue using the old email. Therefore, purpose governance must identify **which activities and systems a right impacts, and how to confirm completion**.

| Right or event | Impact to assess |
| --- | --- |
| Access request | List data, purposes, sources/recipients within statutory scope; protect others |
| Rectification | Identify authoritative source and copies used for decisions |
| Erasure | Check ended purposes, retention, specific exceptions, vendors/backups |
| Restriction of processing | Block activities within restricted scope when right applies |
| Objection | Check specific rules by purpose/basis; do not apply one formula to all activities |
| Withdraw consent | Stop future consent-based processing within withdrawn scope; do not disable activities with independent bases |
| Data portability | Determine data types and right conditions, do not dump entire entities |
| Automated decision review | Check legal conditions and explanation/human review measures |

An activity previously marked “approved” **does not remain permissible regardless of changes in the subject's choices, relationship, and data**.

## 19. Governance: Who Decides Purposes, Who Enforces Limits?

| Activity | Product/Processing Owner | Data Owner | Privacy Owner | Legal/DPO by role | Engineering | Security/QA |
| --- | --- | --- | --- | --- | --- | --- |
| Propose new purpose | **A/R** business | C | C | C | C | I |
| Justify needed fields and data | C | **A/R** | C | C if needed | R mapping | C |
| Review basis and conditions | C | C | R coordinate | **C/specialist** per authority | I | C |
| Assess notice, rights, privacy risk | C | R real data | **A/R** review process | C | R evidence | C |
| Design purpose registry, DTO, scope | C | C | C | I | **A/R** | R tests |
| Implement consent/preference gate if needed | C | C | R requirements | C | **A/R** | R tests |
| Review sharing/AI/vendors | **A** proposal | R fields/source | R privacy | C | R technical | C |
| Retention/disposition | C | **A** business need | C privacy rights | C obligations | **R** execution | R verification |
| Check internal misuse | C | C | C privacy impact | C when needed | R data/evidence | **A/R** technical investigation |
| Fulfill DSAR across purposes | I | R copies/sources | **A/R** coordination | C exceptions | R actions | C |

RACI is an **internal governance example**, not a determination of who is controller/processor or DPO under law. Final duties and authority must be defined by the organization; a DPO, where present, has independent advisory, monitoring, and mandate functions. **Management risk acceptance does not replace mandatory legal obligations.**

### 19.1. Conflict Between Business Need and Purpose Limits

If Marketing says “emails are already there so we can grab them,” the Data Owner must ask for the use case, need, and scope. Privacy/Legal reviews basis, notice, rights, and conditions. Engineering demonstrates pipeline isolation and testing. Authorized approvers decide under governance if the proposal meets all conditions.

Without a valid conclusion, **do not activate secondary flows** merely because a campaign deadline is approaching.

## 20. Purpose Records: Machine-Readable Does Not Mean Machines Make Legal Decisions

A purpose registry helps multiple services share an **approved rule set**, yet the catalog itself needs strict review and edit permissions.

### 20.1. Sample Purpose Record YAML

```yaml
purpose_id: weekly-course-completion-report
processing_activity_id: learning-weekly-report
description: Count lesson completions by course and week
approval_status: DRAFT
data_owner: learning-product-owner
processing_owner: learning-analytics-owner
privacy_owner: privacy-program-owner
data_subject_groups:
  - learners
source_systems:
  - learning-progress-store
required_fields:
  - course_id
  - completion_timestamp
operations:
  - aggregate
permitted_consumers:
  - approved-reporting-worker
permitted_recipients: []
output:
  allowed_granularity: course_and_week
  direct_identifiers_allowed: false
scope:
  tenants: assigned_tenant_only
lawful_basis_review_ref: PENDING_LEGAL_REVIEW
notice_ref: PENDING_NOTICE_CHECK
retention_policy_ref: PENDING_RETENTION_REVIEW
rights_workflow_ref: learner-rights-workflow
pia_dpia_screening_ref: PENDING_SCREENING
evidence_status: NOT_TESTED
review_triggers:
  - change_purpose
  - new_field
  - new_recipient
  - change_retention
  - new_data_subject_group
```

This is an **unapproved instructional template**. `DRAFT`, `PENDING`, and `NOT_TESTED` cannot be treated as valid active operations. Organizations need real review processes; policies may vary by sector or law, and a catalog does not unilaterally determine the scope of rights.

### 20.2. Metadata Must Be Rich Enough for Real Decisions

| Field | Function |
| --- | --- |
| `purpose_id` | Specific purpose and version |
| `processing_activity_id` | Activity executing the purpose |
| `data_categories/fields` | Permitted or required list |
| `actors/operations` | Who may perform which action |
| `data_subject_groups` | Relevant subject groups |
| `record_scope` | Tenant, resource, time |
| `recipients` | Vendors/consumers receiving data |
| `basis/conditions` | Reference to valid assessment |
| `notice_ref` | Corresponding transparency text |
| `choice_rule` | Choice/consent condition if relevant |
| `retention_ref` | Retention limit, legal hold, and disposition |
| `rights_workflow_ref` | Workflow for access, rectification, erasure, restriction |
| `risk_review_ref` | PIA/DPIA or privacy risk screening when needed |
| `owner/approver/version` | Accountability, approvals, and history |
| `runtime_evidence` | Proof that limits actually operate |

**Especially avoid** `purpose=all`, `fields=*`, or `recipients=any` for personal data without specific basis and limits.

## 21. Java/Spring Boot: Implementing a Context-Aware Purpose Gate

The Java 17/Spring Boot illustrations below are **design slices**, not a standalone production application. Interfaces, identity sources, policy catalogs, and repository layers still must be implemented. **A policy gate does not reach legal conclusions**; it enforces rules verified by authorized people.

### 21.1. Defining Context and Decisions

```java
import java.util.Set;

public enum PurposeDecision {
    PERMIT,
    DENY,
    REVIEW_REQUIRED
}

public enum DataOperation {
    READ,
    UPDATE,
    AGGREGATE,
    EXPORT,
    SEND
}

public record PurposeUseRequest(
    String actorId,
    String purposeId,
    DataOperation operation,
    String resourceReference,
    String recipientId,
    Set<String> requestedFields
) {}

public record PurposeUseResult(
    PurposeDecision decision,
    String reasonCode,
    String approvedPolicyVersion,
    Set<String> permittedFields
) {}
```

**Do not trust a client-supplied `actorId`.** In a real system, identity must come from an authenticated session, service identity, verified principal, or corresponding trusted source; `resourceReference` must undergo object-level authorization.

### 21.2. Policy Catalog and Resource Authorization

```java
import java.util.Optional;
import java.util.Set;

public interface PurposePolicyCatalog {
    Optional<ApprovedPurposePolicy> findActive(String purposeId);
}

public interface ApprovedPurposePolicy {
    String version();
    boolean actorAllowed(String actorId);
    boolean operationAllowed(DataOperation operation);
    boolean recipientAllowed(String recipientId);
    Set<String> allowedFields();
    boolean requiresCurrentChoice();
}

public interface ResourceAuthorization {
    boolean isAllowed(
        String actorId,
        String resourceReference,
        DataOperation operation);
}

public interface CurrentChoiceChecker {
    boolean satisfiesRequirement(String actorId, String purposeId);
}
```

`CurrentChoiceChecker` is only a hypothetical interface. In production, choice belongs to the **data subject**, not necessarily the same identity as a worker/service `actorId`. Design proper identification and verification of **the right subject, purpose scope, validity, and evidence**, rather than treating `actorId` as the learner ID in every case. The example below focuses on purpose/field gate logic and notes extension points.

### 21.3. Service Denying Unapproved Purposes and Out-of-Scope Fields

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class PurposeUsePolicyService {
    private final PurposePolicyCatalog policies;
    private final ResourceAuthorization resources;
    private final CurrentChoiceChecker choices;

    public PurposeUsePolicyService(
            PurposePolicyCatalog policies,
            ResourceAuthorization resources,
            CurrentChoiceChecker choices) {
        this.policies = policies;
        this.resources = resources;
        this.choices = choices;
    }

    public PurposeUseResult evaluate(PurposeUseRequest request) {
        if (request == null || request.purposeId() == null
                || request.operation() == null
                || request.requestedFields() == null) {
            return deny("INVALID_CONTEXT");
        }

        var policy = policies.findActive(request.purposeId())
            .orElse(null);

        if (policy == null) {
            return new PurposeUseResult(
                PurposeDecision.REVIEW_REQUIRED,
                "NO_ACTIVE_APPROVED_PURPOSE",
                "none",
                Set.of());
        }

        if (!policy.actorAllowed(request.actorId())
                || !policy.operationAllowed(request.operation())
                || !policy.recipientAllowed(request.recipientId())) {
            return deny("ACTOR_OPERATION_OR_RECIPIENT_OUT_OF_SCOPE");
        }

        if (!resources.isAllowed(
                request.actorId(),
                request.resourceReference(),
                request.operation())) {
            return deny("RESOURCE_NOT_AUTHORIZED");
        }

        if (!policy.allowedFields().containsAll(
                request.requestedFields())) {
            return deny("FIELD_OUT_OF_SCOPE");
        }

        if (policy.requiresCurrentChoice()
                && !choices.satisfiesRequirement(
                    request.actorId(), request.purposeId())) {
            return deny("CHOICE_NOT_SATISFIED");
        }

        return new PurposeUseResult(
            PurposeDecision.PERMIT,
            "ALL_SCOPED_CHECKS_PASSED",
            policy.version(),
            request.requestedFields());
    }

    private static PurposeUseResult deny(String reason) {
        return new PurposeUseResult(
            PurposeDecision.DENY, reason, "none", Set.of());
    }
}
```

**Mandatory limitations to understand before using:**

- `findActive` must return only policies with **trusted review, validity, and approval authority**, preventing clients from editing the registry to become `APPROVED`.
- `actorAllowed`, `resourceAuthorization`, and `allowedFields` must handle **tenant, owner, task assignment, record volume, frequency, processing region, and inferred data** per use case.
- `choices.satisfiesRequirement(actorId, purposeId)` in the example is **simplified**: a real app must verify the choice of the **relevant data subject**, not just the calling service, with scope/evidence/version/timestamp when needed.
- **Do not apply a choice/consent gate to every activity**: `requiresCurrentChoice` is only appropriate when a specific policy identifies it as a processing condition.
- A `PERMIT` result must be **enforced in queries/DTOs/recipient adapters**, not by serializing entire entities.
- Do not use stale policy caches after permissions, subject status, or purposes change; design fail-safe behavior and appropriate monitoring.
- When no policy is found, `REVIEW_REQUIRED` **is not PERMIT**; yet a marketing preference failure must not automatically shut down a function that has an independent condition and separate policy.

### 21.4. Dedicated DTO for Learner Screen

```java
import java.util.UUID;

public record MyProgressResponse(
    UUID lessonId,
    String lessonTitle,
    String completionStatus
) {}
```

A minimal DTO prevents `LearningProgressEntity` from acquiring `healthFlag`, `deviceId`, or `riskPrediction` and accidentally exposing them in the API. However, a DTO **does not replace** object-level authorization: learner A cannot read B's data simply because the response only has three fields.

### 21.5. Purpose-Bound Endpoint That Does Not Trust Request-Supplied Purpose

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/progress")
public class MyProgressController {
    private final PurposeUsePolicyService purposePolicy;
    private final LearningProgressService progress;

    public MyProgressController(
            PurposeUsePolicyService purposePolicy,
            LearningProgressService progress) {
        this.purposePolicy = purposePolicy;
        this.progress = progress;
    }

    @GetMapping("/{lessonId}")
    public MyProgressResponse get(
        @PathVariable UUID lessonId,
        @CurrentActor AuthenticatedActor caller
    ) {
        var request = new PurposeUseRequest(
            caller.id(),
            "show_my_progress",
            DataOperation.READ,
            lessonId.toString(),
            null,
            Set.of("lessonId", "lessonTitle", "completionStatus")
        );

        var decision = purposePolicy.evaluate(request);
        if (decision.decision() != PurposeDecision.PERMIT) {
            throw new AccessDeniedForPurposeException();
        }

        return progress.readOwnLessonProgress(caller, lessonId);
    }
}
```

`@CurrentActor`, `AuthenticatedActor`, `LearningProgressService`, and `AccessDeniedForPurposeException` are hypothetical application components. Hardcode `show_my_progress` **on the server side**; do not let clients switch the purpose to `security_investigation` to request broader access.

`readOwnLessonProgress` must still filter to the **right learner, tenant, and lesson**. The policy service in the example does not by itself prove the caller's ownership over that data.

## 22. PostgreSQL: Managing Purposes and Auditing Usage

A governance schema can track purposes, permitted fields, actors/operations, and approved assessments.

```sql
CREATE TABLE privacy_purpose (
    purpose_id TEXT PRIMARY KEY,
    description TEXT NOT NULL,
    processing_owner TEXT NOT NULL,
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN (
            'DRAFT', 'UNDER_REVIEW', 'APPROVED',
            'SUSPENDED', 'RETIRED'
        )
    ),
    lawful_basis_review_ref TEXT,
    notice_ref TEXT,
    retention_policy_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE purpose_field_rule (
    purpose_id TEXT NOT NULL
        REFERENCES privacy_purpose(purpose_id),
    field_key TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    actor_scope TEXT NOT NULL,
    allowed BOOLEAN NOT NULL,
    PRIMARY KEY (
        purpose_id, field_key, operation_name, actor_scope
    )
);

CREATE TABLE purpose_use_decision_event (
    event_id UUID PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    policy_version TEXT,
    decision TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    correlation_reference TEXT
);
```

This is only an **instructional schema**. Production needs version/approval history, tenant, recipient, data subject group, subject-right state, policy-to-resource mapping, modification permissions, audit data retention, and constraints/queries suited to data scale.

**Audit records themselves can also be personal data** if they reference employees/learners; there is no need to store full requests or entire profile contents to prove an out-of-scope purpose was denied.

### 22.1. Query to Find Approved Purposes Missing Control Info

```sql
SELECT purpose_id, processing_owner, data_owner
FROM privacy_purpose
WHERE approval_state = 'APPROVED'
  AND (
    lawful_basis_review_ref IS NULL
    OR notice_ref IS NULL
    OR retention_policy_ref IS NULL
    OR effective_from IS NULL
  );
```

The result is a **metadata alert**, not an automatic conclusion of unlawful activity. Activities may have differing notice conditions; a real registry should allow `NOT_APPLICABLE_WITH_REASON` per review rather than forcing every case into the same notice type.

### 22.2. Query to Detect Unmapped Fields

```sql
SELECT field_key, COUNT(*) AS rule_count
FROM purpose_field_rule
WHERE allowed = TRUE
GROUP BY field_key
ORDER BY rule_count DESC;
```

This query only lists **fields that already have at least one allow rule** and their rule counts; it **cannot detect fields with zero mapping**, because those fields do not appear in the table. To detect fields without rules, a reliable **data catalog/schema inventory** is needed to compare against, for example:

```sql
-- Assuming data_catalog_field(field_key) exists.
SELECT c.field_key
FROM data_catalog_field AS c
LEFT JOIN purpose_field_rule AS r
  ON r.field_key = c.field_key AND r.allowed = TRUE
WHERE r.field_key IS NULL;
```

`data_catalog_field` is a **hypothetical** catalog table not present in the DDL above. The example shows how to avoid a check that looks comprehensive yet actually misses data not yet entered into rules.

### 22.3. Purpose Expiry Must Reach Runtime

```sql
SELECT purpose_id, effective_until
FROM privacy_purpose
WHERE approval_state = 'APPROVED'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Expired rules in the registry **must not continue permitting actions in services** once past the expiry timestamp. Conversely, shutting off rules too aggressively could disrupt essential operations; differentiate by purpose and conditions.

## 23. JUnit Testing: Disallowing Unapproved Purposes or Fields

The following tests emphasize **gate behavior**, not legal conclusions.

### 23.1. Unit Test with Hypothetical Stub Policy

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class PurposeUsePolicyServiceTest {

    @Test
    void unknownPurposeIsNotPermitted() {
        PurposePolicyCatalog emptyCatalog =
            purposeId -> Optional.empty();

        ResourceAuthorization allowResource =
            (actorId, resourceRef, op) -> true;

        CurrentChoiceChecker allowChoice =
            (actorId, purposeId) -> true;

        var service = new PurposeUsePolicyService(
            emptyCatalog, allowResource, allowChoice);

        var request = new PurposeUseRequest(
            "report-worker",
            "new-unreviewed-marketing",
            DataOperation.EXPORT,
            "learner-dataset-ref",
            "unreviewed-recipient",
            Set.of("email", "learningProgress"));

        var result = service.evaluate(request);

        assertNotEquals(PurposeDecision.PERMIT, result.decision());
        assertEquals(
            "NO_ACTIVE_APPROVED_PURPOSE", result.reasonCode());
    }
}
```

This is a test **against an empty-rule catalog**, not a full real-system test. Integration tests must verify caller permissions, row/field/recipient scope, choice state for the **right subject**, policy TTL, behavior on cache failure, SQL/DTO logic, and export flows.

### 23.2. Integration Test Matrix

| Scenario | Outcome to verify |
| --- | --- |
| Learner A views A's progress | Allowed within assessed scope |
| Learner A changes ID to B's progress | Denied; B's record is not disclosed |
| Support agent without a ticket | Does not open profile solely via Support role |
| Analyst requests course aggregates | Returns exact metrics; does not return email by default |
| Analyst requests extra health-score field | Blocked/reviewed if field is outside purpose |
| Marketing requests progress data for ads | Not allowed solely because data is available |
| New purpose lacks a policy | `REVIEW_REQUIRED` and pipeline does not run |
| Approved purpose has expired | Old rule is not used to permit |
| New vendor replaces recipient | Review contract/role/notice and test field scope |
| Learner withdraws newsletter choice | Sender/queue does not use stale state |
| Audit log records decision | Does not contain full request/excess PII |
| AI training adds sensitive data | Triggers review, does not inherit purpose implicitly |
| Tenant switch or instructor reassignment | Class/resource permissions are re-checked |
| Restoring old backup | Does not resurrect deleted data or withdrawn choices into active flows |
| Legacy data has unclear purpose | Do not slap on a new purpose to “validate” it |
| Feature shuts down/retires | Access stops and appropriate retention/disposition applies |

**Use fake/synthetic data when testing**; do not replicate real personal profiles into uncontrolled environments.

## 24. Common Violation Scenarios: Valid Purposes Expanded in Code

### 24.1. Anti-Pattern: Deserializing and Serializing Entire Entities

```java
// Counter-example: exposing full entity when report only needs totals.
@GetMapping("/reports/learning")
public List<LearningProgressEntity> report() {
    return repository.findAll();
}
```

If the entity has emails, inferred scores, device logs, and sensitive notes, the reporting endpoint leaks beyond need. The fix is **queries/projections scoped to the reporting purpose**, restricting callers, and DTOs with reviewed field lists.

### 24.2. Anti-Pattern: Treating Logs as a Warehouse for Every Analysis

**Flawed mindset:** “System logs already have timestamps and IPs, so let's use them to measure who works hardest.”

**Better:** Determine whether this is an independent purpose, what conditions apply, whether aggregated metrics suffice, what transparency and permissions are required, and who may actually access it.

### 24.3. Anti-Pattern: Client-Supplied Purpose

```json
{
  "purpose": "security_investigation",
  "subjectId": "other-user-id",
  "exportAll": true
}
```

Do not let clients assert privileged purposes to bypass policy. The purpose for an endpoint/task must be **bound by the system to approved capabilities**; permissions on the subject and resource must be verified independently.

### 24.4. Anti-Pattern: Inconsistent Policy and Behavior

The notice says “data is used to display progress,” yet the event pipeline still sends lesson histories to a marketing SDK. This is a **gap between disclosure and reality**, which cannot be fixed by merely editing a paragraph or claiming “the SDK was installed for convenience.”

Data flows/limits must be corrected, basis and transparency evaluated per obligations, impact of past processing assessed, and appropriate remediation applied.

## 25. When Purpose Changes, Who Needs to Do What?

A purpose-change request should not just be a ticket saying “add email column to export.”

### 25.1. Minimum Change Review

1. **Product/Processing Owner:** explain the new purpose and real value; avoid generic `business_analytics`.
2. **Data Owner:** identify sources, fields, necessity, accuracy, alternative data sources, and data lineage.
3. **Privacy/Legal:** check legal bases/conditions, assess further processing where relevant, notice/choice obligations, rights, and limits.
4. **Security:** check security, access controls, and special data.
5. **Vendor Owner:** review role, contracts, onward transfers, location, and retention if an external recipient is involved.
6. **Engineering:** implement policy/field allowlists/DTOs, version tags, pipeline isolation, workers, and audits.
7. **QA:** test unmet-condition flows, excess fields, recipients, object authorization, choice withdrawal, and backup/restore.
8. **Authorized Approver:** decide scope and conditions, without signing off on behalf of legal conclusions.
9. **Operations:** monitor execution, review schedules, incidents, and subject rights responses.

### 25.2. Recording a Pending Decision

```yaml
change_request_id: purpose-change-example-027
current_purpose: show_my_progress
proposed_purpose: dropout_prediction
data_owner: learning-product-owner
requested_data:
  - lesson_completion_history
  - lesson_timing
  - stable_learner_reference
alternatives_considered:
  - course_level_aggregate
  - limited_feature_set
  - local_processing
legal_review: PENDING
privacy_risk_review: PENDING
notice_change_assessment: PENDING
rights_effect_assessment: PENDING
vendor_review: NOT_APPLICABLE_PENDING_CONFIRMATION
decision: NOT_APPROVED
execution_enabled: false
```

Do not flip `execution_enabled` to `true` just because the purpose has a name. Approver, conclusion, scope, tests, and effective date must be verified.

## 26. Rules When a Declared Purpose Is No Longer Applicable

A project may pivot or shut down:

- SMS feature is discontinued.
- Newsletter campaign ends.
- Analytics vendor is replaced.
- A predictive algorithm is retired.
- User closes their account.
- Data Owner transfers to another department.
- Reports shift to an aggregated model.

When a purpose ends, evaluate:

1. Which collection, processing, and sharing flows must stop?
2. Which recipients still hold copies or process on behalf of the organization?
3. Which specific retention periods/exceptions remain active?
4. Can data be deleted, de-identified, or converted into genuine aggregates?
5. Which other purposes with **independent bases** still need the data?
6. Must notices, registries, contracts, permissions, or user settings be updated?
7. How will you verify data does not reappear via queues/restores?

**Closing one purpose does not mean deleting all records across all systems if valid obligations or other purposes remain.** Conversely, retaining data for one obligation does not permit continuing use for the ended purpose.

## 27. Monitoring and Evidence of Purpose-Compliant Execution

| Metric/control | What does it detect? | Remember |
| --- | --- | --- |
| % of activities with purpose and owner | Governance gaps | Having a name does not prove right purpose |
| % of API/warehouse fields mapped | Excess fields or missing justification | Actual data flows must be tested |
| Number of `REVIEW_REQUIRED` requests handled | New needs awaiting review completion | Do not default to treating requests as violations |
| Accesses outside tickets/assignments | Internal misuse | Audits must avoid copying profile contents |
| DTO exact-field test pass rate | No accidental PII added when entities change | Does not replace record-level auth checks |
| Recipients outside sharing register | SDK/vendor drift | Needs network and contract review |
| Expired purposes still emitting events | Config/runtime mismatch | Check workers, queues, and schedules too |
| Choice-withdrawal enforcement rate on senders | Actual marketing/choice controls | Needs send-time check and vendor reconciliation |
| Copies lacking retention mapping | Data lingering without clear reason | Backups, APM, DLQs, notebooks are often missed |
| DSAR coordination completion rate | Do purposes/lineage support rights? | ACK does not mean action completed |
| High privacy risks lacking mitigation | Activities likely to harm individuals | Risk scores do not replace legal bases |
| Post-release purpose changes without review | Bypassed change control | Connect reviews to CI/CD and feature flags |

### 27.1. Do Not Over-Audit to Prevent Over-Use

To detect out-of-purpose use, there is no need to store every query alongside all personal results. Store **actor reference, purpose ID, operation, resource group, outcome, policy version, timestamp, and correlation ID**, protected with appropriate retention.

An audit trail itself can reflect employee or individual behavior, so its own purpose, viewing permissions, and retention must be managed.

## 28. Privacy Risk and PIA/DPIA When Using Data for New Purposes

Internal data use can still cause **privacy harm** without any hack: excessive monitoring, misjudgment, discrimination, loss of autonomy, or disclosure to people without need.

For example, using learning progress to predict “unfit to continue studying” can affect a user's educational opportunities. Examine:

- Purpose and less intrusive alternatives.
- Data sources, quality, error rates, and bias.
- Children or vulnerable groups.
- Reliability and how outputs are used.
- Is there meaningful human review when conditions require it?
- Transparency conditions and access/rectification/objection/review rights under law.
- How long inferences, models, and vendors retain information.
- PIA/DPIA assessment when law or risk requires it.

**Do not invent a threshold like “risk score 15 requires a DPIA”** unless grounded in applicable regulation. Internal scores only aid discussion; law and processing characteristics determine specific obligations.

## 29. Common Mistakes

| Mistake | Why is it wrong? | How to handle it |
| --- | --- | --- |
| “The company collected it, so we can use it however we want” | Personal data has purpose and boundaries | Bind purpose, basis, rights, and owner |
| “It's in the privacy notice so it's definitely valid” | Transparency does not create processing authority | Review conditions, necessity, and scope |
| “One consent covers everything” | Consent has scope/conditions and can be withdrawn | Purpose-specific choice when applicable |
| “Same company, so no review needed” | Internal use can still change purpose | Review new processing activity |
| “DB read access means export is allowed” | Authz differs from purpose | Field/object/purpose/recipient gates |
| Lumping all analytics into `improve_service` | Cannot verify needed data | Describe specific use case, reduce data |
| Using security logs to evaluate productivity | Purpose shift without review | Define new purpose, conditions, and impact |
| Returning full entity in reporting APIs | Out-of-purpose info exposed | Exact-field projection/DTO |
| SDK sends data before required consent | UI fails to control background flows | Block SDK, test network traffic |
| Caching consent for 15 minutes before sending | Fails to respect current status | Send-time validation and reconciliation |
| Using production data to test every tool | Creates unnecessary copies/recipients | Fake data, controlled environments |
| Opening `purpose=security` to bypass all checks | Abuse of security purpose | Scope, authz, TTL, review |
| Calling UUIDs anonymous | Can still be re-linked | Real assessment, minimization |
| Keeping data because “might use for AI later” | Lacks specific purpose and retention | Do not collect/retain beyond assessed need |
| Treating an `APPROVED` rule as valid forever | Conditions/purposes can change | Versioning/effective date/review triggers |
| Only editing the notice after an SDK already ran | System still processes outside conditions | Fix data flow, assess impact and remediate |
| Marking done after sending vendor deletion request | Execution unconfirmed | Track per party/system |
| Accepting risk to bypass the law | Risk acceptance does not legalize processing | Halt/adjust, authorized review |
| Checking only backend, ignoring SDKs/queues | Purpose can expand in secondary flows | Inventory and E2E/network tests |
| Not checking when a purpose ends | Data/workers keep running beyond need | Disable, retain, delete, and reconcile |

## 30. Case-Based Exercises

### Exercise 1 — Learner Email and New-Course Advertising

**Context:** Email is collected for sign-in and sending notifications about enrolled courses. Marketing wants to send ads for new courses to all learners.

**Task:** Distinguish original and new purposes, required fields, conditions to evaluate, notice, and choice if required by law. Write a risk statement from the individual's perspective.

*Hint:* Having an email does not prove marketing permission. Separate service/newsletter senders, scoped choices, and objection/withdrawal rights where applicable.

### Exercise 2 — Analyst with Broad Warehouse Access

**Context:** Reporting team only needs weekly per-lesson completion counts, yet has read access to tables containing emails, scores, and IPs.

**Task:** Write a purpose-to-field map, propose minimal queries/views, authz, and export tests.

*Hint:* Separate aggregates from PII, check small groups, restrict notebooks/exports, do not rely solely on `SELECT` privileges.

### Exercise 3 — Login Logs Used for Staff Evaluation

**Context:** Security stores login logs to detect anomalies. A manager wants timestamps to score hourly productivity.

**Task:** Explain why this is likely a new purpose, which legal/governance questions must be checked, and alternatives.

*Hint:* Do not invoke `purpose=security` as unlimited usage authority; consider employee expectations, notice obligations, and impacts under applicable law.

### Exercise 4 — Putting Support Tickets into an AI Tool

**Context:** Support agents want to summarize tickets with an external chatbot. Tickets contain emails, payment history, and health narratives.

**Task:** Draw the data flow, identify the new recipient/purpose, evaluate data minimization, vendor, prompt logs, retention, and PIA/DPIA screening.

*Hint:* Real data may be unnecessary; consider redaction, internal models, minimal inputs, and contract review.

### Exercise 5 — Read Access Does Not Mean Proper Purpose

**Context:** An employee with `ROLE_SUPPORT` opens an acquaintance's profile without a ticket, then downloads a CSV.

**Task:** Design actor-purpose-resource-field-operation controls and minimal audit; create a detection, remediation, and prevention plan.

*Hint:* Object authorization, assigned task checks, separate export permission; audits without full profiles.

### Exercise 6 — Consent Withdrawn, Yet Worker Keeps Sending

**Context:** A user turns off newsletters; the web UI updates properly, but the sender pulls from a queue prepared minutes earlier.

**Task:** Propose state and sync protocols, send-time rules, retries/alerts, evidence, and response.

*Hint:* Distinguish marketing consent from service emails; check sufficiently fresh status by purpose and correct subject.

### Exercise 7 — Original Purpose Expires

**Context:** The platform discontinues SMS service. Learner phone numbers still exist in CRM, logs, warehouse, and SMS vendor.

**Task:** Plan purpose retirement: flows to stop, retention, recipients, other purposes with independent bases, and backup handling.

*Hint:* Do not default to deleting everything or keeping everything; decide per dataset, purpose, and real obligations.

### Exercise 8 — Dropout Prediction Model

**Context:** AI team wants to use progress, scores, clickstreams, and age to auto-classify learners into risk tiers and decide support levels.

**Task:** Define the new purpose, truly needed fields, subject impacts, lower-data alternatives, feedback mechanisms, and PIA/DPIA screening.

*Hint:* Inferred data can still be personal data; examine accuracy, bias, rights, and independent purpose.

### Exercise 9 — Analytics SDK Sends New Data on Its Own

**Context:** After an app update, an SDK sends URLs containing account IDs and learning attributes even though internal docs only approved aggregated statistics.

**Task:** Identify the policy-vs-network gap, steps to block processing, vendor reconciliation, and conditions before re-enabling.

*Hint:* Real inspection is needed, not just updating the notice; if data was transmitted, check incident handling and remediation obligations.

## 31. Checklist for Using Internal Data Strictly for Declared Purposes

- [ ] Activity has a **specific purpose**, owner, and clear business outcome.
- [ ] Purpose has been assessed against actually applicable legal bases/conditions.
- [ ] Notices and collection match actual processing operations.
- [ ] Does not use “already published” as a license to collect or use all data.
- [ ] Data/fields are mapped to purposes and less intrusive options were tested.
- [ ] Actor, operation, subject group, tenant, resource, and time scope are defined.
- [ ] System read access is separated from permission to use for a new purpose.
- [ ] APIs use consumer-specific DTOs/projections, never serializing whole entities.
- [ ] Queries/reports retrieve only needed columns and records; aggregates are checked for re-identification.
- [ ] Secondary tasks (analytics, marketing, AI, profiling) do not auto-inherit the original purpose's basis.
- [ ] Change review workflow exists for changes to purpose, source, field, law, partner, or processing region.
- [ ] Purpose registry has versions, validity dates, owners, reviewers, and trusted approval authority.
- [ ] `REVIEW_REQUIRED` and missing policies are never interpreted as `PERMIT`.
- [ ] Consent/preferences (when needed) are checked for the **right subject and purpose** at processing time.
- [ ] Essential activities with independent bases do not mistakenly depend on marketing choices.
- [ ] Support agents and instructors view only data within assigned tasks/resources.
- [ ] Service accounts lack export/bulk permissions beyond specific needs.
- [ ] SDKs, logs, APM, queues, DLQs, caches, notebooks, warehouses, and backups are all in the data map.
- [ ] Vendors/recipients, subprocessors, and onward transfers are reviewed for role, purpose, fields, and retention.
- [ ] Real PII is not placed into AI/test/staging outside assessed scope.
- [ ] Inferred data/embeddings/pseudonymous IDs are evaluated for linkability.
- [ ] Retention/disposition matches specific purposes, copies, and obligations; legal holds are scoped and reviewed.
- [ ] Access, rectification, erasure, objection, restriction, or choice withdrawal rights work across relevant systems per applicable law.
- [ ] Restores do not resurrect validly stopped or deleted data/activities.
- [ ] Privacy risk/PIA/DPIA is reviewed when law and risk require it.
- [ ] Exact-field, authz, network, choice, worker, export, and retention integration tests exist.
- [ ] Audit captures purpose/actor/operation/decision while avoiding logging excess personal content.
- [ ] Mechanisms exist to detect, stop, investigate, and remediate out-of-purpose access.
- [ ] When a purpose ends, an owner decides on stopping flows, coordinating copies, and reviewing remaining valid conditions.
- [ ] All exceptions are authorized and bounded; risk acceptance never replaces legal obligations.

## 32. Summary

1. **Using data strictly for declared purposes means enforcing purpose limitation on real data**, not just adding a generic sentence to a privacy notice.
2. **Having data, read access, a contract, or consent for purpose A does not automatically permit purpose B.** Each activity must have corresponding conditions and scope.
3. **Purposes must be specific enough to verify:** who uses it, which fields, doing what, on which resources, shared with whom, kept how long, and what rights data subjects have.
4. **Secondary use requires evaluation**, neither prohibited nor permitted by default; examine law, purpose nexus, collection context, impact, and safeguards.
5. **Policies must enter runtime:** purpose gates, object authorization, field allowlists, DTOs, consent/choice when needed, audit minimization, and E2E tests.
6. **Internal teams can also misuse purposes**: analytics, marketing, support, AI, logs, and staging all require clear boundaries.
7. **Data Owner, Privacy Owner, Legal, Security, and Engineering share distinct responsibilities**, with approvals and evidence upon change.
8. **Purposes have lifecycles**: when changing or ending, stop flows lacking conditions, review retention, recipients, and rights, and prevent old data from restoring into stopped activities.

> **Most important question at design/code review:** “Which *data* is the action using, to fulfill which assessed and properly communicated *specific purpose*, by *whom* on *which resource*, under *what conditions and recipients* — and what real evidence shows no internal flow, SDK, report, or worker is **quietly using the data outside that scope**?”
