# What Is Privacy by Design

**Chapter:** Privacy by Design  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — learn how to protect privacy across the entire personal data lifecycle, from purpose specification, minimizing collection, and transparent notice to data subject rights; practice designing, managing sharing, retention, deletion, and conducting privacy impact assessments.

Imagine a learning platform launching a study reminder feature. The product team wants to know who is falling behind, engineers propose logging all click events, the data team wants to retain history indefinitely to train AI models, and the email provider asks to receive the full learner profile. Right before the release date, the organization finally asks: "Do we need to add a section to the privacy policy?" Even after adding a notice and encrypting the data, many design choices have already created **excessive collection demands, difficulty restricting access, and difficulty deleting data once the purpose ends**.

**Privacy by Design (PbD)** is the practice of **embedding privacy protection requirements into objectives, architecture, business flows, user interfaces, data, system defaults, and operational controls from the design phase**, and maintaining them throughout the entire product lifecycle. Instead of treating privacy as an issue to be patched after an incident or after a feature goes live, PbD turns it into a **verifiable quality condition** of products and services.

The core point is not "never process personal data." A system may still need data to deliver a service, protect accounts, fulfill valid obligations, or support users. PbD requires teams to **specify the purpose, verify necessity, limit scope and impact, choose less intrusive alternatives whenever possible**, and then prove that the controls actually operate.

> **Note on law and standards:** This lesson examines PbD as a design and governance methodology. Under the GDPR, the concept of **data protection by design and by default** is set out in Article 25 with its own specific conditions and assessment factors. Do not assume that every organization and country is subject to the same articles, formulas, or technical requirements. A technical approach that "looks private" does not replace assessing the legal basis for processing, notice, individual rights, and obligations under applicable regulations. This is educational material, not legal advice.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **Privacy by Design** and why it must start from purpose specification, data architecture, and user experience.
2. Present the **seven foundational principles** commonly associated with Ann Cavoukian's Privacy by Design framework and apply them at the product level.
3. Distinguish **PbD**, **Privacy by Default**, **Security by Design**, **Data Protection by Design**, **privacy notice**, and **legal compliance**.
4. Translate privacy requirements into **acceptance criteria**, configuration, data contracts, access controls, and pre-release tests.
5. Apply PbD across **data minimization, purpose-bound processing, access control, transparency, third-party management, retention/deletion, AI, and fulfilling data subject rights**.
6. Identify risks, trade-offs, cross-functional responsibilities, and when a **PIA/DPIA** is needed based on context.

## 2. Why Is Privacy by Design Needed?

A feature may work according to business requirements yet still create privacy risks due to **defaults, auxiliary data, copies, or new purposes**. Those risks are often hard to remediate once a product has scaled.

| Initial decision | Consequence if privacy is not considered | Opportunity to embed PbD |
|---|---|---|
| Registration form asks for every field that might be useful later. | Excessive collection; hard to explain why phone number, date of birth, or address is needed. | Collect only fields needed for the current purpose; collect more at the appropriate moment. |
| API returns the full user object; frontend displays only a few fields. | Excess data still reaches the client and may be stored in caches/logs. | Design responses by purpose and permission; exclude unneeded fields by default. |
| SDK logs all behavioral events. | Tracking exceeds expectations; data is hard to govern and shared with many parties. | Review the purpose and data of each event before enabling it. |
| Data warehouse keeps copies indefinitely "for later analysis." | Data accumulates, becomes hard to delete, and processing locations are hard to identify. | Retention schedules, data lineage management, aggregation measures, and identifier limits. |
| Create a "Delete account" button without designing downstream flows. | UI record disappears, while data remains in BI, vendors, or backups. | Design deletion and reconciliation workflows from the start, accounting for valid exceptions. |
| Add an AI feature using previously collected data for a different purpose. | Out-of-scope reuse, inaccurate inferences, or significant impact. | Assess the new purpose, necessity, risks, rights, and explanation mechanisms before deployment. |

**Remediation costs** can include changing schemas, splitting data pipelines, tracking down untracked copies, amending partner contracts, and resolving individual complaints. Early design does not eliminate every risk, but it helps avoid **hard-to-reverse decisions** and reduces reliance on post-incident remediation.

### PbD Is Not "Adding a Checkbox"

A consent checkbox does not fix an API returning excess data, unrestricted access permissions, data persisting longer than necessary, or a system lacking deletion mechanisms. Consent — when it is an appropriate basis — is only **one part** of processing; other principles such as minimization, purpose limitation, security, and transparency still need to be addressed.

## 3. Where Does Privacy by Design Start and How Far Does It Extend?

PbD should begin as soon as the team discusses **a product need or processing activity**, rather than waiting for final legal sign-off.

~~~mermaid
flowchart LR
    A["Idea / objective"] --> B["Define purpose and context"]
    B --> C["Assess required data and risks"]
    C --> D["Design architecture, UX, defaults"]
    D --> E["Implement controls and data contracts"]
    E --> F["Testing, review, and approval"]
    F --> G["Operate, monitor, and fulfill rights"]
    G --> H["Review retention, deletion, or cease processing"]
    H -->|"Purpose / technology changes"| B
~~~

Three layers of work operate together:

1. **Organizational** defines purpose, legal basis, roles, risk level, and accountable owners.
2. **Product and engineering** operationalize the purpose by limiting data, recipients, permissions, defaults, and data flows.
3. **Operations** verifies what is actually happening in the system, handles individual requests, and monitors sync failures, deadlines, and changes.

Therefore, an approved PbD document while the live system still logs out-of-scope data is **incomplete**. Conversely, a strong encryption library does not by itself prove that a processing activity has a valid purpose or legal basis.

## 4. The Seven Foundational Principles of Privacy by Design

The Privacy by Design framework popularized by **Ann Cavoukian** is commonly presented as **seven foundational principles**. This is a **design guidance framework**; putting it into practice requires turning it into enforceable requirements, workflows, and checks.

| Principle | Brief meaning | Design question |
|---|---|---|
| **1. Proactive not Reactive; Preventative not Remedial** | Proactively prevent issues instead of merely fixing consequences. | Before release, what is the biggest risk and how do we prevent it? |
| **2. Privacy as the Default Setting** | Default settings provide appropriate protection without forcing users to figure out how to disable excess collection. | If the user changes no settings, what does the system process? |
| **3. Privacy Embedded into Design** | Privacy is an architectural and process requirement, not an add-on. | Are there acceptance criteria in the backlog, schema, API, and tests? |
| **4. Full Functionality — Positive-Sum, not Zero-Sum** | Seek solutions that achieve both functionality and privacy, rather than assuming one must be sacrificed. | Can the purpose be achieved in a less intrusive way? |
| **5. End-to-End Security — Full Lifecycle Protection** | Protect data across the entire lifecycle from collection, use, storage, and sharing to end of life. | Does data remain in secondary systems, partners, or backups after the purpose ends? |
| **6. Visibility and Transparency — Keep it Open** | Processing practices must be transparent and verifiable. | Can individuals and accountable owners tell what the system is actually doing? |
| **7. Respect for User Privacy — Keep it User-Centric** | Design around the rights, reasonable expectations, and agency of individuals. | Can users understand, choose, and exercise their rights through appropriate channels? |

### 4.1. Proactive and Preventative

Identify risks early during **product discovery**, vendor review, data design, and threat modeling. If a new product plans to display learning scores to enterprise managers, it is necessary to determine **the exact program, recipients, authority, and impact** before building the reporting screen. Waiting until a learner's B2C profile is accidentally exported to add a tenant filter is a late reaction.

### 4.2. Privacy as the Default

If an individual has not opted into an optional activity requiring consent, do not automatically enable that tracking where the law requires an affirmative action. A new account should not automatically expose its profile more broadly than needed. **Defaults** also apply to retention periods, sharing scope, view permissions, data exports, log granularity, and third-party connections.

### 4.3. Embedded into Design

Product requirements must specify purpose and data; UI presents information and choices; backend enforces permissions; databases and warehouses manage scope; DevOps deploys secure configurations; deletion workflows cover wherever data exists. If there is only a line saying "privacy compliant" at the bottom of a ticket, it is hard to verify that requirements actually entered the architecture.

### 4.4. Positive-Sum, Not Zero-Sum

For example, to analyze assignment submission errors, engineering can use error codes, app version, and a time-limited correlation ID instead of full answer content and screenshots. Many incidents can still be diagnosed while reducing personal data. However, **positive-sum does not mean all trade-offs vanish**: accuracy, security, cost, and proportionality still need to be evaluated when choosing measures.

### 4.5. Full Lifecycle Protection

Data needs protection not only in transit and at rest. Teams must design **accurate collection, proper use, access control, copy control, timely retention, and deletion/restriction/anonymization as appropriate**, along with incident recovery mechanisms that do not accidentally restore data that should no longer be processed.

### 4.6. Visibility and Transparency

Notices must match API requests, logs, recipients, and actual processing behavior. Records of purposes, data inventories, design decisions, tests, and relevant operational events are needed; **transparency does not mean publicly exposing security secrets or other people's personal profiles**.

### 4.7. Respect for the Individual

Users need to know why data is collected, what choices exist, how to access/rectify/delete or object where rights apply, and how to receive responses. The experience should avoid dark patterns that pressure users into enabling optional purposes; groups needing accessibility support must also have suitable channels.

## 5. Distinguishing Privacy by Design, Privacy by Default, and Related Concepts

| Concept | Focus | Example | Does not replace |
|---|---|---|---|
| **Privacy by Design** | The entire process of embedding privacy into decisions, architecture, and operations. | Designing study reminders with minimal data, access controls, retention limits, and rights workflows from the start. | Determining legal basis and applicable obligations. |
| **Privacy by Default** | What happens when the user takes no proactive action to change settings. | Profiles are not public automatically; optional SDKs run only once required conditions are met. | Full lifecycle assessment processes. |
| **Security by Design** | Confidentiality, integrity, availability, and safety of the system. | Authentication, intrusion prevention, encryption, key management. | The question of whether the data actually needs to be collected or reused. |
| **Data minimization** | Data must be adequate, relevant, and limited to what is necessary for the purpose. | Not requesting GPS when only saving lesson progress. | Full requirements around transparency, legal basis, and rights. |
| **Purpose limitation** | Sufficiently specific purpose; controlling data use beyond the specified purpose. | Not using security logs to score employee performance without a separate assessment. | Security protection or setting retention limits. |
| **Privacy notice** | Explaining processing activities and rights/choices to individuals. | Purpose–data–retention–recipient table. | Technical controls if the system behaves differently from the notice. |
| **Privacy Impact Assessment (PIA) / DPIA** | Assessing impacts and risks of processing activities according to scope/law. | Reviewing risks when generating a dropout prediction score and sending it to enterprise managers. | Implementing the proposed measures. |
| **Privacy by Policy / compliance paperwork** | Rules, policies, governance evidence. | Assessment templates or data handling procedures. | Actually embedding controls into the product. |

**Scenario:** encrypting all GPS logs with a strong algorithm. This may be a **Security by Design** measure, but if the learning app does not need GPS and still collects it continuously, the activity may **fail to meet minimization goals**. Privacy by Design asks "do we need GPS?" **before** asking "how should we encrypt GPS?"

## 6. From Principles to Testable Design Requirements

A user story should specify **business requirements, required data, boundaries, and acceptance criteria**.

### Example Requirement Without PbD

> "As a learner, I want the system to remember my last lesson position so I can resume conveniently."

This requirement does not say what data will be collected, who it is synced with, how long it is kept, or how it is handled when the learner closes their account.

### Rewritten as a Controlled Requirement

**Purpose:** save the most recent lesson for the right account/enrolled course.  
**Required data:** internal learner ID, course ID, last lesson ID, progress state if needed.  
**Not collected by default:** home address, phone number, GPS location, second-by-second mouse action sequences.  
**Recipients:** the progress service and authorized components needed to deliver the feature.  
**Retention:** must be bound to an approved rule aligned with the course/account lifecycle and valid obligations; do not invent arbitrary numbers.  
**Rights:** provide means for lookup, correction, and handling deletion requests within actual scope.

### Example Acceptance Criteria

- **AC-01:** When a learner saves lesson position, the API accepts only fields in the approved schema.
- **AC-02:** User A's account cannot read or write user B's progress, even if the client alters the learner ID in the request.
- **AC-03:** The display API response does not include email, phone, date of birth, or unnecessary profile fields.
- **AC-04:** Related SDKs and events do not automatically record exercise content or detailed clickstreams just to save the last lesson.
- **AC-05:** Data is tagged with a defined purpose ID, Owner, and retention rule.
- **AC-06:** A reconciliation workflow exists for deletion or restriction of processing when conditions apply, including relevant copies.
- **AC-07:** Users have clear information about what data is used and how to request support when progress is wrong.
- **AC-08:** Adding new fields, recipients, or purposes must trigger an appropriate review prior to release.

**These ACs are design examples** and do not by themselves establish that a system complies with the law. They must be tied to verified purposes and legal regimes, not used as a generic checklist for every feature.

## 7. Mental Model: Purpose → Data → Flow → Risk → Control → Evidence

One way to practice PbD is to work from **purpose** to **evidence**. Starting from technology ("which SDK should we install?", "which data warehouse should we use?") makes engineering teams prone to over-collecting before defining actual needs.

~~~mermaid
flowchart TD
    A["PURPOSE: specific purpose"] --> B["DATA: required data and granularity"]
    B --> C["FLOW: sources, systems, recipients, copies"]
    C --> D["RISK: impact and misuse scenarios"]
    D --> E["CONTROL: UX, access, minimization, retention, rights"]
    E --> F["EVIDENCE: tests, appropriate logs, decisions, and reconciliation"]
    F --> G{"Purpose or conditions changed?"}
    G -->|"Yes"| A
    G -->|"No"| H["Maintain monitoring and periodic review"]
~~~

### Six Questions Before Choosing Technology

1. **Purpose:** what outcome must the feature produce, for whom, and under what conditions?
2. **Data:** which fields are needed, at what granularity, frequency, and time window?
3. **Flow:** who does the data come from, where is it processed, which parties receive it, and what copies/inferred data are created?
4. **Risk:** what happens if data is exposed, wrongly inferred, shared with the wrong person, kept too long, or users cannot exercise their rights?
5. **Control:** which design measures, access controls, defaults, UI, contracts, retention rules, and rights mechanisms reduce risk?
6. **Evidence:** which checks prove the controls are effective in the actual release?

**Do not skip legal basis and applicable law:** having a reasonable purpose and strong controls does not automatically prove processing is permitted. Assessment of legal basis, transparency, and additional obligations must run throughout.

## 8. Data Minimization from the Requirements Phase

**Data minimization** is not just reducing database columns. It requires minimizing **data categories, number of subjects/records, granularity, collection duration, frequency, identifiability, recipients, copies, and retention period**.

| Dimension to review | Less intrusive option | Example |
|---|---|---|
| **Data fields** | Omit fields that do not affect functional outcome. | Do not ask for date of birth to restore last lesson position. |
| **Record count** | Process only in-scope subjects. | B2B reports include only learners enrolled in the authorized enterprise program. |
| **Granularity** | Use status or ranges when sufficient. | Use "completed/incomplete" when per-question scores are not needed. |
| **Frequency** | Log meaningful events rather than continuous tracking. | Submission event instead of logging every keystroke. |
| **Observation window** | Use only relevant time windows. | Diagnostic data limited to the error occurrence window where appropriate. |
| **Identifiability** | Use internal IDs, aggregation, or de-identification techniques. | Overview trend dashboards do not need each individual's email. |
| **Recipients and access** | Limit which teams or services can read data. | Email provider receives only fields needed to deliver notifications. |
| **Copies and retention** | Govern BI, caches, exports, training sets, and deletion schedules. | Do not clone full profiles into testing environments. |

**Note:** pseudonymization, encryption, or hashing can help reduce risk, but **do not automatically turn data into anonymous data**; a stable identifier can still link back to a learner. Data reduction must be evaluated against the **specific purpose**; fewer fields do not always yield more accurate or fairer outcomes, especially when assessing model risks.

## 9. Privacy by Default Across UI and User Journeys

**Defaults** are choices already in effect before an individual interacts. The design team needs to describe the initial state of each processing group.

### LearnHub Registration Journey Example

**Problematic design:** a learner creates an account, the newsletter checkbox is pre-checked, an optional analytics SDK is already loaded, the personal profile is broadly public, and the form requires a phone number even though sign-in uses email.

**Improved direction:** separate account creation from promotional opt-in choices; collect only information needed for the specified function; evaluate SDK activation under applicable regulations; default profile visibility to the necessary scope; clearly present choices and channels to change them.

| Configuration | Verification question | Illustrative control |
|---|---|---|
| **Marketing** | Is an optional newsletter mistakenly bundled as a condition of the account? | Separate choice; honor opt-out/withdrawal when activity relies on consent. |
| **Tracking/SDK** | Is data transmitted before processing conditions are met? | Block trackers requiring prior choice; inspect actual network requests. |
| **Profile visibility** | Who can see it when an account is newly created? | Limit audience by default; allow intentional expansion where appropriate. |
| **Internal notifications** | Is sensitive content sent via email/push displayed on lock screens? | Send minimal notification; reveal details after authentication. |
| **B2B org permissions** | Can a new admin see personal learning history too? | Scope by tenant/program; authorize per data category. |
| **Data exports** | Do exports include extra columns from a default "SELECT *"? | Export only fields needed for an authorized purpose. |

Privacy by Default should not be interpreted as "everything is turned off regardless of functionality." When a user actively requests a service, data operations that are **genuinely necessary and have an appropriate legal basis** can still proceed. What matters is **not expanding collection or sharing beyond needs and conditions** in the initial settings.

## 10. Architecture: Embedding Privacy into System Boundaries

Every data connection adds a place requiring control. When drawing diagrams, do not just write "User → Backend → Database." Show **data sources, purposes, identifiability level, receiving services, environments, copies, and retention periods**.

~~~mermaid
flowchart LR
    U["Learner"] --> WEB["Web/App: forms and choices"]
    WEB --> AUTH["Auth: data needed for authentication"]
    WEB --> LEARN["Learning: minimal progress"]
    LEARN --> DB["Learning DB"]
    LEARN --> EVT["Schema-restricted events"]
    EVT --> BI["Aggregated / reduced-identifiability BI where appropriate"]
    WEB --> PREF["Preference: choice state"]
    PREF --> MAIL["Email service: only fields needed to send"]
    DB --> RET["Retention/rights workflow"]
    BI --> RET
    MAIL --> RET
    AUTH --> RET
    RET --> AUDIT["Scoped execution evidence"]
~~~

### Boundaries to Define

- **Between B2B tenants and B2C accounts:** the same person may share an email, but self-purchased history must not automatically appear in enterprise reports.
- **Between business services and logging:** diagnostic logs should not by default capture request bodies containing personal data.
- **Between production and testing:** test environments should prefer synthetic/dummy data; copying production data must be controlled and justified.
- **Between primary systems and analytics warehouses:** raw fields, derived fields, and combined datasets need separate purposes, access controls, and lifecycles.
- **Between the organization and vendors:** a processor acting on instructions may not automatically use data for independent purposes.

### Ask Before Creating a Copy

"What is this copy used for? Does it need to identify individuals? Who can read it? Does it have a retention period or deletion criterion? If a user exercises their rights, can it be found and handled? When restoring from backup, are prior deletion decisions reapplied?"

## 11. Data Contracts and APIs: Designing Against Excess Data

A UI that displays only 60% progress while the API returns email, phone, detailed scores, and support tickets **still processes and transmits excess data**.

### Example Non-Minimal API Response

~~~json
{
  "learner_id": "LRN-401",
  "email": "hocvien@example.org",
  "phone": "0900000000",
  "birth_date": "1997-04-12",
  "home_address": "Detailed street address",
  "course_id": "PRIV-101",
  "course_title": "Data Privacy",
  "last_lesson_id": "L08",
  "completion_percent": 60,
  "support_notes": "..."
}
~~~

### Example Response Scoped to Resuming Learning

~~~json
{
  "course_id": "PRIV-101",
  "course_title": "Data Privacy",
  "last_lesson_id": "L08",
  "completion_percent": 60
}
~~~

This is **fictitious data**. The learner is already identified within a secure session context; the backend **must not rely on a client-supplied ID to fetch someone else's progress**. When another feature needs different fields, a separate data contract should be designed and its purpose assessed.

### Controls to Have at the API Layer

1. **Input/output field allowlists** per operation, avoiding serialization of entire objects.
2. **Record-, tenant-, and purpose-level authorization** on the backend, not just hiding buttons in the UI.
3. **Validation and mass assignment protection**: clients must not update internal out-of-scope fields.
4. **Minimizing data in errors/logs**: do not return stack traces containing private information or tokens.
5. **Event data restrictions**: new subscribers must pass review if they want to use different fields or purposes.
6. **Controlled retention and deletion** across sources and copies, including caches and search indexes.
7. **Regression testing** when adding columns or bumping API versions.

**Changing only the UI is not enough.** You must verify actual JSON responses, gateway/APM logs, event buses, and downstream datasets.

## 12. Example Purpose-Driven Data Contract

An internal specification helps link design decisions to testing. Field names and IDs in the sample are purely illustrative:

~~~yaml
contract_id: LEARN-PROGRESS-V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
processing_purpose:
  id: RESUME_LEARNING
  description: allow_learner_to_resume_last_lesson
status: DRAFT_REQUIRES_REVIEW
subject_group: registered_learners
data_fields:
  learner_ref:
    required: true
    justification: associate_state_with_correct_account
  course_ref:
    required: true
    justification: identify_course
  last_lesson_ref:
    required: true
    justification: identify_resume_point
  completion_state:
    required: conditional
    justification: determine_if_lesson_is_complete
excluded_by_default:
  - precise_location
  - phone_number
  - home_address
  - raw_keystroke_events
allowed_consumers:
  - learning_progress_service
retention_policy_ref: TO_BE_APPROVED
access_policy_ref: APPROVED_SCOPED_ACCESS
rights_workflow_ref: PRIVACY_REQUESTS
review_triggers:
  - new_field
  - new_consumer
  - purpose_change
  - retention_change
~~~

**Important:** `TO_BE_APPROVED` and `DRAFT_REQUIRES_REVIEW` are not approval states; they are reminders that retention periods, legal basis, and responsibilities must be confirmed. Do not use this YAML as a legal policy or verbatim production configuration.

### A Data Requirement Is Not "Legitimized" by Metadata Alone

Tagging `purpose_id` and `retention_policy_ref` aids governance, but **does not prove** that the purpose itself is lawful or the retention period appropriate. Accountable roles must assess actual conditions first; only then do technical controls carry meaning.

## 13. Access Control and Preventing Cross-Context Access

One common privacy design flaw is checking only whether the caller is "logged in" instead of checking **which data they are permitted to view and for what purpose**.

| Access group | May need to view | Should not view by default |
|---|---|---|
| **Learner** | Their own progress and choices, per service policy. | Another person's progress, tickets, and transaction data. |
| **Enterprise A admin** | Results for courses in program A, within defined permission scope. | Self-purchased courses, enterprise B data, or private tickets. |
| **Support** | Minimal status/ticket needed to resolve a request. | Full learning history, payment records, or sensitive data beyond need. |
| **Data analyst** | Analytical data with reduced fields/identifiability as appropriate. | Identity mapping tables or private content when only aggregate figures are needed. |
| **Security/Incident Response** | Logs and evidence needed for protective duties. | Permission to use logs for HR or marketing purposes without separate assessment. |
| **Email provider** | Recipient address, content, and IDs needed to deliver the notification. | Quiz scores, home address, or the entire platform learner list. |

**Legal roles and technical permissions differ.** RBAC/ABAC enforces access policies, but does not by itself determine controller/processor status or legal basis. Every permission must tie to **purpose, task, data, and context**, with periodic review.

### Key Test

Send a request from an Enterprise A account while substituting `tenant_id` or `learner_id` with Enterprise B data. The system must enforce authorization on the backend and deny out-of-scope access, rather than filtering only in the frontend.

## 14. Transparency by Design: Explaining Accurately Within the Product

Users need to know **what data, why, who receives it, for how long, and what they can do** under applicable conditions. Privacy notices often need to be paired with just-in-time information at points of interaction, not buried only at the bottom of a website.

### Notice Where It Matters

| Interaction point | Short explanation to clarify | Detailed link |
|---|---|---|
| **Account creation** | Purpose of collecting email and required fields; marketing choices if any. | Description of data, legal basis, recipients, retention, and rights. |
| **Enabling personalization** | Which learning data is used to generate suggestions and any conditions of the feature. | Description of inferred data, risks, recipients, and choices/rights path. |
| **Enrolling in enterprise course** | Which progress data may be reported to the enterprise. | Program scope, roles, and responsibilities of each party. |
| **Submitting a support ticket** | Data needed to resolve it and criteria for retention. | Contact channels and rights requests. |
| **Closing an account** | Which data can be deleted and which remains under valid legal basis. | Request workflow, exceptions, retention/criteria, and status. |

Content must be **understandable, consistent, and truthful**. Saying "we do not share data with partners" when processors handle data on instructions can be misleading; roles, scope, and sharing mechanisms must be described accurately.

**Transparency does not mean forcing users to consent to every activity.** Notices, contracts, legal bases, and consent serve different functions; where consent is genuinely required, separate choices must be designed per applicable legal conditions.

## 15. Consent and Choice by Design: Meaningful Choices

When an activity relies on consent, the design must satisfy the corresponding conditions — which may include **freely given, specific, informed, unambiguous affirmative action, evidence, and ability to withdraw** depending on the legal regime.

### An Error-Prone Scenario

An account creation form states: "I agree to receive service notifications, ads, behavioral analytics, and share data with all partners" in a single mandatory checkbox. Learners cannot tell which activities they can decline, nor can the system manage separate purposes.

### Better Design Approach

- **Classify activities** by actual purpose and legal basis, without assuming all processing relies on consent.
- **Separate optional choices** where genuinely distinct boundaries exist; do not bundle acceptance of unrelated purposes where the law forbids it.
- **Present information prior to the decision**, using neutral labels and avoiding pre-checked boxes where affirmative action is required.
- **Store state by purpose ID and version**, rather than a single boolean for all purposes.
- **Verify state on the backend** before consent-dependent actions, including emails already sitting in queues.
- **Sync consent withdrawal** to relevant vendors and pipelines, while distinguishing data still retained under an independent valid basis.

| Illustrative state | Meaning | Control |
|---|---|---|
| `NOT_ASKED` | No applicable choice recorded yet. | Do not treat as `GRANTED`. |
| `DECLINED` | Declined the corresponding purpose. | Honor and avoid repeated pressure. |
| `GRANTED` | Consent event within assessed scope/conditions. | Verify purpose, version, and validity. |
| `WITHDRAWN` | Consent has been withdrawn. | Stop consent-dependent activities and sync processing points. |
| `REVIEW_REQUIRED` | Purpose or conditions have changed. | Do not carry over old consent to new processing. |

This enum is a **design suggestion**, not a legal rule; validity conditions and user rights must be verified per activity.

## 16. Designing Data Subject Rights into the System

Privacy by Design does not stop at writing "users have the right to access, rectify, and delete" in a notice. It requires **intake channels, identity verification, data discovery, routing, execution, reconciliation, and response**.

~~~mermaid
flowchart TD
    A["User requests rights / changes choice"] --> B["Intake channel and request ID"]
    B --> C["Proportionate identity/authority verification"]
    C --> D["Assess rights, basis, scope, and exceptions"]
    D --> E["Inventory of relevant data and systems"]
    E --> F["Primary systems"]
    E --> G["BI, cache, derived data"]
    E --> H["Partners / processors"]
    E --> I["Backups per procedure"]
    F --> J["Reconcile outcomes and evidence"]
    G --> J
    H --> J
    I --> J
    J --> K["Respond accurately on scope and status"]
~~~

### Design Requirements to Include

1. **Easy-to-find intake points** and an option for users who can no longer log in.
2. **Proportionate verification** before disclosing or altering sensitive data, without forcing ID document uploads for every inquiry.
3. **Data inventory/lineage** showing where a subject's data resides, including inferred data when relevant.
4. **Rights and exception rules** per applicable law, rather than a single button that "deletes everything immediately" or "rejects everything."
5. **Workflows with Owners and deadlines**, distinguishing received, in progress, partially complete, and verified complete.
6. **Vendor and copy synchronization**, with error handling and reconciliation.
7. **Minimal logs** to prove the process without creating an indefinitely retained archive of verification documents.

**Example:** a learner withdraws consent for newsletters. Learning features may still need to process progress under a separate appropriate basis; marketing within the withdrawn scope must stop, while transaction records required under a valid obligation are not deleted indiscriminately.

## 17. Retention, Deletion, and Lifecycle Protection

Without defining **when data is no longer needed**, systems tend to keep everything because "it might be useful." PbD puts retention rules into **data models and operational jobs**, not just documents.

| Data | Typical purpose | Event/criteria to define | Risk if omitted |
|---|---|---|---|
| Learning progress | Resume learning, record results. | Course completion, program/account end per approved schedule. | Keeping history forever beyond need or failing to fulfill rights requests. |
| Diagnostic logs | Detect and fix errors. | End of diagnostic window, valid investigation exceptions. | Logs become an uncontrolled copy of private data. |
| Support tickets | Resolve sender's issue. | Ticket closure and end of support/obligation retention period. | Attachments containing sensitive data kept too long. |
| Transaction records | Payment, refunds, and record obligations. | End of period or criteria per actual obligation. | Mistakenly deleting required records or retaining all data overly broadly. |
| Marketing events | Sending newsletters/opt-in choices. | Purpose ends, withdrawal of choice, and validity window for evidence. | Continuing to send content after user withdrawal. |
| AI/analytics data | Assessment/training for a specific purpose. | Purpose fulfilled, assessment window ends, or new conditions reviewed. | Training sets, embeddings, and predictions left outside deletion maps. |

### Complete Elements of a Retention Rule

- **Scope:** data categories, purpose, systems, and recipients.
- **Start trigger:** record creation, ticket closure, course completion, or approved event.
- **Period or criteria:** determined by the organization based on needs and applicable law, not guessed numbers.
- **Exceptions:** limited retention basis, approver, and review timing.
- **End-of-life action:** deletion/restriction/anonymization appropriate to processing conditions.
- **Evidence:** jobs, recipient confirmations, copies, and recovery handling.

**Do not confuse UI deletion with data deletion.** Soft delete, caches, search indexes, BI, exports, vendors, and backups must be evaluated based on technical feasibility and applicable obligations. When an immediate deletion from backup is impractical due to recovery mechanisms, appropriate policies, use restrictions, and processes to reapply processing decisions on restore are needed; do not treat backups as an excuse to keep all data indefinitely.

## 18. Privacy by Design for AI and Data Analytics

AI introduces risks distinct from input data: **inferred data** can still link to individuals, outputs can be wrong, and recipients may use them to make decisions affecting learners or employees.

### Scenario: Predicting Dropout Risk

The Data team wants to predict who is unlikely to complete a course. The initial proposal uses full click history, support messages, GPS location, date of birth, workplace, and purchase records.

A PbD process should ask:

1. **Is the purpose specific enough?** For example, supporting learners before course deadlines differs from evaluating employee performance.
2. **Who receives the output?** The learner, a learning advisor, or an enterprise manager? Each carries different consequences.
3. **Which data is actually needed?** Test progress, most recent study date, and course deadline, comparing fewer-field alternatives.
4. **How might outputs cause harm?** Mislabeling, negative evaluation, discrimination, or undue pressure.
5. **Can it be explained accurately?** Distinguish inference, correlation, and causation.
6. **What is the processing policy?** Legal basis, transparency, rights, retention, training datasets, model outputs, recipients, and PIA/DPIA requirements when needed.
7. **Who reviews outcomes?** Is there a process to correct inaccurate data and provide human review when law or design requires?

### Commonly Helpful Controls

| AI stage | Example PbD control |
|---|---|
| **Data collection** | Select genuinely relevant sources/features; reduce frequency and identifiability where appropriate. |
| **Dataset preparation** | Separate environments, restrict access, review vulnerable groups and re-identification risk. |
| **Training/evaluation** | Define purpose, retention schedule, test for bias and data suitability; do not copy private tickets by default. |
| **Inference** | Limit who receives prediction scores, communicate uncertainty, do not present speculation as fact. |
| **Vendor integration** | Identify which party uses inputs/outputs for independent purposes; review contracts and processing/sharing conditions. |
| **Post-deployment** | Monitor errors, model drift, individual feedback, and delete/restrict inputs and outputs where applicable. |

**Do not assume** that data passed through a model is no longer personal data; embeddings, classification labels, predictions, and identifiers may still link back to a learner. If a feature makes decisions with significant impact, check specific rules on automated decision-making and safeguards under applicable law.

## 19. Privacy by Design When Procuring or Integrating Third-Party Services

A product can minimize data in its core system yet send the entire profile to a vendor. Therefore, vendor review must occur **before integration**, not merely at contract signing.

| Assessment question | Why it matters | Example measure |
|---|---|---|
| **Which data does the recipient need?** | Prevents transferring overly broad copies. | Email delivery service receives only target email and message content. |
| **In what role does the recipient process data?** | Establishes responsibility based on actual activity. | Specify whether processing is on instructions or involves an independent purpose needing review. |
| **Are there subprocessors or transfers?** | Introduces new recipients and processing conditions. | Subprocessor list, transfer conditions, and corresponding controls where applicable. |
| **How is data deleted or returned?** | Avoids data remaining stranded after contract end. | Deletion workflow and evidence, appropriate copy retention schedules. |
| **Are there out-of-sight logs/backups?** | Creates residual data hard to cover under rights requests. | Data flow map, retention, recovery procedures, and use restrictions. |
| **Is data used for vendor training or advertising?** | May be an independent purpose from the contracted service. | Review conditions, notices, legal basis, and exclusion/isolation measures. |
| **Do they support rights requests or incidents?** | Requires timely, scoped responses. | Contracts, contacts, workflows, and joint testing. |

**Contracts do not automatically establish a legal basis for every activity.** Purpose, applicable law, roles, and actual behavior of APIs/SDKs/vendors must all be examined. A vendor with strong security assurances can still receive far too many fields for the purpose.

## 20. PIA/DPIA: Assessing Impact to Design Better

**Privacy Impact Assessment (PIA)** is a method to evaluate the privacy impact of a project or activity. **Data Protection Impact Assessment (DPIA)** is a term used in specific legal frameworks, such as the GDPR, with mandatory conditions and specific content when risks fall within regulatory scope. Not every privacy review meeting should be equated with a completed statutory DPIA.

### When to Escalate Assessment Depth

Indicators warranting risk review may include:

- Large-scale or high-frequency behavioral tracking, linking data across multiple sources.
- Creating profiles/predictions about individuals that may affect opportunities or rights.
- Processing sensitive data categories or data of children/vulnerable groups.
- New sharing with enterprises, partners, or recipients with independent purposes.
- Using new technologies or combining data in ways users would not reasonably expect.
- Long-term processing, difficulty deleting, or many copies and vendors.

**These are discussion signals**, not an automatic list determining mandatory DPIAs. Real cases require checking applicable law, authoritative guidance, and the nature of processing.

### Practical Assessment Structure

| Component | Content to demonstrate |
|---|---|
| **Activity description** | Purpose, data, sources, subjects, flows, and recipients. |
| **Necessity and proportionality** | Why processing is needed and whether less intrusive options were considered. |
| **Legal basis, transparency, and rights** | Processing conditions, notices, choices, and rights channels. |
| **Risks to individuals** | Exposure, false inference, discrimination, unexpected surveillance, loss of control. |
| **Mitigation measures** | Defaults, data contracts, access controls, encryption, aggregation, retention, human review. |
| **Residual risk and decision** | Owner, conditional approval or design changes, review schedule. |
| **Evidence** | Test results, configurations, vendor workflows, deletion, and appropriate audits. |

If the assessment shows a purpose lacks legal basis or risk is unacceptable under applicable conditions, writing another disclaimer must not be treated as sufficient mitigation. It may be necessary to **narrow scope, redesign, or refrain from deploying** the activity.

## 21. Privacy Threat Modeling: Asking About Impact on People

Security threat modeling typically asks how an attacker can break security. **Privacy threat modeling** also asks whether **technically valid operations cause loss of control or unwanted impact** on people.

### Six Illustrative Scenario Categories

1. **Over-collection:** forms or SDKs collect extra data not needed for the feature.
2. **Unexpected identity linkage:** B2B and B2C data are merged via shared email.
3. **Loss of recipient boundaries:** admins can view personal profiles outside their program.
4. **Use for a new purpose:** security logs are repurposed for employee productivity scoring.
5. **Residual data:** exports, training sets, or backups fall outside deletion flows.
6. **Unenforceable rights:** a user withdraws consent, yet SDKs or queues continue processing.

For each scenario, assess **likelihood, impact severity, affected groups, and detection methods**, following the organization's chosen risk methodology. Do not evaluate solely "business harm"; individual privacy can be harmed even when no system breach occurs.

### Turning Risks into Test Hypotheses

**Hypothesis:** enterprise reports could leak self-purchased courses when one email is used across two programs.  
**Test:** create a test account holding both B2C and B2B courses; test B2B admin permissions across APIs and exports.  
**Expected:** only data belonging to the authorized program appears.  
**Evidence:** test results, API version, and permission settings; do not put real learner profiles into bug reports.

## 22. Team Responsibilities in Privacy by Design

PbD is neither solely the Privacy team's job nor a sign-off gate at the end of a sprint.

| Team | Practical responsibility | Questions to ask |
|---|---|---|
| **Product/Business Owner** | Define purpose, essential fields, desired outcomes, and user impact. | Without data X, does the feature actually fail? |
| **UX/Content Design** | Embed timely, understandable, accessible transparency, choices, and rights into journeys. | Can users understand and decline an optional activity where appropriate? |
| **Engineering/Architecture** | Design schemas, APIs, authorization, defaults, and data flows. | Is any component transmitting or writing data beyond the purpose? |
| **Data/Analytics/AI** | Reduce features, limit linkage, govern inferred data and training sets. | Can we achieve the outcome with less data or lower identifiability? |
| **Security/SRE** | Protect data, logs, environments, recovery, and incident response. | Are access controls and evidence sufficient without logging excess data? |
| **Privacy/Legal/DPO where present** | Assess legal basis, transparency, rights, risks, PIA/DPIA, and applicable law. | Do measures and responsibilities satisfy actual processing conditions? |
| **Procurement/Vendor Management** | Assess recipients, contracts, independent purposes, deletion, and subprocessors. | Does the vendor actually need and have permission to receive these fields? |
| **Support/Operations** | Execute rights, correct inaccurate data, and respond truthfully. | Can we correct/delete in the right places on time and track pending items? |

**Division of labor does not mean siloed responsibility:** Product cannot decide all legal questions, Privacy cannot write API controls alone, and Engineering cannot treat a config flag as a legal basis. There must be an **Owner for the activity** and clear coordination at handoff points.

## 23. Applying PbD in the Product Development Lifecycle

An Agile team can embed criteria into existing decision points rather than building a parallel paper process that lacks teeth.

| Stage | PbD questions / outputs | Conditions to check |
|---|---|---|
| **Discovery** | Purpose, expected data categories, recipients, and individual impact. | Are any purposes overly broad or data unnecessary? |
| **Prioritization** | Risk level and need for deeper review. | Is there sensitive processing, AI/inference, or a new recipient? |
| **Design** | Required data, flow diagrams, defaults, notice UX, and rights. | Is there a less intrusive approach that still meets the goal? |
| **Architecture review** | Schemas, trust boundaries, data contracts, permissions, retention. | Are there copies lacking an Owner or unclear deletion paths? |
| **Implementation** | Controls enforced in frontend/backend/pipelines/SDKs. | Does actual transmitted data match the design? |
| **Testing** | Tests for authorization, minimization, defaults, choices, deletion, and security. | Are there discrepancies or cross-tenant flaws that must block release? |
| **Release review** | Evidence, residual risks, decisions, and Owner. | Have mandatory requirements and approval conditions been met? |
| **Operations** | Monitor incidents, individual rights, vendors, and retention limits. | Did the system change while notices or controls remained outdated? |
| **Decommission** | End purpose, transfer/delete data, revoke integration access. | Do backups, exports, or partner copies remain outside the plan? |

### Privacy-Aware Definition of Done

A user story processing personal data can be considered ready for release when:

- Purpose and **relevant laws/legal bases have been verified** per process.
- Schemas/payloads contain only approved fields; permissions and tenant boundaries are tested.
- UI explains accurately without misleading about choices or rights channels.
- Logs/analytics/vendors do not silently create out-of-scope flows.
- Retention rules and an Owner exist, along with expiry handling and rights request workflows.
- Residual risks, tests, and approvals are documented proportionately.

This list is only a **work template** and does not by itself confirm compliance with all regulations.

## 24. Case Study: Redesigning LearnHub's "Study Reminder" Feature

**Context:** LearnHub needs to remind learners when an enterprise-assigned course deadline is approaching. Business wants to boost completion rates; the data team proposes tracking every click, typing cadence, IP address, GPS, and all support interactions to predict dropout risk. The email vendor asks to receive full learner profiles.

### Step 1 — Lock In a Specific Purpose

> "Send a reminder to a learner enrolled in an assigned program when the completion deadline is approaching and the system has not recorded the course as completed."

**Do not conflate** study reminders with productivity analytics or psychological profiling of learners. Doing those requires new purposes, conditions, and assessments.

### Step 2 — Identify Minimal Data

| Proposed data | Initial assessment | Reason |
|---|---|---|
| Learner ID and program/course | Needed to link to the right person and course. | Limits reminder recipients and B2B scope. |
| Course deadline | Needed for trigger condition. | Determines when to send reminder. |
| Completion status | Needed. | Avoid sending reminders after completion. |
| Permitted contact address/channel | May be needed per defined notification method. | Deliver to the right person via an appropriate channel. |
| Precise GPS | No justification for reminders. | Do not collect for this purpose. |
| Keystroke cadence and every click | Excessive if only completion status is needed. | Do not enable tracking for basic reminders. |
| Support ticket contents | Not needed for reminder triggers. | Do not mix support purposes into study reminders. |
| Dropout prediction score | Not needed for simple rules. | Assess separately if an analytics purpose genuinely arises. |

### Step 3 — Design Flows and Permissions

**Learning Service** evaluates reminder conditions, **Notification Service** receives the message ID, channel, and required delivery fields, and the **email provider** receives only the information needed to deliver the message. B2B reporting receives only learning data within the defined program and permissions. Do not pass support tickets or B2C profiles into the pipeline.

### Step 4 — Defaults and Transparency

Learners are informed in the UI that reminders rely on **course deadlines and completion status**; reminder content should not expose scores on phone lock screens or unsecured channels. If separate options exist, design choices and exact legal bases per activity.

### Step 5 — Retention and Rights

Delivery logs have a different purpose and retention period from learning progress data. When a learner requests access, progress correction, or deletion within statutory scope, workflows must locate data across source services, logs, and relevant vendors. If events are queued, current delivery conditions should be checked where appropriate.

### Step 6 — Acceptance Tests

| Test | Input | Expected outcome |
|---|---|---|
| **PBD-01** | Learner has already completed the course. | No reminder dependent on incomplete status is sent. |
| **PBD-02** | Learner holds both B2C and B2B courses on one account. | B2B reminders/programs do not pull out-of-scope personal course data. |
| **PBD-03** | API receives GPS or extra private fields outside schema. | Excess fields are neither used nor stored; validation controls apply. |
| **PBD-04** | Support staff opens learner profile. | Sees only fields required for the task, not the full dataset. |
| **PBD-05** | Email provider fails or duplicate event occurs. | Idempotency, retries, and limited logs apply; no excess data exposed. |
| **PBD-06** | B2B access is tested with a different tenant. | Backend denies out-of-scope access and exports. |
| **PBD-07** | Learner corrects misrecorded progress. | Workflow updates and reconciles systems across required scope. |
| **PBD-08** | Reminder log retention expires per approved policy. | Corresponding deletion/restriction task runs with verification evidence. |

**Outcome:** the feature still reminds learners as intended, while using **less data, clearer sharing boundaries, simpler systems, and executable individual rights**. Still, every choice must be evaluated against real regulations and data; the table is only a design example.

## 25. Protecting Privacy Does Not Mean Sacrificing Security

Data is sometimes needed to protect accounts, prevent fraud, or investigate incidents. **Privacy by Design does not require eliminating all security logs** or banning all analytics. Separate the **purpose and minimal data** of security activities from marketing or employee monitoring.

### Login Log Example

A system may need to store event code, timestamp, login status, necessary device/network info, and a correlation ID to detect anomalous access. However, that does not grant permission to:

- Log plaintext passwords, tokens, or full request bodies.
- Repurpose security logs to score employee productivity without a separate assessment.
- Retain all events forever without retention criteria.
- Allow all employees to view identifiable logs.

### Relationship Between Security and Privacy

**Security** asks "How do we prevent unauthorized access to the data we hold?" **Privacy** also asks "Should we hold this data, who may use it for what, for how long, and what rights do individuals have?" Both must work together; a system can be highly secure yet still over-collect or use data beyond reasonable expectations.

## 26. Common Anti-Patterns

1. **Privacy review on the final day:** the design already depends on excess data and recipients that cannot change quickly.
2. **Adding only a privacy notice page:** clear prose does not fix APIs, SDKs, or vendors processing out of scope.
3. **Encrypting everything to avoid minimizing data:** protects confidentiality but does not prove necessity or purpose limitation.
4. **A single catch-all consent checkbox:** fails to separate core service functions, ads, and distinct-purpose sharing.
5. **Permissive default states:** public profiles, optional tracking enabled automatically, exports containing every column.
6. **Frontend hides fields while backend still returns them:** excess data reaches the client and can be stored.
7. **Automatically merging B2B/B2C data by email:** crosses purposes and tenant boundaries.
8. **Logging unfiltered request bodies:** accidentally retains credentials or sensitive data.
9. **Applying retention only to the primary database:** overlooks warehouses, caches, exports, and partners.
10. **Account deletion = delete everything:** fails to check validly retained data or lingering copies.
11. **Treating contract text as sufficient for vendors:** fails to inspect payloads, independent purposes, subprocessors, and deletion paths.
12. **Assuming a PIA/DPIA alone finishes the job:** proposed mitigations remain unimplemented or untested.
13. **Evaluating AI solely on accuracy:** ignores inferred data, recipients, impact, and bias against individuals.
14. **Measuring only data exposed after a breach:** misses over-collection, broken rights, or unexpected tracking even without attacks.
15. **No Owner:** nobody is accountable for verifying purposes, legal compliance, retention, or third-party data.
16. **Optimizing "Accept" button conversion:** can make choices less voluntary and informed rather than improving transparency.
17. **Switching legal basis after consent withdrawal:** relabeling processing to bypass an individual's choice without genuine assessment.
18. **Skipping reviews when the product evolves:** adding SDKs, model features, or new recipients while leaving old configs and notices unchanged.

## 27. Measuring PbD in Operations

**Do not measure success solely by the number of approved forms.** Track **effective controls** and remaining risk-weighted issues.

| Metric / check | What it indicates | Caveat when using |
|---|---|---|
| **% of data changes with purpose ID and Owner** | Traceability of why fields or recipients were added. | Metadata presence does not prove legal basis was thoroughly assessed. |
| **Out-of-allowlist fields/payloads** | Quality of minimization enforcement in APIs/events. | Do not minimize by dropping data needed for security or functionality. |
| **Tenant and record-level authz test pass rate** | Ability to prevent unauthorized data access. | Test counts alone do not prove all paths are covered. |
| **Unreviewed SDKs/vendors** | Blind spots in recipients and purposes. | Assess by risk level, not just integration count. |
| **Mismatches between notice and behavior** | Whether transparency matches the live system. | One severe disclosure error may outweigh many minor wording issues. |
| **% of retention jobs with reconciliation** | Ability to delete/restrict on schedule. | Do not equate job success with all copies being gone. |
| **Pending or overdue rights requests** | Bottlenecks in fulfilling rights. | Deadlines must follow applicable law, not generic numbers. |
| **PIA/DPIA risks lacking Owners/mitigations** | Unresolved mitigation work. | Counting items does not replace assessing impact severity. |
| **Notice and choice comprehension testing** | Whether users understand how data is used and can act. | A high consent click rate does not mean better transparency. |

### Signs of Good Maturity

Development teams **proactively ask about purpose and data before coding**, schema reviews catch excess fields, vendor changes follow checklists, cross-tenant tests run regularly, users exercise rights via clear channels, and retention jobs produce reconciliation results. These show PbD has entered operations rather than sitting in documents.

## 28. Practice Exercises and Suggested Solutions

### Question 1 — Collecting All Fields "For Later Use"

**Scenario:** a trial sign-up form asks for email, phone number, home address, full date of birth, and GPS location even though it only unlocks one free lesson.

**Hint:** Define the actual purpose, build a field-by-field assessment table, remove fields lacking necessity, and examine how to grant trial access with less data. For other activities, separately assess legal basis and corresponding info/choices. Encryption does not replace this.

### Question 2 — Over-Exposed API

**Scenario:** the resume-learning page needs only lesson ID and status, yet the API returns the full profile with scores, phone, date of birth, and support notes.

**Hint:** Design a purpose-scoped DTO/response allowlist, verify authorization, and snapshot-test responses. Do not merely hide fields in the frontend.

### Question 3 — B2B Admin Has Too Much Access

**Scenario:** an enterprise admin can view personal courses an employee bought independently because the system merges by email.

**Hint:** Separate contexts, tenants, and programs; verify sharing basis/conditions, enforce authorization on backend and exports; run cross-tenant and mixed B2B/B2C tests.

### Question 4 — AI Inference Out of Scope

**Scenario:** progress logs were collected to display current lessons; now HR wants to use them to evaluate productivity and rank employees.

**Hint:** This may be a new purpose with different recipients and impact. Reassess legal basis, necessity, transparency, rights, risks, and PIA/DPIA needs; do not reuse data just because it already exists.

### Question 5 — Failing to Delete Data in BI Warehouse

**Scenario:** the delete-account button only deletes from the accounts table; the data warehouse and vendors still retain the data.

**Hint:** Add inventory, lineage, data ownership, deletion/restriction workflows, exception rules, and outcome reconciliation. Do not claim "completely deleted" without verifying scope.

### Question 6 — Having a DPIA Without Testing

**Scenario:** the impact assessment recommends not sending score data to a vendor, yet the actual payload still includes the score column.

**Hint:** The mitigation was never implemented. Fix the data contract, schema, and payload, test network/events and processing agreements; verify results before release. A PIA/DPIA document does not replace actual controls.

### Question 7 — Collecting Data for Security

**Scenario:** Security wants to log logins, while Product argues PbD mandates deleting all traces immediately.

**Hint:** Incorrect. Define the security purpose, legal basis, and genuinely needed data, limiting log contents, access, and retention. Privacy and Security must collaborate rather than treating safety and privacy as inherently opposed.

### Question 8 — Consent Button Misbehaving

**Scenario:** a user declines optional analytics, yet the SDK already sent events before the choice was recorded.

**Hint:** Check applicable regulations and processing conditions; when prior consent is required, block the SDK until a valid choice is recorded. Test network traffic and backend, not just button colors or privacy notices.

## 29. Pre-Release Checklist for Features Handling Personal Data

- [ ] **Purpose:** specifically described, assigned an owner, and separated from other purposes?
- [ ] **Legal basis and applicable law:** substantively assessed, including special rules for data types, children, tracking, or transfers?
- [ ] **Minimization:** every field, granularity, frequency, and record count has a justified need?
- [ ] **Defaults:** when the user takes no action, does the system restrict optional processing and unnecessary sharing under applicable conditions?
- [ ] **Architecture:** is there a diagram of sources, flows, recipients, copies, and inferred data?
- [ ] **API/events:** requests/responses, logs, and events exclude out-of-scope fields; data contracts exist?
- [ ] **Access control:** tested record-level, B2B/B2C, tenant isolation, and support/test environments?
- [ ] **Transparency:** do notices, UI, choice mechanisms, and rights paths match actual operations?
- [ ] **Consent/choice where applicable:** separated by purpose, with evidence and an effective withdrawal workflow?
- [ ] **Third parties:** assessed roles, needed data, purposes, subprocessors, sharing conditions, and deletion paths?
- [ ] **Retention:** defined triggers, periods/criteria, exceptions, Owners, and expiry actions across copies?
- [ ] **Individual rights:** capable of intake, verification, routing, discovery, and execution reconciliation within legal scope?
- [ ] **AI/analytics:** assessed derived data, inferences, bias, recipients, and explainability where relevant?
- [ ] **Risks:** conducted privacy threat modeling/PIA/DPIA where appropriate, with mitigations and reviewed residual risks?
- [ ] **Evidence:** tests, Owners, and approval records are appropriate; not just a "Privacy reviewed" checkbox?
- [ ] **Lifecycle:** review triggers exist for changes to purposes, fields, vendors, models, laws, or feature retirement?

## 30. Summary and Applied Mindset

**Privacy by Design means designing privacy from the outset and maintaining it through the end of the data lifecycle**, not merely asking for consent, adding a line to a notice, or encrypting records after collection. The seven foundational principles emphasize **proactive prevention, privacy by default, embedding into architecture, positive-sum design, full lifecycle protection, verifiable transparency, and user-centricity**.

In every product decision, follow the chain: **Specific purpose → required data → flows and recipients → risks to individuals → enforced controls → test evidence → operations and review**. If you cannot explain why a field is collected, who needs to see it, when it gets deleted, and what users can do to exercise their rights, the design still has gaps to close.

**Takeaway:** PbD success is not measured by the number of policy pages or tickets tagged "Privacy," but by whether the product **processes the right data, for the right purpose, by the right people, for the right duration, and in a verifiable way**, while still delivering valuable functionality to users.
