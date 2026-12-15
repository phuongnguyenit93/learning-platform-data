# Data Requiring Deletion

## 1. Objectives and scope

In the **Data Classification** chapter, "data requiring deletion" is a category identified by lifecycle conditions and timing. A record may serve a valid purpose today yet become data requiring deletion when that purpose ends, retention expires, or a deletion request is confirmed. A record's sensitivity does not vanish when it enters pending-deletion status.

The goal of this lesson is to translate deletion decisions into **specific, measurable, and verifiable security requirements**. Design must protect both sides: in-scope data must be deleted on time, while out-of-scope data must be protected from accidental or unauthorized deletion.

After this lesson, learners can:

- Determine the reason, scope, authority, and time milestones that make data subject to deletion.
- Distinguish access blocking, logical deletion, active-store deletion, and backup handling.
- Track data across caches, indexes, queues, export files, and external systems.
- Specify authentication, authorization, logging, and recoverability for the deletion workflow.
- Build an evidence chain sufficient to accurately conclude completion level.

Durations and state names in this lesson are assumptions for design examples and must be adjusted to usage purpose, risk, and system capabilities. The lesson does not prescribe universally applicable legal deadlines.

## 2. When is data classified as requiring deletion?

### 2.1. Based on purpose and lifecycle conditions

A deletion decision must state **which data, why, when, and who holds decision authority**. "Old data" or "unused data" is not clear enough to automate.

| Triggering condition | Example | Information to confirm |
|---|---|---|
| Purpose duration expires | Report export file kept temporarily for download | Timer start milestone, lifetime, and locations holding copies |
| Relationship or function ends | Draft profile no longer used by the user | Closing event, authorized confirmer, and dependent data |
| Confirmed deletion request | User requests deleting content under their management rights | Identity, data permissions, scope, and approved exceptions |
| Wrongful or over-scoped collection | Error payload accidentally includes private info in logs | Affected copies and how to stop recurring emission |
| Test data no longer needed | Temporary profile used for a test run | Real vs synthetic status, environment, and defined duration |
| Secret utility ends | Recovery token already used or expired | Immediate invalidation method and disposal of unneeded stored copies |
| Ending use of an external service | Document copies at an old vendor | Active data, backups, downstream processors, and deletion evidence |

One data type may serve multiple purposes, each with separate retention conditions. If part must still be kept under an approved decision, separate that part, restrict usage, and define review timing. Never use "might need it later" to keep all data indefinitely.

### 2.2. Separating three commonly confused attributes

- **Sensitivity:** consequences if data is exposed, altered, or loses availability.
- **Retention state:** whether data is allowed to be kept, due for deletion, or under a retention exception.
- **Deletion execution state:** unprocessed, access-blocked, deleted from active stores, or awaiting handling of remaining copies.

For example, an export file containing personal info may simultaneously carry the labels "highly restricted," "retention expired," and "pending deletion from file store." The expired label does not make access permissions less important. While awaiting deletion, data still needs protection.

### 2.3. Retention exceptions must be scoped

A decision to temporarily hold data for dispute resolution or internal investigation must translate into actionable parameters: who approved, which portion of data, for what purpose, who may access, and when to re-evaluate. Concrete conditions must be defined by an authorized party, not left for developers to guess.

An exception on a case file does not implicitly apply to every cache, export file, or convenience copy. If a controlled evidence copy must be kept, distinguish that copy from copies no longer serving any purpose.

## 3. Defining deletion unit and scope

### 3.1. Deletion unit is not necessarily the whole account

A request may apply to a field, a document, an event group, a time range, or a subject's entire profile. Choosing the deletion unit directly affects permissions, data operations, and test criteria.

For instance, deleting a support attachment does not mean deleting the sender's account. Deleting a learning profile also does not automatically mean deleting investigation trails approved for retention under a separate purpose. Scope must be described using data objects and relationships rather than an uninventoried "delete everything."

### 3.2. Tracking copies and derived data

```text
[Source record] -> [Cache / search index]
      |----------> [Attachments / old object versions]
      |----------> [Queues / events / in-flight jobs]
      |----------> [Export files / analytics data]
      |----------> [Logs / incident reports]
      |----------> [External vendors]
      +----------> [Backups / data snapshots]
```

Each path raises a separate deletion question. Deleting the source record does not prove caches dropped the data, indexes updated, or export files lost downloadability. Systems with object versioning must also define whether deletion affects only the current version or prior versions as well.

Derived data must be evaluated for whether it still contains or links to information in deletion scope. A report with names removed yet retaining reverse-lookup IDs may not be out of scope. Conversely, do not blindly delete every aggregate result if an assessment proves the result no longer carries in-scope information.

For data transferred to third parties or downloaded outside managed control, clearly state feasibility. The system can delete copies on managed stores, yet cannot automatically prove copies already downloaded by recipients were deleted. This limit must appear in scope descriptions and evidence.

### 3.3. Record of data requiring deletion

| Record field | Required content |
|---|---|
| Scope ID | Identifier for dataset, objects, and applicable environments |
| Subjects and authority | Who requests, who decides, who executes, and who verifies |
| Deletion condition | Event or duration triggering system processing obligation |
| Timing milestone | Receipt time of valid request or retention expiration time |
| Storage locations | Primary store, read replicas, caches, indexes, files, queues, logs, external, and backups |
| Dependencies | Data that must delete together, data needing separation, relationships not to break |
| Exceptions | Retained portions, reason, approver, access rights, and review date |
| Handling method | Access block, store deletion, version expiration, key handling, or external requests |
| Evidence | Per-location status, processing timestamps, check results, and verification limits |

Coordination records should use internal IDs and references. Never copy the raw content slated for deletion into work tickets, logs, or completion notices, because the evidence itself could become an unplanned new copy.

## 4. Distinguishing levels of deletion outcomes

| Processing level | What can be concluded? | What cannot yet be concluded? |
|---|---|---|
| Hidden in UI | One interface no longer displays it | APIs, search, download links, or other parties can no longer read it |
| Business access blocked | Controlled access paths reject using the data | Data has been removed from storage |
| Logical deletion | Data is marked inactive per application rules | Records or files no longer exist in storage |
| Deleted from active stores | In-scope active stores executed deletion and corresponding checks | All backups, old versions, and external copies are also gone |
| Remaining copies handled | Declared storage layers completed per agreed mechanisms and deadlines | All unobservable physical media were inspected directly |

These levels can be milestones within one workflow, not necessarily mutually exclusive choices. A system may need to block access immediately, purge active stores within one day, and await backup expiration afterward.

### 4.1. Limitations of storage deletion operations

A query finding no data is evidence for the queried path tested, not sole proof covering all storage. Combine store operation results, lifecycle configurations, version states, and access permissions within the defined inspection scope.

In managed storage services, application teams rarely observe how physical storage blocks are handled directly. Requirements must state the needed assurance level and vendor-provided evidence, rather than claiming physical verification from a single successful API response.

### 4.2. Limitations of deletion via key destruction

Key destruction can render encrypted data unrecoverable, yet meets goals only when scope and assumptions fit. Know which data the key protects, whether key copies or other recovery rights exist, and whether plaintext copies or copies encrypted under other keys remain.

If one key is shared across many people, destroying it to erase one person's data destroys others' data too. If the key remains in backups or another service, destroying one key copy is insufficient. Never substitute the phrase "key destroyed" for an analysis of deletion scope and recovery consequences.

## 5. Example workflow design for deleting a learning profile

### 5.1. Context and objectives

Suppose an online learning platform lets learners request deletion of a learning profile no longer in use. In the example, approved scope covers profile records, attachments, detailed progress, search indexes, caches, and platform-managed export files. Minimal audit trails have a separate duration and purpose and contain no profile content.

The system serves multiple organizations, so profile IDs must always bind to organization and authorized subject. A learner must not delete another person's profile by altering IDs in the URL. Automated deletion jobs must also not receive broader scope than approved decisions.

Let **T0** be when the system accepts a request that is authenticated, authorized, and scoped for deletion. Illustrative milestones are:

- Within 60 seconds of T0: data is no longer served through in-scope business workflows.
- Within 24 hours of T0: deletion completes across declared active stores.
- Within 35 days of T0: in-scope backups complete expiration handling per agreed mechanisms.

Milestones must be checked against real backup designs. A setting "keep each backup 35 days" does not prove the final milestone if backups containing pending-deletion data continue to be created after T0. Control final backup creation timing, expiration mechanisms, or choose an achievable and accurately stated deadline.

### 5.2. State model

```text
RECEIVED
   |
   +--> REJECTED                Invalid identity, permission, or scope
   |
   +--> HELD                    Retention hold decision must be resolved
   |
   v
ACCEPTED                        Record T0 and scope manifest
   |
   v
ACCESS_BLOCKED                  Block reads and recreation of data
   |
   v
ACTIVE_PURGED                   Active stores processed
   |
   v
PENDING_REMAINING_COPIES        Awaiting backups or external completion
   |
   v
COMPLETED                       Sufficient evidence for committed scope
```

Technical errors and retry counts attach to each step. They must not jump a request to `COMPLETED` and must not reset T0 to mask overdue work. A request with part held and part deleted must report partial status rather than calling the entire request completed.

For `HELD`, record the accountable owner and review timestamp. Pending resolution must be reported explicitly; never silently include a held request inside SLAs dedicated to deletion-eligible scope.

### 5.3. Orchestrating across multiple stores

Across multiple services, deletion is rarely a single atomic transaction spanning everywhere. An orchestrator is needed to track the target manifest and outcomes, capable of resuming after process crashes.

```text
[Valid request intake]
          |
          v
[Persist decision + scope + T0 + orchestration state]
          |
          v
[Block reads / block rewrites of in-scope data]
          |
          +--> [Database and read replicas]
          +--> [Caches and indexes]
          +--> [File stores and versions]
          +--> [Background jobs / vendors]
          +--> [Backup tracking]
          |
          v
[Reconcile per-target evidence before concluding]
```

Orchestration state must be durably persisted before acknowledging intake success. If the system cannot atomically persist the decision and enqueue work together, a durable outbox-style job persistence mechanism paired with the data transaction can be used before forwarding. Technical names matter less than evidence that requests are not lost if processes crash mid-step.

## 6. Specifying verifiable security requirements

### 6.1. Authentication and preventing unauthorized deletion

**REQ-DEL-AUTH-01:** Deletion intake endpoints accept requests only from valid identities. For full profile deletion in the example, the user must re-verify identity within the past 5 minutes, bound to the exact account and session. Requests lacking authentication, with expired sessions, or with expired re-verification must not create deletion jobs.

**REQ-DEL-AUTHZ-01:** The server must verify the caller has permission to delete the exact profile in the exact organization. Identity and permissions derive from server-side authentication context and authorization data; payload object IDs are not proof of ownership.

**REQ-DEL-AUTHZ-02:** Background jobs may process only the manifest approved for that request ID. Bulk deletions or deletions beyond ordinary user scope require dedicated permission workflows and decision trails. The deletion executor identity must not hold system-wide admin privileges merely for implementation convenience.

Acceptance testing covers swapping profile IDs, swapping organizations, using revoked permissions, altering job scope, and replaying requests with another account. Outcomes must show out-of-scope data remains untouched and responses leak no denied profile contents.

### 6.2. Defining scope, exceptions, and timing milestones

**REQ-DEL-SCOPE-01:** Every accepted request must record request ID, authorized subject, organization, retention-rule version, data-group manifest, and target stores. Retention exceptions require separate decisions; deletion jobs must not silently skip exceptions without logging.

**REQ-DEL-SCOPE-02:** The system must preserve the original T0 and processing deadlines across all retries. Adding a new store or discovering missed scope must be logged, assessed for impact, and processed; never mint a new T0 just to make a request appear on time.

Verify with a test request having one part eligible for deletion and one part held. Reconcile manifests against stores, verify held parts are untouched, eligible parts progress, and reports do not label the entire request complete.

### 6.3. Blocking access while deletion is pending

**REQ-DEL-BLOCK-01:** Within 60 seconds of T0, all in-scope business read paths must refuse to serve the data: detail APIs, lists, search, file downloads, and export jobs. Blocks must take effect on read replicas and caches, not solely the primary database.

**REQ-DEL-BLOCK-02:** When a stale write flow or old event references an object confirmed for deletion, the system must not recreate in-scope data. Checks must rely on deletion state or control markers valid for the exact identifier and data generation.

If direct storage download links remain valid after the app marks deletion, the read-blocking requirement is unmet. Designs may use download endpoints checking permissions and state, or verifiable store-level revocation mechanisms. Test using actual links issued before T0.

### 6.4. Active-store deletion and error handling

**REQ-DEL-ACTIVE-01:** Within 24 hours of T0, each target in the active-store manifest must complete deletion for the approved scope. Unresponsive or erroring targets must remain incomplete and trigger bounded retries plus alerts per defined operational thresholds.

**REQ-DEL-ACTIVE-02:** Re-executing the same job must not expand scope, cause new business errors, or bring data back. Job keys must bind to request ID and target store; evidence must reflect each target's final outcome.

Safe idempotency does not mean guaranteeing messages are delivered exactly once. Systems must tolerate duplicate messages, crashes after deleting but before acknowledging, or two concurrent workers. Test these conditions with reconcilable synthetic data.

### 6.5. Preventing data resurrection via sync or recovery

**REQ-DEL-RECREATE-01:** Ingestion, synchronization, and event processing mechanisms must check deletion decisions before republishing an object's data. Deletion control markers must persist long enough to cover the window during which stale events, copies, or ingestion feeds can still enter the system.

**REQ-DEL-RECREATE-02:** Deleted identifiers must not be reused in a way that causes old deletion jobs to affect new data. If business allows recreating a profile, distinguish generations or new identifiers and inspect remaining bindings and jobs.

**REQ-DEL-RESTORE-01:** A restored copy must not open to users until deletion decisions and access restrictions arising after the backup timestamp have been applied. The deletion control ledger must be available from a suitably protected source, never overwritten by old state during the same restore.

Verify by replaying old events post-deletion, running export jobs started prior to T0, syncing from stale sources, and restoring backups containing the record. Results must prove data is not served again rather than merely proving the initial deletion job ran.

### 6.6. Backups and recoverability of valid data

**REQ-DEL-BACKUP-01:** In this example, by T0 plus 35 days, all in-scope backups must lose the ability to reintroduce deleted data per agreed mechanisms. Records must log affected backup sets, expiration or handling method, outcomes, and evidence limits. A configured deletion schedule that has not reached its deadline proves only pending status, not completion.

**REQ-DEL-REC-01:** Deletion workflows must preserve recoverability for data still within retention and outside deletion scope. Illustrative targets for valid learning data are RPO at most 24 hours and RTO at most 4 hours. RPO is the maximum acceptable data loss measured in time; RTO is the target time to restore operations after an outage.

Time spent applying deletion decisions before reopening service must be included in RTO planning. Recovery requirements are not met if the system hits timing targets only by bringing deleted data back. Likewise, never destroy a shared backup if doing so destroys recoverability of other data without an appropriate decision.

### 6.7. Data at third parties

**REQ-DEL-EXTERNAL-01:** For each external data recipient, deletion requirements must specify scope, deadline, transmission method, tracking mechanism, and acceptable evidence types. A "request received" response does not count as "deleted." Active data, logs, and backups at external parties must be distinguished if their mechanisms or schedules differ.

**REQ-DEL-EXTERNAL-02:** If an external party has not confirmed completion or confirmed only partially, internal status must reflect pending portions. Never conclude full scope is complete merely because internal database records were deleted.

Integration teams must verify vendor capabilities before promising deadlines to users. If an important requirement cannot be met or verified, record the gap and risk decision rather than falsely marking success.

### 6.8. Logging and completion evidence

**REQ-DEL-LOG-01:** Audit trails must show who requested, who decided, scope, T0, processing deadlines, targets, timestamps, outcomes, retries, and exceptions. Never log copies of deleted content, authentication tokens, or connection secrets.

**REQ-DEL-LOG-02:** In the example, orchestration trails are kept at least 90 days from request completion, for defined investigative purposes with restricted read permissions. Anti-recovery control markers have a separate duration that must cover the entire window capable of reintroducing old data; never apply the same 90-day cutoff if that window is longer.

**REQ-DEL-COMPLETE-01:** Transition to `COMPLETED` only when all mandatory in-scope targets hold passing evidence, with no unresolved errors or pending copies. Outcome notices must distinguish deleted active data, pending copies, and portions retained under separate decisions.

Internal IDs in evidence can still relate to an individual. Evidence must have its own classification, permissions, and lifecycle. Retain only information sufficient to prove execution; never preserve the full profile under the name "deletion evidence."

## 7. Traceability matrix from risk to testing

| Risk scenario | Related requirements | Architectural mechanism | Acceptance evidence |
|---|---|---|---|
| User swaps ID to delete another's profile | REQ-DEL-AUTH-01, REQ-DEL-AUTHZ-01 | Re-verification; object- and org-level authorization | Cross-account, cross-org tests; out-of-scope data intact |
| Background job deletes beyond scope | REQ-DEL-AUTHZ-02, REQ-DEL-SCOPE-01 | Approved manifest; scoped executor identity; scope checks | Attempt tampering with job payload and targets; verify out-of-scope records |
| Record hidden yet still downloadable from cache or file | REQ-DEL-BLOCK-01, REQ-DEL-ACTIVE-01 | Effective read blocks across paths; per-store and version handling | Test APIs, caches, search, old links, and direct file stores under test rights |
| Process crash loses request or falsely reports done | REQ-DEL-SCOPE-02, REQ-DEL-ACTIVE-02, REQ-DEL-COMPLETE-01 | Durable orchestration; safe idempotency; per-target reconciliation | Kill process mid-step; send duplicates; fail one target and inspect state |
| Old event recreates data or old job deletes new data | REQ-DEL-BLOCK-02, REQ-DEL-RECREATE-01, REQ-DEL-RECREATE-02 | Deletion control markers; ID/generation separation; pre-write checks | Replay events; create new profile; run old job and check scope |
| Recovery brings deleted data back | REQ-DEL-RESTORE-01, REQ-DEL-BACKUP-01, REQ-DEL-REC-01 | Apply deletion decisions pre-reopen; track backup windows | Recovery drill; measure times; check both deleted and valid data |
| Vendor hasn't deleted yet system reports done | REQ-DEL-EXTERNAL-01, REQ-DEL-EXTERNAL-02 | Track external confirmations by scope and storage layer | Simulate intake ack, partial completion, overdue, and full completion |
| Logs or job tickets retain raw data slated for deletion | REQ-DEL-LOG-01, REQ-DEL-LOG-02 | Minimal logs; reference IDs; separate permissions and durations | Use marked synthetic data to check logs and alerts including error paths |

Each requirement needs an implementing team, an acceptance owner, links to evidence, and verification dates. Evidence from one test run does not cover newly added stores, backup schedule changes, or changes to download-link issuance afterward.

## 8. Designing verification with proper scope

### 8.1. Reconcilable test dataset

Create a synthetic dataset with multiple subjects, at least two organizations, and clearly linked objects. Assign distinct marker values for data to delete, out-of-scope data, and held data. Distribute them across declared stores, including file versions and a backup used for drills.

This lets you verify two things simultaneously: data requiring deletion was processed and valid data was untouched. Confirming only "record A not found" can miss that the job also deleted record B.

### 8.2. Testing both timing and state

Measure from original T0, not from the successful retry. Observe access-block time, each active store's completion time, and remaining-copy handling time. For scheduled jobs, test requests arriving right after a run, not just favorably right before a scheduled run.

Fail one target while other targets succeed. Results must show completed scopes are preserved, failed parts retry, overdue work triggers alerts, and overall status is not marked completed. Premature success reported by a target must also be scrutinized against the actual evidence type that store provides.

### 8.3. Distinguishing evidence and limits

| Evidence | What conclusions it supports | Limits to record |
|---|---|---|
| API and query tests | No longer readable via tested paths with tested identities | Does not automatically cover every store or access path |
| Per-target job results | Job ran with specific scope and outcome | Must understand whether target confirmed deletion or merely intake |
| Version inventory and lifecycle configs | Copies tracked under handling schedules | Configuration alone does not prove jobs finished currently |
| Vendor confirmations | Vendor confirmed within stated scope | Not direct observation of all their internal storage layers |
| Recovery drills | Data did not return in tested scenario; valid data remained usable | Depends on version, backup source, and drill scope |

Avoid claiming assurance beyond observability. If evidence is insufficient for a critical target, clearly record the unverified gap and accountable owner. A risk-acceptance decision must not alter the fact that evidence is missing.

## 9. Common errors

| Error | Consequence | Adjustment |
|---|---|---|
| Deleting by record age without knowing purpose | Over-retains or deletes data still needed for valid functions | Bind deletion schedules to purpose, events, and authority |
| Treating a `deleted` flag as deleted everywhere | Data remains in stores, indexes, files, and backups | Separate access-block milestones from per-layer storage handling |
| Deleting current version while ignoring file versions | Users with suitable rights can still read old versions | Put versions and expiration schedules in scope manifest |
| Not blocking rewrites during deletion | Sync or old jobs recreate data | Check deletion decisions at ingestion, background processing, and recovery |
| Resetting the clock on retry | Hides overdue requirements | Preserve T0 and deadlines across the entire lifecycle |
| Destroying shared keys to delete one person | Loses out-of-scope data | Analyze key scope and recoverability before picking mechanisms |
| Reporting done right after sending external request | Unclear where data actually remains | Track confirmations by data layer and outcome type |
| Keeping raw content in deletion evidence | Creates an unmanaged new copy | Record minimal coordination info and manage evidence lifecycle |
| Restoring backup and deleting only after service opens | Deleted data is served during the transition window | Apply deletion decisions before opening access |

## 10. Practice exercise

A recruitment management app allows deleting a closed candidate profile. Profiles contain contact info, multi-version attachments, internal notes, and an app-generated export file. Data is search-indexed, queued for analytics, and backed up periodically. A vendor holds file copies for processing; part of the notes is under a time-limited retention hold.

Complete the following:

1. Partition deletable data, held portions, and copies outside managed control. State who decides each scope.
2. Build a record for data requiring deletion, including file versions, queues, indexes, exports, vendor, and backups.
3. Set milestones for access blocking, active-store purging, and remaining-copy handling. Explain measurement start points and evidence for each milestone.
4. Write requirements for authentication, authorization, and restricting executor identity to prevent accidental or unauthorized deletion.
5. Specify handling for a late-arriving analytics event and a restore from an old backup. State how recreating deleted data is prevented.
6. Design reporting states when the primary store is purged, yet the vendor has not confirmed and notes remain held.
7. Build a traceability matrix where every risk maps to a requirement and verification check, including checking out-of-scope data stays intact.

A satisfactory solution must show exactly what has been processed, what remains pending, why items are kept, and evidence supporting each conclusion. Deletion decisions become enforceable security requirements only when scope, timing, accountability, failure behavior, and completion criteria are all defined.
