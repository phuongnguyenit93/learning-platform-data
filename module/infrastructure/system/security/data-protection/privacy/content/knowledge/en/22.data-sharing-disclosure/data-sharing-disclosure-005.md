# One-Time Sharing vs. Recurring Sharing

An enterprise using a learning platform wants to receive course completion rate reports for its employees. Initially, the manager requests **a single CSV file** to wrap up a program. Later, operations proposes automatically sending **a new file on the first day of each month**. A few weeks later, the engineering team wants to sync all progress changes in real time via API, while an analytics vendor asks to retain long-term copies for "easier reconciliation."

Those four approaches are not equivalent. They may use the exact same data fields, yet **differ in disclosure frequency, timing, trigger conditions, ability to maintain control when permissions or purposes change, cumulative data volume, and risk of data spread**. An approval for the initial export does not automatically authorize a recurring pipeline or continuous sync.

**One-time sharing** and **recurring sharing** are two modes of transferring or granting access to data. Both must be assessed against **purpose, party roles, data scope, lawful basis and processing conditions, data subject rights, technical safeguards, post-receipt accountability, and retention/deletion lifecycles**. The critical difference is that recurring sharing creates an **ongoing processing commitment**: conditions valid today may no longer hold next month.

This lesson belongs to the **Data Sharing and Disclosure** chapter of module **SECURITY_DATA_PROTECTION_PRIVACY**, continuing the lifecycle privacy curriculum: purpose specification, data minimization, transparent notice, subject rights, *Privacy by Design*, sharing governance, retention, deletion, and privacy impact assessments.

> **Legal Notice:** There is no single universal rule across all countries stating that one-time sharing is always simple or that recurring sharing always requires re-obtaining consent. Lawful basis, notice duties, consent where applicable, party roles, cross-border data transfers, sensitive data categories, and individual rights must be assessed **against actual law, contracts, and context**. Examples in this lesson illustrate control design and do not certify that a specific activity is permitted for deployment.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **one-time sharing**, **recurring scheduled sharing**, **event-driven sharing**, **continuous sync**, and **standing access permissions**.
2. Explain why **transfer frequency** affects privacy risk even when the data schema stays unchanged.
3. Design sharing records specifying the disclosing party, recipient, roles, purpose, basis, data, data subjects, transmission channel, duration, rights, and retention/deletion.
4. Identify approval gates for a **single delivery**, a **recurring sharing program**, and **each execution run**.
5. Apply minimization via field allowlists, row filtering, export caps, aggregated data, and deltas.
6. Govern changes in data, recipients, purposes, contracts, user choices/rights, and deadlines within a recurring pipeline.
7. Design verifiable manifests, execution schedules, export policies, encryption, confirmation mechanisms, retries, revocation, and logs.
8. Coordinate rights of access, rectification, erasure, objection, or consent withdrawal where applicable across already-shared copies.
9. Build test suites, metrics, and re-evaluation workflows when a sharing program evolves.
10. Analyze a scenario where a learning platform sends reports to an enterprise and an analytics vendor.

## 2. What Are Data Sharing and Data Disclosure?

### 2.1. Sharing Is More Than Sending Files

In this lesson, **data sharing** refers to granting a defined recipient access to or processing of data within a defined scope. Forms may include:

- Sending a structured file or document.
- Granting download access from an admin portal.
- Returning data via API to another system.
- Pushing events or records via queues, webhooks, or message brokers.
- Letting recipient accounts query a table or dashboard.
- Syncing to an analytics warehouse, HR system, vendor, or partner.
- Feeding data into an AI tool or external processing service.

**Email or transmission over the Internet is not required for an activity to count as sharing.** Allowing an internal department to use data for a new purpose also requires assessing purpose limits and access rights. However, transferring data between legal entities or to third parties may trigger different obligations; do not treat all sharing as legally identical.

### 2.2. "Disclosure" and "Sharing" Can Differ by Context

In some legal frameworks or documents, *disclosure* emphasizes making data available to a recipient, whereas *sharing* may describe a broader exchange relationship. **Do not infer legal liability from terminology alone.** What matters is to whom data is actually made available, for what purpose, by what means, and under what authority.

### 2.3. Roles to Identify

- **Disclosing party or source owner:** system, department, or legal entity holding the data.
- **Party determining purposes/essential means:** depending on law, analogous to the *controller* role.
- **Party processing on instructions:** analogous to a *processor* under certain laws.
- **Independent or joint decision-maker:** may carry separate purposes and duties.
- **Onward recipient:** subcontractor, cloud provider, or downstream transferee.
- **Data subject:** learners, instructors, employees, parents, or third parties in records.

Roles must rest on **actual conduct and agreements**, not merely labels such as "partner", "vendor", or "customer."

## 3. Distinguishing One-Time Sharing from Recurring Sharing

| Characteristic | One-Time Sharing | Recurring Sharing |
| --- | --- | --- |
| **Frequency** | One clearly bounded transfer or access window. | Multiple operations on a schedule or repeated trigger. |
| **Starting point** | A specific need, event, or request. | An active rule/schedule or live integration relationship. |
| **Approval scope** | One dataset and recipient at a point in time. | A processing program with duration, periods, conditions, and per-run checks. |
| **Source volatility** | Can snapshot data at assessment time. | Data, subjects, rights, and contracts can change between runs. |
| **Cumulative risk** | A single transfer can still be hard to retract, yet occurrences are bounded. | Multiple exports, historical versions, derived data, long-term accumulation. |
| **Execution control** | Pre-transfer checks and post-delivery confirmation. | Checks at setup **and on every run**. |
| **Termination** | Delivered, receipt confirmed, source/export handled per rules. | Stop scheduler, tokens, permissions, queues/retries, and manage remaining copies. |
| **Monitoring** | Recipient, payload, delivery log, related incidents. | Per batch/event, drift, permission changes, errors, duplicates, overdue runs, vendors. |
| **Re-evaluation** | Upon a new run or reuse outside approved scope. | On schedule and on triggers when purpose, data, recipient, law, or risk changes. |

### 3.1. One Export Is Not Permission for Indefinite Use

That a recipient received a file does not mean they may **retain and use it for any purpose forever**. Post-receipt duties and limits depend on roles, lawful basis, contracts, and applicable rules.

### 3.2. A Recurring Schedule Does Not Validate Every Delivery

Even after approving a "first-of-the-month" schedule, a run may still need to halt if **the data source adds new fields, the recipient shifts purpose, the customer relationship ends, or relevant rights/choices change**.

### 3.3. Do Not Use "One-Off" Labels to Mask Recurring Activity

Three manual exports per month, each filed as a "one-off" ticket, may in practice be a **regular sharing stream**. Evaluate the operational pattern, purpose, frequency, and cumulative risk; transition it to recurring-program governance if appropriate.

## 4. Variants of Frequency and Mechanism

### 4.1. One-Off Export

An authorized person creates a file containing only needed records, delivers it to a defined recipient, and retains transfer evidence.

Example: exporting a list of learners awarded certificates for a single acceptance audit **if purpose, data, recipient, and conditions are met**.

### 4.2. Scheduled Batch

The system generates exports at fixed intervals: daily, weekly, monthly, quarterly. Recurring does not mean sending **all** data every run.

### 4.3. Event-Driven Sharing

The system emits an event when a learner completes a course, edits an email, or updates a rights decision. Although not clock-driven, this remains a **recurring flow** if triggered repeatedly.

### 4.4. Near-Real-Time or Continuous Sync

API polling, CDC (*change data capture*), webhooks, streaming, or replicated datasets push data out nearly continuously. These systems require verifying **scope, outbound data, event ordering, and policy changes inline**, not only when creating credentials.

### 4.5. Standing Access to Dashboards/APIs

If a recipient holds a token able to query an API anytime, do not classify it as "one-time" just because zero requests arrived on day one. This is **ongoing access capability** requiring expiration, action limits, rate limits, and monitoring.

### 4.6. Sharing Results vs. Sharing Source Data

Returning **completion rate** differs from sending **names, individual video views, and quiz answers**. When designing sharing channels, always ask whether **minimal task-serving results** can replace source data.

## 5. What Must Be Evaluated Before Any Sharing Mode

A well-formed sharing request answers:

1. **Who sends?** Legal entity, department, system, and authorized person.
2. **Who receives?** Legal entity, target system, user group, subprocessors, and independent purposes if any.
3. **Why share?** Purpose described concretely, aligned with an assessed processing activity.
4. **Under what conditions?** Lawful basis, contracts, notices, and choices/rights under applicable law.
5. **Which data?** Fields, categories, sources, sensitivity, re-identification risk, and third-party data.
6. **About whom?** Subject groups, employees, children, customers, and vulnerable groups.
7. **To what extent?** Can aggregates, fewer fields, row filters, or alternative reports suffice?
8. **How is it transferred?** File, API, SFTP, webhook, queue, dashboard access; environments and processing locations.
9. **For how long?** One-time, periods, program duration, review schedule, and end conditions.
10. **How long is it kept?** Retention periods/criteria at sender, exports, recipient, and copies.
11. **How are rights handled?** Access, rectification, erasure, objection/withdrawal where applicable; coordination with recipients.
12. **What evidence?** Decisions, sample payloads, test results, receipts, logs, and discrepancy handling.

**If the recipient's intended use is unknown, "encrypted in transit" is insufficient to permit sharing.**

## 6. Sharing Purposes Must Be Separate and Specific

### 6.1. Same Data, Two Different Purposes

A learner's email may be used for account provisioning; an enterprise export may serve program operations; marketing wants that email for promotions. The same field **does not equate to the same basis, permissions, usage limits, or authorized recipients**.

### 6.2. Initial Purpose Does Not Automatically Cover New Purposes

If the platform collects learning history to help learners track progress, sending it to HR to infer job performance may be a **new purpose**. Re-assess conditions, transparency, necessity, accuracy, rights, and risks. Do not merely rename the file `training_report.csv` and treat it as the original purpose.

### 6.3. Recording Purpose IDs and Data Fields

Example:

| Illustrative Purpose ID | Candidate Purpose | Data Potentially Considered | Special Attention Required |
| --- | --- | --- | --- |
| `course-completion-audit` | Verify course completion per program. | Approved learner ID, completion status, certificate milestone. | Who receives, how long, are names and individual grades needed? |
| `aggregate-learning-planning` | Plan training programs. | Group-level aggregates. | Small cohorts may allow identity deduction. |
| `account-notification-service` | Send essential notifications. | Needed contact address and notice type. | Does the vendor use data for its own purposes? |
| `optional-course-marketing` | Send new-course promotions where appropriate. | Contact address permitted for the purpose. | Permissions, conditions, and choices per activity. |
| `ai-learning-recommendation` | Recommend learning content. | Defined minimal dataset. | AI/vendor, prompts, inferred data, reuse, and rights. |

These are **candidate purposes requiring vetting**, not a pre-approved lawful list.

## 7. Lawful Basis, Notice, and Choice Do Not Substitute for Each Other

### 7.1. Sharing Requires Substantive Conditions

Assess appropriate bases for **both the transfer activity and the recipient's purpose** according to party roles. Not every sharing activity must rely on consent, and consent cannot legitimize an activity missing other conditions.

### 7.2. "The Learner Agreed to the Policy" Is Not a Blanket License

One generic checkbox does not resolve:

- Purpose scope.
- Recipients and onward use.
- Authority of the person choosing.
- Voluntariness and withdrawal capability where applicable.
- Data of children, employees, or third parties.
- Duration or scope of future sharing runs.

### 7.3. Notices Must Reflect Actual Flows

If data is sent monthly to another department or legal entity, verify **notice obligations and required detail** under applicable law. Do not merely update a policy hyperlink while overlooking active APIs, webhooks, or receiving partners.

### 7.4. Recipients Carry Independent Obligations

A recipient may process on instructions or for an independent purpose depending on law and agreements. If they determine an independent purpose, simply labeling them "processor" in a contract cannot mask that reality.

## 8. Data Minimization Before Sending

### 8.1. Start from the Business Output

The question is **"What does the recipient need to know to perform the task?"**, not "Which database columns are convenient to export?"

Course completion report example:

| Field | Proposed Scenario | Minimization Question |
| --- | --- | --- |
| Program learner ID | Reconcile authorized roster. | Can a project-scoped ID replace the global account ID? |
| Completion status | Program outcome. | Are per-video watch times needed? |
| Certification date | Confirm completion milestone. | Send only when genuinely needed? |
| Work email | Contact/reconcile if needed. | Can existing codes reconcile instead of email? |
| Phone number | Usually unneeded for completion reports. | Why must it be included? |
| Birth date / gender | Likely unrelated to objective. | Strip from schema without specific justification. |
| Submission content | May contain sensitive/third-party info. | Is viewing truly necessary? |
| Minute-by-minute watch time | Granular behavioral data. | Risk of employee surveillance misuse? |

### 8.2. Filter Rows, Columns, and Timeframes

An export approved for **Tenant A, Course X, October** must not return Tenant B, other courses, or out-of-window records.

Configure:

- `tenant_scope` or permitted organization set.
- `course_scope` and in-program subjects.
- `allowed_fields`.
- `reporting_window`.
- `purpose_id` and `recipient_id`.
- `max_records` or proportionate limits.
- Exclusion rules for ineligible records where defined.
- Aggregate/field-suppression policies where appropriate.

### 8.3. Aggregation Does Not Always Equal Anonymization

A 50% rate in a two-person cohort allows viewers to deduce who has not finished. Assess **linkage risks against external knowledge held by the recipient**, not just presence of a name column.

### 8.4. Deltas Instead of Full Snapshots

For recurring sharing, sending **only necessary changes** reduces volume and copies, yet requires checking:

- Does the recipient genuinely need full history?
- Do deltas expose edit history or other sensitive details?
- Are deletions or revocations transmitted and executed?
- Can state be rebuilt accurately if one cycle is missed?
- Does reconciliation create frequent out-of-scope full dumps?

**Deltas only mitigate select risks; they do not resolve purpose or obligations on their own.**

## 9. Assessing and Governing Recipients

### 9.1. Recipients Must Be Specifically Identified

"Partner" is too broad a label. Records must capture the **receiving legal entity or system**, owner, storage location, access type, relevant subprocessors, and usage purpose.

If a corporate group spans multiple legal entities, do not treat inter-company transfers as exempt internal flows without review.

### 9.2. Processing Roles and Contracts

Legal/privacy and vendor managers must examine under applicable law:

- Who determines purposes and means of processing?
- Who receives data solely on instructions?
- Does the recipient have independent purposes or onward-transfer permissions?
- What security, access control, and subject-rights assistance terms apply?
- What retention/deletion or return clauses apply upon termination?
- Are inspection rights or remediation proof required?
- How do parties coordinate during incidents?

A properly signed DPA or contract **does not replace inspecting live payloads or proving pipelines omit excess data**.

### 9.3. Transfers Across Legal Jurisdictions

When data is processed elsewhere, evaluate **applicable law, party roles, transfer type, additional conditions, and practical impact**. Server location is not the sole factor. Never declare a vendor or country unconditionally compliant/non-compliant without examining context.

### 9.4. Recipient Changes

If a vendor changes subprocessors, target systems, locations, or reuse purposes, a review trigger must fire **before the next cycle's data leaves**, rather than assuming legacy contracts/schedules remain valid forever.

## 10. Specifics of One-Time Sharing

### 10.1. Locking Down a Scoped Snapshot

A one-time share should have a **manifest** stating:

- Specific recipient and purpose.
- Data source and snapshot timestamp.
- Field list or data contract.
- Record count, timeframe, and subject set.
- Pre-delivery approvals/conditions.
- Channel and receiving confirmer.
- Retention period or copy-handling criteria at both parties.
- Detection plan for wrong source, wrong records, or misdelivery.

### 10.2. Approval Must Bind to the Actual File

Approving "export 50 certificates" does not authorize a file holding 5,000 profiles just because the filename matches. Enforce **pre-delivery checks on fields, row counts, source, and recipient**.

### 10.3. Avoid Hard-to-Retract Transmission Channels

Email attachments, public links, or ungoverned chats let copies spread uncontrollably. Prefer **authenticated file-delivery channels with download limits, recipient-specific access, encryption, and access logging** where appropriate.

Never promise that link expiration means **downloaded copies disappeared**.

### 10.4. Post-Delivery Confirmation

Confirm with the recipient that the file matches scope and recipient, and define how formatting errors or excess data are handled. If misdirected, **contain spread, assess incident/obligations, and coordinate remediation**, rather than merely sending a corrected file and ignoring the mistake.

### 10.5. One-Time Sharing Can Have Long-Lived Downstream Processing

Upon receiving a snapshot, the recipient may import it into ERP, email, warehouses, or backups. Thus one-time sharing records still require **mechanisms for rights fulfillment, error correction, retention, and contract termination** per applicable roles/duties.

## 11. Specifics of Recurring Sharing

### 11.1. One Program Approval, Not "Allow Forever"

A sharing program can be approved with:

1. Assessed purpose and lawful basis/conditions.
2. Specific recipient and role.
3. Field/row allowlists, timeframe, and channel.
4. Schedule or sending trigger.
5. Per-run verification gates.
6. Program validity window and review schedule.
7. Stop/amend triggers when law, contract, data, rights, or purpose change.
8. Residual risks, monitoring, incidents, and accountable owner.
9. Termination conditions and handling of recipient copies.

Every run does not require a manual approval meeting. **Automate mandatory checks** from approved policies within exact scope; out-of-scope runs must halt or escalate for review.

### 11.2. What Must Be Re-Checked Before Each Cycle?

| Condition | Why Re-Check? |
| --- | --- |
| Is the program still active? | May have expired, been revoked, or suspended. |
| Is the recipient still authorized? | Contract, role, or token may have changed. |
| Does the purpose still hold? | Service or training program may have ended. |
| Schema unchanged outside allowlist? | Developers may add sensitive fields. |
| Subject set still accurate? | Learners transfer tenants, leave companies, or switch programs. |
| Relevant rights/choices still valid? | New purpose-specific decisions may have arrived. |
| Retention/hold conditions changed? | Portions of data may require deletion or restriction. |
| Processing location/subprocessors changed? | Vendor may alter config or terms. |
| Security controls and channel operational? | Credentials or endpoints may be stale/compromised. |
| Prior cycle closed or open incident? | Avoid re-sending or continuing broken flows. |

### 11.3. Purpose Shift Mid-Cycle

If a customer asks to pivot from "completion reporting" to "employee performance ranking," do not just rename `report_name` and leave the scheduler running. **Assess the new purpose and redesign scope**, potentially halting or rejecting the legacy flow.

### 11.4. Do Not Let Schedules Outlive Contracts

Valid tokens are not proof of an active contract. When a program ends, **disable schedulers, block pull APIs, revoke credentials, and coordinate copy disposal**, rather than merely stopping alert emails.

## 12. Event-Driven Communication and Near-Real-Time Sharing

### 12.1. Every Event Is a Data Disclosure

A `course.completed` webhook may fire thousands of times. Every event must comply with current recipient scope, purpose, schema, and active conditions.

### 12.2. Minimal Event Schema

Do not emit full learner profiles just because a consumer needs to know "completed or not."

~~~json
{
  "event_type": "course.completed",
  "event_version": "v1",
  "program_ref": "PROGRAM-DEMO",
  "subject_ref": "RECIPIENT-SCOPED-LEARNER-17",
  "course_ref": "COURSE-DEMO-1",
  "completed_at": "2026-11-30T09:00:00+07:00",
  "event_id": "EVENT-DEMO-005",
  "example_only": true
}
~~~

This is illustrative data; sending these fields still requires matching **purpose, roles, and subject rights** in real scenarios.

### 12.3. Retries and Duplicate Delivery

An event may retry after timeout. Systems need:

- `event_id` or idempotency keys to detect duplicates.
- Bounded retry counts, TTLs, and secure dead-letter queues.
- Re-checking program status and conditions at retry time where needed.
- Never failing over to unassessed backup endpoints.
- Avoiding logging full sensitive payloads in error logs or dead-letter queues.
- Confirming the recipient does not re-process duplicates into redundant copies.

### 12.4. Event Ordering

Suppose a certificate correction arrives after a completion event. If the recipient processes them out of order, their records corrupt. Define **versioning, ordering, corrections, and reconciliation**; do not treat webhook "sent" as proof of accurate final state.

### 12.5. Deletion or Withdrawal Events

A change-notification mechanism may need events supporting **halting processing, deletion, rectification, or restriction** per valid decisions. Restrict permissions on governance event streams and avoid exposing unneeded personal content in administrative messages.

## 13. Sharing Flow Map and Control Points

~~~mermaid
flowchart TD
    A["Learner data source"] --> B["Data map + classification + purpose"]
    B --> C["Sharing program record / one-off request"]
    C --> D["Legal, privacy, and partner assessment"]
    D --> E{"Conditions met and approved?"}
    E -- "No" --> X["Do not transfer; supplement or narrow scope"]
    E -- "Yes" --> F["Export/API policy gate"]
    F --> G["Filter tenant, learners, fields, timeframe"]
    G --> H["Enforce relevant rights/choice limits"]
    H --> I["Validate schema + payload + recipient"]
    I --> J{"Payload valid?"}
    J -- "No" --> X
    J -- "Yes" --> K["Transmit over controlled channel"]
    K --> L["Recipient processes within scope"]
    L --> M["Delivery confirmation, minimal logs, lifecycle"]
    M --> N["Periodic review / change / termination"]
    N --> F
    N --> O["Stop, revoke, handle copies upon closure"]
~~~

The diagram depicts a reference architecture. For **one-time sharing**, the workflow ends at delivery confirmation and tracking post-delivery obligations. For **recurring sharing**, every loop back to `F` must evaluate current conditions and decisions rather than blindly reusing old approvals.

### 13.1. Technical Checkpoints Should Sit Before Data Leaves the Source

If an export job generates a 100,000-row file before checking recipient and permissions, excess data was already processed and may hit memory, logs, temp storage, or backups. **Filter and enforce policies as early as appropriate**, then re-verify at the dispatch boundary.

### 13.2. Recipient Controls Go Beyond the API Gateway

A service might hold `read_all` on the warehouse while only exposing `completion_status` via API. If SFTP, dashboards, email, or BI tools exist alongside it, ensure **every live path** obeys identical restrictions.

## 14. Data Sharing Agreements and Contracts

### 14.1. Provisions to Review

Depending on relationship and applicable law, agreements or addenda may need to specify:

- Parties, roles, and data sources.
- Permitted purposes and prohibited uses.
- Data categories and subject groups; sensitive data where relevant.
- Channels, frequency, scope, subprocessors, and processing locations.
- Security, access limits, logging, and incident management.
- Support for access, rectification, erasure, and objection/withdrawal rights where applicable.
- Retention durations/criteria and deletion/return upon termination.
- Onward transfers, AI/model training, or research restrictions.
- Incident reporting, audit/inspection rights, and remediation cooperation.
- Change processes, termination, and liability for breaches.

**Contract titles do not determine legal roles.** A "data processing agreement" must not disguise activities where the recipient decides its own separate purposes.

### 14.2. Specific Sharing Runs Must Fit Within the Contract

An agreement mentioning "completion reports" does not automatically authorize exporting **individual scores, video watch durations, assignment files, or children's data**. Link **contract → purpose → data contract → job/API → live payload**.

### 14.3. Contract Renewals and Sharing Schedules

Upon renewal, never assume **all terms, subprocessors, data, and purposes remain unchanged**. When a contract ends, access/pipelines must have clear termination triggers.

## 15. Designing a Sharing Program Record

A sharing record needs a stable ID, version, and owner—never just "will send a monthly report."

~~~yaml
sharing_program_id: SHARE-LEARNING-DEMO-005
version: draft-1
mode: scheduled_batch
source:
  system: learning-platform
  dataset_ref: approved-completion-view
  owner: learning-data-owner
recipient:
  organization_ref: example-customer-tenant-A
  destination_ref: approved-secure-endpoint
  role_analysis_ref: pending_legal_review
processing:
  purpose_id: course-completion-audit
  lawful_basis_and_conditions_ref: pending_legal_review
  notice_and_choice_ref: pending_privacy_review
  rights_handling_ref: pending_privacy_review
  retention_rule_ref: pending_privacy_review
scope:
  tenant_ids:
    - demo-tenant-A
  course_ids:
    - demo-course-1
  fields_allowlist:
    - recipient_scoped_learner_id
    - completion_status
    - completion_date
  excluded_categories:
    - assessment_answer_content
    - phone
    - birth_date
    - sensitive_attachment
schedule:
  kind: monthly
  timezone: Asia/Ho_Chi_Minh
  activation_at: null
  end_at: null
  review_due_at: null
control:
  schema_validation: required
  authorization_check_each_run: required
  recipient_validation_each_run: required
  no_delivery_if_review_pending: true
  transport_ref: pending_security_review
  delivery_evidence_ref: pending
  export_retention_ref: pending
  incident_contact_ref: pending
termination:
  revoke_access: required
  stop_retries_and_future_jobs: required
  recipient_disposal_process_ref: pending
approval:
  status: not_approved
  authorized_decision_ref: null
example_only: true
~~~

**Do not use this template to enable a production flow directly.** `pending` fields must be replaced with real data and decisions, alongside verifying context-specific obligations.

### 15.1. One-Off Shares Can Use the Same Structure

For a single share, set `mode: one_off` and restrict to **one snapshot, one operation ID, one recipient, one deadline, and one delivery**. If re-delivery is needed due to an error, determine whether it is an **authorized retry within the same scope** or a new share requiring approval.

### 15.2. Separate Data Contract Versioning May Be Needed

Alongside governance/legal records, data contracts must specify field names, data types, enums, limits, purposes, and record semantics. A change like adding `engagement_score` must never enter exports just because a serializer auto-adds new fields.

## 16. Manifests for Individual Deliveries

### 16.1. Separating Program Decisions from Actual Deliveries

A program approved for 12 months does not mean all 12 runs executed cleanly. Each run should emit a **delivery manifest**:

~~~json
{
  "delivery_id": "DELIVERY-DEMO-005-2026-11",
  "sharing_program_ref": "SHARE-LEARNING-DEMO-005",
  "policy_version": "draft-1",
  "recipient_ref": "demo-tenant-A-approved-endpoint",
  "purpose_id": "course-completion-audit",
  "data_contract_version": "completion-v1",
  "reporting_period": "2026-11",
  "rows": 120,
  "fields": [
    "recipient_scoped_learner_id",
    "completion_status",
    "completion_date"
  ],
  "payload_digest": "DEMO-NOT-A-REAL-CHECKSUM",
  "approval_check": "pending",
  "recipient_ack": "pending",
  "delivery_status": "not_sent",
  "personal_data_embedded_in_manifest": false,
  "example_only": true
}
~~~

Manifests enable **reconciling delivery details**, without storing full sensitive payloads inside them. `rows: 120` is a hypothetical figure, not an approval threshold.

### 16.2. Checksums Do Not Prove Lawful Sharing

A digest helps detect file tampering or distinguish delivery batches; it **does not verify content fits the purpose**, prove recipient authority, or replace checking for excess personal data.

### 16.3. Never Embed Secrets in Manifests

API keys, SFTP passwords, tokens, or decryption keys must not appear in broadly shared manifests or tickets. Manage them via secret managers and strict permissions.

## 17. Approval Workflow for One-Time Sharing

### 17.1. Step 1 — Describe the Request

The requester specifies purpose, recipient, data subject group, field set, and why aggregate reports or lower-data options cannot suffice.

### 17.2. Step 2 — Condition Analysis

Product/data owners, privacy/legal, and recipient managers review exact scope: roles, lawful basis, notices, choices/rights, contracts, processing locations, and any deeper risk reviews required.

### 17.3. Step 3 — Source Verification and Export Design

Engineering defines schemas, row filters, sources, snapshot times, creator permissions, and delivery channels. QA checks outputs against test data and an authorized sample set.

### 17.4. Step 4 — Scoped Approval

Authorized approvers approve **one exact scope**. If conditions remain unmet, **never deliver first and backfill paperwork later**.

### 17.5. Step 5 — Delivery and Confirmation

Use the appropriate channel; confirm exact recipient and scope. Record minimal evidence: request ID, schema version, counts, timestamp, delivery outcome, and confirmer.

### 17.6. Step 6 — Copy Follow-Up and Closure

Verify whether temp exports, downloaded files, logs, or recipient copies require lifecycle handling. Close the task with outcomes and owners for any remaining copies—never just "file sent."

## 18. Governance Workflow for Recurring Sharing

### 18.1. Program Approval Before Enabling Schedulers

Beyond one-time sharing steps, define:

- **Effective window** for the whole program.
- Run schedule/timezone and triggers.
- Data contract and allowed fields.
- How each period's dataset is selected.
- **Per-run re-check** conditions.
- Temporary permissions and service identity for workers.
- Recipient verification and credential controls.
- Emergency stop, revocation, and retry/replay rules.
- Periodic reviews and change triggers.
- Program termination and post-delivery data handling plans.

### 18.2. Recurring Does Not Justify Over-Privileged Service Accounts

A worker reading only **a course-completion view for Tenant A** must not use credentials holding `SELECT *` across all system tables. Restrict privileges by task, tenant, action, and environment; use JIT or equivalent controls where suitable.

### 18.3. Before Every Run

A **run gate** should verify:

1. Is the program active, unexpired, and unsuspended?
2. Are policy and data contract versions still current?
3. Does the recipient match the active approved list?
4. Do purpose, roles, obligations, and scope still apply?
5. Have active rights/choices for the purpose been evaluated?
6. Do tenant, courses, and learners fall within exact scope?
7. Are unreviewed schema changes blocked?
8. Is there any unresolved incident forcing a halt?
9. Has the purpose ended, contract terminated, or source been restricted?
10. Are channels and security controls functioning properly?

### 18.4. After Every Run

- Compare row counts, schemas, and distributions against expectations.
- Record success, failure, or partial status.
- Handle retries, idempotency, and delivery receipts.
- Detect out-of-scope exports.
- Clean up temp files and run cleanup tasks.
- Assess incidents/subject rights if discrepancies appear.
- Update governance reports and review schedules.

## 19. TypeScript: Pre-Delivery Decision Gate per Cycle

This pseudocode illustrates **runtime condition checks**. State inputs must come from trusted sources; the snippet does not replace legal evaluation.

~~~typescript
type ShareDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "allow";
      recipientId: string;
      purposeId: string;
      fields: string[];
      tenantId: string;
    };

type SharingProgram = {
  id: string;
  status: "draft" | "active" | "suspended" | "revoked";
  recipientId: string;
  purposeId: string;
  tenantId: string;
  fieldsAllowlist: string[];
  validFromMs: number;
  validUntilMs: number;
  schemaVersion: string;
};

function evaluateDelivery(input: {
  program: SharingProgram | null;
  trustedRecipientId: string;
  trustedTenantId: string;
  actualSchemaVersion: string;
  nowMs: number;
  processingConditionsMet: boolean;
  rightsRestrictionsApplied: boolean;
  unresolvedBlockingIncident: boolean;
}): ShareDecision {
  const p = input.program;
  if (p === null || p.status !== "active") {
    return { effect: "deny", reason: "program_not_active" };
  }
  if (!input.processingConditionsMet) {
    return { effect: "deny", reason: "processing_conditions_unmet" };
  }
  if (!input.rightsRestrictionsApplied) {
    return { effect: "review", reason: "subject_restrictions_not_reconciled" };
  }
  if (input.unresolvedBlockingIncident) {
    return { effect: "deny", reason: "blocking_incident" };
  }
  if (input.nowMs < p.validFromMs || input.nowMs >= p.validUntilMs) {
    return { effect: "deny", reason: "program_outside_valid_window" };
  }
  if (p.recipientId !== input.trustedRecipientId) {
    return { effect: "deny", reason: "unexpected_recipient" };
  }
  if (p.tenantId !== input.trustedTenantId) {
    return { effect: "deny", reason: "tenant_mismatch" };
  }
  if (p.schemaVersion !== input.actualSchemaVersion) {
    return { effect: "review", reason: "schema_version_drift" };
  }

  return {
    effect: "allow",
    recipientId: p.recipientId,
    purposeId: p.purposeId,
    fields: p.fieldsAllowlist,
    tenantId: p.tenantId
  };
}
~~~

### 19.1. A Single `allow` Decision Is Not Enough

Production systems also need:

- **Per-record** policies as learner cohorts evolve.
- Scoped permissions for service identities and data sources.
- Protected channels, rate limits, row caps, and size limits.
- Checks before generating exports and before delivery.
- Trusted attributes—never trust client-passed `tenantId` or `recipientId`.
- Deletion/rectification/restriction handling per basis and data category.
- Managing snapshot timing and race conditions between filtering and delivery.
- Minimal audits, per-cycle statuses, retries/replays, idempotency, and incident alerts.

### 19.2. Permissions at Batch Creation Can Stale Before Delivery

A job builds a file at 09:00 and sends it at 16:00; between those points, a new rights decision or recipient revocation may occur. Depending on risk, enforce **pre-delivery condition checks, artifact TTLs, or regeneration**, rather than assuming stale snapshots remain sendable.

### 19.3. Never Rely on Client Booleans

Variables `processingConditionsMet` and `rightsRestrictionsApplied` represent **outputs aggregated by trusted services** in this model. Never let frontends send `consent=true` or `legal_approved=true` and trust them blindly.

## 20. Security Controls During Transfer

### 20.1. Transmission Channels

Evaluate appropriate choices such as TLS, authenticated managed channels, properly hardened SFTP, file encryption where needed, certificate validation, signing or integrity verification, and endpoint limits.

**Encryption in transit addresses part of information security**, not purpose, obligations, or data scope.

### 20.2. Encryption and Key Management

When sending an encrypted file, never send **passwords/decryption keys in the same email or uncontrolled channel** in a way that defeats the safeguard. Use secret managers or proportionate separate key-exchange paths.

### 20.3. Access Permissions and Download Limits

Download links should require authentication, bind to the right recipient scope, expire appropriately, and support revocation where possible. Do not treat **long/unguessable URLs** as complete authorization.

### 20.4. Pull APIs

If the recipient pulls data via API, require:

- Dedicated credentials per recipient/tenant.
- Scope limited to approved data only.
- Rate limits and separate export actions.
- Token expiry, rotation, and offboarding.
- Logging request counts, scope, and purpose.
- Blocking endpoints when contracts/programs expire.
- Testing for BOLA/IDOR and cross-tenant access.

### 20.5. Log Exposure Risks

Proxies, APM tools, tracing, or delivery errors can capture URLs, bodies, headers, and tokens. Enforce **log allowlists, secret masking, retention limits, and data-flow reviews**, avoiding pasting full payloads into investigation tickets.

### 20.6. Human Error

Operators may pick the wrong email address, wrong folder, or drop files into public chat channels. Beyond technical barriers, use **recipient-confirmation screens, permission checks, bulk-action caps, and mistake-handling guides**.

## 21. Internal Sharing Between Teams and Legal Entities

### 21.1. Internal Does Not Automatically Mean Same Purpose

Support uses data to resolve tickets; marketing wants the same data for ad lists; HR wants to assess productivity. All may sit within one organization, yet **purposes and conditions differ**.

Design access around purpose and context rather than opening shared folders across every department.

### 21.2. Shared Data Warehouses

Analytics warehouses hold multi-source data. Separate **data products, tenants, roles, fields, purposes, and reuse conditions**, especially when queries can join sources into new personal profiles.

### 21.3. Sharing Between Group Companies

Do not treat transfers across distinct legal entities as "internal departments" when reality differs. Determine roles, purposes, sharing/transfer obligations, and recipients under applicable law.

### 21.4. Employee Reporting

Learning data shared with managers can impact employment relationships. Evaluate **necessity, granularity, notices, power-imbalance context, rights, and risk of out-of-purpose decisions**. An aggregate dashboard may fit better than granular records when sufficient.

## 22. Fulfilling Subject Rights After Data Is Shared

### 22.1. Rights Do Not Stop at the Disclosing System's Boundary

When an individual requests access, rectification, erasure, or objection under applicable conditions, the organization must identify **relevant sources and recipients**, roles, coordination duties, and potential exceptions. Delivering a snapshot **does not remove obligations to consider rights across involved parties**.

### 22.2. Coordination Workflow

1. Receive request and verify proportionately.
2. Determine rights, conditions, exceptions, and scope under applicable law.
3. Locate relevant sharing programs, deliveries, and recipients.
4. Decide action: rectify, erase, restrict, halt a purpose, or respond appropriately.
5. Issue corresponding instructions/notices per roles, contracts, and obligations.
6. Track execution across source, recipients, copies, and recurring flows.
7. Verify outcomes within appropriate bounds, document deadlines, and respond truthfully.

Do not assume every recipient handles a request identically; duties vary by **role, purpose, and law**.

### 22.3. Withdrawing Consent When Processing Relies on Consent

If a sharing activity genuinely relies on consent, handle withdrawal within applicable scope and conditions. Do not use an account-wide `consent=false` flag to stop unrelated lawful-basis activities; neither allow **pipelines to keep sending for a withdrawn purpose** once conditions cease.

### 22.4. Erasure Requests for Already-Sent Copies

An email saying "please delete the data" does not prove the recipient acted. Track **which data, which sources/copies, valid retention holds, verified outcomes, and resolution times**.

### 22.5. One-Time Shares Still Have an "Afterlife"

A snapshot imported into HR cannot simply be retracted by deleting the sender's file. Workflows must address **update/correction/deletion capability in downstream systems**; where exceptions apply, document and explain them accurately.

## 23. Data Correction, Versioning, and Inferred Data

### 23.1. Source Data Changes After Delivery

A grade may be corrected due to scoring errors. If last month's delivery reached recipients, identify **which recipients hold stale values**, and apply correction duties/methods per the relationship.

### 23.2. Full Snapshots vs. Delta Corrections

- **Full snapshots:** carry updated states, yet if recipients fail to purge rows absent from the new snapshot, stale records persist.
- **Deltas:** emit edit/delete events, yet risk dropped events, misordering, or duplicate retries.
- **Reconciliation:** controlled comparison catches drift, yet avoid creating unnecessary full dumps just to "reconcile."

### 23.3. Inferred Data

Recipients may generate `engagement_score`, risk cohorts, or inferred profiles from shared data. Check whether this creates a **new purpose or processing type**, who may use it, legal conditions, and related rights/retention. Never dismiss inferred data as outside review simply because "the recipient generated it."

### 23.4. Do Not Use Discrepancies to Widen Sharing

If a recipient reports missing fields, do not casually add `assessment_answer`, `phone`, or `device_id` to the next batch. Revisit **necessity, minimization, basis, agreements, and data contracts**.

## 24. Retention and Terminating Sharing

### 24.1. Separate Lifecycles Must Be Tracked

| Data Artifact | What Must Be Defined? |
| --- | --- |
| Source records at sender | Which purposes remain, retention period/criteria, and rights. |
| Temp export files | Storage location, accessors, duration, and deletion method. |
| Channel-transit artifacts | Links, objects, messages, queues, and logs holding data. |
| Ingested data at recipient | Purpose, access rights, retention, deletion, and reuse. |
| Backup copies | Retention/restore rules and reuse restrictions. |
| Derived data | Reports, embeddings, inferred labels, secondary exports. |
| Sharing evidence | Manifests, decisions, logs; separate purpose and duration. |

**Never use an export file's TTL to claim all systems deleted the data.**

### 24.2. When a Program Ends

- Mark the program suspended/revoked or terminated per decision.
- Stop schedulers, webhooks, tokens, and pull API paths.
- Cancel or assess pending jobs, retries, and dead-letter queues.
- Prevent event replays from sending new data after conditions expire.
- Dispose of temp files, copies, and access permissions.
- Enforce recipient deletion/return/restriction terms where applicable.
- Verify steps and assign owners to any remaining artifacts.
- Preserve minimal required evidence without keeping raw content indefinitely.

### 24.3. Legal Holds or Separate Retention Duties

Portions of data may require retention for specific obligations. Define **scope, basis, access limits, review cycles, and end conditions**. Retaining data for legal evidence **never authorizes continuing recurring exports or using it for marketing/AI**.

### 24.4. Do Not Promise "Absolute Retraction"

Data downloaded or processed by a recipient may not vanish physically on command. Distinguish **technical capability, legal obligations, and execution evidence**, avoiding absolute promises prior to verification.

## 25. Tracking the State of a Sharing Program

### 25.1. Reference State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Review
    Review --> Rejected: Conditions unmet
    Review --> ApprovedInactive: Scope approved
    ApprovedInactive --> Active: Control verified
    Active --> Suspended: Scope drift / incident / legal review
    Suspended --> Review: Re-evaluate
    Active --> Terminating: Contract ends / purpose ends
    Suspended --> Terminating: Revoke
    Terminating --> ClosureReview: Stop jobs and manage copies
    ClosureReview --> Closed: Verified
    Closed --> [*]
~~~

A **program's** state differs from an **individual delivery's** state. An `active` program can have a `failed`, `delivered`, `duplicate_detected`, or `quarantined` delivery requiring action.

### 25.2. Delivery States

| State | Meaning |
| --- | --- |
| `planned` | Scheduled, run gate not yet evaluated. |
| `validated` | Scope, data, recipient, and conditions verified. |
| `preparing` | Generating payload within permitted scope. |
| `ready_for_delivery` | Artifact finalized and awaiting dispatch check. |
| `sending` | Transmitting via approved channel. |
| `delivered_unconfirmed` | Channel reports sent; recipient processing unconfirmed. |
| `acknowledged` | Recipient confirmed per contract/protocol. |
| `failed` | Error requiring retry or remediation decision. |
| `quarantined` | Data or condition discrepancy; held back from sending. |
| `closed` | Outcomes, evidence, and temp artifacts handled per rules. |

### 25.3. Never Rewrite History by Overwriting Final Status

Keep a **minimal audit event** for state transitions, rationale, actors, and policy versions. Never retroactively overwrite "sent by mistake" to "never sent" to make reports look cleaner.

## 26. End-to-End Scenario: Enterprise Training Reports

### 26.1. Context

An enterprise engages a learning platform for security training. The platform holds names, emails, employee IDs, progress, quiz results, video watch logs, and assignment files.

Stakeholders propose:

- **Request A:** a one-time completion confirmation for a designated learner group.
- **Request B:** a monthly report on program completion rates.
- **Request C:** hourly sync of video watch times and assignment scores to HR.
- **Request D:** an external AI vendor receiving periodic data to predict "at-risk underperforming employees."

These four requests must be evaluated **separately by purpose and impact**, not lumped together as "sharing training data."

### 26.2. Request A — One-Time

The recipient only needs to reconcile **who completed a specific training cohort**. Product considers exporting only employee ID/program ID, status, and confirmation date, if those fields are necessary and conditions hold.

Document recipient, scope, snapshot, approver, channel, row count, duration, and error-handling rules. Do not include assignment files "just in case the partner wants to check."

### 26.3. Request B — Recurring

The enterprise wants monthly aggregate statistics to improve training planning. The team checks:

- Can only completed counts / total cohort size be sent?
- Could small cohorts re-identify individuals?
- Is current-month data sufficient or is full history needed?
- Do schedule and data align with contracts/purposes?
- Who receives it, and can it be forwarded to HR or direct managers?
- When does the program stop? Which rights/choices apply?
- Does adding course types, tenants, or data sources require re-review?

If approved, the scheduler runs under policy, with per-cycle run gates and schema-drift detection.

### 26.4. Request C — Hourly Sync to HR

This is **more granular and higher impact** than aggregate reporting. Assess purpose, lawful basis, necessity, rights, accuracy, employee surveillance risks, HR decision-making risks, and source data.

Do not infer that **permission to send completion reports** implies **permission to sync every video-watching behavior**. It may require rejection or replacement with a far less granular report.

### 26.5. Request D — Feeding Data to AI

Review input data, vendor/subprocessors, training and reuse terms, processing locations, inferred outputs, prediction quality, employee impact, explanation/rights mechanisms, and impact assessment needs.

**Never turn it on simply because the platform already holds the data.** Consider aggregate metrics or reject deployment if goals lack basis or impact cannot be controlled.

### 26.6. Illustrative Decision Table

| Request | Assessment Scope | Illustrative Learning Decision |
| --- | --- | --- |
| A — One-time completion confirmation | Purpose, minimal fields, recipient, single snapshot. | Consider delivery only when conditions met; approve exact cohort. |
| B — Monthly group report | Recurring program; check small groups, scope, and each run. | Prefer aggregates with run gate, review schedule, end date. |
| C — Hourly granular behavior to HR | Different purpose, detailed data, surveillance/evaluation risk. | Do not open sync; deep assessment and data-reduction options. |
| D — AI employee prediction | New recipient, derived data, impact, and rights. | Do not send live data until basis, conditions, and controls hold. |

These are **hypothetical decisions for learning**, not legal advice on live programs.

### 26.7. Three Months Later: A Learner Leaves the Enterprise

Schedule B keeps running. If the job queries a roster approved three months prior, departed employees could still enter new batches.

**Control point:** verify current learner/tenant eligibility, conditions, and retention for each run; never treat historical membership as permanent authorization.

### 26.8. Vendor Changes Endpoint and Purpose

The vendor moves data from the enterprise endpoint to a new cloud service and wants to use copies to build its own product. This is a **change requiring re-assessment**, not merely updating a config URL.

### 26.9. Failed Export Cycle and Duplicate Sending

The channel times out, yet the recipient received the file. The worker retries and sends twice. Require idempotency/delivery IDs, batch identification, recipient confirmation mechanisms, and protections against duplicate copies or corrupt overwrites.

### 26.10. Program Ends

When the training program becomes inactive, the organization must **stop jobs, lock pull APIs, revoke credentials, and address rights and copy-disposal policies at both parties**. Claiming "scheduler disabled" is insufficient if tokens remain valid or queues still hold pending tasks.

## 27. Accountability Split and RACI

RACI clarifies who executes, who is accountable per hierarchy, who is consulted, and who is informed. This is an **illustrative internal model**; it does not define legal liability across legal entities.

| Activity | Product/Business | Data/Engineering | Privacy/Legal | Security/Vendor mgmt | Compliance/QA |
| --- | --- | --- | --- | --- | --- |
| Define purpose and required output | **A/R** | C | C | I | I |
| Build data map and filter fields | C | **A/R** | C | C | C |
| Assess basis, roles, obligations | C | C | **A/R** specialist | C | I |
| Assess and manage recipients | A on need | C | C | **R** within scope | C |
| Build data contract/export/API | C | **A/R** | C | C | C |
| Approve scope decision | **A** per hierarchy | C | C | C | R record file |
| Enable scheduler after conditions met | C | **A/R** | I | C | C |
| Per-cycle run gate, inspect payloads | I | **R** | C upon changes | C | **A** coordinate checks per model |
| Identify related rights/rectify/erase | C | R technical | **R** determine conditions | C coordinate recipient | **A** track workflow |
| Misdelivery/out-of-scope incident | **A** coordinate or incident owner | R fix | C obligations | R containment | R evidence/CAPA |
| Terminate sharing and handle copies | **A** on program | R systems | C | R coordinate recipient | R verify |

Organizations must designate **authorized decision-makers**, especially where a DPO holds statutory duties/independence. Vendor managers or API developers cannot unilaterally declare all legal conditions satisfied.

## 28. Governance Metrics and Alerts

| Metric | What It Detects? | Interpretation Limits |
| --- | --- | --- |
| Count of sharing programs lacking owner/purpose. | Ungoverned data flows. | Having records does not prove live flows match. |
| Count of active recipients past contract/term. | Access continuing after conditions expire. | Must check live tokens and actual requests. |
| Count of batches with schema drift. | Added fields or semantic shifts. | Benign drift still warrants review. |
| % of deliveries passing verified run gates. | Missing blocking points. | Run gates must read accurate/fresh sources. |
| Count of records/fields outside allowlist in tests. | Excess disclosure risk. | Tests must cover real export paths. |
| Count of one-off exports repeated for same purpose. | De facto recurring sharing. | Some error fixes are valid; inspect context. |
| Count of programs overdue for review. | Stale conditions. | Do not assume all are legal violations. |
| Count of misdirected recipient/tenant incidents. | Destination and scope check failures. | Even a single incident can be severe. |
| Count of duplicate deliveries/retry errors. | Weak idempotency and operations. | Not all duplicates carry identical impact. |
| Count of rights requests uncoordinated with recipients. | Downstream gaps. | Clarify each party's actual obligations. |
| Count of jobs running after program revocation. | Ineffective revocation. | Check queues, tokens, workers, and schedules. |
| Count of copies lacking disposal limits/owners. | Indefinite retention risk. | Distinguish valid evidentiary holds. |
| Count of unreviewed vendor/AI changes. | New flows outside approved scope. | Reconcile against live config/network. |

**Do not optimize for batch success rate** at the expense of skipping permission checks. A pipeline slowed or halted properly when conditions are unclear beats rapidly sending out-of-scope data.

## 29. Test Suite for One-Time and Recurring Sharing

### 29.1. Before One-Time Delivery

| Test Scenario | Expected Outcome |
| --- | --- |
| Request missing purpose/recipient. | Do not deliver; require completion. |
| Requester lacks export permission. | Deny within exact scope. |
| Wrong or unapproved recipient ID. | Do not send to another recipient. |
| File contains out-of-allowlist fields. | Block/quarantine; do not deliver. |
| Snapshot contains other-tenant users. | Block; surface row-filter bug. |
| Contains sensitive assignment files beyond purpose. | Exclude from payload. |
| Public or overly long-lived download link. | Block release under non-compliant config. |
| Manifest and payload mismatch. | Block delivery and open investigation. |
| File emailed to wrong address. | Trigger containment/incident workflow. |
| User holds active processing restriction. | Assess and enforce conditions pre-delivery. |

### 29.2. Every Recurring Sharing Cycle

| Test Scenario | Expected Outcome |
| --- | --- |
| Program expired. | Do not generate/send new exports. |
| Contract or recipient permission terminated. | API/scheduler denies. |
| `health_note` column added to source schema. | Field does not auto-export; triggers review. |
| Learner switches tenant. | Batch contains only current valid scope. |
| Recipient changes endpoint. | Do not auto-send to unassessed destination. |
| Purpose rights/choice status changes. | Reconcile and process only under valid conditions. |
| Score correction event after prior cycle. | Correction handled cleanly within scope. |
| Job runs late past permission expiry. | Run gate checks current live state. |
| Retry after recipient already processed. | Idempotency avoids redundant processing/sends. |
| Replay old event after stopping program. | Never restart sharing against state. |
| Dataset cohort too small. | Check re-identification risk per policy. |
| Export created yet unsent. | Temp artifact has permissions/TTL and cleanup. |
| Job fails mid-run. | Record partial state; reconcile before retry. |
| Vendor uses data for new purpose. | Halt/escalate per obligations and scope. |
| Restore system from old backup. | Revoked program state stays enforced. |
| Data flow adds AI tool. | Review before sending real data. |

### 29.3. Test Real Data Paths, Not Just Ticket States

A scheduler marked `disabled` while pull APIs remain open; a job marked `failed` after the file reached the recipient; a batch labeled `deidentified` yet carrying linkable IDs. Test **actual channels, payloads, copies, permissions, and downstream workflows**.

## 30. Common Mistakes and Fixes

| Misconception | Problem | Appropriate Approach |
| --- | --- | --- |
| "Shared once, so recipient can use forever." | Ignores purpose, retention, and rights. | Document reuse limits and lifecycle. |
| "Approving one cycle covers all future cycles." | Data, rights, and recipients can shift. | Program approval + runtime gates and reviews. |
| "Running manually monthly is one-off." | Masks recurring processing reality. | Govern by nature and frequency of program. |
| "Same data fields mean same purpose." | HR, marketing, and learning purposes differ. | Purpose-specific analysis. |
| "Having a DPA means any payload is fine." | Contracts do not replace minimization/testing. | Bind data contracts and inspect live behavior. |
| "TLS encryption is enough." | Does not solve basis, rights, or recipients. | Combine legal/privacy/technical controls. |
| "No names means not personal data." | Linkable via codes and small cohorts. | Assess contextual re-identification. |
| "Full snapshots are safer than deltas." | Increases copies and excess data. | Pick mechanism by need and controls. |
| "Deltas handle deletes and edits automatically." | Can miss events or misorder. | Tombstones/corrections/reconciliation. |
| "Recipient ACK means temp files deleted." | Receipt confirmation differs from copy disposal. | Separate disposal and evidence. |
| "Stopping scheduler stops sharing." | Tokens/pull APIs/queues may persist. | Channel-wide kill switch and verification. |
| "Link expired means file retracted." | Recipient may already have downloaded it. | Govern copies post-delivery. |
| "Marketing is secondary, needs no review." | Lacks automatic basis and permissions. | Assess separately per activity. |
| "Once received, AI can do anything with it." | Reuse/model training can be a separate purpose. | Vet vendor, purpose, contracts, and risks. |
| "Withdrawing consent deletes all accounts." | Merges distinct purposes and bases. | Act within scope of the specific decision. |
| "Event valid at creation can retry forever." | Conditions expire and copies multiply. | Bounded retries and re-checks where needed. |
| "No need to fix previously delivered data." | Recipients may retain inaccurate data. | Evaluate correction/DSAR/contracts and act. |
| "Intra-group data needs no governance." | Legal entities/purposes/recipients can differ. | Determine actual roles and obligations. |

## 31. Self-Check Questions

**Q1.** Why do one-time sharing and recurring sharing require different governance?

**Hint:** Recurring sharing repeats while data, rights, recipients, and conditions evolve; requires per-cycle checks and lifecycle governance.

**Q2.** Does an approved one-time CSV export automatically permit continuous API sync of the same fields?

**Hint:** No. Frequency, recipients, cumulative consequences, and scope may differ; evaluate as a new program.

**Q3.** A vendor has a signed contract; can any fields be added to the payload?

**Hint:** No. Must bind to purpose, necessary data, data contract, and legal/contractual conditions.

**Q4.** Why can an aggregate result for a two-person cohort still be personal data?

**Hint:** Recipients can deduce specific individuals from auxiliary information; assess re-linkage risk.

**Q5.** In a recurring job, is checking permissions when enabling the scheduler enough?

**Hint:** No. Permissions and purposes can change between cycles; runtime gates and monitoring are required.

**Q6.** A learner left the enterprise yet remains on an old export list. Can data keep being sent?

**Hint:** Verify current eligibility/program, purpose, rights, and retention; never treat legacy membership as permanent authority.

**Q7.** An event is retried after the sharing purpose was terminated. What must be verified?

**Hint:** Program validity, active conditions, idempotency, and processing conditions of the retry.

**Q8.** Why does a checksum in a manifest not prove privacy compliance?

**Hint:** Checksums do not verify valid purpose, proper recipient, or minimal fields.

**Q9.** Does disabling a scheduler mean recipient copies are deleted?

**Hint:** No. Check pull APIs, queues, files, ingested records, and copy-disposal duties/plans.

**Q10.** A recipient wants to use learning data to rank employees. What must be reviewed?

**Hint:** New purpose, basis, necessity, notices, rights, accuracy, impact on workers, and recipient.

**Q11.** Does sharing data with a subsidiary automatically waive all checks?

**Hint:** No. Identify legal entity roles, purposes, laws/contracts, and actual conditions.

**Q12.** Why does a course-completion webhook need less data than a full learner profile?

**Hint:** Consumers usually only need scoped identifiers and event status; excess data increases copies and unwanted purposes.

**Q13.** Data was corrected at source while the recipient holds a stale copy. What duties apply?

**Hint:** Correction/reconciliation mechanisms and coordination obligations per roles, contracts, and subject rights.

**Q14.** To measure training effectiveness, why send aggregate reports instead of every video view?

**Hint:** Achieves the goal with less data, lowering individual surveillance and misuse risks.

**Q15.** Does an `acknowledged` delivery prove data was deleted at expiration?

**Hint:** No. ACK confirms receipt/delivery, distinct from lifecycle end and disposal evidence.

**Q16.** When must a sharing program stop before its planned end date?

**Hint:** When purpose/contract/conditions end, schemas or recipients drift out of scope, incidents/control failures occur, or unresolved risks remain.

**Q17.** Why avoid logging full personal payloads in file-delivery error logs?

**Hint:** Creates another sensitive data store with new accessors, purposes, and retention; use reference metadata.

**Q18.** A monthly delivery has approval, yet the vendor changed processing regions. Is re-assessment needed?

**Hint:** Review legal/contractual condition changes, roles, jurisdictions, and risks before the next cycle within applicable scope.

## 32. One-Time and Recurring Sharing Checklist

### A. Identifying the Activity

- [ ] Classified as one-off, scheduled batch, event-driven, streaming, or ongoing API access by **actual nature**.
- [ ] Specific purpose and business value defined, not merely "convenient integration."
- [ ] Disclosing party, recipient, legal roles, systems, and owners identified.
- [ ] Basis/conditions, notices, and choices/rights analyzed under applicable law.
- [ ] Checked children's, employee, sensitive, and third-party data where relevant.
- [ ] Checked feasibility of aggregate reports, fewer fields, fewer records, or reduced-identifiability data.
- [ ] Never assumed lawfully collected data is automatically sharable for any purpose.

### B. Recipients and Contracts

- [ ] Recipients and sub-parties identified accurately, not labeled vaguely as "partners."
- [ ] Controller/processor or equivalent roles analyzed under applicable law.
- [ ] Contracts/agreements/instructions, reuse limits, rights, security, and retention reviewed.
- [ ] Cross-jurisdiction transfer conditions assessed where relevant.
- [ ] Review triggers set when vendor changes purpose, processing location, recipient, or terms.
- [ ] Incident, rights-request, and offboarding contacts established at both parties.

### C. Payloads and Approvals

- [ ] Verified data contract and fields allowlist in place.
- [ ] Filtered by tenant, learner, course, reporting window, and relevant objects.
- [ ] Sensitive data, granular behavior, or raw files omitted when unneeded.
- [ ] Exports/APIs/webhooks have separate actions and permissions, not inherited from view rights.
- [ ] Approvals state scope, conditions, validity, recipients, frequency, and owners.
- [ ] One-time shares specify snapshot, manifest, and concrete delivery scope.
- [ ] Recurring programs have finite validity, review schedules, and stop conditions.
- [ ] Auto-adding new fields to payloads upon schema change is blocked.

### D. Execution and Security

- [ ] Every recurring run checks active program, purpose, rights, recipient, and data contract.
- [ ] Data filtered before leaving appropriate control layers.
- [ ] Channels, authentication, key management, tokens, and permissions assessed against risk.
- [ ] Access/download limits, row caps, rate limits, or equivalent controls active.
- [ ] Retries, replays, and delayed jobs cannot bypass program validity.
- [ ] Events and batches carry IDs, idempotency, and correction/ordering where needed.
- [ ] Flows can be halted immediately upon incident, recipient change, or contract end.
- [ ] Logs hold sufficient reconciliation metadata without copying excess sensitive payloads.
- [ ] Temp files, queues, caches, APM, and secondary export paths inspected.

### E. Lifecycle, Rights, and Re-Evaluation

- [ ] Relevant recipients and deliveries are traceable when data subjects exercise rights.
- [ ] Mechanisms exist to coordinate rectification/erasure/restriction/purpose-stop per roles/duties.
- [ ] Neither blindly delete data under other valid bases nor ignore valid requests.
- [ ] Retention rules defined for sources, exports, recipients, backups, and governance evidence.
- [ ] Termination stops schedulers, revokes APIs/tokens, and resolves pending jobs and copies.
- [ ] Checked whether inferred or AI data derives from shared datasets.
- [ ] Checks exist for new permissions, law/contract shifts, recipients, data, or purposes.
- [ ] Incident and remediation workflows handle misdirected/out-of-scope deliveries per duties.
- [ ] Dashboards track programs, cycles, drift, errors, copies, and review due dates.
- [ ] Unclear cases are paused or escalated for review, never defaulted to "approved."

Checklists are governance and testing tools; **they do not by themselves prove every share satisfies all legal duties or eliminates privacy risks**.

## 33. Conclusion

**One-time sharing** requires precise control over the specific dataset, purpose, recipient, and delivery; yet responsibility for copies and transferred data does not automatically end once the file is sent. **Recurring sharing** adds another governance layer: scoped and time-bound programs, per-cycle verification gates, change handling, retries, rights, recipients, and clean flow termination.

In module **SECURITY_DATA_PROTECTION_PRIVACY**, every sharing mode must embed **privacy and human impact** into design: data reduction, purpose limitation, establishing bases and transparency, controlling recipients, protecting channels, fulfilling rights, governing retention/deletion, and assessing risks both before and during operations.

**Before exporting a file or enabling a sync schedule, ask: "Which exact data does the recipient truly need for what purpose, which conditions must still hold on every delivery, and who can prove the data was transferred, used, rectified, stopped, or deleted within exact scope?"**
