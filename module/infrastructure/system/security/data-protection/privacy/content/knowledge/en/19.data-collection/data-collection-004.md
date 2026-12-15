# Input Format and Quality Validation

**Chapter:** Data Collection  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification and data minimization to transparent notice and data subject rights; applying Privacy by Design, sharing governance, retention, erasure, and privacy impact assessments.

A learner enters an email into an account creation form: `HocVien+KhoaA@Example.ORG`. The UI reports "invalid email" because it only permits lowercase letters. The learner has to change contact addresses, while the system still sends the rejected string to analytics logs. In a B2B workflow, a student roster import file contains the date `03/04/2026` without specifying format; the server reads March 4 while the sender meant April 3. Consequently, study reminders fire wrongly, learners receive ill-timed notices, and progress data links to the wrong program.

These incidents share a common lesson: **input validation is not merely syntax checking**. Data must be **structurally sound, sufficient without exceeding purpose, unambiguous in meaning, tied to the right person, provenance-tracked, and handled safely when invalid**. Without controls, data quality errors become privacy failures: over-collection, misdirected disclosures, profile misattribution, flawed inferences, or obstructing individuals from exercising rights.

**Input format and quality validation** is defining and enforcing a **data contract** for information collected from users, APIs, partners, SDKs, forms, import files, and events: what kind of data, what structure, what semantics are accepted, how source/identity is verified, when intake or rejection is permitted, and how data is protected even when errors occur.

> **Scope Limit:** An input that is "format-valid" does not prove **truthfulness**, sender authority, a lawful basis for processing, or eligibility for sharing. Examples of dates, ID formats, statuses, and purposes are illustrative only, not statutory mandates. Legal obligations, requirements for children, sensitive data, retention limits, and subject rights must be determined by context and applicable law. Quality checks complement rather than replace Privacy by Design, security reviews, or PIA/DPIA when needed.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **format validation, schema validation, semantic validation, business rules, source/identity verification, and privacy checks**.
2. Specify which fields **genuinely need collection**, whether mandatory or optional, and establish data contracts defining type, length, structure, value, and unit limits.
3. Validate common inputs—such as **emails, phone numbers, dates/times, Unicode, identifiers, multi-line text, file uploads, JSON, and CSV**—without arbitrarily rejecting valid data.
4. Identify and reduce **personal data exposure** via validation errors, logs, telemetry, test data, and error queues.
5. Design multi-layer validation across **client → API → business logic → database/events → downstream**, with the server as the trusted decision point.
6. Control linking data to the **right person/tenant/program**, preventing overwrites or leaks caused by bad inputs.
7. Build verifiable **test suites, quality metrics, error-handling workflows, and Owners**, not just "added a regex."

## 2. Why Is Input Quality a Privacy Issue?

Privacy suffers when **how data is collected and interpreted** alters the information or relationship with the data subject.

| Input Error | Product Consequence | Potential Privacy Harm |
| --- | --- | --- |
| Wrong email or linked to wrong account. | Sends notifications to wrong address. | Exposes learning status, course info, or private data of others. |
| Tenant ID taken directly from client. | Attaches learning events to wrong program. | Another company views personal progress or learning history. |
| Birth date mandatory though unused. | Form has more fields than needed. | Over-collection and heightened risk of exposure/out-of-purpose retention. |
| Completion date parsed in wrong timezone. | Inaccurate progress reports. | False "incomplete" label may harm training opportunities. |
| Free-text strings written verbatim to app logs. | Convenient short-term debugging. | Leaks health info, IDs, or support details into wide-access logging tools. |
| Import file uses undefined column headers. | Records mapped incorrectly. | Merges employee/learner data onto wrong person or purpose. |
| Un-schematized new field gets saved anyway. | Undesigned data emerges. | Purpose, notice, rights, and retention fail to cover the new data. |
| AI risk scores labeled as ground truth. | Recipients treat predictions as fact. | Adverse assessments, lost opportunities, or inability to correct false inferences. |

**Never conclude "data is inaccurate so we must collect every extra field to verify."** Additional collection is justified only when a verification need is **specific, proportionate, and meets processing conditions**. Many errors are solved by better design—such as date pickers instead of demanding ID photos.

## 3. Six Validation Layers to Distinguish

| Layer | Validation Question | Example | What This Layer Does Not Prove |
| --- | --- | --- | --- |
| **Format** | Does the string match expected readable shape? | `2026-11-30` per ISO date. | Whether the date matches a real event. |
| **Schema/type** | Do fields, types, sizes, and structure fit? | `completion_percent` is a number in allowed range. | Whether the value belongs to the right person. |
| **Semantic** | Are meaning, units, order, and relationships sensible? | `course_end_at` not earlier than start date when rule requires. | Whether processing purpose is permitted. |
| **Business** | Is the value valid for current state and function? | Record completion only upon valid outcome event. | Whether sender is authorized to edit the record. |
| **Provenance/identity** | Who sent it, is the source trusted, whose record is it? | Tenant taken from auth context, not body. | Whether the data is factually true in reality. |
| **Privacy & processing conditions** | Needed to collect, within purpose, scope, recipients, retention, and rights? | Reject GPS field for resume-lesson feature. | Absence of other system risks. |

An input can **pass the first five layers yet fail the privacy layer**: a well-formed, verified phone number belonging to the user, yet **unneeded** for saving lesson position. Conversely, valid and necessary data still requires **access, logging, sharing, and retention** protections.

## 4. Start with Purpose and a Minimal Field List

Before writing validation, the team must answer: **why does this field exist?**. If there is no purpose, do not write a regex to rationalize collecting it.

### LearnHub Matrix: Resume Lesson Feature

| Proposed Field | Truly Needed? | Input Rule | Privacy Rule |
| --- | --- | --- | --- |
| `course_ref` | Needed to identify course. | Valid identifier existing within access scope. | Do not let client pick someone else's course. |
| `lesson_ref` | Needed to identify lesson position. | Belongs to stated course; reject overly long arbitrary strings. | Do not expose another person's lesson history. |
| `completion_state` | Possibly needed. | Defined enum updated via trusted flow. | Distinguish self-reported data from system-confirmed data. |
| Email | Unneeded in progress payload if session authenticated. | Do not collect extra just to link records. | Use server-authenticated subject ID. |
| Phone number | Unneeded for this scenario. | Do not create input field. | Avoid over-collection. |
| GPS | Unneeded. | Do not request location permissions/SDK for this purpose. | Avoid out-of-purpose tracking. |
| Detailed keystroke/click history | Unneeded. | Do not log events just to remember last lesson. | Minimize long-term behavioral profiling. |
| Private support data | Unrelated. | Never use as source for progress saving. | Avoid mixing purposes. |

**Principle:** `required` applies only to fields **mandatory for a specific business need**; `optional` does not mean collect arbitrarily. Optional fields still require purpose, notice, and applicable conditions.

## 5. What Should an Input Contract Describe?

An input contract should bind to a **specific API, event, or form**, not just a database table name.

| Property | Recommended Description | Example |
| --- | --- | --- |
| **Field name** | Consistent name and version. | `lesson_ref`. |
| **Purpose** | Why data is needed. | Save lesson to resume learning. |
| **Type & nullability** | String/integer/boolean/date; what missing, empty, and null mean? | Required lesson code, `null` rejected. |
| **Format & bounds** | Shape, length, value range, units. | Lesson code within approved length. |
| **Source/trustworthiness** | Client, login session, internal system, or partner. | Subject ID must be resolved server-side. |
| **Cross-field relation** | Semantic constraint. | Lesson must belong to active course. |
| **Allowed consumer/recipient** | Who receives it and why? | Learning Progress Service. |
| **Classification** | Identifiability, sensitivity, and access restrictions. | Indirect personal data. |
| **Retention & rights** | Milestones, storage policy, rectification/erasure, downstream. | Reference approved rule. |
| **Error behavior** | How rejection/clarification responds? | Field-level error codes, do not echo private values. |
| **Review triggers** | When to re-review? | Added field, purpose change, new recipient, or AI feature. |

Having `purpose_id` or `retention_policy_ref` metadata **does not prove** processing is lawful; values must be confirmed through proper governance workflows.

## 6. YAML Data Contract Example

The sample below illustrates principles only—**not a production deployment config**:

~~~yaml
contract_id: LEARN-PROGRESS-INPUT-V1
service_name: SECURITY_DATA_PROTECTION_PRIVACY
status: DRAFT_REQUIRES_REVIEW
purpose:
  id: RESUME_ASSIGNED_LEARNING
  description: save_last_lesson_for_authorized_learner
legal_basis_review: PENDING_APPLICABLE_LAW_REVIEW
data_subject_group: registered_learners
source: authenticated_learning_app
fields:
  course_ref:
    type: string
    required: true
    max_length: 64
    ownership_check: course_access_for_current_subject
  lesson_ref:
    type: string
    required: true
    max_length: 64
    relationship_check: lesson_belongs_to_course
  progress_state:
    type: string
    required: false
    enum: [STARTED, RESUMED]
excluded_fields:
  - email
  - phone
  - birth_date
  - precise_location
  - raw_keystrokes
subject_reference_source: authenticated_server_context
tenant_scope_source: trusted_authorization_context
allowed_consumer:
  - learning_progress_service
record_access_policy: subject_and_course_scoped
retention_policy_ref: TO_BE_APPROVED
rights_workflow_ref: PRIVACY_REQUESTS
error_handling:
  echo_raw_input: false
  log_sensitive_values: false
review_triggers:
  - add_field
  - new_recipient
  - purpose_change
  - new_data_source
  - retention_change
~~~

`DRAFT_REQUIRES_REVIEW`, `PENDING_APPLICABLE_LAW_REVIEW`, and `TO_BE_APPROVED` are **blockers to resolve**, not pre-approved defaults. `course_ref` or `lesson_ref` values can still be indirect personal data when linked to an account.

## 7. Input States Commonly Conflated

An input may be **completely absent, present as null, empty string, whitespace-only, or a valid value**. Define the exact meaning for every field.

| JSON Input | Possible Interpretation | Decision to Specify |
| --- | --- | --- |
| Key `display_name` absent | User did not provide; keep old value in PATCH. | Is omission allowed? |
| `"display_name": null` | Request to clear value or no data yet. | What does `null` mean; is clearing permitted? |
| `"display_name": ""` | Empty string. | Is an empty display name accepted? |
| `"display_name": "   "` | Whitespace characters only. | Normalize or return error? |
| `"display_name": "  Nguyễn A  "` | Leading/trailing whitespace. | Trim without losing meaning? |
| `"completion_percent": 0` | Valid zero value in many models. | Never treat "falsy = missing." |
| `"newsletter_opt_in": false` | Explicitly opted out, unlike unasked. | Never overwrite to `true` on merge. |

Do not apply a blanket "if empty, replace with default" rule across all fields: **defaulting consent, completion status, gender, birth date, or country** creates false data and violates privacy.

## 8. Normalization Must Not Destroy Meaning

**Normalization/canonicalization** reduces format discrepancies, yet can discard necessary data if misapplied.

- Leading/trailing whitespace can be trimmed on some fields if **meaning is well-defined** and users lose no valid data.
- Personal names have diacritics, spaces, hyphens, apostrophes, or non-Latin scripts: **never use an ASCII-letters-only regex**.
- Emails have specific syntax rules and parts where **case sensitivity can matter per standards**; do not arbitrarily alter entire addresses, strip `+` tags, or drop dots to "merge users."
- Phone numbers need country context and can have area codes, leading `0`s, and `+` signs; **never store as integers**, which drops leading zeros.
- Dates/times must separate `date` from `timestamp`, handling timezones, DST, or conversion rules where relevant; never guess `03/04/2026` without a defined format.
- Unicode can contain combining marks and special spaces; systems must **preserve valid characters** and prevent unintended transformations.
- Never "strip all special characters" as an SQL injection defense; use parameterized queries and context-appropriate output encoding.

### A Bug with Privacy Consequences

Suppose a system strips `+tag` from emails before authentication or notification routing. That transformation can cause the system to **erroneously merge two account flows, misdeliver messages, or break how users segregate email purposes**. Prove canonicalization rules fit function and identity controls rather than guessing.

## 9. Email Validation: Syntax Does Not Equal Ownership or Deliverability

Email is common yet easily over-constrained or under-checked.

| Check | What It Accomplishes | What It Cannot Conclude |
| --- | --- | --- |
| **Reasonable syntax check** | Catches strings unusable under defined format. | Address exists or belongs to sender. |
| **Length & character checks** | Limits oversized inputs, prevents parser crashes. | Address will deliver mail successfully. |
| **Channel verification** | Verifies control over an inbox at verification time. | User is authorized to represent every account tied to that inbox. |
| **Bounce handling** | Detects delivery status. | Can automatically redirect info to another address. |
| **Controlled dedup** | Reduces duplicate profiles in valid contexts. | Two similar emails always belong to one person. |

**Do not deploy overly narrow email regexes** (e.g., `.com`-only, single TLD, or banning `+`) forcing users to supply another email. For internationalized addresses, evaluate appropriate libraries, encodings, and mail pipelines rather than writing untested complex expressions.

### Avoiding Account Leakage via Validation Errors

A message saying "This email belongs to learner Nguyễn A, enrolled in course X" causes **account enumeration** and data leakage. Flows like password recovery need messages that **do not unduly reveal account existence**, paired with rate limits and abuse monitoring. Never hide messages to deny valid user access; design safe verification paths.

## 10. Phone Numbers, Addresses, and Contact Details

These fields have many valid real-world formats and are frequently over-sanitized.

### Phone Numbers

- Request only with **appropriate purpose and basis**; never require phone numbers for email-only features.
- Store as **strings**, preserving country codes and leading zeros; avoid numeric casting.
- Distinguish **a string shaped like a phone number** from **a reachable number belonging to the sender**.
- If verification is needed, use proportionate methods; never ask for OTPs in support chat or log verification codes.
- Never infer nationality, residence, or legal jurisdiction **solely from country calling codes**.

### Addresses

- Real addresses can span multiple lines, vary in component order, and use multiple scripts. Never force everyone into a single-country format if serving multiple regions.
- If only regional pricing is needed, see if a **coarse region/area code** replaces full address.
- Never infer continuous location from billing/shipping addresses; payment purpose differs from behavioral tracking.
- An address provided for handling one support case cannot automatically be used to send ads.

**Privacy by Design:** a field is needed only when genuinely required for the defined service—not because a prebuilt UI component includes it.

## 11. Dates, Times, Durations, and Timezones

Temporal data easily introduces drift, especially in study schedules, training deadlines, and reporting.

| Data | Format to Define | Risk If Omitted |
| --- | --- | --- |
| Calendar date (`date`) | `YYYY-MM-DD`, do not apply timezone shifts to pure dates. | Date shifts by a day across regions. |
| Exact timestamp | ISO 8601 with explicit offset or UTC. | Ambiguous receipt times, study events, or deadlines. |
| User local time | Time + timezone/offset + calendar rules per feature. | Reminders or completions calculated at wrong times. |
| Duration | Explicit unit (`seconds`, `minutes`). | Off-by-60x errors corrupting reports. |
| File import dates | One published format; never guess `03/04`. | Mis-inferred program deadlines. |

### Time Validation Example

~~~json
{
  "course_due_date": "2026-12-15",
  "learner_timezone": "Asia/Ho_Chi_Minh",
  "course_due_local_time": "23:59:00",
  "reminder_offset_days": 3
}
~~~

This is a hypothetical structure. If a feature only needs **due date**, collecting GPS or full travel history to guess timezone is unnecessary. Use configured timezone supplied for the assessed purpose. If deadlines depend on program/enterprise timezone, document the **business rule** to avoid inaccurate data.

## 12. Numbers, Ranges, Precision, and Units

Numeric types do not self-document meaning.

| Field | Structural Check | Business/Quality Check |
| --- | --- | --- |
| `completion_percent` | Finite number within defined range, reject NaN/Infinity. | Are calculation source and update state trustworthy? |
| `course_score` | Number with published scale and precision. | Can two exams on different scales be compared? |
| `age` or birth date | Type, range, and legal conditions if collection needed. | Never guess from bad values, avoid over-collection. |
| `learning_minutes` | Defined minute/second unit, non-negative if appropriate. | Overlapping hours or excessive idle-time counting? |
| `risk_score` (AI) | Number within published model range, versioned. | Are confidence, meaning, and impact explained—not treated as fact? |

**Never "fix errors" by silently clamping out-of-range numbers to boundaries.** For example, silently turning 150% into 100% hides source bugs and creates inaccurate assessments. Enforce explicit range rules, log appropriately, and test. Likewise, never round AI scores in ways that flip decision thresholds without reviewing consequences.

## 13. Enumerations, Status Codes, and Missing Data

Enums prevent invalid variants, yet pose risks if **forcing every case into ill-fitting buckets**.

Example progress state:

~~~json
{
  "course_ref": "COURSE-PRIVACY-01",
  "progress_state": "IN_PROGRESS",
  "completion_percent": 45
}
~~~

If states include `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`, the team must define how to handle `UNKNOWN` or unsynchronized events. Never turn `UNKNOWN` into `NOT_STARTED` merely due to missing data: B2B reports might falsely conclude learners never participated despite a data pipeline error.

### Distinguishing Errors from Real Events

- **No submission visible** may mean not submitted or event not yet synced.
- **No quiz result** may mean not taken, ungraded, or lacking view permission.
- **No email** may mean the feature did not collect it or data was lost—not that the subject does not exist.
- **Missing consent state** differs from declined or withdrawn state.

Data contracts must describe **source, missing-data rules, reliability, and update timing**, especially when decisions affect individuals.

## 14. Unicode, Vietnamese, and Multilingual Data

Input validation must support valid names and content from diverse users without turning linguistic differences into data errors.

### Points to Check

1. **End-to-end UTF-8** from form, API, and queue to database and export.
2. **Combining diacritics** and differing Unicode normalization forms; control normalization impact on matching and original content.
3. Length checks should distinguish **bytes, code points, and user-perceived characters (grapheme clusters)**; never slice mid-character in Unicode.
4. Valid names may include **spaces, hyphens, apostrophes, or non-Latin characters**.
5. Preserve display names as the user prefers; never strip diacritics to create a "canonical name" everywhere.
6. Search may support accent-insensitive matching within scope, yet **never overwrite original data** with stripped versions.
7. Never place sensitive names/addresses into error messages or telemetry just to diagnose character bugs.

**Example:** "Nguyễn Thị Ánh" and "Nguyen Thi Anh" do not prove **the same person**. Merging two accounts based on accent-stripped matches can send reports or exports to the wrong subject.

## 15. Validating JSON Structure, Schema, and Undesigned Fields

Input APIs must control not just individual field values but **the entire object structure**.

### A Body with Excess Fields

~~~json
{
  "course_ref": "COURSE-PRIVACY-01",
  "lesson_ref": "LESSON-04",
  "progress_state": "STARTED",
  "email": "learner@example.org",
  "admin_override": true,
  "tenant_id": "ENTERPRISE-B"
}
~~~

If the purpose is solely saving lesson position, `email`, `admin_override`, and `tenant_id` are outside the contract. The system must not **accidentally save or trust** these values simply because a serializer/ORM binds every property.

### Principles

- **Field allowlist**: never bind raw request bodies onto models with sensitive attributes (mass assignment).
- Reject or explicitly handle out-of-schema fields, with versioning and safe error messages.
- **Limit array counts and object depth**, not just total byte size.
- Never allow `null` or omitted fields to overwrite existing states when unintended.
- Distinguish `POST` creation from `PATCH` partial updates with clear semantics.
- Enforce **server-side** validation even when the frontend already checks.
- Derive **subject, tenant, permissions, and scope** from verified auth sessions/trusted sources—never trust client-asserted claims.

## 16. Verifying Provenance and Authorization: Well-Formed Data Can Still Belong to the Wrong Person

A major risk in LearnHub is attaching a well-formed record **to the wrong person or enterprise**.

### Do Not Auto-Merge B2B and B2C by Email

One learner may simultaneously:

- Self-purchase a B2C course.
- Be assigned a course by Enterprise A.
- Have a prior account at Enterprise B.

**Sharing an email does not permit** reporting complete learning history to all related enterprises. `tenant_id` in a request body is merely a **client claim**, insufficient for authorization.

### Boundaries to Verify

| Condition | Verification Question |
| --- | --- |
| **Authenticated subject** | Who owns the current session and at what assurance level? |
| **Record ownership** | Is this person authorized to read/modify the record? |
| **Tenant scope** | Does the record belong to the exact active tenant and relationship? |
| **Program membership** | Was this person assigned to the relevant program? |
| **Field-level authorization** | Does permission to update progress imply permission to edit grades/assessments? |
| **Purpose-bound recipient** | Within what scope will the recipient use the data? |
| **Source integrity** | Was the data self-declared by the client or confirmed by an official assessment system? |

**A valid course code can still be used to access someone else's course.** Validation and authorization are two distinct layers; systems must enforce both.

## 17. Frontend, Backend, and Downstream: Where to Validate?

Validation belongs at multiple points, though **not all points share the same trust level**.

~~~mermaid
flowchart TD
    A["User / Partner / SDK / File Import"] --> B["Client UX: format hints, reduce typos"]
    B --> C["Gateway: auth, size and rate limits"]
    C --> D["Server: schema + semantics + authz + purpose"]
    D --> E{"Valid and within processing scope?"}
    E -->|"No"| F["Safe error or rejection; do not log sensitive payload"]
    E -->|"Yes"| G["Write source of truth with proper metadata"]
    G --> H["Controlled event/outbox"]
    H --> I["BI / cache / vendor: verify downstream contract"]
    I --> J["Monitor quality, retention, and rights"]
    F --> K["Minimal error stats, risk review when needed"]
~~~

### Role of Each Layer

- **Client:** improves UX, helps users fix typos immediately; never an authorization source of truth.
- **Gateway:** authenticates, limits requests, protects infrastructure, avoids leaking data in errors.
- **Server/domain:** schema, semantics, purpose, authorization, business rules, and processing state.
- **Database:** constraints, transactions, relations, integrity; cannot replace authorization checks.
- **Event/queue:** schema version, idempotency, reconciliation, never emit full entities.
- **Downstream:** confirms data reaches right sink, field allowlist, no out-of-purpose reuse.

**Do not stop at "the UI showed a red error."** Data can enter via headless APIs, bulk imports, background jobs, and partners; those entry points need matching contracts and safeguards.

## 18. Validation Errors Must Be Clear Without Leaking Private Data

Error messages must help the sender correct issues without **becoming an information leakage channel**.

| Poor Error Pattern | Risk | Better Response Pattern |
| --- | --- | --- |
| "This email belongs to Nguyễn A, employee at Company B." | Reveals account existence or B2B relationship. | Generic flow-appropriate message offering safe verification/recovery. |
| "Found national ID record X in table Y." | Exposes ID numbers and backend schema. | Field-level error or secure contact guidance, no value echoed. |
| Returning raw SQL exception and request body. | Leaks tokens, data, and system internals. | Error code, non-identifying correlation ref, and helpful guidance. |
| "You are in the high dropout risk group" on import error. | Exposes out-of-purpose inferred data. | Explain failed rule/event without exposing AI labels. |
| "Another learner ID exists but you lack permission." | May reveal existence of unauthorized records. | Controlled response per authorization context. |

### Safe Error JSON Example

~~~json
{
  "error_code": "INPUT_VALIDATION_FAILED",
  "message": "Some fields need to be reviewed.",
  "fields": [
    {
      "field": "course_due_date",
      "reason": "Use YYYY-MM-DD format."
    }
  ],
  "request_ref": "REQ-7AB4"
}
~~~

Avoid echoing raw `course_due_date` or emails unnecessarily. `request_ref` should be a tracking code that does not permit guessing identity. Support can use it to look up **data-minimized, access-controlled logs** without seeing full request bodies.

## 19. Input Validation Does Not Replace Injection and Abuse Defenses

SQL injection, XSS, or command injection cannot be prevented by stripping all special characters from user names or content.

**Other required control layers:**

- SQL: **parameterized queries** and least-privilege DB permissions.
- HTML/UI: **context-aware output encoding/escaping**, strict rules for rich text when supported; never trust user input as safe HTML.
- Files: validate type, content, size, and protective pipeline; never execute uploaded content.
- API: rate limits, auth, contextual CSRF controls, and object-level authorization.
- Parsers: size/depth/element-count limits, sensible timeouts.
- Logs: never write tokens, passwords, verification codes, ID docs, or sensitive info into error lines.
- Critical operations: idempotency and transactions so retries do not miswrite multiple times.

A validator accepting only alphanumeric characters for learner names is **unfit for purpose**; security belongs properly at output encoding and system layers, avoiding exclusion of users with valid data.

## 20. File Upload, CSV, and Bulk Import Validation

Systems often receive data outside direct forms—such as B2B learner CSVs or support documents. Here **format, identity, and recipient-scope** errors frequently compound.

### Upload Risks

| Factor | What to Check | Why It Matters |
| --- | --- | --- |
| **Size, file count, depth, compression ratio** | Limits against oversized files, zip bombs, parser overload. | Prevents outages, corrupt data, and abuse. |
| **Actual format & content** | Never trust client-declared MIME/extension alone. | Blocks spoofed files or dangerous payloads. |
| **Personal documents inside** | Contains sensitive data, third parties, image/file metadata? | Keep out of wide channels or logs. |
| **Filename** | Never trust paths, special chars, duplicate names. | Prevents path traversal, overwrites, metadata leaks. |
| **Access control** | Who can upload, view, download, delete? | Support files can contain multi-person personal data. |
| **Malware & content checks** | Controlled pipeline prior to publishing/processing per risk. | Never execute untrusted content. |
| **Retention** | How long are originals and extracts kept? | Do not retain import files indefinitely after purpose ends. |

### CSV Special Attention Points

- **Encoding:** UTF-8, with/without BOM, Vietnamese diacritics, combining characters.
- **Delimiter:** comma/semicolon/tab; specify or detect cleanly.
- **Header:** column names, schema version, unknown or missing columns; never map blindly by column index.
- **Date values:** never guess `03/04/2026`.
- **Phone numbers/IDs:** parse as **strings** to preserve leading zeros and prevent scientific notation or spreadsheet reformatting.
- **Duplicate rows and whitespace:** define dedup policy; never auto-merge by name.
- **CSV formula injection:** values starting with `=`, `+`, `-`, `@`; neutralize on spreadsheet export so data is not evaluated as formulas.
- **Error rows:** report by row number/record code, minimizing echoing personal data.

**Example:** a student file lists `001234` as employee ID; a spreadsheet tool turns it into `1234`. That ID might point to someone else or fail lookup. Data teams must define types and formats **prior to import**, never "fix by guessing the closest name."

## 21. Partial Import Failures: Quarantine and Safe Handling

Importing 10,000 rows should not force only "all succeed" or "all fail" if controlled error handling is needed. Yet **partial success** must not silently create corrupted data.

### Controlled Workflow

1. Receive file into an **appropriately access-restricted quarantine**, verify source and purpose.
2. Check encoding, headers, schema version, size, and malicious content.
3. Validate each row for structure/type/semantics and key relationships.
4. Reconcile **authorized tenant/program/sender** before creating records.
5. Report valid/error counts, error codes, and row numbers without leaking unneeded sensitive values.
6. Choose **all-or-nothing** or **partial import** per defined business consistency rules.
7. For failed rows, store **minimal error reasons** and handling deadlines; never retain copies indefinitely.
8. Support fixing and re-importing via **idempotency/correlation** without duplicating profiles.
9. Record outcome evidence and dispose of source/temp files on schedule.
10. Reconcile downstream and inform learners appropriately if affected.

**Never auto-assign a learner to the "closest matching" account** when names collide or emails have typos. When confidence is insufficient, enter a pending-review state and protect against accidental disclosure.

## 22. Event, SDK, and Webhook Format and Quality Checks

Data from event buses or third parties is often assumed "machine-generated so definitely accurate." That assumption is false.

### Progress Event Example

~~~json
{
  "event_id": "EVT-9AC2",
  "schema_version": 2,
  "event_type": "LESSON_COMPLETED",
  "subject_ref": "SERVER_SIDE_LEARNER_REF",
  "course_ref": "COURSE-PRIVACY-01",
  "lesson_ref": "LESSON-04",
  "occurred_at": "2026-11-30T04:15:00Z",
  "source": "trusted_learning_service"
}
~~~

This is illustrative. Fields like `subject_ref` or `event_id` can be personal data where linkable; never assume anonymous.

### Checkpoints

- **Schema version** and compatibility when producers/consumers evolve.
- **Source authenticity/signatures** for webhooks where appropriate; never accept a self-declared `source` string as authentication.
- **Source timestamp and receipt time**, handling late or out-of-order events.
- **Idempotency** for duplicate events, preventing double completions or duplicate emails.
- **Subject–course–tenant relationship** verified at an authoritative system.
- **Out-of-purpose data** does not automatically spread to every new consumer.
- **Distinguish raw state from inference**; never record model predictions as user-confirmed events.
- **Dead-letter queues** have access controls, retention, and minimal data; never become an unbounded PII payload dump.

## 23. Sensitive Personal Data in Free-Text Fields

Fields like `support_message`, `feedback`, or attachments can contain unrequested info: health, family situation, third-party data, passwords, financial details.

### Handling Principles

- **Explain at point of collection** what info support needs; ask users not to send ID docs or unnecessary sensitive details.
- **Limit length, file types, and access**, yet never rely on "sensitive-word filtering" as a sufficient protection.
- Implement **secret/PII detection and redaction** where appropriate, checking false positives/negatives and keeping raw text out of broad analytics.
- **Never use support tickets as AI training or marketing data by default** simply because text is available.
- Support staff hold least-privilege access; when escalating to Security/Privacy, share only genuinely needed info.
- Retention for support materials must cover **attachments, copies, logs, and vendors**.
- If third-party info appears, consider protection duties before transferring or answering rights requests. **Whether input is well-formed is not the main question when a user accidentally sends a card number or auth code in chat.** Design collection reduction, incident handling, non-duplication, and deletion under applicable conditions.

## 24. Well-Formed Yet Inaccurate Data: Business Quality Controls

Data can pass schema and authorization yet still be factually wrong—e.g., `COMPLETED` recorded from an unreconciled delayed event, or outdated third-party profile data.

### Common Quality Dimensions

| Dimension | Meaning | Illustrative Check |
| --- | --- | --- |
| **Validity** | Correct type, format, and syntax rules. | Timestamp has offset, valid enum. |
| **Completeness** | Sufficient fields **for the purpose**, not all collectible fields. | Has needed course, lesson, and state codes. |
| **Accuracy** | Matches true state/event at trusted source. | Submission status matches grading system result. |
| **Consistency** | No contradiction across systems or fields. | Course and lesson belong to same program. |
| **Timeliness/Freshness** | Fresh enough for decisions. | Report notes when status was updated. |
| **Uniqueness** | No unwanted duplicates per valid rules. | Event retries do not create two completions. |
| **Lineage/Provenance** | Known source, transforms, version, and Owner. | AI score carries model version and feature source. |
| **Appropriateness** | Collected and used within needed scope and conditions. | No GPS in progress payload. |

**Do not confuse accuracy with "the model predicts 100% accurately."** Inferred data carries uncertainty and must not be presented as fact about motivation, ability, or behavior.

## 25. Data Quality and the Right to Rectification

Users can suffer harm when inaccurate data affects **learning certificates, training opportunities, or employer evaluations**. Thus input quality connects directly to data subject rights under applicable law.

### Example: Misattributed Progress

1. Submission event matches schema yet `subject_ref` points to another account.
2. System records Person A incomplete, Person B completed.
3. Enterprise report reflects false results.
4. Person A requests correction, yet Support can only edit UI, not the BI warehouse.
5. Discrepancy spreads into inferred scores and study reminders.

### Required Controls

- Ensure **subject association** comes from trusted sources and record-level relationships.
- Attach **source, timestamp, and version** to locate data needing correction.
- Never overwrite silently; emit proper correction/reconciliation events.
- Locate **copies and derived outputs** needing updates; restrict use of stale outcomes.
- Design a **privacy request intake channel**, proportionate verification, and truthful status responses.
- Assess statutory exceptions or retention mandates; do not assume all data can be freely deleted/changed.

**Important:** rectifying data does not mean falsifying history. Where keeping source evidence is justified, separate **restricted historical records** from **active state used for decisions** per appropriate rules.

## 26. Privacy-Safe Logging and Error Handling

Validation errors often occur in **high-volume logging** systems. When bad payloads arrive, engineers may want to log them verbatim to debug; this creates an out-of-purpose collection point and uncontrolled copies.

### What Is Enough to Log?

| Information | Consider Logging | Restrict |
| --- | --- | --- |
| Non-guessable request ID | Helps correlate errors under authorization. | Do not embed email/national ID. |
| Error code & field name | Useful to analyze bugs. | Do not echo raw value. |
| Schema version & source service | Detects deployment errors. | Do not log auth tokens. |
| Error category (format/type/range) | Enough to aggregate quality metrics. | Do not log full request body. |
| Timestamp/latency | Needed for operations. | Limit unneeded behavioral profiling capability. |
| Controlled stack trace | Useful in internal channels. | Keep emails/IDs/secrets out of broadly distributed traces. |

### Dead-Letter Queue Considerations

A rejected event may sit in a **DLQ** with its full payload long after source data expired. Design **read access, encryption, payload limits, processing deadlines, and deletion/remediation workflows** for DLQs as potential personal data stores—never treat them as "non-production so privacy doesn't apply."

## 27. Server-Side Validation Pseudocode Template

Pseudocode illustrating check ordering—**not production code** and not a substitute for legal analysis.

~~~text
function updateResumePosition(request, authContext):
    if not isAuthenticated(authContext):
        return safeError("AUTH_REQUIRED")

    if exceedsSizeOrRateLimit(request):
        return safeError("REQUEST_LIMIT")

    parsed = parseStrictly(request.body)
    if parsed.error:
        return safeError("INVALID_PAYLOAD")

    input = validateSchema(
        parsed.value,
        allowedFields=["course_ref", "lesson_ref", "progress_state"],
        maxDepth=2,
        rejectUnknownFields=true
    )
    if input.error:
        return safeFieldErrors(input.errorCodes)

    subject = trustedSubjectFromSession(authContext)
    scope = trustedProgramAndTenantScope(authContext)

    if not isAuthorizedForCourse(subject, scope, input.course_ref):
        return safeError("RESOURCE_UNAVAILABLE")

    if not lessonBelongsToCourse(input.lesson_ref, input.course_ref):
        return safeError("INVALID_RELATIONSHIP")

    if not processingPurposeApproved("RESUME_LEARNING"):
        return safeError("PROCESSING_NOT_AVAILABLE")

    result = persistIdempotently(
        subjectRef=subject,
        courseRef=input.course_ref,
        lessonRef=input.lesson_ref,
        state=input.progress_state,
        retentionPolicy=approvedRetentionPolicy("RESUME_LEARNING")
    )
    emitMinimumNecessaryEvent(result)
    auditWithoutRawPayload(result.correlationRef, "RESUME_UPDATED")
    return safeSuccess(result.publicFields)
~~~

### Three Things to Remember

1. **Learner/tenant permissions come from server-side session and policy**, never from client-sent strings.
2. **Strict schemas and allowlists** stop excess fields; logic must verify true course–lesson relationships.
3. **Never log raw payloads or echo data** when rejecting requests. Still evaluate purpose/basis, retention, downstream events, and individual rights for the real activity.

## 28. Test Matrix: Format, Semantics, Authorization, and Privacy

Testing only "email valid/invalid" is insufficient for systems handling personal data.

| Test ID | Input/Scenario | Verification Outcome |
| --- | --- | --- |
| **IN-01** | Email with `+` and non-`.com` domain. | Not rejected by arbitrary regex. |
| **IN-02** | Format-valid yet unverified email. | Not treated as proven inbox ownership. |
| **IN-03** | Vietnamese name with diacritics and valid spaces. | No lost diacritics, no false identity merge. |
| **IN-04** | Phone number with leading 0 and country code. | Preserved as string, value unaltered by numeric cast. |
| **IN-05** | Date `03/04/2026` in import file. | Not guessed; requires defined format or explicit mapping. |
| **IN-06** | Timestamp missing offset when contract requires it. | Rejected or guided to fix, never guess timezone from IP. |
| **IN-07** | `completion_percent=0`. | Not treated as missing/falsy. |
| **IN-08** | `completion_percent=NaN` or 150%. | Invalid value detected, not silently clamped. |
| **IN-09** | Body contains `admin_override` or out-of-allowlist `phone`. | Excess fields not saved or trusted; safe error returned. |
| **IN-10** | Client changes `tenant_id` to B. | Backend blocks out-of-scope access. |
| **IN-11** | Same email has both B2C and B2B courses. | Do not merge into enterprise report outside program scope. |
| **IN-12** | Duplicate event on retry. | No double writes/unwanted duplicate triggers. |
| **IN-13** | Late/out-of-order event. | Newer state not overwritten by stale bad data. |
| **IN-14** | CSV has unknown columns and ID `00123`. | Reports schema/unknown column; preserves ID as string if valid. |
| **IN-15** | CSV contains string starting with formula char. | Export/import handled safely for spreadsheet contexts. |
| **IN-16** | Upload file exceeds limits or spoofs MIME. | Kept out of public processing; safe error, minimal logs. |
| **IN-17** | Ticket contains token and sensitive data. | Not propagated to logs/analytics; restricted access and retention. |
| **IN-18** | Validator rejects non-existent account email. | Does not leak other account identities or info. |
| **IN-19** | Product adds GPS to progress payload. | Change review demands purpose; never auto-accepted just because format valid. |
| **IN-20** | Failed event lands in DLQ. | Has Owner, retention limit, access controls, and sensitive data handling. |
| **IN-21** | User corrects wrong progress. | Syncs source data and downstream systems within appropriate scope. |
| **IN-22** | Old API/new SDK uses different schema version. | Explicit compatibility or safe rejection, never drop privacy fields arbitrarily. |
| **IN-23** | Submitter requests deletion when form assumes logged-in account. | Safe alternative channel exists for users unable to log in. |
| **IN-24** | Input format-valid yet lacks basis/purpose. | Not admitted into unapproved processing. |

All tests should prioritize **synthetic/mock data**, never using real user profiles solely to test invalid formats. Test results require schema version and Owner.

## 29. Case Study: LearnHub Importing Enterprise Learners

**Hypothetical Context:** Enterprise A sends a CSV file to assign courses to 2,000 employees. The file contains `employee_id`, email, course, due date, country, and a "manager notes" column. Some rows lost leading zeros on IDs, some dates have ambiguous formats, manager notes contain health info, and some emails match existing B2C accounts.

### 29.1. From Business Requirement to Contract

The purpose is **assigning courses and sending deadline reminders**, not building comprehensive HR profiles. Determine:

- Which exact fields are mandatory to **assign the right person, course, and due date**.
- Is "manager notes" needed? If not, **do not import** and keep it out of logs.
- Which enterprise namespace does `employee_id` belong to and is it truly unique?
- How will emails be used for invitations, and when is account-link verification needed?
- Is the course deadline a date or timestamp, governed by **program timezone** or learner timezone?
- Is self-purchased B2C personal data **kept separate from** enterprise programs?
- How must Privacy/Legal assess organizational roles, scope, and processing conditions?

### 29.2. Error Classification Before Processing

| Row/Situation | Error Type | Impact | Handling |
| --- | --- | --- | --- |
| `employee_id=00123` became `123`. | Parse/format integrity. | Misattribution if fuzzy-matched. | Block/flag error, never auto-merge by name. |
| Due date `03/04/2026`. | Format ambiguity. | Wrong deadline reminders and reports. | Require published standard format. |
| Email contains `+`. | Overly strict validator risk. | Falsely rejects valid people. | Validate per standards and actual requirements. |
| Manager notes contain health info. | Out-of-purpose, potentially sensitive data. | Unneeded sharing/storage of private content. | Exclude extra column; handle source file per policy. |
| Same email already has B2C course. | Identity/tenant scope error. | Exposes personal history to enterprise. | Separate contexts, link program only per authz/conditions. |
| Duplicate rows on second upload. | Idempotency/duplicate. | Sends multiple invites or duplicates profiles. | Correlation and controlled deduplication rules. |
| Import file sits in shared folder. | Processing/security risk. | Unauthorized users download roster. | Restricted intake zone with permissions and retention. |

### 29.3. Recommended Workflow

~~~mermaid
flowchart TD
    A["B2B admin sends file via appropriate channel"] --> B["Verify admin permissions and tenant"]
    B --> C["Check file, encoding, headers, and schema version"]
    C --> D["Validate each row and program/course relations"]
    D --> E["Block out-of-purpose columns and invalid data"]
    E --> F{"Data reliable enough to bind identity?"}
    F -->|"Not yet"| G["Minimal quarantine + row-level error report"]
    F -->|"Yes"| H["Import within scope and transaction/idempotency"]
    H --> I["Send invites with minimal payload"]
    I --> J["Reconcile results, handle copies, and retention"]
    G --> K["Authorized person fixes and re-imports"]
    K --> C
~~~

### 29.4. Responsible Error Reporting

Instead of emailing back the entire file containing sensitive health notes, return:

> "23 rows need correction: 9 date format errors, 8 employee IDs outside program scope, 6 duplicate rows. Please download the **data-minimized** error report via the secure admin portal."

If specific rows must be identified for fixing, the error report must **show only minimal fields** and protect viewer permissions. Never send other learners' data to someone who entered the wrong tenant.

### 29.5. Evaluating Outcomes

Do not ask only "Were 2,000 rows imported?". Verify **no lost leading zeros, no mis-merged people, no excess columns accepted, no log leaks, no B2C/B2B mixing, no wrong invites sent**, plus evidence that error files/copies will be disposed of when the purpose ends.

## 30. Quality Metrics and Privacy-Safe Observability

Measure to find bugs needing fixes—never turn validation telemetry into a new behavioral data store.

| Metric | Meaning | Note |
| --- | --- | --- |
| **Schema-invalid request rate** | Client/SDK using wrong version or contract. | Count error codes, do not log raw payloads. |
| **Excess field rate** | Unapproved changes or SDK over-collecting. | Classify by purpose, Owner, and impact. |
| **Date parse failure rate** | User/partner format or timezone mismatch. | Never guess dates just to lower failure rate. |
| **Identity/tenant mismatch rate** | Misattribution or privilege-escalation risk. | Prioritize investigation by privacy risk; never auto-merge. |
| **Duplicate/late event count** | Pipeline lacks idempotency/ordering. | Assess impact on user state and reports. |
| **DLQ size & age** | Unprocessed error data held too long. | Must have retention and access controls. |
| **Inaccurate data fix success rate** | Quality of correction and sync workflow. | "UI updated" alone does not prove downstream is accurate. |
| **API–contract drift** | Actual fields differ from approved schema. | May require release block when new fields appear. |
| **Data-leaking error responses** | Error messages/stack traces expose PII or secrets. | Even rare leaks can be severe. |
| **Validation errors by device/language group** | Validator excludes valid user groups. | Never infer sensitive attributes solely from error stats. |

**Never game metrics by disabling validation** or forcing unusual inputs into defaults. Reduce errors through **UX design, data contracts, input usability, and guidance**.

## 31. When to Escalate Risk Assessment or PIA/DPIA?

Signals that may require deep review per process and applicable law:

- Adding **sensitive data or specially protected data categories**.
- Switching source from **user-declared** to **partner/observed/inferred data**.
- Linking **B2C, B2B, HR, accounts, and other sources** into new profiles.
- Verifying identity via **ID photos, biometrics, or more intrusive methods**.
- Using input errors or inferred data to **make decisions affecting individual opportunities**.
- Large-scale behavioral tracking or prolonged raw event storage.
- Adding new recipients, SDKs, vendors, or **data transfers** under new conditions.
- Building reconciliation/matching workflows where errors risk **exposing others' data**.
- Altering deletion/correction flows or retention periods to handle quality bugs.

**PIA** assesses privacy impacts; **DPIA** carries specific conditions and duties in certain legal frameworks. Never decide whether a DPIA is needed based on lines of code or an internal scoring spreadsheet. Product provides context, Privacy/Legal evaluates conditions, and controls must be tested in practice.

## 32. RACI: Who Is Accountable for Input Quality?

The following RACI illustrates operational roles; actual organizational legal liability and authorities must be defined separately.

| Task | Product | Engineering | Data/Analytics | Privacy/Legal | Security/Ops |
| --- | --- | --- | --- | --- | --- |
| Define purpose, required fields, and exclusions. | **A/R** on requirements | C | C | C on conditions | C |
| Design schemas, validation, API responses, and authz. | C | **A/R** | C | C | C |
| Assess basis, transparency, rights, and PIA/DPIA need. | C | C | C | **A/R** within authority | C |
| Define reliability, data provenance, and pipeline quality. | C | R | **A/R** in data domain | C | C |
| Handle uploads, logs, abuse, and system errors. | C | **R** | C | C | **A/R** by function |
| Correction, DSAR, and cross-system reconciliation workflows. | C/R on UX | R per system | R per data | C and rights evaluation | R coordination if assigned |
| Testing and release gate. | **A** within product authority | **R** technical | R quality | C on mandatory conditions | C/R |
| Review when adding fields, sources, recipients, or models. | **R** initiate | R on impact | R on lineage | **R** legal review | C |

**Never leave a data field without an Owner**: when an identity mismatch happens, who is responsible for tracing the true source, fixing downstream, and communicating individual impact? Process does not finish merely because "a bug was filed."

## 33. Common Anti-Patterns

1. **"Regex passed, so the data is right."** Format does not prove provenance, truth, or processing conditions.
2. **"Frontend validated, so backend doesn't need to."** APIs, SDKs, and imports bypass the UI.
3. **"More fields make identity checks easier."** Leads to over-collection and new risks.
4. **"Same email means same person across all tenants."** Risks mis-merging B2C/B2B data.
5. **"Phone number is a numeric type."** Loses leading zeros and `+` signs.
6. **"Dates can be guessed from server locale."** Swaps day/month or shifts timezones.
7. **"Names contain only A–Z."** Excludes Vietnamese names and international users.
8. **"Missing value equals 0."** Corrupts learning status and reports.
9. **"Model data is exact truth."** Inferences always carry scope and uncertainty.
10. **"Adding a new JSON field doesn't affect privacy."** Can introduce new purposes/flows/retention.
11. **"Log raw requests on validation failure for easy debugging."** Invalid data still requires protection.
12. **"DLQ holds broken data, so no retention needed."** Still holds personal data and copies.
13. **"File compression/extension checks stop upload attacks."** Requires parser/content limits and controls.
14. **"If CSV parses, data is right."** Can drop IDs, misalign columns, have ambiguous dates and formulas.
15. **"On import error, assign to closest matching person."** Can expose and corrupt records.
16. **"Tenant ID in body proves permission."** Must enforce backend authorization.
17. **"Hiding info in UI removes the data."** APIs/logs/events may still carry excess fields.
18. **"Return raw values on every error so user can fix."** Can leak others' data and widen attack surface.
19. **"Missing consent state = true."** Corrupts choice rights.
20. **"Stricter validation is always better."** Overly strict, miscontextualized rules exclude valid users or force extra disclosures.
21. **"Expired data disappears everywhere automatically."** Must reconcile source, cache, BI, vendors, and backups.
22. **"Data quality is solely Data team's KPI."** Product, Support, Privacy, and Engineering all share accountability for individual impacts.

## 34. Exercises with Solutions

### Exercise 1 — Valid Email Rejected

**Scenario:** Validator rejects any email containing `+` or non-`.com` domains.

**Hint:** Overly narrow syntax check. Review standards/libraries and supported address scope, distinguish syntax from deliverability and ownership verification; never force users to create another email just for regex convenience.

### Exercise 2 — Collecting Phone Numbers to Reduce Duplicate Profiles

**Scenario:** Product requires phone numbers on the resume-lesson feature to "identify accounts reliably."

**Hint:** Rely first on authenticated sessions/subject IDs and proper security controls. Assess whether phone number is genuinely needed; avoid default extra collection when lower-data means prevent mix-ups.

### Exercise 3 — Valid Data, Wrong Tenant

**Scenario:** Request supplies valid `learner_ref` and `course_ref` yet writes to Enterprise B because body states `tenant_id=B`.

**Hint:** Valid schema is insufficient. Check server-side permissions, learner–program–tenant relationship, and distrust client claims; never write data to another tenant.

### Exercise 4 — Import Date Causes Wrong Reports

**Scenario:** `03/04/2026` is read as March 4 instead of April 3; learners are flagged overdue.

**Hint:** Define a single date format in the data contract, support previews and clear errors, never guess. For already propagated errors, evaluate correcting status and downstream reports within appropriate scope.

### Exercise 5 — API Returns Excess Data

**Scenario:** UI displays only the last lesson, yet the API returns email, detailed grades, and support tickets.

**Hint:** Data minimization must be enforced in responses, not just UI. Design DTO allowlists, authorization, snapshot tests, and inspect related logs/caches.

### Exercise 6 — Validation Error Contains PII

**Scenario:** Logs write "Invalid: email X, ID number Y, support detail Z," sent to a shared APM.

**Hint:** Minimize logs to error codes, field names, and correlation IDs; restrict access and retention, secure error data. Evaluate data already sent to APM and remediate per procedure—do not just patch the new code line.

### Exercise 7 — Late-Arriving Event

**Scenario:** An "incomplete" event arrives after a "completed" event, overwriting status and triggering false reminders.

**Hint:** Use versioning, source ordering, trusted timestamps, and reconciliation rules; avoid blind overwrites. Assess learner and report-recipient impacts, providing correction paths when needed.

### Exercise 8 — B2B File Has Sensitive Notes

**Scenario:** Enterprise A uploads an assignment CSV containing an employee health-info column, though LearnHub only needs ID, email, and course.

**Hint:** Design contracts excluding extra columns, receive files securely, avoid logging sensitive info, emit safe errors, and handle/delete the source file per applicable conditions. Never collect extra just because a file was sent.

### Exercise 9 — Unverified AI Score

**Scenario:** A learner is flagged high dropout risk due to a faulty event; enterprise admins use the label to evaluate staff.

**Hint:** Distinguish inferred data from truth, assess purpose and recipients, input quality, individual consequences, correction mechanisms, and PIA/DPIA where appropriate. Do not merely clamp the number to 0–1.

### Exercise 10 — Consent State Mis-Defaulted

**Scenario:** Missing `consent_state` field is converted by the server to `GRANTED` to keep features working.

**Hint:** Never turn missing data into consent. Identify which activities genuinely rely on consent, meanings of unasked/declined/withdrawn states, check legal conditions, and block dependent flows when unmet.

## 35. Implementation Checklist

- [ ] Specific **purpose** and legal basis/conditions reviewed for each data group?
- [ ] Unnecessary fields removed **before** building validation, including extra SDK/telemetry fields?
- [ ] Input contract records **name, type, nullability, format, length, enum, unit, semantic rules, and source**?
- [ ] Meanings of **missing, null, empty, whitespace, zero, false** explicitly defined per field?
- [ ] **Unicode, Vietnamese names, emails, phone numbers, dates/timestamps/timezones** tested with diverse valid cases?
- [ ] Client guides users while **server validates independently**?
- [ ] **Field allowlists**, size/depth limits, mass-assignment defenses, and out-of-schema protections in place?
- [ ] **Subject/tenant/program/record ownership** derived from trusted sources and verified on backend?
- [ ] **B2B/B2C data** never auto-merged by email or name?
- [ ] Input values enforce valid **semantic relationships** across fields/systems?
- [ ] Rules for **source of truth, freshness, idempotency, event ordering** defined?
- [ ] CSV/uploads check **encoding, headers, extra columns, leading-zero IDs, dates, formulas, malware, and metadata**?
- [ ] Failed import files have **quarantine, permissions, retention, Owner**, and safe error reporting without leaking others' data?
- [ ] Validation errors and logs **never echo PII/secrets/raw payloads** beyond need?
- [ ] Controls for **account enumeration, injection, rate limits, parser abuse, and file uploads** proportionate?
- [ ] Downstream SDKs/events/APIs have **schema versions, allowed consumers, purposes**, and change controls?
- [ ] **Inferred/AI data** distinguished from facts, documenting uncertainty, source, and recipients?
- [ ] Data quality connected to **access, rectification, erasure, and downstream discrepancy remediation** per applicable law?
- [ ] **Retention** covers raw input, staging, DLQ, logs, BI, cache, exports, and vendors?
- [ ] Test suites use synthetic data with **negative tests, boundary tests, authorization, and privacy regressions**?
- [ ] Metrics track **format errors, contract drift, tenant mismatches, sync-fix failures** without over-collecting to measure?
- [ ] Adding fields, sources, models, recipients, or purposes triggers **Privacy/Security/Data Owner review**?
- [ ] For high-impact activities, **privacy risk assessment/PIA/DPIA** need evaluated under applicable conditions?
- [ ] Releases carry **Owner and evidence** for critical controls, not just "regex unit tests pass"?

## 36. Key Takeaways

**Input format and quality validation** is more than passing a regex or parsing JSON. Sound validation ensures **data is necessary for the purpose, clear in structure and semantics, trusted in source/identity, accessible only to authorized parties, free from leaky copies or errors**, and correctable when errors propagate across systems.

Follow the chain: **Purpose → minimal fields → data contract → structural/semantic checks → source and authorization verification → safe error handling → downstream protection → retention and individual rights → monitoring and rectification**.

**Final message:** Validation is part of **Privacy by Design** only when it helps the system **collect the right data, bind it to the right person, use it for the right purpose, avoid out-of-scope sharing, and enable verifiable rectification/erasure**—not merely because the form stopped throwing errors.
