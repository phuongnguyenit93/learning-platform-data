# Designing a Dry-Run Verification Mode Before Executing Cleanup

## 1. Why Verify Before Deleting?

Cleanup is an operation capable of causing data loss. A file that looks old may still be referenced by a manifest, a segment thought to be orphaned may be in use by readers, or a snapshot may be the last remaining recovery point.

If a program discovers candidates and deletes them immediately in one pass, operators cannot easily know beforehand:

- Which files will be affected.
- Why each file was selected.
- How much space will be freed.
- Whether readers, writers, or backups are using any of the data.
- Which retention policy was applied.
- What happens if execution stops mid-way.

**Dry-run / check mode** separates identifying candidates from applying mutations. It produces a plan that can be reviewed, persisted, and verified before operators authorize execution.

For file-based storage systems in Java, check mode is especially valuable when cleaning up temporary files, orphan segments, expired snapshots, log archives, and old generations.

## 2. Distinguishing Scan, Plan, Quarantine, and Delete

Do not bundle every action into a single cleanup command. A clean workflow separates into four stages:

| Stage | Work | Modifies target data? |
| --- | --- | --- |
| Scan | Traverse metadata and collect state | Does not intentionally modify contents |
| Plan | Apply policy, classify, and generate report | No |
| Quarantine | Move candidates to isolation area | Yes |
| Delete | Permanently delete after grace period and checks | Yes |

Dry-run performs only scan and plan. It must never rename, truncate, move, chmod, write markers, or delete target files.

Writing reports to stdout or a dedicated report root is permissible. That is a reporting side effect and must be documented in the CLI contract; it must never mutate the data root under inspection.

## 3. Defining the Dry-Run Mode Contract

Before implementing, specify explicitly what dry-run promises:

- Never deletes or overwrites data files.
- Never moves files into quarantine directories.
- Never modifies manifests, indexes, retention markers, or commit state.
- Never intentionally alters permissions or timestamps via application logic.
- Every candidate receives a decision and classification reason.
- Unreadable metadata errors report as unknown/blocked rather than being ignored as safe.
- Reports state scan timestamp, policy version, data generation, and root scope.

Reading metadata may cause filesystems to update access times depending on mount options and providers. Java NIO offers no portable guarantee that reads never alter any physical metadata. If zero filesystem metadata side effects are strictly required, run against a read-only snapshot or appropriately configured mount, and verify on the deployment platform.

## 4. Selecting Execution Modes Explicitly

Never assume omitting flags from a cleanup command authorizes deletion. Choose modes explicitly:

~~~text
cleanup --dry-run
cleanup --write-plan plan-2026-12-09.json
cleanup --apply-plan plan-2026-12-09.json
cleanup --quarantine-expired
cleanup --delete-quarantined
~~~

Suggested CLI contract:

- No mode given: default to dry-run or fail with missing-mode error.
- `dry-run`: scan and print report only.
- `write-plan`: write plan artifact inside configured report root.
- `apply-plan`: require specific plan ID and re-verify all conditions.
- `quarantine`: move only approved files into isolation.
- `delete-quarantined`: delete only items past their waiting period.

Never offer an ambiguous flag like `force` that both skips checks and deletes. Overrides, if any, require dedicated administrative privileges, audit reasons, and bounded scope.

## 5. Defining Which Objects Are Eligible for Cleanup

Each data category needs its own lifecycle policy. Examples:

| Data type | Condition potentially permitting cleanup |
| --- | --- |
| Incomplete temporary upload | Past timeout, no active upload session |
| Staging file | Unreferenced by any transaction/job and past waiting period |
| Orphan segment | Not in valid manifest/generation and not being built |
| Old snapshot | Superseded by newer snapshot, expired retention, and unpinned |
| Log archive | Past log retention policy and backed up if required |
| Quarantine file | Past grace period and no legal hold |
| Rebuildable cache file | Unused by any process and safely reconstructible |

Never apply a single age threshold across all file types. File age does not prove a file holds no value.

## 6. Distinguishing ELIGIBLE, KEEP, and BLOCKED

A good plan needs more than just delete/skip. Use at least three states:

- **ELIGIBLE:** satisfies policy with sufficient evidence to enter the cleanup plan.
- **KEEP:** valid, not yet due, or still required.
- **BLOCKED:** insufficient evidence, errors present, currently in use, or violates safety boundaries.

Examples:

| Situation | State | Reason |
| --- | --- | --- |
| Expired temp file, no lease | ELIGIBLE | Past TTL and unreferenced |
| Snapshot within retention | KEEP | Not yet expired |
| Segment referenced by active manifest | KEEP | Still live data |
| Cannot read file attributes | BLOCKED | Insufficient evidence |
| Path contains disallowed symlink | BLOCKED | Cannot verify scope |
| Unknown which generation owns file | BLOCKED | Incomplete metadata |

The safe default is fail closed: missing data or errors never land a file on the deletion list.

## 7. Expressing Policies as Explainable Predicates

Cleanup policies must be versioned and expressed as verifiable predicates:

1. Root is on the allowlist.
2. Object belongs to a policy-managed file type.
3. Lifecycle state permits cleanup.
4. Expiration deadline has passed.
5. Unreferenced by the current manifest.
6. Not part of a generation being published or merged.
7. No active reader pins, writer leases, or running jobs.
8. Required backups completed and verified.
9. No legal holds or retention overrides.
10. Current fingerprint can be recorded for revalidation on apply.

Never infer "unreferenced" merely because a file was not found in one directory. Use authoritative manifests/indexes or source metadata.

## 8. Consistent Timestamps and Retention Handling

Policies must specify which timestamp governs:

- `createdAt`: creation timestamp.
- `archivedAt`: timestamp moved to archive.
- `expiredAt`: timestamp eligible for expiration.
- `lastModifiedTime`: last modification recorded by the filesystem.
- `lastAccessTime`: last access timestamp if supported by the filesystem.

Do not use `lastAccessTime` by default because filesystems may disable or update access times inaccurately. `lastModifiedTime` can also change during copies, restores, or administrative tools.

If retention is 30 days from `archivedAt`, compute from `archivedAt` in business metadata. Use `Instant`/UTC for timestamps and an injectable `Clock` for testing. Specify whether comparisons are strictly less-than or less-than-or-equal against cutoffs.

For example, `expiredAt <= now` qualifies on time. Never compute "30 days" in local wall-clock time if the policy specifies elapsed duration.

## 9. Never Delete Still-Referenced Data

For storage engines with manifests, segments, snapshots, or append-only logs, reference verification is the most critical check.

A file is considered orphaned only when:

- Absent from the current manifest.
- Unreferenced by retained snapshots.
- Absent from manifests being prepared for publish.
- Not part of running merge/compaction jobs.
- Not pinned by readers or backup jobs.
- Unreferenced by transaction/recovery journals.

Scans must read a consistent metadata snapshot. If the manifest mutates mid-scan, results can mix two generations and misclassify live files.

Record the generation ID or commit sequence observed by the scan so reviewers know the scope of conclusions.

## 10. Pinning Snapshots or Locking During Scans

Two common ways keep reference views consistent:

**Pin snapshot:** fetch the current manifest once, holding the generation ID and commit sequence throughout the scan. Readers/writers proceed per protocol, while the plan reflects the pinned snapshot.

**Acquire read lock:** use a read lock or shared `FileLock` if all participating processes follow the protocol. The lock protects metadata from mutation during the scan.

Do not hold locks longer than necessary. On huge stores, scans take time; pinning immutable generations usually impacts writers less. If metadata is mutable, use locks or pre/post-scan version checks.

`FileLock` is advisory and filesystem/provider-dependent. It does not guard against processes ignoring the lock protocol.

## 11. Constraining Root Scope and Validating Paths

Cleanup may operate only within a preconfigured set of roots. Never accept arbitrary root paths from untrusted user parameters.

Principles:

- Roots must be absolute paths.
- Normalize paths before comparing.
- Resolve the real path of roots per policy.
- Reject roots matching or residing inside public roots, release roots, or system roots.
- Use `Path.startsWith(Path)` for component-wise comparison, never string comparison.
- Prohibit relative paths escaping the root.
- Record root identity in plans for revalidation at apply time.

Never rely solely on one `normalize()` call to defeat symlinks. Subpaths can contain symbolic links, or parent directories can be swapped after checking.

## 12. Never Follow Symbolic Links When Scanning

During directory traversal, do not follow symbolic links by default. Classify symlinks explicitly:

- Link pointing outside root: `BLOCKED`.
- Link pointing into another root: `BLOCKED` or `KEEP` per policy; never auto-follow.
- Broken link: `BLOCKED`.
- Unverifiable link: `BLOCKED`.

Java's `Files.walkFileTree()` does not follow symbolic links unless `FOLLOW_LINKS` is passed. Inside `visitFile`, check `BasicFileAttributes.isSymbolicLink()` before accepting regular files.

Never run `Files.walk(root)` followed by unguarded recursive deletion. If a parent is replaced with a symlink between scan and apply, acting on old paths can touch files outside the root.

## 13. Fingerprints to Identify Scanned Files

Plans must save object identity evidence at scan time. A fingerprint may contain:

- Relative path.
- File type.
- File key if supported by the provider.
- Size.
- Last modified time.
- Generation/record ID.
- SHA-256 digest when content verification is needed.
- Policy and metadata versions used to classify.

Size and mtime are signals only, not proof of unchanged content. File keys may be unavailable or reused after deletion. For immutable data, generation IDs and manifest digests usually provide stronger proof.

If files can be modified in place, consider hashing content during scan or at apply time. For large files, measure hashing cost and consider switching to immutable generations.

## 14. Generating Reviewable Plan Artifacts

Plans should be immutable artifacts carrying IDs and policy versions:

~~~json
{
  "planVersion": 1,
  "planId": "cleanup-2026-12-09-001",
  "createdAt": "2026-12-09T04:00:00Z",
  "rootId": "file-store-prod",
  "rootGeneration": "gen-000042",
  "policyId": "orphan-segment-retention",
  "policyVersion": 3,
  "mode": "DRY_RUN",
  "eligibleCount": 12,
  "keepCount": 38,
  "blockedCount": 2,
  "eligibleBytes": 73400320,
  "candidates": [
    {
      "relativePath": "segments/segment-000011.dat",
      "decision": "ELIGIBLE",
      "reason": "NOT_REFERENCED_AND_RETENTION_EXPIRED",
      "sizeBytes": 1048576,
      "fileKey": "provider-file-key",
      "lastModified": "2026-11-01T08:00:00Z"
    }
  ]
}
~~~

Never record secrets, plaintext keys, or sensitive content inside plans. If paths reveal private information, restrict report access and apply dedicated retention.

Plan artifacts should be written to the report root, never inside the scanned data root. If plans drive apply executions, protect integrity with signatures/HMACs or store them where only authorized admin pipelines can edit them.

## 15. Reports Must Explain Why Each File Was Chosen

Do not print merely "12 files will be deleted". Each entry should include:

- Relative path.
- Data type.
- Decision (`ELIGIBLE`/`KEEP`/`BLOCKED`).
- Stable reason code.
- Expiration timestamp and cutoff.
- Size and total bytes.
- Checked generation/manifest.
- Backup/lease evidence if required by policy.
- Fingerprint for apply-time revalidation.

Example reason codes:

| Reason code | Meaning |
| --- | --- |
| `RETENTION_NOT_EXPIRED` | Not yet due |
| `REFERENCED_BY_MANIFEST` | Still referenced by manifest |
| `ACTIVE_READER_PIN` | Reader still pins it |
| `ACTIVE_WRITER_LEASE` | Writer/job still active |
| `BACKUP_NOT_VERIFIED` | Backup unverified |
| `LEGAL_HOLD` | Hold placed |
| `SYMLINK_REJECTED` | Disallowed symlink |
| `ATTRIBUTES_UNREADABLE` | Metadata unreadable |
| `ELIGIBLE_ORPHAN` | Verified orphan past retention |

Stable reason codes decouple dashboards, audits, and tests from free-form prose.

## 16. Example Data Model for CleanupPlan

Java 17 example using records to represent plans and candidates. This is a data model; serializers must enforce schema versions and input size limits when reading plans from files.

~~~java
import java.time.Instant;
import java.util.List;

enum CleanupDecision {
    ELIGIBLE,
    KEEP,
    BLOCKED
}

record FileFingerprint(
        String fileKey,
        long sizeBytes,
        Instant lastModified,
        String sha256) {
}

record CleanupCandidate(
        String relativePath,
        CleanupDecision decision,
        String reasonCode,
        FileFingerprint fingerprint) {
}

record CleanupPlan(
        int planVersion,
        String planId,
        Instant createdAt,
        String rootId,
        String rootGeneration,
        String policyId,
        int policyVersion,
        List<CleanupCandidate> candidates) {
    CleanupPlan {
        candidates = List.copyOf(candidates);
    }
}
~~~

Never treat a plan object directly as deletion authorization. A plan is only a scan output; apply must re-check signatures/approvals, policy version, root identity, and fingerprints.

For Java 11 compatibility, replace records with immutable classes validating inputs in constructors and making defensive copies of collections.

## 17. Example Policy That Classifies Only Without Deleting

Policies should return decisions and reasons without performing destructive I/O:

~~~java
import java.time.Clock;
import java.time.Instant;

record RetentionMetadata(
        Instant expiresAt,
        boolean referenced,
        boolean pinned,
        boolean legalHold,
        boolean backupVerified) {
}

record PolicyResult(
        CleanupDecision decision,
        String reasonCode) {
}

final class CleanupPolicy {
    private final Clock clock;

    CleanupPolicy(Clock clock) {
        this.clock = clock;
    }

    PolicyResult evaluate(RetentionMetadata metadata) {
        if (metadata == null || metadata.expiresAt() == null) {
            return new PolicyResult(
                    CleanupDecision.BLOCKED, "RETENTION_METADATA_MISSING");
        }
        if (metadata.legalHold()) {
            return new PolicyResult(CleanupDecision.KEEP, "LEGAL_HOLD");
        }
        if (metadata.referenced()) {
            return new PolicyResult(
                    CleanupDecision.KEEP, "REFERENCED_BY_MANIFEST");
        }
        if (metadata.pinned()) {
            return new PolicyResult(CleanupDecision.KEEP, "ACTIVE_PIN");
        }
        if (!metadata.backupVerified()) {
            return new PolicyResult(
                    CleanupDecision.BLOCKED, "BACKUP_NOT_VERIFIED");
        }
        if (metadata.expiresAt().isAfter(Instant.now(clock))) {
            return new PolicyResult(
                    CleanupDecision.KEEP, "RETENTION_NOT_EXPIRED");
        }
        return new PolicyResult(
                CleanupDecision.ELIGIBLE, "RETENTION_EXPIRED_AND_UNREFERENCED");
    }
}
~~~

The policy never calls `Files.delete()`, `Files.move()`, or modifies metadata. Injecting `Clock` lets tests pin timestamps and deterministically test `expiresAt` boundaries.

In production applications, `RetentionMetadata` must come from authoritative sources such as manifests, lease registries, and backup inventories; never synthesize these flags by guessing from filenames.

## 18. Scanner Only Reads Metadata and Collects Candidates

A scanner can use `Files.walkFileTree()` without enabling `FOLLOW_LINKS`:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

final class CleanupScanner {
    static List<CleanupCandidate> scan(Path configuredRoot)
            throws IOException {

        if (configuredRoot == null || !configuredRoot.isAbsolute()) {
            throw new IOException("Data root must be an absolute path");
        }
        if (Files.isSymbolicLink(configuredRoot)) {
            throw new IOException("Data root must not be a symbolic link");
        }

        Path root = configuredRoot.toRealPath();
        List<CleanupCandidate> candidates = new ArrayList<>();

        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attrs) {

                Path relative = root.relativize(file);

                if (attrs.isSymbolicLink() || !attrs.isRegularFile()) {
                    candidates.add(new CleanupCandidate(
                            relative.toString(),
                            CleanupDecision.BLOCKED,
                            "UNSUPPORTED_FILE_TYPE",
                            null));
                    return FileVisitResult.CONTINUE;
                }

                Object providerFileKey = attrs.fileKey();
                FileFingerprint fingerprint = new FileFingerprint(
                        providerFileKey == null ? null : providerFileKey.toString(),
                        attrs.size(),
                        attrs.lastModifiedTime().toInstant(),
                        null);

                // Policy/manifest lookup runs during the plan step.
                candidates.add(new CleanupCandidate(
                        relative.toString(),
                        CleanupDecision.BLOCKED,
                        "REQUIRES_POLICY_EVALUATION",
                        fingerprint));

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file,
                    IOException error) {
                Path relative = root.relativize(file);
                candidates.add(new CleanupCandidate(
                        relative.toString(),
                        CleanupDecision.BLOCKED,
                        "ATTRIBUTES_UNREADABLE",
                        null));
                return FileVisitResult.CONTINUE;
            }
        });

        return List.copyOf(candidates);
    }
}
~~~

This example neither deletes nor moves files. Every regular file stays `BLOCKED` until the plan step consults manifests, retention, leases, and backups to classify it. That ensures the scanner never turns "observed file" into "deletable file".

For huge stores, do not hold all candidates in heap. Stream plans in batches to report staging or use a dedicated database/index, always using a commit marker to distinguish complete plans from interrupted ones.

## 19. Revalidate at Apply Time; Never Trust Old Plans Blindly

Between dry-run and apply, things can change:

- A file was replaced by another file with the same name.
- A segment became referenced by a new manifest.
- A reader started pinning the snapshot.
- A backup job failed or became incomplete.
- Retention policies were updated.
- The root was remounted or redirected to another volume.

Therefore, apply must re-verify:

1. Plan ID and integrity.
2. Root ID/real path and filesystem identity.
3. Policy version remains authorized.
4. Manifest generation and commit sequence.
5. File still exists, is a regular file, and stays inside root.
6. Fingerprint still matches.
7. No new references, leases, pins, or legal holds.
8. Backup requirements remain satisfied.
9. Approval remains valid and within scope.

If any condition changed, mark that item `STALE`/`BLOCKED` and skip deletion. Do not attempt "best-effort" deletion of everything else without clear reporting.

## 20. Separating Approval from Planning Privileges

Users or processes authorized to scan should not automatically be authorized to delete data. Separate roles:

| Role | Permission |
| --- | --- |
| Scanner | Reads metadata and generates plans |
| Reviewer | Inspects candidates, reasons, sizes, and policies |
| Approver | Approves plan ID/scope |
| Executor | Quarantines or deletes approved plans |
| Auditor | Reads reports and events without mutating data |

Approvals should bind to the plan hash, root ID, policy version, and expiration time. If even a single candidate changes, the hash changes and the old approval becomes invalid.

For automated cleanup, approvals can be pre-configured policy approvals. Even then, executors must still revalidate each file right before mutating it.

## 21. Quarantining Before Permanent Deletion

For valuable data, do not delete immediately upon apply. Move eligible files into a separate quarantine area:

~~~text
data-root/
  segments/
  manifests/

/var/lib/acme-quarantine/
  cleanup-plan-001/
    segment-000011.dat
    quarantine-manifest.json
~~~

Quarantine requires:

- Dedicated, non-public root.
- Restricted read/write permissions.
- Same filesystem if atomic moves are needed.
- Manifest recording source, destination, plan ID, fingerprint, and timestamp.
- Clear grace period.
- Restore procedure checking collisions and integrity.
- Appropriate backup/retention policies.

If `Files.move(..., ATOMIC_MOVE)` is unsupported by the provider or source/target span filesystems, never silently fall back to copy-delete when policy mandates atomicity. Report an error and preserve the source file.

## 22. Permanent Deletion After the Grace Period

Permanent deletion is a separate step carrying higher approval than quarantine. Before deleting, verify:

- The grace period has elapsed.
- No restore requests or legal holds exist.
- Quarantine manifest is valid.
- Quarantined file fingerprint matches.
- Backup or retention requirements are met.
- The current deletion plan remains approved.
- Audit logs can record the outcome.

Never claim secure erase merely from calling `Files.delete()`. Filesystems, SSD wear leveling, snapshots, journals, and backups may still retain physical copies. Crypto-shredding or media sanitization requires dedicated platform and security processes.

## 23. Handling Race Conditions and Multiple Processes

A dry-run may be completely accurate at scan time yet wrong at apply time. To minimize races:

- Use immutable generations and manifest pointers where supported by the architecture.
- Enforce a lock protocol across writers, readers, and cleanup executors.
- Pin generations while planning and retain until plan expiry.
- Revalidate immediately before move/delete.
- Restrict write permissions on parent directories to prevent path swapping.
- Never follow symlinks.
- Use `SecureDirectoryStream` when supported for safe relative operations on directory handles.
- Across multiple processes, use stable lock files and `FileLock` obeyed by all processes.

Do not hold an exclusive store-wide lock for hours just to scan. Prefer snapshot/pinning, then take brief locks at apply time. Whenever safety cannot be proven, mark candidates `BLOCKED`.

## 24. Idempotence and Recovery When Executors Stop

Executors can crash after moving a subset of files to quarantine. Apply must be repeatable without deleting wrong files or double-processing.

Each candidate should track state:

~~~text
PLANNED
  |
  v
REVALIDATED
  |
  v
QUARANTINED
  |
  v
VERIFIED
  |
  v
DELETED
~~~

Failure states like `STALE`, `BLOCKED`, or `FAILED` must be persisted separately. On retry:

- If source remains and target is absent, execute move after revalidation.
- If source is absent while quarantine target exists with matching fingerprint, verify state instead of moving again.
- If both exist or both are absent, halt to reconcile.
- Never use destination names that could overwrite prior quarantine files.
- Every transition requires an audit event and plan/candidate ID.

A stable operation ID helps detect retries of the same action.

## 25. Rate Limiting and Operational Impact

Cleanup can cause heavy I/O load, lock contention, or fill quarantine. Cap:

- Files scanned per batch.
- Bytes hashed per interval.
- Concurrent moves/deletes.
- Total quarantine bytes.
- Lock hold duration.
- KMS/backup/reference lookups if policies depend on external services.
- Run duration and retry counts.

Prioritize small files, long-expired files, or low-load areas if desired, provided ordering is documented in the plan. Never let cleanup contend unboundedly with critical write workloads during peak hours.

## 26. Reports, Audits, and Metrics

A minimal dry-run report should show:

~~~text
Plan: cleanup-2026-12-09-001
Mode: DRY_RUN
Root: file-store-prod
Generation: gen-000042
Policy: orphan-segment-retention v3

Scanned: 1,284
Eligible: 12 files / 70 MiB
Keep: 1,250 files
Blocked: 22 files
Estimated reclaimable bytes: 73,400,320
Mutations to data root: 0
~~~

Useful metrics:

| Metric | Meaning |
| --- | --- |
| `cleanup_scan_files_total` | Total files scanned |
| `cleanup_eligible_files` | Eligible candidate count |
| `cleanup_blocked_files` | Blocked file count |
| `cleanup_estimated_bytes` | Projected bytes to reclaim |
| `cleanup_scan_duration` | Scan duration |
| `cleanup_plan_age` | Plan age |
| `cleanup_stale_candidates_total` | Candidates no longer matching at apply |
| `cleanup_quarantined_files_total` | Quarantined file count |
| `cleanup_deleted_files_total` | Deleted file count |
| `cleanup_failures_total` | Failures by stage |

Audit events should carry actor, plan ID, policy version, candidate ID, reason, fingerprint, operation, outcome, and timestamp. Never log file contents or secrets in reports.

## 27. Testing Dry-Run and Cleanup Executors

| Scenario | What to verify |
| --- | --- |
| Dry-run over sample directory | No target file contents altered or deleted |
| File not past retention | `KEEP` with accurate reason |
| File referenced by manifest | `KEEP` |
| File with active reader pin | `KEEP` or `BLOCKED` |
| File under legal hold | `KEEP` |
| Unreadable attributes | `BLOCKED` |
| Invalid root | Stops before scanning |
| Out-of-root symlink | Never followed and target never deleted |
| File modified after plan | Apply marks `STALE` |
| Manifest changes generation | Apply revalidates and blocks newly referenced items |
| Tampered plan | Integrity/approval check fails |
| Policy version changed | Requires new plan or new approval |
| Crash mid-quarantine | Retry does not overwrite or lose files |
| Quarantine target exists | Never overwrites; reconciles |
| Atomic move unsupported | Reports error per policy, no silent fallback |
| Grace period not elapsed | No permanent deletion |
| Backup unverified | `BLOCKED` |
| Concurrent cleanup processes | Lock protocol prevents duplicate work |
| Report root full | Does not modify data root |

To prove "dry-run writes no data", compare inventories, file sizes, digests, manifest generations, and related metadata before and after. Test on real filesystems/providers; unit tests on temporary directories do not replace integration tests on production-like volumes.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Dry-run deletes then reports | No review opportunity | Separate scan/plan from executor |
| Using file age alone | Deletes still-referenced files | Check manifests, pins, and lifecycle metadata |
| Ignoring metadata read errors | Unknown items get deleted | Fail closed, mark `BLOCKED` |
| Omitting policy version | Cannot explain past decisions | Version policies and plans |
| Applying overly stale plans | Deletes files whose state changed | Revalidate fingerprints and references |
| Trusting size/mtime as identity | Swapped files can be mistaken | Use appropriate generations/file identities/digests |
| Following symlinks | Deletes outside root | Do not follow links and protect parents |
| Lacking quarantine | Accidental deletes are hard to recover | Quarantine and grace period |
| Falling back to copy-delete | Can leave partial states | Fail when atomicity is required |
| Holding one lock across entire scan | Blocks writers long-term | Snapshot/pin and lock briefly on apply |
| Deleting keys/backups before retention | Unrecoverable data | Coordinate cleanup with backup/key lifecycles |
| Reports showing totals only | Cannot audit individual decisions | Reason codes and candidate fingerprints |

## 29. Recommended Operational Workflow

A workflow suitable for scheduled operations:

1. Select root ID and policy version.
2. Pin snapshot or capture a consistent metadata view.
3. Scan per allowlist without following symlinks.
4. Read manifest, lease, backup, and retention metadata.
5. Classify each candidate as `ELIGIBLE`, `KEEP`, or `BLOCKED`.
6. Generate an immutable plan carrying root generation, policy version, and fingerprints.
7. Output report for reviewers.
8. Approve plan ID/hash and expiration window.
9. On apply, verify approval, root, and policy.
10. Revalidate each candidate right before mutating.
11. Move candidates to quarantine via safe protocol.
12. Verify quarantine and record audits.
13. Wait out the grace period.
14. Run a dedicated delete plan and revalidate one last time.
15. Delete, record outcomes, and retain reports per audit retention.

Whenever any step cannot prove safety conditions, halt that candidate and report the explicit reason. Never expand scope arbitrarily just to meet a space-reclamation target.

## 30. Checklist Before Enabling Automated Cleanup

| Question | Required outcome |
| --- | --- |
| Is dry-run the default? | Missing mode never deletes |
| Are scan and apply separated? | Plans are standalone artifacts |
| Are roots allowlisted? | Arbitrary paths rejected |
| Are policies versioned? | Decisions are reproducible |
| Are `KEEP`/`BLOCKED` distinguished? | Unknowns never become eligible |
| Are manifests and pins checked? | Referenced data never deleted |
| Are fingerprints recorded? | Apply detects changed files |
| Does apply revalidate? | Old plans are never blindly trusted |
| Are approvals bound to plan hashes? | Approvals match exact scope |
| Do quarantine and grace periods exist? | Recovery path exists |
| Are symlinks/TOCTOU handled? | Cannot escape root |
| Are locks and idempotence in place? | Multi-process and retries are safe |
| Are I/O and capacity capped? | Cleanup does not saturate storage |
| Do reports/audits state full reasons? | Each candidate is explainable |
| Have crash and real filesystem tests run? | Evidence exists before production |

Dry-run verification mode turns deletion into a reviewable and verifiable decision. Scanning collects state, policies classify, plans record evidence, reviewers approve, and executors revalidate before making changes. By defaulting to fail closed, avoiding symlinks, honoring manifests/leases/backups, quarantining, and logging audits, systems can clean up end-of-life data while preserving recoverability when state changes or processes fail.
