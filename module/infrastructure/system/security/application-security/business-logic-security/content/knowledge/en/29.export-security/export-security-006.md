# Export retention — Managing exported data retention periods

## 1. An export is a copy that requires its own lifecycle

In the **Export Security** chapter of Business Logic Security, export retention is the set of rules determining where exported data is stored, how long it exists, when it is no longer accessible, and how to verify the purge of copies within managed scope.

A CSV, XLSX, or PDF file exported from a system often aggregates many objects and fields into a single place. Permissions to view source data can change after the file is created, while the file still sits in object storage, temporary directories, or an already-issued download URL. Therefore, deleting a job row in the database or hiding the Download button is not enough to enforce retention.

Within this module's scope, retention must preserve these business invariants:

- Users can only download exports that are within their retention period and within proper permission scope.
- Retries, re-downloads, or polling the status page do not automatically extend the export.
- Workers must not republish exports that have expired, been revoked, or been cancelled.
- Deletion targets the exact artifacts of the exact tenant/job without affecting source data or another job's files.
- The system does not report "everything deleted" while copies remain within scope needing handling.

The goal is to design an enforceable, verifiable lifecycle rather than merely attaching an `expiresAt` field to responses.

## 2. Distinguish retention milestones and scopes

### 2.1. Download expiration differs from payload deletion

| Concept | Meaning | Required evidence |
| --- | --- | --- |
| Access deadline | Until when the system still accepts new download requests | Time and permission check gate on the download path |
| Active payload purge deadline | When the file must be removed from serving storage and related temp locations | Scoped artifact deletion/reconciliation results |
| Backup/other copy retention | How long copies remain in backup systems or separate archives | Corresponding expiration/restoration policy and mechanisms |
| Metadata/audit retention | Which job and deletion records are kept, and for how long | Minimal data, access controls, and separate purge schedule |

An export whose download access has expired may still be waiting for purge. An object no longer appearing at a normal URL may still have old versions. Retaining job metadata does not mean keeping the raw payload intact.

Do not use a single vague `DELETED` label to mask all of these states. If only active storage cleanup has been verified, state that exact scope.

### 2.2. Server-determined policies

Retention periods may depend on export type, sensitivity, usage purpose, and organizational policy. Clients can choose an authorized report type, but must not decide to keep data indefinitely via self-asserted `retentionDays`, `expiresAt`, or object tags.

Numbers in this lesson are solely for technical design illustration, not general retention periods for real data. Convenience exports and original business records may have separate lifecycles; deleting an export does not mean deleting vouchers or source data.

### 2.3. Inventory every copy created

A job can create multiple artifacts:

```text
final file used for download
staging file prior to publication
temporary files and spill data on workers
intermediate chunks or compressed files
incomplete multipart uploads
old versions and replicas in object storage
distribution caches if any
copies in backups or infrastructure snapshots
related metadata, logs, and diagnostics
```

Without knowing which copies were created, the system can hardly prove retention was enforced. This inventory also prevents leaving behind a temporary file containing full data after the final file was deleted.

## 3. Choose fixed deadlines, not sliding activity windows

### 3.1. Clearly define the start milestone

An illustrative policy for internal exports:

```text
requestedAt: when the server accepted the job
firstReadyAt: the first time the job was successfully published
availability: 24 hours from firstReadyAt
maximumJobLifetime: 48 hours from requestedAt

accessExpiresAt = min(
  firstReadyAt + availability,
  requestedAt + maximumJobLifetime
)
```

The total job lifetime limit prevents a slow or repeatedly retried job from existing indefinitely before publication. If a worker finishes past that limit, do not publish the file as a fresh export with a full download window; route it to expiration handling and clean up staging.

### 3.2. Do not treat `updatedAt` as an implicit extension

The following actions must not push the deadline further out under this contract:

- User opening the progress page.
- Resending a request with the same idempotency key.
- Worker sending heartbeats or redelivering a message.
- Re-downloading the file or requesting a new download URL.
- Cleanup retries after storage errors.

`firstReadyAt` and the deadline are recorded during a controlled state transition. Do not overwrite them with the current time every time a consumer processes a READY message.

If the product permits extensions, that is a separate operation requiring permission, reason, new limits, state checks, and auditing. Never allow editing `expiresAt` directly through a routine job-update DTO.

### 3.3. Time must come from a trusted source

Store deadlines as absolute timestamps, consistently using UTC/`Instant`. Browsers may display them in the user's time zone, but must not determine expiration using client clocks.

Define clear boundary semantics: in this lesson, a new download request is valid only when `now < accessExpiresAt`. At the exact deadline instant, the export's download rights have expired. Participating services need clock synchronization and precision matching that commitment.

## 4. Unambiguous data and state models

### 4.1. Minimal lifecycle metadata

```text
ExportJob
  jobId, tenantId, requestedBy
  exportKind, normalizedRequestFingerprint, policyVersion
  requestedAt, firstReadyAt, accessExpiresAt
  availabilityState
  artifactManifestId, generation
  revocationReason, cancellationState if any

ArtifactManifest
  jobId, generation, manifestVersion
  list of server-managed artifactRefs
  copy type, location, storage version/generation
  sizes/checksums needed for identification and reconciliation

PurgeTask
  jobId, generation, manifestVersion
  purgeScope, state, attempt, lease/fencing data
  deleteDueAt, lastErrorCode, verifiedAt
```

Never use the display filename or a client-sent object key as the sole identifier for deletion. Artifact references must point to exact system-managed objects in storage.

### 4.2. Separate servability from cleanup progress

An illustrative model:

```text
availabilityState:
  REQUESTED → RUNNING → READY
                        → EXPIRED
                        → REVOKED
  REQUESTED/RUNNING → FAILED or CANCELLED

purgeState:
  PENDING → IN_PROGRESS → VERIFIED
                       → RETRYABLE_FAILURE
                       → BLOCKED
```

An export may already be `EXPIRED` while purge is still `PENDING`. It must be blocked from download immediately without waiting for `purgeState` to turn `VERIFIED`.

`READY` in the database is also insufficient to allow downloading: if the clock has passed the deadline before a sweeper marks `EXPIRED`, the gate must still reject. Time-based checks ensure correctness independent of cleanup schedules.

### 4.3. Do not delete metadata too early

Deleting the job before cleaning up objects can leave workers without a list of what to delete. Deleting expiration records while old messages or old backups can still reappear risks unintentionally republishing the export.

Keep minimal metadata/tombstones long enough to coordinate and prove enforcement within the chosen period. Tombstones can still contain identifying details, so they also need their own access controls and retention; do not blindly keep every detail forever.

## 5. Block access independently of deletion jobs

### 5.1. Download path must check permissions and deadline

A new download request must satisfy the appropriate conditions:

```text
actor is authenticated
AND matches tenant/job or holds explicitly granted sharing permission
AND still has permission to download the export's data type per policy
AND job has a valid READY artifact
AND is not revoked/cancelled under applicable state
AND decision time < accessExpiresAt
```

Permission to submit a job is not perpetual permission to download the file. When object or field permission scope changes, the system must enforce its published policy: evaluate current permissions, revoke exports, or apply separate historical-snapshot read permissions. A copy holding older data does not carry eternal read rights.

Enforce checks across download, preview, `HEAD`, `Range`/resume, and re-download paths per actual design. Hiding a UI button does not block a known URL.

### 5.2. Explicitly decide how to handle active streams

In the illustrative contract, the system evaluates conditions right before accepting a download initiation; a stream already accepted before the deadline may finish. A new resume request after the deadline must be re-evaluated and rejected.

If the product requires terminating streams at the deadline or upon revocation, it needs a transport mechanism that genuinely supports it and dedicated tests. Do not infer such capability from deleting metadata or expiring URLs. Data a user already validly downloaded to their device cannot be remotely recalled simply by deleting server files.

### 5.3. Presigned URLs have a separate lifecycle

For direct downloads via signed URLs, download capability deadlines must be bounded by the relevant milestones:

```text
URL expiry <= min(
  accessExpiresAt,
  now + server link lifetime cap,
  corresponding signing credential lifetime
)
```

Compute using the precision supported by the provider; do not round up and push the link past the deadline. Never issue links with non-positive remaining lifetime.

Amazon S3 describes presigned URLs as bearer capabilities bounded by signing credentials; S3 checks expiration upon receiving the request, and a download started before expiration can continue afterward. See [Amazon S3 — Using presigned URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html).

Once a direct URL is issued, changing permissions in the application does not force every storage request back through application policy. If current permissions must be checked on every request, consider an authenticated download gateway or a suitably designed revocation mechanism. Do not promise instant revocation merely because links have short TTLs.

Never log full signed URLs or expose them via public metadata. Distribution caches must also preserve access limits instead of serving cached copies after the application denies new downloads.

## 6. Java illustration: fixed deadline and download gate

### 6.1. Compute deadlines from server-side policy

Example using `Instant` and `Duration`; policy values are managed by the application:

```java
public record ExportRetentionPolicy(
        Duration availability,
        Duration maximumJobLifetime) {
    public ExportRetentionPolicy {
        Objects.requireNonNull(availability);
        Objects.requireNonNull(maximumJobLifetime);
        if (availability.isNegative() || availability.isZero()
                || maximumJobLifetime.isNegative()
                || maximumJobLifetime.isZero()) {
            throw new IllegalArgumentException("Invalid retention policy");
        }
    }
}

public Instant accessDeadline(
        Instant requestedAt,
        Instant firstReadyAt,
        ExportRetentionPolicy policy) {
    if (firstReadyAt.isBefore(requestedAt)) {
        throw new IllegalArgumentException("Invalid export timestamps");
    }
    Instant fromReady = firstReadyAt.plus(policy.availability());
    Instant absoluteLimit = requestedAt.plus(policy.maximumJobLifetime());
    return fromReady.isBefore(absoluteLimit) ? fromReady : absoluteLimit;
}
```

Publication continues only if the publish timestamp still falls before the computed deadline and the state/generation transition remains valid. Committed deadlines must not be recomputed from a new `firstReadyAt` on retries.

### 6.2. Download gate independent of sweepers

```java
@Transactional(readOnly = true)
public AuthorizedArtifact authorizeDownload(UUID jobId) {
    Actor actor = currentActor.requireActiveTenantActor();
    ExportJob job = exports.findInTenant(actor.tenantId(), jobId)
        .orElseThrow(ExportUnavailableException::new);

    authorization.requireCanDownload(actor, job);
    Instant decisionAt = clock.instant();
    if (job.availabilityState() != AvailabilityState.READY
            || job.accessExpiresAt() == null
            || !decisionAt.isBefore(job.accessExpiresAt())
            || job.artifactRef() == null) {
        throw new ExportUnavailableException();
    }

    return new AuthorizedArtifact(
        job.artifactRef(), job.generation(), job.accessExpiresAt(), decisionAt);
}
```

`Actor`, repositories, policy, and domain types must be implemented separately. `AuthorizedArtifact` is an internal descriptor for the download path, not a public token reusable at any time.

Conditions of use:

- Actor/tenant come from trusted context, not client `ownerId` query parameters or request bodies.
- Policy checks revocation/cancellation state and appropriate content read permissions. For instance, do not assume job ownership suffices for every export type.
- Decision timing and serving initiation must obey defined download boundaries. Do not queue a descriptor for hours and reuse it without re-checking.
- Artifact references pin to exact generations/versions, never opening a shared key whose contents another worker might overwrite.
- Error responses should avoid disclosing whether another tenant's job exists. Exact HTTP codes depend on API contracts.
- Verification transactions must not be held open across streaming large files just because a method carries an annotation; separate transfer lifecycles by design.

This code protects initiating downloads through the application. It does not delete payloads, revoke already-issued direct links, or replace cache controls.

## 7. Cleanup is a workflow with retries and evidence

### 7.1. Safely repeatable cleanup flow

An illustrative process:

```text
1. Select due jobs/artifacts from trusted metadata.
2. Claim purge task by generation and manifest version.
3. Record unservable state where appropriate; commit.
4. Delete exact artifacts in the manifest, outside long DB transactions.
5. Reconcile results across the chosen active storage scope.
6. Record VERIFIED using a conditional update on the exact claim/generation.
7. On failure: record retryable or BLOCKED state; never report deleted.
```

Absence of the exact object version can count as an idempotent success once verified with sufficient permissions/observation sources. Permission errors, timeouts, or dropped connections must not be assumed to mean "probably deleted".

A worker crashing after deleting an object but before updating metadata must be able to re-claim the task and reconcile, rather than regenerating the file to complete the job.

### 7.2. Never delete by client-controlled paths

Cleanup operates strictly within managed namespaces/buckets using server-side artifact IDs and mappings. For local files, verify the resolved canonical path lies within the designated export area and handle path semantics safely for the host OS.

Never target user-chosen filenames, unverified relative paths, or overly broad prefixes for deletion. A tenant A job must never cause cleanup to delete tenant B's files or source data.

### 7.3. Guard against stale workers and reappearing files

Races to handle:

- Cleanup selects generation G1 while a new worker already created G2.
- Worker G1 finishes uploading after the job was cancelled or expired.
- An old `READY` message runs after purge was already verified.
- Upload succeeds, yet the worker crashes before registering the artifact in metadata.

Use dedicated keys/namespaces per job and generation, conditional state transitions, appropriate leases/fencing, and tombstones to block late publication. A fencing token sitting solely in logs does not stop file writes outside the database; resources/publication paths must enforce corresponding checks.

Manifests and orphan detection must cover the gap between object write and metadata update. You can pre-register artifact creation intent, attach server-controlled metadata/tags, and run inventory reconciliation for artifacts not referenced by valid jobs.

Never treat a single "file absent" check as a permanent guarantee if stale workers can recreate the same location. Close late write/publish paths or continue orphan cleanup per guarantees.

## 8. Object storage: lifecycle, versioning, and multipart

### 8.1. Storage lifecycle is a helper layer, not the authorization clock

Object storage may support automatic expiration. However, application access deadlines must not rely on whether storage tasks have physically executed yet.

AWS notes that S3 Lifecycle processes expiration asynchronously without guaranteeing exact completion timing. See [Amazon S3 — Lifecycle configuration considerations](https://docs.aws.amazon.com/AmazonS3/latest/userguide/how-to-set-lifecycle-configuration-intro.html).

Therefore, pair lifecycle rules with active cleanup workers and reconciliation. If cleanup is required before a specific deadline, design dedicated capability/observability instead of pointing only at a configuration rule.

### 8.2. Delete markers do not mean all bytes vanished

In versioned buckets, expiration or standard deletes can create delete markers while prior data versions become noncurrent. AWS separately documents deleting current and noncurrent versions in [Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html).

Manifest/purge policies must know whether versioning is enabled, which versions were created, which replicas are in scope, and how to handle noncurrent versions. Seeing `GET` without a version ID return not found does not prove a specific version is unreadable.

Do not check only `HEAD key` on current versions if the system previously issued URLs pointing to older versions. Gather proper evidence for each version/target within cleanup scope using trusted inspection permissions.

### 8.3. Multipart uploads and temporary files have separate lifecycles

An incomplete multipart upload is not a published final object. S3 provides `AbortIncompleteMultipartUpload` to clean up incomplete parts; it does not delete completed objects. See [Amazon S3 — Deleting incomplete multipart uploads](https://docs.aws.amazon.com/AmazonS3/latest/userguide/mpu-abort-incomplete-mpu-lifecycle-config.html).

Similarly, workers can leave local chunks, temporary archives, or spill files behind on crash. Set appropriate lifetimes and cleanup mechanisms for each type, tying them to job/attempt where possible. Do not wait for a job to become `READY` before tracking these copies.

### 8.4. When storage locks retain data

An artifact may be blocked from deletion by a retention lock or legal hold. For example, S3 Object Lock protects object versions from deletion or overwriting per configured mode; see [Amazon S3 — Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html).

The application must show `BLOCKED` with an appropriate reason, continue blocking downloads per policy, and escalate to an authorized administrative role. Never falsely report purge `VERIFIED`, never auto-remove locks, and never silently extend download rights just because payloads cannot yet be deleted.

## 9. Backups, replicas, and recovery must not resurrect exports

### 9.1. Define retention per copy

Backups may retain data longer than active serving storage. If that is part of an approved design, clearly document scope, read/restore permissions, expiration, and cleanup state. Never use "fully deleted" to describe deleting only the active serving copy.

Encryption protects stored data, yet does not enforce access deadlines or prove all copies were deleted. Checksums identify/reconcile artifacts, not serve as proof of deletion.

### 9.2. Tombstones and current policies must survive restores

An old backup may contain `READY` jobs whose deadlines have not yet been flipped to `EXPIRED`. Upon restore:

- The download gate still checks current time, not just the state stored in the backup.
- Re-apply authoritative tombstones/revocations missing from the restored backup.
- Never restore public paths or caches as unauthenticated new download capabilities.
- Workers receiving old messages are still checked for generation, state, and deadline.
- Data restored for reconciliation does not automatically become published as user-facing exports.

Retain invalidation trails long enough relative to restorable backup windows and related message/job lifetimes, or provide equivalent reconstruction mechanisms. If those trails vanish when restoring an old backup, merely "having tombstones in the database" has not solved the problem.

### 9.3. Re-creating a file is a new controlled request

Users wanting fresh data after an export expires may create a new job if authorized, and if quotas and source data permit. The new job receives its own policy and deadline; never flip an `EXPIRED` job back to `READY` just to reuse an old URL.

For the same idempotency key of an expired request, return status/results per defined contract without auto-generating a new payload and resetting TTL. If a new request is allowed, the new intent identifier must be distinct and pass through current permission checks.

## 10. Metadata, logs, and audits also have retention

A job whose payload was deleted may still require minimal evidence such as job ID, policy version, purge scope, completion timestamps, and error codes. Keeping raw filters containing customer lists, report contents, or signed URLs is unnecessary to prove this.

OWASP emphasizes managing log retention alongside related copies/backups in the [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). For exports, apply clear policies to metadata and diagnostics rather than treating logs as exempt from all limits.

Useful audit records may capture:

```text
jobId, tenant reference, acting subject per policy
exportKind, policyVersion, generation, manifestVersion
accessExpiresAt, timestamp of download decision or denial
purgeScope, expected/reconciled artifact counts
error code, attempt, verifiedAt, correlationId
```

Restrict audit read access and avoid logging sensitive export contents. Even hashes or correlation IDs can be sensitive depending on context; never assume they are anonymous data.

User-facing messages should distinguish "download expired", "cleaning up data", and other publishable states. Do not present storage failures as though the file's usage window was extended.

## 11. Testing deadlines, retries, and real side effects

### 11.1. Use a controllable clock

Do not wait 24 hours or use sleep calls to test expiration. Inject `Clock` and use a fixed clock or `MutableClock` implemented by the test harness.

Three key milestones:

```text
T = accessExpiresAt
T - epsilon: download allowed if other conditions hold
T: new download request denied
T + epsilon: remains denied even before cleanup runs
```

Epsilon must match the precision of the layer under test. For signed URLs or databases truncating to seconds, test boundary transitions so rounding never extends expiration.

An important case:

```java
@Test
void expiredPayloadIsDeniedEvenBeforeCleanupRuns() {
    Fixture f = fixtures.readyExportWithPayloadPresent();
    clock.setInstant(f.accessExpiresAt());

    assertThatThrownBy(() -> downloadService.authorizeDownload(f.jobId()))
        .isInstanceOf(ExportUnavailableException.class);

    assertThat(storageProbe.exists(f.artifactRef())).isTrue();
}
```

`clock`, fixtures, and probes here are test harness components. This case proves the gate does not depend on file deletion; include a valid actor/context and a pre-deadline positive control to prevent false negatives.

### 11.2. Logic attack scenario matrix

| Scenario | Trigger | Oracle |
| --- | --- | --- |
| Sliding TTL | Open progress, re-download, retry same request | Recorded deadline remains unchanged |
| Client self-extension | Send non-contract retention/expiresAt | Does not extend duration or permissions |
| Too-late READY | Worker completes past maximumJobLifetime | Does not publish new download capability |
| Delayed sweeper | Keep payload present past accessExpiresAt | New requests still blocked |
| Stale link | Use issued URL past deadline/revocation per model | Does not exceed chosen access guarantee |
| Resume | Restart download after deadline | Evaluated as a new request per contract |
| Cross-tenant | Use another tenant's jobId or artifactRef | Neither downloads nor deletes mistakenly |
| Cleanup retry | Delete succeeds then response lost / worker crashes | Safe reconciliation; does not recreate payload |
| Old versions | Create delete marker while keeping noncurrent version | Does not report full scope purged while version remains |
| Incomplete upload | Worker crashes during multipart/staging | Incomplete parts tracked and cleaned |
| Late publish | Stale worker finishes after cancel/expire | Blocked from publishing; orphan artifact handled |
| Generation change | G1 cleanup runs while G2 exists | Does not delete G2; metadata updated conditionally |
| Storage refuses delete | Permission error or retention lock | Proper RETRY/BLOCKED state, no false VERIFIED |
| Backup restore | Restore old READY job after expiration | Does not resurrect download rights or republish |
| Metadata cleanup | Delete job before payload purge finishes | Tests catch lost traceability/artifact cleanup |

### 11.3. Separate application tests from storage evidence

Policy/clock tests verify access conditions and deadlines. Cleanup tests with fake storage allow controlling errors, crashes, and idempotency. Storage integration tests in dedicated environments must verify provider traits fakes do not fully emulate, such as versioning, multipart uploads, or object locks.

Do not treat a mock `delete()` invocation as proof all bytes/copies were purged. Nor treat a `403` when reading an object as proof the object no longer exists. Observation sources must have permissions and scope sufficient to draw that conclusion.

For races, coordinate with barriers/latches or fault injection at commit/upload/publish boundaries. After requests finish, read committed metadata in a new transaction and reconcile artifacts independently. Access logs or denial audits may be emitted; orders, prices, approvals, and source reservations must never change just because an export expired.

## 12. Operational monitoring and backlog handling

Useful metrics include:

- Overdue unpurged active payloads and maximum backlog age.
- Purge task counts in retry/`BLOCKED` broken down by reason.
- Aged orphan artifacts, staging files, and incomplete multipart uploads.
- Download denials after expiration or revocation.
- Late-completing jobs blocked from publication and rejected stale attempts.
- Alignment between manifests, storage inventory, and scoped purge outcomes.

An empty cleanup queue does not prove retention is working if the system never creates tasks for orphans or old versions. Reconcile from both job metadata and storage inventory within managed namespaces.

Example of honest reporting:

```text
Export: E-17, generation G3
Access: expired, gate rejecting new requests
Purge scope: active storage and registered staging
Expected artifacts: 4
Verified absent/deleted: 3
Remaining: 1 noncurrent version under storage lock
Purge state: BLOCKED
Backups: under separate policy, full deletion not claimed
```

Detailed operational info is restricted to appropriate roles. Users may need to know only that the export is no longer available; pending payload cleanup does not re-grant download rights.

When discovering a backlog, fix the root cause of omissions or retry errors alongside cleaning up artifacts. Never simply flip database state to `VERIFIED` to clean up dashboards.

## 13. Hands-on exercise

A system currently implements:

```text
- expiresAt is calculated as updatedAt + 30 days.
- Every progress poll updates updatedAt.
- Only a nightly cron checks expired files.
- Downloads only check job.status == READY.
- Signed URLs are re-issued with a fixed TTL even when the job is about to expire.
- Cleanup deletes only the current key in a versioned bucket and deletes the job row.
- Worker retries can reset READY and firstReadyAt.
- Backup restores bring back all old jobs without tombstone reconciliation.
```

Redesign it:

1. Choose start milestones, absolute limits, and a non-sliding deadline formula.
2. Distinguish download expiration, active storage purge progress, and backup/metadata retention.
3. Design a download gate along with link bounding and explicit resume semantics.
4. Build a manifest identifying final files, staging, old versions, and incomplete uploads.
5. Prevent stale workers from republishing or cleanup from deleting newer generations.
6. Define evidence required before recording purge `VERIFIED` and how to handle `BLOCKED`.
7. Write clock/race/restore tests proving expired exports do not resurrect and do not alter source data.

Export retention works properly when access deadlines are consistently enforced, copies are handled within defined scopes and deadlines, and retries, restores, or cleanup errors cannot create a new lifecycle beyond granted permissions.
