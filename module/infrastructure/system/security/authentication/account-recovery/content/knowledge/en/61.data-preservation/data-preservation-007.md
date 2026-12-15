# Data deletion after recovery

## 1. Deleting the right data at the right time

An account recovery workflow can generate considerable temporary data: challenges, single-use tokens, document scans, verification results, notification jobs, and manual processing records. Once the user has regained access, keeping all of that data indefinitely increases the leakage surface and abuse risk.

**Data deletion after recovery** means managing the deletion or minimization of data that is no longer needed after a recovery workflow. The scope is typically recovery-related data, not automatically deleting the user's profile, usage history, or account.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, deletion must coordinate with identity verification, risk assessment, single-use tokens, abuse prevention, and session controls. A completed recovery when a user lost a password, MFA, passkey, or authentication device must not leave old secrets usable.

However, "no longer usable" and "physically deleted" are two different states. Tokens must be invalidated promptly, even when data needed for replay protection or audit must still be kept for a controlled period.

Three foundational questions are:

1. Which recovery attempt does this data belong to, and what purpose does it serve?
2. When does that purpose end, and are there any valid hold conditions?
3. Would deleting it impair replay protection, incident handling, or preservation of other data?

## 2. Distinguishing recovery data deletion from account deletion

Resetting a password does not mean a request to delete the account. Deleting temporary document images also does not mean deleting all related audit events. Operations must be separated:

| Operation | Primary targets | Separate preconditions |
| --- | --- | --- |
| Invalidate recovery grant | Tokens, challenges, restricted sessions | Grant used, expired, canceled, or revoked |
| Delete temporary recovery data | Uploaded files, drafts, intermediate data | Purpose ended and retention conditions met |
| Minimize case records | Evidence details, unneeded contact info | Data policy and traceability needs |
| Retain minimal audit records | Who did what, for which account, with what outcome | Defined retention period, access controls, and purpose |
| Delete data or close account | Profile and business data | Separate request and authority of the account lifecycle |

A post-recovery cleanup job should not be granted permission to delete entire users. Nor should it restore data that was legitimately deleted simply because sign-in capability needs to be re-established.

For compromised accounts, suspect data may need to be quarantined for investigation instead of continuing to appear in the normal UI. Quarantine and deletion are two separate operations with distinct purposes, access controls, and termination conditions.

## 3. Cataloging data by lifecycle

Before scheduling deletion, you must know where the data actually lives. A document image may exist in object storage, temporary files, thumbnails, OCR outputs, file-scanning tools, and a verification provider's system. Deleting one row in the `recovery_request` table does not necessarily delete those copies.

A minimal catalog can classify as follows:

| Group | Examples | Handling after purpose ends |
| --- | --- | --- |
| Raw authentication secrets | OTPs, full tokens, presented backup codes | Avoid storing from the start; scrub from memory or temp locations per environment capabilities |
| Single-use grant state | Grant ID, consumption state, expiration | Invalidate first; keep replay-protection part then delete per policy |
| Identity evidence | Document photos, selfies, supporting documents | Delete or minimize per defined purpose, duration, and holds |
| Verification results | Verdict, assurance level, provider reference | May be retained longer/leaner than source data for traceability |
| Support case records | Notes, conversations, attachments | Filter unnecessary details and apply separate lifecycle |
| Orchestration data | Outbox, retries, pending tasks | Complete or cancel exact tasks; keep deduplication info as long as needed |
| Audit | Action, subject, policy, outcome | Keep minimal scope, restrict access, and delete upon expiration |
| Observability data | Logs, traces, error records, payload copies | Design to exclude secrets; maintain independent retention and deletion schedule |

A reference or hash is not automatically anonymous data. If it can still link back to a user, profile, or specific document, protect it at an appropriate level. Do not replace a person's name with an account ID and conclude the data can be kept forever.

Policy must specify data type, storage location, accountable owner, retention start trigger, deletion method, verification method, and exception handling. Do not rely on a single `deleteAfterDays` parameter for everything.

## 4. Invalidating secrets before cleaning up data

Once a recovery grant is successfully used, the system must prevent reuse per contract. Do not wait until an end-of-day cleanup job runs to reject old tokens.

Example of a sound ordering:

```text
At the recovery execution gate:
  verify current authority and preconditions
  consume the single-use grant
  apply the exact authentication change
  handle session state per policy
  record outcome and required events

Afterward per data lifecycle:
  identify which artifacts have ended their purpose
  delete or minimize per policy
  confirm outcomes across each storage location
```

Grant consumption and authentication changes must use an appropriate consistency mechanism. If in the same database, they can sit in one transaction; across multiple systems, appropriate orchestration and deduplication are needed. A downstream cleanup job cannot fix a bug that allows re-execution upstream.

### Why not delete all token traces immediately?

A signed self-contained token can still be cryptographically valid until expiration. If the system relies on a consumed record to reject replays, deleting that record too early can allow the token to be accepted again.

Similarly, if a missing row in the grant table is interpreted as "unused," deleting used rows is dangerous. Designs should default to denying when required authorization state is absent, while maintaining the revocation or consumption records that the architecture truly requires.

Timing for cleaning replay-protection records must account for the entire window during which the token can still be accepted, system-allowed clock skew, caches, and related verification paths. Do not use an arbitrary audit retention period to govern token security validity.

Non-authorizing grant IDs, consumed status, and expiration can be kept instead of raw tokens. This minimal record still requires access control and a clear lifecycle.

## 5. Defining start triggers and deletion eligibility

Not all data starts its retention clock at `created_at`. A case awaiting lengthy verification, a rejected case, and a successful recovery may have different milestones.

Terminal states may include:

- Recovery completed.
- User canceled the request.
- Request expired.
- Request rejected.
- Request revoked due to abuse signals.

A terminal state does not always mean all artifacts are deleted immediately. There may still be valid post-processing tasks, incident reviews, or established holds. However, do not keep all data by default merely because it "might be needed later."

Example of a policy described by conditions rather than a generic number:

```text
Raw verification files:
  evaluate for deletion after case closes and approved duration elapses
  do not delete if covered by a valid, properly scoped hold
  do not keep tokens or passwords in files for audit purposes

Replay-protection records:
  retain until all architectural paths accepting old grants have closed

Minimal audit:
  retain per dedicated audit purpose and duration
```

Concrete durations must come from policies applied to the product and data type. Do not assume every service needs to keep identity documents for the same number of days or that deleting earlier is always safer in every scenario.

If a hold exists for investigation or defined obligations, record scope, authorizing principal, reason, review date, and termination method. Do not use an infinite hold flag that any staff member can toggle on. Holding evidence for a valid purpose must not allow a used token to become active again.

## 6. Scoping cleanup by request and artifact

An account may have multiple recovery attempts over time. A job cleaning up an old attempt must not delete new authentication factors, new profiles, or files belonging to an active attempt.

A design flaw is:

```text
Delete all data where account_id = A17
because recovery request R1 completed.
```

R1 may have ended, while A17 just created R2. Sharing an account ID does not prove all data belongs to R1.

Instead, build an explicit target list:

```text
CleanupPlan
  plan_id
  recovery_request_id
  request_lifecycle_version
  policy_version
  artifact_ids
  eligible_after
  state

RecoveryArtifact
  artifact_id
  recovery_request_id
  storage_reference
  storage_generation_or_version
  artifact_type
  retention_state
  deletion_state
```

Manifests must be generated from trusted source data. Do not accept arbitrary file paths from clients and delete by those paths. Do not use a broad prefix that overlaps with profiles, avatars, or active authentication data.

If multiple records reference the same physical object, deleting one reference does not automatically permit deleting the object. Ownership, remaining valid references, and collection state must be managed properly. While an object has transitioned to pending deletion, no new reference may be created that invalidates assumptions the job continues to rely on.

For versioned object stores, a delete marker may only hide the current version. Deletion policies must account for versions and replicas actually belonging to the artifact, using exact identifiers and appropriate permissions. Do not delete an entire bucket or a user's entire history just to dispose of one verification file.

## 7. Orchestrating deletion and handling concurrent changes

Deletion eligibility can change between when a job gathers a list and when it executes. A hold might be added, policy might change, or an artifact might still be used by a valid task.

Therefore, items found during scanning are only candidates. Before committing a deletion command, re-check current state and transition the artifact to deletion state under a consistent mechanism.

```text
1. Fetch due candidates from the index.
2. Load current request, artifact, and hold states.
3. Verify exact request, lifecycle version, purpose, and scope.
4. Lock in deletion authorization via transaction or appropriate version check.
5. Persist the external-effect plan using a durable delivery mechanism.
6. Execute each target; record responses and reconcile per contract.
7. Complete the artifact once mandatory targets reach specified states.
```

Paths that create holds, reopen cases if permitted, change references, and schedule deletions must coordinate through the same mechanism. Locking an artifact row does not help if the hold-creation path completely bypasses that lock or version.

Policy must specify the point of no return when a deletion decision is committed and how to handle a hold request arriving too late. Do not promise that adding a hold flag after an object has been deleted will restore the data. Such conflicts must be recorded and handled explicitly.

For object storage or external providers, a local database transaction cannot lock physical deletion in those systems. Contracts are needed for scheduled, dispatched, provider-accepted, and outcome-confirmed states. A `deleted=true` flag in the database does not replace these steps.

### Retries must be safe

A job may stop after deleting an object but before updating the outcome record. Retries must use the same artifact ID, object generation, and task key; do not widen into deleting an entire directory to handle uncertainty.

A "not found" response may be treated as the target no longer existing if identifier and scope match and the storage contract permits that conclusion. Do not interpret permission errors or timeouts as deleted.

When one target fails, record partial status, retry within limits, and escalate when needed. Do not immediately delete all associated metadata such that the system no longer knows which copies remain to clean. Once completed, minimize that metadata per policy rather than keeping it forever.

## 8. Java example: checking a candidate before committing deletion authority

The following snippet illustrates part of a verification gate. It does not perform deletion and does not replace the transaction that commits deletion authority. Records are retrieved from server-side sources; never trust a candidate object sent by a client.

```java
import java.time.Instant;
import java.util.UUID;

enum RetentionState {
    REQUIRED_FOR_ACTIVE_PROCESS,
    REQUIRED_FOR_REPLAY_PROTECTION,
    ON_HOLD,
    ELIGIBLE_FOR_DELETION
}

record ClosedRecovery(
        UUID requestId,
        long lifecycleVersion,
        Instant terminalAt) {
}

record CleanupCandidate(
        UUID artifactId,
        UUID requestId,
        long requestLifecycleVersion,
        RetentionState retentionState,
        Instant eligibleAfter) {
}

final class CleanupEligibility {
    static boolean mayConsider(
            ClosedRecovery recovery,
            CleanupCandidate artifact,
            Instant trustedNow) {

        if (recovery == null || artifact == null || trustedNow == null
                || recovery.requestId() == null
                || recovery.terminalAt() == null
                || artifact.artifactId() == null
                || artifact.requestId() == null
                || artifact.eligibleAfter() == null) {
            return false;
        }

        return recovery.requestId().equals(artifact.requestId())
                && recovery.lifecycleVersion()
                    == artifact.requestLifecycleVersion()
                && !recovery.terminalAt().isAfter(trustedNow)
                && artifact.retentionState()
                    == RetentionState.ELIGIBLE_FOR_DELETION
                && !artifact.eligibleAfter().isAfter(trustedNow);
    }
}
```

`trustedNow` is server time. `eligibleAfter` and `retentionState` must be computed from policy and real state, not from deadlines chosen by the requester. Request ID and version filter out stale plans that no longer match the lifecycle under evaluation.

A `true` result only permits considering the next step. Before issuing a deletion command, the system must still verify permissions, policy version, current holds, live references, storage identifiers, task state, and tenant scope. Committing must prevent concurrent changes from breaking those assumptions per architectural contract.

This snippet alone cannot prove replay protection is no longer needed. Setting `ELIGIBLE_FOR_DELETION` on security records must come from analyzing the grant's validity window and actual verification paths.

## 9. Copies that are easily missed

A deletion plan must cover locations that actually received the data, within architectural and policy scope:

- Originals and versions belonging to the artifact in object storage.
- Thumbnails, transcoded copies, and OCR data.
- Temporary files from image processing, file scanning, or downloads for verification.
- Search indexes and caches if storing content or sensitive references.
- Attachments in authorized support tools.
- Copies at verification providers and auxiliary systems per contract.
- Queues, dead-letter queues, or error logs if the design placed payloads there.

Good design limits copying from the outset. Orchestration events only need artifact IDs and safe references, rather than full document images or tokens. When multiple copies exist, each location may have different durations, deletion methods, and confirmation mechanisms.

Expiring a signed URL does not mean the object was deleted. It only expires one access capability via that URL per the corresponding mechanism. Conversely, deleting an object does not guarantee every previously downloaded copy vanished.

If data passed through caches or content delivery systems, account for copy caching and supported invalidation mechanisms. Do not expose identity documents publicly just for easy display and then expect cleanup to recall every copy.

Absolute recall of data forwarded or copied outside system control cannot be promised. Limiting authorized viewers, preventing unnecessary downloads, and using controlled channels reduce risk before reaching the deletion step.

## 10. Backups, immutable storage, and cryptographic erasure

Backups have their own lifecycle. An immutable backup copy may not support immediate selective deletion of one artifact. In that case, describe it accurately: data was deleted from primary serving storage, while backup copies are protected and will expire per defined policy. Do not report "all copies deleted" without basis.

Backup restoration procedures must be aware of effective deletion decisions. If restoring an old snapshot, re-apply relevant decisions before data is served or reintroduced into processing flows. Otherwise, an incident restore can resurrect identity documents past retention purpose or revoked grant states.

Records used to re-apply deletion decisions must also be minimized and properly access-controlled. Do not keep a full copy of deleted data just to remember that it was deleted.

For storage with deletion locks or retention holds, jobs must recognize blocked states and report the exact cause. Do not retry indefinitely, widen storage permissions, or disable hold mechanisms without authority just to get a green report.

### When is key deletion meaningful?

Deleting keys can render encrypted data undecryptable if the key management model is designed accordingly. Critical conditions include appropriate key scoping, no remaining key copies or other valid unlock paths, and no plaintext remaining outside that scope.

Do not delete a key shared by the main profile or multiple accounts just to clean up one verification image. If recovery data and business data share a key, doing so can destroy readability of data the user needs to keep.

Scheduling key deletion does not mean the key is already destroyed, and deleting one wrapped key does not necessarily eliminate all copies. Verify against actual capabilities of the key management system and backup copies. Do not use the "crypto erase" label to skip cataloging data.

## 11. Audit, operational privileges, and outcome reporting

A cleanup job needs enough privileges to delete the exact artifact types, without needing permission to read all profiles or delete all tenant data. Separate privileges for setting policies, creating holds, and executing deletions according to appropriate risk levels.

Deletion logs can include:

```text
cleanup_plan_id, artifact_reference, recovery_request_reference
policy_version, eligibility_reason
authorized_at, attempted_at, completed_at
storage_target_class, operation_reference
outcome, retry_state, failure_category
hold_reference_if_blocked
```

Do not write raw tokens, document contents, or paths containing personal data into general logs. References must suffice for reconciliation without automatically granting permission to read artifacts. Audits must also have their own lifecycle, rather than becoming a way to retain all data slated for deletion.

Outcomes should distinguish:

| Outcome | Meaning |
| --- | --- |
| Not yet due | Time or lifecycle conditions not yet reached |
| On hold | Valid, properly scoped hold condition present |
| Plan committed | Deletion authority locked in; not necessarily all targets finished |
| Partially completed | Some targets deleted, others pending or failed |
| Completed within scope | Mandatory targets of the plan reached confirmed state |
| Awaiting backup lifecycle expiration | Primary serving copy handled; backup still within defined duration |
| Failed requiring intervention | Cannot safely continue with normal retries |

Track overdue undeleted artifacts, oldest task age, per-location errors, unreconciled copies, and unreviewed holds. The number of closed requests does not tell you how far temporary data cleanup has progressed.

Notifications or responses to users must reflect accurate scope. You can state which temporary data was processed and which remains subject to defined lifecycles, if policy allows sharing that information. Do not claim all audit or backups were deleted when the system has only deleted files from the primary store.

## 12. End-to-end scenario

Mai loses her MFA device and completes manual recovery workflow R1. The verification case includes an uploaded file, check results, and authorized decisions. Main account, avatar, and learning data are outside R1's cleanup scope.

At execution time, the recovery grant is consumed once, the lost factor is handled, and old sessions are controlled per policy. Consumption state takes effect immediately; the system does not wait for the file cleanup job to block R1 tokens.

After retention conditions are met, the system creates a manifest containing only R1's artifacts. Source files and OCR versions are handled under their policies; minimal audit and replay-protection records follow separate lifecycles. Staff did not download images to personal machines to "keep just in case" before deletion.

While the job runs, Mai creates request R2. The R1 job does not delete by generic account ID, so R2's new files and current authentication factors remain unaffected. If a valid hold appears before R1 deletion authority is committed, the corresponding artifact is held per workflow with a recorded reason.

An object store succeeds in deleting but the response times out. The job looks up or retries using the same object identifier and generation; it does not widen scope. While the verification provider has not confirmed handling its copy, the plan is recorded as partially completed rather than marked fully done.

Backups retain copies within the defined lifecycle. The system maintains necessary access controls and deletion decisions so that data is not brought back into service if a backup restore occurs. Reports separately show completed parts and parts awaiting lifecycle expiration.

Data deletion after recovery is part of security design, not just a table-cleanup query. A proper mechanism removes data that no longer serves a purpose while keeping replay protection effective, avoids deleting active data by mistake, and makes no guarantees beyond what the system can verify.
