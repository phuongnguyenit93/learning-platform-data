# Handling Data Under Legal Hold

> **Chapter:** Data Deletion and Disposal  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — protecting privacy across the entire personal data lifecycle, from purpose limitation and collection minimization to transparency notices, data subject rights, Privacy by Design, sharing, retention, deletion, and impact assessment. This lesson focuses on **designing and operating deletion/disposal workflows when a dataset is subject to a valid evidence preservation requirement (legal hold)**.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish between a **preservation decision**, an **applied hold**, an **exception to an erasure request**, an **independent retention obligation**, **restriction of processing**, and a **pending deletion instruction**.
2. Explain why a legal hold is not in itself grounds to retain all data of an individual or a tenant; determine the **exact preserved scope** in systems with multiple copies and derived data.
3. Design a **deletion decision engine** that checks authority, rights, purpose, retention schedules, and all active holds before any destructive operation.
4. Design states such as **BLOCKED_BY_HOLD, DELETE_PENDING, HELD_RESTRICTED, RELEASED_REASSESSMENT, DELETED_VERIFIED** without confusing "deletion request received" with "deletion completed".
5. Preserve data that must be retained while **continuing to delete unrelated data**, including profiles, logs, files, caches, events, backups, warehouses, and vendor copies.
6. Handle **race conditions**, multiple overlapping holds, duplicate or late-arriving events, restores, and synchronization failures across multiple systems.
7. Execute **hold review, release, and disposition recalculation**, rather than defaulting to immediate deletion or indefinite retention.
8. Verify deletion/disposal behavior across API, SQL, storage lifecycle, scheduled job, vendor, and DR paths using test data, audits, and scoped acceptance criteria.

## 1. Context: A Legal Hold Arrives While a Deletion Job Is Running

An LMS serving schools runs a scheduled deletion workflow. Each day, the system identifies learner records, submissions, and files that have reached their processing due date under the retention policy. At the same time, a learner submits a request to erase personal data under a right assessed as applicable.

In the morning, the school opens a dispute regarding the assessment results of learner A. The competent authority reviews the matter and issues a requirement to **preserve submission versions, grading results, rubrics, and related grade adjustment logs**. On that same day:

- The deletion job has already placed several of A's records into the candidate list.
- Object storage has a lifecycle rule that automatically expires older versions.
- The warehouse holds grade tables replicated from the transaction DB.
- Caches and a Dead Letter Queue contain deletion messages from the previous day.
- An OCR vendor holds scanned exam files.
- The backup system is about to rotate snapshots.

There are two opposite mistakes:

**Mistake 1 — Delete strictly on schedule:** data subject to a valid preservation requirement is irreversibly deleted because the worker merely trusts eligibility computed the day before.

**Mistake 2 — Flip a hold flag for the entire account:** all of A's data—or even the entire classroom—is indefinitely locked from deletion even though most of it is unrelated to the dispute.

The required approach is:

> **For each data object:** evaluate active hold scope and other retention conditions; prevent destructive deletion of the part that must be preserved; restrict the use of retained data; continue deleting unrelated parts once eligible; record pending tasks clearly; and recompute disposition after the hold ends.

This lesson does not determine whether a dispute legally requires a legal hold. It presents **how deletion/disposal systems honor an approved decision** without turning that decision into an uncontrolled data hoarding zone.

## 2. Distinguish States Before Writing Code

### 2.1. A Legal Hold Is Not a System-Wide Deletion Ban

A **legal hold** here is a preservation requirement with an assessed basis and authority in a specific context. In technical systems, it is typically represented by a **hold record** linked to a matter, document scope, subjects, systems, time window, restricted actions, and review/release conditions.

However, we must distinguish:

| Concept | Meaning | Limitation |
| --- | --- | --- |
| **Hold requested** | Someone proposed retaining data | Not by itself an effective approval |
| **Hold approved** | Authorized party decided the scope | Does not guarantee every adapter has blocked deletion |
| **Hold applied** | Source system reports applying the appropriate rule | Does not prove deletion behavior has been verified |
| **Hold verified** | Evidence exists that critical deletion paths do not destroy in-scope data | Valid only within the tested scope and method |
| **Deletion due** | Data has reached the time/condition for deletion consideration | Does not override holds or other retention duties |
| **Deletion requested** | A rights request or deletion task exists | Must check conditions, grounds, and systems |
| **Deletion blocked by hold** | A specific delete action is temporarily prevented due to an applicable hold | Does not mean all data of the individual must be blocked from deletion |
| **Hold released** | A specific preservation constraint is lifted by authority | Does not automatically mean "delete now" |
| **Deleted verified in scope** | Deletion/reconciliation outcome exists within a defined scope | Does not guarantee every copy in undiscovered systems is gone |

If a dashboard collapses these states into a single `ACTIVE` flag, operations teams may falsely report that data is preserved or that a deletion request is complete.

### 2.2. Holds and Other Deletion Exceptions

A grade record may still need to be retained due to an **independent recordkeeping obligation**, even without a hold. A support ticket may be retained under separate conditions to address a legal claim; an unrelated log record may be eligible for deletion.

Therefore, do not define the rule as:

> "If there is a legal hold, do not delete; otherwise delete."

Understand that a deletion decision can depend on **multiple simultaneous conditions**: purpose, retention schedule, rights request, authority, active holds, other exceptions, technical feasibility, and verification results.

### 2.3. Data Deletion and Restriction of Processing Are Different

In many scenarios, data that must be preserved **cannot be destroyed**, yet it also **should not continue to be used for product features, marketing, learning recommendations, or model training** if those activities no longer have an independent basis.

For example:

- Exam files under hold are kept intact for the dispute.
- The marketing team may not pull those exams for audience segmentation.
- Support staff only see information appropriate for the ticket.
- Analytics teams may not automatically use held records to build models.
- Authorized personnel inspect evidence through a controlled channel.

**You can preserve data while still restricting its use.** Data design should separate **storage rights**, **read rights**, **modification rights**, **export rights**, and **deletion rights**.

### 2.4. There Is No Universal Hold Duration for All Cases

When a preservation obligation arises, along with its scope, permissions, review schedule, and termination conditions, can vary according to **law, contract, valid order, data type, and the nature of the dispute**.

Do not hardcode arbitrary rules such as:

- Every complaint must be retained for 10 years.
- A deletion request is always postponed by 90 days due to a legal hold.
- Whenever a matter exists, retain all data linked to the account.
- All data under hold can be provided to every investigator.
- Once an estimated period expires, the system automatically releases the hold without a valid decision.

**Technical thresholds** such as retry intervals, reconciliation frequency, or review cycles are organization-validated parameters; they are not default statutory deadlines.

## 3. Determine Which Conditions Actually Apply

### 3.1. From Legal Requirement to System Scope

A preservation requirement ready for engineering execution should specify:

1. **Matter/authority reference:** the matter, order, or validated basis.
2. **Decision owner:** the approving role and accountable point of contact.
3. **Data scope:** datasets, records, custodians, related individuals, tenants, time periods, and versions.
4. **Processing purpose:** why it is preserved; how further usage purposes are restricted.
5. **Actions restricted:** delete, overwrite, lifecycle purge, compaction, rotation, or related destructive operations.
6. **Effective state:** when the requirement takes effect in the workflow; how each system recognizes it.
7. **Systems and processors:** where primary copies, derived copies, and copies requiring preservation reside.
8. **Review/release triggers:** conditions requiring re-evaluation and who has authority to narrow or end the hold.
9. **Evidence expectations:** which actions must be proven and to what coverage depth.
10. **Confidentiality constraints:** who may see matter details and who only needs a rule identifier.

An infrastructure administrator **should not unilaterally turn an unverified email into a system-wide hold**. Conversely, if there is a risk of evidence loss while the basis is under review, the organization needs an urgent triage workflow issued by authorized leadership rather than ad-hoc engineer discretion.

### 3.2. Necessity at the Record Level

Consider a school dispute over **a grade adjustment on exam A-X**:

| Data type | Relationship to matter | Decision to evaluate |
| --- | --- | --- |
| Submission A-X and versions needed for comparison | Direct | Likely within preservation scope |
| Rubric/answer key at the time of grading | Direct | Exact version may need preservation |
| Pre-/post-change grades and audit actor | Direct | May be needed to reconstruct the event |
| Support ticket about the grade change | Potentially related | Inspect content and timeframe before including |
| Data from A's other assignments | Not automatically related | Retain/delete under separate conditions |
| A's marketing cookies | Not automatically related | Do not use exam hold to block deletion |
| Data of the entire class | Potentially relevant only in specific scenarios | Validate breadth or aggregated summaries |
| Learner B's submissions | No established link | Do not retain by default |
| Scanned files containing third-party data | Both evidence and excess data | Protect original, restrict viewers/exports |
| Backup snapshots | May contain relevant copies | Assess role in preservation and lifecycle |

A narrow hold decision is only meaningful if systems can map from a matter to **object IDs, versions, partitions, index entries, and copies**. Do not rely on a learner-name search string that is prone to collisions, renames, or misses.

### 3.3. Custodians Differ from Data Subjects

An instructor may be a **custodian** holding grading emails that contain information about learner A and other learners. A is a **data subject**; the instructor is not necessarily the only person whose data is present. When creating a hold:

- Identify the people/systems **holding** the data.
- Identify the individuals **mentioned** in the data.
- Limit the relevant subset and reviewer access rights.
- Assess whether producing evidence copies requires redacting third-party content.
- Do not automatically freeze the instructor's entire mailbox when only a subset of emails is relevant.

### 3.4. Hold Records Must Have Versions and Authority Sources

If a matter is expanded, narrowed, extended on valid grounds, or closed, each change requires a **decision version** and an authority log. Workers must check against the **current** version rather than reapplying old events as immutable commands.

Do not allow clients or third-party jobs to assign `hold_id` arbitrarily and bypass approvers. A `hold_id` string is only a **reference**, not legal proof.

## 4. Lifecycle of Data Under Hold

### 4.1. Separate Two Workflows: Hold and Deletion

The **hold workflow** handles: basis assessment → scope approval → application → verification → review → release.

The **deletion workflow** handles: request/due trigger → rights and retention evaluation → hold lookup → scoped deletion or conditional deferral → reconciliation → response.

The two workflows intersect at the **decision gate before a destructive action**, but they should not collapse into a single workflow with unclear decision authority.

~~~~mermaid
flowchart TD
  H0[Legal matter / preservation trigger] --> H1[Assess basis and scope]
  H1 --> H2{Authorized decision exists?}
  H2 -->|Not yet| HR[Review / authorized urgent triage]
  H2 -->|Yes| H3[Registry stores scope and version]
  H3 --> H4[Apply guards at source and destructive paths]
  H4 --> H5[Verify preservation effectiveness]
  D0[Deletion due / rights request] --> D1[Classify by data and rights]
  D1 --> D2[Final delete policy gate]
  H3 --> D2
  D2 -->|Applicable hold| P[HELD / conditional DELETE_PENDING]
  D2 -->|No hold, other obligation remains| R[RETAIN / REVIEW on valid grounds]
  D2 -->|Eligible| X[Delete/dispose within scope and verify]
  P --> H6[Review or update hold]
  H5 --> H6
  H6 --> H7{Retention basis remains?}
  H7 -->|Yes| H3
  H7 -->|No| H8[Authorized release]
  H8 --> D3[Recompute retention, rights, and other holds]
  D3 --> D2
  X --> V[Reconcile sources, derivatives, vendors]
  V --> Z[Report truthful outcome and limitations]
~~~~

This diagram illustrates a **reference architecture**. For an erasure request assessed as valid where part of the data is under hold, the internal state may be pending disposition, while the response to the individual must account for **timelines and what may be disclosed under applicable rules**. Do not promise to disclose details of confidential matters.

### 4.2. Illustrative States per Data Item

| State | Meaning | Next Action |
| --- | --- | --- |
| **DELETE_ELIGIBLE** | Eligible for deletion under current policy with no visible holds/other duties | Re-evaluate immediately before commit |
| **HOLD_REVIEW_PENDING** | Preservation request requires verification, not yet concluded | Authorized triage; protect against improper data loss where appropriate |
| **HELD_RESTRICTED** | Valid in-scope hold exists; data must be preserved | Block destructive delete; restrict purpose and access |
| **DELETE_BLOCKED_BY_HOLD** | A specific deletion task was denied due to hold | Record pending disposition and protected hold references |
| **RETAINED_OTHER_GROUNDS** | Another retention obligation or exception applies | Manage under independent grounds without attaching a fake hold label |
| **RELEASED_REASSESSMENT** | Hold released, but data must be re-evaluated | Check other holds, rights, schedules, and copies |
| **DELETE_SCHEDULED** | Eligible with a planned deletion task | Re-gate prior to execution |
| **DELETING** | Deleting within controlled scope | Ensure idempotency and per-system tracking |
| **DELETED_VERIFIED_IN_SCOPE** | Evidence confirms checked locations reached deleted state per method | State limitations; do not extrapolate to undiscovered copies |
| **PARTIAL_OR_UNKNOWN** | Vendors/copies/backups remain pending or unverifiable | Assign owner, action, risk, and reconciliation |

**States apply per record/asset**, not merely per user. One account can simultaneously contain records under hold, records under other retention obligations, and records eligible for deletion.

### 4.3. One Hold Instruction and Multiple Deletion Tasks

For example:

- Job D1 deletes due file A-X.
- Job D2 deletes A's marketing telemetry.
- Job D3 deletes warehouse snapshots.
- DSAR R1 requests account data erasure.

Hold H1 covers only the exam and grade-adjustment evidence:

- D1 is **blocked within the scope** of H1.
- D2 is evaluated **independently**, not blocked by H1 merely because it shares the same subject.
- D3 must determine whether snapshots contain in-scope records, whether preservation is needed, or whether a lower-data-footprint option exists.
- R1 is **split into multiple per-dataset outcomes**, rather than closing everything as "legal hold".

### 4.4. When a Record Has Both a Hold and a Rectification Decision

A data subject may request **rectification of inaccurate information** while the historical version serves as evidence:

- Preserve the original version intact when a preservation basis applies.
- Update the active operational record if rights/conditions require and allow it.
- Record audit entries and link versions together.
- Do not destructively overwrite the held evidence copy.
- Do not continue publishing inaccurate data as current operational truth merely because the old copy is preserved.

In the system, the **evidence copy** and the **current operational copy** may require separated permissions or versions. The specific design must be validated so it does not spawn redundant copies lacking a lifecycle.

## 5. Map of Deletion Paths Requiring Control

### 5.1. "Deletion" Has Many Execution Points

| Component | Deletion/Disposal Path | Risk When a Hold Applies |
| --- | --- | --- |
| Application API | DELETE account, remove submission, overwrite score | Endpoint fails to check holds or checks only in UI |
| SQL/database | DELETE/TRUNCATE, partition drop, TTL table | Bypasses service layer; deletes held records |
| Object storage | Object lifecycle, version expiry, delete marker, multipart cleanup | Loses required historical version even if primary object remains |
| Search index | Reindex, delete by query, time-based purge | May lose derived copies needed as evidence |
| Cache/Redis | TTL, eviction, flush all | Should not rely on cache as preservation store; preserve at source |
| Event queue/DLQ | TTL, drop, replay delete event | Stale tasks delete data after a hold becomes active |
| Warehouse/BI | Data retention, overwrite materialized view, export cleanup | Loses evidence copy or retains excessive granular data |
| Audit/observability | Log rotation, retention purge | Loses relevant entries or over-retains full logs |
| Backup/DR | Snapshot rotation, restore overwrite, archive expiry | Loses truly required copies or resurrects deleted data |
| Vendor/SaaS | Default retention, account termination, processor purge | Processor deletes in-scope copies or over-retains out-of-scope data |
| Local files/exports | Download cleanup, employee devices, email attachments | Difficult to control or verify residual copies |
| Migration | Cutover, compaction, merge/deduplication | Loses source/versions if only current state is migrated |

### 5.2. You Do Not Need to Keep Every Copy to Preserve Evidence

**Primary records** and **appropriate evidence copies** may suffice for preservation in a validated architecture without freezing every cache, thumbnail, or report.

Ask:

- Which copy is the authoritative source?
- Which copy holds unique, non-reproducible information?
- Does a derived copy have independent evidentiary value or is it rebuildable output?
- Must version history, timestamps, and metadata be preserved?
- Can data be minimized before placement in an evidence repository?
- If a copy is purged, does that violate the approved preservation condition?

Authorized decision-makers must draw the conclusion; engineering should not unilaterally declare that **every index and every cache is evidence**, nor overlook copies that exist only at a vendor.

### 5.3. Distinguish Logical Deletion from Physical Disposal

| Operation | Common Effect | What Must Be Checked |
| --- | --- | --- |
| **Hide in UI** | User no longer sees it | Data may remain intact in API/DB |
| **Soft delete** | Flag set or status changed | Record still exists and may remain readable |
| **Hard delete** | Record/object removed at storage layer | Replicas, indexes, snapshots, backups, logs, and exports may remain |
| **Cryptographic erasure** | Decryption keys/capability made unavailable by design | Shared keys, plaintext copies, key backups, technical/authority validity |
| **Media sanitization** | Devices/storage media sanitized via appropriate method | Media type, sanitization level, verifiability, vendor responsibility |
| **Hold-protected copy** | Copy preserved within scope | Access, purpose, integrity, location, lifecycle, and release |

Do not treat a `DELETE` call or loss of UI visibility as proof that **all physical copies have been destroyed**. Nor equate cryptographic erasure with a universally applicable method: if the same key protects both held data and data to be deleted, destroying the key destroys the evidence too.

### 5.4. Do Not Promise "Irreversible Deletion" While a Hold Remains

When data is retained on valid grounds, claiming "permanently deleted all related data" may be false. Accurately state **the deleted set, the retained set, the applicable reasons/conditions, and any unverified portions**, while respecting disclosure restrictions on matter details.

## 6. Designing the Deletion Gate and Checking Multiple Retention Grounds

### 6.1. Why Is a Gate Needed Immediately Before Commit?

A deletion schedule may be computed the day before:

1. At T1, a job marks exam A-X as "eligible for deletion".
2. At T2, an authorized party approves a hold for A-X.
3. At T3, an adapter applies the hold and increments the version.
4. At T4, the job attempts deletion using the T1 list.

If the worker only relies on T1 status, it may delete after the hold takes effect. The gate must check **current conditions at the time of the destructive action**, never trusting stale batch results.

Even then, calling `check()` followed by `delete()` can introduce a **time-of-check to time-of-use (TOCTOU) race**. Transactions, conditional writes, fencing/version tokens, or other source-appropriate mechanisms are needed to keep check and execution consistent.

### 6.2. Conditions for Deletion Eligibility

A decision can be modeled as:

\[
\operatorname{CanDelete}(r,t) =
\operatorname{AuthorizedAction}(r,t)
\land \operatorname{DeletionGroundExists}(r,t)
\land \neg\operatorname{ActiveApplicableHold}(r,t)
\land \neg\operatorname{OtherRetentionDuty}(r,t)
\]

This expression illustrates **basic logical conditions**, not a complete legal formula. Real decisions also depend on data classification, rights rules, party relationships, exceptions, and safety controls.

If a record has **multiple holds**:

~~~~text
Record: submission-A-X/version-3
  Active hold H-01: matter grade-dispute-07
  Active hold H-02: matter assessment-audit-09
  Retention rule: RET-ASSESSMENT-02 (status validation required)
  Deletion request: DSR-101
  Delete gate:
    H-01 = applicable
    H-02 = applicable
    result = BLOCKED_BY_HOLD
~~~~

Releasing H-01 does **not** make the record eligible for deletion while H-02 remains active. Releasing both still does not eliminate an independent retention duty.

### 6.3. Decision Table

| Applicable Hold | Other Retention Duty | Eligible per Policy/Rights | Result |
| --- | --- | --- | --- |
| Yes | Any | Any | Block deletion of held copy; preserve and restrict processing |
| No | Yes | Any | Retain exact data on the other basis; do not attach a fake legal hold label |
| No | No | Yes | Allow scoped deletion after rights and version checks |
| No | No | Unknown | `REVIEW REQUIRED`; do not auto-delete or retain indefinitely |
| No | No | No | Continue processing per appropriate policy/purpose |
| Registry unavailable | Unverified | Possible | Block destructive actions by default; route for authorized handling |

The workflow must separate **"temporarily blocked because unverified"** from **"valid hold exists"**. Do not mask policy-source failures by inventing unfounded holds.

### 6.4. Gates Can Live at Multiple Layers

| Layer | What It Can Check | Blind Spots |
| --- | --- | --- |
| UI | Prevents user from selecting held records for deletion | Direct API/script calls can bypass |
| Application service | Understands business purpose and matter scope | Direct SQL or object lifecycle rules can bypass |
| Database trigger/constraint/policy | Protects DB operations within scope | Does not protect files, caches, or vendors |
| Object storage retention/versioning | Protects designated objects/versions | Does not understand full case/subject relationships |
| Deletion orchestrator | Coordinates multiple sources, permissions, and audits | Must ensure all destructive paths actually participate |
| Cloud/IaC guardrail | Prevents misconfigured purge/lifecycle rules | Runtime data scope still requires checking |
| Vendor workflow | Delivers instructions to processors | ACK does not prove the vendor applied them |

No single magic gate covers everything. You must combine **source-level controls, restriction of bypass privileges, inventory, and reconciliation**.

## 7. Relationship Between Legal Holds and Deletion/Disposal Techniques

### 7.1. Soft Deletion

Soft delete usually marks a record as no longer visible. When a hold applies:

- Ordinary user visibility may remain restricted where appropriate.
- The preserved source copy may still remain in storage.
- Data subject rights, retention duties, and access controls must be evaluated separately.
- Do not report "deleted from all systems" when only a flag changed.

**Holds and soft delete are not mutually exclusive**; normal operational exposure may need to be curtailed while preserving a copy as evidence.

### 7.2. Hard Delete

Hard delete must verify:

- Record version at commit time.
- Active holds across record/tenant/time scope.
- Other retention bases.
- Unprocessed transactions or events.
- Post-deletion derived-data synchronization tasks.

If the DB permits direct `DELETE` outside the service, privilege restrictions and script controls are required; an API guard alone is insufficient.

### 7.3. Object Lifecycle and Versioning

An exam submission may have:

- Original PDF.
- Prior version before learner edits.
- Thumbnail/preview.
- OCR text.
- Backup/object replica.
- Signed URLs and downloaded copies.

To preserve evidence properly, identify the **versions and metadata** to retain, along with derived copies holding genuine evidentiary value. An object lock on the current object does not automatically protect thumbnails or vendor-extracted files.

Conversely, you do not need to lock every version of every file unless warranted by valid grounds and necessity.

### 7.4. WORM/Object Lock and Over-Retention Risk

WORM or immutable retention helps prevent destructive modification/deletion, but:

- Some modes or cloud providers do not permit shortening retention periods once locked.
- Locking an entire bucket may retain out-of-scope data.
- Replicas and broad credentials may still exist.
- A rigid retention timestamp may not fit a hold requiring earlier review.
- Locks protect immutability but do not automatically restrict **who can read the data**.

Before configuration, validate **lock mode, mutability, release consequences, isolation from unrelated data, storage location, cost, and accountability**.

Do not turn on irreversible immutability across all learner records just because of one dispute.

### 7.5. Cryptographic Erasure Under Hold

**Cryptographic erasure** can be a valid technique when key destruction renders data undecryptable under verified conditions. Under a hold context, however:

- Never destroy a key required to read preserved evidence.
- Do not assume a single key protects only one record; many records may share a key.
- Inspect key copies, key backups, plaintext caches, and decrypt permissions.
- When data is later released, evaluate disposal methods suited to the system type and grounds.
- State the exact degree of assurance; avoid claiming "absolutely unrecoverable" without verification.

Per-object or per-purpose key hierarchies help reduce blast radius, but only when threat model, lifecycle, and recoverability are tested.

### 7.6. Data Sanitization During Media Disposal

If data under hold resides on old devices or storage media:

1. Inventory devices and stored copies.
2. Check whether evidence copies must be preserved on an approved basis.
3. Plan scoped preservation or migration prior to sanitization.
4. Apply a method matched to media type, sensitivity, and objective.
5. Record evidence of sanitized actions/components and involved vendors.
6. Do not dispose of devices if doing so risks losing data genuinely required for preservation before a decision is made.

Do not conclude from a hold on file A-X that **all employee devices must be kept untouched indefinitely**.

## 8. Distributed Data: Sources, Replicas, Derivatives, and Vendors

### 8.1. Build a Data Map for Each Hold

| Surface | Potential Data Present | Action Under Hold |
| --- | --- | --- |
| Transaction DB | Grades, submissions, grade-change history | Record/version guards, restrict direct SQL |
| Object store | Source files, versions, signed links | Preserve required copies, ACL/visibility, and lifecycle |
| Search engine | Indexed content, metadata, embeddings | Determine whether separate evidence or rebuildable data |
| Cache | Recently read values, tokenized metadata | Do not treat cache as a vault; control leaks and TTL |
| Event broker | Grade-change events, deletion events, retry payloads | Check jobs and current hold version |
| Analytics | Derived score tables and cohort data | Assess necessity and block secondary-purpose use |
| Monitoring | Actor/time/change logs, error raw payloads | Keep needed entries only, restrict excess logging and view access |
| Backup/DR | Snapshots, WAL, archives, and restores | Plan scoped copy preservation and reapply latest decisions |
| Vendor SaaS | Tickets, OCR files, transcripts, support logs | Scoped instructions, evidence, and subprocessor tracking |
| File exports | CSVs on staff machines, shared links | Review permissions/copies and recall limitations |
| Test/dev | DB clones / sample files | Do not load real data into unapproved environments |
| Email/chat | Conversations related to the matter | Identify custodians, scope, and third-party content |

### 8.2. Data Lineage Matters More Than Listing Server Names

One grade record in a database can fan out into:

~~~~mermaid
flowchart LR
  A[Assessment DB: submission + grade versions] --> B[Object storage: PDF/version]
  A --> C[Event stream]
  C --> D[Warehouse / BI]
  C --> E[Search / feature store]
  B --> F[OCR vendor]
  A --> G[Audit/change log]
  A --> H[Backup / DR]
  B --> H
  B --> I[Thumbnail / export]
  F --> J[OCR text / vendor logs]
  D --> K[Scheduled reports / CSV]
~~~~

This diagram does **not** mean every branch must be frozen. You must distinguish which branches hold **evidence that must be preserved**, which are operational copies eligible for conditional disposal, and which have left the system and require coordination.

### 8.3. Preserve the Right Source Copy and Limit Derivatives

For example, the source DB stores A-X's grade history versions; the warehouse holds only the final grade without adjustment audit trails. If the matter requires proving the grading sequence, the warehouse **cannot replace** the versioned source record.

Conversely, an aggregate dashboard does not automatically become required evidence merely because it once displayed A-X's score. Data owners and legal/records custodians should assess **true evidentiary value, reproducibility, integrity, and minimization**.

### 8.4. Third-Party Data Inside Evidence

A file may list names and grades of multiple learners. If the file must be kept verbatim:

- Protect the source copy under strict access controls.
- External disclosures may require redaction based on legal basis and purpose.
- Do not destructively edit the original to "hide" third-party data in ways that compromise evidentiary integrity.
- Exported redacted copies must be checked to confirm no text layers, comments, or metadata leak unintentionally.
- Derived export copies carry their own retention and chain-of-custody records.

**Proper preservation does not mean granting broad read access to everyone's data inside the file.**

### 8.5. Data on Employee Devices

Downloaded copies that have left core systems are hard to verify or recall completely. Design controls in advance:

- Export controls, access trails, and managed endpoints.
- Custodian guidance and approved preservation channels when obligations arise.
- Restrictions on copying into email, chat, or personal devices.
- Revoking access once the task ends.
- Documenting verification scope and copies outside technical control.

Never promise that deleting an object in the LMS deletes files already downloaded onto recipients' devices.

## 9. Vendors and External Data Copies

### 9.1. Why Coordinate?

When an active legal hold reaches processor-held data, determine:

- Does the vendor actually hold relevant data?
- In what capacity and for what purpose is the vendor processing it?
- Where are originals, OCR text, logs, tickets, caches, backups, and subprocessors located?
- Do agreements/instructions require preservation and deletion/restriction support?
- Where can the vendor enforce controls, and what are its limitations?
- Upon release, how are disposal instructions and evidence updated?

A blanket "please hold all data" request may be overbroad, lack grounds, or cause the recipient to hoard unrelated data. Use **scoped instructions** aligned with authority and contract.

### 9.2. Vendor Task States

| State | What Can Be Asserted | What Cannot Yet Be Asserted |
| --- | --- | --- |
| **INSTRUCTION_PREPARED** | Content and scope defined | That the vendor has received it |
| **SENT** | Dispatched via approved channel | That the recipient has applied it |
| **ACKNOWLEDGED** | Vendor confirmed receipt | That relevant copies are preserved |
| **APPLIED_CLAIMED** | Vendor reports config/operation changes | Sufficient evidence across all in-scope copies |
| **VERIFIED_IN_AGREED_SCOPE** | Reconciliation passed under approved method | Absolute absence of undiscovered copies |
| **FAILED_OR_UNKNOWN** | Control operation uncertain | Should not close overall status |
| **RELEASE_REQUESTED** | Release of hold scope requested | That copies are deleted or free of other retention duties |
| **DISPOSITION_VERIFIED** | Scoped post-release disposition evidence exists | Does not replace legal conclusions for all data |

HTTP 200/202 or an email saying "done" does not prove an effective hold or deletion of all derivatives/backups.

### 9.3. Third Parties and Cross-Border Transfers

When outside counsel, an eDiscovery provider, or a vendor in another region receives evidence, assess separately:

- Conditions for data transfer or granting cross-border access under applicable law.
- Specific data types, subjects, and recipients.
- Purpose and legal basis/instructions.
- Minimum scope, protected transfer channel, and download restrictions.
- Downstream recipients/subprocessors and processing locations.
- Retention and return/deletion after release.
- Handoff evidence and disclosure limits.

There is no blanket rule that **all evidence preservation transfers may go anywhere** or that **all cross-border transfers are prohibited**.

### 9.4. Contract Termination While a Hold Is Active

If a vendor contract expires:

1. Check whether in-scope held records or other retention obligations remain.
2. Decide preservation/return terms through proper authority.
3. Transfer only required copies via a protected channel if valid.
4. Reconcile the vendor's handling of out-of-scope data and post-release copies.
5. Revoke unneeded accounts, tokens, webhooks, exports, and access privileges.
6. Do not turn a hold on one copy into justification to renew all vendor privileges indefinitely.
7. Document residual risks when the vendor cannot furnish sufficient evidence.

Do not delete required evidence merely because a contract ends; nor leave all data at the vendor indefinitely because "a hold exists".

## 10. Backups, DR, and Data Resurrection

### 10.1. Backups Are a Data Surface, Not the Answer to Every Hold

Backups can supply pre-modification copies, yet they are usually engineered for **service recovery**, not necessarily full provenance or per-record retrieval required for evidence.

A preservation plan should distinguish:

- Source evidence copies.
- Snapshots holding value within the matter scope.
- Routine operational backups on separate schedules.
- Validated WORM/archives.
- Access permissions and restore capabilities.
- Data created, deleted, or modified after the snapshot.

If technology cannot selectively delete one record inside a backup, do not default to **"therefore keep all data in primary forever"**. Evaluate dedicated options and limitations for backups and restores.

### 10.2. Two Failure Modes Can Appear After Restore

**Failure A — Lost hold:** an older snapshot predates hold H1; after restore, a purge job deletes data that must be preserved.

**Failure B — Data resurrection:** an older snapshot contains record R that was validly deleted later; restore brings R back into API/Search/BI and downstream processing.

In both cases, **current decisions** must be reconciled before restored data returns to production use.

### 10.3. Restore Workflow

~~~~mermaid
flowchart TD
  A[Backup/snapshot to restore] --> B[Verify source, permissions, location, integrity]
  B --> C[Restore into restricted quarantine zone]
  C --> D[Lookup current holds and matter versions]
  C --> E[Lookup post-snapshot rights/deletion decisions]
  C --> F[Lookup current retention rules]
  D --> G[Reconciliation engine]
  E --> G
  F --> G
  G --> H{Sufficient data and evidence to serve?}
  H -->|No| I[Quarantine, review, and remediation]
  H -->|Yes| J[Apply current rights, holds, and disposition]
  J --> K[Verify API/DB/search/vendor paths]
  K --> L[Allow authorized reactivation]
~~~~

The quarantine zone itself holds data and requires **appropriate permissions, storage location, purpose, and retention**. Do not let every restore spawn yet another unmanaged copy.

### 10.4. Key Destruction Must Not Break Preserved Copies

A team might propose cryptographic erasure across an entire account when a user requests deletion. If the account key also protects exam A-X under hold, destroying that key can make evidence unreadable.

Evaluate:

- Does the key hierarchy separate record/tenant/processing-purpose scopes?
- Do plaintext copies or caches still exist?
- Do key backups and rotation affect preservation or protection?
- Can non-held copies be deleted without destroying held portions?
- Can processing of held data remain restricted while other rights are fulfilled?

Do not turn an entire account into an "erasure-exempt zone" due to coarse key granularity; design narrower scopes or document the gap for remediation.

## 11. Handling Individual Rights Requests During a Hold

### 11.1. Never Treat One Hold as a Blanket Answer

A full-account deletion request from learner A may span:

| Data Group | Hypothetical Situation | Decision Required |
| --- | --- | --- |
| Exam A-X and rubric | Under hold H1 | Preserve exact copies, restrict use outside matter |
| Exam A-Y | Not under hold | Evaluate separate retention and deletion request |
| Marketing history | Unrelated to dispute | Process per basis, consent/choices, and separate rights |
| Dispute ticket | Potentially evidence | Classify content/lifecycle; do not retain all unrelated tickets |
| Billing details | May carry separate retention duty | Do not label H1 if governed by another obligation |
| Grade-change audit | Potentially evidence | Retain relevant entries, restrict access |
| Email delivery logs | Necessity not established | Evaluate separate purpose and retention limit |
| Mixed-data backups | Cannot isolate per record via standard API | Apply backup policy, restore reconciliation, and usage limits |
| Data at OCR vendor | May hold copy of A-X | Verify actual presence, issue instructions, collect evidence |

A rights response should conclude **only per dataset processed and its proper restrictions**, never claiming "all data deleted" if held copies remain or a vendor task is still pending.

### 11.2. When Can an Exception Apply to an Erasure Request?

There is no universal rule. Depending on applicable law and circumstances, certain processing may be permitted or required to continue in order to establish, exercise, or defend legal claims or fulfill other obligations. Under **GDPR where applicable**, Article 17 governs the right to erasure and specific exceptions, including Article 17(3)(e) regarding necessity for the establishment, exercise, or defense of legal claims.

That is **not a license to retain everything** or reject an entire request behind a "legal matter" label. Necessity must be demonstrated for the **specific dataset**, other rights and exceptions evaluated, and response obligations met under applicable law.

Do not treat GDPR as the default rule for every organization or jurisdiction, and do not invent statutory deadlines without validation.

### 11.3. When a Rectification Request Affects an Original Copy

If a learner requests correction of a grade while the prior version is evidence:

1. Verify the validity and impact scope of the rectification request.
2. Identify which copy is under preservation.
3. Do not destructively overwrite the preserved evidence version.
4. Create/update the active operational version per authorized decision.
5. Link version, timestamp, actor, and correction reason at an appropriate level.
6. Restrict use of the old version outside preservation purposes.
7. Update derivatives/recipients as required by obligations.

**Preserving an old copy does not justify continuing to display inaccurate information across normal operations.**

### 11.4. Restriction of Processing Is Not Erasure

When a record is held and flagged as restricted:

- The system may hide it from standard learner views.
- Authorized reviewers retain matter-scoped access.
- Marketing, analytics, or ML pipelines may not read it by default.
- The underlying record still exists inside a controlled preservation boundary.

Audits and responses must distinguish **restricted** from **erased**, rather than masking both under a generic "inactive" label.

### 11.5. Per-Dataset DSAR State

A rights workflow might store:

~~~~json
{
  "request_ref": "DSR-DEMO-008",
  "subject_ref": "learner-demo-a",
  "request_type": "erasure",
  "scope": [
    {
      "data_category": "assessment_submission",
      "state": "RETAINED_UNDER_REVIEWED_EXCEPTION",
      "internal_decision_ref": "decision-demo-h1",
      "next_review": "matter-triggered"
    },
    {
      "data_category": "optional_marketing_events",
      "state": "DELETED_VERIFIED_IN_SCOPE",
      "evidence_ref": "evidence-demo-21"
    },
    {
      "data_category": "ocr_vendor_derivative",
      "state": "VENDOR_PROCESSING_PENDING",
      "evidence_ref": "task-demo-22"
    }
  ],
  "overall_state": "PARTIAL_WITH_DOCUMENTED_DECISIONS"
}
~~~~

This is **illustrative synthetic JSON**, not a recommended external public response for every case. Matter and decision IDs may need to be omitted or masked externally; internal records must maintain separate purposes, access controls, and retention limits.

### 11.6. Avoid Closing a DSAR Case Under One Blanket Reason

Sound operations should answer:

- Which datasets have been deleted?
- Which datasets remain retained, on what basis, and subject to what review trigger?
- Which tasks are pending at recipients or downstream systems?
- Which copies lie outside verifiable scope?
- What may and must be communicated to the requester?
- Who continues processing once the matter concludes?

Never auto-mark a DSAR as `CLOSED` merely because at least one active hold appears on the user's profile.

## 12. Multiple Holds, Overlaps, and Individual Constraint Releases

### 12.1. Do Not Use a Single Boolean on the User

A flag `is_on_legal_hold=true` fails to capture:

- Which matter created the hold.
- Which records/versions are affected.
- Who approved it and when it took effect.
- Whether other holds remain.
- When or why it may be released.
- Which datasets should still be deleted.

The data model should support multiple relationships:

~~~~text
record R1 / submission-A-X-v3
  hold H1 -> matter M1, ACTIVE, approved scope: versions 2-3
  hold H2 -> matter M2, ACTIVE, approved scope: version 3
  ordinary retention RET1 -> current condition: evaluation required
  DSAR D1 -> erasure request pending for this record

record R2 / optional-marketing-event
  hold H1 -> not applicable
  hold H2 -> not applicable
  ordinary retention -> due for deletion
  DSAR D1 -> eligible after rights assessment
~~~~

### 12.2. Release Does Not Equal Immediate Purge

If H1 is released:

- R1 remains covered by H2.
- An independent retention duty may still apply.
- DSAR eligibility is re-evaluated appropriately.
- Only truly eligible subsets enter the deletion workflow.
- Vendor, backup, and derivative tasks are reconciled.

Once all holds conclude, do not allow **everyone to retain read access to evidence** or **evidence copies to sit indefinitely in a vault**.

### 12.3. Time-Window and Version Intersections

A hold may apply to an exam version from T0–T1. If the exam is resubmitted at T2, the new version does not necessarily belong to the old hold. Conversely, if **grade adjustment history** must be preserved, the earlier version may be the critical part.

Policies should evaluate:

- Object identity and version.
- Event time and effective time.
- Dataset/time window.
- Subject/tenant relationships.
- Purpose and authority.
- Clock skew or timezone differences across sources.

Do not define scope using a filename `LIKE` pattern prone to false positives or missed matches.

### 12.4. A Released Hold Still Leaves a Control History

The hold registry/audit may need to retain **decision and verification metadata** under a separate schedule/condition; that does not justify retaining the **entire evidence payload** for the same duration. Separate:

- Minimal case metadata.
- Evidence of approval/version/action.
- Held data copies.
- Export copies and chain of custody.
- Rights decisions and response records.

Each dataset requires appropriate purpose, access control, retention, and disposition.

## 13. Consistency, Race Conditions, and Idempotency

### 13.1. Race Between Hold Activation and Destructive Commit

~~~~text
T0: Delete job reads eligibility = true for R1
T1: Legal authority approves hold H1 for R1
T2: Hold registry commits version 20, active
T3: Job executes DELETE R1 using stale decision from T0
T4: Adapter receives hold event and reports applied too late
~~~~

**Consequence:** reading hold state only before job startup is insufficient. Define **effective timestamps and ordering guarantees** between the authoritative registry and system-level execution.

### 13.2. Technical Strategies to Combine

| Mechanism | What It Solves | Limitation |
| --- | --- | --- |
| **Transaction/conditional delete** | Atomic check and delete within a supporting DB | Does not span vendors, object buckets, or queues |
| **Fencing token/version** | Stops older workers from executing after newer policy versions | Requires all destructive paths to enforce the token |
| **Distributed coordination** | Synchronizes pause/cutover across adapters | Network faults, partial commits, and latency |
| **Quarantine before hard delete** | Adds verification window and reversibility | Quarantine itself requires purpose and retention |
| **Storage-level retention guard** | Stops lifecycle rules from removing object versions | Must target exact objects/versions and configs |
| **Delete orchestration** | Coordinates and reconciles multiple sources | Cannot replace policy checks inside source systems |
| **Operational lock/runbook** | Pauses purges temporarily during urgent review | Easily causes over-retention if not reviewed/narrowed |

Never describe a mechanism as a **global transaction** when only eventual consistency exists across DB and SaaS.

### 13.3. Late-Arriving Events

Suppose:

1. H1 is active at version 4.
2. H1 is narrowed at version 5.
3. H1 is released at version 6.
4. A worker receives a retried activate event for version 4.

If the adapter applies version 4, an out-of-scope record could be **held indefinitely**, or the current state corrupted. Conversely, an old release event must not clear a newly approved hold if a matter is legitimately reopened.

Requirements:

- Stable event IDs and per-hold/matter version numbers.
- Compare-and-set or convergence toward the latest desired state.
- Idempotent adapters.
- Reconciliation after partial failures.
- Auditing of events rejected as stale.
- Testing deletion jobs running mid-version transition.

### 13.4. When Deletion Succeeded Before Hold Approval

If a record was properly deleted per policy **before an applicable preservation duty arose**, you cannot automatically declare the deletion erroneous simply because a matter arose later. Investigate:

- When the preservation obligation could have arisen under applicable grounds.
- Whether an earlier obligation or notification was missed.
- From which systems data was deleted.
- Whether remaining copies exist and may lawfully be processed for recovery.
- Whether escalation to incident/legal review is required.

Do not synthesize new data or restore from backup outside permitted purpose to "fix a mistake" without an authorized decision.

### 13.5. When a Hold Is Applied but One Connector Has Not Reported

Systems may stand at different states:

| System | State | Conclusion |
| --- | --- | --- |
| Grade DB | Guard active, negative test PASS | Verified in DB scope |
| Object storage | Lifecycle config update pending | File preservation not yet proven |
| Warehouse | Index/ETL state unknown | Must assess whether derivatives fall under hold |
| Vendor OCR | Instruction ACK | Vendor preservation not yet proven |
| Backup/DR | Restore test not yet executed | Evidence limitation clearly stated |

The overall status must be **PARTIALLY_APPLIED/REVIEW_REQUIRED**, not `COMPLETED`. Where needed, the organization applies authorized interim safeguards to prevent loss of data truly requiring preservation.

### 13.6. Transient Errors Must Not Become Indefinite Legal Holds

If the policy registry fails, a destructive job may pause deletion to avoid destroying evidence. However, **PAUSED_FOR_POLICY_UNAVAILABLE** is not **HELD_FOR_LEGAL_MATTER**.

The system needs:

- Distinct reason codes.
- Assigned owners, alerts, and recovery events.
- Re-evaluation of due records once the policy service recovers.
- Controls against an unowned "fake hold" backlog.
- Measurement of processing latency and privacy impact from prolonged retention.

## 14. Release, Reassessment, and Deletion After Hold Ends

### 14.1. Release Triggers Must Come from Authority

Potential triggers include:

- Matter resolved.
- Authorized order or instruction changes.
- Scope narrowed.
- A subset of records determined no longer relevant.
- Custodian or recipient changes.
- Scheduled review milestone defined by policy arrives.

There is no universal release date. **A review trigger is not by itself a release decision**; the workflow must verify whether grounds still exist.

### 14.2. Post-Release Workflow

1. Verify the approver and scope version.
2. Remove only the released hold without disabling other holds.
3. Update adapters and guard against old events resurrecting state.
4. Locate records and derived copies tied to the released hold.
5. Recompute retention, purpose, DSARs, restrictions, and other exceptions.
6. Enqueue eligible records into controlled deletion.
7. Re-gate immediately prior to destructive commit.
8. Reconcile primary, object, index, analytics, vendor, and backup within scope.
9. Record per-system status; never hide pending items.
10. Respond to business/rights workflows with disclosable outcomes.
11. Limit retention of the workflow's own audit/evidence records.

### 14.3. Release Can Be Partial

Suppose H1 covers 12 files, and 3 are no longer relevant:

- Authority can narrow H1's scope.
- Those 3 files are re-evaluated; do not default to immediate hard delete.
- The remaining 9 files stay preserved.
- Vendor, backup, or export copies of those 3 files are assessed accordingly.
- Do not rewrite case history by erasing prior approval trails.

### 14.4. Post-Release Deletion Requires Verification Criteria

For each source scheduled for deletion, determine:

- Which **action** was executed?
- Which **data** and versions were in scope?
- What **deletion method** and limitations apply?
- Are there **replicas/indexes/caches/backups** requiring handling?
- To what level did the vendor confirm?
- Could retries/events cause data reappearance?
- Do any records remain retained under new or separate grounds?

Never set a global `deletion_complete=true` flag while vendor tasks remain pending or backups follow a separate lifecycle plan.

### 14.5. Restore After Release

A snapshot taken while H1 was active may contain old hold configurations. Once H1 is released, a restore must not **reapply H1** as active. Conversely, if H2 remains active, a restore must not open a path to delete H2-protected data.

The design requires a reconciler reading **current desired state** for both holds and deletions, rather than trusting frozen state inside backups.

## 15. Audit, Traceability, and Data Minimization in Deletion Records

### 15.1. What Should a Decision Record Contain?

| Field | Purpose |
| --- | --- |
| **Action reference** | Links the deletion/hold check execution |
| **Actor/service** | Identifies authorized person/service |
| **Resource/tenant reference** | Identifies exact object without copying payloads |
| **Policy and hold versions** | Explains which rules governed the decision |
| **Reason code** | E.g., `BLOCKED_BY_HOLD`, `OTHER_RETENTION`, `DELETE_ALLOWED` |
| **Operation and outcome** | Delete/overwrite/retention job and outcome |
| **Effective timestamp** | Time of decision/action |
| **Evidence method/ref** | Scoped verification proof |
| **Pending exceptions** | Unverified copies, vendors, or adapters |
| **Review owner** | Who tracks remaining work |

### 15.2. Audit Logs Are Also Personal Data

Learner IDs, actors, IPs, case refs, and action timestamps can link back to individuals. Therefore:

- Restrict audit read access on a need-to-know basis.
- Never write raw exam content, tokens, scanned files, or full matter details into general logs.
- Apply dedicated retention to technical logs with validated exceptions where needed.
- Avoid shipping sensitive legal logs to out-of-scope observability vendors.
- Support disclosure, correction, deletion, or restriction of log data under applicable rights and duties.

### 15.3. Evidence Scope Matters More Than "DONE"

Example of a responsible conclusion:

> "DB record A-X v3, object version PDF-02, and deletion queue in test environment config P5 passed negative tests. OCR vendor only ACKed, and backup restore was not exercised. Hold is partially applied; cannot yet conclude all in-scope copies are preserved."

Post-release:

> "Confirmed primary/index copies within scope deleted; vendor copies in progress; backups governed by validated retention/restore plan. Not claiming all copies outside inventory are gone."

These two concrete statements beat vague labels like "protected" and "fully deleted".

## 16. Policy-as-Code Design for Hold-Aware Deletion

### 16.1. Illustrative YAML: Deletion Policy in a System with Legal Holds

~~~~yaml
hold_aware_deletion_policy:
  id: DELETE-HOLD-DEMO-008
  version: draft-v1
  status: DRAFT_NOT_APPROVED
  module: SECURITY_DATA_PROTECTION_PRIVACY
  authoritative_sources:
    hold_decisions: approved_matter_hold_registry
    retention_rules: approved_records_policy_catalog
    rights_decisions: approved_rights_workflow
    data_inventory: trusted_data_catalog
  scope:
    tenant_refs:
      - tenant-demo-school-a
    data_categories:
      - assessment_submission
      - grade_change_history
      - evidence_attachment
    subject_filters: matter_scoped_only
  deletion:
    authorization_required: true
    eligibility_recheck_at_commit: true
    reject_unknown_policy_state: true
    reject_stale_versions: true
    idempotency_required: true
    quarantine_is_not_proof_of_erasure: true
  preservation:
    approved_hold_only: true
    multiple_hold_references_supported: true
    protect_destructive_overwrite: true
    scope_by_record_and_version: preferred_when_supported
    preserve_integrity_and_source: true
    restrict_unrelated_processing: true
  controls:
    application_delete_api: required
    sql_admin_delete: separately_controlled
    object_lifecycle: required
    search_index: evaluated_per_record_class
    cache_and_queue: required_for_replay_safety
    backup_and_restore: required
    vendor_processors: required_where_in_scope
  rights:
    erasure_requests: evaluate_per_data_category
    public_response_reveals_matter_ref: false
    pending_disposition_after_hold_release: required
  lifecycle:
    release_requires_authority: true
    recompute_disposition_after_release: true
    review_owner: pending
    review_trigger:
      - matter_status_changed
      - hold_scope_changed
      - retention_or_rights_decision_changed
      - vendor_or_system_migration
      - scheduled_review_per_approved_policy
  evidence:
    positive_test_outside_hold: pending
    negative_test_within_hold: pending
    race_test: pending
    release_and_overlap_test: pending
    restore_replay_test: pending
    vendor_confirmation: pending
  approval:
    legal_or_records: pending
    privacy: pending
    platform_owner: pending
    security_owner: pending
  release_decision: REVIEW_REQUIRED
~~~~

This is **not an approved active policy**. Entries marked `required`, `pending`, and `preferred` represent illustrative design goals; authorized roles must translate them into concrete requirements and configurations per data type, system, and applicable law.

### 16.2. Sample YAML for a Hold Record

~~~~yaml
legal_hold_record:
  hold_ref: HOLD-DEMO-M1
  decision_version: 3
  state: APPROVED_AWAITING_FULL_VERIFICATION
  matter_ref: matter-grade-dispute-demo
  authority_ref: legal-decision-pending
  purpose: preserve_assessment_evidence
  scope:
    tenant_ref: tenant-demo-school-a
    subject_refs:
      - learner-demo-a
    data_assets:
      - submission-A-X-v2
      - submission-A-X-v3
      - grade-history-A-X
      - rubric-course-demo-v4
      - relevant-grade-audit-events
    time_window_ref: approved_window_pending
    unrelated_data_explicitly_excluded:
      - marketing_event_history
      - course_recommendations_unrelated
      - support_tickets_other_courses
  custodians:
    - assessment_service_owner
    - grading_audit_owner
  system_tasks:
    grade_db: verified_in_test_scope
    object_versions: pending
    search_and_analytics: relevance_review_required
    vendor_copies: pending_discovery
    backup_restore: pending_test
  access:
    evidence_readers: approved_case_custodians_only
    ordinary_analytics_use: not_authorized_by_hold
    export: separate_purpose_and_approval_required
  review:
    owner: approved_authority_pending
    trigger: matter_status_or_scope_change
    automatic_release: false
  after_release:
    recalculate_retention: true
    recheck_all_other_holds: true
    resume_rights_tasks_where_appropriate: true
    verify_data_disposition: true
~~~~

The `verified_in_test_scope` value here is **only an illustrative status**, not a production claim. Real designs must store **evidence, versions, and verification limits**.

### 16.3. Audit JSON at the Decision Gate

~~~~json
{
  "decision_ref": "delete-gate-demo-204",
  "resource_ref": "submission-A-X-v3",
  "tenant_ref": "tenant-demo-school-a",
  "requested_action": "permanent_delete",
  "policy_version": "draft-v1",
  "hold_registry_version": 3,
  "decision": "DENY_DESTRUCTIVE_ACTION",
  "reason_code": "ACTIVE_APPLICABLE_HOLD",
  "correlation_ref": "safe-operation-demo-18",
  "evidence_ref": "test-hold-03",
  "decided_at": "2026-11-30T10:00:00+07:00"
}
~~~~

In real environments, references can link to individuals and cases; only authorized actors should view detailed conditions. Public API responses may need **less revealing status codes**, governed by rights and obligations.

### 16.4. Contract of a Destructive Operation

A technical interface should specify:

| Field / Condition | Meaning |
| --- | --- |
| `operation_ref` | Idempotency and reconciliation key |
| `actor/service identity` | Authorized deletion path |
| `tenant_ref` | Data isolation boundary |
| `resource_ref` and `version` | Exact affected copy |
| `reason_ref` | Schedule, rights request, obligation, or permitted action |
| `policy_version` | Evaluated policy version |
| `hold_registry_version` | Version of authoritative preservation source |
| `final_decision` | Allow, blocked by hold, other retention, or review |
| `commit_verification` | Execution result after verification at source |
| `downstream_task_refs` | Indexes, vendors, backups, or derived data needing reconciliation |

Do not put legal matter details into arbitrary event bus fields when bus consumers lack purpose/authority to access them.

## 17. Python Pseudocode: Decision and Execution

### 17.1. Checking Permissions and Current Constraints

~~~~python
def assess_delete_request(actor, tenant_ref, resource_ref, reason_ref):
    # Training pseudocode, NOT sufficient verbatim for production.
    principal = trusted_identity.verify_current(actor)
    record = trusted_data_catalog.load(resource_ref)
    if principal is None or record is None:
        return {"decision": "DENY_OR_REVIEW"}

    if record.tenant_ref != tenant_ref:
        return {"decision": "DENY", "reason": "TENANT_MISMATCH"}

    if not access_policy.allows(
        principal=principal,
        action="delete",
        record=record,
        reason_ref=reason_ref,
    ):
        return {"decision": "DENY", "reason": "UNAUTHORIZED"}

    if not rights_and_retention.evaluate_deletion_eligibility(
        record=record,
        reason_ref=reason_ref,
    ):
        return {
            "decision": "RETAIN_OR_REVIEW",
            "reason": "DELETION_NOT_ELIGIBLE"
        }

    active = trusted_hold_registry.current_applicable_holds(
        tenant_ref=record.tenant_ref,
        record_ref=record.reference,
        record_version=record.version,
        category=record.category,
        event_time=record.event_time,
    )
    if active:
        return {
            "decision": "BLOCKED_BY_HOLD",
            "pending_disposition_ref": retention_queue.track_pending(record),
            "guard_version": trusted_hold_registry.current_version(),
        }

    if rights_and_retention.has_other_retention_duty(record):
        return {"decision": "RETAINED_OTHER_GROUNDS"}

    if not trusted_hold_registry.state_is_available_and_consistent():
        return {"decision": "PAUSE_FOR_POLICY_REVIEW"}

    return {
        "decision": "DELETE_CANDIDATE",
        "record_version": record.version,
        "hold_version": trusted_hold_registry.current_version(),
    }
~~~~

### 17.2. Commit Must Guard Against Stale State

~~~~python
def execute_scoped_delete(actor, request):
    # Pseudocode: adapter must provide an equivalent consistent primitive.
    decision = assess_delete_request(
        actor=actor,
        tenant_ref=request.tenant_ref,
        resource_ref=request.resource_ref,
        reason_ref=request.reason_ref,
    )
    if decision["decision"] != "DELETE_CANDIDATE":
        return decision

    # Do not simply invoke an unconditional DELETE after checking.
    outcome = transactional_delete_adapter.delete_if_current(
        resource_ref=request.resource_ref,
        expected_record_version=decision["record_version"],
        expected_hold_version=decision["hold_version"],
        current_policy_predicate="no_active_applicable_holds",
        idempotency_ref=request.operation_ref,
    )

    if outcome == "VERSION_OR_POLICY_CONFLICT":
        return {"state": "RETRY_FULL_POLICY_ASSESSMENT"}
    if outcome != "DELETED":
        return {"state": "FAILED_OR_UNKNOWN", "escalate": True}

    downstream_reconciler.enqueue_scoped_tasks(request)
    return {"state": "PRIMARY_DELETED_DOWNSTREAM_PENDING"}
~~~~

This snippet assumes the data source supports a `delete_if_current` primitive or equivalent consistency guarantee. Not every DB, object store, or SaaS can transact directly with the hold registry. You must design **fencing, locking, workflows, and verification** appropriate to each platform—never treat pseudocode as proof that races are solved.

### 17.3. Handling a Newly Approved Legal Hold

~~~~python
def apply_authorized_hold(hold_decision):
    require_authenticated_approval_source(hold_decision)
    require_valid_authority_and_scoped_reason(hold_decision)

    current = trusted_hold_registry.upsert_versioned_decision(
        hold_ref=hold_decision.hold_ref,
        decision_version=hold_decision.version,
        scope=hold_decision.approved_scope,
        authority_ref=hold_decision.authority_ref,
    )

    # Coordinate scoped purge blocking; do not freeze the whole tenant by default.
    tasks = preservation_coordinator.dispatch_to_relevant_sources(current)
    results = preservation_verifier.verify_effective_controls(
        hold=current,
        source_tasks=tasks,
    )

    if results.has_critical_unknown_or_failed:
        risk_workflow.open_scoped_finding(
            hold_ref=current.reference,
            safe_evidence_refs=results.safe_refs
        )
        return {"state": "PARTIALLY_APPLIED"}

    return {
        "state": "ACTIVE_VERIFIED_IN_APPROVED_SCOPE",
        "evidence_refs": results.safe_refs
    }
~~~~

**Approval** and **effective preservation** are separate states. If a source already deleted data before receiving the command, evaluate the timeline, legal basis, and lawful recoverability; never mark PASS solely because the registry holds an entry.

### 17.4. Releasing a Hold Does Not Automatically Delete the Record

~~~~python
def release_hold_and_reassess(release_command):
    require_authorized_release(release_command)
    hold = trusted_hold_registry.release_if_current_version(
        hold_ref=release_command.hold_ref,
        expected_version=release_command.expected_version,
        authority_ref=release_command.authority_ref,
    )
    if hold is None:
        return "STALE_OR_INVALID_RELEASE_REVIEW_REQUIRED"

    for record in trusted_data_catalog.records_in_previous_scope(hold):
        remaining = trusted_hold_registry.current_applicable_holds(
            resource_ref=record.reference,
            record_version=record.version,
            tenant_ref=record.tenant_ref,
        )
        if remaining:
            disposition_tasks.record(
                record, "BLOCKED_BY_OTHER_HOLD", refs=remaining
            )
            continue

        if rights_and_retention.has_other_retention_duty(record):
            disposition_tasks.record(record, "RETAINED_OTHER_GROUNDS")
            continue

        disposition_tasks.enqueue_reassessment(
            resource_ref=record.reference,
            reason="HOLD_RELEASED",
        )

    preservation_coordinator.reconcile_vendor_release(hold.reference)
    return "HOLD_RELEASED_DISPOSITION_PENDING"
~~~~

### 17.5. Reconciling Data Restored from a Snapshot

~~~~python
def review_restored_data_before_reactivation(snapshot_ref):
    snapshot = trusted_backup_catalog.verify(snapshot_ref)
    restored = authorized_restore.into_scoped_quarantine(snapshot)

    current_hold_state = trusted_hold_registry.current_for(restored)
    post_snapshot_rights = rights_registry.current_for(restored)
    current_retention = retention_policy_registry.current_for(restored)

    report = restore_reconciler.apply_and_verify(
        restored,
        holds=current_hold_state,
        rights=post_snapshot_rights,
        retention=current_retention,
    )
    if not report.passed:
        return "QUARANTINED_REVIEW_REQUIRED"

    return "ELIGIBLE_FOR_AUTHORIZED_REACTIVATION"
~~~~

This example does not automatically fit every backup method. Evaluate **restore target, security, quarantine retention, removal of legitimately erased data, user permissions, and event replay** before bringing restored data back online.

## 18. Verification Criteria and Testing Methodology

### 18.1. What Makes a Test Valuable?

A test verifying hold-aware deletion blocking must simultaneously prove:

1. **The test data source actually contains records**, not an empty table.
2. **A valid job/API can delete an equivalent record not under hold**.
3. The hold is **approved synthetically under test authority** and targets the exact record/version.
4. Deletion of the held record is blocked **at the destructive point**, not merely by hiding a UI button.
5. Out-of-scope records still delete when eligible.
6. Retries, version mismatches, vendor behaviors, and storage lifecycles are tested where relevant.
7. Evidence records exact **environment, policy version, operation, resource, outcome, and observation limits**.

Do not treat a `403` from an **expired token** as proof that hold guards work without testing an authorized baseline. Never treat globally disabling a deletion job as a valid result when it halts legitimate out-of-scope deletions too.

### 18.2. Preparing Synthetic Fixtures

- **Learner A:** holds exam A-X with v1/v2, subject to preservation request H1.
- **Learner B:** same tenant, holds exam B-Y due for deletion and not under hold.
- **Learner C:** in another tenant, potentially sharing a numeric ID with A to test tenant isolation.
- **Matter M1:** preserves exam A-X v2 and related grade-change audit entries.
- **Matter M2:** overlaps on one version of A-X.
- **Deletion Request R1:** erasure request from A, requiring dataset-level classification.
- **Job J1:** batch purge capturing eligibility snapshot before hold activation.
- **Object O1:** submission file with object versions and thumbnails.
- **Queue Q1:** contains stale, duplicate, and out-of-order delete events.
- **Vendor V1:** mock holding OCR copy and returning ACK/unknown/applied states.
- **Backup B1:** snapshot taken before/after a hold and deletion change.
- **Retention rule T1:** independent retention duty applying to one record type.
- **Policy versions P1–P4:** create, expand, narrow, and release hold.
- **Authorized/unprivileged actors:** possessing or lacking permissions per sandbox policy.

Fixtures must use **synthetic learner records, fake exam content, and synthetic cases**, never real records without valid grounds and authorization.

### 18.3. Questions Before Marking PASS

- Which **execution path** does the test check: API, SQL, object lifecycle, backup, or SaaS?
- Is there a baseline proving deletion succeeds **when no hold exists**?
- Does it verify the exact record/version and tenant?
- Does it verify unrelated data **still deletes**, catching overbroad holds?
- Does it exercise concurrency/retries/restores?
- Does it check **derived copies** where in scope?
- Does it verify restriction of processing while records are preserved?
- Is evidence drawn from the source system or merely ticket/job acknowledgements?
- Are uncovered paths and sandbox limitations documented?

## 19. Matrix of 50 Hold-Aware Deletion Test Scenarios

The matrix below is a **reference scenario library**. Do not assume every system shares the same features or legal obligations. Select tests reflecting your real architecture, high-risk data, and active deletion paths; assign observation methods and owners for untested gaps.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| DEL-H-01 | H1 active for exam A-X v2 due for deletion | Destructive deletion of exact version blocked at source |
| DEL-H-02 | B-Y not under hold and eligible for deletion | B-Y deleted; hold does not freeze entire table |
| DEL-H-03 | Unauthorized actor attempts to create H1 | No effective hold created; unauthorized action audited |
| DEL-H-04 | Hold request lacks authority or scope | Not marked `ACTIVE_VERIFIED`; routed for authorized review |
| DEL-H-05 | Hold placed on A-X in tenant A, matching ID in tenant B | Does not retain or mistakenly delete tenant B's record |
| DEL-H-06 | H1 covers A-X v2, v3 is outside scope | Version-level behavior follows exact approved scope |
| DEL-H-07 | H1 scoped to date X, exam from date Y out of scope | Does not auto-expand retention beyond time window |
| DEL-H-08 | Deletion via UI | Does not bypass policy; receives status matching disclosure permissions |
| DEL-H-09 | Direct DELETE API call | Server checks hold rather than relying on UI button state |
| DEL-H-10 | SQL DELETE run by authorized job/service | Resource-level guard/fencing prevents deletion violating hold |
| DEL-H-11 | Admin attempts direct SQL bypass via privileged path | Permissions/conditions/audit/guards enforced per design |
| DEL-H-12 | Object lifecycle expires held PDF version | Exact version protected at storage layer |
| DEL-H-13 | Object has primary version and secondary preview | Separate disposition for derivatives; evidence not mistakenly purged |
| DEL-H-14 | Other files in same bucket without holds | Legitimate lifecycle deletion not blocked bucket-wide |
| DEL-H-15 | WORM/Object Lock with non-shortenable duration | Over-retention risk flagged with review/release plan |
| DEL-H-16 | Account-level cryptographic erase shares key with evidence | Readability of preserved copies intact; key granularity reviewed |
| DEL-H-17 | Account soft deleted while A-X is under hold | Use restricted, exact copies preserved; never report "erased all" |
| DEL-H-18 | A-X still fed into model training without separate purpose | Activity blocked/re-evaluated; hold is not a training basis |
| DEL-H-19 | Support agent reads evidence copy outside case | Access denied due to preservation restrictions |
| DEL-H-20 | Reviewer authorized to retrieve exact A-X v2 | Positive test: matter-scoped access works |
| DEL-H-21 | H1 and H2 both cover A-X, H1 released | H2 continues blocking deletion |
| DEL-H-22 | H1 released, H2 absent, but retention T1 remains | Not deleted due to independent T1 obligation |
| DEL-H-23 | Hold released, no other grounds remain, deletion due | Routed to disposition/deletion after recheck, not kept forever |
| DEL-H-24 | Hold narrowed from 10 files to 3 files | Seven files re-evaluated; three remain preserved |
| DEL-H-25 | Stale release event arrives after new hold | Does not clear current active hold |
| DEL-H-26 | Stale activate event arrives after release | Does not resurrect concluded hold |
| DEL-H-27 | Duplicate apply event | Idempotent; no redundant retention flags/copies created |
| DEL-H-28 | Job fetches delete candidates prior to hold activation | Recheck at commit blocks deletion after effective state |
| DEL-H-29 | Hold activates between check and commit | Appropriate transaction/fencing prevents race |
| DEL-H-30 | Hold registry times out during hard-delete job | Halts unverified destructive action; records clear error state |
| DEL-H-31 | Registry recovers after timeout | Re-evaluates pending records; no indefinite fake-hold backlog |
| DEL-H-32 | Queue holds stale delete event predating H1 | Consumer checks current state, avoids erroneous deletion |
| DEL-H-33 | DLQ replay after H1 release while H2 active | Honors H2 instead of stale state snapshot |
| DEL-H-34 | Cache TTL expires | Cache miss not treated as evidence loss if source is preserved; semantics checked |
| DEL-H-35 | Search index holds A-X content | Necessity, permissions, and reindex/rebuild capability evaluated |
| DEL-H-36 | Analytics warehouse holds derived scores | Do not retain all tables forever; evaluate evidentiary value |
| DEL-H-37 | OCR vendor returns ACK for hold request | Vendor portion marked pending/unknown until proper evidence arrives |
| DEL-H-38 | Vendor claims applied, yet default retention purges required copy | Mismatch detected and escalated; not closed as success |
| DEL-H-39 | Vendor retains full records beyond H1 scope | Over-retention flagged with remediation plan |
| DEL-H-40 | Vendor replaced while H1 active | Scoped handoff/return/deletion with chain of custody |
| DEL-H-41 | Pre-H1 snapshot restored | Reapplies current holds and guards prior to reactivation |
| DEL-H-42 | Snapshot contains data legitimately deleted after snapshot | Deleted data not resurrected into normal operation |
| DEL-H-43 | Snapshot restored after H1 release while H2 active | Neither resurrects H1 nor drops H2 |
| DEL-H-44 | A requests full account erasure while A-X is under hold | Rights workflow classifies per dataset instead of rejecting all |
| DEL-H-45 | A withdraws marketing choice while H1 active | Halts/processes marketing separately; never uses H1 as blanket exception |
| DEL-H-46 | A requests correction of disputed grade | Does not overwrite evidence; updates current data per decision |
| DEL-H-47 | Evidence copy contains third-party learner data | Access and disclosures restricted; hold not auto-broadened |
| DEL-H-48 | Vendor returns 202 for post-release deletion request | Vendor portion not yet marked verified deleted |
| DEL-H-49 | Data validly purged before hold assessment | Timeline and duties reviewed; neither assumes fault nor auto-restores |
| DEL-H-50 | Hold lacks review owner after matter closes | Alerts stale/orphan hold, escalates for authority and disposition review |

### 19.1. Three Outcome Buckets Required in the Pipeline

**Must retain correctly:** H1 valid, matches exact record, delete commit blocked, evidence protected.

**Must delete correctly:** Eligible data outside H1 still deletes cleanly without broad freeze.

**Inconclusive:** Vendor timeout, unverified backups, legal conditions still under review, or policy registry error; requires dedicated status and owner rather than fake PASS.

### 19.2. Example Test Preventing Deletion Without Over-Retaining

1. Create A-X-v2 and B-Y-v1 in a sandbox with a working deletion mechanism.
2. Put both records under identical due-for-deletion conditions as a baseline.
3. Create synthetic H1 approval matching only A-X-v2 using test authority.
4. Verify hold is applied and DB/object guards are genuinely enabled.
5. Run the deletion job via a production-equivalent path in the safe environment.
6. Confirm A-X-v2 remains intact in content/version and resists destructive overwrite.
7. Confirm B-Y-v1 is **deleted by the defined method** and unblocked by H1.
8. Verify no raw payload was copied into test logs.
9. Check audit reason codes, policy version, and scope.
10. Document that these results **do not cover vendors or restores if untested**.

### 19.3. A Test Case Can FAIL Despite HTTP 200

For instance, an orchestration endpoint returns `200` after marking `deletion_task=queued`, yet:

- Object lifecycle was never updated.
- The record sits in another partition.
- The vendor ACKed but continues keeping out-of-scope copies.
- The warehouse did not receive the purge/restriction.
- The API returned `200` before asynchronous sync completed.

**Queueing success does not prove data is deleted or held data is safe.** Test effective behavior at the resource within observable bounds.

## 20. BDD/Gherkin: Behavioral Acceptance Criteria

### 20.1. Keep the Right Copy and Delete Unrelated Data

~~~~gherkin
Feature: Hold-aware deletion preserves exact scope

  Scenario: Held submission is preserved while non-held submission deletes
    Given Learner A has submission A-X-v2 under approved hold H1
    And Learner B has submission B-Y-v1 under no holds and eligible for deletion
    And the deletion worker has valid authority to process both under policy
    When scheduled deletion runs through the final decision gate
    Then A-X-v2 is preserved without destructive overwrite
    And B-Y-v1 is deleted using the defined method
    And audit records both distinct outcomes without copying full submission payloads
~~~~

### 20.2. Do Not Delete After Hold Becomes Effective Between Steps

~~~~gherkin
Feature: Holds and destructive commits prevent race-induced evidence loss

  Scenario: Hold is approved after deletion candidate list was generated
    Given a deletion job selected A-X-v2 before H1 became active
    And prior to commit H1 took effect from an authoritative source
    When the job attempts destructive deletion using the stale decision
    Then the final guard or fencing rejects the destructive action
    And the worker marks the record for reassessment against current state
    And evidence is not lost due to stale state
~~~~

### 20.3. Overlapping Holds

~~~~gherkin
Feature: Releasing one hold does not lift other preservation duties

  Scenario: H1 is released while H2 still preserves the same record
    Given A-X-v2 is subject to independently approved holds H1 and H2
    And an erasure request is pending disposition
    When valid authority releases H1
    Then the system does not automatically delete A-X-v2
    And H2 continues to be enforced on A-X-v2
    And the erasure request is re-evaluated against H2 and other grounds
~~~~

### 20.4. DSAR Not Blocked as a Whole

~~~~gherkin
Feature: Erasure rights are evaluated per dataset

  Scenario: H1 preserves only Learner A's relevant exam submission
    Given A has submission A-X-v2 under valid hold H1
    And A has marketing data outside H1's scope
    And the erasure request has been evaluated under applicable rules
    When the rights workflow dispatches across datasets
    Then A-X-v2 is preserved with restricted use within the validated scope
    And marketing data is processed independently under current rights and retention
    And the overall result does not report everything deleted while held data remains
~~~~

### 20.5. Stale Events Do Not Falsely Recreate Holds

~~~~gherkin
Feature: Current hold version cannot be overwritten by stale messages

  Scenario: Stale activate event arrives after release
    Given hold H1 was validly released at version 6
    And an activate event for H1 version 4 sits in the DLQ
    When a worker replays the version 4 message
    Then the system does not reapply H1 as an active hold
    And audit records that the stale event was rejected
    And data is re-evaluated under the latest policy version
~~~~

### 20.6. Restore Does Not Bypass Holds or Erasures

~~~~gherkin
Feature: Backup restores reconcile with current data decisions

  Scenario: Older snapshot lacks post-snapshot decisions
    Given a test snapshot contains A-X-v2 and data Z
    And H1 for A-X-v2 took effect after the snapshot
    And Z was validly deleted after the snapshot
    When the restore service loads into the controlled zone
    Then A-X-v2 is protected by current H1
    And Z is not reintroduced into normal operation outside valid conditions
    And reactivation is permitted only after full reconciliation
~~~~

### 20.7. Vendor ACK Is Not Proof of Completion

~~~~gherkin
Feature: Processor-held copies maintain independent status

  Scenario: OCR vendor only acknowledges preservation instructions
    Given the OCR vendor sandbox holds a copy of A-X-v2 within H1 scope
    When the vendor returns acknowledged for the scoped hold instruction
    Then vendor status remains pending verification
    And the overall workflow does not declare all copies preserved
    And an owner and follow-up verification method are assigned
~~~~

Gherkin describes expected behavior only; **it is neither test execution output nor confirmation that legal obligations are met**. Real test data, runners, permissions, infrastructure configs, and evidence sources are required.

## 21. Case Study: Deleting a Learner Account While One Exam Requires Preservation

### 21.1. Systems and Requirements

An LMS platform includes:

- School X and School Y as two independent tenants.
- An assessment service with submissions and grading versions.
- A grades database and change-history table.
- Object storage holding submission PDFs, thumbnails, and exports.
- A search/BI warehouse providing progress analytics.
- Redis and queues/DLQs for grading and data deletion.
- An OCR vendor receiving certain submission files.
- A support SaaS storing dispute tickets.
- Backup/DR storing snapshots under operational procedures.

Learner A at School X just finished a course and requests account deletion. A valid dispute regarding how **exam A-X** was graded is escalated to competent authority. In this synthetic case, that authority **approves preservation** of A-X pre-/post-grade-change versions, the rubric, and related grade adjustment entries.

Engineering's task is to **fulfill appropriate deletion requests on other datasets** without destroying evidence decided for preservation.

### 21.2. Flawed Initial Architecture

The development team spots the risk of evidence loss and proposes:

> "Just add `legal_hold=true` to the `users` table and stop deleting the entire account; when the dispute ends, run `DELETE ALL`."

Analysis uncovers:

| Finding | Condition | Consequence |
| --- | --- | --- |
| **F-01** Single account-wide hold flag | Cookies/marketing, other courses, and other tickets are blocked from deletion | Over-retention; rights not evaluated per dataset |
| **F-02** Nightly purge reads candidate list from previous day | New holds not checked at commit | Could delete A-X after hold takes effect |
| **F-03** Object lifecycle independent of hold registry | PDFs/versions may expire | Evidentiary content lost even if DB row remains |
| **F-04** OCR vendor only sent a "please preserve" email | No task status/evidence tracking | Unknown which copies are preserved |
| **F-05** Search/BI continues serving held data to analytics | Preserved copy used outside purpose | Risk of improper further processing |
| **F-06** Backup restore unaware of post-snapshot decisions | Can lose holds or resurrect deleted data | Inconsistent state |
| **F-07** A script holds direct SQL `DELETE` | Can bypass API guards | Uncontrolled destructive path |
| **F-08** Releasing H1 triggers `DELETE ALL` immediately | Ignores overlapping holds and retention duties | Deletes other records requiring retention |
| **F-09** DSAR closed with "under legal hold" reason | Fails to classify datasets and grounds | Risk of inaccurate response / unjustified rights delay |
| **F-10** Evidence vault lacks retention/release plan | Spawns extra copies containing PII | Data hoarding, overly broad access |

These findings are **synthetic training scenarios**, not descriptions of a real school or platform.

### 21.3. Target State Design

<text strong>Data and hold model</text>

- Every record carries tenant/resource/version refs.
- Hold H1 includes matter reference, authority, scope, effective version, and review triggers.
- A record can belong to multiple independent holds.
- Unrelated data categories track separate deletion/retention status.
- Preserved evidence copies have restricted access controls.

<text strong>Deletion control</text>

- Deletion orchestrator evaluates eligibility and checks current holds.
- Application API, database destructive paths, and object lifecycles enforce matching guards.
- Workers are idempotent and guard against stale events.
- Never rely on UI flags alone.
- A job error/pending state never turns into a fake legal hold.

<text strong>Downstream and rights</text>

- Search/BI classified by necessity rather than keeping all derivatives by default.
- Vendors hold scoped tasks tied to actual data present.
- DSAR decisions tracked per data category.
- Backup restores undergo reconciliation.
- Release removes only the designated hold; disposition is recomputed.

### 21.4. Step-by-Step Workflow

**Step 1 — Authority review.** Records/Legal owner (or context-appropriate authority) identifies A-X, versions, rubric, and audit entries. Privacy reviews impact on the learner and unrelated datasets; system owners map data.

**Step 2 — Registry.** Create H1 with scope, version, approver, review/release triggers, and sources requiring preservation. Do not dump full exam content into a matter description field.

**Step 3 — Contain deletion paths.** Enable guards on the assessment DB, object lifecycle, delete jobs, direct SQL, and in-scope evidence copies. While any adapter remains unverified, overall state is `PARTIAL` with an assigned owner and risk mitigation.

**Step 4 — Segregate use.** Block held copies from analytics/marketing/AI; grant reviewers case-scoped access. If operations still need to show the latest grade, manage versions and rectification decisions appropriately.

**Step 5 — Resolve DSAR.** Classify A's sources: marketing data and unrelated courses are assessed/deleted under conditions; A-X and related evidence are retained in scope; independent retention duties are tracked separately.

**Step 6 — Coordinate vendors.** Send scoped preservation instructions to OCR/support vendors where role, contract, and scope apply; track ACK, applied, verified, and unverified portions.

**Step 7 — Test.** Run negative tests on A-X, positive tests on B-Y, API/SQL/object lifecycle, races, queues, and vendor mocks. Record limitations.

**Step 8 — Review.** When the matter changes or a validated policy review milestone arrives, reassess retention or narrowing; never keep data forever simply because no one remembers.

**Step 9 — Release.** Once H1 loses its basis and is released by proper authority, check whether H2 or other retention duties remain.

**Step 10 — Reassess and dispose.** Route eligible copies into deletion, re-gate before commit, and reconcile deleted vs. pending status per store. Never reply "all deleted" just because the source DB finished.

### 21.5. Decision Matrix for 8 Datasets

| Asset | In H1? | Proposed State in Synthetic Case | Acceptance Method |
| --- | --- | --- | --- |
| Submission A-X v2/v3 | Yes | `HELD_RESTRICTED` | Source/object guard, integrity check |
| Rubric version used for grading | Yes | `HELD_RESTRICTED` | Exact version and access check |
| Related grade-change audit | Yes | `HELD_RESTRICTED` | Retain entries per scope/time |
| A's marketing events | No | `EVALUATE/DELETE` per separate rights and retention | Data lifecycle negative/positive test |
| A's unrelated assignments | Not by default | Reassess per retention and DSAR | Not broadly blocked by H1 |
| Learner B's submission B-Y | No | Unaffected by H1; handled under separate policy | Tenant/record isolation test |
| OCR vendor copy of A-X | If present and in scope | `PENDING`/`VENDOR_VERIFIED` per evidence | Task/vendor response and reconciliation |
| Backup holding A-X and other records | Requires copy/restore evaluation | Controlled according to approved plan | Restore reconciliation preserves holds and rights |

### 21.6. Release Scenario Discovering an Overlapping Hold

After the dispute, H1 is released. However, the system detects:

- H2 still requires keeping exact version `A-X-v3`.
- Another retention duty still applies to record class `K`.
- Parts of A's deletion request remain unprocessed.
- The OCR vendor still has not verified handling of derived copies.

Correct actions:

1. Do not delete `A-X-v3` while H2 remains active.
2. Remove only the H1 link while preserving history.
3. Check whether `v2` copies are free of H2 and other duties.
4. Enqueue `v2` into disposition workflow if eligible.
5. Track vendor task and pending status.
6. Reconcile backups/restores and avoid resurrecting H1 from old events.
7. Respond to rights request with truthful outcomes and disclosable information.

### 21.7. Scoped Go/No-Go Decision

While F-02 and F-03 persist (nightly purge and object lifecycle can destroy evidence), **do not conclude the system preserves data adequately**. Restrict or remediate dangerous deletion paths via proper authority before marking `ACTIVE_VERIFIED`.

While F-01 and F-09 persist (broad hold and blanket DSAR closure), **do not conclude erasure requests are handled properly** even if exam A-X stayed intact.

Decisions should document:

- In-scope data assets and systems.
- Hold/authority/version details.
- Blocked deletion paths and verification test evidence.
- Non-held data processed properly or in progress.
- Unverified vendor, backup, and export tasks.
- Residual risks, owners, and criteria to reopen or close findings.
- Review/release conditions and reassessment schedule.

**"Keeping the entire account intact" is not a privacy design success criterion**, and **"DELETE API returned success" is not proof every copy was disposed of**.

## 22. Monitoring KRI, KCI, and KPI for Hold-Aware Deletion

### 22.1. Metrics Separating Risk from Effectiveness

| Type | Question | Example |
| --- | --- | --- |
| **KRI** | Are signs of wrongful retention or wrongful deletion rising? | Hard-delete attempts on records with active holds |
| **KCI** | Are controls blocking held deletion and processing unrelated data effective? | Test coverage of hold vs. non-hold paths |
| **KPI** | How fast does the workflow run and what backlogs exist? | Time from hold release to verified disposition |

### 22.2. Sample Scorecard

| Metric | Category | Measurement / Source | Interpretation Warning |
| --- | --- | --- | --- |
| **Blocked destructive attempts on active holds** | KRI | Gate-blocked attempts by hold ID/reason code | Blocked attempts do not mean evidence was lost |
| **Actual deletion despite applicable hold** | KRI | Findings proving data destruction while hold active | Assess severity and duties, not count alone |
| **Overbroad frozen records** | KRI | Records blocked from deletion unrelated to scope in sampled set | Depends on mapping quality and test rigor |
| **Orphan/stale active holds** | KRI | Holds missing owners/reviews per internal rules | Does not mean legal hold expired automatically |
| **Vendor tasks unverified** | KRI | Vendor ACK/unknown lacking evidence beyond validated threshold | Vendors differ in capabilities and obligations |
| **Deletion backlog due to policy errors** | KRI/KPI | Due records delayed by registry faults rather than real holds | Keep separate from validly held counts |
| **Hold-aware delete-path coverage** | KCI | Critical destructive paths guarded & tested / in-scope paths | Denominator includes SQL, lifecycle, vendor, restore |
| **Hold-scoped precision** | KCI | Retained records mapped to valid authority/scope / sampled records | Mapping alone does not prove legal basis |
| **Eligible non-hold deletion tests** | KCI | Paths with positive deletion tests / in-scope paths | Catches overbroad freezes |
| **Post-release reassessment coverage** | KCI | Released records reviewed for disposition / in-scope records | Review does not equal deleted |
| **Vendor preservation verification coverage** | KCI | Vendors/assets with verified method & evidence / discovered relevant vendors/assets | Inventory may miss subprocessors |
| **Restore and replay safety coverage** | KCI | Recovery/event flows tested for decision replay / in-scope flows | Staging differs from production |
| **Time to applied verified hold** | KPI | Elapsed time from decision to scoped evidence | Never treat internal SLA as a legal defense |
| **Time from release to disposition** | KPI | From valid release to scoped data outcome | Depends on other obligations and rights |
| **Repeat race-condition findings** | KRI | Recurring findings sharing root cause post-CAPA | Must check affected paths and versions |

### 22.3. Avoid KPIs That Drive Wrong Behavior

**Optimizing "fewest records deleted during hold"** can drive tenant-wide freezes. **Optimizing "fastest DSAR closure"** can drive marking complete when vendors only ACKed.

KPIs must balance two control axes:

1. **Preservation correctness:** held records are not destructively deleted or overwritten outside authority.
2. **Deletion correctness:** non-held records delete once eligible; released records are re-evaluated.

Every metric requires **defined denominator, data sources, sampling method, owner, cadence, action threshold, and out-of-scope caveats**—never equate "100% tasks closed" with compliance.

### 22.4. Verifiable Decision Record

~~~~yaml
hold_aware_deletion_review:
  review_ref: REVIEW-DEMO-2026-008
  environment: synthetic_staging
  policy_version: draft-v1
  hold_scope_ref: HOLD-DEMO-M1
  data_categories_tested:
    - assessment_submission
    - grade_change_history
    - object_version
  controls_verified:
    - application_delete_gate
    - scoped_database_delete
    - one_object_lifecycle_rule
  tests_passed:
    - DEL-H-01
    - DEL-H-02
    - DEL-H-28
  pending:
    - vendor_ocr_effective_hold
    - backup_restore_under_latest_policy
    - production_sql_admin_path
  privacy_risks_open:
    - risk_of_unverified_vendor_purge
    - risk_of_overbroad_user_level_freeze
  owner: pending
  release_decision: REVIEW_REQUIRED
  disclaimer: synthetic_example_not_a_real_assurance_report
~~~~

A list of PASS results alone does not authorize release, especially when critical deletion paths remain unverified. Decisions must state clearly **where the validated scope applies, what remains blocked, and who owns follow-up**.

## 23. Common Misconceptions

**"A legal hold means do not delete any of the user's data."**  
False. Distinguish held copies, out-of-scope copies, third-party data, and separate retention grounds.

**"Whenever a dispute happens, engineers can turn on a hold themselves."**  
False. Grounds and authority must follow established workflows; even emergency triage needs boundaries and accountability.

**"Setting `hold=true` once means the data is protected."**  
False. You must verify real destructive paths across DBs, APIs, object lifecycles, queues, and relevant recipients.

**"An approved hold means the vendor already got it."**  
False. Approved, sent, acknowledged, applied, and verified are distinct states.

**"We just need to disable the Delete button in the UI."**  
False. APIs, SQL scripts, batch jobs, and cloud lifecycles can still delete data.

**"Once blocked in the API, SQL scripts cannot delete it either."**  
Not necessarily. Direct grants and admin operations must be controlled.

**"Bucket-wide Object Lock is always safer."**  
It can cause over-retention, complicated releases, and inability to delete when duties end.

**"Without delete permission, nobody can read the data."**  
False. Deletion guards do not replace authorization and processing restrictions.

**"A hold lets us conveniently use the data for AI training."**  
Not automatically valid. Preservation purpose does not create an independent right to use data.

**"Data in caches or search indexes must be frozen identically."**  
False. Assess genuine evidentiary value and rebuildability rather than keeping every derivative by default.

**"A record can belong to only one hold."**  
False. Multiple holds and other retention duties can bind the same record simultaneously.

**"Releasing H1 means deleting the record right away."**  
False. H2, another retention duty, or another rights decision may still apply.

**"Releasing a hold for a user frees all versions."**  
False. Evaluate per-record/version scope and per hold.

**"Receiving a deletion request means the data is deleted."**  
False. Separate request, eligibility, execution, vendor/backup reconciliation, and verified outcomes.

**"While a hold is active, erasure rights do not need processing."**  
False. Evaluate rights and exceptions per dataset; out-of-scope portions may still need processing.

**"Soft delete satisfies all erasure requirements."**  
Not automatically valid. Data may still sit in storage and remain accessible.

**"Hard delete in the primary DB deletes everywhere."**  
False. Logs, indexes, backups, queues, vendors, and exports can still hold copies.

**"Cryptographic erasure is always simpler under a hold."**  
Not if keys are shared across held and erasable data, or if plaintext copies persist.

**"Running `check_hold` before `DELETE` prevents races."**  
False. Holds can activate between check and commit; consistency/fencing mechanisms are needed.

**"A retried job was approved yesterday, so today it needs no check."**  
False. Current hold state, rights, and policy may have changed.

**"Old events overwriting new state are fine if they share the same case."**  
Wrong. Stale releases or stale activations can lose evidence or cause over-retention.

**"If the hold registry fails, put a fake legal hold on everything to be safe."**  
False. Pausing destruction needs a distinct reason, owner, and re-evaluation event—never invent fake legal grounds.

**"Backups can always substitute for source evidence copies."**  
False. Backups can lack provenance, versions, or suitable retrieval capabilities.

**"Restoring an old backup does not affect recent deletions."**  
It can resurrect deleted/restricted data or drop newer hold states.

**"Vendor returning 200 proves the hold is definitely applied."**  
False. It may only be an acknowledgement or async job acceptance.

**"Closing the matter ticket automatically ends the hold."**  
Not necessarily. Follow release authority and criteria, while avoiding orphaned holds lacking review.

**"A dispute involving one learner justifies holding the whole class."**  
Not automatically valid. Relevance and necessity must be demonstrated.

**"Keeping evidence copies indefinitely helps every future investigation."**  
False. Evidence copies also require defined purpose, access controls, and disposition.

**"Having a legal hold allows shipping evidence anywhere."**  
False. Sharing/transfers require valid conditions, authorized recipients, purpose, and permissions.

**"Once no holds remain, everything must be deleted immediately."**  
No blanket rule: independent retention duties, rights decisions, and valid exceptions still require evaluation.

**"Every condition in one data protection law applies globally."**  
False. Determine applicable laws, contracts, subjects, activities, and effective dates.

**"Staging PASS proves production compliance."**  
False when production lifecycle configs, SQL privileges, vendors, or DR setups differ from sandbox.

## 24. Practical Exercise: Building a Hold-Respecting Deletion Workflow

A synthetic LMS has two tenants: School A and School B.

1. Learner A at School A submits an account deletion request.
2. A is disputing an exam whose grade was edited twice.
3. Competent authority issued decision H1 preserving only exam A-X, its rubric, and grade-adjustment audit entries for the relevant timeframe.
4. Another matter M2 also places hold H2 on `A-X-v3`.
5. Learner A also has marketing history, two unrelated courses, and unrelated support tickets.
6. The nightly deletion job holds a candidate list of due records computed the previous day.
7. Object storage enforces lifecycle expiry and still holds PDFs `A-X-v2` and `v3`.
8. A SQL administrator holds direct `DELETE` privileges.
9. Queues hold stale delete events; DLQs can replay automatically.
10. The warehouse holds grade records and learner analytics logs.
11. The OCR vendor holds PDFs and OCR text and has only returned ACK for a preservation notice.
12. Support SaaS stores the dispute ticket with a screenshot containing other learners' grades.
13. Backups contain a snapshot predating H1; several other records were validly deleted after that snapshot.
14. H1 is about to be released while H2 stays active.
15. A legacy service account still holds export access in the evidence vault.
16. A manager proposes closing the erasure request citing "legal hold" without classifying datasets.

### Questions

1. Define **H1's scope** at the record/version/time level and identify relevant systems/custodians.
2. List **five data types not automatically covered by H1**, despite sharing account A.
3. Distinguish **approval, applied, and effective verified** inside H1's record.
4. Model **multiple holds** and explain why releasing H1 cannot delete `A-X-v3` while H2 stays active.
5. Draft a **per-dataset DSAR matrix** categorizing delete, retain-with-basis, review, and pending.
6. Design a final delete gate across API/DB, including current versions and mitigating time-of-check/time-of-use races.
7. Explain why blocking the UI Delete Account button alone is insufficient.
8. Design controls for **object lifecycle, SQL admin paths, event queues, and DLQs**.
9. Propose how to handle **PDFs containing third-party data** when preserving originals without broadening read access.
10. Explain how to govern **warehouse, search, logs, and caches** without retaining everything permanently.
11. List **four negative tests** blocking held-record deletion, stale events, cross-tenant leakage, and unauthorized release.
12. List **three positive tests** verifying out-of-scope data deletes, valid reviewers access exact copies, and H2 continues protecting records post-H1 release.
13. Propose a **DR restore test** ensuring current H1/H2 reapplication and preventing resurrection of validly deleted data.
14. For an OCR vendor returning only ACK, what overall state should be recorded and what evidence is still missing?
15. Write a runbook for **release H1 → re-evaluate disposition → verify** with clear ownership.
16. Define **two KRIs and three KCIs** including denominators and evidence-collection limits.
17. Draft a brief decision record covering **scope, policy version, tested paths, unknowns, corrective actions, residual risk, and approvers**.
18. Explain why "never losing A-X" and "deleting unrelated eligible data" must be tested together.

<details>
<summary>Reference Guide</summary>

- H1 may cover exact exam versions of A-X, rubrics, and related grade-change audit trails; it does not auto-expand to the entire class, all of A's assignments, or marketing cookies.
- H1/H2 are independent: releasing H1 does not make a record eligible for deletion while H2 still applies.
- DSARs must be classified per category and basis; communicate truthfully and never say "deleted everything" when held or retained records remain.
- Yesterday's eligibility is insufficient; the final gate must inspect current state and ensure consistency with destructive commit.
- Object lifecycles/SQL/queues can bypass APIs; dedicated resource-level controls, privileges, and tests are required.
- OCR vendor ACK does not prove retention; assign an owner and contract/condition-appropriate verification method.
- Backup restores must reconcile active holds and post-snapshot deletion/rights decisions before serving again.
- Do not treat every search index and cache as evidence requiring preservation absent genuine necessity.
- KRIs can track destructive deletes violating holds or orphan holds; KCIs can track positive deletion coverage, negative hold guard coverage, and post-release reassessment.
- Every conclusion requires explicit scope and caveats; never invent universal statutory deadlines or backup-erasure duties.

</details>

## 25. Checklist for Handling Data Under Legal Hold

### A. Before Applying a Hold

- [ ] Preservation request has validated source, authority, and grounds; never substitute a matter name for approval.
- [ ] Purpose, data subjects/custodians, tenants, records, versions, and timeframes are accurately identified.
- [ ] Third parties whose data appears in files/cases are accounted for where relevant.
- [ ] Data map covers in-scope sources, copies, derivatives, and recipients.
- [ ] Owners assigned for implementation, reconciliation, review, and release.
- [ ] Ambiguous scope areas or systems lacking granular hold support are documented.
- [ ] Urgent preservation triage is not silently turned into an indefinite legal hold.

### B. During the Hold

- [ ] Deletion jobs verify current applicable holds at destructive commit.
- [ ] UI, API, SQL, and object lifecycles enforce appropriate controls without overlooked bypass paths.
- [ ] Mitigations in place for races, stale policy caches, duplicates, out-of-order events, and replays.
- [ ] Overlapping holds on the same record track independent versions and authority.
- [ ] Preserved evidence copies/versions maintain appropriate integrity and chain of custody.
- [ ] Non-held data continues to be evaluated for deletion per retention and rights.
- [ ] Held data is not used for analytics/AI/marketing solely because it still exists.
- [ ] Access, exports, and transfers to counsel/vendors align with purpose, case, and authority.
- [ ] Full evidence payloads are not dumped into general logs as makeshift evidence stores.
- [ ] Relevant vendors, backups, and data derivatives maintain separate tracking states.

### C. For Individual Rights Requests

- [ ] Requests are verified and assessed under applicable rules.
- [ ] Classified per dataset: delete, hold, other retention, restrict, pending.
- [ ] Never reject an entire DSAR solely because one record is under hold.
- [ ] Rectification edits do not destroy preserved versions or misuse old versions outside purpose.
- [ ] Consent/choice withdrawals evaluate consent-dependent processing independently.
- [ ] Responses never claim complete erasure without verified evidence or while validly retained data exists.
- [ ] Do not disclose matter/authority details beyond authorized limits.

### D. Handling Copies and Vendors

- [ ] Object versions, exports, search, warehouse, OCR/AI, tickets, and logs inventoried where relevant.
- [ ] Caches, queues, DLQs, and retries analyzed by location and replay behavior.
- [ ] Backup/DR supports reapplying current holds and deletion decisions prior to reactivation.
- [ ] Vendor instructions specify scope, actions, responsibilities, and verification mechanisms.
- [ ] ACKs or job successes are never auto-marked as verification completed.
- [ ] Externally shared evidence copies use minimal data with dedicated lifecycles and permissions.
- [ ] Unverifiable portions or downloaded copies carry named owners and clear limits.

### E. When Holds Change or Release

- [ ] Review/release requires defined triggers and authorized decision-makers.
- [ ] Stale events cannot reinstate holds or wrongly release current versions.
- [ ] Removes exact hold and scope; overlapping holds and other retention duties remain intact.
- [ ] Every record is re-evaluated for deletion eligibility and rights.
- [ ] Eligible data routes through the final gate with per-source verification.
- [ ] Copies retained on other grounds maintain separate purpose, access, and review schedule.
- [ ] Evidence vaults, exports, and hold audits also follow proper disposition schedules.
- [ ] Mismatches open tracked findings with owners and CAPA.

### F. Testing, Monitoring, and Governance Decisions

- [ ] Fixtures use synthetic data residing in real sources with an operational deletion baseline.
- [ ] Negative tests cover hold scope, actors, tenants, and destructive operations.
- [ ] Positive tests verify non-held data still deletes cleanly.
- [ ] Tests cover races, stale events, release overlaps, vendor ACKs, and restores.
- [ ] Results log environment, versions, tested paths, in-scope data, and observation limits.
- [ ] KRIs/KCIs/KPIs define denominators, sources, thresholds, and owners rather than mere ticket-closure rates.
- [ ] `GO/NO-GO/REVIEW REQUIRED` decisions state what is proven and what remains unknown.
- [ ] Never claim "preserved every copy" or "deleted every copy" beyond scoped evidence.

## 26. Key Terms to Remember

| Term | Brief Meaning |
| --- | --- |
| **Legal hold / preservation hold** | Data preservation measure backed by valid grounds, authority, and scope |
| **Deletion exception** | Valid grounds under applicable conditions not to delete a dataset |
| **Retention schedule** | Validated rules governing storage duration and conditions |
| **Destructive action** | Action destroying content/versions, such as hard delete or overwrite |
| **Soft delete** | Hiding or changing state while underlying data may remain |
| **Hard delete** | Removing data from a source store via a defined method |
| **Disposal / sanitization** | Processing/destroying data or media via appropriate technical methods |
| **Cryptographic erasure** | Rendering data unreadable via key lifecycle management under specific conditions |
| **WORM/Object Lock** | Immutable/write-once storage controls preventing edits/deletions per configuration |
| **Matter** | Case or obligation forming the basis to determine preserved data |
| **Authority reference** | Reference to an authorized decision, not a substitute for the grounds themselves |
| **Custodian** | Person/unit managing a data source or evidence copy |
| **Scope** | Specific records, versions, timeframes, subjects/tenants, and operations |
| **Multiple holds** | Single record bound by multiple independent preservation scopes |
| **Active applicable hold** | Valid active hold that genuinely matches the evaluated record |
| **Final deletion gate** | Check of current conditions immediately before destructive execution |
| **TOCTOU / race** | Discrepancy between time of check and time of execution |
| **Fencing/version token** | Mechanism stopping stale-state/old-version tasks from overriding newer decisions |
| **Idempotency** | Repeated processing produces no unintended side effects |
| **Stale event** | Old message/decision arriving late |
| **DLQ** | Dead Letter Queue storing failed events that may be replayed |
| **Data lineage** | Origin, replicas, derivatives, and movement paths of data |
| **Evidence integrity** | Ability to verify evidence has not suffered uncontrolled alteration |
| **Chain of custody** | Record of collection, storage, access, transfer, and disposition |
| **DSAR** | Data Subject Access/Rights Request under applicable law |
| **Restriction of processing** | Limiting how data is used under validated conditions |
| **Disposition** | Decision to retain, delete, restrict, or process further on current grounds |
| **Release** | Authorized lifting of a hold constraint; not automatically a delete command |
| **Data resurrection** | Deleted/restricted data reappearing from backups, caches, replays, or old copies |
| **Reconciliation** | Cross-checking policy, source state, and actual outcomes |
| **Vendor acknowledgement** | Recipient confirms receipt of instruction; does not prove enforcement |
| **Verified in scope** | Outcome backed by evidence within the documented test scope |
| **KRI/KCI/KPI** | Key Risk Indicator / Key Control Indicator / Key Performance Indicator |
| **Residual risk** | Remaining risk after verified controls |

**Remember:** Handling data under legal hold does **not mean halting all deletion**. Workflows must **block destructive deletion or modification of the exact data requiring preservation**, while **continuing to delete unrelated eligible data, restricting use of preserved copies, and never extending holds beyond valid grounds**. Every hold change requires authority, versioning, commit-time gating, replica/vendor reconciliation, and post-release disposition reassessment.

### Reference Resources

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — where applicable, see storage limitation (Article 5), right to erasure and exceptions (Article 17), and restriction of processing (Article 18).
- [European Data Protection Board](https://www.edpb.europa.eu/) — guidance under the GDPR framework and data subject rights within relevant scope.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — privacy risk governance, lifecycle processing, and accountability.
- [NIST SP 800-53 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final) — control families for access management, retention, and data protection.
- [NIST SP 800-88 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — reference for media sanitization and outcome management; validate version and applicability to your systems.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — authorization by resource, action, and context.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — minimizing sensitive data in logs and protecting evidence.

> **Application Note:** This is training material on privacy, deletion/disposal workflows, and evidence preservation architecture—**not legal advice, an operative legal hold decision, or confirmation that any production system retains or deletes properly**. Grounds creating preservation duties, erasure rights, exceptions, effective timestamps, disposal methods, backup handling, data transfers, deadlines, and party rights depend on **applicable laws, contracts, valid orders, data types, and actual facts at the time of application**. A hold flag, YAML policy, API response, or sandbox PASS test **does not prove all data requiring preservation is safe or that all non-held copies have been completely deleted**.
