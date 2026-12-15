# Temporary file cleanup

## 1. Temporary file cleanup is a lifecycle security requirement

Temporary file cleanup is the process of ending usage rights, revoking access capability, and eliminating intermediate data copies no longer needed under contract. Temporary files can be incomplete upload parts, extracted files, preview images, converter outputs, exports, or intermediate objects in remote storage.

In the security requirements module, the goal goes beyond "run cron to delete the tmp folder." It requires proving data neither persists nor stays accessible longer than approved scope, cleanup never deletes valid data, and the system keeps operating when cleanup fails. This touches confidentiality, integrity, availability, and operational evidence simultaneously.

For example, a learning platform generates a ZIP containing student data for an authorized user. The download link expires after 15 minutes, yet if the ZIP lingers in a public folder, data has not been properly revoked. Another job just finished promoting a submission into permanent storage; if a sweeper still treats that same object as a temp file, it might delete an acknowledged submission.

[CWE-459 — Incomplete Cleanup](https://cwe.mitre.org/data/definitions/459.html) describes the weakness class where resources are not cleaned up thoroughly after use. For temporary files, requirements must cover happy paths, exceptions, cancellations, timeouts, process crashes, and restarts; a `finally` block covers only part of that lifecycle.

This lesson uses a multi-tenant learning platform and assumed thresholds to illustrate specification writing. Deadlines, quotas, and exception handling must be chosen based on data sensitivity, business logic, and actual storage rather than inferred from folder names or OS defaults.

## 2. Inventorying temp data and risks at each location

A file ending in `.tmp` is not automatically safe to delete; a `.zip` file might need to exist for only a few minutes. Classify by creator, purpose, owner, lifecycle, and retention obligations rather than solely by extension or `mtime`.

| Data type | Creator | When need can end | What must be protected |
|---|---|---|---|
| Upload staging | API, multipart proxy, SDK | Upload cancelled/expired or content committed to durable flow | Avoid losing received submissions; never hold abandoned parts forever |
| Scanner/converter scratch | Worker, processing library | Worker finished usage and closed handles | Never leak contents, never delete while worker still reads |
| Extraction directory | Import job | Completed/no longer needed or job stopped cleanly | Never escape root, never let links steer cleanup out of scope |
| ZIP/CSV export | Data export service | Download window ends and readers close per policy | Revoke access, remove personal-data copies |
| Intermediate previews | Image/document pipeline | Official derived artifact created or job failed | Never confuse intermediates with long-term served assets |
| Incomplete multipart objects | Object storage | Upload cancelled or exceeded allowed lifetime | Clean both parts and upload session, not just finished objects |
| Cache/snapshot copies | Proxy, volume, backup platform | Per copy-specific policy | Never claim data eradication solely from deleting source file |

Each location needs an owner and verification mechanism. Upload frameworks may write spool files before the application creates a job record; preview libraries may create auxiliary files or crash dumps. Inventories must cover these copies alongside library configs and cleanup hooks.

| Risk ID | Scenario | Invariant to preserve |
|---|---|---|
| R-TMP-01 | Sensitive temp files persist or remain accessible too long | Access deadlines and removal proven by evidence |
| R-TMP-02 | Cleanup picks wrong path, tenant, or already-promoted asset | Delete only exact temp resources inside assigned scope |
| R-TMP-03 | Sweeper deletes while worker/reader remains active | Usage lifecycle and cleanup authority follow controlled ordering |
| R-TMP-04 | Crash orphans files with no reclamation path | Orphan detection and continued cleanup independent of old process |
| R-TMP-05 | Cleanup backlog or abandoned uploads fill storage | Quotas, admission, and cleanup capacity have explicit bounds |
| R-TMP-06 | Link/path mutated between check and delete | I/O operations preserve containment and exact identity at execution time |
| R-TMP-07 | Filename deleted while copies/handles/versions remain | Completion level defined for exact scope, avoiding false clean reports |
| R-TMP-08 | Delete errors ignored or audits leak content | Error states, alerts, and protected minimal evidence exist |

Threat models cover both accidental bugs and abuse: initiating many uploads and abandoning them, forcing infinite cleanup retries, putting paths/links into archives, or exploiting an operations account with overly broad delete rights. Because cleanup can destroy data, the cleanup process itself requires authorization and verification.

## 3. State model separating use, access, and deletion

Never use a single boolean `deleted` to model the entire lifecycle. At minimum, track whether the resource was allocated, who still uses it, whether new access grants stopped, whether cleanup is pending, or whether results were verified at storage.

| Managed state | Meaning in profile | What to verify |
|---|---|---|
| `ALLOCATED` | Intent to allocate temp space persisted; content may not exist yet | Crashes mid-step remain reconcilable within allocated scope |
| `ACTIVE` | Producer or reader operating under valid lease | Max lifetime, generation, and access permissions |
| `RELEASED` | Usage need ended; related resources closed per contract | Eligible for cleanup with no active holds/references |
| `DELETE_PENDING` | Stopped admitting new usage; awaiting cleanup | Cleanup deadline, ownership, retention exceptions, and retries |
| `DELETING` | Cleaner claimed deletion task | Bounded claim lease, version, scope, and race guards |
| `DELETED` | Verified absent from active store within committed scope | Target/version evidence; not synonymous with media sanitization |
| `BLOCKED` | Unable to clean safely or failed safety preconditions | Cause, owner, alert, and reconciliation schedule |
| `PROMOTED` | Resource ownership transferred to durable storage | No longer targeted by temporary cleanup under old record |

```mermaid
stateDiagram-v2
    [*] --> ALLOCATED
    ALLOCATED --> ACTIVE: Resource created successfully
    ACTIVE --> RELEASED: End and close usage
    ACTIVE --> DELETE_PENDING: Controlled usage termination
    ACTIVE --> PROMOTED: Valid management transfer
    RELEASED --> DELETE_PENDING: Eligible for cleanup
    DELETE_PENDING --> DELETING: Claim matching version
    DELETING --> DELETED: Result verified per scope
    DELETING --> DELETE_PENDING: Transient error, schedule retry
    DELETING --> BLOCKED: Failed safe-deletion preconditions
    BLOCKED --> DELETE_PENDING: Handled and re-evaluated
```

Access expiration should be an independent attribute, such as `accessExpiresAt`, because an existing object may already be blocked from new downloads. `DELETED` must be used strictly per contract; if the backend only accepted a delete request, state remains pending verification. Never treat an HTTP success from a management API as proof all physical copies disappeared.

Retention exceptions or holds are blocking conditions requiring owner, reason, scope, and expiration/review date—never an arbitrary client-set flag to hold data forever. Store them in separate attributes rather than mixing with usage state. Held data must still remain blocked from access outside the approved purpose.

## 4. Minimum metadata to clean the right resource

A cleanup record needs internal identifiers and server-managed locations. Never let a cleanup API take raw user paths and delete under service privileges. Callers may affect only jobs/assets within verified scope.

```json
{
  "temporaryResourceId": "tmp-741",
  "tenantId": "tenant-a",
  "ownerJobId": "export-92",
  "purpose": "student-export-archive",
  "storageLocationRef": "managed-temp-zone-a",
  "storageKey": "jobs/92/741/working-object",
  "storageGeneration": "gen-6",
  "state": "ACTIVE",
  "stateVersion": 12,
  "createdAt": "2026-11-27T08:00:00Z",
  "readyAt": "2026-11-27T08:02:00Z",
  "accessExpiresAt": "2026-11-27T08:17:00Z",
  "leaseOwner": "worker-07",
  "leaseEpoch": 4,
  "leaseUntil": "2026-11-27T08:03:00Z",
  "retentionPolicyVersion": "temporary-export-v3",
  "cleanupDueAt": "2026-11-27T08:32:00Z",
  "cleanupAttemptCount": 0,
  "nextAttemptAt": null,
  "retentionExceptionRef": null
}
```

Values are illustrative. `storageGeneration` can be a version ID, an appropriate object/file identifier, or a backend-supported management token; never rely on arbitrary strings as proof of exact object identity. Zone/key names must be server-generated and validated. Creation/expiration timestamps come from managed clock sources.

Metadata must outlive crashes for reconciliation. Persist `ALLOCATED` intent before creating a job-dedicated temp namespace, then record the created resource's identity. On crashes between steps, reconcilers have grounds to inspect that allocated area. Never assume filesystem creation and database commit share one atomic transaction.

Track child/derived files created by the same job, bytes used, and storage locations. If converters generate unexpected filenames, capture them via managed mechanisms or inventory within a permission-controlled dedicated namespace. A shared root holding unrecognized data never gives sweepers license to delete everything simply because timestamps look old.

`mtime` or object listing timestamps can assist inventory, but never replace business deadlines and leases. Producers may keep touching files; copy tools may preserve old timestamps; client metadata can be untrusted. Never let arbitrary timestamp edits extend retention of sensitive exports.

## 5. Defining access deadlines and cleanup deadlines separately

Distinguish when new downloads stop, when producers/readers must finish, and when deletion reaches verified completion. A single TTL often blurs all three milestones, making requirements unmeasurable.

The illustrative export profile sets these milestones:

```text
readyAt              = when export is ready per contract
accessExpiresAt      = readyAt + 15 minutes
latestReaderEnd      = accessExpiresAt + 5 minutes
cleanupDueAt         = latestReaderEnd + 10 minutes

Issue no new downloads when now >= accessExpiresAt.
Active downloads must finish or be stopped per policy before latestReaderEnd.
Under defined fixture conditions, active-store cleanup completes before cleanupDueAt.
```

This applies to downloads served through a service capable of enforcing those milestones. If using direct signed URLs/external providers, verify how the provider handles requests started before URL expiration. Expired links neither recall already-sent bytes nor automatically kill active streams. Never claim controls the real delivery path does not support.

Converter scratch has a different contract: clean within 10 minutes after job completion and usage closure; max producer lifetime is one hour in the profile. Upon hitting the activity cap, stop/fence the producer per design and move to cleanup or an owned blocked state. Never renew leases indefinitely to turn temp files into long-term storage.

For abandoned multipart uploads, applications may set max active lifetimes and idle-progress thresholds. Exceeding thresholds triggers controlled evaluation/abort, not proof the producer halted. Provider lifecycle rules serve as a supporting layer and must be distinguished from minute-level application deadlines.

Cleanup SLO definitions must state the eligible resource set, completion rate, latency, copy scope, and separately reported exceptions. For instance, track resources past `cleanupDueAt` and overdue bytes lingering in the active store. Never exclude all permission or locked-file errors from the denominator just to make dashboards green.

When retention exceptions are approved, explicitly record which deadline shifts to a dedicated retention policy. Report exception counts and ages separately rather than lumping them into `DELETED`. Dead cleanup jobs or unavailable storage do not pause data-retention risk; they are violations or risks requiring detection and action.

## 6. Creating temp zones securely enough to give cleanup clear scope

Platforms should provision dedicated temp namespaces per service/job/generation with least privilege, server-generated names, and quotas. Never put student data into the web root or a public share merely because it will be deleted in minutes. Security during existence remains mandatory.

File creation must avoid separating "pick unused name" from "open for write" in ways allowing interleaving. File/directory permissions must take effect at creation or via a verified equivalent mechanism. Creating first and tightening permissions later leaves an exposure gap.

In Java, the [Files API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#createTempFile(java.nio.file.Path,java.lang.String,java.lang.String,java.nio.file.attribute.FileAttribute...)) supports creating temporary files in a specified directory with creation-time attributes. Choose directory, provider, and permissions/ACLs suited to the environment; the API name alone does not guarantee identical permissions across all platforms.

If POSIX permissions are used on an unsupported provider or required ACLs fail to apply, never silently fall back to a broader-permission temp area. Profiles must specify failure behavior, supported environments, and real permission checks. Cleanup processes need privileges only inside assigned zones, never host-wide admin rights for routine sweeps.

Separate data classes with differing lifetimes. Accepted submissions, audits, held files, and scratch must not share one directory tree covered by a single recursive delete. When sharing physical storage, key/namespace boundaries and permissions must remain distinct enough to enforce separate policies.

Never allow users or untrusted workers to change cleanup roots, exclusion rules, or `cleanupDueAt` arbitrarily. Server-generated prefixes must still tie to authoritative records; matching prefix names do not prove ownership. When roots/zones cannot be verified or configs are missing, cleaners must halt that scope and alert rather than defaulting to the current working directory.

## 7. Leases, readers, and ownership promotion must be controlled

Never delete solely by file age while a job still uses it. Establish a protocol among producers, readers, and cleaners: who holds a lease, whether new usages can be granted, renewal mechanics, max lifetime, and when cleaners may claim disposal.

An expired lease does not prove the old process stopped. A worker might pause and resume or hold an open local handle. On revocation, prevent old workers from publishing/writing under stale generations, and for local resources close or terminate active users per chosen guarantees. Epoch tokens in a database do not block direct writes through already-open file descriptors.

| Race condition | Invariant to hold |
|---|---|
| Worker renewal vs. cleaner claim | Only one side wins under authoritative state/version/generation |
| New reader vs. access expiry | Grant no new readers past expiry; existing readers have end bounds |
| Old worker resumes post-lease loss | Cannot produce valid results or revive usage rights via stale lease |
| Promote vs. delete | Resources promoted to permanent storage are immune to old temp records |
| Two cleaners claim same job | Idempotent execution, never alters targets or deletes a newer generation |
| Deleted before status persisted | Retry/reconciliation verifies target absence without widening scope |

If usage cessation cannot be proven or safe fencing fails, transition to `BLOCKED`, keep new access blocked, and investigate. Never resolve conflicts by running a heavier delete with broader privileges. Cleanup goals must coexist with the invariant of never losing valid data.

When promoting an upload to an official submission, define an explicit transfer point. One design copies to durable destination, verifies content/storage conditions, commits the official reference, and cleans staging independently. Another moving the same object must strip the temporary record's right to delete the promoted object. Never assume cross-filesystem moves and metadata commits are atomic together.

Never clean the source solely because a copy command was sent. Require sufficient evidence the destination satisfies the ingestion storage contract. If copy/commit outcomes are unknown, reconcile via ID/version rather than marking promoted or deleting both copies to tidy state.

## 8. Cleanup in normal flows and limits of Java mechanisms

Processing flows must close resource usage and trigger cleanup on both success and failure paths. Once temp space is allocated, cleanup obligations exist even if subsequent steps fail. Never put cleanup only after the final happy-path statement.

Pseudocode using a domain resource manager:

```text
processJob(job):
    allocation = persistAllocationIntent(job, trustedTemporaryZone)
    workspace = NONE
    primaryOutcome = NOT_STARTED
    try:
        workspace = createManagedPrivateWorkspace(allocation)
        lease = acquireBoundedProducerLease(allocation)
        try:
            runWithManagedHandlesAndResourceLimits(workspace, lease)
            commitRequiredBusinessResultBeforeReleasingStaging()
            primaryOutcome = SUCCESS
        finally:
            stopAcceptingNewLocalUsersForThisJob()
            closeOrTerminateManagedProducersAndReaders()
            recordLeaseReleaseOrUnresolvedUseState(allocation)
    catch error:
        primaryOutcome = classifyBusinessFailure(error)
        preservePrimaryErrorForTheCaller()
    finally:
        persistOrReconcileCleanupObligation(allocation, workspace)
        exposeCleanupPendingOrFailureToOperations()
```

Functions in pseudocode represent contracts to implement and verify, not built-in Java APIs. If registry persistence fails, existing allocation intent/namespaces must allow reconcilers to discover remaining work. A function named `persistCleanup` is no guarantee if the process dies before or during that write.

Separate business outcomes from cleanup outcomes. An export may succeed while cleanup stays pending; conversely, a business job may fail and cleanup may also fail. Never let deletion failures mask the original business error, nor swallow deletion errors as if nothing happened. Return contract-accurate results to callers and record cleanup state separately for follow-up.

| Java mechanism | What it helps with | Limits regarding cleanup requirements |
|---|---|---|
| `try-with-resources` | Closes streams/channels/lifecycle-managed resources | Closing handles does not delete files or remove all copies |
| `finally` | Runs cleanup branches during normal/exception control flow | No guarantee when process is killed, loses power, or node vanishes |
| `DELETE_ON_CLOSE` | Requests implementation best-effort delete on close | Best-effort only; requires verification and orphan reclamation |
| Shutdown hooks/`deleteOnExit` | Assists when JVM exits under hook-eligible conditions | Misses deadlines on long-lived JVMs and never replaces crash reconcilers |
| Independent cleaner/sweeper | Reclaims abandoned work | Needs scope, identity, leases, retries, and evidence; not just file-age sweeps |

[StandardOpenOption.DELETE_ON_CLOSE](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardOpenOption.html#DELETE_ON_CLOSE) describes best-effort implementation behavior. When using it, requirements must not state "guaranteed deletion on process crash" without additional environmental guarantees and verification.

Inventory library handles, subprocesses, and asynchronous tasks. An HTTP handler ending does not necessarily stop child converters or upload SDKs immediately. Where new threads can reopen files by old path, closing one caller handle does not end usage.

## 9. Post-crash cleanup using scoped reconcilers

Reconcilers provide a recovery path independent of the creating process's cleanup promises. They compare allocation/job registries, storage namespaces, and runtime states to determine what remains active, was promoted, is eligible for cleanup, or lacks sufficient evidence.

A cycle may proceed as:

1. Page due records from the registry using stable cursors and processing budgets.
2. Reconcile leases, generations, job states, recent accesses, holds, and durable references at authoritative sources.
3. For unclear resources, mark for investigation or fence jobs per contract; never equate "missing heartbeat" with "safe to delete."
4. Claim cleanup via conditional updates and dispatch to zone/target-specific adapters.
5. Record results, retry schedules, or blocked states; resume from cursors if interrupted.
6. Periodically inventory storage across managed allocation namespaces to catch orphans no longer referenced via primary paths.

Handle crash windows: intent exists without file, file created before identity persisted, file deleted before `DELETED` recorded, or promoted before completion callback arrived. Each requires targeted reconciliation rather than resetting everything to `DELETE_PENDING` and ignoring official data states.

Allocation-ID namespaces constrain search scope, yet cleaners still need root-config protections and entry-type verification. Unrecognized resources need reporting states and owners. Never claim ownership of strange files in shared folders merely because modification dates look old.

Storage listings can paginate, fail mid-scan, or return partial provider results. Reconcilers must record scanned scope and errors rather than reporting "zero orphans" after reading one page. Permission errors, timeouts, and unreachable storage differ from confirmed absence.

Cleaner leases also need bounds and recovery. If a cleaner dies mid-claim, another takes over under matching version/generation. Stale claims must never delete new objects at reused keys; profiles avoid reusing closed allocation keys/namespaces while still verifying backend identity at operation time.

Startup sweeps or scheduled jobs can supplement, provided pod restarts do not scan all storage and cause I/O storms. Pagination, concurrency limits, backoffs, and work partitioning belong in capacity plans. Crash recovery must make progress even if original producers never return.

## 10. Deleting the exact target on filesystems and object storage

Cleaners can destroy data. Before every action, confirm allowed absolute roots/zones, ownership records, identity/generation, eligibility state, claim expiration, and hold blockers. Every operation must stay restricted to verified targets; never pull arbitrary paths from payloads or error logs.

[CWE-367 — TOCTOU Race Condition](https://cwe.mitre.org/data/definitions/367.html) describes objects changing between check and use. For cleanup, checking `realPath` or `isFile` and later deleting by path does not address parent-directory or link swaps. Guarantee containment at operation time via directory permissions, appropriate handle/relative operations, immutable namespaces, or verified equivalents.

On filesystems, never follow symlinks, junctions, or reparse points out of policy. Never escalate a single-file delete into recursive deletion upon hitting "is directory." When cleaning workspace trees, stay inside the managed allocation tree with depth/entry/time caps, detecting unexpected entries without expanding to siblings or other roots.

[Files.delete and deleteIfExists](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#delete(java.nio.file.Path)) exhibit provider-dependent behavior and errors; open files may remain undeletable on some OSes. Never treat every exception as "already gone." `deleteIfExists` returning false because target is absent differs from permission/I/O errors requiring handling.

Illustrative logical flow:

```text
cleanupOne(resourceId):
    record = loadAuthoritativeResource(resourceId)
    claim = claimByStateVersionAndGenerationIfEligible(record)
    if claim.rejected:
        return NO_DELETE

    target = resolveOnlyFromManagedZoneAndImmutableAllocation(claim)
    requireNoPromotionOrHoldConflictUnderTheCleanupContract(claim)
    requireNoNewUsersAndResolvedPriorUse(claim)

    result = storageAdapter.removeExactManagedTargetWithoutScopeExpansion(target)
    if result.isConfirmedAbsentWithinDeclaredScope:
        commitDeletedEvidenceIfClaimStillMatches(claim, result)
    else:
        recordRetryableOrBlockedOutcome(claim, result)
```

Adapter functions in pseudocode represent requirements to build and verify rather than a safely named call solving races automatically. If holds or promotions can update concurrently, define the irreversible point after cleanup claims authority and how conflicts are returned. Never falsely report hold success after deletion passed that point.

For object storage, specify bucket/container, key, version/generation, and exact operation. A delete marker or inability to `GET` the current object does not prove noncurrent versions are gone. If cleanup covers multiple versions, enforce policies and verification across that exact version set with appropriate management permissions.

[Amazon S3 Lifecycle configuration elements](https://docs.aws.amazon.com/AmazonS3/latest/userguide/intro-lifecycle-rules.html) distinguish expiration, noncurrent version expiration, and aborting incomplete multipart uploads; standard expiration does not clean incomplete uploads. Application verification inventories must therefore track distinct resource classes rather than finished objects alone.

Provider lifecycle rules act as a supplementary layer on provider-defined schedules and units, not precise minute-level SLO timers. When applications commit to faster aborts/cleanups, implement active deletion and reconciliation. In-flight parts or requests must follow backend contracts rather than assuming sending abort frees all bytes instantaneously.

## 11. Distinguishing logical deletion, space reclamation, and sanitization

Different levels of "deleted" exist:

| Level | Required evidence | What cannot be inferred |
|---|---|---|
| Stop new access | Authorization/expiry gates active on serving paths | Old readers or downloaded bytes no longer exist |
| Remove from active namespace | Target/version absent under chosen API/contract | All handles, versions, replicas, or copies vanished |
| Reclaim capacity | Backend/OS metrics reflect freed storage within scope | Data unrecoverable across all physical media |
| End retention across managed copies | Policy evidence for related caches, versions, snapshots, backups | Zero copies outside control scope or user-downloaded bytes |
| Media sanitization | Process and validation matching storage type/sensitivity | A single delete or app overwrite satisfies all guarantees |

[NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final) defines media sanitization as rendering target data access infeasible for a given level of effort. That goal differs from deleting a filename. Cleanup specs must state the exact committed level and link to storage-appropriate sanitization programs where stronger guarantees are needed.

Never assume overwriting a file multiple times erases all data on snapshot, copy-on-write, or abstracted storage. Understand backend capabilities and copy management. On cloud/object stores, applications typically observe provider APIs and policies rather than directly controlling physical blocks.

Encryption reduces residual data exposure without making cleanup optional. Cryptographic erasure requires strict key and key-copy conditions; never delete one key reference in a database and conclude all plaintext/key copies are gone. Never destroy a key shared across multiple jobs' permanent data just to clean one workspace.

If backups capture temporary files, policies must define retention and restore permissions for those copies. If intending to exclude temp zones from backups/snapshots, verify configs and extra layers like spools, dumps, or caches. After backup restores, reapply expiration/cleanup states so revoked exports never resurrect.

Bytes already downloaded by recipients cannot be recalled by deleting source files. What can be promised covers serving paths, system-managed copies, and matching evidence. API/audit communications must respect those bounds; never report "all traces erased" when only active-store cleanup completed.

## 12. Quotas, cleanup errors, and observing real progress

Cleanup supports resource governance, yet admission must not wait until disks fill before acting. Set quotas per job, tenant, and zone; cap workspaces, temp bytes, extraction capacity, and concurrent exports. Items pending deletion that still occupy storage remain in appropriate accounting.

A simple capacity model is `bytes_pending(t+1) = bytes_pending(t) + bytes_created - bytes_actually_reclaimed` within the same measurement scope. Deleting names while open handles or retained versions hold data may leave reclaimed bytes unchanged. Counting successful delete requests does not replace real retained-data/capacity metrics.

An operational profile might warn at 70% zone capacity, throttle large temp tasks at 85%, and trigger incident response at 95%, calibrated via load testing. These are illustrative thresholds. Under high pressure, prioritize cleaning eligible items and shedding new work per contract rather than deleting permanent submissions or active data merely because it looks old.

Minimum error classifications include: target already absent in scope, sharing/locked handle, permission, transient I/O, storage unavailable, identity mismatch, already promoted, and hold. Transient errors receive backoff/jitter, concurrency caps, and retry schedules. Identity/scope mismatches must halt and trigger investigation rather than loosening ACLs or escalating service privileges to retry.

Exhausting max attempts never cancels the obligation. Moving to dead-letter queues or `BLOCKED` preserves ownership, overdue deadline tracking/reporting per policy, and reconciliation schedules. Worker restarts must not reset resource age or wipe retry counts to hide backlogs.

Metrics should include counts/bytes by state and zone, oldest overdue resource age, latency from eligible to verified deletion, error rates by cause, unrecognized orphans, holds, and full-sweep duration. Distinguish zero overdue items from broken telemetry or failing storage scans.

Cleanup audits should include resource ID, managed scope/zone, generation, policy version, claim/actor, timestamp, outcome, and error category. Omit file contents, download tokens, storage credentials, or sensitive raw filenames when unneeded. Reconcile using identity rather than reading full sensitive payloads to verify deletion.

For instance, alert when any resource passes `cleanupDueAt` or cleaners fail to progress across two scheduled cycles, including zone and cause. Alerts do not replace retries or owners, and sending an alert never counts as cleanup completion.

## 13. Writing risk-linked requirements and acceptance criteria

| ID | Illustrative requirement | Risks | Evidence |
|---|---|---|---|
| TMP-01 | Every temp-data class has owner, purpose, zone, lifetime policy, and cleanup/reconcile path | R-TMP-01, R-TMP-04 | Inventory and audit of producers/libraries |
| TMP-02 | Create namespaces/keys server-side with least privilege at creation; never accept raw paths for deletion | R-TMP-02, R-TMP-06 | Creation and permission tests in real environment |
| TMP-03 | Intent/identity/version enable post-crash reconciliation at any point between storage creation and registry write | R-TMP-04 | Crash injection and allocation/storage reconciliation |
| TMP-04 | Exports stop admitting new downloads at `readyAt + 15 min`; old readers terminate before that mark `+ 5 min` | R-TMP-01, R-TMP-03 | Clock-controlled tests and real reader measurements |
| TMP-05 | In export fixtures without holds, active-store cleanup completes within 10 min after `latestReaderEnd` | R-TMP-01 | Evidence target/generation absent before `cleanupDueAt` |
| TMP-06 | Scratch cleaned within 10 min after finish/usage closure; producers capped at 1h lifetime in profile | R-TMP-01, R-TMP-05 | Long-job, cancel, and resource-handle tests |
| TMP-07 | Expired leases alone do not authorize deletion; old workers must be fenced/terminated per backend guarantees pre-cleanup | R-TMP-03 | Producer pause/resume and stale write/publish checks |
| TMP-08 | Promote and cleanup never hold simultaneous rights to delete permanent assets; sources clean only after transfer evidence | R-TMP-02 | Promote/delete race, copy/commit timeouts |
| TMP-09 | Cleaners claim by state version/generation; retries/takeovers never delete newer generations or out-of-scope resources | R-TMP-02, R-TMP-06 | Dual cleaners and key/generation mismatches |
| TMP-10 | Cleanup I/O enforces containment, link policy, and recursion limits at operation time; never widens scope on error | R-TMP-06 | Symlinks/reparse/races and unexpected entries |
| TMP-11 | Registry marks `DELETED` only with exact active-store-scope evidence; errors/partial lists never count as absent | R-TMP-07, R-TMP-08 | Mock/provider faults and paginated inventory |
| TMP-12 | Multiparts, versions, caches, and copies have separate verification policies; cleanup level never mislabeled as media sanitization | R-TMP-07 | Reconciliation per resource class and backend config |
| TMP-13 | Quotas/admission stay active when cleanup slows; errors carry retries/owners/alerts without dropping obligations past max attempts | R-TMP-05, R-TMP-08 | Backlog, quota exhaustion, and cleanup dead-letter tests |
| TMP-14 | Audits retain minimal identity/policy/outcome; never leak payloads, credentials, or sensitive download links | R-TMP-08 | Sample records and log read permissions |
| TMP-15 | Holds/retention exceptions carry permissions, scope, and owner; restores never reopen expired resources | R-TMP-01, R-TMP-07 | Hold races and restore drills |

A focal cleanup specification can be written as follows. This is a requirements artifact, not configuration loaded into a specific scheduler:

```yaml
id: TMP-11
scope: managed_temporary_active_store_cleanup
risk_refs: [R-TMP-02, R-TMP-06, R-TMP-07, R-TMP-08]
preconditions:
  - resource_identity_and_managed_zone_are_known
  - new_use_has_been_closed_and_prior_use_resolved_under_the_contract
  - no_effective_hold_or_promotion_conflict_exists
required_behavior:
  - claim_cleanup_using_current_state_version_and_storage_generation
  - remove_only_the_exact_managed_target_within_the_allowed_zone
  - never_expand_to_parent_siblings_or_other_tenants_on_error
  - distinguish_confirmed_absence_from_access_or_transport_failure
  - mark_deleted_only_after_verification_for_the_declared_scope
  - retain_retry_or_blocked_obligation_when_verification_is_incomplete
acceptance:
  - stale_claims_cannot_delete_a_new_or_promoted_resource
  - injected_permission_timeout_and_partial_inventory_errors_never_report_deleted
  - repeated_cleanup_of_an_already_absent_exact_target_is_safe_and_auditable
verification:
  - inspect_authoritative_registry_and_backend_results
  - test_claim_crash_recovery_and_concurrent_promotion
  - document_provider_specific_identity_and_deletion_guarantees
owner: learning_resource_platform_team
```

Fixtures must document topology, resource/byte counts, creation rate, reader/producer/cleaner concurrency, sweep schedule, storage type, injected faults, and clock source. If an SLO requires 10-minute cleanup, prove scan/delete throughput matches the committed fixture and backlog. Running cron every minute does not prove 1-minute completion across millions of targets.

## 14. Test matrix from normal completion to failure recovery

Tests must observe access states, registries, and backends rather than just `delete` function calls. Use dedicated namespaces and synthetic data in authorized environments; the following cases are a verification plan, not claims of execution against live storage.

| Case | Stimulus | Outcome to prove |
|---|---|---|
| T01 — Normal completion | Job completes, closes all usages | Obligation created, exact target cleaned in time with evidence |
| T02 — Exception | Error during write/processing after workspace allocation | Obligation never dropped, primary business error preserved |
| T03 — Client abort | Upload/download disconnected mid-way | Remaining producers/readers have bounded lifetimes; cleaned post-exit |
| T04 — Caller timeout | Caller times out while converter/SDK keeps running | Never confuse timeout with closed resources; caps/fencing apply |
| T05 — Crash during allocation | Crash before/after create and before full identity persisted | Intent/namespace allow safe discovery and reclamation |
| T06 — Crash during cleanup | Crash post-delete, pre-`DELETED` commit | Retry verifies exact target absence without widening scope |
| T07 — Restart/node loss | Old process never returns or volume remains | Independent reconciler continues detection and cleanup |
| T08 — Download expiry | Before, at, and after `accessExpiresAt` | No new downloads issued at or past expiry; never relies solely on punctual sweeper |
| T09 — Long reader | Reader opens pre-expiry and tries reading past `latestReaderEnd` | Enforces real bounds; never just unlinks name while handle runs |
| T10 — Lease race | Renewal and cleanup claim concurrently | Consistent ordering; never deletes actively valid workspace |
| T11 — Stale worker | Pause, lease expires, takeover, then old worker resumes | Stale epoch cannot publish/write out of contract; cleanup does not trust lease alone |
| T12 — Dual cleaners | Same target/claim picked up redundantly | Idempotent, no false errors or deleting another generation |
| T13 — Promote race | Permanent asset commit and delete race | Promoted asset protected at handoff point from temp cleaner |
| T14 — Unknown copy | Lost response pre/post destination copy or reference commit | Never deletes source prior to sufficient evidence; reconciles |
| T15 — Path/links | Link/reparse swapped at file or parent folder | Never escapes root, never deletes out-of-scope targets |
| T16 — Unexpected tree | Unexpected subfolders/entries, link loops | Never escalates to broader recursive delete; scan caps hold |
| T17 — Client-sent path | Send another tenant's target, empty root, or parent path | Rejected; trusted zone config unchanged |
| T18 — Locked/permission | Open handle prevents delete or permission lost | Never records `DELETED`; enters retry/blocked with owner |
| T19 — Storage unavailable | Timeout, network error, or partial result | Never treats error as absent; new access remains blocked per policy |
| T20 — Paginated inventory | Orphans on later page, errors mid-pagination | Tracks cursor/coverage and avoids false clean verdicts |
| T21 — Multipart/versions | Abandoned parts, current hidden yet noncurrent versions remain | Obeys per-layer policy rather than counting only complete objects |
| T22 — Quota/backlog | Many abandoned jobs and degraded cleaner capacity | Admission bounded; never deletes valid data arbitrarily to free space |
| T23 — Retries exhausted | Errors persist across max attempts | Obligation stays, overdue items reported with resolution path |
| T24 — Clock/timestamps | Client alters `mtime`, clock skew, or late expiry job | Never extends retention past contract; deadlines check authoritative clocks |
| T25 — Hold race | Place/remove hold racing with claim | Verdict matches decision boundary; never falsely reports hold success |
| T26 — Restore | Restore backup containing old exports | Never reopens access; reapplies expiry/cleanup per policy |
| T27 — Evidence | Delete accepted while verification incomplete | Never reports all copies purged or media sanitized |
| T28 — Telemetry | Log/metric transport loss or names with sensitive data | Never fails falsely; keeps required evidence without leaking secrets |

Verifiable properties may include: every `DELETE` carries valid resource ID/zone/generation and claim; zero `PROMOTED` resources deleted by stale temp policy; zero `DELETED` verdicts while verification errors remain; retries preserve target identity; and every inactive allocation completes or carries an owned exception/obligation.

To test races, create genuine contention at renewal/claim, promote/delete, and hold/delete boundaries on environments matching real storage/permission types. Sequential operations cannot verify concurrent invariants. For readers/open handles, measure new-open denials, stream termination, and backend-retained capacity/resources.

An end-to-end drill can create an export, start a reader, kill the producer process, inject a permission error on one target and partial inventory loss, then recover the cleaner. Next, reconcile access gates, registry, leases/generations, remaining targets/bytes, overdue deadlines, and retry evidence. The aim is observing real progress alongside unresolved items rather than a single `"files deleted"` total.

Evidence must include app/policy versions, environment, dedicated zone, fault-injection timestamps, permitted target list, and before/after data states. Media sanitization or provider copies outside active-store scope require dedicated processes/evidence rather than extrapolating from app cleanup tests.

## 15. Maintaining policy across the development lifecycle

At requirements, define which temp data is created, why it is needed, who owns it, who may access it, and when it must end. Threat models connect these to overdue data retention, wrong-target deletion, races, orphans, and capacity exhaustion. Pick verifiable completion levels and lifetimes aligned with data sensitivity.

In design, establish metadata/intent, namespace boundaries, leases, promote handoffs, and cleanup/reconciliation. In implementation, verify what frameworks, converters, SDKs, and OSes actually write; test mid-step failures too. Explicitly define guarantees for local storage, object stores, caches, and backups rather than sharing one `deleted` flag.

In operations, monitor overdue resource age and bytes, resolve `BLOCKED` states, verify sweeper coverage, and test crash recovery. Every change to storage, permissions, converters, direct downloads, backups, or retention requires reviewing assumptions and affected verification cases.

Insufficient specification signs include "delete at end of request" ignoring background tasks; "15-minute TTL" conflating access with data persistence; "delete when lease expires" ignoring stale workers; "daily tmp sweep" lacking scope/identity; or "safely deleted" based on one API response. Every phrasing needs boundaries, conditions, timing, and evidence.

Temporary file cleanup achieves its goal when temp data has a finite lifecycle, access rights terminate per contract, cleanup never destroys valid data, and all unfinished items remain surfaced for handling. Those invariants must continue holding across process crashes, storage failures, concurrent operations, and system restores.
