# What Is Data Minimization?

**Chapter:** Data Minimization  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, reduced collection, and transparent notice to exercising data subject rights, managing sharing, data retention, data deletion, and privacy impact assessments.

When a product team builds a "resume unfinished lesson" feature, they might only need the account ID, the most recent lesson ID, and the learning status. If the form instead requires date of birth, phone number, home address, GPS location, and browsing history, the question is not just **"is the data protected by encryption?"**, but first and foremost **"why do we need to collect this data?"**

**Data minimization** is a design and governance principle under which personal data processed must be **adequate, relevant, and limited to what is necessary in relation to the specified purposes**. This principle applies to data provided directly by individuals, data automatically recorded by the system, data shared by partners, and data inferred by algorithms.

Minimization does not mean collecting as little as possible at all costs. A system still needs sufficient data to perform its functionality, ensure accuracy, security, accountability, and valid obligations. The key is that **every piece of data processed must have a necessary justification, an appropriate scope, and a clear endpoint**.

> **Legal note:** Regulations may differ on criteria, legal bases for processing, retention obligations, sensitive data, and exceptions. This lesson presents foundational practices; do not use a single number or generic list of data fields to automatically conclude legal compliance in every situation.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the definition of **data minimization** and its relationship with **purpose limitation**, **Privacy by Design**, and **Privacy by Default**.
2. Identify the dimensions to minimize: **number of fields, number of records, granularity, frequency, retention period, number of users/recipients, and derived data**.
3. Apply the criterion "necessary for a specific purpose" to decide whether to keep, reduce, replace, or refrain from collecting a data field.
4. Propose technical controls in forms, APIs, logs, analytics systems, AI models, and partner sharing flows.
5. Connect data minimization with transparency, exercising individual rights, retention schedules, deletion, and privacy impact assessments.

## 2. Properly Understanding Three Keywords: Adequate, Relevant, and Necessary

A practical way to apply this is to evaluate the following three criteria **together**, rather than only asking whether data is "useful."

| Criterion | Check Question | Example in a Learning Platform |
|---|---|---|
| **Adequate** | Does the data have **sufficient quality and scope** to achieve the exact purpose? | To issue a completion certificate, the system may need the learner ID, results, and information displayed on the certificate per program rules. |
| **Relevant** | Does the data field have a **substantive relationship** to the intended outcome? | Completed lesson IDs are relevant to resuming an unfinished lesson; precise GPS location is generally not relevant to this purpose. |
| **Limited to what is necessary** | Can the purpose be achieved with **less data or a less intrusive approach**? | To measure completion rates, appropriate aggregated metrics can be used instead of exporting every learner's email and score to everyone analyzing data. |

**Necessary differs from convenient.** A development team might find a phone number "useful if we want to send SMS later," but that does not explain why a phone number is needed right when a learner only wants to create an account with email. Similarly, the fact that a field is easy to collect or already exists in the database does not prove necessity on its own.

Conversely, if the purpose is contacting via SMS and the user actively chooses it, a phone number may be appropriate; however, the legal basis for processing, transparency, retention period, and situational opt-in/choice mechanisms must still be assessed.

### Data Minimization Starts with Purpose

Before asking "do we need field X?", you must answer **"needed for what?"**. For example:

- **Purpose A:** restore the most recent lesson position for a logged-in account.
- **Purpose B:** detect anomalous login behavior to protect the account.
- **Purpose C:** send emails introducing new courses.

The three purposes may relate to the same account, yet the data, granularity, recipients, and retention periods differ. You must not bundle all of them under a vague label such as "operate and improve the product" and collect all data for indefinite use.

## 3. Minimization Is Not Just Reducing the Number of Data Columns

Many organizations only inspect fields appearing on forms. In practice, the level of privacy intrusion also depends on the number of people tracked, precision, collection frequency, retention duration, and sharing scope.

| Minimization Dimension | How to Apply | Concrete Example |
|---|---|---|
| **Attributes** | Remove attributes that do not serve the finalized purpose. | Do not require date of birth if only saving lesson progress. |
| **Population / records** | Process only the group of individuals and records within the task's scope. | Reports for Enterprise A only include learners belonging to Program A. |
| **Granularity** | Collect the lowest level of detail still sufficient to produce the outcome. | Use birth month instead of full date and time of birth if only age bucketing is genuinely needed and appropriate. |
| **Frequency** | Do not track continuously if a periodic or one-time event suffices. | Record completion status when the learner submits work, rather than sending scroll position every second. |
| **Time window** | Collect and use data only within the relevant period. | Analyze errors of a release using an appropriate time window rather than automatically pulling all years of history. |
| **Identifiability** | Assess whether statistics, pseudonyms, or reduced identity linkage can be used where appropriate. | Overview dashboards display completion counts per course instead of individual names. |
| **Access** | Limit personnel, services, and tenants allowed to view or edit data. | Support staff view only the fields needed to handle a ticket. |
| **Sharing (recipients)** | Transfer to partners only the exact portion of data they need to perform their work. | An email service receives only the recipient address and necessary notification details. |
| **Retention** | Do not retain identifying data longer than necessary or without a valid basis. | Events used for error diagnostics have a separate expiration schedule from certificate records. |
| **Copies and derived data** | Reduce file exports, BI copies, caches, and unnecessary training datasets. | Do not feed support tickets containing private information into training datasets by default. |

A good decision can combine multiple dimensions: collecting fewer fields, only within a specific time window, reducing precision, and providing access only to the appropriate department. Simply removing the name column from a file containing thousands of events tied to a persistent device ID is usually insufficient to reduce identifiability.

## 4. Distinguishing from Related Principles and Techniques

| Concept | Key Question | Relationship to Data Minimization |
|---|---|---|
| **Purpose specification** | What specific outcome is the organization processing data to achieve? | Serves as the prerequisite to know which data is truly needed. |
| **Purpose limitation** | Is data being used beyond the specified purposes? | Prevents expanding the use of data simply because it is already available. |
| **Data minimization** | Can the purpose be achieved with less information and lower identifiability? | Reduces data collected, used, shared, and retained. |
| **Privacy by Design** | Have privacy requirements been embedded into architecture, design, and processes from the start? | Embeds minimization decisions into schemas, UI, APIs, data contracts, and processing flows. |
| **Privacy by Default** | Do initial configurations restrict data and access permissions to what is necessary? | Does not enable all tracking options or share the full profile by default. |
| **Storage limitation** | Until when is data kept for valid purposes and obligations? | Reduces the amount of data existing over time; acts as a direct complement. |
| **Security / encryption** | How to protect data against unauthorized access, modification, or disclosure? | Protects data that is still kept; does not prove by itself that the data needed to be collected. |
| **Pseudonymization / anonymization / aggregation** | To what extent can the linkability of data to an individual be reduced? | Supporting techniques, but re-identification risk must be evaluated. |

For example, encrypting all GPS location data helps protect confidentiality, but does not explain why an online learning app needs precise location to display progress. A system can be both well-encrypted and over-collecting.

### Do Not Equate Minimization with Anonymization

**Pseudonymization** replaces or separates identifying attributes, but often still allows re-linking to an individual through additional information, so the data typically remains within the scope of personal data. **Anonymization** requires evaluating reasonable identifiability in context; deleting names, hashing emails, or encrypting does not automatically guarantee an anonymous result. **Aggregated data** can also leak information when groups are too small or combined filters allow reverse inference.

The goal of minimization is to select the **necessary data and level of identifiability** for the purpose, not to use a single technique to claim all risks have vanished.

## 5. Six-Step Process to Decide Whether a Data Field Is Needed

A minimization decision should be readable and verifiable by others, especially when a data field increases identifiability or risk to individuals.

### Step 1 — Define a Bounded Purpose

Write the purpose specifically enough: who is served, what output is required, which feature performs it, and under what conditions it applies. For example: **"Save the most recent lesson position of an enrolled learner so they can resume learning upon signing back in."**

### Step 2 — List Data Based on Actual Requirements

List the data needed to produce the output instead of copying every field from an old form. For the resume learning feature, you might start with learner ID, course ID, most recent lesson ID, and completion status.

### Step 3 — Test the Necessity Relationship of Each Field

For each field, answer: **without this field, what part of the purpose fails to execute or becomes inadequate?** If you cannot explain the impact on the outcome, that field does not yet have a justification for collection. Distinguish between **required**, **only needed in specific cases**, **derivable from other data**, and **not needed**.

### Step 4 — Look for Less Intrusive Alternatives

Try reducing granularity, frequency, number of records, retention duration, or identifiability. You can use internal IDs instead of full names in analytics services, send aggregated figures instead of individual lists, or compute results on-device when appropriate. Compare against accuracy, security, and valid functional needs.

### Step 5 — Review Derived Data and Flows to Recipients

A small event can be replicated into logs, monitoring tools, data warehouses, and vendors. Map sources, destinations, inferred outputs, copies, and who has viewing rights; minimization must cover the **entire processing chain**.

### Step 6 — Document Decisions, Enforce, and Review

Record the purpose, rationale for keeping/dropping fields, controls, Owner, retention period, and review triggers. Verify schemas/APIs and actual runtime behavior, not just documentation. When the purpose changes, re-evaluate instead of assuming old data is automatically permitted for the new task.

~~~mermaid
flowchart TD
    A["Specific processing purpose"] --> B["Data needed to achieve outcome"]
    B --> C{"Is each field necessary?"}
    C -->|"No"| D["Do not collect / remove"]
    C -->|"Conditionally"| E["Collect at the right time or situation"]
    C -->|"Yes"| F["Evaluate less intrusive alternatives"]
    E --> F
    F --> G["Reduce granularity, frequency, identifiability, and recipients"]
    G --> H["Define retention period, deletion, and technical controls"]
    H --> I["Document decision and verify in practice"]
    I -->|"Purpose changes"| A
~~~

## 6. Classifying Required, Optional, and Unnecessary Fields

Suppose LearnHub builds a **"resume unfinished lesson"** feature. Here is a preliminary assessment table for product and engineering teams to discuss:

| Field | Preliminary Decision | Why? | Approach |
|---|---|---|---|
| **learner_id** | An identifier linking progress to the right learner is needed. | Avoids displaying someone else's progress. | Use an internal identifier with appropriate access scope. |
| **course_id** | Needed. | Identifies the course of the progress state. | Keep the exact enrolled course. |
| **last_lesson_id** | Needed. | Identifies where to resume. | Store the lesson ID, no need for full scroll history. |
| **completion_state** | May be needed. | Avoids suggesting already completed lessons. | Simple status value instead of per-action logs. |
| **phone_number** | Usually not needed. | Resuming lessons does not depend on phone numbers. | Do not require a phone number for this purpose. |
| **date_of_birth** | Usually not needed. | Does not identify the most recent lesson. | Remove the field, unless another purpose has an independent basis. |
| **precise_location** | Not appropriate in this hypothetical scenario. | GPS does not improve lesson restoration. | Do not collect from location SDKs. |
| **raw_clickstream** | Usually excessive. | A single lesson status record is typically sufficient. | Use completion events or final state instead of every click. |
| **device_id** | May be needed for device-specific sync features, but not needed by default. | Depends on the multi-device experience design. | Evaluate syncing via account and appropriate session. |

**Note:** "Needed" is not a permanent legal label. If the product changes its purpose or has other obligations (such as account protection requirements or age-appropriate content distribution rules), a separate assessment must be conducted with corresponding data and safeguards, rather than silently bundling it into the resume learning feature.

## 7. Minimization in Forms and User Experience

Forms are the clearest place to apply **collecting at the right time, for the right need**:

- Mark as **required** only the fields necessary for the function or valid obligation currently being executed.
- **Progressive collection**: only when the user actually enables SMS should you request a phone number; only when a certificate/receipt requires additional details should you ask within the necessary scope.
- Do not use a single bundled consent checkbox to combine service registration, marketing, and partner sharing with different purposes where law requires separation.
- Explain **why a field is needed** at the point of entry, especially if users may struggle to see its connection to the feature.
- Do not automatically retain partially entered values, uploaded files, or autofilled data when not yet needed for a valid purpose.
- For data involving children or vulnerable groups, examine risks and context-specific protection conditions.

### Before and After Example

**Initial design:** account creation screen requires email, password, phone number, full date of birth, address, workplace, profile photo, and GPS.

**Minimized design:** to initialize a basic account, require only a login identifier and authentication credentials necessary per the design; when a specific feature creates a need, collect the additional appropriate data and fulfill related processing obligations. Profile photo can be optional; GPS location is not collected without an actual appropriate purpose.

Passwords should not be stored in plaintext. Credential management requires dedicated security measures, such as an appropriate password handler, but **password security** and **reducing profile fields** are two complementary decisions.

## 8. Minimization in APIs, Databases, and Backend Systems

A UI that displays only email and name might still call an API returning date of birth, phone number, address, scores, and internal data. Not displaying a field on screen does not stop the data from being processed.

### API Response Example

**Returning too much data for the course list page:**

~~~json
{
  "learner_id": "LRN-2401",
  "display_name": "An",
  "email": "an@example.org",
  "phone": "0900000000",
  "date_of_birth": "1995-07-16",
  "home_address": "Detailed address",
  "course_id": "PRIV-101",
  "course_title": "Privacy Fundamentals",
  "completion_percent": 65,
  "internal_support_notes": "..."
}
~~~

**Serving the "resume learning" page with just-enough data:**

~~~json
{
  "course_id": "PRIV-101",
  "course_title": "Privacy Fundamentals",
  "completion_percent": 65,
  "last_lesson_id": "LESSON-08"
}
~~~

The values above are **hypothetical data**. In a real system, user identification must be performed securely at the authentication and access layer; do not rely on the client sending an arbitrary learner ID to read another user's data.

### Technical Control Points

| Location | How to Reduce Data | Checks to Perform |
|---|---|---|
| **API request** | Allow the client to send only fields needed for the operation; control updatable attributes. | Test requests with fields outside the schema; ensure no silent writes to records. |
| **API response** | Use purpose-specific DTOs/views tailored to the caller's permissions. | Verify sensitive fields do not appear in JSON, errors, or metadata. |
| **Database** | Separate data by purpose, tables, and access permissions where appropriate. | Do not run queries returning all columns if only a few fields are needed; verify data-layer permissions. |
| **Message / event** | Limit event payloads; do not attach the full user profile. | Review schemas when adding attributes or new subscribers. |
| **Logs / tracing** | Avoid logging request bodies, tokens, emails, and sensitive data by default. | Inspect logs across reverse proxies, APM, application errors, and tracing. |
| **Cache / search index** | Store only fields needed for queries; set expirations and restrict access. | Do copies expire automatically and get deleted upon valid requests? |
| **BI / data lake** | Provide analytical datasets with reduced fields, grouping, and restricted identifiability. | Check joins, small groups, refresh schedules, and export permissions. |
| **Backup** | Control backup scope and expiration cycles aligned with recovery needs. | Define how data is handled during restores after a deletion/restriction order. |

**Common mistake:** calling a "lightweight" endpoint where the backend returns a full object and the frontend picks a few fields to display. Excess data has still been transmitted to the client and may appear in caches, debugging tools, or logs.

## 9. Logs, Telemetry, and Behavioral Analytics Tools

Technical data such as IP addresses, cookie IDs, user agents, URLs, timestamps, session IDs, and clickstreams can be linked to an individual. Therefore, ask **which events are truly necessary for operational or analytical purposes** before installing an SDK that records all behavior.

**Example purpose:** finding why a user cannot complete the assignment submission step. A design might collect error code, application version, browser family, time bucket, and a scoped correlation ID within the necessary limits. It typically does not need full-screen captures containing personal info, keylogging, or the full assignment content.

~~~yaml
event_name: lesson_submission_failed
purpose_id: PERF-ERROR-01
allowed_fields:
  - error_code
  - application_version
  - browser_family
  - time_bucket
  - scoped_correlation_id
disallowed_by_default:
  - raw_request_body
  - password
  - access_token
  - precise_geolocation
  - full_answer_content
retention_rule: refer_to_approved_diagnostics_policy
~~~

The YAML sample is **illustrative**; having a field on an allowlist does not automatically prove legal basis or corresponding obligations. You must assess whether the correlation ID can be traced back to an individual, who can view the mapping, and how long it must be kept. For complex incidents, collecting additional diagnostic data **conditionally and within controlled scope** may be appropriate, rather than logging detailed data for everyone by default.

### Enabling Telemetry by Need Tier

1. **Overview metrics:** error counts, latency by application version, success rates.
2. **Minimum diagnostic events:** error code, action flow, correlation ID within a limited time window.
3. **Case-by-case detailed collection:** when an issue cannot be resolved with less granular data, there must be a separate decision, scope, controls, and time limit.

This approach reduces the risk of logs becoming an uncontrolled replica of the production database.

## 10. Analytics and AI: Collect Only What the Model Truly Needs

Data analytics and machine learning tend to drive a "collect as much as possible" demand. However, a model with more features does not necessarily deliver better results commensurate with the privacy intrusion or risk of erroneous predictions.

For a specific problem, you should:

- Define the **output** and what decisions will rely on that output.
- Select directly relevant **features** and verify the necessity of each field group.
- Compare the effectiveness of a **fewer fields, lower granularity, shorter time window** option against collecting more.
- Assess the feasibility of using **synthetic data or pseudonymized data** when purpose and risk level allow.
- Do not include private information in tickets, messages, or attachments in training datasets by default.
- Determine whether a model partner processes under instructions or uses data for its own purposes; examine flows and sharing conditions.
- Manage **inference outputs** as personal data when tied to an identifiable person, even if inputs were reduced.
- Assess impacts, bias, consequences for individuals, and PIA/DPIA needs based on processing nature and applicable law.

### Example: Predicting Dropout Risk

The Data team wants to predict which learners might not complete an enrolled course. An initial request proposes ingesting learning history, date of birth, GPS location, full web browsing history, course purchase transactions, and support chat content.

Before using every field, test data **directly serving the learning question**: time since last study session, number of completed lessons, course deadline, and progress against plan. Then evaluate whether any additional field is genuinely necessary and has appropriate processing conditions. If outputs are sent to enterprise managers or used to affect learners, examine transparency, access rights, accuracy, and adverse classification risks.

**Do not assume "the model is already trained" means the data no longer relates to individuals.** Training datasets, embeddings, inference data, test copies, and partner exports all require assessment regarding how closely they can be linked to people.

## 11. Minimization When Sharing with Partners and Multiple Tenants

A partner handling payments, sending emails, supporting customers, or providing infrastructure should receive only the **data necessary for the defined activity**, along with appropriate safeguards and processing conditions. Signing a contract does not automatically create a right to send the entire dataset to a partner.

| Activity | Data Typically Needing Consideration | Data Not Automatically Needed for Sharing |
|---|---|---|
| **Sending course confirmation emails** | Target email address, notification details, required reference ID. | Date of birth, full learning history, scores, ticket contents. |
| **Processing transactions** | Order reference, payment amount, transaction data per role and service. | Learner's click history or quiz results. |
| **Account error support** | Ticket ID, account status, error code, and necessary diagnostic data. | Full list of all customers' accounts, entire sensitive profiles. |
| **B2B training reports** | Progress on courses assigned by the enterprise and permitted fields. | Courses self-purchased by the learner, activity outside the tenant or program. |
| **Completion rate analytics** | Broadly grouped figures or datasets with reduced identifiability as needed. | Everyone's emails and personal profiles when only aggregate metrics are required. |

**Context separation:** a learner may both take enterprise-assigned courses and purchase personal courses. If the enterprise views progress reports, the reporting scope must be defined by program and evaluated permissions. Two profiles sharing the same email do not automatically permit merging learning histories.

### Decisions Before Sharing

Verify **who receives it, for what purpose, exactly which fields are needed, via what mechanism, for how long, and who handles deletion or processing restriction requests**. Specify the roles of the parties (the party determining purposes, the processor acting on instructions, or another relationship) according to actual operations. If data moves cross-border or the recipient uses it for a new purpose, applicable conditions must be evaluated separately.

## 12. Minimization in Data Retention and Deletion

The minimization principle also applies **after collection**. Data that was once necessary may no longer be needed when a course finishes, a ticket closes, marketing permission is withdrawn, or a contractual relationship ends.

| Data Type | Purpose | Event to Check in Retention Review | Notes |
|---|---|---|---|
| Learning progress | Allow learners to resume and track results. | Course completion, account termination, program expiration. | Check history retention needs and applicable obligations/policies. |
| Error logs | Diagnose and troubleshoot issues. | End of analysis period, error resolved, end of investigation need. | Shorten retention; do not copy to long-term warehouses by default. |
| Support tickets | Resolve the requester's issue. | Ticket closed and valid support period ended. | Check third-party content, attachments, and copies. |
| Marketing lists | Send messages under appropriate processing conditions. | User withdraws consent / changes preference or purpose ends. | Stop processing for this purpose; minimal data may be needed to record the choice under a valid basis. |
| Transaction records | Process orders, refunds, and related obligations. | Transaction completed, applicable obligation period ended. | Do not automatically delete all records upon account closure if valid retention requirements apply. |
| Training data | Develop or evaluate models per finalized purpose. | Training phase completed or purpose changes. | Review copies, derived sets, outputs, and corresponding deletion conditions. |

Do not assign an arbitrary limit such as "30 days for all data." You must define **start trigger, retention period or end criteria, permitted exceptions, and enforcement mechanisms** per purpose. Account for data in caches, exported files, BI, backups, and vendors.

### Why UI Deletion Is Not Enough

When a user deletes an account, the UI may no longer show the email; however, analytics warehouses, support tools, and backups may still contain related information. The system needs a data inventory, processing flows, and reconciliation procedures to execute decisions within the proper scope. If a portion of data must be validly retained, restrict its use and set clear timelines, while responding truthfully per applicable rights and obligations.

## 13. Minimization and Data Subject Rights

Individual rights may include the right to be informed, access, rectification, erasure, restriction/objection to certain activities, withdrawal of consent, or data portability under applicable law. Minimal collection design reduces the data that must be located when handling requests, but **does not replace rights fulfillment procedures**.

**Example:** a person withdraws consent to receive newsletters. The system must stop corresponding marketing activities and synchronize the preference with vendors when necessary, but does not automatically have to delete data used for an active account under another basis. Conversely, deleting the main account does not guarantee data in logs, tickets, analytics warehouses, or at partners has been handled.

To fulfill requests, operations teams need to know **purpose, source, data categories, storage locations, recipients, and retention periods**, while having proportionate identity verification, exception assessment, and proper outcome recording. Creating additional copies of data solely to fulfill requests must also be evaluated for necessity and protection.

## 14. Team Responsibilities in a Minimization Decision

| Role / Group | Practical Responsibility | Questions to Ask |
|---|---|---|
| **Product Owner** | Describe purpose, feature needs, essential fields, and success criteria. | Without field X, what outcome does the feature lack? |
| **Engineering / Architecture** | Choose data models, payloads, collection points, granularity, access permissions, and deletion flows. | Do APIs, events, caches, and logs generate excess data? |
| **Data / Analytics / AI** | Verify feature needs, aggregations, time windows, linkability, and inference outputs. | Can comparable results be achieved with fewer fields or less identifiability? |
| **Security** | Identify data needed for security and protection controls, access control, bounded logging. | Which logs are needed for investigation, retained until when, and who can view them? |
| **Privacy / Legal** | Assess purpose, legal basis, transparency, rights, sharing, retention conditions, and PIA/DPIA needs. | Does the extra data field align with processing conditions and impact on individuals? |
| **Vendor / Procurement** | Limit data received by partners, track purposes and deletion/onward sharing conditions. | Does the vendor need this data to perform the contract? |
| **Support / Operations** | Enforce proper access scope; avoid putting excess data into tickets and exports. | Can the request be resolved without viewing the entire profile? |

The responsibilities above form an internal coordination framework; they **do not determine the organization's legal role** as a data controller or data processor. Legal roles must be determined based on actual operations and applicable regulations.

### Criteria for Approving a New Field

Implementation teams should require a new field proposal to state: **purpose**, **outcome unattainable without it**, **less intrusive alternatives considered**, **sensitivity level**, **authorized accessors**, **recipients**, **retention period**, **impact on notice/rights**, and **Owner**. If answers are missing, mark as requiring assessment before implementation; do not interpret blank cells as approval.

## 15. Documentation: From Data Minimization to Data Contract

A clear metadata template helps system maintainers understand why each field exists. The following sample illustrates a **data contract** for a lesson completion event:

~~~yaml
contract_id: EVT-LESSON-COMPLETED
purpose_id: PUR-LEARNING-PROGRESS
subject_group: registered_learners
purpose: record_course_progress
owner: learning_product
fields:
  learner_id:
    required: true
    justification: associate_progress_with_correct_learner
  course_id:
    required: true
    justification: identify_course
  lesson_id:
    required: true
    justification: identify_completed_lesson
  completed_at:
    required: true
    justification: record_completion_time_when_needed
excluded_fields:
  - phone_number
  - home_address
  - precise_gps_location
  - raw_keyboard_input
allowed_consumers:
  - learning_progress_service
retention_policy_ref: APPROVED_LEARNING_RETENTION
subject_rights_workflow: PRIVACY_REQUESTS
review_triggers:
  - new_data_field
  - new_consumer
  - purpose_change
  - new_retention_rule
~~~

This is an **illustrative example**, not an approved policy. One cannot infer that the **completed_at** field is always needed in every implementation; if only completion status is required, consider whether an exact timestamp is genuinely necessary. Learner IDs may still constitute personal data if traceable back to a specific person.

### Checks When Changing Schemas or Integrations

A review process may require:

1. New fields are tied to a purpose ID and necessity justification.
2. Fields from full objects are not automatically added to events or APIs via full-object serialization.
3. Data recipients and access permissions are defined by purpose.
4. Logging and tracing systems do not record fields excluded from business payloads.
5. Retention policies, copies, deletion flows, and data subject request workflows are updated.
6. Significant changes are routed through risk assessment and PIA/DPIA processes when needed.

## 16. Practical Scenario: Personalizing Learning Recommendations

**Context:** LearnHub wants to display three relevant courses to each learner in the app. The development team proposes collecting email, date of birth, GPS location, external web browsing history, all support messages, list of completed courses, per-lesson engagement levels, and workplace information.

### Step 1 — Define the Purpose

The initial description "personalization" is not clear enough. An assessable purpose is:

> Use completed courses and topics of interest indicated by the learner within the app to rank a short list of relevant next courses, displayed to the learner themselves when they view the course discovery page.

This purpose has a clearer scope, output, and recipient group. Processing basis, notice, choices, and related conditions must still be determined prior to deployment.

### Step 2 — Evaluate Each Proposed Data Item

| Data Item | Initial Assessment | Proposed Handling |
|---|---|---|
| Learner ID | May be needed to associate the recommendation list with the right account. | Restrict to the recommendation service; apply context-based access control. |
| Completed courses and topics | Directly relevant to competence and interests shown in the app. | Use only needed fields; check adequacy and retention period. |
| Learner-selected favorite categories | May fit the recommendation experience. | Collect if the feature allows and with appropriate notice/conditions. |
| Detailed scores | Necessity not yet proven solely for recommending courses. | Test an approach without scores or using aggregate levels if appropriate. |
| Email | May be needed for the account, but not necessarily fed into the ranking algorithm. | Avoid passing email to the model if unneeded. |
| Date of birth | Not needed by default. | Exclude from the feature set unless another specific purpose and appropriate conditions apply. |
| Precise GPS | No clear relevance to recommendations based on completed courses. | Do not collect for this purpose. |
| External browsing history | Risk of tracking beyond expectations and currently unnecessary. | Do not ingest by default; evaluate separately if another proposal arises. |
| Support ticket contents | May contain private info and third-party info. | Do not feed into training/recommendation datasets by default. |
| Workplace | Not inherently needed for in-app recommendations. | Separate from personal profile; do not use for recommendations unless a separate purpose and conditions apply. |

### Step 3 — Reduce Both Outputs and Recipients

The recommendation system only needs to return a list of course IDs along with an appropriate display reason, rather than returning the full learner profile, behavioral logs, and input features to the client. If an enterprise buyer wants reports, that is a **separate** processing flow; do not automatically share individual recommendation profiles with enterprise administrators.

~~~mermaid
flowchart LR
    A["Purpose: recommend next courses"] --> B["Select relevant and necessary data"]
    B --> C["Learner ID + completed topics/courses"]
    C --> D["Access-controlled recommendation service"]
    D --> E["App: recommended course IDs"]
    B --> F["Exclude GPS, tickets, external browsing when unneeded"]
    D --> G["Access controls, retention, rights, and risk assessment"]
~~~

### Step 4 — Measure Quality Without Expanding Data by Default

The Data team can compare recommendation relevance using appropriately designed aggregated metrics, such as the rate at which learners select a recommended course. If wanting to use new fields, they must demonstrate practical benefit and examine whether they are necessary, proportionate to risk, and compliant with processing conditions. **A slight improvement in a model metric does not justify collecting private data at scale.**

### Step 5 — Design Retention, Sharing, and Deletion Capabilities

Determine which data is stored in the recommendation service, which training sets are created, whether AI vendors receive data, who has access, retention periods, and how to handle learner rights requests or purpose termination. Deleting a profile solely in the main application may fail to address copies in analytics or at partners.

## 17. Common Misconceptions

1. **"Collect as little as possible, even if insufficient for the purpose."** Incorrect: data must be adequate and sufficient for the purpose, then limited to what is necessary.
2. **"Once we have consent, collecting any field is fine."** Incorrect: purpose scope, necessity, consent conditions, and corresponding obligations must still be evaluated.
3. **"Encryption is enough."** Encryption protects data that is kept; it does not answer why the data had to be collected.
4. **"No name means no personal data."** Account IDs, IPs, cookies, and event sequences can indirectly identify users.
5. **"Reducing columns completes minimization."** You must also examine record counts, time windows, granularity, copies, recipients, and derived data.
6. **"Public data needs no minimization."** Publicly available information can still be personal data and remain subject to processing limits.
7. **"All technical logs must be kept indefinitely."** Security/operational purposes and appropriate retention limits must be defined; protect logs as data potentially linked to individuals.
8. **"Since it's already stored, reusing it for AI causes no issues."** A new purpose requires separate evaluation, even when no additional data is collected.
9. **"Aggregated reports are always anonymous."** Small groups or intersecting filters can allow inferring an individual's results.
10. **"Just deleting the account makes all copies disappear."** BI, caches, exports, backups, vendors, and valid retention obligations must also be addressed.
11. **"Minimization is only Privacy's job."** Product, Engineering, Data, Security, Support, and partners all create or control data in the system.
12. **"Once a data field was needed, it will always be needed."** Necessity must be re-evaluated when purposes, features, timelines, or processing conditions change.

## 18. Quick Exercises with Answers

**Question 1.** A learning page only displays the course title and progress, yet the API returns the full learner profile including phone number, date of birth, address, exam scores, and support notes. Is the system minimized?

**Suggested answer:** No. The API still transmits excess data to the client even though the UI does not display it. Design a DTO/endpoint returning only the fields needed for the screen and enforce access control on the backend.

**Question 2.** The analytics team needs to know how many people completed a course in a month. Do they necessarily need every learner's email?

**Suggested answer:** Usually not. Aggregate results can be computed from data in a controlled environment and only appropriate statistics published. Check for small groups and reverse-identification risks.

**Question 3.** The anti-fraud unit wants to store login logs. Does data minimization require deleting all logs immediately after login?

**Suggested answer:** No. If logs are genuinely needed for security and meet appropriate processing conditions, necessary fields and retention periods may be kept. Define the purpose, log types, access, deletion triggers, and exceptions to avoid excessive collection/retention.

**Question 4.** A user withdraws consent to receive marketing emails. Should their payment transaction data be automatically deleted immediately?

**Suggested answer:** You cannot conclude that. Stop marketing activities within the scope of the withdrawn consent and separately assess legal bases, retention obligations, and rights regarding transaction data.

**Question 5.** The AI team says adding GPS data will improve course recommendation accuracy by 0.2%. Is that enough to approve collecting GPS?

**Suggested answer:** Not yet. You must assess whether the improvement is genuinely necessary for the purpose, whether less intrusive alternatives exist, impact on individuals, legal basis, transparency, choice, retention, and risks. A performance metric alone does not determine appropriateness.

## 19. Data Minimization Implementation Checklist

Before deploying forms, tracking events, analytics pipelines, partner integrations, or AI features, review:

- [ ] Is the **purpose** specific, documented, and assigned an owner?
- [ ] Does each data field have a **necessity justification** tied to the outcome of the purpose?
- [ ] Have options for **non-collection, just-in-time collection, reduced granularity, or aggregated/pseudonymized data** been evaluated where appropriate?
- [ ] Have record counts, subject scope, **frequency**, time windows, and identifiability been bounded?
- [ ] Do forms clearly distinguish **required, optional, and conditionally collected fields**?
- [ ] Do APIs, logs, events, caches, BI, and AI systems avoid copying excess fields?
- [ ] Do recipients, partners, and administrators only have permission to view **the right fields, for the right purpose, and in the right context/tenant**?
- [ ] Have processing bases, transparent notices, and data subject rights/choices been established under applicable regulations?
- [ ] Are there rules for **retention periods, deletion, copies, and valid exceptions** per data category?
- [ ] Are purpose registers, data inventories, lineage, and data contracts updated when adding fields, purposes, or recipients?
- [ ] For sensitive data, large-scale tracking, profiling/inference, or broad sharing, have **PIA/DPIA** needs and risk mitigations been evaluated?
- [ ] Has **actual runtime behavior** been verified via API responses, event payloads, logs, and access permissions, rather than relying solely on design docs?

**Takeaway:** Data minimization is providing a clear answer to the question **"how much personal data do we actually need to process to achieve the specified purpose?"**. The answer must cover which data, whose data, how granular, when collected, who uses and shares it, and how long it is kept. Applying the principle from design time reduces risk, simplifies governance, and supports exercising individual rights across the entire data lifecycle.
