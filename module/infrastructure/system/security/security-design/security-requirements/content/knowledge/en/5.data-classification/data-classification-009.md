# Data Requiring Retention

## 1. Lesson objectives

In the **Data Classification** chapter, "requiring retention" describes the requirement to preserve a dataset for a duration or until a condition is satisfied. This is an important input to security design: the system must prevent premature deletion, protect integrity, preserve retrievability, and dispose of data on time once retention ends.

You cannot specify completely with just "retain data long-term." Development teams need to know which data, why it must be kept, when the clock starts, who may read, who may edit, which copies fall in scope, and what evidence proves the requirement is met.

After this lesson, learners can:

- Identify data requiring retention from business purposes, commitments, and confirmed governance decisions.
- Distinguish retention from backup, long-term archiving, and online accessibility.
- Construct retention schedules with clear durations, start events, exceptions, and end conditions.
- Translate risks of loss, tampering, premature deletion, or over-retention into verifiable security requirements.
- Link requirements to architecture, authorization, logging, recovery, and testing across the development lifecycle.

Durations and thresholds in this lesson are **study assumptions**. Do not use them to infer mandatory retention periods for real record types. Applicable bases must be confirmed by an authorized person in the organization before becoming system requirements.

## 2. What does "requiring retention" mean?

**Data requiring retention** is data identified as needing preservation within a specific scope, timeframe, and set of conditions to serve an approved purpose.

Examples:

| Data group | Potential retention purpose | Additional details to define |
|---|---|---|
| Refund request handling records | Reconciling decisions and resolving disputes | Case closure time, decision version, documents to preserve |
| Transaction vouchers | Reconciliation and transaction proof | Authoritative copy, integrity, and retrieval method |
| Audit logs | Investigating actions and verifying controls | Event types, mandatory fields, duration, and permitted viewers |
| Contracts and addenda | Proving agreed terms | Effective version, start trigger event, and relationships between copies |
| Incident records | Root-cause analysis and remediation tracking | Evidence scope, authenticity, and access permissions |
| Approved research data | Reproducing or verifying results | Usage purpose, format, and conditions for continued retention |

Not all fields in the same table need identical retention. A transaction record may need to retain the decision and reconciliation ID without needing full diagnostic payloads or temporary data collected during processing.

### 2.1. Retention classification is independent of confidentiality classification

A piece of data can simultaneously be:

- Confidential because only one group may read it.
- High-integrity because it serves as evidence.
- Retained for multiple years for an approved purpose.
- Retrievable on demand rather than permanently live on operational screens.

Conversely, highly sensitive data may only need to exist briefly. Keeping data longer does not equate to higher criticality, and public data may still require preservation to prove what content was published at a given point in time.

Never infer retention duration from "confidential," "critical," or table names. Decide retention duration and purpose separately.

### 2.2. Distinguishing easily confused concepts

| Concept | Core question | Limitation |
|---|---|---|
| Data retention | What data must be kept, until when, and under what conditions? | Does not itself decide storage locations or technology |
| Long-term archiving | Where is infrequently used data kept and how is it read back? | Moving to an archive does not automatically satisfy permissions, integrity, or timely deletion |
| Backup | How is data restored after loss or corruption? | Rotating backups may not retain sufficient history for a record |
| Availability | When needed, how fast can it be accessed or recovered? | Data that still exists yet cannot be read may fail to meet needs |
| Temporary hold | Under what circumstances must scheduled deletion be paused? | Must have scope, authority, tracking, and release conditions |
| Deletion or destruction | When and how does retention end? | Deleting the primary store does not prove all copies were handled |

An existing backup is insufficient to conclude a record has been properly retained. The backup might lack the required version, fail to locate the record, lack decryption keys, or have been overwritten prior to expiration.

## 3. Identifying retention scope and basis

### 3.1. Start with purpose and accountable owners

For each dataset, answer:

1. Which purpose requires keeping the data?
2. Who holds authority to confirm the purpose and duration?
3. Which basis has been approved: business need, commitments, internal policy, or obligations verified by the responsible unit?
4. Which data is actually necessary for that purpose?
5. Must the original, finalized version, revision history, or derived version be retained?
6. From which event does the period start, and who confirms the event?
7. How quickly must the data be readable again?
8. Upon expiration, must it be deleted, anonymized, handed over, or kept under another decision?

Do not let engineering teams pick a retention period merely because a tool has a built-in default. Tools implement decisions; they do not replace authorized decision-makers.

### 3.2. Defining the right retention unit

The unit may be a case file, a transaction, a document, an event type, or a finalized dataset.

For example, a refund record might include:

- Final processing decision.
- Evidence supporting the decision.
- Transaction correlation ID.
- Approver identity and approval timestamp.
- Prior versions if policy requires retaining history.

Temporary files used for document conversion or unnecessary support data do not automatically inherit the same duration. Define them separately to avoid copying everything and retaining it longer than permitted by purpose.

### 3.3. Distinguishing authoritative records from copies

Specify clearly:

- **Authoritative record:** the version used as reference during reconciliation.
- **Operational copies:** serving fast reads, search, or business processing.
- **Protection copies:** serving recovery per defined scenarios.
- **Exports or derived copies:** may carry data into other management boundaries.

Copies do not necessarily share the exact same deletion schedule, yet every schedule needs justification. Exports must not become an indefinite retention path merely because they left the primary database.

## 4. Designing clear retention schedules

A **retention schedule** describes how retention duration is calculated and enforced for a group of data.

| Element | Content to specify |
|---|---|
| Policy ID and version | Identifies the rule set applied to the record |
| Scope | Data types, fields, records, documents, and related copies |
| Basis and approver | Why the duration exists and who is accountable for confirming it |
| Trigger event | Transaction creation, case closure, contract expiration, or other event |
| Trusted timestamp | Time source, recording method, and edit permissions |
| Minimum retention | Prior to which milestone deletion is prohibited if policy requires |
| Retention limit | When retention must end or be reviewed; allowed processing window |
| Retrieval requirements | Response time, format, and re-read conditions |
| Hold rules | Who may pause deletion, scope, and effective timing |
| Expiration action | Delete, destroy, anonymize, or hand over per specific decision |
| Backup scope | Copy lifecycle and how expired data reuse is prevented |
| Evidence | Audit events, processing reports, and test results |

### 4.1. Minimum retention and maximum limits are two different constraints

Suppose a policy requires keeping records for at least 24 months after case closure. This prevents premature deletion, yet does not answer whether keeping them for 10 years is allowed.

If policy also requires deleting from online stores within 24 hours after becoming eligible, additionally specify:

- "Eligible" includes expiration reached and no active valid holds remaining.
- Which stores count as online.
- Which copies have separate schedules.
- How errors delaying deletion jobs are handled.
- Who receives alerts and owns remediation.

When two bases produce incompatible requirements, never pick the longest or shortest duration unilaterally. Record the conflict and require an authorized role to confirm resolution before configuring official rules.

### 4.2. Calculating deadlines from a defined event

Conceptual formula:

> **Base expiration milestone = trigger event timestamp + policy retention duration.**

Clarify:

- Whether "months" means calendar months or a fixed day count.
- Which timezone governs the milestone.
- How month-end dates and leap years are handled.
- How comparisons behave at the exact expiration instant.
- What state records without a closing event occupy.

Never substitute `updatedAt` if policy specifies calculating from case closure. A typo fix could update `updatedAt` and inadvertently extend retention.

If a case is reopened, establish an explicit rule: preserve the old milestone, confirm a new closing event, or create a linked record. Never let this behavior emerge implicitly from record update mechanics.

### 4.3. Policy versions and retroactive changes

When policies change, define:

- Effective date for new records.
- Whether existing records are recalculated.
- Whether shortening durations may apply immediately.
- Whether active holds are affected.
- Where decision evidence and old duration histories are stored.

A single configuration change can make millions of records eligible for deletion simultaneously. Policy changes therefore need impact assessment, risk-appropriate approval, and previewing affected record lists beforehand.

## 5. State model and temporary holds

A simple model might include:

```mermaid
flowchart TD
    A["Active business processing"] --> B["Finalized: retention starts"]
    B --> C["Within retention period"]
    C --> D["Eligible for disposition"]
    C --> H["On hold"]
    D --> H
    H --> R["Hold released"]
    R --> C
    R --> D
    D --> E["Verify conditions and execute deletion"]
    E --> F["Completed and evidence recorded"]
    E --> G["Error: alert and retry"]
```

The two branches after hold release depend on whether the base retention period has expired. Releasing a hold does not automatically restart the entire retention clock.

**Temporary hold (legal/investigative hold)** is a decision pausing deletion for identified data, such as during an investigation or dispute. Decision records need:

- Issuing person or role.
- Basis and case reference.
- Sufficiently precise data scope.
- Effective timestamp.
- Review schedule or termination condition.
- Who may release and decision evidence.

Holds do not automatically grant additional read permissions. A record held for investigation must still obey access restrictions.

Specifically, handle the race where a deletion job is queued and a new hold is recorded afterward. Being eligible at queue time is insufficient: before irreversible deletion, the system must check current eligibility and coordinate so active holds are not ignored.

## 6. Example: closed refund cases

Consider a hypothetical multi-organization refund management system. Dataset `DATA-REF-001` includes final decision, supporting documents, related transaction IDs, and approval trails.

The business owner has approved an illustrative policy:

| Attribute | Hypothetical decision |
|---|---|
| Retention unit | One finalized case alongside its essential documents |
| Start event | Service records case closure via a controlled event |
| Base duration | 24 calendar months from closure event |
| Time reference | UTC; month-end rule recorded in policy |
| Editing finalized records | Create linked addenda; never overwrite finalized content |
| Access | Only personnel with duty and matching organization scope |
| Holds | Pause deletion while an active hold applies to the record |
| When eligible | Process record and retention-serving copies within at most 24 hours |
| Rotating backups | Separate 35-day lifetime from creation; process expiration within at most 24 hours |
| Recoverability | Recover record store within 4 hours for defined primary-store-loss scenario |
| Recovery completion | Records readable, integrity checks pass, current permissions and holds applied |

In this policy, the backup schedule was approved separately. Thus, deletion from serving stores does not mean all backups vanish immediately. If applicable bases require deleting every copy before a hard deadline, backup design must meet that deadline; never use backup schedules as an excuse to self-extend retention.

### 6.1. Milestone calculation example

A case closes at `2026-01-15T00:00:00Z`. With a 24-calendar-month duration:

- Base expiration milestone is `2028-01-15T00:00:00Z`.
- Before that milestone, scheduled deletion jobs must not delete the case.
- From that exact milestone, absent other retention conditions, the case becomes eligible for disposition.
- The record and retention copies must be processed within the next 24 hours per the hypothetical policy.

If a hold is effective until `2028-03-01T10:00:00Z`, the case is ineligible for deletion while the hold stands. After releasing the hold and confirming no other retention bases remain, the 24-hour processing window begins when the record actually becomes eligible.

Do not add another 24 months from hold release unless an approved policy explicitly requires it.

### 6.2. Threats to bring into design

| ID | Scenario | Consequence |
|---|---|---|
| T-RET-01 | User with app-edit rights changes closing timestamp to expire records early | Premature data loss |
| T-RET-02 | Operator overwrites documents or deletes directly via store admin paths | Evidence no longer matches finalized record |
| T-RET-03 | Deletion job uses stale list, ignoring newly active hold | Deletes data ordered to be preserved |
| T-RET-04 | Loss of primary store and copies sharing the same failure domain | Cannot recover records requiring retention |
| T-RET-05 | Data remains, yet decryption keys or reader software are gone | Unable to retrieve despite file existence |
| T-RET-06 | Backup restore brings expired data back into service | Retains or serves data beyond policy |
| T-RET-07 | Archive read permissions are broader than business-store read permissions | Exposes records via long-term archive path |
| T-RET-08 | New duration configuration misapplied in bulk | Premature deletion or over-retention at scale |

A concrete traceability chain:

> **Data asset:** DATA-REF-001.  
> **Objective:** preserve finalized records for the approved duration.  
> **Threat:** T-RET-03.  
> **Risk:** hold fails to stop an already-queued deletion job.  
> **Architectural decision:** store controlled hold state and coordinate it with the final deletion-commit step.  
> **Requirement:** holds confirmed effective before the deletion commit point must prevent record deletion.  
> **Test:** queue record for deletion, confirm hold, then let the job proceed.  
> **Evidence:** record remains intact; job records skipped due to active hold.

## 7. Architectural decisions directly affecting retention

### 7.1. Preserving content and authenticity

Distinguish three tasks:

- **Tamper detection:** does current content differ from finalized content?
- **Provenance determination:** who created or approved this version?
- **Chain-of-custody proof:** how was data ingested, transferred, and accessed?

Hashes can help detect differences when reference digests are protected. They do not by themselves prove who created data or that content is truthful. If someone able to alter the file can also alter the reference hash, comparison no longer protects against that actor.

Signatures can support verifying signers and signed content when trust models are properly designed. Signing identities, keys, timestamps, verification evidence, and readability throughout retention must still be managed.

For finalized records, appropriate corrections may create linked addenda rather than overwriting the original and keeping only a "last modified" timestamp.

### 7.2. Preventing premature deletion does not mean locking forever

Mechanisms restricting overwrites or deletion before a milestone can help protect records. Before applying them, understand:

- Which scope is locked: an object, version, or entire bucket?
- Which identities retain ability to bypass or alter rules?
- Does the lock milestone match the approved duration?
- How do holds interact?
- After expiration, how is deletion executed?

Locking data longer than permitted creates new issues. Verify configurations before writing data into hard-to-reverse mechanisms.

### 7.3. Separating permissions capable of breaking policy

Permissions to evaluate separately include:

- Reading record content.
- Editing content before finalization.
- Approving or confirming finalization.
- Modifying retention policies.
- Issuing or releasing holds.
- Executing policy-driven deletion.
- Managing decryption keys.
- Editing or deleting audit evidence.

An automated job authorized to delete eligible records does not need permission to shorten durations or release holds unilaterally.

Privileged operations may require extra authentication, independent approval, and time-bounded privileges. Concrete rules must match risk and cover admin UIs, APIs, and direct data-store access paths.

### 7.4. Maintaining readability and recoverability

Long-term retention must consider:

- Data formats and reader software.
- Schema versions, character encodings, and inter-document relationships.
- Indexes or catalogs enabling locating the exact record.
- Decryption keys and verification evidence needed.
- Copies residing outside the failure domain under review.
- Migration capability when systems or vendors change.

When converting formats, verify content and meaning remain intact. Two files having different hashes after conversion are not necessarily wrong, yet other evidence is needed to reconcile completeness, content, and relation to source.

In the example, if zero loss of confirmed finalized records is required upon primary-store loss, the system may confirm completion only after the independent recovery copy in a separate failure domain is written and checked per design. Setting a zero-data-loss goal in docs without changing write-acknowledgement conditions is insufficient.

### 7.5. Key management across the retention period

Maintain decryption capability for data still in use without granting broader read rights than necessary.

Key rotation needs a way to ensure data and copies still within retention remain readable: controlled retention of old keys, key re-wrapping, or re-encryption per design. Each approach requires corresponding recovery testing.

Never destroy a shared key merely because some records expired. That key might still protect records within retention or under hold. Key destruction decisions must examine exact data scope, all key copies, and related plaintext copies.

## 8. Illustrative security requirement set

Writing template:

> **Subject + applicable condition + mandatory behavior + threshold or outcome + verification evidence.**

The table below uses the hypothetical policy in Section 6. It does not establish durations for any real system.

| ID | Requirement | Acceptance criteria and evidence |
|---|---|---|
| SR-RET-01 | Every finalized DATA-REF-001 record must bind to a versioned policy, closing event, and base expiration timestamp | Attempt finalizing with each field missing or using unapproved policy; system does not acknowledge record completion |
| SR-RET-02 | Controlled operation paths must not delete records before base expiration or while an effective hold stands | Attempt deletion via business APIs, scheduled jobs, and defined store admin roles; out-of-rule operations are blocked |
| SR-RET-03 | Finalized content and events anchoring deadline calculation must not be overwritten; adjustments must create linked addenda | Attempt direct edits via business roles and routine ops jobs; finalized copy stays intact, addendum history is traceable |
| SR-RET-04 | Readers may retrieve records only within their assigned organization and duty scope, including via archive stores and document download features | In-scope accounts read successfully; other-org or no-duty accounts receive no content |
| SR-RET-05 | The system acknowledges saving a finalized record only when an independent recovery copy separate from the primary store is written and verified per design | Simulate replica write failure; system returns no save acknowledgement; after primary store loss, all acknowledged records in test set recover |
| SR-RET-06 | Holds confirmed effective before the deletion commit point must stop deletion, even when the record is already queued | Interleave both tasks; record stays intact and event logs the accurate skip reason |
| SR-RET-07 | Expired records with no remaining retention basis must be disposed from records and retention copies within at most 24 hours | Advance test clock past milestone; reconcile stores, copies, and indexes; held records are excluded from deletion results |
| SR-RET-08 | Deletion job identities must not edit policies, alter closing events, or release holds | Attempt all three operation groups using job identity; all denied and audited per policy |
| SR-RET-09 | All policy changes, hold issuances/releases, deletions, and recoveries must emit audit events linkable to affected records or scope | Events contain actor, time, action, policy, result, and correlation ID; no unnecessary document content logged |
| SR-RET-10 | For a record up to 10 MiB, the system must return authorized content within 2 minutes under a test of 10 concurrent requests across 10,000 records | Measure from valid request receipt to full content receipt; all responses match record, permissions, and integrity checks |
| SR-RET-11 | In the defined primary-store-loss scenario, the retention service must recover within 4 hours with zero loss of confirmed saved records in the test set | Measure from recovery start declaration until mandatory checks pass; reconcile against pre-incident confirmed record list |
| SR-RET-12 | Rotating backups expire 35 days after creation and must be processed within 24 hours; expired data must not reopen for business access after recovery | Inspect backup ages; run recovery drill with expired data and confirm deletion states applied before reopening service |
| SR-RET-13 | Upon key rotation or format migration, data still requiring retention must preserve retrievability and appropriate integrity evidence | Reconcile records before and after change, test in-scope versions, and restore from copies using affected keys or formats |

The retrieval threshold in SR-RET-10 applies only under the stated measurement conditions. To commit to different loads or sizes, add corresponding conditions and tests.

SR-RET-11 also has a specific incident scope: primary store loss while the independent recovery copy and needed components remain available. Do not infer resilience against every disaster from one such drill.

### 8.1. Specifying errors and ambiguous conditions

Specify behavior when:

- Policy version cannot be found.
- Event milestone is missing or shows signs of tampering.
- Whether a hold applies cannot be determined.
- Archive store or evidence-logging sink is unavailable.
- Only some of multiple copies delete successfully.
- Required keys or reader tools are missing.

For deletion in the example, if eligibility cannot be conclusively confirmed, deletion must not proceed. The system must record a needs-attention state and alert, avoiding both accidental deletion and silent indefinite over-retention.

When partial deletion fails, do not mark the whole record as completely processed. Track each copy scope and report completion only per specified criteria.

## 9. Representing retention policies and records

The YAML example below illustrates a design policy, not a universal configuration for every system:

```yaml
policyId: RET-REFUND-001
version: 1
status: approved
dataScope: DATA-REF-001
ownerRole: refund-records-owner

retention:
  triggerEvent: refund-case-closed
  duration:
    value: 24
    unit: calendar-months
  timezone: UTC
  endOfMonthRule: last-valid-day
  protectTriggerFromOverwrite: true

preservation:
  retainFinalRecord: true
  retainRequiredEvidence: true
  corrections: linked-addendum
  requireIndependentRecoveryCopyBeforeAcknowledgement: true

holds:
  supported: true
  effect: suspend-disposition
  releaseDoesNotResetBaseRetention: true

disposition:
  action: delete
  primaryAndRetentionCopiesGraceHours: 24
  requireCurrentEligibilityCheck: true

backup:
  purpose: disaster-recovery
  lifetimeDaysFromCreation: 35
  dispositionGraceHours: 24
  reapplyDeletionAndHoldStateBeforeReopening: true

retrieval:
  maxRecordSizeMiB: 10
  maxElapsedSeconds: 120
  verificationDatasetRecords: 10000
  verificationConcurrentRequests: 10

recovery:
  scenario: primary-store-loss
  maxElapsedHours: 4
  acceptedFinalRecordLossInScenario: 0

requirementReferences:
  - SR-RET-01
  - SR-RET-05
  - SR-RET-06
  - SR-RET-07
  - SR-RET-11
  - SR-RET-12
```

Under the example end-of-month rule, adding months to a day that does not exist in the target month uses the last valid day of the target month. The rule must be implemented consistently and tested rather than relying implicitly on date library quirks.

A record may reference the policy as follows:

```yaml
recordId: REF-DEMO-001
tenantReference: TENANT-DEMO-A
policyReference: RET-REFUND-001
policyVersion: 1
closedEventReference: EVT-DEMO-CLOSED-001
closedAt: "2026-01-15T00:00:00Z"
baseRetentionExpiresAt: "2028-01-15T00:00:00Z"
contentVersionReference: REF-DEMO-001-FINAL-1
preservationState: retained
holdReferences: []
recoveryCopyReference: RECOVERY-DEMO-001
```

All identifiers are synthetic data. Management records must be protected because altering closing time, policy version, or hold lists can change deletion decisions.

Do not treat the expiration timestamp field as the sole source of truth without verifying how it was calculated. The policy and triggering event must remain traceable.

### 9.1. Eligibility decision and deletion execution are two steps

The pseudocode below describes the evaluation step; it is not a complete data-deletion program:

```text
evaluateDisposition(record, now):
    policy = loadApprovedPolicy(record.policyReference, record.policyVersion)

    if policy is missing:
        return NEEDS_REVIEW("missing approved policy")

    if record.closedEvent is missing or invalid:
        return NEEDS_REVIEW("invalid retention trigger")

    if hasEffectiveHold(record):
        return KEEP("effective hold")

    expiry = calculateExpiry(record.closedEvent, policy)

    if now < expiry:
        return KEEP("retention period not ended")

    if hasOtherApprovedRetentionBasis(record):
        return KEEP("another retention basis applies")

    return ELIGIBLE_FOR_DISPOSITION
```

Eligibility results can become invalid before the job actually runs. Execution must coordinate with current policy and hold states via a consistent mechanism.

Simply "checking one more time" without handling holds arriving between check and delete can still leave a race window. Design must define the exact deletion commit point and the point where holds are confirmed effective.

If deletion completes before receiving a new hold, never report that the hold succeeded on data that no longer exists. Return an accurate result and route the situation to the appropriate handling workflow.

## 10. Test matrix and evidence

### 10.1. Testing time milestones

Use a controllable clock in test environments to avoid waiting real durations.

| Scenario | Expected result |
|---|---|
| One second before base expiration milestone | Not yet eligible for deletion |
| At exact expiration milestone, no other retention basis | Eligible per policy |
| Past expiration milestone while hold is active | Not deleted |
| One hold released while another hold still applies | Still not deleted |
| Last hold released before base expiration | Continue retaining until base milestone |
| Last hold released after base expiration | Evaluated eligible and corresponding processing window starts |
| Event timestamp lands on month-end or leap year | Deadline calculated per specified rule |
| Timezone change on job runner host | Does not alter policy-defined milestone |
| Record not yet confirmed closed | Never infer deadline from last-modified date |

Also test late-arriving data, reopened cases, and new policy versions. Each case must follow approved rules rather than silently resetting clocks.

### 10.2. Testing permissions, races, and partial failures

| Scenario | Expected result | Evidence to retain |
|---|---|---|
| Business user edits closing event | Blocked or routed through authorized adjustment workflow | Denial event or adjustment history |
| Deletion job releases hold itself | Denied | Permission checks and operation trail |
| Record queued then placed on hold before deletion commit point | Not deleted | Chronological order, hold state, and job result |
| Deletion completes before new hold request arrives | Never report hold succeeded for lost data | Accurate response and handling event |
| One copy store unavailable during deletion | Do not mark entire job completed | Per-store status and retry schedule |
| Re-running partially completed job | Does not delete wrong records or produce conflicting state | Job ID, target list, and per-run results |
| Mandatory evidence cannot be recorded | Job stops absent an approved durable logging fallback | Error state, alerts, and retry evidence |
| User from another org downloads record from archive | Receives no content | Permission test results at real read paths |

Deleting content and logging events may span different systems. Design intent logging, outcome recording, and reconciliation so a crash between operations does not lose audit trails. Do not wait until after an irreversible action to discover evidence could not be saved.

### 10.3. Recovery testing

A meaningful drill needs:

1. Prepare a test set with known versions, policies, durations, and hold states.
2. Include active, expired, held, and addendum-bearing records.
3. Record the list of records acknowledged by the system as successfully saved.
4. Simulate primary store loss matching exact incident scope.
5. Restore data, keys, indexes, policies, and hold states from designed sources.
6. Reconcile content, counts, version relationships, and access permissions.
7. Process deletion or expiration states before reopening business access.
8. Measure duration and document gaps.

If deletion state lived only inside the old backup, deletions occurring after the backup timestamp may be lost on restore. A sufficiently durable source or mechanism is needed to reapply those changes in incident scenarios.

Likewise, holds must survive and apply properly after recovery. Never use an old state snapshot to conclude a record is no longer held.

### 10.4. Evidence need not contain full record contents

Evidence may include:

- Policy version and approval decision.
- Record IDs or protected scope references.
- Timestamps of intake, finalization, state changes, and job execution.
- Integrity check results and reference sources.
- Per-store processing outcomes.
- Errors, remediation actions, and accountable owners.

Logs proving a record was deleted should not copy the entire record into the log itself. Logs also need their own classification, access permissions, and retention schedule; never solve data deletion by moving data into an indefinitely retained location.

## 11. Operations and updates across the development lifecycle

### 11.1. Useful metrics

| Metric | Purpose | Note |
|---|---|---|
| Records missing policy or start milestone | Find data lacking full retention decisions | Do not treat as expired by default |
| Eligible records overdue for disposition | Detect retaining longer than policy | Separate technical bugs from unclear bases |
| Unreconciled copies | Find blind spots in storage locations | Include archives, exports, and search stores |
| Holds past review period | Prevent uncontrolled retention | Past review does not mean auto-release |
| Retrieval success rate | Check usability of retained data | State test set, format, and measurement conditions |
| Recovery drill results | Verify recovery time and data loss | State scenario and remaining available components |

A coverage metric can be:

> Percentage of records with valid retention schedules = in-scope records with confirmed policy, calculation milestone, and owner / total records discovered in the same scope and point in time.

The denominator must reflect where data actually resides, not merely registered records. Record discovery limitations if inventory is incomplete.

### 11.2. Events requiring requirement review

- Adding record types, documents, or data fields.
- Changing case closure, reopening, or adjustment workflows.
- Updating retention policies and bases.
- Adding analytics systems, search stores, or export paths.
- Changing storage locations, vendors, keys, or formats.
- Changing permission models and operational identities.
- Emergence of an incident requiring a hold.
- Drills or incidents revealing inability to recover properly.
- Decommissioning an application while data still has remaining retention.

Decommissioning software does not end approved data retention obligations. Hand over ownership, data, reader tools, keys, and evidence to a continuing management plan.

### 11.3. Exceptions must be managed clearly

An exception needs scope, reason, risk, approver, compensating controls, expiration, and closure criteria.

For example, a store lacking automated deletion may need supervised manual processing during a transition period. That does not mean changing policy durations to hide unmet requirements.

A hold for an incident also does not automatically extend every system backup. Preserve the exact needed data under an approved plan. If a specific backup itself is the object requiring preservation, separately record scope and how conflicts with backup rotation are handled.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Keeping all data indefinitely "just in case" | Increases exposure scope, cost, and unmanageable data | Define purpose, scope, and ending conditions |
| Equating backups with record retention | Cannot locate or restore the exact version | Design authoritative records, lookup capability, and copy schedules |
| Calculating deadlines from last-modified date | Wrongly extends or shortens deadlines | Use policy-defined trigger events |
| Protecting content only, ignoring deadline metadata | Altering metadata can cause premature deletion | Protect events, policies, and hold states |
| Applying deletion locks longer than permitted | Hard to execute disposition on time | Verify milestones and lock scopes before writing |
| Checking holds only at queue time | Misses holds arriving while queued | Coordinate checks at final deletion commit point |
| Letting deletion jobs edit policies | One identity can manufacture deletion eligibility | Separate permissions and test admin paths |
| Keeping files while discarding keys or readers | Data remains yet is unusable | Maintain and test all retrieval dependencies |
| Deleting primary store and reporting all copies done | Copies persist untracked | Track scope and outcome per storage location |
| Restoring and immediately reopening service | Expired data or wrong permissions reappear | Apply states and verify before opening access |
| Writing full data into deletion evidence | Creates an unmanaged new copy | Record minimal suitable proof details |
| Picking longest duration automatically on conflict | May violate another constraint | Escalate conflicts to authorized decision-makers |

## 13. Practice exercise

A system keeps complaint records for 18 months after closure. The primary store lets administrators delete directly. Backups are kept 14 days. The deletion job checks expiration only when generating the daily list at start of day.

One record closed 18 months ago and entered the deletion list at 01:00. At 09:00, an effective hold is confirmed. Deletion is scheduled for 10:00. The system also does not store change history for closing timestamps.

Complete the following:

1. Identify three risks to integrity and retention capability.
2. Explain why 14-day backups do not prove capability to retain records for 18 months.
3. Write a requirement handling holds arriving after queueing.
4. Write one requirement protecting closing timestamps and one recovery requirement.
5. Identify evidence required before reporting an expired record as completely disposed.

### Self-check hints

- Risks include direct premature deletion, untracked edits to closing timestamps, and jobs using stale lists ignoring holds.
- Rotating backups provide restore points only within their window. If a record is lost undetected before backups rotate out, no recovery source remains. Preservation and loss-detection mechanisms must cover the entire retention period.
- Hold requirements must define effective precedence against the deletion commit point. Tests issuing a hold at 09:00 then running the job at 10:00 must keep the record intact and log the reason for skipping.
- Closing timestamps must be written from controlled events without untracked overwrites; adjustments must be traceable.
- Recovery requirements must state loss scenarios, recovery time, acceptable data loss, and dependencies to restore. Never infer these thresholds from the 18-month retention period.
- Completion evidence must reconcile policy, absence of holds, copy scope, and per-store processing results. Backups on separate schedules must be reflected accurately rather than claiming deletion everywhere before achieved.

## 14. Lesson deliverables

When applying this lesson to a dataset, learners should produce:

1. A retention classification record with purpose, scope, and owner.
2. A retention schedule with basis, start milestone, duration, copy schedules, and end conditions.
3. A state model depicting holds, eligibility, error handling, and completion.
4. Requirements protecting content, metadata, permissions, keys, retrieval, and recovery.
5. Links from threats to requirements, tests, and evidence.
6. Procedures for policy changes, exception handling, and handoff upon system retirement.

The outcome must answer: **which data must be kept, why and until when, who decides, how we know it stays accurate and readable, and what evidence confirms retention ended under proper conditions**.
