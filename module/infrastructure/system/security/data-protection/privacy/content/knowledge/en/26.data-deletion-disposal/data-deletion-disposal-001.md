# Right to Erasure and Deletion Requests

A learner submits a request: **“I want to delete my account and all of my information on the platform.”** The support team clicks the `Delete account` button, and the profile record no longer appears in the UI. However, progress history remains in the analytics warehouse, assignment files still have previous versions in object storage, logs contain email addresses, backups hold last month's snapshot, the email delivery system still retains the recipient list, and the AI provider that processed assignment content may retain prompts under its terms of service.

Has the request been resolved? The answer **cannot rely solely on a single database row disappearing**. At the same time, one cannot assume the requester has the right to force the organization to delete **every trace everywhere, immediately, and regardless of other obligations**. It is necessary to determine applicable rights and conditions, verify the right person, classify each processing activity, identify data and copies, handle valid exceptions, execute/verify the required actions, and then respond truthfully regarding the outcome and any retained portions.

**Right to erasure** is commonly translated as the **right to request erasure of personal data** or the **right to have data erased** in legal frameworks that provide corresponding rules. A **deletion request** is a specific operational event initiated by an individual or an authorized representative. The system must process the request according to **applicable law, purpose, legal basis, and the role of each party**, rather than assuming the existence of an “delete account” button fully satisfies all rights.

This lesson belongs to the **Data Deletion and Disposal** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, tied to privacy protection throughout the personal data lifecycle: **purpose specification, collection minimization, transparent notice, data subject rights, Privacy by Design, sharing, retention, deletion, and privacy impact assessment**.

> **Legal Note:** Conditions giving rise to the right to erasure, limitations and exceptions, recipient notification, responsibilities of controllers/processors or equivalent roles, response deadlines, and resolution procedures **vary by jurisdiction and context**. The examples below describe a technical/educational workflow and do not constitute legal advice for a specific request. Where familiar *right to erasure* principles (such as under GDPR) are referenced, do not apply them verbatim to every country or platform activity. Do not treat illustrative SLA day counts as statutory deadlines.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **deletion requests, statutory right to erasure, account closure, retention-based disposal, and stopping a processing purpose**.
2. Analyze requests based on **identity, whose data it is, processing activity, legal basis/conditions, exceptions, and party roles**.
3. Identify grounds that may trigger the right to erasure and cases where **limited data retention** may be required, depending on applicable law.
4. Design an end-to-end workflow: **intake → verification → classification → decision → execution → verification → response → closure/reopening**.
5. Map learner data across databases, files, logs, caches, queues, search indexes, warehouses, backups, vendors, and AI data.
6. Distinguish between **hard delete, soft delete, tombstone, cryptographic erasure, pseudonymization, anonymization, and processing restriction**.
7. Implement distributed deletion workflows with **idempotency, retry, job state tracking, observability, and anti-resurrection controls**.
8. Enforce access control, protect evidence, minimize data stored in rights records, and reduce the risk of erroneous deletion.
9. Handle requests involving **multiple purposes, representatives, third-party data, overlapping rights, and copies held by recipients**.
10. Build a test matrix and checklist that support substantive conclusions rather than relying on a UI `success` status.

## 2. Distinguishing Legal Erasure Rights from Technical Deletion Operations

### 2.1. Request from the Data Subject

This is a signal that an individual wants data related to them to no longer be processed/retained within a certain scope. They might say:

- “Delete my entire account.”
- “Delete my search history.”
- “Delete the assignments I submitted.”
- “Stop using my email to send advertisements.”
- “I withdraw consent for personalized recommendations.”
- “Delete inaccurate information about me.”
- “Please delete my child’s data.”
- “I have left the company; delete my training data.”

**Not all of these statements carry the same legal meaning or require the same technical action.** A request to stop marketing may involve changing a single purpose; deleting an entire profile may affect other obligations or purposes; inaccurate information may fall under the right to rectification or the right to erasure depending on conditions.

### 2.2. Statutory Right to Erasure

This right only arises and takes scope under the **applicable legal framework**. It may depend on the grounds of the request, processing purpose/basis, right to object, consent withdrawal, children's data, mandatory deletion obligations, and exceptions. An organization should not adopt a blanket rule that “every deletion request is fully granted” or “all requests are denied because logs exist.”

### 2.3. Retention-Based Deletion

Data may need to be deleted or disposed of when **the purpose ends or the retention period expires**, even if no one submits a request. This is lifecycle governance—closely related, though not every lifecycle disposal is a data subject rights request.

### 2.4. Account Closure

Account closure may disable login and display, yet may not delete profiles, transactions, content, derived data, or data transferred to other parties. Do not treat `account_closed=true` as proof that all data has been deleted.

### 2.5. Physical Media Disposal

Destroying hard drives or storage media containing data upon equipment decommissioning follows a separate procedure. Physically destroying a device **does not replace handling cloud copies**, and conversely, deleting a logical record does not mean data has vanished from all media.

## 3. When Must Deletion Be Considered?

Do not memorize a static list and apply it mechanically. The scenarios below represent **common categories of grounds in data protection regimes that provide a right to erasure**, which must be checked against actual law and circumstances.

| Scenario Category | Learning Platform Example | Mandatory Questions |
| --- | --- | --- |
| Data no longer needed for the purpose | An optional program has ended; detailed history is no longer needed. | Is there any other valid purpose or retention obligation? |
| Withdrawal of consent where processing relies on consent | A learner stops optional AI recommendations. | Is this activity genuinely based on consent? Is there another legal basis for any subset of the data? |
| Objection to processing under legally permitted conditions | A user objects to profiling for a specific purpose. | What are the scope of the right, conditions, and applicable exceptions? |
| Unlawful processing | Data was collected or used beyond applicable conditions. | What is the severity, source, recipients, and required remediation? |
| Legal obligation / competent authority order to delete | A category of data must be deleted under specific conditions. | Scope, deadline, evidence, and exceptions? |
| Children's data or online collection in specific contexts | An authorized representative requests handling of a child's data. | Representation authority, law, child's best interests, and data categories? |
| Retention expiry | Technical session records expire with no remaining purpose. | Actual retention in logs, caches, backups, vendors? |

**A valid ground does not automatically dictate deleting every type of data associated with the same email.** A single data item may be used simultaneously for different purposes, each with its own conditions and responsibilities. Execution must be scoped **by purpose and source**.

### 3.1. “I Withdraw Consent” Is Not a Command to Delete Everything

If an activity genuinely relies on consent, withdrawal may affect that activity under applicable law. However, data needed for **account operations, recordkeeping obligations, or security** may be evaluated differently. Do not accidentally delete data the individual still needs or that the organization must process under other conditions.

### 3.2. “I No Longer Use It” Still Requires a Response

A request that does not cite a legal ground may still be sufficient to initiate intake, verification, and assessment. Do not auto-reject merely because the individual did not cite the exact statutory provision or internal form.

### 3.3. “Removed from the Screen” Is Not a Sufficient Criterion

The fact that a record is no longer returned by a user-facing API **does not prove** it has been deleted from other stores, vendors, snapshots, queues, or temporary copies. Conclusions must align with the verified scope and steps.

## 4. Potentially Relevant Limitations, Exceptions, and Retention Obligations

Not every request results in total deletion. Depending on applicable law and roles, valid grounds may exist to retain certain data within a narrow scope, such as:

- Compliance with a **legal obligation** or mandatory retention in specific circumstances.
- Performance of a task with a valid legal basis.
- Establishment, exercise, or defense of **legal claims, evidence, or disputes** under permitted conditions.
- Safeguarding a legally protected interest, right, or activity (e.g., freedom of expression/information, where applicable).
- Archiving in the public interest, scientific/historical research, or statistical purposes with **specific conditions and safeguards**, where permitted by law.
- Public health activities or other specific circumstances under relevant law.
- Other obligations and exceptions permitted or required by applicable law/contract.

The table below **does not automatically confirm** that a learning system qualifies for any exception:

| Data | Reason an Operator Might Cite | What Must Be Checked |
| --- | --- | --- |
| Payment records | Statutory recordkeeping obligation. | Document type, required data scope, statutory retention period. |
| Security logs | Incident investigation, system defense. | Valid basis for retention, minimum data needed, duration, and access controls? |
| Certification results | Obligation to issue credentials or program records. | Which organization's role, which contract/law, is keeping name or detailed scores required? |
| Dispute records | Evidence related to a specific matter. | Legal hold scope, owner, review milestone, and release conditions. |
| Research data | Activity permitted under specific conditions. | Legal basis, de-identification safeguards, rights, and re-identification risk. |
| Backup copies | System recovery capability. | Are usage restrictions, expiry schedules, and post-restore decision re-application in place? |

### 4.1. A “Legal Hold” Must Be Scoped

A blanket `legal_hold=true` flag on an entire account can lead to over-retention. Record **the legal basis, dataset, matter or purpose, approver, review date, and hold release conditions**. Do not use a generic legal hold to block all rights indefinitely.

### 4.2. Security Does Not Automatically Justify Indefinite Retention

Logs necessary to protect systems may be retained under an appropriate policy, but that does not automatically permit **logging full request bodies, emails, and coursework indefinitely**. Minimize data, restrict access, enforce usage conditions, and set retention limits.

### 4.3. Interests of Third Parties

An assignment file may contain another person's data; a forum thread may involve multiple participants. Deleting all content may affect another party's rights or data, depending on context. Assess **each object, right, purpose, and options for editing/redacting/splitting** rather than deleting blindly.

### 4.4. When Not Everything Is Deleted

It is necessary to decide **what is deleted, what is retained, why, who may access it, and for how long**, while considering restricting processing or isolating retained data from operational systems. The response must not state “everything has been deleted” if valid portions are retained.

## 5. One Record, Multiple Purposes: Scoping Decisions

### 5.1. Do Not Conflate Processing Bases

An email address may appear in:

- A learning account.
- An operational notification mailing list.
- An optional marketing list.
- Login logs.
- Receipts or support transcripts.
- A rights/deletion log kept to prevent continued out-of-scope messaging.

Each use may have different conditions, owners, and retention periods. **Removing from marketing** does not automatically mean deleting the contact record needed for service notifications; conversely, the record kept for service notifications cannot be used **to circumvent the user's marketing opt-out**.

### 5.2. Purpose and Outcome Matrix

| Source / Activity | Purpose | Potential Actions to Review | Conditions to Decide |
| --- | --- | --- | --- |
| Personal profile | Account management | Delete or lock upon valid request. | Are there other obligations or user service needs? |
| Detailed learning events | Progress display / learning support. | Delete, minimize, restrict, or partially retain. | Remaining purpose and applicable rights? |
| Marketing list | Optional marketing. | Cease use, delete corresponding data as needed. | Purpose-specific choice/rights and suppression mechanism. |
| Security logs | Incident detection and investigation. | Restrict, minimize data, delete on schedule or case-by-case. | Separate retention basis/obligation and retention schedule. |
| Payment records | Financial/recordkeeping obligations. | Retain mandatory subset with narrow access; delete excess. | Law, data scope, and retention period. |
| Analytics warehouse | Reporting / feature evaluation. | Delete records or unlink; evaluate aggregated results. | Identifiability and permitted purpose. |
| AI vendor | Generate recommendations / feedback. | Stop sending, handle prompts/outputs per terms. | Vendor role, contract, copy types, rights. |
| Certification records | Credential verification. | Delete or retain strictly needed subset if justified. | Certification obligations and data categories. |

No cell is “delete by default in every jurisdiction.” The matrix helps teams **ask the right questions** and record evidence-backed decisions.

### 5.3. Scope May Be a Single Purpose

A user may request “stop using my data for AI recommendations.” This first requires verifying the right and stopping **the recommendation flow**, rather than defaulting to deleting learning certificates or locking the account.

### 5.4. Clarifying Overbroad or Ambiguous Requests

If a user says “delete everything” and holds multiple accounts/units, the organization may need to clarify scope through an appropriate workflow. However, clarification must not be used as an **excuse to indefinitely stall** a sufficiently clear request, nor assumed to pause statutory clocks without basis.

## 6. Techniques Commonly Lumped Together as “Deletion”

| Technique | Description | Does It Satisfy a Specific Deletion Request? |
| --- | --- | --- |
| **Hard delete (logical record)** | Removes the record from active DB/query structures. | May be one step; must check replicas, backups, logs, caches, and downstream systems. |
| **Soft delete** | Sets `deleted_at` or a hidden status. | Only hides/restricts; does not delete all data. |
| **Tombstone** | Minimal marker indicating a record was deleted to aid sync. | Prevents resurrection; a tombstone may still constitute personal data. |
| **Anonymization** | Transformation rendering individuals no longer identifiable under applicable legal/technical standards. | Only when criteria are genuinely met; cannot be assumed just from removing names. |
| **Pseudonymization** | Replaces identifiers with codes that can still be re-linked. | Usually remains personal data; not equivalent to deletion. |
| **Mask/redaction** | Masks or removes fields upon display/export. | May reduce exposure; underlying original data may still exist. |
| **Cryptographic erasure** | Disables or destroys decryption capability via key management under appropriate conditions. | Can only be considered sufficient when architecture, keys, copies, and relevant standards are evaluated. |
| **Physical media sanitization** | Destroys/sanitizes devices using appropriate methods. | Relevant on device disposal; does not address off-device copies. |
| **Suppression** | Maintains a flag/marker to prevent further contact or processing for a purpose. | May require retaining a minimal marker appropriately; does not equal deleting all data. |
| **Access revocation** | Revokes tokens, viewing rights, or suspends service. | Stops access but does not delete stored data. |
| **Retention expiry** | Automatically removes expired data per policy. | Aids lifecycle governance, but must cover the right data/sources. |

### 6.1. Soft Delete Must Be Called by Its Proper Name

A profile with `status = deleted` that still retains full details in the DB, BI reports, and vendor systems **must not be reported as “fully deleted.”** If soft delete is an interim step to revoke access, there must be **follow-up tasks, deadlines, owners, and verification**.

### 6.2. Anonymization Is Not Simply Removing Name/Email

If the organization still holds an ID ↔ person mapping, or can re-identify via combinations of study dates, small cohorts, and rare scores, the data may still be personal data. Conduct **linkability and usage-environment analysis**, not just column removal.

### 6.3. Cryptographic Erasure Requires Clear Technical Conditions

Disabling a key only has the corresponding effect when **the data depends on that key**, no other keys/decrypted copies/replicas remain, and key backup/management mechanisms are appropriately designed. Do not claim “completely deleted” simply by disabling a key in a console.

### 6.4. The Right to Erasure Is Not Just a Deletion Method

The legal decision defines **the scope to be addressed**; engineering selects the method that substantively meets it. A method sufficient for one data type may be inadequate for another.

## 7. End-to-End Deletion Request Processing Workflow

~~~mermaid
flowchart TD
    A["Intake deletion request"] --> B["Record received date, scope, channel, and owner"]
    B --> C["Proportional identity/authority verification"]
    C --> D["Classify rights, purposes, data, and applicable law"]
    D --> E["Data discovery and retention/hold/recipient check"]
    E --> F{"What processing scope is approved?"}
    F -- "Clarification needed" --> G["Clarify missing parts; manage deadlines"]
    G --> D
    F -- "Partial or full deletion/restriction" --> H["Plan tasks by source"]
    F -- "No basis to grant within scope" --> I["Reasoned decision, rights, and appeal channel"]
    H --> J["Stop affected flows, delete/restrict exact scope"]
    J --> K["Coordinate downstream, vendors, queues, backups"]
    K --> L["Verify outcomes and handle errors/backlog"]
    L --> M{"Sufficient evidence to close?"}
    M -- "No" --> N["Remediate, retry, escalate"]
    N --> J
    M -- "Yes" --> O["Respond clearly on deleted/retained/restricted data and conditions"]
    I --> O
    O --> P["Close case with minimal audit and review milestones if needed"]
~~~

### 7.1. Intake

Record **the original request, timestamp, channel, stated scope, and response contact method**. Avoid copying details into multiple tickets or unrestricted logs.

### 7.2. Verification

Choose a proportionate method to avoid erroneous deletion and unauthorized disclosure. Do not default to demanding sensitive identity documents from users who are already logged in and sufficiently authenticated.

### 7.3. Assessment

Separate decisions on **legal rights**, **data scope**, **legal bases/exceptions**, and **technical feasibility**. Do not use technical difficulty of deletion to conclude that a request is invalid.

### 7.4. Execution

Create tasks for relevant systems and recipients with assigned owners and completion criteria. An API returning `202 Accepted` only indicates **the task was received**, not that data was deleted.

### 7.5. Verification and Response

Reconcile outcomes against the approved request; respond accurately regarding **what was executed** and any parts retained on valid grounds, rather than sending a generic “successfully deleted” message.

## 8. Verifying Identity and Representative Authority

### 8.1. Two Opposing Risks

- **Verification too weak:** attackers request deletion of someone else's account, destroy data, or enumerate account existence.
- **Verification too intrusive:** the organization collects extra ID documents, biometrics, or personal records unnecessary to process the erasure right.

The verification level should be **proportionate to abuse risk, data sensitivity, and existing channels**, in accordance with applicable requirements.

### 8.2. When the User Is Logged In

An authenticated session can aid verification, but account-takeover risk and operation impact must be considered. An **appropriate step-up confirmation** may be required for irreversible deletion without necessarily collecting new documents.

### 8.3. When the Request Arrives via Email

The email address shown in a message header is insufficient for high-impact operations. An appropriate confirmation channel and anti-account-enumeration protections may be needed. Do not return account data before verifying authorization.

### 8.4. Representatives, Parents, and Guardians

Determine who holds representation authority, scope, and proportionate proof under applicable law. Especially with children, the child's rights and age/context conditions may differ. Do not automatically assume the account creator or payer has full authority to delete all of a learner's data.

### 8.5. Enterprise-Related Accounts

A tenant administrator may request deletion of a learner after they leave a company. Distinguish **enterprise authority under contract/role** from **individual rights**; do not allow an admin to delete data beyond scope or weaponize deletion requests against individual rights.

### 8.6. Verification Data Also Has a Lifecycle

ID documents or verification tokens can be sensitive personal data. Keep only minimum necessary evidence, restrict viewers, and set appropriate retention periods; do not paste ID photos into logs or group chat channels.

## 9. Intake, Clarification, and Scope Normalization

### 9.1. Multiple Channels, One Management Flow

Requests may arrive via:

- Self-service portal.
- Support email.
- Customer support agents.
- Authorized representatives.
- Official channels or other legally recognized mechanisms.

Consolidate into **a single tracking system with a request ID**, but **do not turn internal form usage** into an arbitrary barrier blocking individuals from exercising rights where prohibited by law.

### 9.2. Normalization Must Not Distort Requester Intent

For example, “delete data so AI stops using it” is not merely `close_account`. Record both the original wording and the team's interpretation, then **clarify the exact ambiguity**. If uncontested parts can be executed promptly, do not stall everything indefinitely.

### 9.3. A Request May Combine Multiple Rights

A user may simultaneously ask to **receive a copy**, **rectify inaccurate data**, **stop marketing**, and **delete their account**. Coordinate the proper sequence; for instance, if a right to a data copy is approved, do not inadvertently delete data before fulfilling that copy when required by law/procedure.

### 9.4. Identifying the Right Linked Identifiers

An individual may have old emails, multiple accounts, learning-system IDs, enterprise tenant IDs, and vendor IDs. Lookup must rely on **verified identifiers within permitted scope**, without arbitrarily merging two different people based on matching names.

### 9.5. Duplicate Requests

Two tickets from the same person with the same request should not spawn conflicting deletion workflows. Use deduplication, but do not ignore **additional purposes or datasets** if a new request expands the scope.

## 10. Deadlines, Statutory Clocks, and Operational SLAs

### 10.1. No Universal Deadline

Response deadlines, start-date calculation, extension rights, notification duties, and clock-pausing/adjustment rules **depend on applicable law and context**. Do not hardcode a figure from a foreign regulation as the platform-wide default.

### 10.2. Milestones to Track Separately

| Milestone | Meaning |
| --- | --- |
| `received_at` | Timestamp when the organization received the request through a valid channel. |
| `verification_started_at` | Start of identity/authority verification step if required. |
| `verification_completed_at` | Sufficient verification achieved for the processing scope. |
| `scope_confirmed_at` | Relevant data/rights determined, or clarification noted as needed. |
| `legal_due_at` | Statutory deadline calculated per applicable rules, if any. |
| `internal_target_at` | Internal milestone leaving sufficient buffer for execution and verification. |
| `execution_started_at` | Start of deletion/restriction tasks. |
| `downstream_completed_at` | Related tasks completed within scope. |
| `response_sent_at` | Timestamp when response is sent to the requester. |
| `closed_at` | Case closed after verification and recording of any remaining items. |

### 10.3. Do Not Assume Verification or Clarification Automatically Pauses the Clock

Needing verification or requesting more information **does not automatically** suspend deadline obligations. Only pause/extend when legally justified and following proper procedure. Record reasons, milestones, and required notices.

### 10.4. Illustrative Internal KPI — Not a Statutory Deadline

A team sets an **illustrative internal target of 10 calendar days** to complete routine tasks, while the real statutory deadline is computed separately on the case under applicable law. A 10-day KPI **cannot replace** statutory deadlines and may need adjustment per request type.

### 10.5. Deadlines Do Not End Upon Job Dispatch

If a team sends a request to a vendor without knowing the outcome, responsibility and response capacity must be assessed under law/contract. Do not mark all statuses `completed` simply upon receiving a ticket-creation ACK.

## 11. Role Allocation and Decision-Making in Deletion Handling

| Stakeholder | Typical Responsibility | Evidence Potentially Needed |
| --- | --- | --- |
| DSR / Privacy Operations | Intake, proportionate verification, deadline management, response coordination. | Request register, decision history, notices. |
| Privacy / Legal | Assess rights, scope, exceptions, party obligations, and response terms. | Reasoned decision and scope. |
| Product / Data Owner | Identify data, purposes, sources, and impact on learning features. | Data map, retention schedule, data contract. |
| Backend Engineering | Execute deletion/restriction at sources and APIs. | Job results, DB verification, idempotency. |
| Data / Analytics / AI | Handle warehouses, indexes, embeddings, outputs, and inference pipelines. | Minimal task logs, data lineage, validation. |
| Infrastructure / SRE | Handle caches, queues, backups, restores, logs, and system permissions. | Runbooks and status evidence. |
| Vendor / Procurement | Coordinate processors or relevant recipients per role/contract. | Scoped vendor tasks/confirmations. |
| Security | Prevent erroneous deletion, manage access control, log controls, and incidents. | IAM/audit, approval for high-impact operations. |
| QA / Compliance | Test deletion paths and verify finding closure. | Test matrix, sample reports, CAPA. |

### 11.1. Data Owners and Executors Are Different Roles

An engineer with SQL privileges does not inherently have authority to decide whether a receipt record must be deleted or retained. Conversely, a rights approver does not automatically know whether every cache/warehouse is clean. **Decision-making and execution must be coordinated.**

### 11.2. Sender and Recipient Responsibilities

Depending on law, contracts, and roles, parties hold different obligations upon receiving a request. A vendor acting on instructions should not unilaterally delete data beyond instructions, while the coordinating party must not assume **local deletion alone suffices**.

### 11.3. Avoid Single-Person Approval for Broad Destructive Operations

Deleting data across a tenant or millions of records has major impact. Dual control, simulation/dry-run, scope locks, and safe rollback may be appropriate. **Adding internal approval layers must not cause rights obligations to miss deadlines.**

## 12. Data Discovery: Knowing Where Data Resides Before Deleting

### 12.1. Common Data Sources

- User, profile, enrollment, progress, quiz, and certificate tables.
- Object storage containing assignments, images, videos, and attachments.
- Database replicas, archives, search indexes, and vector indexes.
- Caches, sessions, job queues, and dead-letter queues.
- Event streams, analytics, data lakes, warehouses, and BI extracts.
- Access/security logs, traces, error reporting, and audit trails.
- Email/SMS/push providers and CRM/marketing systems.
- Support accounts, tickets, and helpdesk tools.
- AI providers, embeddings, and inference data.
- Backups/snapshots, restore environments, and dev/test environments if real data is present.
- Data exports downloaded by users or partners.
- Enterprise customer systems or independent recipients.

### 12.2. A Data Map Is More Than a Table List

For each source, document:

1. System, owner, data types, and purpose.
2. Subject identifiers and cross-system linkage.
3. Legal role and recipients.
4. Deletion, restriction, rectification APIs/actions, and verification methods.
5. Retention and retention exceptions per activity.
6. Backups/replication/restore and mechanisms to prevent resurrection.
7. Jobs/pipelines that could regenerate data after deletion.
8. Rights state and decision version.
9. Task deadlines/contacts and feasibility constraints.
10. Evidence and residual risks.

### 12.3. One System May Host Multiple Data Products

A warehouse may contain both individual-level tables and aggregated metrics. Assess **whether aggregated results remain linked to individuals**; neither assume every aggregation is anonymous nor blindly delete truly non-identifying statistical data outside the deletion scope.

### 12.4. Data Derived from User Content

An assignment file may contain third-party names, class details, or conversations. A deletion request from the submitter does not necessarily carry authority over **every subject in the document**. Assess overlapping rights, contracts, and actual content.

## 13. Locating the Right Person's Data in Distributed Systems

### 13.1. Use Scoped Identifier Keys

An account may have a learning-system `user_id`, an enterprise `tenant_scoped_employee_id`, a marketing `email_hash`, and a vendor token. Use **verified**, time-bounded, and access-controlled mappings to identify the exact subject's dataset.

### 13.2. Do Not Search by Free-Text Name and Delete All Matches

Two people may share a full name; email addresses may be recycled; accounts may be transferred. Deleting the wrong person's data is **a data incident**, not an acceptable price to “make sure everything is gone.”

### 13.3. Cross-Tenant Linkage

An individual may study across multiple organizations. Deleting data in tenant A under a specific request **does not grant authority to delete data elsewhere** if the scope or party roles do not permit it. Conversely, do not omit account B when the request validly covers it and verification is sufficient.

### 13.4. Systems Without Direct Identifiers

Some logs, analytics events, or embeddings only carry pseudonymous IDs. Assess **indexability or de-identification by design**, without building a new search pipeline that over-collects personal data.

### 13.5. Delete by Linked Keys, Not Dangerous Heuristics

A verified internal `subject_ref` can map across sources. Do not accept rules like “same IP means same person” or “same filename means same subject” to auto-destroy data.

## 14. Self-Service Deletion Requests and UX

### 14.1. Design an Understandable Experience

The UI should explain **what will be deleted, impacts on access and services, what may be retained under conditions, and expected timelines/next steps**, at an appropriate level of detail and without dark patterns obstructing rights.

### 14.2. Warn About Real Consequences

If deletion permanently removes certificates or progress, state so clearly; however, do not use exaggerated warnings to pressure individuals into withdrawing valid requests.

### 14.3. Right to a Copy or Rectification Before Deletion

If a user also requests a data copy, coordinate sequencing according to rights and conditions rather than rushing to delete and then replying “cannot provide because it is lost” when both could be handled properly.

### 14.4. Do Not Promise “Instant Deletion” Across All Systems

The frontend may update status quickly while downstream tasks still require verification. Good messaging distinguishes:

- Account **access suspended**.
- Request **received**.
- Deletion steps **in progress**.
- Scope **verified complete**.
- Which data is retained under conditions or pending review.

### 14.5. Prevent Forged Deletion Requests

Do not allow an unauthenticated endpoint to delete profiles based solely on a caller-supplied email. Enforce proportionate authentication/authorization and abuse protections without demanding unnecessary sensitive documents.

## 15. Database: From Decision to Deletion Operations

### 15.1. Plan Dependencies

Learner data may be linked as follows:

~~~text
learner_account
  -> enrollment
      -> course_progress
      -> quiz_attempt
      -> certificate
  -> uploaded_assignment
  -> activity_event
  -> support_case
~~~

Do not run `DELETE FROM learner_account` and assume all tables, files, and vendors will clean themselves up. Identify **foreign keys, cascade behavior, triggers, audit/replicas, retained-data exceptions, and other jobs**.

### 15.2. Hard Delete May Need to Be Split by Purpose

If a payment record must retain certain fields by law, `ON DELETE CASCADE` must not wipe that data before assessment. Isolate required fields into a restricted store and delete unneeded fields and links per the appropriate decision.

### 15.3. Scoped Illustrative SQL

~~~sql
-- ILLUSTRATIVE: do not run directly in production.
-- Request, subject, and scope verified prior to this step.
BEGIN;

-- Lock the target row to avoid conflicting modifications in this DB.
SELECT id
FROM learner_accounts
WHERE id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Process only the record group approved for deletion.
DELETE FROM learning_activity
WHERE learner_id = :verified_subject_id
  AND tenant_id = :verified_tenant_id
  AND purpose_code = 'optional_recommendation';

-- Do not automatically delete receipts/certificates under valid exceptions.
-- Downstream state is coordinated outside the DB transaction.
COMMIT;
~~~

Notes:

- `:verified_subject_id` and `:verified_tenant_id` must come from a trusted source, never trusted from a query string.
- The SQL above does not fully describe how to determine deletable data, control concurrency, or enforce authorization.
- A DB transaction does not cover object storage, queues, vendors, and backups.
- Cascades and triggers can affect other data; test and review the actual schema.
- If `SELECT ... FOR UPDATE` finds no rows, the application must handle it appropriately rather than assuming all stores are clean.
- Do not display/log raw personal data while running commands.

### 15.4. Avoid Deleting All Data with One Broad Admin Privilege

Running batches with `db_superuser` credentials may be needed in rare cases, but privileges should be restricted, bound to scope/approval/audit, and environment-isolated. Better yet, services should expose **purpose-governed deletion operations** accessing only their own data.

### 15.5. Deletion Under Concurrent Writes

Suppose a user closes their account at 09:00 while an analytics worker writes an event at 09:01. A one-off delete allows data to be **recreated after deletion**. Coordinate stopping write paths, account state, versions, tombstones, or active processing rights.

## 16. Distributed Deletion Architecture with Jobs and Confirmation

### 16.1. Why Can't Everything Share One Transaction?

Databases, object storage, email vendors, vector databases, and logs rarely participate in a single ACID transaction. The deletion workflow needs an **orchestrator or coordination mechanism** with independent tasks, status tracking, and verification.

~~~mermaid
flowchart TD
    A["Verified request + scoped decision"] --> B["Deletion orchestration"]
    B --> C["Block new writes / affected purpose flows"]
    C --> D["Account/profile service"]
    C --> E["Learning progress service"]
    C --> F["Object storage + files"]
    C --> G["Analytics/BI/search/vector"]
    C --> H["Vendor/processor coordination"]
    C --> I["Cache/session/queue cleanup"]
    D --> J["Task receipt + verification"]
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
    J --> K{"All scoped tasks concluded?"}
    K -- "No" --> L["Retry / escalation / exception review"]
    L --> J
    K -- "Yes" --> M["Handle backup/restore and retention caveats"]
    M --> N["QA evidence and transparent response"]
~~~

### 16.2. Task Lifecycle

Each task should include:

- `task_id`, `request_id`, system, and purpose.
- Minimal-scope `subject_ref`.
- Operation type: `erase`, `restrict`, `unlink`, `delete_artifact`, `notify_vendor`.
- Status: `planned`, `queued`, `running`, `acknowledged`, `verified`, `failed`, `exception_review`.
- Policy, decision version, and relevant deadline.
- Attempt count, non-PII error codes, and assignee.
- Verification evidence and remaining scope.

### 16.3. ACK Differs from Verified

An API returning `202 Accepted` or `{"jobId":"..."}` only proves the recipient **accepted the job**. Deletion is confirmed when there is an **execution outcome** and an appropriate verification mechanism per each party's responsibility.

### 16.4. Idempotency

Retrying the same `request_id + system + scope + operation_version` must not delete another person's data or trigger unauthorized events. Deletion handlers can be designed to be **idempotent**: repeating the operation leads to the same target state.

### 16.5. Do Not Treat “Not Found” as Global Proof

A service returning 404 after deletion reflects **only that query path**. Files, snapshots, warehouses, and vendors may still retain copies. Verify against the **data map and task list**.

### 16.6. When a System Is Temporarily Down

Implement bounded retries, deadline monitoring, escalation, and risk mitigation. Do not silently close a request when a vendor or data product fails to respond.

## 17. Tombstones, CDC, Old Events, and Anti-Resurrection

### 17.1. Preventing Data “Resurrection”

Deleting at the source and then replaying old events can recreate profiles or progress. A minimal tombstone/marker or versioned deletion record helps downstream systems **avoid re-ingesting data within the deleted scope**.

### 17.2. Tombstones Can Also Be Personal Data

If a marker is tied to an identifiable reference, it requires a **purpose, access control, retention limit, and retention basis**. Do not assume “deletion metadata” may be kept forever by default.

### 17.3. Versioning and Ordering

Consider a source event stream:

~~~text
v12: progress.updated
v13: learner.erasure_requested
v14: erasure_scope_applied
v10: progress.updated (late retry)
~~~

If a consumer processes `v10` after `v14` without checking versions/tombstones, data can reappear. Enforce **versioning, ordering, deduplication, and current rights checks** across streams.

### 17.4. Outbox / Transactional Events

An outbox pattern or similar design can couple DB changes with deletion events, reducing the risk of committing in one store without publishing the event. This is an **architectural choice** that must be tested against real systems and retry failures.

### 17.5. Downstream Must Know the Scope

An overly vague `user_deleted` event may cause consumers to delete validly retained data or miss related datasets. Transmit **scope, version, purpose, and action** in minimal form according to the recipient's role and permissions.

## 18. Caches, Search Indexes, Sessions, and Analytics Warehouses

### 18.1. Caches and CDNs

A record deleted from the DB but still cached may keep appearing via APIs. Check:

- Cache keys and TTLs.
- Invalidation or deletion events.
- Object/CDN caches for files containing personal data.
- Edge logs, session snapshots, and temporary copies.
- Risk of cache repopulation from deleted source data.
- Copies already downloaded outside system control.

Expiring a download link **does not delete an already-downloaded copy**.

### 18.2. Sessions and Tokens

Account closure must address tokens, refresh tokens, sessions, and SSO links. If old tokens can still invoke APIs, data may continue to be processed. **Access revocation** and **data deletion** are distinct layers that usually must be coordinated.

### 18.3. Search Indexes

An index may contain emails, names, assignments, or extracted text. Delete/restrict access for the exact records and check **index refreshes, snapshots, and caching**.

### 18.4. Data Warehouses and BI

Last month's export may still hold personal data even when the source table is gone. Identify **data products, base tables, exports, scheduled reports, and dashboards**; do not claim “we only keep statistics” while personal IDs remain.

### 18.5. Aggregated Data and Identifiability

If an aggregated table genuinely ceases to be personal data under applicable standards, the rights scope may differ. However, groups of two or rare metrics can enable re-identification. Assess substantively rather than simply dropping the name column.

### 18.6. Rights State in Pipelines

Workers, CDC consumers, and analytics jobs need to know which data **must not be reintroduced** once a decision is made. A system cannot manage erasure rights via a single `DELETE` statement and assume every pipeline will respect it.

## 19. Backups, Snapshots, Archives, and Restoration

### 19.1. Why Are Backups Difficult?

Backups may be immutable snapshots or periodic archives that do not support selective per-person deletion. Meanwhile, backups ensure service recovery and follow their own lifecycle.

This **neither permits keeping personal data indefinitely** nor implies every request requires immediately altering every bit in every snapshot without assessing legal/technical conditions. Design and conclude based on **applicable regulations, feasibility, risk level, retention limits, and reuse prevention**.

### 19.2. Measures to Consider

- Limit backup count, regions, and retention period based on purpose/need.
- Restrict access to backups and restore operations.
- Prohibit using backups for analytics or out-of-scope marketing.
- Maintain a secure deletion ledger/marker reapplied after restore.
- Retain a mapping table to process deleted data conditionally, while **minimizing the ledger itself**.
- Design key separation or alternative deletion mechanisms where appropriate.
- Verify expired snapshots are purged on schedule.
- Test restores with synthetic data to verify reapplication of deletion decisions and rights.
- Coordinate with cloud/vendors on copy retention/handling capabilities.

### 19.3. Do Not Promise Immediate Physical Erasure Without Basis

Statements like “we have deleted your data from all backups immediately” may only be used if backed by evidence. Clearly state **the deleted scope, copies conditionally retained, retention rules, and usage restrictions**, per applicable transparency duties.

### 19.4. Restore Is a Mandatory Rights Check Point

Suppose Day 1's backup contains profile A, Day 10's erasure request deletes A, and on Day 15 an incident triggers a restore from Day 1's backup. If the system resumes serving immediately without **reapplying effective deletion decisions**, A may reappear.

### 19.5. Restore Gate Pattern

~~~mermaid
flowchart TD
    A["Restore from snapshot"] --> B["Restrict access; do not serve data immediately"]
    B --> C["Load active deletion/restriction decisions from trusted source"]
    C --> D["Reconcile profiles, copies, events, and rights"]
    D --> E["Verify prohibited data has been handled"]
    E --> F{"Operational conditions met?"}
    F -- "No" --> G["Remediate and re-verify"]
    G --> D
    F -- "Yes" --> H["Open service under control, minimal audit"]
~~~

### 19.6. Off-Region Backups

If backups reside in another region or provider, assess **locations/recipients and data transfer conditions**, not just deletion timelines.

## 20. Logs, Audits, Support, and Processing Evidence

### 20.1. Logs Are a Separate Data Store

Many systems log:

- IP addresses, user IDs, and emails.
- URLs with identifying parameters.
- Request/response bodies on error.
- Login timestamps and events.
- Permission and user-action audit trails.
- Error stacks, traces, and session replays.
- Rights request outcomes and handling staff names.

Do not assume logs are “not personal data” merely because they serve security. Conversely, **do not auto-delete all logs upon request** if a subset has a valid legal/operational retention basis. Evaluate each category, minimize data, and restrict secondary use.

### 20.2. Avoid Logging Data Being Deleted Inside Deletion Logs

A common bug occurs when `DELETE /users/{id}` logs the entire user profile at debug level “before deletion.” Result: deleting primary data creates a fresh copy in APM.

Best practices:

1. Log request IDs and pseudonymous subject references when needed.
2. Never log full bodies, ID document photos, or assignment contents.
3. Mask secrets/tokens and unnecessary attributes.
4. Restrict audit viewers, retention, and purpose.
5. Check logs across workers, webhooks, and vendor integrations.

### 20.3. Rights Records Must Support Accountability Without Recreating Deleted Data

A record may need to show **what request was received, what scope was assessed, what was decided, which systems acted, and what resulted**, without retaining all the data the requester asked to delete.

### 20.4. Limitations of “No Longer Found” Evidence

A query returning 0 rows verifies that source, but does not prove data is gone from backups, exports, caches, or vendors. Evidence must be **bound to system, version, scope, timestamp, and check method**.

### 20.5. Deletion Request Audits Are Also Personal Data

A record noting that an individual requested erasure relates to them. If retained for compliance or anti-resurrection, the organization must assess **purpose, legal basis, retention, access rights, and security** for that record.

## 21. Processors, Third Parties, and Shared Data

### 21.1. A Recipient List Is a Prerequisite for Coordination

Shared data may reside with:

- Email, SMS, or push providers.
- Analytics and advertising services where used.
- CRM/helpdesk or technical support tools.
- AI/LLM and document processing providers.
- Enterprise customers' LMS/HR systems.
- Cloud, backup, and data warehouse providers.
- Reporting partners or research institutions under conditions.
- Subprocessors of primary vendors.

Identify **who actually received which data categories and their roles**. Do not broadcast a generic “delete everything for this user” notice to every party without knowing scope/authority.

### 21.2. Processors Acting on Instructions

In certain legal regimes, a processor acting on instructions has duties to assist the controller determining processing purposes. Procedures should specify **who sends instructions, request authentication, deletion scope, response format, deadlines, subprocessors, and evidence**.

However, calling a party a processor or signing a DPA **does not automatically prove** all vendor activities fall under one role; analyze actual practice.

### 21.3. Independent Recipients

A recipient may hold its own legal basis and obligations regarding data. When an individual requests erasure on the platform, do not assume the organization can compel every independent recipient to delete in all cases, nor that the organization bears zero responsibility. Determine **notification/coordination duties, scope, and applicable legal conditions**.

### 21.4. Onward Sharing

If a primary vendor uses subprocessors, establish **the deletion request forwarding workflow** per roles/agreements. An ACK from the primary vendor does not automatically prove subprocessors deleted the data; require appropriate evidence or assurances.

### 21.5. Data Exports to Users or Partners

A downloaded file may be beyond the sender's technical recall capability. Describe realistic boundaries and obligations, avoiding promises that “all downloaded copies can be deleted.”

### 21.6. Confirmation Protocol

| Milestone | Nature | Must Not Infer |
| --- | --- | --- |
| `accepted` | Recipient accepted the request/ticket. | Data has been deleted. |
| `scheduled` | Processing is scheduled. | Guaranteed on-time completion. |
| `executed` | Recipient reports the task ran. | All copies have been handled. |
| `verified` | Evidence exists within defined scope. | Zero copies remain beyond awareness/control. |
| `exception_confirmed` | Subset retained under assessed conditions. | Retained data may be used for all purposes. |
| `unable_to_verify` | Insufficient evidence. | Marking success merely due to no response. |

## 22. AI, Embeddings, Inference Profiles, and “Machine Unlearning”

### 22.1. AI Expands the Surface Area

An AI feature may generate:

- Prompts and context containing coursework.
- Copies of attachments.
- Anti-abuse and debug logs.
- Embeddings/vectors linked to learners.
- Recommendation outputs or inferred labels.
- RAG/retrieval caches.
- Feedback/training datasets where permitted.
- Model versions or checkpoints in certain architectures.
- Data at vendors and subprocessors.

When a learner requests erasure within their scope of rights, **deleting the application account alone is insufficient to conclude AI processing is resolved**.

### 22.2. Embeddings Are Not Automatically Non-Personal

An embedding tied to a user ID, personal document, or retrieval key may still be personal data supporting re-identification or inference. Examine **linkage, querying, storage, deletion, and replication**.

### 22.3. Vector Index Deletion

A workflow may need to:

1. Identify document/vector IDs linked to the right subject and purpose.
2. Halt new ingestion.
3. Delete or purge index entries per service capabilities.
4. Check snapshots, caches, and rebuilds.
5. Prevent reindexing from deleted sources.
6. Verify retrieval returns no in-scope content.

### 22.4. Deleting Vendor Prompts and Logs

Review contracts, APIs, retention purposes, periods, exceptions, and relevant recipients. Do not claim “no training” means “no prompts in logs.” Distinguish data types and processing capabilities.

### 22.5. Model Weights and Technical Limitations

If personal data was used to train or fine-tune a model, deleting an input file **does not prove** the data's influence is gone from weights. *Machine unlearning*, retraining, removing derived data, or other measures carry **specific empirical and architectural limits**.

Do not promise that data was “completely erased from AI memory” merely because documents, embeddings, or dashboard records were deleted. Evaluate:

- Was the data actually used for training?
- Which models, versions, and recipients are involved?
- What are the practical obligations and terms under law/contract?
- Which technical measures are feasible and verified?
- What cannot be proven and requires alternative governance/assessment?

### 22.6. Stopping an AI Purpose May Be the Priority Action

If a user withdraws consent for optional recommendations where required by law, **block new requests, ingestion, queues, and data usage within scope**. Do not wait for all derived-data cleanup tasks to finish before halting ongoing usage when blocking is feasible.

## 23. Retention Schedules and Legal Holds Must Be Source-Bound

### 23.1. Purpose-Based Retention Table

A retention register may include:

| Component | Meaning |
| --- | --- |
| `record_type` | Data category: progress, audit, invoice, assignment. |
| `purpose_ref` | Current purpose. |
| `lawful_condition_ref` | Assessment of processing/retention conditions under law. |
| `retention_trigger` | Clock start event: course completion, contract end, incident closure... |
| `retention_rule` | Approved specific period or criterion. |
| `exception_ref` | Hold and valid retention cases if any. |
| `deletion_action` | Delete, anonymize, restrict, move to restricted store. |
| `data_locations` | Sources, copies, vendors, and regions. |
| `verification_method` | How completion is verified. |
| `owner` | Accountable person. |

### 23.2. Erasure Requests May Precede Default Retention

A retention policy stating “keep up to N months for purpose X” does not automatically authorize keeping data for all N months **regardless of a valid request and ended purpose**. Determine actual activity conditions and rights.

### 23.3. Unexpired Retention Does Not Automatically Defeat Rights

If a team says “the system is designed to delete after 12 months,” evaluate **the incoming deletion request and valid retention grounds**. A technical schedule cannot substitute for a legal assessment.

### 23.4. Legal Holds Must Expire

Holds require review dates and release procedures. Once retention grounds end, the organization must assess which scoped data still needs retention and process the rest—**never leaving it in a quarantine store forever**.

### 23.5. Restricted Retention Does Not Permit Continued Advertising

If data is retained as evidence, segregate **access rights and purposes**. Do not let marketing/AI pipelines consume that data simply because it has not been physically deleted.

## 24. Legal Decisions, Technical Execution, and Verification Must Be Layered

### 24.1. Three Distinct Outcomes

1. **Rights decision:** Which activities/data fall under erasure rights, and which under exceptions?
2. **Execution decision:** Delete, unlink, restrict, quarantine, notify vendor, or what action?
3. **Verification status:** What actual evidence shows each task matched its scope?

Never substitute step 1 with `DELETE 1 row` or step 3 with a manager's approval signature.

### 24.2. Retained Portions Must Be Structured

Instead of “keep user data,” record:

- Specific data and reason for retention.
- Retention purpose and usage restrictions.
- Sources and access permissions.
- Retention period or end criterion.
- Owner and review cycle.
- Whether isolation from standard operational systems is needed.
- How outcomes are explained to the requester when appropriate.

### 24.3. Partial Responses Are a Possible Outcome

A request may result in **deleting optional marketing and AI data, retaining certain justified records, and applying access restrictions to security logs**. That alone is neither a violation nor compliance; appropriateness depends on proper assessment under law/context.

### 24.4. When a Request Is Denied in Full or Part

Provide **reasons, scope, accountable party, and appeal or review channels/rights under applicable law**, communicating accurate content on time. Do not send a canned reply “we do not support deletion due to technical limitations” without assessing the right.

## 25. Sample YAML for a Deletion Request

This is an **illustrative** data model using synthetic IDs, not a complete legal record or production configuration.

~~~yaml
erasure_case_id: ERASURE-DEMO-001
case_status: in_assessment
service: SECURITY_DATA_PROTECTION_PRIVACY
request:
  received_at: "2026-11-30T09:00:00+07:00"
  channel: self_service
  subject_ref: demo-learner-101
  requested_scope:
    - close_learning_account
    - erase_optional_recommendation_data
    - review_uploaded_assignments
  original_request_secure_ref: secure-demo-record
verification:
  status: verified_for_scope
  method_ref: authenticated_session_with_step_up
  representative_authority_ref: not_applicable_with_reason
legal_assessment:
  applicable_law_ref: pending_context_specific_review
  legal_deadline_ref: pending_context_specific_rule
  grounds_by_processing_activity_ref: pending
  exceptions_and_holds_ref: pending
  decision_status: pending
data_map:
  - system_ref: learning-profile
    data_categories:
      - account_profile
    task_ref: TASK-DEMO-PROFILE
  - system_ref: learning-analytics
    data_categories:
      - optional_recommendation_events
    task_ref: TASK-DEMO-ANALYTICS
  - system_ref: assignment-storage
    data_categories:
      - uploaded_assignments
    task_ref: TASK-DEMO-FILES
  - system_ref: ai-recommendation-vendor
    data_categories:
      - prompts_and_outputs_in_scope
    task_ref: TASK-DEMO-VENDOR
tasks:
  - task_id: TASK-DEMO-PROFILE
    action: assess_then_erase_or_restrict
    status: not_started
  - task_id: TASK-DEMO-ANALYTICS
    action: assess_then_erase
    status: not_started
  - task_id: TASK-DEMO-FILES
    action: assess_third_party_and_retention
    status: review_required
  - task_id: TASK-DEMO-VENDOR
    action: coordinate_according_to_roles
    status: pending_scope
response:
  approved_wording_ref: null
  sent_at: null
audit:
  minimal_metadata_only: true
  retention_rule_ref: pending
example_only: true
~~~

### 25.1. Do Not Mistake `pending` for an Approved Right

Fields marked `pending` mean **insufficient information**, not a signal to run mass deletion. Before deciding, finalize rights scope, identity, exceptions, and systems for the situation.

### 25.2. Case Data Should Minimize Sensitive Information

Avoid copying full assignments or ID photos into every task. Use **references to permissioned sources**, task IDs, and minimal outcomes.

### 25.3. Source Systems Do Not Need the Entire Request

A cache worker may only need `subject_ref`, action, and version for its scope, without full legal history or the requester's personal narratives.

## 26. Sample JSON Deletion Orchestration Event

~~~json
{
  "event_id": "EVENT-ERASURE-DEMO-001",
  "event_type": "privacy.erasure_task_authorized",
  "event_version": 1,
  "case_ref": "ERASURE-DEMO-001",
  "subject_ref": "demo-learner-101",
  "system_ref": "optional-learning-recommendations",
  "purpose_ref": "optional-learning-recommendations",
  "action": "erase_scoped_records",
  "scope_version": 3,
  "issued_at": "2026-11-30T10:00:00+07:00",
  "idempotency_key": "ERASURE-DEMO-001:OPTIONAL-RECS:v3",
  "legal_analysis_ref": "secure-decision-record",
  "personal_data_payload_logged": false,
  "example_only": true
}
~~~

### 26.1. Events Must Be Authenticated and Authorized

Do not allow an external client to submit `privacy.erasure_task_authorized` events to delete arbitrary IDs. Verify **issuer, permissions, signature/token where appropriate, scope, version, recipient, and current decision status**.

### 26.2. Do Not Put Sensitive Reasons in Broadcast Events

A cache service does not need details of why a user objected or what legal case exists. Events should carry only **minimal execution metadata**.

### 26.3. Events Do Not Replace Completion Status

Track task results with `executed`, `verified`, `failed`, or `exception_review` plus appropriate evidence; do not treat publishing an event as fulfilling the right.

## 27. TypeScript: Pre-Execution Checks for Deletion Tasks

This example shows how to block tasks with invalid identity, scope, or status. **Input Booleans reflect outputs from verified components/contexts**, never self-approvals sent by a client.

~~~typescript
type DeletionAction =
  | "erase"
  | "restrict"
  | "unlink"
  | "notify_recipient";

type DeletionDecision =
  | { effect: "deny"; reason: string }
  | { effect: "review"; reason: string }
  | {
      effect: "execute";
      subjectRef: string;
      tenantRef: string;
      purposeRef: string;
      action: DeletionAction;
      decisionVersion: number;
    };

type TrustedDeletionTask = {
  authorizedByRightsWorkflow: boolean;
  verifiedSubjectRef: string;
  targetSubjectRef: string;
  verifiedTenantRef: string;
  targetTenantRef: string;
  purposeRef: string;
  action: DeletionAction;
  decisionVersion: number;
  latestDecisionVersion: number;
  taskWithinAuthorizedScope: boolean;
  exceptionOrHoldResolvedForTask: boolean;
  recipientRoleAndScopeVerified: boolean;
};

function authorizeDeletion(
  task: TrustedDeletionTask
): DeletionDecision {
  if (!task.authorizedByRightsWorkflow) {
    return { effect: "deny", reason: "untrusted_workflow" };
  }
  if (task.verifiedSubjectRef !== task.targetSubjectRef ||
      task.verifiedTenantRef !== task.targetTenantRef) {
    return { effect: "deny", reason: "subject_or_tenant_mismatch" };
  }
  if (task.decisionVersion !== task.latestDecisionVersion) {
    return { effect: "review", reason: "decision_changed" };
  }
  if (!task.taskWithinAuthorizedScope) {
    return { effect: "deny", reason: "out_of_scope_action" };
  }
  if (!task.exceptionOrHoldResolvedForTask) {
    return { effect: "review", reason: "exception_requires_assessment" };
  }
  if (!task.recipientRoleAndScopeVerified) {
    return { effect: "review", reason: "recipient_scope_unverified" };
  }

  return {
    effect: "execute",
    subjectRef: task.targetSubjectRef,
    tenantRef: task.targetTenantRef,
    purposeRef: task.purposeRef,
    action: task.action,
    decisionVersion: task.decisionVersion
  };
}
~~~

### 27.1. What Is Still Needed for Production

A real system additionally requires:

- Workload/service identity authentication and message queue protection.
- Syncing rights/deletion with business invariants and database constraints.
- Idempotency, concurrency locks, retries, and versioning.
- Verification mechanisms for each storage/vendor.
- Bulk deletion runbooks and erroneous-deletion safeguards.
- Legal hold exception detection.
- Response deadline management per applicable law.
- Protection of logs, audits, and data within the rights case itself.

### 27.2. Do Not Hardcode Legal Basis Conclusions

`authorizedByRightsWorkflow=true` **does not establish lawfulness** if the decision-maker erred or missed data. It is only a technical gate that must connect to an authorized privacy process.

### 27.3. Isolate Actions by Purpose

A marketing `erase` job must not use its privileges to delete receipts or coursework outside approved scope. **Purpose, data class, and tenant** must be mandatory attributes along the execution path.

## 28. APIs, Bulk Deletion, and Privilege Boundaries

### 28.1. Self-Service APIs Must Restrict Targets

An endpoint like:

~~~text
POST /api/privacy/erasure-requests
~~~

must only accept requests within the caller's authorized scope. Never allow an arbitrary `target_user_id` body field to select any user without verifying representation authority and identity.

### 28.2. Admin and Service Endpoints

An internal service may initiate jobs per approved decisions; verify **principal, action, resource, tenant, purpose, and decision version**. Do not treat an `admin` role token as a blanket license to wipe every system.

### 28.3. Bulk Deletion

When deleting all data for a program or tenant, verify:

- Is this an **individual request** or **contract termination/retention expiry**?
- Which exact records fall within scope?
- Are third-party data or retention obligations involved?
- Is there a plan/dry-run and appropriate volume limit?
- Are dual confirmation and extra approvals in place for high-impact operations?
- Can dataflows and copies be verified post-deletion?

### 28.4. Irreversibility

Not every operation can be rolled back. Therefore, **decisions and scope must be right beforehand**, tested in suitable environments, and recovery from errors must avoid resurrecting validly erased personal data.

### 28.5. Minimize Information Leakage in Responses

API responses should not return lists of other profiles or confirm account existence to unverified callers. Staff processing reports must enforce access control and corresponding minimization.

## 29. Responding to the Requester: Scoped and Truthful

### 29.1. What Should a Good Response Address?

- Which request was received and evaluated.
- Which data categories/processing activities **were deleted or stopped** within scope.
- Which parts **were not deleted**, along with valid reasons and retention conditions where appropriate.
- Recipient coordination steps and statuses required to be disclosed by law.
- When subsequent steps will occur or when clarification is needed.
- How to ask follow-up questions, request review, or use other rights/channels under applicable law.

### 29.2. Example Partial-Processing Response

> We have stopped using your data for optional course recommendations and processed the relevant records in verified systems within scope. Certain [specific record type] records are retained on a limited basis under [assessed legal basis/condition], solely for [retention purpose] for [applicable period/criterion]. Any pending items [if applicable] and contact methods are specified per the actual case record.

This is **placeholder phrasing**—never use it verbatim to claim completion without evidence.

### 29.3. When Denying in Part or Full

Do not merely reply “Cannot delete.” Explain **scope, reasons, and available complaint or review channels/rights when required** under applicable law, while ensuring third-party information is not disclosed.

### 29.4. Do Not Claim Success Solely from Internal Status

`case.status=closed` is not proof that data was deleted. Case closure may reflect a justified denial, partial completion, or handling under a separate legal process. **Response content must reflect actual outcomes.**

## 30. End-to-End Scenario: Learner Requests Deletion of Everything

### 30.1. Context

A learning platform serves both individuals and enterprises. Learner A has:

- An account and email address.
- Progress across three courses.
- A completion certificate.
- A submission containing peer Learner B's information.
- Access history and support logs.
- An optional newsletter subscription.
- Course recommendation data at an AI vendor.
- Data exported to an enterprise customer's LMS.
- Copies in search indexes, caches, backups, and a warehouse.

A writes: **“I want to delete all information related to me, including in AI and data the company keeps.”**

### 30.2. Do Not Start by Deleting Every Record

Intake must verify A and **clarify scope via an appropriate channel**, without forcing A to enumerate database tables or cite statutes. Simultaneously log request milestones and check deadlines under relevant law.

### 30.3. Purpose Assessment

| Data or Flow | Decision Question | Illustrative Direction |
| --- | --- | --- |
| Learning account | Does A want to close and stop using it? Any other obligations? | Lock access appropriately; assess profile deletion. |
| Learning progress | Is the purpose still needed? Course/enterprise obligations? | Delete/restrict/partially retain if criteria apply. |
| Certificate | Who issued it, who relies on it, legal basis/retention? | Separate decision; do not delete via blind cascade. |
| Submission containing B | Rights of A and B, third-party content. | Assess deletion/redaction/splitting; do not assume submitter owns all data. |
| Security logs | Valid basis/retention limit? | Minimize/restrict or retain exact assessed scope. |
| Marketing | Did A unsubscribe/withdraw related consent? | Block delivery and process lists per purpose. |
| AI prompts/embeddings | What did vendor receive, role, retention, and deletion method? | Stop source flow, request role-appropriate action, verify. |
| Enterprise reports | Independent recipient or acting on instructions? | Review role/law/contract and coordinate within scope. |
| Backups | Which copies, retention limit, restore capability? | Restrict usage, manage retention, and reapply decisions on recovery. |

### 30.4. Step 1 — Resolve Identifiers

A has a `learner_id`, an old email, and a tenant employee ID. Do not use **display names** to delete other people's accounts. ID mappings must rely on trusted sources and scopes.

### 30.5. Step 2 — Block Applicable Flows

If an optional purpose must stop under a valid decision, the system must not continue sending A's events to marketing/AI while deletion workers run. Prevent **queued jobs, retried events, and syncs** from generating new data.

### 30.6. Step 3 — Execute at Source Data

Create separate tasks for profile, progress, assignments, search, and analytics. Each task executes according to **data type and decision**; do not delete certificate data or B's data without appropriate basis and scope.

### 30.7. Step 4 — Coordinate Recipients

Identify which parts the AI vendor and enterprise system hold. Where roles differ, obligations may also differ. Do not assume one API can force every party to delete immediately, yet do not neglect notification/assistance duties where required by applicable law.

### 30.8. Step 5 — Check Backups, Logs, and Derived Data

Backups still contain old snapshots; the vector index holds embeddings; logs record certain events. Record **exact status, obligations, timelines, and anti-resurrection controls** rather than claiming “nowhere left.”

### 30.9. Step 6 — Verification

QA verifies:

- Profile no longer appears via authorized scoped APIs.
- Related sessions and tokens have been handled.
- Search/indexes/caches return no deleted data.
- Workers/events do not re-ingest deleted data.
- Vendor tasks have scoped conclusions.
- Retained exception data is restricted and has an owner.
- Restore gate has a mechanism to reapply status.
- No accidental deletion of B or other tenants occurred.

### 30.10. Hypothetical Outcome

The result may involve **deleting multiple sources, stopping optional purposes, restricted retention of certain valid records, and conditional vendor/backup handling**. This is an **illustrative learning outcome**, not a legal ruling on A's actual rights or country-specific duties.

## 31. Advanced Scenarios: Children, Employees, and Third Parties

### 31.1. Children and Representatives

Determine **representation scope, age, statutory conditions, the child's interests, and data sources**. A parent's request does not automatically permit deleting classroom content or others' rights.

### 31.2. Departing Employees

When an employee leaves an organization, some data may reside in enterprise systems and some with an LMS provider. Clarify **who determines purposes, who stores data, who receives requests, contracts, and respective obligations**. Do not simply mark accounts `inactive` and assume deletion, nor let HR delete personal content beyond authority.

### 31.3. Multi-Author Collaborative Content

A group assignment may contain contributions from A and B. A's request may require assessing **removing A's contribution, separating identifiers, restricting view access, or other solutions** depending on basis and third-party rights. Deleting everything may harm B and activity integrity.

### 31.4. Incidental Third Parties

Screenshots, video recordings, or PDFs may contain others' data. Systems need minimization workflows and consideration of indirect sources; **the uploader does not automatically hold authority to represent everyone in the file**.

### 31.5. Compromised Accounts

If indicators suggest an attacker is requesting deletion of a victim's data, step up verification and protect data from unauthorized destruction. However, anti-fraud checks **must not become an arbitrary barrier blocking legitimate users**.

### 31.6. Active Disputes or Legal Holds

Analyze which data must be retained, exception conditions, and timelines; consider isolating it from operational systems rather than leaving broad access open. Once the hold ends, process **the pending backlog**.

## 32. End-to-End Testing for the Right to Erasure

| Test Case | Expected Outcome |
| --- | --- |
| Authenticated learner submits request for self. | Intaken and milestones recorded accurately; not prematurely marked deleted. |
| Unverified caller tries to delete another user by ID. | No deletion; no account disclosure. |
| Representative lacks required proof under applicable rules. | Proportionate verification; no destructive execution. |
| Two people share the same name. | No erroneous deletion via name match. |
| One person holds two verified accounts. | Request scope evaluated accurately for each account. |
| One account serves two distinct purposes. | Decisions, execution, and retention are separated. |
| Withdrawal of consent for optional feature. | Appropriate flow stopped per conditions; data for other purposes not blindly destroyed. |
| Data under verified legal hold. | Only valid subset retained and access restricted. |
| Legal hold expires. | Deletion and retention re-evaluated and resumed. |
| Account closure API leaves refresh tokens alive. | Detected, fixed, and revocation verified. |
| DB deleted but search returns record. | Task not marked verified complete. |
| Cache holds stale snapshot. | Invalidation/TTL handled; out-of-scope data not returned. |
| Object storage retains old versions. | Versions and retention assessed/handled per conditions. |
| BI export contains deleted data. | Downstream task created and appropriately concluded. |
| Logs contain email and assignment body. | Purpose/retention evaluated, data minimized, no new copy created. |
| Vendor only returns HTTP 202. | Recorded as acknowledged, not verified. |
| Vendor reports input deleted but embeddings remain. | Outputs/derivatives investigated within scope. |
| User deleted but old job replays. | Tombstone/version blocks recreation. |
| Queue holds events predating new rights decision. | Current state rechecked before relevant execution. |
| Task times out and auto-retries. | Idempotency and scope remain unchanged. |
| Restore snapshot predating deletion request. | Decision reapplied before serving. |
| Backup lacks instant record-level deletion. | Conditions, retention, and recovery restrictions assessed; no false promises. |
| File contains person B's data. | B's rights not blindly deleted; scope evaluated. |
| User requests data copy before deletion. | Rights and sequencing coordinated per conditions. |
| Account closed but marketing vendor still sends. | Unstopped flow detected and remediated. |
| Policy changes while worker uses old version. | Blocked/re-evaluated before operation. |
| Audit logs full pre-deletion data. | Test catches privacy defect in logging. |
| Case closed while task lacks evidence. | Reported as backlog; completion not claimed beyond evidence. |
| Data absent from API but present in old backup. | Accurate scope reported; retention/restore controls applied per duty. |
| Deletion task for tenant A sent to tenant B by mistake. | Blocked by permissions and scope; B's data unharmed. |

### 32.1. Testing Goes Beyond HTTP Status Codes

A `200 OK` response may only mean the API accepted the request. Tests must inspect **DBs, caches, indexes, object storage, queues, vendors, audits, and resurrection paths**.

### 32.2. Use Synthetic Data, Avoid Creating Real Personal Data

Test using synthetic accounts and files modeling multi-tenant links, representatives, exceptions, and old events. Never copy real profiles into dev environments merely to test deletion.

### 32.3. Test Side Effects

Beyond confirming target data disappears, verify **no unrelated data is deleted, required records remain intact, no cross-tenant access occurs, and no unauthorized access lingers**.

## 33. KPIs/KRIs and Orchestration Dashboards

| Metric | Meaning | Must Not Infer |
| --- | --- | --- |
| New requests by type and scope | Workload and user demand. | High volume means product non-compliance. |
| Requests near/past statutory deadline | Risk of untimely response. | Internal SLA replaces statutory deadline. |
| Verified request rate | Verification stage quality. | Successful verification means request is granted. |
| Decisions with clear basis/scope | Accountability readiness. | A signature solves every technical gap. |
| Task execution vs verified | Detects execution gaps. | Executed task means all data deleted. |
| Sources without a deletion owner | Data inventory gaps. | No owner means data does not exist. |
| Unresponsive/unverified vendor tasks | Downstream coordination capability. | Vendor silence means deleted. |
| Records “resurrected” post-restore/replay | Recreation risk. | Handling primary DB alone is enough. |
| Legal holds past review cycle | Over-retention risk. | Every hold is unlawful. |
| Erroneous/out-of-scope deletions | Data destruction risk. | More deletion is always better. |
| Audit logs free of sensitive payloads | Minimization within the workflow. | Not storing payloads means no evidence. |
| Data reappearance incidents | Anti-resurrection effectiveness. | One passing test guarantees the future. |
| AI assets lacking rights/deletion lineage | AI privacy gaps. | AI outputs are always anonymous. |

### 33.1. Do Not Optimize for “Fastest Deletion” by Skipping Verification

A system that deletes rapidly yet wipes the wrong account or skips vendor checks is a failure. Measure **scope accuracy, authorization, safety, and evidence**.

### 33.2. Do Not Expose Requesters on Broad Dashboards

A wide-access dashboard must not list names/emails and sensitive reasons of requesters. Use **aggregated metrics and references**, restricting detail access by role.

## 34. Common Misconceptions

| Misconception | Why Wrong or Incomplete | Correction |
| --- | --- | --- |
| “Having a Delete account button fulfills the right to erasure.” | Button often only handles the primary account. | Assess full dataflow and legal rights. |
| “Anyone requesting deletion gets everything wiped immediately.” | Conditions/exceptions and third-party data may apply. | Analyze scope, purpose, and retention grounds. |
| “Hard-to-delete systems can reject requests.” | Technical limits do not determine legal rights. | Assess duties, design remediation, respond accurately. |
| “Soft delete = data deleted.” | Underlying records often remain accessible. | Name states accurately; enforce follow-up tasks. |
| “Dropping email achieves anonymization.” | IDs/rare attributes remain linkable. | Test re-identification and mapping sources. |
| “Deleting from primary DB means done.” | Caches, indexes, vendors, logs, backups remain. | Maintain data map and source-level tasks. |
| “HTTP 202 means deletion succeeded.” | Only acknowledges job receipt. | Wait for scoped execution/verification. |
| “Having a DPA means the vendor auto-deleted.” | A contract does not prove task execution. | Coordinate and collect appropriate evidence. |
| “No AI training means no data retained.” | Prompts, logs, embeddings, outputs may remain. | Analyze AI data lifecycle. |
| “Deleting vectors erases all traces from the model.” | Model weights and copies have limits. | Assess technical and legal specifics. |
| “Backups cannot be edited so keep forever.” | Backup lifecycles still need conditions and limits. | Enforce retention, restore gating, and reviews. |
| “Restore only needs the DB back online.” | Can resurrect deleted data. | Reconcile deletion state before serving. |
| “No verification needed since it's only deletion, not reading.” | Attackers can destroy others' data. | Enforce proportionate verification and access control. |
| “Demanding new ID papers is good verification.” | Unnecessarily collects sensitive data. | Leverage existing channels and risk level. |
| “File uploaders can delete everyone's data in the file.” | Files may involve third-party rights/data. | Assess third parties and scope. |
| “Security logs are not personal data.” | IPs/IDs/payloads can identify individuals. | Classify, minimize, and set retention. |
| “Keep legal holds forever to stay safe.” | Exceptions require basis, scope, and limits. | Review holds and release when grounds end. |
| “Deletion deadline is always X days everywhere.” | Laws and clocks vary. | Configure deadlines per verified context. |
| “Processed marketing opt-out, so delete all receipts too.” | Purposes and retention duties differ. | Separate decisions by purpose. |
| “Keep full requests in audit logs as proof.” | Creates new sensitive copies. | Use minimal metadata and controlled evidence. |
| “Just reply ‘completed’.” | Retentions, pending tasks, or limits may exist. | Respond truthfully within verified scope. |
| “Approved means no testing needed.” | Approval does not prove execution. | Verify APIs, DBs, downstream, and restores. |

## 35. Self-Check Questions

**Question 1.** Does the right to request erasure mean the right to delete every type of data everywhere instantaneously?

**Hint:** Do not assume so; conditions, scope, exceptions, and deadlines depend on applicable law.

**Question 2.** Why must a request “stop using my email for ads” be distinguished from account deletion?

**Hint:** Marketing and account operations may have different legal bases/conditions.

**Question 3.** Is setting `deleted_at` sufficient proof that all data has been deleted?

**Hint:** No. That is typically soft delete; underlying records, copies, and vendors may remain.

**Question 4.** Why must the requester be verified before deletion operations?

**Hint:** To prevent erroneous deletion, abuse, and disclosure; verification must be proportionate without over-collection.

**Question 5.** Learner A submits a file containing B's information. Can A unilaterally decide to delete all of B's data?

**Hint:** No. Analyze rights, scope, data sources, and third-party interests.

**Question 6.** A record serves three purposes, one of which has ended. What should be done?

**Hint:** Assess each purpose and source rather than blindly deleting or retaining everything.

**Question 7.** A vendor returns HTTP 202 upon receiving a deletion request. Can you report completion?

**Hint:** No. 202 typically only indicates accepted; execution/verification per responsibility is needed.

**Question 8.** Why can tombstones be useful?

**Hint:** They prevent event replays/reindexes from recreating deleted data, though markers themselves must be governed.

**Question 9.** Why does deleting from the DB not guarantee search and CDN are clean?

**Hint:** Each system maintains independent copies and cache/index lifecycles.

**Question 10.** What must be done if a backup does not support per-record deletion?

**Hint:** Assess law/conditions, retention, usage restrictions, and post-restore reapplication rather than keeping forever or making baseless instant-deletion promises.

**Question 11.** Does deleting embeddings mean a model has forgotten all influence of the data?

**Hint:** No. Model weights and training sources involve separate technical/legal issues.

**Question 12.** When a user requests both a data copy and deletion, what requires attention?

**Hint:** Coordinate rights and sequencing per conditions to avoid deleting before fulfilling the other right.

**Question 13.** Can an old email be used to delete everyone with the same name?

**Hint:** No. Locate exact subject IDs and relationships from trusted sources.

**Question 14.** Why must a legal hold have an owner and release conditions?

**Hint:** To avoid overly broad or indefinite retention and allow auditing of validly retained subsets.

**Question 15.** An account is deleted, yet an old worker keeps sending marketing emails. What went wrong?

**Hint:** Failure to halt dataflows/queues caused data or activities to be recreated/continued.

**Question 16.** When is replying “everything has been deleted” inaccurate?

**Hint:** When data is retained under exceptions, tasks remain unverified, or backups/vendors within reportable scope remain unprocessed.

**Question 17.** Why should audits not store full coursework to prove deletion?

**Hint:** It creates a new copy violating minimization; protected metadata and references are typically appropriate.

**Question 18.** Is AI inference data always anonymous because the user did not type it?

**Hint:** No. Labels attached to an individual can constitute personal data.

**Question 19.** A request arrives from a representative. What must be checked?

**Hint:** Identity, authority, and scope under law, minimizing verification data collected.

**Question 20.** Can a 10-day internal SLA be used to claim statutory compliance in every country?

**Hint:** No. Statutory deadlines and calculations depend on applicable law/context.

**Question 21.** An old full backup is restored after A was deleted. What must happen before serving users?

**Hint:** Reconcile active deletion/restriction decisions and prevent data resurrection.

**Question 22.** Why verify against erroneous deletion of others alongside verifying target deletion?

**Hint:** Deletion is destructive; other data subjects' data and rights must be protected.

**Question 23.** If a vendor cannot verify deletion for a data category, what conclusion is appropriate?

**Hint:** Record the gap and assess duties/measures rather than marking verified.

**Question 24.** When deletion is partially denied, what must be explained?

**Hint:** Scope, reasons, retention conditions, and review/appeal channels/rights under law.

## 36. Practical Checklist for Processing Deletion Requests

### A. Intake and Verification

- [ ] Request timestamp, channel, original content, and case ID recorded.
- [ ] Risk-proportionate identity/authority verification performed.
- [ ] No unnecessary sensitive documents or data collected for verification.
- [ ] Exact IDs and tenant relationships resolved; no blind name matching.
- [ ] Duplicate requests handled without dropping new scope.
- [ ] Accompanying rights identified alongside the deletion request.
- [ ] Statutory deadline and internal milestones calculated per applicable law/context.
- [ ] Clarification/verification not assumed to pause clocks without basis.

### B. Rights, Basis, and Scope

- [ ] Erasure rights/conditions determined under applicable law.
- [ ] Activities, purposes, and data classified per system.
- [ ] Consent, objection, retention expiry, and account closure distinguished.
- [ ] Retention basis and obligations evaluated separately per purpose.
- [ ] Legal holds have scope, owner, reason, review cycle, and release conditions.
- [ ] Third-party data rights/interests considered in files or group content.
- [ ] Children's, employee, or representative data evaluated where relevant.
- [ ] Technical difficulty not used as an excuse to auto-deny rights.
- [ ] Data to delete, restrict, and validly retain separated.
- [ ] Scoped decision made by an authorized party.

### C. Inventory and Execution

- [ ] Data map/lineage covers DBs, APIs, files, indexes, caches, queues, and warehouses.
- [ ] Copies checked in backups/snapshots, dev/test, and exports where relevant.
- [ ] Relevant vendors, subprocessors, or independent recipients identified.
- [ ] Every task has an owner, scope, action, status, and evidence.
- [ ] New writes and continued processing flows blocked where required by decision.
- [ ] No accidental deletion of receipts or others' data via cascades.
- [ ] Idempotency, retries, versioning, and anti-replay mechanisms in place.
- [ ] `accepted`, `executed`, and `verified` states distinguished.
- [ ] Derived data, embeddings, AI outputs, prompts, and vendor logs checked.
- [ ] Tokens, sessions, CDNs, object versioning, and indexes handled.
- [ ] Backup retention, restore gates, and relevant regions/recipients evaluated.
- [ ] HTTP 200/202 not treated as proof all copies were deleted.
- [ ] Negative tests cover other tenants, other subjects, and out-of-scope data.

### D. Evidence and Response

- [ ] Audit minimized; deleted user profiles not stored verbatim.
- [ ] Per-source verification results and truthful backlog status recorded.
- [ ] Completed items, validly retained items, and pending items distinguished.
- [ ] Appropriate notice sent regarding outcomes, exceptions, timelines, and channels where required.
- [ ] Global deletion everywhere not claimed without evidence.
- [ ] Accountability ready for complaints or appropriate audits.
- [ ] Rights records protected with restricted viewers and separate retention.
- [ ] Cases closed only under clear governance criteria, never hiding unfinished tasks.
- [ ] Reopening/escalation process exists if data reappears.
- [ ] Erroneous deletion risks or incidents investigated and remediated.

### E. Privacy by Design and System Improvement

- [ ] New data products design deletion/retention sources and tasks from the start.
- [ ] New schemas do not silently expand indefinitely retained data.
- [ ] Only necessary data collected to reduce downstream deletion complexity.
- [ ] End-to-end deletion tested with synthetic data before release.
- [ ] New vendors evaluated for rights coordination and retention/deletion capabilities.
- [ ] Periodic reviews cover logs, caches, backups, and AI pipelines.
- [ ] Restore/failover cannot resurrect resolved rights decisions.
- [ ] Every retention purpose has an owner, retention/hold rule, and end condition.
- [ ] Discovering a data source with “no known deletion method” triggers a pre-expansion finding.
- [ ] Anonymization or cryptographic erasure not used as marketing labels without verified conditions.

**This checklist is a learning and operational tool**, not a certification that erasure rights were lawfully handled in every jurisdiction or case. Specific conditions and exceptions must rest on proper assessment of applicable law.

## 37. Conclusion

**Right to erasure** is not merely an account-deletion button; it is the process of evaluating **rights, purposes, legal bases, exceptions, whose data it is, and who processes it**. A deletion request may be granted in full, granted in part, combined with processing restrictions, or denied within a justified scope—but every outcome requires **a clear decision, accurate execution, and truthful communication**.

Within the **SECURITY_DATA_PROTECTION_PRIVACY** module, handling deletion requests connects directly to **purpose limitation, collection minimization, transparency and subject rights, Privacy by Design, data sharing, vendors, retention schedules, backup/restore, incident governance, and impact assessment**. A trustworthy architecture prevents continued out-of-scope use, avoids deleting others' data, tracks every required source, verifies results, and prevents copies or old jobs from resurrecting validly erased data.

**Before confirming a deletion request is complete, ask: “Which data and purposes does the right to erasure cover, what is validly retained, which systems and recipients executed within scope, what evidence shows the data will not be recreated, and have we explained the actual outcome to the requester?”**
