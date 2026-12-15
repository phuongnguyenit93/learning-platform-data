# Identifying Data Processed

## 1. Why Must Data Be Identified Before Writing Security Requirements?

The requirement “protect user data” does not tell you which data enters the system, what it is used for, where it appears, or which parties may receive it. Looking solely at database tables can cause a team to miss tokens in memory, submissions in the file store, error details in logs, or gradebooks exported externally.

**Identifying data processed** means clarifying the data categories that the system ingests, generates, reads, transforms, stores, transmits, shares, and disposes of within a defined business scope. The output is a sufficiently clear description of data and processing flows to decide what must be protected, where, and by what verification.

In security requirements design, this work helps answer:

- Which data does the system genuinely need to perform its functions?
- Who or which component supplies the data, with what level of trust?
- Which object, class, organization, or tenant does the data belong to?
- At which points can data be exposed, altered incorrectly, or lost?
- Are there any copies, derived data, or outputs not yet accounted for?
- How far must requirements for authentication, authorization, data protection, logging, and recovery apply?

This lesson uses a learning platform serving multiple schools as an example. Students submit assignments, instructors enter grades, and authorized users export class reports. Each school is a **tenant**—a data and administrative-permission scope that must be separated according to business rules. Specific policies in the example are learning assumptions, not a description of an operating product.

## 2. “Data Processed” Is Broader Than “Data Stored”

### 2.1. Identifying Data Through Processing Actions

A value received and used for a few seconds still falls within processing scope even if not persisted long-term. For instance, passwords entered at login, tokens sent with requests, and file contents read to validate formats all need examination.

| Action | Example | Security Questions |
| --- | --- | --- |
| Ingestion | Receiving profile info, submissions, or synced data | Is every field truly necessary; can sources spoof or send abnormal content? |
| Reading and use | Reading grades for display or computing results | Who may read, within what scope, and for what purpose? |
| Generation | Creating session IDs, export job IDs, or audit records | Can newly created data grant access or disclose relationships? |
| Transformation and derivation | Computing averages, pass status, or class statistics | Is the derived result sensitive; how must its accuracy be protected? |
| Storage and copying | Writing to databases, caches, backups | Which copies exist, who has read or write permission? |
| Transmission and sharing | Returning API responses, sending notifications, creating exports | Which recipients are permitted to receive which fields? |
| Deletion or invalidation | Deleting temp files, invalidating tokens, purging expired copies | What is the impact on primary data, copies, and recovery capability? |

Not storing plaintext passwords in the database does not mean passwords no longer need protection. They can still enter logs, error messages, or diagnostic traces if processing flows are uncontrolled.

### 2.2. Content Data, Metadata, and Derived Data

**Content data** is what users or business directly care about, such as submissions and grades. **Metadata** describes content or events, such as filenames, submission timestamps, creators, school IDs, and access URLs. **Derived data** is created by processing other data, such as letter grades or completion statistics.

All three may require protection. Filenames can contain learner names; paths can reveal class IDs; access timestamps can reveal usage behavior. Aggregated statistics are also not guaranteed to avoid disclosing personal information if groups are too small or can be combined with other data.

Therefore, do not label something “just metadata” or “already aggregated” and allow public exposure by default. Examine content, linkability, and actual usage context.

### 2.3. Public Data Still Has Attributes Needing Protection

Not all data needs confidentiality. Publicly published course descriptions may be read by many people. However, unauthorized modification of descriptions or attaching forged download addresses can still cause harm.

Three attributes requiring evaluation are:

- **Confidentiality:** who may know the data and at what level of detail.
- **Integrity:** who may create, modify, or delete it, and under what rules.
- **Availability:** when data must be usable and to what extent it can be recovered.

Priority must tie to business consequences. A generic label “sensitive” should not replace full analysis.

## 3. Choosing the Right Level of Detail for the Inventory

### 3.1. Moving from Data Groups to Security-Significant Fields

You can start with groups like profiles, submissions, gradebooks, login sessions, and audit records. Then decompose down to fields that change permissions, disclosure levels, integrity, or retention rules.

For example, a “student profile” might include display name, email, student ID, school ID, and account status. Email may serve as a notification destination; school ID governs data scope; account status affects access allowance. Merging all of them under a single “profile” label makes it easy to miss those obligations.

Conversely, there is no need for a separate inventory row for every column sharing the same source, purpose, access permissions, and lifecycle. A good level of detail enables writing consistent requirements and testing meaningful differences.

### 3.2. Distinguishing Data Types from Real Records

An inventory usually describes **data types and relationships**, without gathering real user data into analysis documents. For example, dummy student IDs and a test address can illustrate a response structure.

```json
{
  "schoolId": "school-demo-a",
  "studentId": "student-demo-01",
  "displayName": "Demo student",
  "email": "student@example.test",
  "classId": "class-demo-01",
  "score": 8.0,
  "published": false
}
```

The values above are illustrative data only. What matters in analysis is each field's role: `schoolId` bounds the tenant, `studentId` links the profile, `score` is an academic result, and `published` affects publication eligibility. Values sent by a caller do not automatically prove the caller's tenant or permissions.

### 3.3. Field Names Do Not Determine Protection Methods

A field named `id` might be just an identifier, or it might allow looking up and linking profiles. A string in a `url` field might be a public path or a temporary bearer path someone can use to download private data.

Identify meaning and usage rather than only searching keywords like `password` or `secret`. Data carrying access capability, even under an ordinary name, may still require protection like secret information.

## 4. Building a Data List for a Learning Flow

Consider three functions: submitting work, grading, and exporting class reports. An initial identification table might look like:

| ID | Data Group | Representative Fields or Components | Source and Purpose | Notable Attributes |
| --- | --- | --- | --- | --- |
| D-01 | Identity and authorization context | Principal ID, school, class membership, roles | Accepted identity source and server-side permission data; determines who may do what | Integrity is critical since wrong changes can grant unintended access. |
| D-02 | Contact profile | Display name, email, student ID | Authorized users or integrations; display and contact | Confidentiality per usage scope; integrity to avoid sending to wrong person. |
| D-03 | Submissions and metadata | File content, filename, submitter, class, timestamp | Student submits work; instructor reads and evaluates | Read permissions, unauthorized edit prevention, intake availability before deadline. |
| D-04 | Grades and feedback | Score value, comments, publication status, editor | Authorized instructor; store and publish results | Confidentiality before and after publication per rules; integrity and edit traceability. |
| D-05 | Export jobs and files | Requester, tenant, filters, status, report contents | Generated from validated export requests | Can aggregate large data volumes; needs read and download control. |
| D-06 | Session info and technical secrets | Tokens, service credentials, related keys | Authentication mechanisms and operational configs | Can grant access capability; must not arbitrarily enter logs or exports. |
| D-07 | Audit and diagnostic data | Principal, action, object, timestamp, outcome | Generated during processing; traceability and diagnostics | Integrity, read permissions, excluding unnecessary secrets or learning data. |
| D-08 | Copies and recovery data | Database backups, files, configs, and required dependencies | Backups for restoration | Confidentiality, backup integrity, and usable recoverability. |

This table is a starting point, not an exhaustive catalog for every learning platform. If adding forums, payments, or analytics integrations, identify those functions' data separately rather than assuming they fit inside the general profile group.

## 5. Describing a Data Item Sufficiently to Make Decisions

The data catalog should connect business value with processing locations and protection responsibilities. These fields can be used:

| Information | Question to Answer |
| --- | --- |
| ID, name, and description | What data is it, and what is the meaning of each important field? |
| Purpose | What does the function need the data for; are any fields unnecessary for that purpose? |
| Source and trustworthiness | Who supplies it; which parts are verified; which parts remain externally controlled? |
| Subject and scope | Who is the data about, which school/class does it belong to, and which resource does it link to? |
| Responsible parties | Who decides business need and who operates processing components? |
| Processing actions | Read, create, modify, compute, share, export, or delete? |
| Locations appearing | Which APIs, memory, databases, file stores, indexes, logs, queues, and copies? |
| Users and recipients | Which users, internal services, operators, or providers have access? |
| Protection level | Impact if exposed, corrupted, or lost; applicable permissions and conditions. |
| Lifecycle | Creation, update, expiration of usefulness, retention, deletion, and recovery milestones. |
| Derived data | Which outputs or copies are created from this data item? |
| Assumptions and open items | Which decisions still need confirmation by responsible owners? |

Example with a class report:

```text
ID: D-05
Name: Class gradebook export job and file

Purpose:
Provide a report to users authorized to export the requested class.

Source:
Export request from user; identity and permissions verified server-side;
content pulled from grade and profile data within authorized scope.

Data components:
- Job ID, requester, tenant, class, filters.
- Creation timestamp, processing status, result file identifier.
- File containing student ID, display name, and grade per report template.

Locations appearing:
Job record, processing queue, process memory,
export file store, and download responses.

Users:
Report generation process and principals authorized to download results.

Protection points:
Do not read cross-tenant; exclude email from report template if unnecessary;
do not log file contents or download tokens.

Related data:
D-01 for permission evaluation; D-02 and D-04 to build content;
D-07 to record trail with required fields.

Lifecycle decisions to lock:
Downloadable duration, temporary file lifetime,
copy policy, and handling when permissions are revoked.
```

Recording open items prevents assumptions from being silently baked into design. Before accepting related requirements, open values and behaviors must be confirmed by accountable parties. “Retain until no longer needed” is insufficient to schedule data cleanup or verify outcomes.

## 6. Tracking Data Flows and Data Lineage

### 6.1. Data Flows Show Where Protection Obligations Must Continue

A report file does not appear independently: it results from combining data and selecting scope. The following diagram illustrates the primary flow:

```mermaid
flowchart LR
    U[Export requester]
    API[Report export API]
    AUTH[D-01: Identity and permission context]
    PROFILE[(D-02: Profiles)]
    GRADE[(D-04: Grades)]
    Q[D-05: Queued job]
    JOB[Report generation process]
    FILE[(D-05: Export file)]
    AUDIT[(D-07: Field-limited audit)]
    U -->|Proposed class and filters| API
    AUTH -->|Basis for scope determination| API
    API -->|Job with requester and tenant| Q
    Q --> JOB
    AUTH -->|Permission check per execution policy| JOB
    PROFILE -->|Fields needed for report| JOB
    GRADE -->|Grades within authorized scope| JOB
    JOB --> FILE
    API -->|Intake event| AUDIT
    JOB -->|Processing and outcome events| AUDIT
    FILE -->|Download via permission-controlled mechanism| U
```

The diagram is conceptual, not depicting protocols, every response, or every copy. It highlights three points: user-proposed inputs must be checked; moving to a background process does not erase permission scope; report contents and audit data serve different purposes and thus need not hold the same field set.

### 6.2. Recording Inputs, Transformations, and Outputs

**Data lineage** shows which source a result came from and which transformations it passed through. You do not need to start with a complex tool; a clear traceability table already helps.

| Input | Processing Step | Output | Resulting Obligations |
| --- | --- | --- | --- |
| Component scores and calculation rules | Compute final grade | Final grade, pass status | Identify rule version and protect result accuracy. |
| Profiles and grades in class | Select fields, filter rows, generate file | Class report | Preserve permission scope; minimize data unnecessary for report template. |
| Request and operation outcome | Select traceability info | Audit record | Keep sufficient actor, action, object, timestamp; strip unnecessary secrets. |
| Primary data and related files | Copy per backup mechanism | Recovery copy | Control permissions on copies and dependencies needed to restore. |

If source data is modified, clarify which outputs must update, which remain a point-in-time snapshot, and how users tell the difference. This is both a business issue and an information integrity requirement.

### 6.3. A New Format Does Not Automatically Lower Protection Needs

Converting a gradebook to CSV, compressing it into an archive, or renaming columns does not remove sensitive content. Encrypting data protects specific properties under appropriate key management, yet whoever holds decryption capability still receives the original data.

Similarly, replacing student names with another ID does not guarantee data cannot be re-linked to people. If mapping tables, stable identifiers, or attributes sufficient to infer identity remain, linkability must continue to be assessed. Hashing an identifier also does not automatically turn an entire dataset into unidentifiable data.

An output's protection level must be decided by the output's content and usage. Reducing protection after a transformation requires justification and verification rather than relying solely on the data having been “processed.”

## 7. Tracking Lifecycle and Copies

### 7.1. Data in Three Processing States

- **In transit:** API requests, inter-service connections, file syncs, and outbound transmissions.
- **In use:** data in process memory, buffers, calculations, or report generation.
- **At rest:** databases, file stores, logs, persistent caches, backups, and indexes.

The same data can exist simultaneously across multiple states. Protecting transit does not replace backup read permissions; encrypting storage does not decide which user may download a file via the API.

### 7.2. Commonly Overlooked Locations

| Location | Examples of Appearing Data | What Must Be Clarified |
| --- | --- | --- |
| Cache | Grade or profile query results | Do cache keys and scope reflect tenant, permissions, and expiration? |
| Queues and dead-letter regions | Job parameters, sometimes full input payloads | Does it need full data; who can read it; how long retained and retried? |
| Logs, traces, and error reports | Parameters, headers, response bodies, execution context | Which fields are logged; which secrets and learning data must be stripped? |
| Temporary files and work dirs | Submissions under inspection or incomplete reports | Access permissions, lifetime limits, and cleanup after error or job cancellation. |
| Search indexes | Copies of names, contents, or metadata | Do search permissions align consistently with primary data read permissions? |
| Analytics stores | Event data, statistics, and transformed datasets | Purpose, granularity, recipients, and re-linkability. |
| Backups and recovery environments | Historical data and related configurations | Who accesses, where restored, and what happens to deleted or revoked-access data? |
| Recipient devices | Downloaded files | Responsibility boundary and usage rules after data leaves the system. |

Deleting a primary record does not prove every copy has vanished. Conversely, not every backup supports editing individual records like a live database. Lifecycle requirements must accurately reflect storage capabilities and procedures, including access limits, expiration schedules, and recovery handling.

One should also not promise that the system can reliably revoke every download a recipient saved on a private device if the design lacks that capability. Define actual control boundaries and decide whether to permit exports and at what granularity.

## 8. Assessing Protection Level and Usage Need

### 8.1. Separating Sensitivity from Source Trustworthiness

A submission may require high confidentiality while still being student-controlled input. An authentication result may come from an accepted issuer yet only be usable after protocol verification checks. “Sensitive” and “trusted” are not the same evaluation axis.

For each data group, ask two separate questions:

1. If an unauthorized party learns, alters, or destroys the data, what is the consequence?
2. When using the data to make decisions, which parts has the system verified and which still need checking?

For example, a school ID received in JSON may help a user pick a workspace context, yet does not prove they have permissions in that school. Permissions must rest on identity and relationships accepted by the system, not solely on an input value.

### 8.2. Using Classification Labels to Align Behavior

An organization might define labels such as public, internal, restricted, and access secrets. Names and tier counts have no single mold. What matters is tying each label to concrete usage rules.

| Illustrative Label | Example in Learning Context | Decisions Needing Concretization |
| --- | --- | --- |
| Public | Approved published course description | Who may edit, how changes are approved, and ability to restore accurate content. |
| Scoped internal | Operational job list containing no learning content | Which groups may read; whether sending to external tools is permitted. |
| Restricted | Profiles, submissions, grades, and class reports | Permissions by person, class, tenant; returned fields; retention and sharing. |
| Access secrets | Tokens and technical keys | Permitted storage locations, authorized principals, revocation, and log exclusion. |

One should not infer that everyone in the organization may read data labeled internal, or everyone with an instructor role may read restricted data. Labels support policies; authorization decisions still require specific scope.

### 8.3. Identifying Unnecessary Data

A useful question for each field is: “If we drop this field from the flow, does the function still achieve its purpose?”

In the report export example, if the template needs only student ID, name, and grade, email need not enter the file. To send a “report ready” notification, the messaging provider may need only recipient address, template ID, and notice text; it does not necessarily need grades or the full report.

Data minimization can apply at many points:

- Do not ask users for fields unnecessary for the function.
- Do not push entire profiles into a queue when the job only needs validated identifiers and scope.
- Select only needed fields when constructing responses or export files.
- Log only information needed for traceability and diagnostics, rather than copying raw requests into logs.
- Do not create long-lived copies merely for convenience during development.

Data minimization does not mean stripping away all context. Background jobs still need enough info to determine requester, tenant, purpose, and execution permissions per policy. Audit logs still need sufficient evidence for actions identified as requiring traceability.

## 9. Process for Identifying Data Processed

The following seven steps can be performed for each function or related function group.

1. **Lock scope and purpose.** State business actions, in-scope components, senders, and recipients. Separate actual needs from data merely guessed to be useful later.
2. **List inputs and sources.** Include request payloads, files, critical headers, identity context, synced data, and relevant configuration values.
3. **List data read, generated, and inferred.** Do not record only user-entered fields; add statuses, job IDs, computed results, audit records, and generated credentials.
4. **Trace locations appearing.** Follow from UI or API through processing, storage, caches, queues, logs, outputs, backups, and recovery. Mark unconfirmed locations clearly.
5. **Assess impact and minimum necessity.** Determine consequences of disclosure, corruption, or loss; remove fields and copies unneeded for the chosen purpose.
6. **Clarify permissions and lifecycle.** Who may perform which action, within which tenant or object; how long data persists and how it is handled when permissions or business change.
7. **Link to risks, requirements, and evidence.** Each key protection point needs expected behavior, enforcement location, and verification method.

In a project, the team can cross-check business descriptions against API contracts, forms, storage models, logging configs, and integration flows to spot gaps between intended design and actual processing. Business owners confirm purpose; developers clarify paths; operations clarifies copies and recovery; testers define how outputs are observed.

Do not treat the inventory as a static snapshot that never changes. Adding a response field, enabling trace logging, or sending reports to a new vendor can all change processed data scope even when the main UI barely changes.

## 10. Turning Inventory Results into Security Requirements

You can start with a template:

> During **[flow and conditions]**, the system shall **[protective behavior]** for **[data group or field]** at **[processing point]**; the outcome is verified by **[evidence]**.

To see the inventory's value, bind each requirement to the exact data and risk:

| Data and Risk | Illustrative Requirement | Verification Evidence |
| --- | --- | --- |
| D-01, D-04: Caller picks another tenant | **SR-DATA-01:** For every request to read or edit grades, the system shall check permissions on the target resource within the corresponding tenant; if unauthorized, deny, return no grade content, and leave grades unchanged. | Two tenants with separate data; try swapping tenant IDs and record IDs across in-scope read and edit paths. |
| D-02, D-04, D-05: Report contains unnecessary fields | **SR-EXPORT-01:** The class report template in the example shall contain only student ID, display name, and grade for authorized students; it shall not contain emails or credentials. | Create test data with emails and canary values; inspect structure and contents of generated export files. |
| D-03: Submission content executed as code | **SR-SUBMISSION-01:** When displaying submission filenames and notes, the system shall treat them as data per permitted display functionality and not execute them as code in viewers' browsers. | Use test inputs appropriate for the display context; observe output and browser behavior. |
| D-06, D-07: Secrets copied to logs | **SR-LOG-01:** Login and report generation flows shall strip passwords, raw access tokens, and bearer download paths from application logs before sending to log storage. | Inspect log output on success, error, and retry branches using test data containing canary markers. |
| D-05: Export file remains downloadable past allowed time | **SR-EXPIRY-01:** Under example assumptions, every download path issued by the platform for temporary report files shall expire no later than 24 hours after successful creation; after expiration, no content shall be served. | Test before and at the expiration boundary across in-scope download paths with controlled time handling. |
| D-04, D-08: Recovery corrupts data relationships | **SR-RESTORE-01:** Restored grade data shall preserve exact student, class, and tenant bindings of the selected recovery point before reopening business access. | Drill with known data; reconcile relationships and post-recovery access results. |
| D-07: Insufficient evidence of grade edits | **SR-AUDIT-01:** Each successful grade edit shall produce an audit record linking acting principal, tenant, object, action, timestamp, and outcome per specified audit protection mechanisms. | Edit grades via permitted paths and reconcile transactions with corresponding audit records. |

The 24-hour limit here is solely a business assumption for the example. Real systems must choose limits based on business needs and accepted risk. Download expiration also does not mean all copies are deleted; temporary file deletion and copy management requirements must be specified separately.

These requirements can be decomposed further to attach to specific components and acceptance criteria. A single test provides evidence within tested scope, not proof that the entire system protects every data type.

Example acceptance criteria for export files:

```gherkin
Feature: Data restriction in class reports

  Scenario: Export report using approved template
    Given the requester has permission to export reports for class A
    And class A has student profiles with ID, name, email, and grade
    When the system generates the report file for class A
    Then the file contains only student ID, display name, and grade per template
    And no email column or credentials are present
    And no data from classes or tenants outside authorized scope appears
```

This description is a behavioral test specification. Implementation requires specifying file format, test data, expected record sets, and reconciliation methods rather than merely checking that some file was created.

## 11. Misconceptions to Avoid

| Misconception | What Is Missed | How to Clarify |
| --- | --- | --- |
| “Data processed means database tables.” | Files, memory, queues, logs, exports, and external recipients. | Follow actions and lifecycle, not just primary storage schemas. |
| “Not persisted long-term so no protection needed.” | Secrets can leak immediately in transit, processing, or error logs. | Identify data at the moment it is ingested and used. |
| “Already stored in the system so it can be trusted.” | Data may originate from users or integrations not authorized to decide permissions. | Track provenance and validation conditions for each field. |
| “Encrypted or tokenized so no longer sensitive.” | Data can still be decrypted, linked, or exposed through usage. | Assess output content, recipients, and actual linkability. |
| “Only sending metadata externally.” | Metadata can contain identifiers, relationships, or data-download capabilities. | Inventory specific metadata contents and sending purposes. |
| “Deleting the primary record finishes the job.” | Caches, indexes, export files, and backups have different lifecycles. | Specify handling of copies and recovery conditions. |
| “Logging more makes things safer.” | Creates extra places storing secrets and learning data without necessarily adding audit value. | Specify events, logged fields, read permissions, and retention. |

## 12. Target Outputs to Achieve

A data-processed specification is ready for writing requirements when the team has clarified:

1. Functional scope and purpose of each data group.
2. Fields significant for identity, permissions, disclosure level, and integrity.
3. Sources, derived data, users, and recipients.
4. Locations where data exists, including copies and operational data.
5. Permissions, lifecycles, responsibilities, and decisions still needing confirmation.
6. Traceability links from data and risks to requirements, architecture, and verification evidence.

Identifying data processed turns “we need to protect data” into concrete obligations: **protect which fields, at which points, against which actions, for which principals, and until when**. When data can be traced from source to outputs and copies, the team has a solid basis for specifying security across the entire development lifecycle rather than merely adding controls at the primary database.
