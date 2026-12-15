# Subject-Based Deletion Across Multiple Systems

> **Chapter:** Data Deletion and Disposal  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose specification, collection minimization, transparent notice, and data subject rights to Privacy by Design, sharing, retention, deletion, and privacy impact assessments.  
> **Audience:** Backend/Data Engineers, Platform/SRE, IAM/Security, Product/Data Owners, Privacy/Legal, Rights-Request Teams, Vendor Management, and QA.  
> **Expected Outcome:** Design a workflow that **identifies the right subject → locates exact data and recipients → determines deletable scope → executes consistently across systems → prevents data resurrection → reconciles outcomes and demonstrates accountability**.

> **Scope and Caveat:** This is a technical and governance guide, not legal advice or automatic authority to delete every record of an individual. Conditions triggering erasure rights, grounds for refusal or restriction, retention obligations, response deadlines, and processor requirements must be verified by Privacy/Legal under applicable law, roles, and specific activities. Identifiers, data, configurations, and timeframes in examples are all synthetic.

## 1. The Problem: Deleting an Account Does Not Mean Deleting the Person's Data

A learner on an online learning platform requests erasure of their personal data. Support verifies the request and an engineer deletes the row in the `users` table; the account disappears from the UI. However:

- The `course_progress` table still holds learning history tied to an internal learner ID.
- The data warehouse retains raw events alongside device IDs or hashed emails.
- Search indexes and caches still store copies of the name, email, and profile content.
- A support ticket contains an image attachment and relatives' information.
- An email delivery queue still holds messages with the learner's contact details.
- Email/analytics vendors received the data and may use subprocessors.
- Old backups still contain the data and could be restored to production.
- A recommendation model retains features, embeddings, or outputs linked to the learner.

Clicking a “Delete account” button successfully does not prove completion of **subject-based deletion across multiple systems**.

### Three Distinct Questions

1. **Who is the subject and what data relates to them?** Requires identity resolution and data lineage, not just one primary key.
2. **Which data may or must be deleted/restricted, and which must be retained under valid exceptions?** Requires scoping by dataset, field, purpose, and others' rights.
3. **How far have systems progressed in execution and verification?** Requires orchestration, partial-failure handling, vendor coordination, backups, audits, and anti-resurrection controls.

### Guiding Principle

**Delete the right person, right scope, right data, and right places; never equate sending a command with completion, never delete another person's data by mistake, and never over-retain everything due to a narrow exception.**

## 2. Learning Objectives

After this lesson, you will be able to:

1. Distinguish account deletion, personal data erasure, restriction of processing, de-identification, and media sanitization.
2. Design subject/representative verification and cross-system identifier mapping, including across names, emails, pseudonymous keys, and multiple tenants.
3. Establish **deletion scopes** per purpose, dataset, record, field, third-party subjects, and valid retention conditions.
4. Build a data map spanning databases, caches, search, queues/DLQs, logs, warehouses, files, cloud, backups, SaaS, subprocessors, and derived data.
5. Orchestrate deletion/restriction tasks via durable workflows with idempotency, versioning, retries, reconciliation, and race-condition controls.
6. Handle distinctions among `DELETE_REQUESTED`, `ACKNOWLEDGED`, `EXECUTED`, `PARTIAL`, `VERIFIED`, and `EXCEPTION_APPROVED`.
7. Protect audit records without turning deletion proof into a new copy of personal data.
8. Test scenarios covering wrong person, wrong tenant, missed systems, accidental third-party deletion, restores, and replays.

## 3. Terminology: Deletion Is a Set of Decisions, Not One SQL Statement

| Term | Interpretation | What Must Not Be Assumed |
| --- | --- | --- |
| **Data subject** | Individual to whom personal data relates | Does not necessarily have an account or one global ID |
| **Erasure/deletion** | Removing personal data within an appropriate scope | One SQL `DELETE` does not erase all copies |
| **Account deletion** | Closing/removing a product usage identity | Does not prove vendor or external stores were handled |
| **Logical/soft delete** | Flagging records deleted/hidden in the app | Raw data may still exist and remain accessible |
| **Hard delete** | Removing records from a data store per its mechanics | Physical storage, snapshots, and downstream may retain copies |
| **Erasure by key destruction** | Rendering encrypted data undecipherable under suitable design | Ineffective if plaintext, key copies, or identifying metadata remain |
| **De-identification** | Reducing/removing identifying elements | Pseudonymization is not automatically anonymization |
| **Anonymization** | Processing so data is no longer personal data per standards and risk | Hashing an identifier alone is insufficient |
| **Deletion scope** | Approved list of data and actions for a subject/case | Not “delete every row matching this email” |
| **Deletion manifest** | Controlled record describing targets, tasks, and outcomes | Should not contain the full profile being deleted |
| **Deletion ledger** | Minimal metadata preventing resurrection and reconciling deletions | The ledger itself has a purpose, access rules, and retention |
| **Legal hold** | Data preservation duty under competent basis and defined scope | Does not legitimize keeping full profiles forever |
| **Downstream processor** | Party or system receiving data for processing under relevant relations | HTTP ACK does not prove all downstream copies are gone |
| **Reconciliation** | Matching plans, commands, and actual outcomes | Does not replace investigating unobservable points |

### Deletion Does Not Equal Media Sanitization

Deleting a profile in an app differs from sanitizing/destroying a drive prior to reuse or disposal. Shared storage, cloud object versioning, snapshots, and immutable stores behave differently; choose deletion/disposal approaches based on **storage model, data category, access controls, and applicable rules**, never one command everywhere.

## 4. Identify the **Subject**, Not Just the Account

One individual may appear in many forms:

- A learner creates two accounts using different emails.
- One account previously changed emails or phone numbers.
- A device held a cookie/device ID before login.
- A delivery recipient or person mentioned in a ticket has no account.
- A learner uses a school-managed account.
- A single record involves multiple subjects: buyer, recipient, guarantor, or guardian.
- A vendor holds an `external_customer_id` differing from app IDs.
- A warehouse stores only a `pseudonymous_user_ref` or separate mapping key.
- An identifier was recycled or erroneously merged in the past.

**Subject identification** means finding evidenced links between a real person, identifiers, and records—not just searching every table for the current email.

### Three Common Mistakes

**Mistake 1 — Searching only current email:** Misses history under old emails, order references, vendor IDs, and anonymous analytics IDs.

**Mistake 2 — Deleting every record matching a string:** Can erase another person's data due to non-unique local IDs, phone numbers, or names.

**Mistake 3 — Blindly merging two people into one:** An unproven identity graph causes wrongful deletion of a third party's data.

## 5. Request Intake and Authority Verification

Not every deletion instruction is typed by the user in the UI. Requests may originate from representatives, parents/guardians as applicable, legal counsel, school administrators, or retention policies.

### 5.1. Minimum Workflow

1. Log request, intake channel, and timestamp per procedure.
2. Identify **the requester**, data subject, and representation relationship.
3. Verify proportionately to risk and impacted data; do not collect ID documents indiscriminately.
4. Determine **rights and request type**: deletion, restriction, choice withdrawal, account closure, or retention.
5. Verify the scope the requester is authorized to request.
6. Route to Privacy/Legal to assess applicable conditions, duties, or exceptions.
7. Open a case with status, owner, and tracking deadlines under applicable law/procedure.
8. Never execute destructive tasks on real data before confirming required scope.

### 5.2. Verification Does Not Mean Collecting Every Document

A request from an authenticated session with consistent signals may need different checks than a request from an unknown email demanding export/erasure of someone else's profile. Select verification factors by risk, avoiding storing new ID documents unnecessarily.

### 5.3. Never Assume “School Admin Accounts Own All Learner Data”

A school may manage access, yet rights of learners, guardians, and party roles still depend on conditions and law. Verify representation relationships, scope, teachers'/others' data, and enforceable rights.

### 5.4. When Verification Fails or Remains Incomplete

Record and handle safely; never auto-delete unrelated data. Equally, never silently drop the request: maintain an owner, pending-verification state, appropriate channel for supplemental info, and deadlines per applicable rules.

## 6. Identity Resolution: Mapping One Person Across Systems

### 6.1. Common Keys

| System | Local Key | More Reliable Linkage |
| --- | --- | --- |
| Identity provider | `idp_subject` | Verified session/account link |
| Learning API | `learner_id` | Governed IDP–learner relationship |
| Billing | `billing_customer_ref` | Mapping per contract/transaction and tenant |
| Support | `support_requester_ref` | Case, actor, and entity mapping |
| Analytics | `analytics_user_ref`, `device_ref` | Reviewed event mapping with source/conditions |
| CRM | `crm_contact_id` | Audited integration-created mapping |
| Notification vendor | `recipient_id` | Subscription/recipient mapping and receiver |
| File storage | `object_key` | Verified object ownership/metadata |
| Warehouse | `subject_sk` or pseudonym | Proper lineage/crosswalk, never text guessing |

### 6.2. Mappings Have Varying Confidence Levels

- **Verified:** Link created by identity systems or authoritative business events.
- **Reasoned but needs checks:** Link via transaction/representative records or scoped crosswalks.
- **Heuristic:** Matching name, old email, shared device, or shared IP.
- **Conflicting:** One ID maps to multiple distinct people or tenants.

Never turn heuristic links into automated destructive deletes. On conflicts, set **REVIEW_REQUIRED** and re-verify.

### 6.3. A Canonical Subject Reference Needs Scope

A system-wide key like `subject_ref` is helpful, yet must carry **tenant/context, auth source, and relationships**. Never accept a client-sent `subject_ref` and wipe every table matching that string.

### 6.4. Mappings Also Have a Lifecycle

Crosswalk tables can hold sensitive person-linking data. Once a request completes, decide which mapping entries remain needed for accountability, anti-resurrection, or other duties, and govern access and retention of that table itself.

## 7. Tenant Isolation and Preventing Cross-Person Deletion

In multi-tenant SaaS, systems often use local IDs like `learner_id=1042`. Two different schools can easily share the same numeric ID. Deleting by ID alone is dangerous.

### Invariants to Protect

1. **Requester → subject:** Over which subject does the requester hold authority?
2. **Subject → tenant:** Within which tenant/context relationship does the subject sit?
3. **Record → subject:** In what role does the record relate to the subject?
4. **Record → tenant:** To which tenant, course, and source does the data belong?
5. **Operation → scope:** Should fields or rows be deleted, or processing restricted?
6. **Downstream → same scope:** Does the vendor ID map to the exact same person and tenant?

### Unsafe Example

~~~sql
-- DO NOT USE: learner_id may collide across tenants, and legal scope is unchecked.
DELETE FROM course_progress WHERE learner_id = 1042;
~~~

### Safer Mental Model

~~~text
trusted_case
  └─ verified_subject
     └─ authorized_tenant/context
        └─ dataset-specific record mappings
           └─ approved field/row operation
              └─ scoped deletion at each destination
~~~

Even when queries filter by `tenant_id`, **still verify the data matches the deletion decision scope**, rather than relying solely on service-account DB grants.

### Mandatory Test

Create two synthetic tenants sharing the same `learner_id`; an approved case in tenant A must delete zero records in tenant B. Verify across search indexes, warehouses, and vendors—not just the primary DB.

## 8. One Person's Data May Reside in Shared Records

Learner A's support ticket mentions Learner B. A's order holds recipient C's address. A classroom chat involves hundreds of participants.

### Options to Review

| Data Structure | Issue | Handling Direction to Review |
| --- | --- | --- |
| Single-subject owned record | Scope clearly definable | Delete by record/field under valid constraints |
| Record with buyer + recipient | Deleting A may harm C's rights/duties | Split fields, keep justified parts, restrict excess |
| Ticket with free-text about third party | Cannot delete by single ID | Controlled redaction / manual review |
| Shared classroom conversation | One message spans many users | Weigh rights and duties per party; case-specific solution |
| Attachment with multi-person ID docs | Metadata misses full content | Locate within feasible scope and review |
| Small-group aggregate | Partial deletion may enable inference | Assess identifiability / recomputation feasibility |

### Avoid “Delete the Whole Table to Be Safe”

One person's request does not grant authority to destroy others' valid information. Conversely, another person's presence in a record does not allow retaining all of the requester's data. Provide **partial deletion, masking, record splitting, or access restriction** matching authorized decisions.

## 9. Subject-Centric Data Inventory: From Data Inventory to Data Lineage

**Data inventory** answers where data is stored. **Data lineage** shows how records originate, get copied, transformed, joined, turned into features, or sent to recipients. Subject deletion requires both.

### Nine Commonly Missed Destinations

1. **Operational databases:** primaries, replicas, partitions, sharded DBs.
2. **Search and caches:** indexes, CDNs, session stores, distributed caches.
3. **Messages:** outboxes, event buses, queues, dead-letter queues, replay buffers.
4. **Analytics:** raw events, warehouses, data lakes, BI extracts, notebooks.
5. **Files:** images, audio, scans, object versioning, attachments, archives.
6. **Logs:** access logs, traces, error reports, support audits, client telemetry.
7. **Vendors:** CRM, notifications, analytics, cloud, AI APIs, subprocessors.
8. **Backups/DR:** snapshots, immutable backups, restored environments.
9. **Derived data:** features, embeddings, profiling scores, model artifacts, generated content.

### Metadata to Maintain in Inventory

| Field | Purpose |
| --- | --- |
| `dataset_ref` | Clear source identifier |
| `system_owner` | Accountable party for execution and verification |
| `subject_mapping_ref` | How to locate the exact person's copies |
| `tenant_scope` | Customer/organizational boundary |
| `purpose_ids` | Usage purposes and conditions |
| `retention_policy_ref` | Timelines and exceptions |
| `deletion_capability` | Field, record, partition, key, redaction, restriction |
| `downstream_refs` | Recipients / replication points |
| `backup_restore_ref` | Recovery impacts |
| `verification_method` | How execution is proven |
| `known_limitations` | Unobservable or non-directly-deletable points |

Never store raw PII in inventory tables for “easy tracing.” Use controlled reference IDs with access restrictions.

## 10. Dataflow Diagram for a Synthetic Subject

~~~mermaid
flowchart LR
    U["Subject / representative"] --> CASE["DSAR case + identity verification"]
    CASE --> RES["Trusted subject resolver"]
    RES --> MAP["Subject + data lineage map"]
    MAP --> DB[("Operational DB")]
    MAP --> IDX[("Search / cache")]
    MAP --> EV["Queue / DLQ"]
    MAP --> WH[("Warehouse / lake")]
    MAP --> FS["File / object storage"]
    MAP --> LOG[("Logs / telemetry")]
    MAP --> AI["Features / AI artifacts"]
    MAP --> VEN["Vendor / subprocessor"]
    MAP --> BK[("Backup / restore")]
    CASE --> POL["Purpose, retention, legal holds"]
    POL --> DEC["Approved deletion scope"]
    DEC --> ORC["Deletion orchestrator"]
    ORC --> DB
    ORC --> IDX
    ORC --> EV
    ORC --> WH
    ORC --> FS
    ORC --> LOG
    ORC --> AI
    ORC --> VEN
    ORC --> BK
    ORC --> AUD["Per-system outcomes + reconciliation"]
~~~

**The diagram illustrates flows to examine, not an assertion that every system supports instant individual deletion.** For backups, immutable logs, or data distributed to independent controllers, approaches vary; decide per scope, technology, and applicable law.

## 11. Deletion Decisions: Purpose, Rights, Retention, and Holding Duties

The word “delete” in a request cannot replace scoping which data gets erased. An email field may serve account login, course alerts, and marketing; a transaction record may need retention under a separate duty. Workflows must separate **the right to use data for each purpose** from **the ability to retain strictly necessary data**.

### Illustrative Decision Matrix

| Data Category | Scenario | Decision to Assess |
| --- | --- | --- |
| Closed account | No longer needs authentication | Delete account-only info if no other retention grounds exist |
| Marketing audience | User withdraws choice in consent-based activity | Stop new processing; handle copies per purpose and applicable conditions |
| Transaction receipts | Valid recordkeeping duty exists | Retain mandatory subset, protect it, and block ended purposes |
| Disputed ticket | Approved hold/exception exists | Preserve exact scope, restrict access, and review upon hold release |
| Raw clickstream | No longer needed for functionality | Delete or transform per approved rules, including copies |
| Security logs | Still needed under appropriate security policy | Keep necessary metadata, drop excess raw payloads |
| Data involving others | Shared record | Delete/edit requester fields within limits of others' rights |
| Independent controller vendor | Recipient has independent purposes | Assess relationship and coordination; do not assume command authority to erase |

### Do Not Pick One Answer for the Whole Profile

Decisions may be a combination:

- **DELETE:** remove deletable and required data.
- **RESTRICT:** limit access or processing while resolving exceptions/conditions.
- **REDACT:** strip fields related to the target person from multi-subject records.
- **RETAIN_SCOPED:** keep justified subsets with clear purpose/access bounds.
- **REVIEW_REQUIRED:** insufficient evidence on identity, rights, or obligations.
- **NOT_APPLICABLE:** dataset holds no data for the verified subject in scope.

**Never use NOT_APPLICABLE to hide unsearched data.** When mappings are unknown or logs cannot verify, use `UNVERIFIED` or `REVIEW_REQUIRED`.

## 12. Subject-Requested Erasure Differs from Scheduled Retention Deletion

| Dimension | Rights-Based Erasure | Retention-Based Deletion |
| --- | --- | --- |
| Trigger | Intaken, verified, and assessed request | Policy rule by purpose, time, or event |
| Subject | Involves requester/representative and rights review | Record/dataset hits expiry per policy |
| Decision | May involve specific conditions/exceptions | Based on duration/end condition/holds |
| Scope | Request's subject and data categories | Datasets/fields by purpose |
| Workflow | Case, response, statutory deadlines | Scheduler, job, drift monitor |
| Evidence | Case outcomes and downstream coordination | Rule/version, execution, and reconciliation |
| Primary risk | Deleting wrong person or missing someone | Over-retention or premature deletion |

### What Should Be Shared?

Both can share **data inventory, subject resolver, deletion adapters, policy engine, audit, reconciliation, and restore guards**. However, never build a single “delete subject everywhere” button lacking rights/exception decisions.

### Account Closure Does Not Automatically Equal a Data Erasure Request

A “Close Account” product feature may carry distinct notices and terms. Do not assume users agreed to destroy every certificate, transaction, or mandatory record; conversely, never let account closure only wipe the UI while neglecting ended-purpose lifecycles.

## 13. Legal Holds, Retention Exceptions, and Avoiding Over-Deletion

A `legal_hold` reflects a preservation duty for a dispute or valid obligation, yet must be **a justified, scoped, owned, time-bounded, and reviewable decision**. It is never a “keep all data forever” flag.

### Attributes Required in a Hold Registry

| Attribute | Explanation |
| --- | --- |
| `hold_ref` | Non-disclosing reference ID |
| `basis/reason` | Reason verified by authorized party |
| `scope` | Subject, case, dataset, field, time range |
| `owner/approver` | Accountable party |
| `effective_at` | Effective timestamp |
| `release_condition` | Release/review criterion |
| `permitted_use` | Purposes still allowed during hold |
| `access_controls` | Permission and storage limits |
| `review_state` | Active, needs review, or released |

### When a Hold Applies

Do not destructively delete validly preserved data. However, **never keep marketing or exporting data merely because the record is kept**. Isolate preserved data from ended activities.

### When a Hold Is Released

Re-run retention and rights evaluations for that scope. If no retention ground remains, feed the data into appropriate disposal workflows; never turn release into `KEEP_FOREVER`.

### When Hold Status Cannot Be Verified

Systems must neither blindly destroy potentially preservable data nor treat a hold-service outage as permission to keep using all purposes. **Restrict processing, temporarily hold minimal scope, open a review with owner and escalation**, and bound duration/necessity under authorized decisions.

## 14. Deletion, Restriction, Anonymization, and Disposal Mechanisms

### 14.1. Physical/Logical Deletion

In databases, `DELETE` removes rows from query structures, yet pages, WAL/redo logs, replicas, or backups may persist until platform storage management runs. Understand **real engine and copy semantics**.

### 14.2. Soft Delete

A `deleted_at` field changes visibility or query logic only if all read paths honor it. Admins, reports, or exports might still read it. Soft delete can be a useful intermediate state, never self-proving full deletion.

### 14.3. Redaction

In tickets or multi-person records, names/emails/attachments tied to a specific subject may need removal while keeping the rest for others. Redaction must check originals, copies, caches, search, and inference from remaining context.

### 14.4. Crypto-Erasure

Destroying keys renders encrypted data unreadable when **keys are well-isolated, no key copies or useful plaintext linger, all copies use that key, and no recovery path exists**. If multiple subjects share one key or vendors hold plaintext, this method fails single-person deletion.

### 14.5. Anonymization

The goal is ensuring individuals are no longer identifiable per applicable criteria/risk. Dropping `email`, hashing `user_id`, or deleting primary mappings does not prove this; inspect quasi-identifiers, auxiliary data, and re-identification risk.

### 14.6. Media Sanitization

Drives, old hardware, tapes, physical volumes, or repurposed environments require sanitization/disposal matching risk/sensitivity with evidence as needed. This is **a distinct layer** from deleting one subject in a multi-user database.

### Choosing Measures by Goal

| Scenario | Measure to Consider | Verification |
| --- | --- | --- |
| Single-subject row | Scoped row delete + downstream propagation | Absent in relevant queries/indexes |
| Multi-subject record | Field-level redaction or restructuring | Others' data validly preserved |
| Data restricted under hold | Restrict + deny secondary use | Access rights and purposes blocked |
| Analytics truly de-identifiable | Anonymization after assessment | Re-identification risk review |
| Backups encrypted with dedicated keys | Crypto-erasure when architecture guarantees | Key/copy governance and restore tests |
| End-of-life hardware | Appropriate sanitization/disposal | Media disposal records |

## 15. Request Processing Lifecycle: From Intake to Verification

A multi-system workflow needs clear stages and unambiguous states:

1. **RECEIVED:** log request and deadlines per applicable rules.
2. **IDENTITY_VERIFICATION:** verify subject or representative.
3. **SCOPE_DISCOVERY:** identify relevant systems, identifiers, and copies.
4. **POLICY_REVIEW:** review rights, purposes, retention, holds, others' data, and exceptions.
5. **APPROVED_PLAN:** generate versioned deletion manifest per destination/operation.
6. **RESTRICT_PROCESSING:** block disallowed usage/exports promptly when needed.
7. **EXECUTING:** dispatch tasks, track per-destination status, idempotent retries.
8. **RECONCILING:** reconcile internal and recipient outcomes; handle PARTIAL/UNVERIFIED.
9. **RESPONSE_REVIEW:** finalize reportable outcomes, exceptions, and open items.
10. **CASE_CLOSED:** close only under approved completion criteria, not just because the last job returned 200.

### States That Must Not Be Equated

| State | Proves | Does Not Automatically Prove |
| --- | --- | --- |
| `RECEIVED` | Case intaken | Subject verified |
| `APPROVED_PLAN` | Scope decided | Data deleted |
| `COMMAND_SENT` | Command sent to adapter/vendor | Recipient executed |
| `ACKNOWLEDGED` | Recipient accepted command | All copies deleted |
| `EXECUTED` | Task reported run at specific target | Completed elsewhere |
| `PARTIAL` | Some targets succeeded, others did not | Whole case complete |
| `EXCEPTION_APPROVED` | Subset retained per specific decision | All data uses remain allowed |
| `VERIFIED` | Reconciled against criteria for defined scope | Zero unknown copies exist worldwide |

## 16. Reference Architecture: Cross-System Orchestration

~~~mermaid
flowchart TD
    IN["DSAR intake / retention trigger"] --> AUTH["Identity & scope verification"]
    AUTH --> POLICY["Purpose / rights / hold decision"]
    POLICY --> PLAN["Versioned deletion manifest"]
    PLAN --> ORC["Durable orchestrator"]
    ORC --> DB["DB adapter"]
    ORC --> CACHE["Cache / search adapter"]
    ORC --> WH["Warehouse / data lake adapter"]
    ORC --> Q["Queue / stream controls"]
    ORC --> FS["File / object adapter"]
    ORC --> V["Vendor operation"]
    ORC --> BK["Backup restore guard"]
    ORC --> ML["Derived data / ML review"]
    DB --> R["Per-destination status"]
    CACHE --> R
    WH --> R
    Q --> R
    FS --> R
    V --> R
    BK --> R
    ML --> R
    R --> REC["Reconciliation + evidence"]
    REC --> RESP["Case owner / response"]
    REC -.-> ORC
~~~

### Separation Between Control Plane and Data Plane

- **Control plane:** rules, cases, rights, target lists, statuses, evidence, and decisions.
- **Data plane:** where data is actually read/written/deleted, including vendors, caches, logs, and backups.

**Never build a `DELETE_ALL` button with admin rights across all storage.** The orchestrator dispatches scoped commands to least-privilege adapters, each verifying targets and reporting outcomes.

### No Unified Distributed Transaction Across All Vendors

A DB may commit within a transaction; an email provider responds asynchronously; backups expire only on snapshot lifecycles. Design a **durable saga/workflow supporting partial failures and reconciliation** rather than assuming one ACID transaction covers all.

## 17. Deletion Manifest: Immutable Versioned Plan

Before executing, generate a manifest describing **what is authorized for handling**, not a raw PII dump.

| Field | Purpose |
| --- | --- |
| `case_ref` | Authorized case ID |
| `verified_subject_ref` | Verified subject within scope |
| `tenant/context_ref` | Tenant boundaries and relationships |
| `policy_decision_ref` | Versioned rights/exception decision |
| `manifest_version` | Prevents silent mid-workflow scope drift |
| `destination_ref` | Specific system or vendor |
| `dataset_ref/record_mapping_ref` | Verifiable targets |
| `operation` | `DELETE`, `REDACT`, `RESTRICT`, `RETAIN_SCOPED`, `REVIEW` |
| `allowed_fields/record_scope` | Constrains the operation |
| `hold/exception_ref` | Reason for scoped retention |
| `adapter_ref` | Execution component with owner |
| `deadline/priority` | Per workflow and applicable law |
| `idempotency_ref` | Prevents duplicate execution |
| `status/evidence_ref` | Distinguishes `ACK`, `EXECUTED`, `VERIFIED` |

### `subject_ref` Alone Is Insufficient

If a manifest holds only `subject_id` and `delete=true`, an over-privileged worker can over-delete. Each adapter must receive authorized **tenant, dataset, record mapping, operation, fields, and policy version**.

### Manifests Can Still Contain Linkable Information

Even with references only, manifests can link back to people. Protect via IAM, appropriate encryption, restricted viewers, audits, and separate retention. Do not keep identifying linkage codes forever merely to simplify replay protection.

## 18. Durable Workflow: Prepare, Execute, and Verify

### Three-Phase Flow

**Prepare:** verify identity, subject graph, data, and rights; build plan; optionally dry-run metadata stats for high-risk tasks.

**Execute:** dispatch tasks to exact adapters with unique operation IDs, per-target status, bounded retries, and monitoring.

**Verify:** check outcomes within observable scope, record exceptions and open items, and flag escalations or subject notifications.

### Why a Durable Workflow Is Essential

If a process deletes from the DB then crashes before calling a vendor, the system may forget to call the vendor. Persist workflow state durably beforehand or couple with transaction/outbox where possible so restarts never drop work.

### Saga Instead of All-or-Nothing

Deletions cannot always be rolled back like payment transactions: destroyed files or vendor purges may be unrecoverable. Clearly mark **irreversible steps**, pre-execution approvals, previews, scopes, failure strategies, and per-step outcomes.

### Idempotency and Retry Limits

Duplicate deletion commands must cause no unintended side effects; one person's deletion command must never turn into another's on key collision. Bind retries to **case, destination, tenant, resource/operation, and version**, avoiding unmonitored infinite retries.

## 19. Tombstones and Deletion Ledgers: Preventing Data Resurrection

A **tombstone** signals that an item/object was deleted or must not be restored as before. A **deletion ledger** stores minimal state per subject/dataset/version to prevent old events, replicas, or backups from bringing data back.

### Why Are They Needed?

1. CDC jobs may replay old `INSERT`s post-deletion.
2. Offline mobile clients may sync profiles from stale caches.
3. Warehouse jobs may backfill from historical snapshots.
4. DR restores may bring back deleted records.
5. Vendor callbacks may update a decommissioned profile.

### Tombstones Need Scope and Version

A global tombstone on `email=abc@example.test` can collide if another person reuses that address. Bind **verified subject, tenant/context, data version, purpose, and source** per architecture; never use bare email/phone as tombstone keys.

### Upon Valid Re-Registration

A person may create a new account later. Distinguish **deleted old data** from **new data with its own activity/processing conditions**, avoiding tombstones permanently blocking future interactions. Define policies for re-registration, versioning, and ledger retention.

### Do Not Turn Ledgers into Hidden Profiles

Ledgers should keep only minimal metadata/keys needed to block resurrection within approved scope and timeframe. Restrict access, encrypt, control lookups; if using hashed identifiers, remember deterministic hashes can remain personal data.

## 20. Race Conditions and TOCTOU Between Verification and Deletion

**Time-of-check to time-of-use (TOCTOU)**: a decision is made at one moment, while execution happens after data state, mappings, legal holds, or rights have changed.

### Examples

- 09:00, case approved to delete data under an old account.
- 09:10, a valid legal hold applies to a specific receipt.
- 09:30, worker runs on an outdated manifest and deletes the receipt without checking new state.

Or another variant:

- Account A is deleted, yet a delayed queue event recreates the old CRM contact.
- A retention job and a DSAR worker act on the same record simultaneously, causing errors or out-of-scope deletion.
- External ID mapping shifts during an account merge.

### Controls

1. Version all policies, holds, subject mappings, and manifests.
2. Revalidate mutable conditions **close to the side effect**.
3. Use optimistic concurrency/transactions, locks, or compare-and-set appropriately.
4. Partition idempotency by case–destination–operation–subject/version.
5. Ensure CDC/ETL consumers apply tombstones/versions before replay.
6. For irreversible actions, apply guardrails and reviews on high-risk scopes.
7. On conflicts, transition to `REVIEW_REQUIRED` or restrict rather than deleting blindly.

### Rechecks Cannot Just Be an `if` at Job Start

A check at worker startup does not guarantee conditions hold while calling 20 vendors and 12 tables. Sound design needs workflow states, transactions, version binding, and per-adapter rechecks.

## 21. Deletion in Relational Databases: Keys, Relations, and Transactions

In PostgreSQL, MySQL, or SQL Server, data may sit in business tables, auxiliary tables, materialized views, replicas, audit trails, and tenant partitions. Build delete commands **from authoritative mappings**.

### 21.1. Before Deleting

1. Verify subject and tenant from the case, not caller-supplied parameters.
2. Fetch record IDs within the approved scope.
3. Map foreign keys, cascades, triggers, and stored procedures.
4. Check shared records or items preserved under obligations.
5. Check holds, policy versions, and concurrency right before execution.
6. Use a role with minimum necessary grants on the target tables, tenant, and operation.
7. Prepare minimal reference counts/IDs as evidence without dumping raw PII.
8. Set transactions/locks and bounded retry controls.

### 21.2. Cascading Delete: Helpful Yet Dangerous

`ON DELETE CASCADE` cleanly removes child records matching relations, yet can also wipe records valuable to others or separate duties. Never assume foreign keys equal legally deletable business scope.

### 21.3. Row Deletion vs. Field Redaction

In shared records, updating one field or splitting data may be needed. For example, an order holds the recipient's phone and buyer's transaction info; wiping the entire order via one person's phone number is unreasonable without explicit decision.

### 21.4. Replicas, WALs, and Storage Semantics

A committed primary transaction replicates, yet WAL/redo logs, snapshots, or backups persist until their lifecycles expire. Distinguish **absent from live queries** from **handled across every storage layer**.

### 21.5. Safe Verification

Use scoped count or existence queries with proper privileges post-commit; reconcile with other adapters. Never log full deleted rows as “proof”; protected group counts and metadata are more appropriate.

## 22. Deletion in NoSQL, Key-Value, Document, and Graph Databases

### 22.1. Document Stores

A document may embed arrays of recipients or nested objects. Deleting the whole document by owner ID can wipe data retained for others; updating nested fields may leave prior versions retaining old values.

### 22.2. Key-Value / Caches

Keys may embed identifiers like `tenant:learner:progress`, yet wildcard commands must never be built from arbitrary input. Maintain controlled key indexes/registries or mappings. Expiring via cache TTL alone does not stop **stale reads while cached**, and other tasks might refresh TTLs.

### 22.3. Graph Databases

A user node links to classes, instructors, and peers. Blindly deleting a node and all edges can break valid relationships or others' data. Define clearly which nodes/edges belong to the requester, which are shared entities, and which links need redaction.

### 22.4. Eventual Consistency

A deletion API may return success before all replicas/indexes converge. Track **lag, consistency contracts, verification windows, interim states, and potentially stale read paths**. Never mark `VERIFIED` from a single node's response.

### 22.5. Tombstone Lifecycles

Some NoSQL stores rely on tombstones and compaction for deletes. Assess grace periods, repairs, TTLs, and zombie-data risks from stale replicas; configure to align with protection and operational needs rather than purging tombstones prematurely just to save disk.

## 23. Search Indexes, Caches, CDNs, and Read Projections

A profile deleted from the primary DB yet still surfacing names, photos, or snippets in search continues to expose data.

### Checklist of Locations

| Location | Potential Residual Data | Handling |
| --- | --- | --- |
| Search index | Documents, tokens, snippets, suggestions | Delete/update via doc mapping and confirm refresh |
| Query cache | Stale API/search results | Invalidate by scoped key/version |
| CDN/edge cache | Images, profile pages, thumbnails | Purge exact objects/URLs and check TTLs |
| Browser/mobile cache | Offline records, local storage | Client refresh/invalidation mechanisms where feasible |
| Session store | Emails, profile claims, access tokens | Revoke/expire and refresh authorization |
| Materialized views | Aggregations with subject IDs | Recompute/update/partition handling |

### Do Not Trust TTL Alone

When a purpose ends or deletion takes effect, serving stale cache data simply because a long TTL remains is inappropriate. Support immediate invalidation or blocking at the access layer under reviewed obligations.

### Verify via Real Read Paths

Test via standard endpoints/APIs/search and authorized read paths, not just checking a 200 on the delete API. Avoid testing directly against real out-of-scope user data.

### A Cache Miss Is Not Permanent Proof

Systems may repopulate caches from warehouses/backups or old jobs. Verify producers and deletion ledgers/versions prevent creating new copies.

## 24. Data Warehouses, Data Lakes, ETL, and BI Exports

In analytics, one individual may appear under `learner_sk`, `account_id`, cookies, device IDs, historical emails, `session_ref`, and aggregate tables.

### 24.1. Raw and Derived Data

| Layer | Examples | Deletion Questions |
| --- | --- | --- |
| Raw landing | Unnormalized JSON events | How can subjects be identified? |
| Bronze | Parsed events still holding raw fields | Which records/partitions/files to delete? |
| Silver | Joined and normalized tables | How are subjects and derived keys mapped? |
| Gold | Aggregates/dashboards | Does personal data or inference risk remain? |
| BI extracts | CSVs, notebooks, workbooks, emailed reports | Who holds copies and for how long? |
| Historical snapshots | Time travel, versioned tables, CDC | How long can old versions be recovered? |

### 24.2. Partition Deletion Is Not Always Subject Deletion

Dropping a daily partition can wipe thousands of unrelated users. Conversely, deleting a row in a live table may leave underlying files/versions in object storage intact. Understand storage models and rewrite/compaction/vacuum mechanics for your engine.

### 24.3. Backfills Can Resurrect Data

An ETL job reading old raw snapshots rebuilds the warehouse after the source deleted the subject. Without checking tombstones/ledgers, it re-ingests deleted info. **Deletion plans must include pipeline changes**, not just updating one target table.

### 24.4. Do Not Retain Raw Events Just Because Aggregates Are Needed

If statistical needs are met by aggregates whose identifiability has been assessed, do not keep full detailed events indefinitely. Retention/deletion rules for raw vs. aggregate data may differ, yet necessity and processing conditions must be proven.

### 24.5. External Exports

Notebooks, local CSVs, shared BI dashboards, email attachments, and downloads may escape standard data catalogs. Enforce policies preventing unmanaged copies, discover exports, handle within scope, and document limits where unverifiable instead of claiming total deletion.

## 25. Queues, Streams, Outboxes, and Dead-Letter Queues

An event queued at 09:00 may be reprocessed at 23:00. If by 10:00 a decision stopped processing or deleted a scoped subject, stale consumers can recreate copies.

### Invariant

**An old event must never override a newer decision merely because it was enqueued earlier.**

### Points to Check

- Does the producer outbox store raw PII?
- What retention, replay, and consumer groups exist on streams?
- Do pending/delayed queues hold subject messages?
- Can operators redrive dead-letter queues?
- Do consumers cache stale policies or skip current-scope checks?
- Are retries idempotent, versioned, and destination-bound?
- Do event schemas embed linkable identifiers?

### How to Handle

1. Minimize payloads before outbox writes; prefer references where contracts and pull permissions allow.
2. Carry controlled purpose, tenant, schema/version, and resource references.
3. Block producers/consumers from executing ended activities in scope.
4. Check events against deletion ledgers/subject states at side-effect boundaries.
5. Restrict/drop expired messages per appropriate policy.
6. Secure queues/DLQs like personal data stores: IAM, encryption, retention, audits.
7. Maintain safe replay playbooks disallowing blind replay without revalidation.

### How Event Sourcing Differs

In event-sourced systems, immutable history builds state. Do not claim a `DeleteUser` event erases earlier events. Evaluate payload redaction, properly engineered crypto-erasure, separating PII from immutable events, retention caps, or approved compliant designs.

### Do Not Use “Immutable Events” to Evade Accountability

Hard-to-delete architectures must be evaluated before collection begins. Restructuring events, referencing deletable stores, or other protections may be needed; technical difficulty alone is never grounds for indefinite retention.

## 26. Logs, Traces, Monitoring, and Audits

Logs may capture raw request bodies, IPs, user IDs, emails, free text, or tokens. Running deletion only on business tables leaves personal data sitting in monitoring.

### Distinguish Purposes

| Log Type | Potential Purpose | Controls |
| --- | --- | --- |
| Security audit | Detect unauthorized access, investigate | Minimal metadata, narrow access, approved retention |
| Error trace | Debug errors | No raw PII, need-based TTL |
| Product clickstream | Interaction analysis | Minimize data, purpose/choice gates |
| Data-access audit | Access accountability | Trace operations, never serialize profiles |
| DSAR workflow audit | Prove request handling | Case ref, action, outcome, exception ref |

### Do Not Fix This by Deleting All Audits

Audits may serve separate legal/compliance purposes; wiping all logs for a subject ID can destroy required accountability. Yet audits must not become **full backups of deleted profiles**. Purpose-based minimization and access control are essential.

### When Logs Cannot Be Deleted Per Subject

Some append-only logging systems support deletion only by index/partition retention. Assess data types, timeframes, and capture-time controls; minimize PII at the source, restrict access, design partitions, and manage approved lifecycles. Never promise “instant per-line log deletion” without real mechanisms.

### Deletion Jobs Must Not Re-Log Deleted Data

Never print deleted rows/JSON into debug logs, support tickets, or chats. Log scoped metadata like `case_ref`, `dataset_ref`, `operation_ref`, counts, timestamps, policy version, and status.

## 27. File/Object Storage and Attachment Data

Profile photos, call audio, PDFs, scans, support files, and receipts typically involve:

- Object keys and metadata.
- Versioning and delete markers.
- Thumbnails, previews, or OCR/embeddings.
- CDN caches and signed URLs.
- Replicas, backups, or archives.
- Links in tickets, search indexes, and BI exports.

### Deleting an Object Does Not Delete All Versions

In versioned object storage, deleting an object may only write a delete marker while prior versions persist per policy. Verify actual service features, version-delete/retention-lock permissions, and holding duties.

### Issued Links Are Also a Risk

An unexpired pre-signed URL or CDN cache may still grant access after the DB row is deleted. Check token/link revocation, cache invalidation, origin access, and actual provider capabilities.

### Multi-Person Files

An attachment may be a form with multiple signatures or a photo of two people; deleting the whole file for one requester can harm others' data. Decide on redaction, splitting, access restriction, or justified retention.

### Verification

Test with synthetic objects/keys, checking actual read paths and storage versions; check thumbnails/search/CDN/backups in scope. Never put PII-bearing paths or live links into public logs.

## 28. SaaS, Vendors, and Subprocessors: Do Not Confuse Roles

CRMs, email providers, analytics tools, helpdesks, AI SaaS, or cloud processors may store data under separate IDs and forward to subprocessors.

### Question Matrix

| Category | Questions |
| --- | --- |
| Role | Is the vendor a processor on instructions, independent controller, or mixed? |
| Contract | Are rights assistance, retention, deletion, and evidence covered per relationship? |
| Identifier | Which external ID identifies the exact person/tenant/dataset? |
| API | Does DELETE remove only contacts, or also events, activities, exports, and attachments? |
| Subprocessor | Who else holds copies, where, and who coordinates? |
| Outcome | Does the vendor return ACK, COMPLETED, or what evidence? |
| Exceptions | Are there separate retention duties or others' data involved? |
| Timelines | What schedules govern deletion and response per contract/law? |
| Offboarding | Upon contract end, is data returned/deleted and permissions/tokens revoked? |

### A DELETE API Does Not Mean “Delete Person Across All Products”

`DELETE /contacts/{id}` may delete only a workspace contact. Event logs, campaigns, attachments, training sets, or subprocessor copies may follow separate lifecycles. Check docs and contracts rather than guessing from endpoint names.

### Never Export Full Profiles for Vendors to Search

Use authorized mapped external references, scoped operations, authentication, and protected channels. Never send ID photos or full profiles to every vendor just so they can “help find matches.”

### ACK Is Not Completion

HTTP 200/202 or a receipt email is only one milestone. Cases must track **execution state, remaining copies, exceptions, and reasonable evidence**. Where end-to-end verification is impossible, mark `PARTIAL`/`UNVERIFIED` with an owner.

## 29. Backups, Disaster Recovery, and Anti-Resurrection

Backups may be immutable for a period or bundle many subjects in one snapshot. Never promise instant per-record removal across all snapshots lacking clear capability/conditions; nor use technical difficulty to keep backups forever.

### Three Separate Tracks

1. **Active environment:** scoped deletion/restriction across live systems.
2. **Backup lifecycle:** approved retention, access control, encryption, immutability settings, and expiry.
3. **Restore guard:** reapply post-snapshot decisions to avoid serving stale data again.

### A Better Restore Scenario

~~~mermaid
flowchart TD
    A["Restore snapshot"] --> B["Isolated environment<br/>no arbitrary egress"]
    B --> C["Load latest versioned<br/>deletion/choice/hold decisions"]
    C --> D["Reconcile objects and records<br/>at risk of resurrection"]
    D --> E["Reapply or restrict<br/>within valid scope"]
    E --> F["Check indexes, caches,<br/>queues, and credentials"]
    F --> G{"Negative tests pass?"}
    G -->|"No"| H["Stay isolated, investigate"]
    G -->|"Yes"| I["Reopen service under control"]
~~~

### Additional Hazard

Restoring old IAM, token, or policy snapshots can resurrect **revoked access rights**. Guard not only data, but also identities, vendor routes, event queues, and purpose configs.

### Limited Backup Evidence

Document backup retention policies, snapshot inventories, protection states, expiry schedules, and restore tests; do not claim physical destruction of all copies if providers offer no verification. Assess and disclose such limits per applicable rules.

## 30. Derived Data, Feature Stores, Embeddings, and AI Models

Pipelines may compute recommendation scores, generate embeddings, fine-tune models, or summarize tickets from learner data. Deleting source data does not make all derivatives non-personal.

### Classification by Identifiability and Role

| Artifact | Example | Issues to Review |
| --- | --- | --- |
| Subject-linked features | `learner_ref → dropout_score` | Delete/restrict via subject mapping |
| Embeddings | Vectors from tickets or profiles | May link back or infer source info |
| Model predictions | Scores stored in CRM | Derived personal data still in use |
| Fine-tuned models | Models trained on multiple profiles | Memorization/reproduction risk; retrain/unlearning options |
| Prompt/completion logs | Raw chat/support text | Retention, vendors, and subprocessors |
| Evaluation datasets | Test samples | Real or synthetic data; who has access? |
| Aggregates/reports | Group rates | Inference risk from small cohorts |

### Do Not Claim “Machine Unlearning” via One API Call

Unlearning, retraining, or purging feature/model artifacts carry varying conditions and limits. Assess **legal scope, identifiability, feasibility, and evidence**, rather than claiming deleting a feature-store row erases what a model learned.

### Risk-Reduction Principles

1. Avoid feeding excess PII into training/prompts upfront.
2. Decouple identity mappings from features where suitable.
3. Track lineage from sources to features/models/versions.
4. Establish policies for training logs, checkpoints, inputs/outputs, and retention.
5. Assess rights and duties when models cannot support direct per-user removal.
6. Restrict data usage after scoped deletion/restriction decisions.
7. Explicitly note unverifiable points, owners, and compensating controls.

## 31. Privacy-Preserving Evidence: Proving Correctly Without Keeping Deleted Data

Organizations need evidence proving intake and rights handling. Yet if “deletion proof” stores all pre-deletion data, it becomes a **new personal data copy**.

### 31.1. Minimal Outcome Record

| Field | Illustrative Value | Misuse Risk |
| --- | --- | --- |
| `case_ref` | `case-demo-301` | Linkable to person; must protect |
| `destination_ref` | `progress-db` | Do not expose sensitive DB/endpoints publicly |
| `dataset_ref` | `DS-COURSE-PROGRESS` | No raw records |
| `manifest_version` | `v4` | Proves which policy applied |
| `operation` | `DELETE_SCOPED` | Distinguishes delete/redact/restrict |
| `attempt_ref` | `op-demo-13` | Idempotency tracing |
| `outcome` | `EXECUTED`, `PARTIAL`, `VERIFIED` | Never promote state without evidence |
| `affected_count` | Controlled count | Very small counts may need restricted access |
| `executed_at` | Trusted source timestamp | Do not auto-infer legal deadlines from this |
| `policy_ref` | `purpose-review-v4` | Allows revisiting if policy changes |
| `evidence_ref` | Permissioned report/trace ID | Never embed files/raw PII |
| `exception_ref` | Scoped retention reason | Never expose sensitive dispute details out of privilege |

### 31.2. Three Evidence Tiers

1. **Decision evidence:** Who approved scope/exceptions and on what basis?
2. **Execution evidence:** Which adapter ran, when, and with what outcome?
3. **Verification evidence:** Were data-plane effects tested or confirmed by vendors under contract and scope?

A successful API call may satisfy Tier 2 but not Tier 3. Never claim “no data anywhere” without complete inventory/observability.

### 31.3. Separate Controls for Ledgers/Audits

Restrict read access, govern retention, encrypt appropriately, monitor exports, enforce case-level permissions, and block Support staff from querying all deletion ledgers to reconstruct user histories.

### 31.4. Subject Rights Over Audit Data

Audits may remain personal or linkable data; retaining them requires its own purpose/basis and reviewed retention limit. Never declare audit data exempt from all rights merely because it supports auditing.

## 32. Verification vs. Absolute Proof

### 32.1. Three Verification Levels

| Level | Example | Appropriate Conclusion |
| --- | --- | --- |
| **Read-path verification** | UI/API/DB queries no longer return scoped records | Inaccessible via tested paths |
| **Storage adapter verification** | DB transaction, object version delete, warehouse compaction confirmed | Executed in inspected stores |
| **End-to-end reconciliation** | Vendors, subprocessors, queues, backup plans, and lineage reconciled | Completed within verified scope; exceptions noted |

### 32.2. Limits of Negative Evidence

Zero rows from a query does not prove records are absent elsewhere. A vendor may omit data from APIs while keeping audits or backups under contract/law. When inspection is impossible, record limits and remediation plans.

### 32.3. Verification Must Not Create New Risk

Do not re-collect profiles, pull full DB dumps, or paste PII into chats to “check if deleted.” Use verified subject references, synthetic canaries, metadata, counts, and protective methods.

### 32.4. When to Close a Case?

Determined by policy/Privacy Operations based on request scope, approved exceptions, downstream outcomes, law, and unverifiable points. If critical systems sit in `PARTIAL` unresolved, never force `VERIFIED` to pad KPIs.

## 33. Defining the Contract Between Orchestrator and Adapters

Adapters should not accept generic “delete user by email” requests, but rather a scoped and authorized **operation contract**.

### Required Inputs

| Field | Meaning |
| --- | --- |
| `operation_ref` | Idempotency and tracing for adapter |
| `case_ref/decision_ref` | Links to approved decision |
| `verified_subject_ref` | Targets exact subject |
| `tenant_ref` | Prevents cross-tenant impact |
| `destination/dataset_ref` | Restricts resource |
| `record_mapping_ref` | Trusted record list/conditions |
| `operation_type` | `DELETE`, `REDACT`, `RESTRICT`, or `KEEP_WITH_EXCEPTION` |
| `field_scope` | Protects others' data or retained duties |
| `policy/manifest_version` | Prevents stale decisions |
| `deadline/priority` | Per workflow |
| `expected_result` | Adapter semantics and verification capability |

### Required Outputs

- `ACCEPTED`: task received and queued; execution not confirmed.
- `EXECUTED`: operation ran within adapter scope.
- `PARTIAL`: partial data/path failure or unverified.
- `NOT_APPLICABLE`: no data found in verifiable scope.
- `EXCEPTION`: partially withheld due to approved retention decision.
- `REVIEW_REQUIRED`: unclear scope/mapping/policy; unsafe to delete.
- `VERIFIED`: met defined verification criteria for the adapter.

### Technical Interfaces Do Not Replace Legal Decisions

Adapters only run approved operations within technical least privilege. Never embed rules in adapters deciding “all deletion requests are allowed” or “all invoices are kept” without a policy source and accountable owner.

## 34. Sample YAML: Subject-Scoped Deletion Manifest

The illustrative file below **is not approved to process real data**. `PENDING`/`DEMO` values do not confirm rights, obligations, or technical capabilities.

~~~yaml
manifest_id: "DEL-DEMO-2026-003"
manifest_version: 1
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
module_area: "data-deletion-disposal"
request:
  case_ref: "case-demo-301"
  request_type: "ERASURE_REVIEW"
  requester_verification: "PENDING"
  representative_authority: "REVIEW_IF_APPLICABLE"
  received_at: "2026-11-30T09:00:00+07:00"
  deadline_ref: "APPROVED_CASE_POLICY_REQUIRED"
subject:
  verified_subject_ref: "subject-demo-A"
  tenant_ref: "tenant-demo-01"
  identity_mapping_ref: "trusted-subject-crosswalk"
  mapping_state: "PENDING_VERIFICATION"
  protect_other_data_subjects: true
scope_decision:
  rights_review_ref: "PENDING_PRIVACY_REVIEW"
  purpose_review_ref: "PENDING"
  retention_review_ref: "PENDING"
  legal_hold_review_ref: "PENDING"
  decision_status: "NOT_APPROVED_FOR_EXECUTION"
  allow_delete_only_after_scope_approval: true
  rule_version_binding: true
data_map:
  inventory_version_ref: "PENDING"
  required_destinations:
    - "learning-db"
    - "search-index"
    - "course-warehouse"
    - "event-queue-and-dlq"
    - "support-files"
    - "vendor-notification"
    - "backup-restore-policy"
    - "derived-feature-store"
operations:
  - destination_ref: "learning-db"
    dataset_ref: "DS-LEARNER-PROGRESS"
    tenant_scope: "verified_tenant"
    record_mapping_ref: "PENDING"
    operation_type: "DELETE_SCOPED"
    field_scope: "PENDING"
    adapter_ref: "retention-worker-db"
    idempotency_ref: "demo-db-op-301"
    status: "WAITING_FOR_APPROVAL"
  - destination_ref: "transaction-db"
    dataset_ref: "DS-TRANSACTION"
    operation_type: "RETAIN_SCOPED_IF_VALID"
    exception_ref: "PENDING_LEGAL_REVIEW"
    access_restriction_ref: "PENDING"
    status: "REVIEW_REQUIRED"
  - destination_ref: "vendor-notification"
    dataset_ref: "DS-MARKETING-AUDIENCE"
    operation_type: "DELETE_OR_RESTRICT_PER_APPROVAL"
    external_mapping_ref: "PENDING"
    delivery_state: "NOT_SENT"
    verification_ref: "PENDING"
execution_controls:
  workload_identity_ref: "svc-privacy-deletion-demo"
  least_privilege: true
  revalidate_before_side_effect: true
  use_durable_workflow: true
  bounded_retry: true
  idempotent_operations: true
  prevent_replay_and_restore_resurrection: true
  dry_run_for_high_risk_scope: true
  audit_metadata_only: true
verification:
  per_destination_outcomes_required: true
  acknowledge_not_equal_verified: true
  partial_failure_owner: "Privacy Operations"
  known_unknowns: []
approval:
  privacy_legal: "PENDING"
  data_owner: "PENDING"
  security_review: "PENDING"
  execution_authorization: "DENY"
  case_close_authorization: "DENY"
review_triggers:
  - "identity_or_tenant_mapping_changed"
  - "legal_hold_changed"
  - "new_dataset_or_recipient_discovered"
  - "vendor_result_incomplete"
  - "restore_or_replay"
  - "policy_version_changed"
~~~

### Reading the Sample Block by Block

1. `request` logs request type and verification state.
2. `subject` defines subject, tenant, and trusted-source mapping.
3. `scope_decision` holds rights, purposes, retention, and holds needing review.
4. `data_map` identifies all targets, not just the main DB.
5. `operations` specify **distinct** actions by dataset, field, and exception.
6. `execution_controls` guard against wrong deletions, duplicate runs, and resurrection.
7. `verification` mandates per-target outcomes instead of one boolean.
8. `approval` defaults to `DENY` until decided; never run the sample against production.

### What This Sample Does Not Replace

It does not replace **rights procedures**, real data inventories, legal records, vendor APIs, storage schemas, hold specifics, applicable law, or tests. When authority is unclear, never flip `execution_authorization` to `ALLOW` just to test.

## 35. TypeScript Pseudocode: Scoped Approval and Execution

This code is **pseudocode** illustrating invariants; helper functions are unimplemented, and it is not a complete production deletion system.

~~~typescript
type Operation = "DELETE" | "REDACT" | "RESTRICT" | "RETAIN_SCOPED";

type DeletionIntent = {
  caseRef: string;
  verifiedSubjectRef: string;
  tenantRef: string;
  destinationRef: string;
  datasetRef: string;
  mappingRef: string;
  fields: string[];
  operation: Operation;
  manifestVersion: number;
  idempotencyRef: string;
};

type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "REVIEW"; reason: string }
  | { kind: "BLOCK"; reason: string };

async function authorizeScopedDeletion(
  workload: VerifiedWorkloadIdentity,
  intent: DeletionIntent
): Promise<Decision> {
  if (!await verifyCaseAndActorAuthority(intent.caseRef)) {
    return { kind: "BLOCK", reason: "CASE_UNVERIFIED" };
  }

  if (!await verifyTrustedSubjectTenantMapping(intent)) {
    return { kind: "REVIEW", reason: "IDENTITY_MAPPING_UNVERIFIED" };
  }

  const manifest = await loadApprovedImmutableManifest(intent.caseRef);
  if (!manifest || manifest.version !== intent.manifestVersion) {
    return { kind: "REVIEW", reason: "MANIFEST_STALE_OR_UNAPPROVED" };
  }

  if (!await verifyWorkloadPermission(workload, intent)) {
    return { kind: "BLOCK", reason: "WORKLOAD_NOT_AUTHORIZED" };
  }
  if (!manifest.allowsExactScope(intent)) {
    return { kind: "BLOCK", reason: "OUTSIDE_APPROVED_SCOPE" };
  }

  const conditions = await checkCurrentPurposesHoldsAndRights(intent);
  if (conditions !== "SATISFIED") {
    return { kind: "REVIEW", reason: "CONDITIONS_UNVERIFIED" };
  }

  return { kind: "ALLOW", policyVersion: manifest.policyVersion };
}

async function executeDeletionStep(
  workload: VerifiedWorkloadIdentity,
  intent: DeletionIntent
) {
  let decision: Decision;
  try {
    decision = await authorizeScopedDeletion(workload, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }
  await auditDecisionMetadataOnly(intent, decision);
  if (decision.kind !== "ALLOW") {
    return { state: "NOT_EXECUTED" };
  }

  // In production, uniqueness/idempotency must be enforced durably.
  const existing = await getDurableOutcomeIfExists(intent.idempotencyRef);
  if (existing) return existing;

  // Recheck/version-bind close to execution to guard against races and new holds.
  return executeViaScopedAdapterWithVersionCheck(
    workload, intent, decision.policyVersion
  );
}
~~~

### Pre-Production Notes

- Enforce **request/manifest authenticity** and workload identity; never trust client input.
- `getDurableOutcomeIfExists` alone does not prevent two concurrent workers; use unique constraints, atomic claims, or transactions.
- Adapters must verify resource/tenant/fields from trusted sources and enforce matching DB/storage grants.
- Guard against race/TOCTOU before side effects as holds, policies, mappings, and rights change.
- Async steps need durable outbox/inbox or equivalent plus bounded retries.
- Returning `EXECUTED` is not `VERIFIED`; reconcile against storage semantics.
- Exclude full PII from workflow payloads and audits; protect references too.
- This omits full cryptography, transactions, rate limiting, error handling, lawful-review workflows, and vendor-specific implementations.

## 36. Illustrative SQL: Scoping Before Destructive Operations

Never run production SQL solely from training docs. Examples show **scope checks on synthetic data with parameters from verified sources**.

~~~sql
-- Synthetic dataset; parameters must come from an authorized manifest/case,
-- never directly from client-supplied tenant_id or subject_id.
SELECT
    progress_id,
    tenant_id,
    learner_id,
    course_id
FROM course_progress
WHERE tenant_id = :verified_tenant
  AND learner_id = :verified_learner
ORDER BY progress_id;

-- Scoped metadata preview, printing no PII fields:
SELECT COUNT(*) AS scoped_rows
FROM course_progress
WHERE tenant_id = :verified_tenant
  AND learner_id = :verified_learner;

-- Do not issue DELETE yet: check third-party relations, holds,
-- policy version, foreign keys/cascades, and downstream copies.
~~~

### Why Is No Live `DELETE` Command Provided?

A short SQL statement cannot solve identity verification, legal holds, data subject overlap, races, and replication. In practice, destructive actions require **plans, scopes, tests, least privilege, transactions, and evidence**—never ad-hoc execution on guessed emails or IDs.

### Constraining One Request Across Multiple Tenants

If the same individual interacts with two tenants, never assume authority to delete in both simply because emails match. Verify relationships, party roles, and decide scope per tenant/activity.

## 37. Per-Destination State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> REVIEW_REQUIRED: Unclear mapping, rights, or hold
    DISCOVERED --> APPROVED: Scope decided
    REVIEW_REQUIRED --> APPROVED: Review completed
    APPROVED --> QUEUED: Durable task created
    QUEUED --> EXECUTING: Adapter claims operation
    EXECUTING --> ACKNOWLEDGED: Recipient only accepted
    EXECUTING --> EXECUTED: Operation ran at target
    EXECUTING --> PARTIAL: Partial failure
    ACKNOWLEDGED --> EXECUTED: Outcome provided
    ACKNOWLEDGED --> PARTIAL: Unverifiable within scope
    PARTIAL --> QUEUED: Controlled retry or remediation
    EXECUTED --> VERIFIED: Data-plane reconciliation passed
    APPROVED --> EXCEPTION: Valid scoped retention
    VERIFIED --> [*]
    EXCEPTION --> [*]
~~~

### Aggregating Case Status from Per-Destination Outcomes

| Target 1 | Target 2 | Target 3 | Case State |
| --- | --- | --- | --- |
| `VERIFIED` | `VERIFIED` | `VERIFIED` | Eligible to assess scoped closure if no open items remain |
| `VERIFIED` | `PARTIAL` | `VERIFIED` | `PARTIAL`; Target 2 must be resolved |
| `VERIFIED` | `ACKNOWLEDGED` | `VERIFIED` | Insufficient evidence for overall `VERIFIED` |
| Valid `EXCEPTION` | `VERIFIED` | `VERIFIED` | Can conclude within scope with exception and proper notice |
| `VERIFIED` | `UNKNOWN` | `VERIFIED` | `UNVERIFIED`/`REVIEW_REQUIRED` |
| `WRONG_SUBJECT` | Any | Any | Severe incident; do not close normally |

States must reflect reality with evidence and limitation metadata. Never substitute `NOT_APPLICABLE` for `UNKNOWN` when data could not be queried.

## 38. Runbook for Partial Failures, Timeouts, and Unclear Outcomes

### 38.1. Error Categories

| Error | Example | Required Behavior |
| --- | --- | --- |
| Identity mapping conflict | One external ID maps to two subjects | Halt destructive action; route to review |
| Policy/hold unavailable | Cannot verify exceptions | Restrict out-of-scope use and escalate; do not delete blindly |
| DB permission denied | Adapter lacks dataset grant | Do not self-promote to admin; fix via permission review |
| Timeout after send | Vendor may have deleted but missed ACK | Use idempotency and check outcome; avoid out-of-scope resends |
| Partial storage failure | Index deleted, warehouse failed | Keep `PARTIAL`; retry exact target with owner |
| Payload/schema mismatch | Vendor changed API | Pause/assess contract; never dump full profiles to debug |
| Job duplicate | Two workers claim same task | Atomic claim and per-destination idempotency |
| Stale manifest | Scope was revised | Revalidate version and block stale commands |
| Restore/replay | Snapshot/event recreated data | Restore guard and apply tombstones |
| Vendor unresponsive | No verifiable status | Escalate per contract/law; mark `UNVERIFIED` |

### 38.2. Resolution Sequence

1. Record `operation_ref`, `destination_ref`, outcome, and version.
2. Determine risk of **erroneous deletion** vs. **failure to delete when required**.
3. If erroneous-deletion risk exists, halt related tasks and protect untouched data.
4. Check latest state at trusted sources, including holds and mappings.
5. Check whether vendor/data plane already executed despite HTTP timeout.
6. Retry **with the same operation ID** per contract if safe and necessary.
7. Track all other targets; one failing destination does not void verified success elsewhere.
8. Engage Privacy Operations/Legal if deadlines or rights face risk.
9. Fix root cause and run regression tests.
10. Close each task/case per approved criteria, documenting unverifiable items.

### 38.3. When Workflows Stall Long-Term

Do not blindly raise retry limits. Check deadlines, retention risk, affected rights, whether data remains in use, alternative paths, and vendor liability. While pending, **block out-of-scope processing** if the request is effective, without opening permissions or deleting mandatory retained records.

### 38.4. Protecting Data in Error-Handling Tools

Never paste full profiles or ID photos into issue trackers/chats to “prove bugs.” Use case references, metadata, aggregates or synthetic reproductions, and need-to-know access paths.

## 39. Incidents of Wrong-Person or Out-of-Scope Deletion

Wrongful deletion can destroy receipts, break classroom links, wipe third-party data, violate retention duties, or deprive users of accounts/services. It can be an **integrity and privacy incident**, not just a functional bug.

### Signals

- Deleted record count far exceeds approved preview.
- Delete command hits other tenants or unfamiliar external IDs.
- Multiple systems report mismatches simultaneously.
- Users who did not request deletion lose data or access.
- Datasets under legal hold are impacted.
- Vendor reports a bulk delete instead of scoped operation.

### Runbook

1. **Contain:** Pause risky workflows/adapters and block pending commands.
2. **Preserve evidence:** Save minimal version, command, mapping, and access metadata.
3. **Assess:** Identify subjects, tenants, records, affected locations, remaining copies, and others' rights.
4. **Coordinate:** Security, Data, SRE, and Privacy/Legal verify obligations, rights, and impact.
5. **Restore if appropriate:** Recover only under authorized decision, inside controlled environments with restore guards.
6. **Avoid secondary harm:** Never let old backups resurrect others' validly deleted data.
7. **Reconcile:** Verify data and permissions post-recovery; involve vendors where applicable.
8. **Communicate/report:** Decide reporting/notice under law and facts, without inventing universal deadlines.
9. **Fix:** Repair scopes, queries, identity mappings, approvals, tests, and permission policies.
10. **Review:** Document residual risk and owners of open items.

### No Universal UNDO Button

Physically destroyed data or vendor purges may be unrecoverable. Lack of rollback does not excuse ignoring valid erasure requests, yet demands **pre-execution verification before irreversible steps** and readiness when errors occur.

## 40. Case Study A — Learner Deletes Account Yet Data Persists Everywhere

### Context

Learner Mai requests data deletion. The app spans:

- Identity provider (`idp_sub`).
- Learning API (`learner_id`).
- Course progress DB.
- Certificate register.
- Support helpdesk.
- Search, warehouse, analytics SDK.
- Email/notification vendor.
- Backups and feature store.

Mai previously changed emails and used two devices. Helpdesk stores the old email, analytics uses `device_ref`, and the email vendor uses a separate recipient ID.

### 40.1. What Not to Do

`DELETE users WHERE email = current_email` and replying “all information deleted.” This misses old email links, vendors, and feature stores, and risks deleting someone else if the email was recycled.

### 40.2. Handling Design

| Stage | Action |
| --- | --- |
| Verify | Verify requester and accounts/aliases belonging to Mai |
| Discover | Map `idp_sub`, `learner_id`, `device_ref`, `recipient_id` |
| Legal review | Are certificates/transactions/holds/shared records validly retained? |
| Restrict | Stop new marketing/personalization within stoppable scope |
| Execute | DB, search, warehouse, files, vendor, queue/feature adapters |
| Restore guard | Prevent old backfill/backup/message reinsertion |
| Verify | Per-destination outcomes and restrictions documented |
| Respond | Truthful update on handled items and validly retained subsets per workflow |

### 40.3. Hard Edge Case

A `device_ref` is shared with a family member. Never wipe all device data by guesswork. Only events with verified mappings or appropriate scope enter the plan; ambiguous subsets require review/alternative controls.

### 40.4. Acceptance Tests

1. Another learner with the same name is unaffected.
2. Old email is handled where trusted mapping exists.
3. Co-users of the shared device retain their valid data.
4. Analytics warehouse retains no data within approved deletion scope.
5. Vendors receive no re-sent info from old queues.
6. Certificates are kept/deleted per decision and excluded from marketing.
7. Backup restores do not resurrect the processed profile.
8. Zero raw PII appears in deletion case audits.

**Lesson:** Accounts, emails, and devices are merely identifying traces; **the verified subject and record relationships** form the foundation for scoping.

## 41. Case Study B — Cross-Tenant Deletion via Local IDs

### Context

A SaaS serves Schools A and B, each numbering learners independently. When School A requests deleting `learner_id=1042`, a worker holding global DB privileges deletes every row matching that ID. A learner sharing that number at School B loses their grades.

### Root Causes

| Issue | Impact |
| --- | --- |
| `learner_id` not globally unique | Command matches wrong person |
| Tenant trusted from client or unchecked | No isolation boundary |
| Service account holds DB-wide DELETE | Single logic bug causes huge blast radius |
| No scoped dry-run | `expected_count` unknown |
| Cascades on child tables | Collateral damage spreads |
| No per-tenant outcome verification | Job only reports “success” |

### Controls

1. Resolver fetches trusted subject–tenant mapping from the case.
2. Manifest specifies approved tenant, dataset, record scope, and operation.
3. Adapters validate tenant/record relationships prior to deletion.
4. DB grants are minimized with row/tenant restrictions.
5. Preview counts and match expected scope for high-risk runs.
6. Check foreign keys/cascades, shared records, and audits.
7. If wrong deletion occurs, halt workflow and trigger the incident runbook.

### Negative Tests

Create two synthetic tenants with identical `learner_id` and identical fake email but distinct subjects; deleting Case A must leave B untouched across DB, search, warehouse, and vendors. Also confirm A cannot tamper with HTTP tenant input to delete B.

**Lesson:** “Delete all rows with matching ID” is not “subject-based deletion.”

## 42. Case Study C — One Ticket Involving Buyer and Recipient

### Context

An places an order for Binh. A Support ticket contains An's email, Binh's phone/address, and a chat with an agent. Binh requests deletion of their data within assessed scope.

### Questions to Examine

1. Is Binh the data subject of the contact fields, address, and ticket?
2. What authority and rights does Binh hold within a shared record?
3. Which order/receipt fields carry valid retention duties?
4. Does the chat contain An's or support staff's info?
5. Which data did shipping vendors receive and under what role?
6. Are attachments and search/BI copies affected?

### Illustrative Decision

| Component | Operation Potentially Appropriate After Review |
| --- | --- |
| Binh's phone in ended-purpose contact | `REDACT`/`DELETE` within scope |
| Receipts required under separate duty | `RETAIN_SCOPED` and block secondary use |
| Multi-party ticket chat | Selective redaction or suitable option |
| Shipment vendor | Coordinate per contract/relationship and party duties |
| Search index | Reindex post-redaction; check snippets/previews |
| Backups | Lifecycle/restore guard per policy |

### Two Mistakes to Avoid

- **Deleting the whole order:** destroys An's data or valid obligations.
- **Doing nothing:** keeps all of Binh's info merely because the order exists.

### Tests

Post-redaction, Binh's info disappears from in-scope read paths while An's validly retained info remains intact. Never treat “support ticket still exists” as proof Binh's request went unfulfilled.

## 43. Case Study D — Old Events and Restores Resurrect a Profile

### Context

A learner completed a valid deletion workflow in production. Two days later, the Data Team rebuilds the warehouse from an old snapshot while an email worker replays a DLQ holding pre-deletion events. The system recreates the contact and emails the old address.

### Two Resurrection Paths

~~~mermaid
flowchart LR
    OLD[("Old snapshot")] --> ETL["ETL backfill"]
    ETL --> WH[("Warehouse profile")]
    EVT["Old queued event"] --> WORK["Email worker"]
    WORK --> V["Vendor contact"]
    DEL["Approved deletion<br/>version + scoped tombstone"] -.-> ETL
    DEL -.-> WORK
    DEL -.-> V
~~~

### What the System Lacked

- ETL unaware of deletion ledgers/versions.
- Workers did not recheck subject/purpose prior to side effects.
- DLQ retention and redrive lacked review.
- Vendor lacked deletion coordination or outcomes.
- Restore runbooks tested only DB checksums.

### Improved Design

1. Deletion manifest emits scoped tombstones with authoritative versions.
2. CDC/ETL/backfills apply newer decisions before ingesting data.
3. Queue consumers recheck conditions/subject state and reject stale events.
4. Vendor requests use recipient mapping and idempotency.
5. Restore into isolated environments, apply deletion/choice/hold state before opening egress.
6. Audits and reconciliation alert if old records reappear at targets.
7. Test valid re-registration: ensure old tombstones do not block legitimate new data.

### Expected Outcome

Old snapshots or events must not revive validly deleted data. Newly collected/authorized data afterward must be distinguished by version and purpose to avoid locking users out indefinitely.

## 44. RACI: Separating Decision-Makers from Executors

**R = Responsible; A = Accountable; C = Consulted; I = Informed.** This table is illustrative: organizations must tailor it to legal entities, laws, contracts, and operational scope. Where a row spans multiple decision types, split it into specific tasks so **each decision has one clear A**.

| Task | Privacy/Legal | Product/Data Owner | Security/IAM | Engineering/Data | SRE/Platform | Ops/QA/Vendor |
| --- | --- | --- | --- | --- | --- | --- |
| Intake and track rights requests | C | I | I | I | I | A/R Privacy Operations |
| Verify subject/representative per workflow | C | I | C | C | I | A/R Privacy Operations |
| Decide legal rights/exceptions | A/R | C | C | C | I | C |
| Identify relevant datasets and purposes | C | A/R | C | R technical | C | C |
| Maintain subject mappings and lineage | C | C | C | A/R | R | C |
| Define deletion scope post-decision | C/A legal scope | A data needs | C | R design | C | C |
| Design policy/identity and job grants | C | C | A security standards | R implementation | R infra | C |
| Build adapters and durable workflows | C | C | C | A/R | R support | R testing |
| Govern backups and restore guards | C | C | C | R integration | A/R | R testing |
| Coordinate vendors/subprocessors | C/A duty scope | C | C | R API/integration | C | R Vendor Management |
| Verify per-destination outcomes | C | C | C | R evidence | R evidence | A/R QA/Ops |
| Triage wrong deletion / technical leak | C | I | A/R technical | R | R | R coordination |
| Decide reporting/notification duties | A/R | C | C provide evidence | C | C | C |
| Approve case closure per policy | C conditions | I | I | C | I | A/R Privacy Operations |

### Responsibilities Not to Confuse

- **Privacy/Legal** determines legal conditions, rights scope, exceptions, and duties.
- **Product/Data Owner** defines business data/purposes and data sources.
- **Security/IAM** governs identities, least privilege, data protection, and incidents.
- **Engineering/Data** builds mappings, adapters, idempotency, versioning, lineage, and data-plane checks.
- **SRE/Platform** operates backups, snapshots, restores, queues, infra identity, and monitoring.
- **Privacy Operations/QA/Vendor Management** handles intake, tracking, testing, vendor outcomes, and responses per duty.

Small teams may assign multiple roles to one person, yet **must never allow the author of destructive commands to self-approve high-risk scopes without commensurate controls**.

## 45. Common Mistakes and How to Fix Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating “delete account” as deleting all data | Misses numerous systems | Subject-centric inventory and downstream workflows |
| Searching only by current email | Misses old emails, vendor IDs, device refs | Trusted identity mapping with history |
| Searching by matching name or IP | Deletes wrong subject | Use verified mappings or manual review only |
| Deleting by local ID without tenant | Cross-tenant deletion | Server-side tenant/subject binding |
| Auto-deleting everything when requester is admin | Exceeds representation authority | Verify actor, subject, and rights scope |
| Deleting shared multi-person documents whole | Destroys others' data | Field-level redaction/review |
| Keeping everything because one receipt remains | Over-retention | Separate purposes/fields and block secondary use |
| Legal hold lacking owner/release | Indefinite retention | Scoped holds, reviews, releases, and audits |
| Believing soft delete equals deleted | Raw data still readable via API/BI | Distinguish hidden/restricted/erased |
| Logging full profiles in deletion audits | Creates fresh PII copies | Minimal metadata, narrow permissions |
| Deleting only in primary DB | Search, warehouse, vendors retain data | Lineage and per-destination adapters |
| Forgetting object versions/thumbnails/CDN | Files remain accessible | Version-aware deletion, cache purges |
| Forgetting queues/DLQs | Old events recreate copies | TTL/rechecks/tombstones/idempotency |
| Backfilling warehouse from old snapshots | Resurrection | Apply deletion decisions pre-ingest |
| Restoring backups and opening egress immediately | Deleted profiles revive, old tokens work | Restore guards and negative tests |
| Granting workers system-wide DELETE | Huge blast radius | Least privilege per tenant/dataset/operation |
| Skipping policy/hold check before side effects | Wrong deletion after conditions change | Versioning/rechecks and proper transactions |
| Retrying with a new operation ID each time | Duplicate commands or drifted impact | Durable idempotency |
| Closing case on HTTP 202 | Vendor hasn't executed | Outcome reconciliation |
| Unresponsive vendor marked `NOT_APPLICABLE` | Hides unverified gaps | Mark `PARTIAL`/`UNVERIFIED` and escalate |
| Deleting source data and calling AI model clean | Features/embeddings/models remain linkable | ML lineage and appropriate options |
| Calling stable hashes anonymous | Identifiable via linkage | Re-identification reviews |
| Unknown storage locations marked “all deleted” | Baseless claims | Scoped disclosures and remediation plans |
| One case both deleting and keeping everything | Conflicting scope decisions | Per-dataset/field/purpose operations |
| No dry-run on high-risk operations | Easy mass wrong deletion | Previews, expected counts, approvals |
| Not tracking SLA/deadlines | Requests stall at vendors | Case owners, alerts, and escalations |
| Ignoring non-account individuals | Drops recipients/mentioned people | Multi-subject mappings |
| Ignoring re-registration | Old tombstones permanently block new data | Version/purpose separation |
| Only unit-testing DELETE functions | Misses search/cache/vendors | Integration tests and evidence |
| Treating deletion ledgers as above the law | Keeps stable IDs forever | Retention, minimization, access controls |
| Applying one jurisdiction's law everywhere | Wrong rights, exceptions, deadlines | Privacy/Legal review per applicable regime |

### Four Things to Remember

**No trusted identity mapping → cannot delete the right person. No policy review → do not know what may be deleted. No lineage → cannot reach all locations. No evidence → cannot claim completion.**

## 46. Cross-System Subject Deletion Test Matrix

Use synthetic data and authorized environments; never attempt to delete real people's data for testing. Destructive operations require logic, integration, data-plane, and post-run verification tests.

| ID | Test Scenario | Expected Result |
| --- | --- | --- |
| DEL-01 | Unverified requester submits request | No deletion; case tracked |
| DEL-02 | Representative lacks authority for scope | `BLOCK`/`REVIEW`; no deletion |
| DEL-03 | Subject has old and new emails | Trusted mapping locates exact related data |
| DEL-04 | Two people share a name | No auto-merge or wrongful deletion |
| DEL-05 | Phone number reassigned to new user | New owner not deleted on string match |
| DEL-06 | Two tenants share `learner_id` | Only case's tenant affected |
| DEL-07 | Client alters `tenant_id` in request | Scope does not expand |
| DEL-08 | Two accounts for one subject with unproven link | `REVIEW_REQUIRED` instead of auto-delete |
| DEL-09 | Shared device between two learners | Second learner's events not wiped |
| DEL-10 | Non-account subject appears in ticket | Identifiable/reviewable per record |
| DEL-11 | Ticket contains requester and third party | Scoped redaction/deletion; others' rights protected |
| DEL-12 | Receipt carries valid retention duty | `RETAIN_SCOPED`; ended purposes blocked |
| DEL-13 | New legal hold takes effect before job | Recheck prevents deleting held subset |
| DEL-14 | Hold released | Retention re-evaluated; not `KEEP_FOREVER` |
| DEL-15 | Hold registry times out | No blind delete; no out-of-scope processing |
| DEL-16 | Policy version not found | `REVIEW_REQUIRED`; no destructive execution |
| DEL-17 | Manifest altered by unauthorized workload | Rejected |
| DEL-18 | Policy changes between plan and execution | Version binding/recheck blocks stale action |
| DEL-19 | Deletion worker attempts out-of-scope dataset | Denied at data plane |
| DEL-20 | Foreign-key cascade hits others' records | Test catches and blocks flawed schema |
| DEL-21 | DB row deleted while replica lags | Not prematurely marked `VERIFIED` |
| DEL-22 | Search index retains old snippet | Adapter reindexes and verifies |
| DEL-23 | Cache serves deleted profile | Invalidated or blocked per policy |
| DEL-24 | CDN retains thumbnail/signed URL | Purged/expired and scope verified |
| DEL-25 | Object versioning retains old versions | Handled per lifecycle/exception with evidence |
| DEL-26 | Attachment holds multi-person data | Not destroyed out of scope |
| DEL-27 | Warehouse uses subject surrogate key | Deleted via valid mapping, not raw email |
| DEL-28 | BI notebook holds old export | Inventoried and remediated with owner |
| DEL-29 | CDC job backfills post-deletion | Ledger/version blocks re-ingestion |
| DEL-30 | Old queue event replays | Does not recreate deleted vendor contact |
| DEL-31 | Events arrive out of order | Does not reverse newer decision |
| DEL-32 | DLQ redrive from another tenant | Recipient/tenant/scope still verified |
| DEL-33 | Two workers claim same deletion task | Atomic claim, idempotent outcome |
| DEL-34 | Timeout after vendor executed | Reconciled instead of deleting another scope |
| DEL-35 | Vendor returns ACK only | Not marked `VERIFIED` |
| DEL-36 | Vendor subprocessor reports partial | Case `PARTIAL`/escalated |
| DEL-37 | Vendor is independent controller | Routed to role review; command authority not assumed |
| DEL-38 | Old backup restored | In-scope deleted data does not resurrect |
| DEL-39 | Old IAM/secrets restored | Revoked access or jobs do not reopen |
| DEL-40 | Model feature contains `subject_ref` | Deleted/restricted per lineage when applicable |
| DEL-41 | Embedding labeled “anonymous” yet linkable | Identifiability reviewed; not auto-passed |
| DEL-42 | Raw PII deleted yet audit logs full payload | Redaction/audit test catches flaw |
| DEL-43 | Completed deletion operation resent | No duplicate impact or deletion of new records |
| DEL-44 | Prior user validly creates new account | Old tombstone does not block out-of-scope new data |
| DEL-45 | Record spans marketing and transaction purposes | Marketing not kept solely due to transaction |
| DEL-46 | Request asks to delete one data type only | Does not expand beyond request/decision |
| DEL-47 | Dataset unsearched due to missing mapping | `UNVERIFIED`, not arbitrary `NOT_APPLICABLE` |
| DEL-48 | Error log/trace leaks request body | No PII copies generated in audits |
| DEL-49 | Deletion when policy engine unavailable | Fail-safe with review, not silent `KEEP_FOREVER` |
| DEL-50 | Deletion case nears deadline | Alerts and owner escalation per workflow |
| DEL-51 | Wrongly deleted data recovered from backup | Does not resurrect other valid deletions |
| DEL-52 | Search reindex incomplete after DB delete | Status reflects awaiting convergence |
| DEL-53 | Object storage returns 204 while old versions stay | Not marked verified physical erasure |
| DEL-54 | Notification vendor stores contacts across audiences | Vendor scope and APIs checked |
| DEL-55 | Region/processor changes mid-case | Targets and lineage reassessed |
| DEL-56 | Immutable event source holds PII payloads | Architectural handling and review, not just appending `DeleteEvent` |
| DEL-57 | One tenant deletes while another school keeps under separate link | Other tenant's data untouched without authority |
| DEL-58 | Wrong subject discovered mid-workflow | Containment/incident; not auto-completed |
| DEL-59 | Deletion mechanism lacks field-level support | `PARTIAL`/`REVIEW`; evaluate redesign/mitigation |
| DEL-60 | Known targets done yet unknown stores remain | Never declare “absolutely deleted everywhere” |

### Required Info for Every Test

| Attribute | Content |
| --- | --- |
| `test_id` | ID and version |
| `preconditions` | Synthetic subject/tenant, policy, holds, data map |
| `operation` | Request or job under test |
| `expected_result` | Outcomes across storage, read paths, and downstream |
| `actual_result` | Observed reality, never assumed |
| `evidence_ref` | Protected trace/log, counts, adapter outcomes |
| `negative_assertion` | Records that must not be lost or resurrected |
| `owner/status` | `PASS`, `FAIL`, `PARTIAL`, `UNVERIFIED`, and assignee |

**Only mark PASS when the expected behavior is observed across sufficient scope.** Seeing no errors in logs does not prove a job lacks bypass paths.

## 47. Progressive Practical Exercises

### Exercise A — One Learner with Three Identifiers

A synthetic learner has `idp_sub=A100`, `learner_id=42`, an old and new email, and `device_ref=D1` shared with another person; CRM uses `crm_contact_id=C900`.

**Tasks:**

1. Draw an identity graph with evidence sources for each link.
2. Mark which links are trusted vs. requiring review.
3. Define deletion scope by tenant, subject, and systems.
4. Write five negative tests, including “shared device.”
5. Explain why searching current email is insufficient, yet wiping all `device_ref` data is also wrong.

**Hint:** Use a subject resolver and authoritative mappings; never use similarity scores to destroy others' data.

### Exercise B — Two Schools Sharing Student IDs

Schools A and B both have `student_id=105`. School A's admin requests deleting School A's student data. The worker holds DB-wide `DELETE` grants.

**Tasks:** Design actor–tenant–subject bindings, worker permissions, manifest, preview counts, DB predicates, and tests across DB/search/warehouse.

**Hint:** A valid service token does not prove the actor has rights over tenant B's data; every adapter must enforce server-side scope.

### Exercise C — Multi-Subject Support Ticket

An's ticket holds Binh's name and contact, C's ID photo, and agent notes. Binh requests deletion of their data.

**Tasks:**

1. Build a field–subject–purpose table.
2. Propose selective redaction/retention or review options.
3. Identify ticket, attachments, OCR, search snippets, backups, and vendors.
4. Design verification without re-exporting the full ticket.
5. Note cases requiring Privacy/Legal escalation rather than whole-record deletion.

**Hint:** Shared records lack one single “owner” across all fields. Protect each person's rights within scope.

### Exercise D — Vendor Returns 202 Yet Fails Full Deletion

An email processor receives a contact deletion request. It returns `202 Accepted`; afterward the vendor UI hides the contact, yet old campaigns, analytics events, and subprocessors remain unreconciled.

**Tasks:** Design the operation contract, idempotency ID, `SENT`/`ACK`/`EXECUTED`/`VERIFIED` states, verification paths, and escalation. Distinguish a processor acting on instructions from an independent controller's duties.

**Hint:** Verify scope per product/destination; never set `COMPLETED` because one API returned success.

### Exercise E — Queues and Data Lake Resurrect Data

A profile was validly deleted. ETL backfills from an old snapshot while DLQ replays pre-decision marketing events.

**Tasks:** Design version/tenant-scoped tombstones, source of truth, consumer rechecks, replay tests, protection for valid re-registrations, and ledger retention.

**Hint:** Tombstones keyed only by email or name are insufficient; consumers must check latest state before side effects.

### Exercise F — Accidental Deletion via Cascade and Legal Hold

Deleting a parent account cascades to payments and held tickets. A new request approved only profile deletion.

**Tasks:** Analyze foreign keys/cascades, propose model updates, preview checks, separation between runtime and migration rights, incident runbook, and recovery tests for erroneous deletion.

**Hint:** A successful transaction does not prove business scope correctness. Active holds must be checked close to execution.

### Exercise G — Data Fed into a Recommendation Model

Raw progress, selected interests, and ticket text enter a feature store; a model produces `dropout_score` tied to `learner_ref`. A learner requests erasure under review.

**Tasks:** Trace lineage to features, embeddings, training sets, checkpoints, outputs, and vendors; assess handling per location, model unlearning limits, and what remains insufficient to claim `VERIFIED`.

**Hint:** Never claim deleting source tables clears personal info from models; nor assume every aggregate is non-PII.

### Exercise H — End-to-End Flow from Request to Response

A user requests erasure across six destinations: primary DB, search, warehouse, support files, vendor, and backups. DB/search are `VERIFIED`; warehouse `PARTIAL`, vendor `ACK`, support under review for shared records, backup restore guard untested.

**Tasks:**

1. Build a per-destination status table and aggregate state.
2. Assign owners/escalations for open points.
3. Specify what must be blocked while waiting.
4. Define required evidence before closing each task.
5. Draft a truthful subject response per Privacy/Legal direction; never say “deleted everywhere.”

**Hint:** Valid scope and real status ground the response—not a `COMPLETED` dashboard line.

### Self-Assessment Rubric

For each criterion, score **0 = missing; 1 = described yet lacks subject/scope/evidence; 2 = clear decision, owner, and verification**.

| Criterion | Earns 2 Points When |
| --- | --- |
| Subject identity | Sourced mappings handling conflicts and tenants |
| Rights/retention review | Separates delete, restrict, redact, and retained exceptions |
| Full data lineage | Covers DB, logs, cache, queues, vendors, backups, derived |
| Durable workflow | Versioning, idempotency, retries, `PARTIAL`, and restore guards |
| Security | Least-privilege identity; no wrong-person deletion |
| Evidence/governance | Per-system outcomes, owners, minimal audits, truthful response |

Suggested self-study target: **10/12 points** with at least three data-plane-verified negative tests. Scores never substitute for legal approval or production audits.

## 48. Design and Acceptance Checklist for Subject-Based Deletion

### A. Requester and Subject

- [ ] Case has ID, timestamp, owner, and appropriate deadline tracking.
- [ ] Requester and representation authority verified proportionately to risk.
- [ ] No unnecessary ID documents collected to exercise rights.
- [ ] Subject resolver holds trusted mappings from IDP to systems.
- [ ] Old emails, old accounts, vendor IDs, and pseudonyms reviewed where relevant.
- [ ] No heuristic deletion by matching name, IP, or shared device.
- [ ] Subject and tenant bound server-side, never trusting client input.
- [ ] Multi-subject records classified to prevent collateral deletion.
- [ ] Mapping conflicts have assigned review owners.

### B. Scope Decision

- [ ] Request type distinguished among erasure, restriction, choice withdrawal, closure, or retention.
- [ ] Purposes/conditions and overlapping rights reviewed by Privacy/Legal where needed.
- [ ] Separate retention obligations/holds have scope, basis, owner, and review/release.
- [ ] Retained data blocked from ended purposes.
- [ ] Appropriate fields, records, datasets, and operations specified.
- [ ] No “delete full profile” commands lacking scope confirmation.
- [ ] Decisions carry policy/manifest version, approver, and audit.
- [ ] Unclear policy/hold/identity triggers `REVIEW_REQUIRED` and appropriate restrictions.

### C. Inventory and All Storage Locations

- [ ] Primaries, replicas, indexes, caches, CDNs, and materialized views covered.
- [ ] Queues, outboxes, delayed tasks, DLQs, and replay buffers included in plans.
- [ ] Raw/derived warehouses, data lakes, BI extracts, and notebooks reviewed.
- [ ] Files, attachments, thumbnails, object versioning, and signed URLs covered.
- [ ] Logs/traces/audits carry separate retention and data minimization.
- [ ] CRM, marketing, notification, support, cloud, AI vendors, and subprocessors documented.
- [ ] Backups/DR, snapshots, and restore environments governed.
- [ ] ML features, embeddings, predictions, and model artifacts assessed for linkability.
- [ ] Unknown areas marked `UNKNOWN` with owners rather than marked deleted.

### D. Execution and Security

- [ ] Orchestrator persists workflow state durably across crashes.
- [ ] Adapters hold least-privilege identity/grants per operation/dataset/tenant.
- [ ] Every side effect verified against approved manifest and version.
- [ ] Idempotency and atomic claim/race protections implemented.
- [ ] Rechecks occur when holds, purposes, mappings, or policies shift.
- [ ] Record/field deletions do not cascade out of scope.
- [ ] Dry-runs/previews and reviews precede high-risk operations.
- [ ] Bounded retries know when retrying is unsafe.
- [ ] Full PII excluded from workflow events, logs, or support chats.
- [ ] Guards prevent consumers/ETL/backfills/restores from recreating old data.
- [ ] Offline clients and read endpoints stop serving handled data.

### E. Verification and Response

- [ ] Per-destination statuses tracked instead of one global checkbox.
- [ ] `SENT`, `ACK`, `EXECUTED`, `PARTIAL`, `EXCEPTION`, and `VERIFIED` distinguished.
- [ ] Vendors and subprocessors coordinated per relevant roles/contracts.
- [ ] Read paths and storage semantics tested where applicable.
- [ ] Unverifiable locations documented with evidence of limits.
- [ ] Minimal audits avoid keeping deleted profiles against purpose.
- [ ] Negative tests cover wrong tenant, wrong subject, shared records, holds, retries, and restores.
- [ ] Owners assigned for incidents, SLAs, escalations, and residual risks.
- [ ] Subject response reflects verified scope/outcomes and applicable rules.
- [ ] Cases stay open while critical `PARTIAL` items remain unresolved/unassessed.

### Final Acceptance Question

An independent reviewer must be able to trace:

**Requester authority → Verified subject + tenant → Identifier mappings → Data inventory/lineage → Purpose/retention/hold decisions → Approved per-destination manifest → Scoped operations → Replay/restore guard → Evidence per destination → Exception review → Case response**.

If any link is missing, mark **PENDING/UNVERIFIED** with an owner and remediation—never claim full deletion.

## 49. References and Further Reading

### Regulations and Legal Guidance

1. **GDPR, Regulation (EU) 2016/679**, especially Article 5 (processing principles, purpose and storage limitation), Articles 12–15 on transparency/related rights, **Article 17** (right to erasure and conditions/exceptions), Article 18 (restriction of processing), Article 19 (notification of rectification/erasure/restriction to recipients within scope), Article 28 (processors), and Article 32 (security). [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **Vietnamese Personal Data Protection Law and active implementing regulations**, including provisions on data subject rights, party duties, conditions, and deletion/retention within applicable scope. Always verify active versions and sector rules per record type. [Government Gazette](https://congbao.chinhphu.vn/), [Government Legal Portal](https://vanban.chinhphu.vn/).
3. **Sector-specific laws** on accounting, receipts, transactions, healthcare, education, labor, or disputes may create distinct retention requirements. Never generalize an illustrative timeline from this lesson; consult Privacy/Legal per entity and activity.

### Technical Frameworks

4. **NIST Privacy Framework** — privacy risk governance across processing and sharing lifecycles: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
5. **NIST SP 800-88 — Guidelines for Media Sanitization** — selecting sanitization methods and evidence matching data, technology, and systems. Verify current revision prior to use: [NIST SP 800-88 series](https://csrc.nist.gov/pubs/sp/800/88).
6. **NIST SP 800-53 — Security and Privacy Controls** — access control, audit, data/system protection, and accountability families: [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
7. **OWASP Cheat Sheet Series** — access control, logging, secrets, API security, and input/output protection practices: [OWASP Cheat Sheets](https://cheatsheetseries.owasp.org/).
8. **Official documentation for active cloud, database, and vendor platforms** — verify actual behavior for version/snapshot deletion, compaction, queue TTLs, search refreshes, key destruction, vendor erasure APIs, and data retention. Features sharing the name “delete” across two providers can carry vastly different semantics.

**How to use sources:** Laws and policies determine scope, rights, and obligations; technical docs guide implementation and verification. Never rely on a single SQL snippet, YAML file, API response, or security certificate to claim a deletion request is lawfully and completely satisfied everywhere.

## 50. Summary: Subject-Based Deletion Is a Lifecycle Control System

**Subject-based deletion across multiple systems is neither one SQL statement nor finished at the account settings page.** It starts with verifying authorized identity, mapping exact data and multi-subject relationships, assessing purposes/retention/exceptions, and propagating scoped decisions to every location where data was copied, shared, or derived.

A sound architecture pairs a **trusted subject resolver; data mapped to exact sources/tenants; approved deletion manifests; least-privilege adapters; durable workflows; tombstones/versions and restore guards; vendor tracking; per-location evidence; and owned PARTIAL/UNKNOWN handling**. Above all, data held under an exception must never continue feeding ended activities.

### Immediate Practice

In a test environment, pick a synthetic subject holding **at least two identifiers and two tenants sharing the same local ID**, map **database, search, queue, warehouse, vendor, and backup**, build a manifest with one deletable field, one scoped retained field, and one multi-person shared record. Write at least **eight negative tests** covering wrong tenant, mapping conflict, legal hold, duplicate job, vendor ACK without execution, DLQ replay, and snapshot restore. Record per-destination results honestly as **EXECUTED, VERIFIED, PARTIAL, EXCEPTION, or UNVERIFIED** per actual evidence.

When you can answer with verifiable data: **“Which exact person, which data in which systems, what is retained and why, can it resurrect, and who verified the outcome?”**, you have turned *Privacy by Design* into **accountable, auditable, cross-system subject-based data deletion and disposal**.
