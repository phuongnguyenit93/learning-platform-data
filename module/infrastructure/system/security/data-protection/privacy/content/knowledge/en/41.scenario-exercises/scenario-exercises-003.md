# Handling Account Deletion Requests

> **Chapter:** Scenario Exercises  
> **Module Context:** Protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing management, retention, data deletion, and privacy impact assessments.

## 1. Scenario: User Requests Account Deletion

A user submits a request: **"I no longer want to use this service. Please delete my account and all of my personal data."** Support staff can see the profile in the application, but the data also exists in the order system, CRM, payment gateway, email service, analytics, logs, backups, and AI providers. Some data may have to be retained under legal obligations or to handle disputes; other data only needs short-term retention.

If an employee merely deletes a row in the `users` table, the system may continue sending emails, analyzing history, keeping embeddings containing private content, or restoring data from backups. If everything is deleted without checking retention obligations, the organization may lose records needed for transactions, accounting, or valid legal claims.

**Handling an account deletion request** is the process of intaking, verifying, assessing scope and applicable conditions, locating related data, executing deletion or appropriate measures, coordinating with data recipients, verifying outcomes, and notifying the requester.

### Learning Objectives

After this exercise, learners will be able to:

1. Distinguish account closure, service cancellation, and personal data deletion requests.
2. Intake requests and verify the requester's identity and authority proportionately.
3. Accurately identify the individual, accounts, data, processing purposes, systems, and recipients in scope.
4. Distinguish data to be deleted, data retained under valid exceptions, and data requiring processing restrictions.
5. Coordinate deletion across databases, files, logs, caches, backups, analytics, vendors, and AI systems.
6. Handle queues, replicas, retries, and the risk of data recreation after deletion.
7. Verify outcomes, record evidence, and communicate results clearly.

## 2. Distinguishing Related Requests

In everyday conversation, users may use "delete account," "delete data," "stop emails," or "cancel service" interchangeably. Technically and legally, these can be distinct requests.

| Request | What the User May Want | Scope to Process |
|---|---|---|
| **Delete account** | No longer have an active account or login profile | Revoke credentials, profile, login links, and account-bound data; assess related data separately. |
| **Delete personal data** | Erase data within the scope of rights and applicable conditions | Identify data across systems, replicas, and recipients; evaluate valid exceptions. |
| **Close/cancel service** | Stop service delivery or recurring transactions | Cancel subscriptions, jobs, notifications, or usage rights; do not assume all data is deleted. |
| **Withdraw consent** | Stop consent-based processing within applicable scope | Update preference state, halt corresponding collection/sharing; assess previously processed data. |
| **Object to processing** | Stop a specific processing activity from continuing | Identify the activity, basis, conditions, and handling under applicable law. |
| **Restrict processing** | Pause certain operations while clarifying a request/dispute | Prevent use beyond permitted scope, preserve necessary data under conditions. |
| **Delete from device** | Uninstall app or clear local data | Performed on-device; does not automatically delete server records or vendor data. |

Do not force users to use exact legal terminology before intaking a request. Staff should clarify the user's intent in plain language, document the scope, and evaluate the corresponding rights.

A completed transaction may need to be retained for accounting obligations or dispute resolution. However, retaining part of an invoice does not automatically permit retaining full behavioral profiles, search history, advertising profiles, or unrelated data. Each purpose and data field must be classified.

Execution conditions, exceptions, response deadlines, and representative scope may vary by country, service type, data category, and organizational role. Privacy/Legal must confirm the current rules applicable to each request; do not apply an assumed deadline or exception as a universal rule across all markets.

## 3. End-to-End Workflow

```mermaid
flowchart TD
    A[Intake request] --> B[Record request ID and timestamp]
    B --> C[Verify identity / authority]
    C --> D{Sufficient info?}
    D -->|No| E[Contact requester]
    E --> C
    D -->|Yes| F[Identify scope and data]
    F --> G[Assess retention obligations / exceptions]
    G --> H[Plan deletion, restriction, or retention]
    H --> I[Coordinate internal systems and recipients]
    I --> J[Verify and prevent recreation]
    J --> K{Incomplete items remain?}
    K -->|Yes| L[Investigate, escalate, update]
    L --> J
    K -->|No| M[Approve, notify, and close]
```

### Seven Operational Phases

1. **Intake:** generate a request ID, record timestamp and contact channel.
2. **Verification:** confirm the sender or representative authority without collecting unnecessary documents.
3. **Scope analysis:** identify accounts, data, purposes, and storage/recipient locations.
4. **Condition assessment:** determine what gets deleted, restricted, or retained under verified exceptions.
5. **Execution:** orchestrate deletion, deactivation, de-linking, or processing restriction.
6. **Verification:** confirm outcomes, check replicas, queues, backups, and data resurrection risks.
7. **Notification and closure:** report outcome scope, exceptions, incomplete items, and contact channels.

## 4. Intaking and Logging Requests

Requests may arrive from an in-app delete account button, privacy portal, official email or web form, support phone/chat, a verified representative, or a competent authority. The workflow must recognize requests even when phrased informally, such as "remove my info" or "I want to delete my child's profile."

| Field | Purpose | Principle |
|---|---|---|
| Request ID | Track status | Random ID; do not put name/email inside the ID. |
| Received timestamp | Track workflow milestones | Standardize time, record time zone. |
| Intake channel | Identify request origin | Log channel type; no need to copy entire chat transcripts. |
| Account/reference ID | Locate exact records | Store only info needed for matching, strictly permissioned. |
| Request type | Account deletion, data erasure, restriction, withdrawal... | Multiple types may apply. |
| Requester/representative | Establish authority | Do not store full ID documents if unnecessary. |
| Initial scope | Note systems/data mentioned by user | Mark other systems as "unverified." |
| Status and owner | Coordinate work | Clear point of contact; status does not replace evidence. |

Initial acknowledgment should state that the organization received the request and its reference ID; that additional verification may be needed; the secure communication channel; and how to reach out if no response is received. Do not promise "all data will be deleted immediately" before assessing scope and applicable conditions.

## 5. Verifying Identity and Authority

Verification prevents accidentally deleting the wrong account or disclosing data to unauthorized parties. However, **over-verification** can force users to submit extra sensitive documents, creating new risks or obstructing their rights.

| Scenario | Potentially Appropriate Verification | What to Avoid |
|---|---|---|
| Logged-in user submits request from settings | Verify session, re-authenticate proportionate to risk | Demanding ID document copies in every case |
| Request arrives from registered email | Verify via linked channel if appropriate | Relying solely on sender-typed email address |
| High account-takeover risk | Designed step-up verification | Collecting unnecessary biometrics/documents |
| Representative requests child's data deletion | Verify role and authority per law/context | Assuming anyone claiming to be a parent is authorized |
| User lost access to account | Alternative support workflow matching existing data | Creating unreasonable barriers |

For children or individuals needing representation, review rules on age, decision-making capacity, representative authority, the data subject's own privacy, and permitted disclosure scope. Do not automatically send a child's entire profile to an adult merely because they know an account ID.

If verification cannot complete immediately, clearly state missing info, reason, and appropriate support options. Request only necessary supplemental info; do not mistakenly delete before confirming the right target.

## 6. Determining Data Scope

A request to "delete my account" does not mean the user knows every system storing their data. The organization must use **data inventories, data lineage, integration diagrams, and identity graphs** to locate related records.

| System Group | Data Examples | Actions to Consider |
|---|---|---|
| Identity/authentication | Login email, password hash, MFA, OAuth links, sessions, recovery tokens | Revoke credentials/sessions and process identifiers per workflow. |
| Profile/application DB | Name, address, preferences, personal profile | Delete in-scope fields/records; check relations and child tables. |
| Transactional DB | Orders, invoices, contracts, transactions | Separate deletable fields from records required under valid bases. |
| File/object storage | Avatars, uploads, scans, chat attachments | Search by owner/object ID; handle versions and metadata. |
| Search/cache | Search indexes, Redis, CDN, app caches | Invalidate and purge corresponding indexes/copies. |
| Analytics/advertising | Events, device IDs, cookies, audiences, inferred profiles | Halt new events, delete/exclude per scope and conditions. |
| Support/CRM | Tickets, chats, notes, exports | Delete/sanitize data not required to keep; restrict retained parts. |
| Logging/monitoring | IPs, request IDs, traces, crash reports, prompt logs | Apply retention, redaction, deletion, or restriction. |
| AI/ML/RAG | Datasets, embeddings, vectors, prompts/responses, model feedback | Trace lineage and assess each asset. |
| Queue/job | Pending events, retries, DLQs, batch exports | Cancel or filter so data is not recreated. |
| Backup/archive | Snapshots, backups, long-term archives | Execute deletion/overwrite or restriction workflows; do not assume vanished. |
| Vendors | Email, SMS, payment, delivery, cloud, AI, analytics | Send requests via contact/API and verify responses. |

One person may have multiple login accounts, customer IDs, device IDs, transaction IDs, support records, and representative links. Use verified internal identifiers and relationships to determine exact scope. Deleting a login email while keeping a profile-linked cookie ID may allow continued behavioral tracking. Conversely, deleting every transaction sharing a shipping address could affect other household members.

```mermaid
flowchart LR
    A[Account ID] --> B[Profile DB]
    A --> C[Orders / invoices]
    A --> D[Support / CRM]
    A --> E[Analytics IDs]
    A --> F[Uploaded files]
    E --> G[Analytics vendor]
    C --> H[Payment provider]
    C --> I[Delivery provider]
    D --> J[Support SaaS]
    A --> K[AI prompts / embeddings]
    B --> L[Search / cache / replicas]
```

Each link must identify join keys, confidence level, purpose, and scope. Do not run bulk delete queries by similar names or emails without verifying relationships.

## 7. Classifying Data: Delete, Restrict, or Retain Under Basis?

| Classification | Situation | Typical Action |
|---|---|---|
| Deletable upon request | Profile, avatar, optional data lacking ongoing purpose | Delete in systems and in-scope replicas; verify results. |
| Stop processing and schedule delete | Queued data or technical replicas requiring controlled handling | Block new processing, schedule delete/overwrite jobs per workflow. |
| Restrict access/processing | Data needed while verifying obligations/disputes | Isolate, mark restricted, permit only authorized purposes. |
| Retain under valid basis | Transaction/accounting records required by regulation | Keep exact fields and duration; restrict purpose/access. |
| Third-party data | Messages/transactions involving both sender and receiver | Evaluate parties' rights; delete/sanitize requester's portion where feasible. |
| Data not found | No records after reasonable search | Log search scope/method; do not claim deleted everywhere. |
| Inconclusive | Incomplete inventory or vendor unresponsive | Open follow-up task, state gap, and escalate. |

### 7.1. Retention Exceptions Must Be Specific

Portions of data may need to be retained to comply with legal obligations, establish or defend legal claims, resolve disputes, or other bases permitted under applicable law. Identify data categories, basis, confirming authority, permitted uses during retention, retention period or end event, who has access, and whether unrelated parts can be deleted.

Reject vague justifications like "the company might need it later" or "backups always keep everything." An exception for one field group does not justify retaining the entire account.

### 7.2. Restricting Processing During Retention

If data must be retained, you may need to block marketing, profiling, personalization, visibility to unassigned staff, syncing to analytics/AI, or further sharing. Restrictions must be enforced at APIs, workers, search, and user permissions; merely setting a UI flag is insufficient.

## 8. Executing Deletion in Internal Systems

### Reference Execution Order

1. Mark the request as processing and lock new data-creation flows for purposes being stopped.
2. Revoke sessions, refresh tokens, user API tokens, and login links per design.
3. Cancel subscriptions/recurring jobs and unnecessary notifications.
4. Identify records for immediate deletion, restriction, and retention.
5. Delete or appropriately anonymize in databases, object storage, search indexes, caches, and analytics stores.
6. Handle queues, retries, and running jobs so data is not recreated.
7. Dispatch requests to recipients and vendors.
8. Check backups/archives and retention per policy.
9. Reconcile remaining data, exceptions, and evidence.

### 8.1. Physical Deletion, Logical Deletion, and Anonymization

| Mechanism | Meaning | What to Verify |
|---|---|---|
| Physical deletion | Remove data from active storage | Replicas, backups, snapshots, and copies |
| Logical deletion/tombstone | Mark record deleted or inactive | Do other jobs ignore tombstones and read old data? |
| Access revocation | Revoke credentials or access rights | Are tokens, caches, sessions, or API keys still active? |
| De-linking | Remove identifier mapping from retained data | Can it be re-linked via keys or auxiliary data? |
| Anonymization | Process so individuals are no longer identifiable under applicable criteria | Re-identification risk via small groups/external sources |

Anonymization is not automatically equivalent to deletion if re-linking remains possible. Pseudonymization only reduces direct identification; mapping tables or linking keys still require protection.

### 8.2. Orchestration Pseudocode

```text
function processDeletionRequest(request):
    require request.status == VERIFIED
    setRequestStatus(request.id, EXECUTING)
    account = resolveAccount(request.subjectRef)
    pauseOptionalProcessing(account)
    revokeSessionsAndCredentials(account)
    cancelRecurringJobs(account)
    inventory = discoverRelatedAssets(account)
    decisions = assessEachAsset(inventory, request, legalReview)
    for asset in decisions:
        if asset.action == DELETE:
            enqueueDeletion(asset.reference, request.id)
        else if asset.action == RESTRICT:
            enforceRestrictedAccess(asset.reference)
        else if asset.action == RETAIN:
            recordRetentionBasis(asset.reference, asset.basis, asset.reviewDate)
        else:
            createInvestigationTask(asset.reference)
    sendDeletionInstructionsToApprovedRecipients(request, decisions)
    verifyInternalDeletion(request.id)
    verifyRecipientResponses(request.id)
    verifyNoRecreation(request.id)
    finalizeOnlyWhenEvidenceIsSufficient(request.id)
```

This is workflow pseudocode, not runnable production code. Real systems must enforce state checks, deduplication, authorization, partial transactions, retries, auditing, legal conditions, and resilience. Do not build a single function that blindly deletes from all tables by user ID without evaluating each data category.

## 9. Queues, Jobs, and Data Recreation Risks

A common bug is deleting database records while pending workers rewrite the profile. Marketing emails may sit in a queue; nightly batch analytics may re-ingest events; transaction webhooks may re-push profiles into CRM; sync jobs may overwrite deletion status; backup restores may resurrect records.

### Anti-Recreation Controls

1. Attach scoped, appropriately timed deletion states or suppression markers.
2. Workers check the latest status right before sending/writing, not just at enqueue time.
3. Cancel or filter events belonging to stopped purposes.
4. Use idempotency keys so repeated deletion runs do not corrupt state.
5. Sync deletion status with CRM, analytics, vendors, and receiving systems.
6. During backup restores, reconcile deletion/tombstone records before reopening the system.
7. Test retries, dead-letter queues, delayed events, and out-of-order processing.

A vendor might send old data back after the organization has deleted the account. The system must know which person/account an event belongs to, its purpose, and the request state at processing time. If it cannot be matched accurately, quarantine and investigate rather than ingesting straight into active stores.

## 10. Deleting Data at Vendors and Recipients

If the organization shared data with processors or other recipients, handling requests may require coordinating with them per law, contracts, and actual roles.

| Recipient | Data Potentially Received | Action |
|---|---|---|
| Email/SMS provider | Contact addresses, templates, delivery statuses | Stop new sends, locate/delete data via supported mechanisms. |
| Payment provider | Transaction IDs, tokenized payment info | Identify records retained under obligations; restrict other purposes. |
| Delivery provider | Recipient, shipping address, order status | Process completed order data and replicas per conditions. |
| Analytics provider | Events, device IDs, segments | Stop tracking, delete/exclude via API/contract. |
| CRM/support SaaS | Tickets, chats, notes | Delete/sanitize in-scope fields; restrict retained parts. |
| Cloud/backup provider | Files, snapshots, replicas | Execute lifecycle and retention per architecture/agreements. |
| AI/model provider | Prompts, files, vectors, feedback | Delete per supported scope; verify logs, retention, training use, and model artifacts. |

Vendor deletion requests should include a reference ID, account/vendor ID, data scope, requested action, applicable basis/agreement, authenticated channel, timestamp, owner, contractual/statutory response deadline, and evidence receipt method. Do not send full customer profiles to a vendor merely to ask whether they hold data.

An API response might only indicate the request was accepted. Distinguish `accepted/queued`, `processing`, `completed`, `partially completed`, and `rejected/failed`. Reconcile confirmation scope across products, logs, backups, and data used for the vendor's own purposes.

## 11. Backups, Archives, and Retention Periods

Backups are rarely designed for immediate per-user deletion. That does not mean requests can be ignored; define practical workflows and prevent deleted data from returning to active environments.

- **TTL/rotation:** backups expire and are overwritten on a defined schedule.
- **Deletion ledger/tombstone:** upon restore, reconcile deletion requests and reapply them before bringing the system online.
- **Selective purge:** if the platform supports deleting specific objects in archives, use a verified procedure.
- **Crypto-erasure:** in suitable architectures, destroy object/group-specific keys; assess shared keys, key backups, and recovery possibilities.
- **Restore isolation:** restore into an isolated environment; run reconciliation before serving traffic.

If backup data must await expiration cycles, the request record should document backup type, rationale, basis/workflow, retention duration or termination condition, access/use restrictions, restore reconciliation rules, and accountable owner. Do not claim crypto-erasure guarantees deletion if keys are shared or key/plaintext copies exist elsewhere.

## 12. AI/ML Data, Embeddings, and Inferred Data

If the account used an AI assistant, data may appear in prompt logs, uploaded files, vector stores, conversation memory, feedback, datasets, or model checkpoints. Deleting a CRM account does not automatically erase those.

| Component | Actions to Assess |
|---|---|
| Prompt/response logs | Search by reference ID, delete or restrict; check vendor logs. |
| Conversation history | Delete content and cached/exported copies if in scope. |
| RAG chunks/vectors | Trace document/chunk lineage, delete corresponding indexes and caches. |
| Embeddings | Identify source and version; do not assume vectors are anonymous. |
| Used datasets | Identify dataset revision, evaluate excluding records from future training. |
| Model checkpoints | Assess impact, feasibility of unlearning or retraining. |
| Outputs/feedback | Locate derived data, labels, and account-linked feedback. |

Machine unlearning aims to remove or reduce the influence of specific data in certain models. Feasibility depends on architecture, training pipelines, checkpoints, data, and verification methods. Never promise "deleting a row from training data automatically deletes it from the model." If selective deletion is impossible, ML, privacy, and legal teams must evaluate options like retiring affected checkpoints, retraining, or verified unlearning methods.

## 13. Third-Party and Shared Data

An account may contain other people's information: gift recipients, people in photos, individuals mentioned in chats, family members, or co-transactors. One subject's deletion request does not automatically authorize deleting data belonging to others or disclosing it to the requester.

Examples: a user deletes a shopping account containing orders shipped to relatives; a user deletes a chat account containing messages with others' info; a parent requests deletion of a child's account; a user requests deletion of a public review naming an employee. Each case requires separating parties' data and assessing rights, obligations, and deletable scope.

If data relates to an ongoing investigation or valid preservation obligation, evaluate conflicts between erasure rights and preservation mandates. Do not retain entire profiles indefinitely; identify necessary parts, restrict access, and set review dates.

## 14. Notifying the Requester of Outcomes

Final responses should be honest, understandable, and clearly distinguish completed portions, items not found, and parts retained or pending under valid bases.

1. Request ID and processing timestamp.
2. Confirmation of account deactivation/closure or deletion scope.
3. Deleted data categories and processed systems/recipients insofar as disclosable.
4. Retained data: categories, general reason, purpose, and retention/review condition where disclosable.
5. Incomplete items or parts pending vendor/backup, reason, and next steps.
6. Contact channels, review requests, or complaint avenues per regulations.

### Sample Mock Notification

```text
Subject: Update on your account deletion request [request ID]

Hello,

We have processed your account deletion request.

Access to your account has been disabled. Profile data and optional
data no longer needed for service purposes have been entered into our
deletion workflow within the identified scope. Relevant data recipients
have been sent corresponding processing requests.

Certain transaction records may need to be retained for periods required
under applicable obligations. This data is access-restricted and used
strictly for valid retention purposes. Certain backup copies will be
handled according to retention cycles and reconciliation controls upon
restore.

If you need clarification on the processing scope or wish to request a
review, please use the privacy support channel published in the service.

Sincerely,
Privacy Support Team
```

Use this template only when accurate to actual status. Do not state that vendors have finished if requests were only just sent; update the text to reflect exact status and the next update milestone.

## 15. Evidence and Audit Records

| Evidence | Content |
|---|---|
| Request record | Request ID, timestamps, request type, status, and owner |
| Verification record | Verification method, outcome, minimal scope; avoid storing raw ID documents unnecessarily |
| Scope assessment | Systems, data categories, identity links, and recipients checked |
| Retention decision | Retained data categories, basis, review date, and approver |
| Execution log | Job IDs, systems, processed counts/statuses, timestamps; no sensitive values logged |
| Vendor confirmation | Request ID, status, confirmed scope, and exceptions |
| Verification | Query/test results within tested operational scope |
| Exception record | Retained copies or items, rationale, and restriction controls |
| Communication | Response version, delivery timestamp, and channel |

"Delete API returned 200" only proves the endpoint responded, not that all copies were erased. "Not found in primary database" does not prove data is absent from logs, caches, vendors, or backups. "Account can no longer log in" does not prove personal data was deleted.

DSAR records themselves contain identifiers and private communications. Enforce permissions, keep verification documents out of broad-access chats/tickets, use reference IDs, set retention, and provide mechanisms to exercise rights over the request records themselves under applicable conditions.

## 16. Edge Cases and Handling Approaches

| Scenario | Analysis | Handling Approach |
|---|---|---|
| User lost access to registered email | Requires proportionate alternative verification | Controlled support workflow; avoid excessive documents |
| Order currently in transit | Account deletion may affect transaction | Separate closing service, completing/canceling order, minimal retention |
| Dispute or legal hold exists | May entail obligation to preserve specific data | Privacy/Legal defines scope, period, and use restrictions |
| Scheduled backups | Does not support immediate per-object deletion | Document exception, restrict access, TTL/rotation, and tombstones |
| Vendor unresponsive | Insufficient recipient deletion proof | Escalate per SLA/contract, update status |
| Queued events remain | Data could be recreated or sent post-deletion | Block workers, filter events, reconcile, and test retries |
| SSO-linked account | Records may be managed by another organization | Determine roles/data sources; coordinate with right party |
| Representative requests child's profile deletion | Verify authority and child's best interests | Assess under applicable law/context |
| Wants only to stop marketing | May not require full account deletion | Execute purpose-specific opt-out |
| Data entered model checkpoints | Cannot delete like a database row | Assess lineage, unlearning/retraining |
| Others' data inside chats | Multi-party rights may conflict | Separate content, delete/sanitize in-scope portion |
| Repeated duplicate requests | Can create duplicate/conflicting tasks | Idempotency, link requests, and update single case record |

## 17. Request Processing States

```mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Verifying
    Verifying --> NeedMoreInfo
    NeedMoreInfo --> Verifying
    Verifying --> Scoped
    Scoped --> LegalReview
    LegalReview --> ApprovedForExecution
    LegalReview --> PartialRetention
    LegalReview --> RejectedWithReason
    PartialRetention --> ApprovedForExecution
    ApprovedForExecution --> Executing
    Executing --> Verification
    Verification --> Executing: retry / incomplete
    Verification --> ReadyToNotify
    ReadyToNotify --> Completed
    RejectedWithReason --> Closed
    Completed --> [*]
    Closed --> [*]
```

| State | Meaning | Transition Condition |
|---|---|---|
| Received | Request received | Request ID and timestamp recorded |
| Verifying | Verifying sender/authority | Proportionate checks completed |
| NeedMoreInfo | Missing required info | Supplemental request and reason sent |
| Scoped | Data/system scope identified | Data map and recipient list ready |
| LegalReview | Assessing exceptions/bases | Decision recorded |
| Executing | Deleting/restricting/coordinating | Jobs and owners assigned |
| Verification | Post-execution verification | Per-location results and exceptions logged |
| ReadyToNotify | Sufficient basis to respond | Response text reviewed |
| Completed | Closed within applicable scope and obligations | Evidence and notification recorded |
| Closed | Closed for other reason, e.g., insufficient authority | Reason and review rights recorded |

Do not transition to `Completed` merely because profile deletion succeeded. Statuses must accurately reflect scope, involved parties, and remaining exceptions.

## 18. Comprehensive Scenario Exercises

### Scenario A — E-Commerce Account

A logged-in user submits an account deletion request. The profile has name, email, address, order history, invoices, support tickets, and analytics cookies. One order is undergoing a refund. Payment data is stored by a vendor; some logs contain user IDs and IP addresses. Backups are retained on a schedule.

**Questions:** Which verification steps are appropriate? What data can be deleted immediately vs. assessed further? Which vendors need requests? How do you stop marketing emails or analytics events from continuing? What evidence is needed before notifying completion?

**Suggested solution:** Verify the session and an appropriate confirmation step; do not require an ID document by default. Disable login, sessions, tracking, and new marketing; check refund status and invoice retention obligations. Delete profile, optional data, and data lacking ongoing purpose; separately assess invoices, transactions, logs, and tickets. Coordinate payment, email, analytics, and support using minimal reference IDs. Check queues, retries, caches, vendor responses, and backups/tombstones; respond clearly detailing deleted data and justified retained data.

### Scenario B — Child's Learning Account

A representative requests deletion of a student's account. Data includes learning profile, submissions, assignment photos, teacher notes, representative's email, AI tutor history, and document embeddings. The school also stores certain records under separate regulations.

**Questions:** What must be verified about the representative and the child's rights? Can all data be deleted in one transaction? Which AI data layers must be checked? How do you separate mandatory school records from optional data? What must the outcome notification include?

**Suggested solution:** Determine age rules, relationship/authorization, child's rights, and school-managed scope. Distinguish records required by obligation, optional app data, and third-party data. Locate prompts/responses, logs, feedback, vectors/chunks/indexes, datasets, and checkpoints; assess by technical feasibility and obligations. Restrict access to mandatory retained portions; prohibit use for marketing, profiling, or unauthorized training. Notify deleted scope, retained parts and general rationale, retention/review conditions, and contact point.

### Scenario C — Vendor Does Not Confirm Deletion

The organization deleted the account in the primary system, but the analytics vendor offers no per-user deletion API. The contract states only that the vendor has standard retention; there is no proof of how individual records are deleted.

**Questions:** Can the request be marked completed? What must be done with new outbound streams? What evidence must be requested from the vendor? When must you escalate or change architecture?

**Suggested solution:** Do not claim complete deletion at the recipient when scope and status are unknown. Halt new events or strip IDs from corresponding flows; check cookies/device IDs/server-side events. Request vendor explanation of search/delete/anonymization capabilities, retention, backups, subprocessors, and exceptions. Escalate to Privacy/Legal/vendor owner per obligations and contract; evaluate storage limits, restriction measures, or replacing the vendor if non-compliant. Inform the user honestly of completed parts and pending/exceptional parts.

## 19. Practical Exercise: Planning and Verifying Deletion

A verified user requests account deletion. Inventory reveals data in the identity DB, profile DB, CRM, object storage, queues, analytics vendor, and backups. Some transactions are within a legal retention window confirmed by Legal. There is one uploaded file and one analytics event queued for sending.

### Tasks

1. Write an ordered task list, specifying owners.
2. Classify each system as `DELETE`, `RESTRICT`, `RETAIN`, or `INVESTIGATE`.
3. Explain how to handle the queue and prevent data recreation.
4. Write pass/fail criteria for end-to-end verification.
5. Write the final response to the user including valid retention exceptions.

### Sample Action Plan

| System | Decision | Owner | Required Evidence |
|---|---|---|---|
| Identity DB | DELETE/REVOKE | Identity team | Credentials/sessions invalidated; in-scope records processed |
| Profile DB | DELETE | Product data owner | Verification query by reference ID and status |
| CRM | DELETE or RESTRICT retained parts | Support/CRM owner | API response, replica verification result |
| Object storage | DELETE | Storage owner | Object/version/metadata check |
| Queue | CANCEL/FILTER | Platform team | No events sent post-request; retries blocked |
| Analytics vendor | DELETE/OPT-OUT per scope | Vendor owner | Request ID, response, and vendor confirmation |
| Backup | RETAIN per TTL + suppression | Infrastructure owner | Retention config, deletion ledger, restore test |
| Retained transactions | RESTRICT/RETAIN | Finance + Legal | Basis, retained fields, retention period, access controls |

### Verification Criteria

- Account can no longer log in; related sessions/tokens revoked.
- No in-scope profile data remains in active stores and identified indexes/caches.
- In-scope uploaded files along with versions/metadata processed.
- Pending events canceled/filtered; worker retries do not re-send.
- Analytics vendor provides clearly scoped confirmation, or request is tracked as incomplete.
- Retained transaction parts have a basis, restricted access, and are excluded from other purposes.
- Backups handled per policy, with suppression controls upon restore.
- Evidence avoids unnecessary raw personal content.

**Fail conditions:** active credentials remain, optional records still visible, queues resend data, vendors uncoordinated, unjustified retention exceptions, or `completed` status fails to reflect remaining items.

## 20. Account Deletion Request Checklist

- [ ] Request ID, received timestamp, channel, and owner recorded.
- [ ] User intent understood: account deletion, data erasure, service cancellation, choice withdrawal, or multiple requests.
- [ ] Identity/authority verified proportionately without collecting unnecessary documents.
- [ ] Children, representatives, third-party data, and respective parties' rights considered.
- [ ] Applicable purposes, bases, and regulations identified for the request.
- [ ] Data inventory, lineage, systems, files, logs, queues, backups, and recipients checked.
- [ ] Each data category classified: delete, restrict, retain with basis, or investigate.
- [ ] Retention exceptions have specific bases, scopes, owners, periods, and access controls.
- [ ] New processing in stopped scope halted and credentials/sessions revoked.
- [ ] Deleted or restricted in internal systems, object storage, search, caches, and analytics.
- [ ] Queues, retries, webhooks, jobs, and restore procedures handled to prevent recreation.
- [ ] Requests sent and tracked with vendors/recipients per roles and agreements.
- [ ] Prompts, embeddings, vectors, datasets, and model artifacts checked if AI/ML was used.
- [ ] Backups/archives reconciled with retention and suppression.
- [ ] Verified end-to-end; HTTP 200 or profile deletion not treated as full completion.
- [ ] Requester notified honestly, noting retained/incomplete parts and valid reasons.
- [ ] Request records and evidence have access controls, retention, and minimal content.
- [ ] Authorized approver signed off closing the request per workflow.

## 21. Takeaways

**Handling an account deletion request is an end-to-end data rights workflow, not a single record-delete query.** Make intake accessible, verify proportionately, locate data across all systems and recipients, evaluate specific retention exceptions, halt new flows, execute deletion or restriction, handle queues/backups/vendors/AI, and verify before responding. Data retained under valid obligations must be limited in purpose, access, and duration; never use exceptions to keep entire profiles. Evidence must support accountability without creating a shadow personal data store. With data lineage, coordination workflows, and anti-recreation tests, organizations can fulfill subject rights consistently and maintain **Privacy by Design** through the end of the data lifecycle.
