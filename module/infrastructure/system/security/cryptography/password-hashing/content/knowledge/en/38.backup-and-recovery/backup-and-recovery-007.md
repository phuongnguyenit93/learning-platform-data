# Deleting expired backups: protecting password verifiers across the entire backup lifecycle

**Chapter:** Backup and Recovery  
**Topic:** Deleting expired backups  
**Module scope:** SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING — storing and verifying passwords securely against offline guessing threats; distinguishing password hashing from general encryption; comparing Argon2id, bcrypt, scrypt, and PBKDF2; applying salts, tuning work factors, upgrading hashes, and securing login flows.

## Learning objectives

After completing this lesson, learners can:

1. Explain why database backups holding password verifiers remain **sensitive authentication assets**, even without plaintext passwords.
2. Distinguish **expired per retention policy**, eligible for deletion, held by legal/security holds, and actually deleted across storage layers.
3. Map dependencies among full backups, incremental backups, snapshots, replicas, archives, object versions, backup catalogs, and disaster recovery copies prior to deletion.
4. Design controlled backup deletion workflows avoiding accidental removal of the **sole restore point** or violating RPO/RTO.
5. Understand the limits of deletion APIs, object lifecycles, immutable/WORM storage, crypto-erasure, and secure deletion on SSD/cloud storage.
6. Protect password verifiers, salts, peppers, KDF metadata, audit logs, and key material during backups, retention, and post-deletion.
7. Generate audit evidence of deletion decisions without **placing password hashes, peppers, or credential data into audit logs**.
8. Test retention, legal holds, dependency chains, restores, deletions, and incident response using synthetic data.

## 1. Why are expired backups a password hashing security concern?

An authentication database may store:

- Argon2id encoded verifiers.
- bcrypt strings and costs.
- Salts, KDF parameters, and derived digests.
- Scheme/version metadata, input profiles, and credential revisions.
- Account state, MFA enrollment metadata, and session/security versions.

A password verifier is not decryptable ciphertext, yet anyone holding a copy can perform **offline password guessing**. Because they bypass the login API, server-side rate limits and account lockouts cannot restrict attempts on private hardware.

Backups routinely multiply copies of that exact data:

~~~text
Primary credential database
  ├─ Full backup
  ├─ Incremental backup
  ├─ Snapshot
  ├─ Cross-region copy
  ├─ Archive tier
  ├─ Disaster recovery copy
  └─ Restore test copy
~~~

Deleting an account or password verifier from the primary database leaves older copies holding previous verifiers intact. Conversely, careless backup deletion can destroy recoverability after ransomware, corruption, or faulty deployments.

Two competing goals must be balanced:

- **Retain backups long enough and independently enough** to recover per operational policy.
- **Delete backups once retention purpose ends**, shrinking surviving credential material and exposure surface.

> Expired backups require a verifiable workflow: evaluate retention, check holds and dependencies, confirm restore coverage, delete exact copies, and archive secret-free evidence.

### Hashes in backups still support offline guessing

Suppose the live database uses Argon2id with unique salts and strong work factors. Last week's backup may still hold:

~~~text
account_id
password_scheme = bcrypt
password_verifier = [old encoded verifier]
credential_revision = 17
updated_at = [timestamp]
~~~

The user may have changed their password after the backup ran. If the backup leaks, attackers can still guess the old password. If that password was reused elsewhere, impact extends beyond the original system.

**Never consider old backups harmless merely because passwords changed on the primary.** Historical verifiers retain attack value until copies are properly secured or reach end-of-life.

## 2. Distinguishing expired, eligible for deletion, and deleted

These three states are not equivalent:

| State | Meaning | Action |
| --- | --- | --- |
| **Active retention** | Still within the retention window | Retain and protect |
| **Expired by policy** | Passed normal retention timestamp | Submit for eligibility evaluation |
| **On hold** | Subject to legal hold, security incident hold, or preservation order | Do not delete under normal lifecycle |
| **Dependency protected** | Required by an active restore chain or DR recovery point | Retain until dependency is superseded |
| **Eligible for deletion** | Past retention, no holds, and no active dependencies | Eligible to enter deletion workflow |
| **Deletion requested** | Deletion decision approved and submitted | Await provider/worker execution |
| **Deletion in progress** | Deleting objects/versions/replicas/indexes across scope | Monitor progress |
| **Deletion confirmed at configured layer** | Storage layer confirms deletion per its semantics | Record evidence and state exact claim scope |
| **Residual copy under separate retention** | Copy persists in another backup, archive, or legal hold | Continue managing under respective retention |

Passing an expiration timestamp **does not automatically allow immediate deletion**. An object may be frozen under a legal hold, anchor an active incremental chain, or serve as the sole DR copy meeting RPO.

Likewise, a successful deletion API call does not prove every physical copy, replica, cache, archive, and provider backup vanished instantaneously.

### Key principles

- **Expired** is a calculation against policy.
- **Eligible** is the outcome of checking holds, dependencies, and restore coverage.
- **Deleted** must be qualified by the exact semantics and evidence of each storage layer.

Never collapse all three into a single boolean like `expired=true` and delete blindly.

## 3. What do backups contain in a password hashing system?

Database backups hold diverse data types:

| Component | Could appear in backup? | Concern |
| --- | --- | --- |
| Password verifier | Yes | Offline guessing if leaked |
| Salt | Yes | Non-secret, yet travels with verifier |
| Argon2id `m/t/p` and version | Yes | Aids verification and cost analysis |
| bcrypt prefix/cost | Yes | Reveals legacy scheme/cost |
| scrypt `N/r/p` or PBKDF2 PRF/iterations | Yes | Metadata required for verification |
| Unicode input profile | Yes | Needed for consistent legacy verification |
| Pepper secret | Should not reside inside credential DB backup | Out-of-DB secret requiring separate management |
| Pepper key ID | Possibly | Key-reference metadata only |
| MFA recovery code verifier | Possibly | Sensitive authenticator material |
| Reset token verifier/state | Possibly | Needs replay protection |
| Session/revocation state | Possibly | Old restores may resurrect revoked sessions |
| Account PII | Yes | Privacy, retention, and access control |
| Audit events | Possibly | Separate retention, must exclude secrets |

### Keep peppers separate from database backups

Peppers are secrets managed outside the database via secret managers, KMS, or HSMs. Never include raw peppers in backups holding password verifiers. If peppers are backed up in a dedicated secrets backup system, that backup maintains **separate retention, ACLs, encryption, and deletion workflows**.

If a DB backup leaks while the pepper stays safe, well-designed pepper schemes can limit offline guessing. Yet never treat peppers as an excuse to lower work factors or log hashes. If both DB backups and pepper backups leak together, that extra protection collapses.

## 4. Inventory before deleting

Safe deletion is impossible without knowing which backups exist and how they depend on one another.

A useful inventory tracks:

~~~text
backup_id
dataset_id
source_system
backup_type
created_at_utc
retention_until_utc
storage_location
storage_class
encryption_key_reference
parent_backup_id
dependency_set
replica_locations
object_version_ids
immutable_until_utc
legal_hold_state
security_hold_state
restore_validation_state
deletion_state
~~~

These fields illustrate the model, not a mandatory schema.

### Inventory must cover

- Full backups.
- Incremental/differential backups.
- Database snapshots and volume snapshots.
- Cross-region/cross-account copies.
- Object versions and delete markers.
- Archive/cold storage.
- Backup catalogs and indexes.
- DR copies and recovery vaults.
- Exports created by support/admins.
- Restore-test copies and temporary staging environments.
- Backups of logs, queues, and secret-management systems where present.

### Look beyond filenames

Backups exist as object keys, snapshot IDs, database recovery points, vault recovery points, or version IDs. Filenames and creation dates alone cannot identify every copy.

Inventories must synchronize from **backup catalogs and storage provider metadata** with clear update timestamps, owners, and authoritative sources. If catalogs are stale or miss regions, never assume discovery is complete.

### Classify data before deleting

Datasets can be labeled by category:

- **AUTH_CREDENTIALS:** password verifiers and account security state.
- **AUTH_AUDIT:** authentication events stripped of sensitive payloads.
- **SECRETS:** pepper/key material and secret metadata.
- **APPLICATION_DATA:** other application data.
- **ANALYTICS:** aggregated/de-identified data.

Classification drives differentiated retention and access rules. Never pipe password hashes into analytics merely to retain history; to audit migrations, store **scheme/policy/revision/outcome** without verifiers.

## 5. Defining a retention policy

Retention policies should clearly state:

- **Which datasets** are backed up.
- Which schedule creates backups.
- How many recovery points are kept.
- Standard operational retention vs. archive retention.
- How legal/security holds pause deletion.
- Whether cross-region/cross-account copies carry distinct windows.
- When backups become eligible for deletion.
- Who approves exceptions.
- How long deletion evidence is retained.
- When restore testing is required before retiring a recovery point.

### Illustrative policy example

~~~yaml
dataset: auth-credential-db
timezone: UTC
schedule:
  daily: enabled
  weekly: enabled
  monthly: enabled
retention:
  daily_days: 14
  weekly_weeks: 8
  monthly_months: 12
holds:
  legal_hold_blocks_deletion: true
  security_incident_hold_blocks_deletion: true
deletion:
  require_dependency_check: true
  require_restore_coverage: true
  require_audit_record: true
  require_approval_for_manual_delete: true
~~~

Durations here are **example values**, not legal advice or universal standards. Retention must derive from RPO/RTO, contracts, regulations, threat models, and operational cost.

### Retention should not rely solely on creation date

A backup created on day X may be scheduled to expire on day Y. Yet if a legal hold or security incident hold begins in the interim, policy may demand **freezing deletion**. An older backup can also anchor a newer recovery point.

Eligibility must therefore be computed at deletion time, not solely at backup scheduling time.

## 6. Full, incremental, and differential: dependency chains dictate deletion order

Many backup engines do not store every recovery point as an independent object.

~~~text
Full backup F1
  ├─ Incremental I1
  │    └─ Incremental I2
  │         └─ Incremental I3
  └─ Recovery point requires F1 + I1 + I2 + I3
~~~

Deleting F1 or I2 while a recovery point still depends on them renders restores impossible.

### Distinguishing backup types

| Type | Contents | Deletion consequence |
| --- | --- | --- |
| **Full** | Complete dataset at backup time | Often anchors multiple incremental chains |
| **Incremental** | Changes since prior backup point | May require all parent segments in chain |
| **Differential** | Changes since latest full backup | Requires root full backup |
| **Snapshot** | Point-in-time state, often copy-on-write | May share blocks with other snapshots |
| **Continuous log/WAL archive** | Logs enabling point-in-time recovery | Segments spanning the recovery window must remain |
| **Export/archive** | Standalone copy or data bundle | Requires tracking format, keys, and companion metadata |

### Delete by dependency, not simple chronological order

Recommended approach:

1. Identify all recovery points still within retention.
2. Build the dependency graph across fulls, incrementals, WALs/logs, and snapshots.
3. Mark all nodes referenced by valid recovery points.
4. Mark all nodes under holds.
5. Select only unreferenced, eligible nodes for deletion.
6. Confirm post-deletion that remaining recovery points stay restorable.

Never delete a parent merely because its individual age passed if children still depend on it and the engine lacks safe chain materialization/compaction.

### Example

~~~text
F1: past normal retention
I1: 5 days retention remaining, depends on F1
I2: 2 days retention remaining, depends on I1

Cannot delete F1 yet unless I1/I2 are superseded
by a standalone recovery point or new chain.
~~~

If your engine supports synthetic fulls or chain consolidation, verify the operation completed and passed restore tests before deleting source segments.

## 7. Verifying restore coverage and RPO/RTO before deletion

**Deleting backups prematurely** can leave systems unable to meet recovery objectives.

- **RPO (Recovery Point Objective):** maximum data loss tolerated.
- **RTO (Recovery Time Objective):** target duration to restore operations.

Even when a backup passed its retention timestamp, if deleting it breaks recovery coverage over a required window, it is not safe to delete.

### Questions to answer

1. After deletion, does at least one valid recovery point remain for every policy-required window?
2. Is there a standalone full backup or complete incremental chain?
3. Are WAL/transaction logs sufficient to replay to required points?
4. Are encryption keys needed for restore still available?
5. Are backup catalogs and restore metadata intact?
6. Has restore capability been tested recently?
7. Do DR copies in separate regions/accounts satisfy targets?
8. Does deletion affect any legal holds or incident investigations?
9. Are stray copies lingering in archives, object versions, or temporary restore environments?

### Never rely on "newer backup exists" as sole proof

A newer backup might be corrupted, missing WALs, schema-incompatible, or undecryptable due to deleted keys. Before removing older recovery points, confirm **verified restore coverage** per policy.

You don't necessarily restore every single backup immediately before deleting an old one, but you do need representative testing, integrity verification, and checks across critical dependencies.

## 8. Legal holds and security incident holds

Data past normal retention may still be barred from deletion due to:

- Litigation evidence preservation mandates.
- Security incident investigations.
- Audit or contractual obligations.
- Fraud investigations.
- Preservation mandates set by legal/compliance.

### Holds must be explicit states

A hold record may include:

~~~text
hold_id
dataset_id
backup_id or scope
hold_type
created_at
created_by
approved_by
reason_code
review_due_at
released_at
release_authority
~~~

Never store password hashes or raw credentials in hold metadata. Store only backup references and policy-compliant reason/authority metadata.

### Check holds at two points

- When planning deletion.
- Immediately before executing deletion.

Holds can be placed after a batch job is queued. A job might calculate eligibility at 02:00 and delete at 02:10; if a legal hold lands at 02:05, the worker must **re-check** before committing deletion.

### Never override holds automatically

Only authorized roles/processes may release a hold. Automated lifecycle rules must never ignore hold flags simply because retention expired.

## 9. Object storage: deleting an object may leave versions intact

Many object stores support versioning. With versioning enabled, a standard delete often inserts a **delete marker** hiding the current object while older versions remain intact.

~~~text
Object key: auth-backup-2026-01-01

Version v1: full backup holding credential verifiers
Version v2: metadata update
Delete marker: object disappears from default listings

Yet v1/v2 remain stored and recoverable
until explicitly deleted per provider semantics.
~~~

### Components to inspect

- Current object version.
- Noncurrent object versions.
- Delete markers.
- Replicated objects in other regions/accounts.
- Lifecycle transitions to archive tiers.
- Object Lock / retention locks.
- Per-object/version legal holds.
- Incomplete multipart uploads.
- Inventory reports and backup catalogs.
- Temporary restore copies or exports.

### Lifecycle rules don't automatically understand business dependencies

Storage lifecycle rules act on prefixes, tags, age, or storage classes. A naive "delete after N days" rule unaware of chains, holds, and restore coverage can destroy critical recovery points.

Use automated storage lifecycles for datasets with **simple retention and managed dependencies**, while relying on eligibility engines or approval gates for chained/security-sensitive backups.

### Never claim physical erasure occurred instantaneously

Providers use internal replication, erasure coding, caching, and storage layers. A delete API call confirms logical state per the service contract; it does not prove every underlying physical block was overwritten instantly.

Deletion evidence should state precisely **what the provider confirmed**, never claiming physical secure erasure without corresponding attestations.

## 10. Immutable backups, WORM, and ransomware protection

Immutable or WORM (Write Once Read Many) backups prevent edits/deletions for a configured lock window, defending against ransomware or compromised admin credentials attempting to wipe backups.

Immutability carries an explicit trade-off: **locked backups cannot be deleted early on routine request** until the lock expires.

### Separate objectives

- **Ransomware protection:** keep copies safe from attacker tampering/deletion during protection windows.
- **Retention compliance:** preserve data for policy-required durations.
- **Data minimization/deletion:** purge data once retention purpose ends and no holds remain.

These objectives can conflict. Designs must select realistic lock periods and modes—never apply infinite locks arbitrarily.

### Before enabling immutable retention

- Pick lock durations aligned with RPO, threat model, and retention duties.
- Audit who can create, extend, shorten, or lift locks.
- Understand provider compliance vs. governance modes and override rules.
- Ensure legal holds aren't conflated with retention locks.
- Test post-lock-expiry lifecycle transitions.
- Plan object/version cleanup once protection windows end.
- Never place peppers inside backups merely because storage is immutable.

### Never try to bypass locks

When a backup is immutable or under legal hold, never seek workarounds to force deletion. Verify policies, approvers, and release rules. Bypassing locks can destroy evidence, breach obligations, or wreck recoverability.

## 11. Crypto-erasure: key destruction can render data undecryptable

Systems often encrypt backups with dataset- or backup-scoped **data encryption keys (DEKs)** protected by KMS/HSM key encryption keys (KEKs).

~~~text
Backup ciphertext
  └─ encrypted with DEK
       └─ DEK wrapped by KEK in KMS/HSM
~~~

**Crypto-erasure** makes encrypted data unrecoverable by destroying every copy of the required decryption keys under an evaluated design.

It is not magic and fails if backups aren't properly encrypted or key copies remain elsewhere.

### Conditions to verify

1. Backups are encrypted with **keys scoped specifically enough** to the dataset/scope slated for erasure.
2. All ciphertext copies depend exclusively on those keys.
3. Zero raw DEKs exist in logs, memory dumps, configs, local files, or exports.
4. Zero DEK backups or copies wrapped under alternate key hierarchies remain recoverable.
5. KEKs/key material can actually be destroyed under KMS/HSM semantics.
6. Dual approvals, audits, and recovery impact assessments are enforced.
7. Key deletion does not break restoration of other active datasets.

### Shared keys complicate crypto-erasure

If one KEK wraps thousands of backups, destroying it destroys access to all of them. Deleting one wrapped DEK while a copy of that DEK exists elsewhere leaves data decryptable.

Crypto-erasure-friendly designs use **clear key scoping and per-backup/per-dataset keys** inside manageable wrapping hierarchies—though more keys increase management, rotation, and recovery overhead.

### Key deletion needs its own retention tracking

If key backups/escrows outlive ciphertext, deleting ciphertext isn't crypto-erasure. If keys are destroyed prematurely, retained backups become unrestorable.

**Never delete a KEK/DEK merely because one backup expired** if other backups or recovery points still rely on it. Map key-to-object dependencies first.

## 12. Limits of secure delete on SSDs, cloud, and distributed storage

Standard delete commands typically unmark objects or dereference blocks. On SSDs, wear leveling, garbage collection, and remapped blocks mean overwriting exact physical locations is non-trivial compared to spinning disks.

Cloud storage uses internal replication and erasure coding; customers generally do not control physical media directly.

### State deletion claims accurately

| Deletion method | What you can claim | What you must not claim without guarantees |
| --- | --- | --- |
| Delete API succeeded | Provider accepted object deletion per API contract | All physical blocks overwritten immediately |
| Deleted all object versions | Enumerated versions removed per storage semantics | Zero internal provider replicas/archives outside contract scope |
| Lifecycle expiration | Eligible objects processed by lifecycle worker per policy | Instant erasure across all storage tiers |
| Destroyed unique encryption key | Data bound exclusively to that key cannot be decrypted with remaining keys, if designed soundly | Plaintext caches/dumps/exports elsewhere also vanished |
| Provider-attested media sanitization | Sanitization level stated in provider certifications/contracts | Inferring physical guarantees from a UI "Delete" button |
| Filesystem file unlink | Path no longer accessible via filesystem | Old blocks guaranteed overwritten |

### SSDs and physical media

When self-managing storage drives, use sanitization procedures approved for the specific media, firmware, and hardware. Never assume single- or multi-pass file overwrites suffice on SSDs.

For cloud-managed media, rely on **provider documentation/attestations and contracts**. Never make physical erasure claims exceeding what providers attest.

## 13. Deleting copies across the entire footprint

A single backup deletion request can span numerous logical copies:

~~~text
Backup ID B-2026-001
  ├─ Primary object version
  ├─ Noncurrent object version
  ├─ Cross-region replica
  ├─ Archive copy
  ├─ Backup catalog entry
  ├─ Restore staging copy
  ├─ Export file
  └─ Search/index metadata
~~~

Not every stack has all of these layers, yet your inventory must show which copies exist and whether any sit outside scope.

### Metadata deletion differs from data deletion

- Deleting a catalog entry hides the backup without removing underlying objects.
- Deleting an object leaves stale catalog entries behind.
- Deleting the current version leaves noncurrent versions intact.
- Deleting the primary copy may leave cross-region replicas untouched.
- Deleting a snapshot may leave standalone exports behind.
- Deleting an index does not delete source data.

Workflows should key off **backup_id and copy/version IDs**, never fuzzy names or prefixes alone.

### Check every place holding copies

- Backup vaults.
- Object storage buckets.
- Snapshot services.
- Replication destinations.
- Archive/cold storage.
- DR accounts/projects.
- Restore/test accounts.
- CI/CD artifacts if test backups were ever exported.
- Local admin exports.
- Vendor-managed backup services.
- Data warehouses or analytics if credential records were accidentally copied.

Where a storage layer is inaccessible or a vendor lacks deletion evidence, record **unverified scope** rather than claiming full erasure.

## 14. Backup deletion workflow: check first, delete, verify after

A safe workflow tracks explicit states:

~~~text
DISCOVERED
  ↓
RETENTION_EXPIRED
  ↓
HOLD_CHECKED
  ↓
DEPENDENCIES_CHECKED
  ↓
RESTORE_COVERAGE_CONFIRMED
  ↓
APPROVED_FOR_DELETION
  ↓
DELETION_REQUESTED
  ↓
DELETION_IN_PROGRESS
  ↓
PROVIDER_CONFIRMATION_RECEIVED
  ↓
REPLICA_AND_VERSION_CHECKED
  ↓
DELETION_RECONCILED
~~~

If any mandatory check fails, transition to **BLOCKED / REVIEW_REQUIRED** rather than forging ahead.

### Step 1 — Discover

Pull inventories from backup catalogs, provider APIs, and managed copies. Record inventory timestamp and sources.

### Step 2 — Evaluate retention

Compute expiration in UTC based on policy version, dataset class, and holds. Avoid inconsistent local clocks or timezones.

### Step 3 — Check holds

Verify legal/security holds immediately before deleting. If hold status is unreachable or uncertain, **do not delete**.

### Step 4 — Check dependencies

Inspect full/incremental/WAL/snapshot chains and active recovery points. If dependency graphs are incomplete, halt.

### Step 5 — Confirm restore coverage

Confirm alternate recovery points satisfy RPO/RTO and required encryption keys/metadata remain recoverable.

### Step 6 — Approve

For credential backups or manual deletions, enforce policy approvals. Separate retention-policy authors, requesters, and executors when risk warrants dual control.

### Step 7 — Delete

Delete exact object/version/copy IDs via least-privilege provider APIs. Avoid broad wildcard prefixes without verified manifests.

### Step 8 — Verify

Check object versions, replicas, archive states, catalog entries, and cross-region copies per provider semantics.

### Step 9 — Reconcile

Update deletion states and archive evidence. If one copy fails, mark **PARTIAL**, retry safely, or escalate—never mark the whole backup deleted.

## 15. Pseudocode: eligibility checks and dry-run

The snippet below is **illustrative pseudocode**—it calls no cloud APIs and deletes no files. It demonstrates gates every backup must pass before eligibility.

~~~python
from dataclasses import dataclass
from enum import Enum
from datetime import datetime, timezone

class DeletionDecision(Enum):
    KEEP_RETENTION = "keep_retention"
    BLOCKED_BY_HOLD = "blocked_by_hold"
    BLOCKED_BY_DEPENDENCY = "blocked_by_dependency"
    BLOCKED_BY_RESTORE_COVERAGE = "blocked_by_restore_coverage"
    REVIEW_REQUIRED = "review_required"
    ELIGIBLE = "eligible"

@dataclass(frozen=True)
class BackupRecord:
    backup_id: str
    retention_until: datetime
    legal_hold: bool
    security_hold: bool
    has_live_dependents: bool
    restore_coverage_confirmed: bool
    inventory_complete: bool

def assess_deletion(record: BackupRecord, now: datetime):
    if now.tzinfo is None:
        raise ValueError("Use timezone-aware UTC timestamps")

    if not record.inventory_complete:
        return DeletionDecision.REVIEW_REQUIRED

    if record.legal_hold or record.security_hold:
        return DeletionDecision.BLOCKED_BY_HOLD

    if now.astimezone(timezone.utc) < record.retention_until.astimezone(timezone.utc):
        return DeletionDecision.KEEP_RETENTION

    if record.has_live_dependents:
        return DeletionDecision.BLOCKED_BY_DEPENDENCY

    if not record.restore_coverage_confirmed:
        return DeletionDecision.BLOCKED_BY_RESTORE_COVERAGE

    return DeletionDecision.ELIGIBLE

# Evaluates a synthetic record only; performs no deletion.
fixture = BackupRecord(
    backup_id="fixture-auth-backup-001",
    retention_until=datetime(2025, 1, 1, tzinfo=timezone.utc),
    legal_hold=False,
    security_hold=False,
    has_live_dependents=False,
    restore_coverage_confirmed=True,
    inventory_complete=True,
)

decision = assess_deletion(
    fixture,
    datetime(2026, 1, 1, tzinfo=timezone.utc),
)
assert decision is DeletionDecision.ELIGIBLE
~~~

### Why does the pseudocode exclude delete commands?

Eligibility is a **business/policy decision**, whereas execution depends on provider semantics, object versions, replication, and holds. Never bundle broad cloud delete permissions directly into a simple policy evaluator.

Production implementations should separate:

- **Inventory provider adapter:** lists all copies/versions.
- **Retention policy evaluator:** computes expirations/holds.
- **Dependency graph:** validates chains.
- **Approval service:** records authorization.
- **Deletion executor:** deletes exact identifiers.
- **Verifier/reconciler:** confirms post-delete state.
- **Audit sink:** records credential-free metadata.

## 16. Dry-run and manifest prior to execution

Before bulk deletion, produce an immutable or controlled manifest:

~~~json
{
  "job_id": "retention-job-fixture-2026-001",
  "policy_version": "backup-retention-v3",
  "generated_at_utc": "2026-01-15T02:00:00Z",
  "mode": "dry_run",
  "candidate_count": 2,
  "eligible_count": 1,
  "blocked_by_hold_count": 1,
  "items": [
    {
      "backup_id": "fixture-auth-001",
      "decision": "eligible",
      "copy_count": 3
    },
    {
      "backup_id": "fixture-auth-002",
      "decision": "blocked_by_hold",
      "copy_count": 2
    }
  ]
}
~~~

IDs and timestamps above are synthetic. Manifests **must never list password hashes, salts, peppers, raw account rows, or backup payloads**.

### Reviewing manifests

- Does candidate count align with inventory?
- Are all copies/versions accounted for?
- Have any new legal/security holds appeared?
- Is the dependency graph complete?
- Is restore coverage backed by evidence?
- Are storage locations/accounts/regions accurate?
- Are there overly broad wildcards or prefix matches?
- Is the job running the current policy version?
- Did anyone alter retention/holds after manifest generation?
- Did the manifest go stale and require recalculation?

### Revalidation immediately before delete

A dry-run at 02:00 does not authorize blind deletion at 10:00 if state changed. Before each batch or high-risk item:

1. Re-read hold state.
2. Re-read dependency state.
3. Verify object/version IDs.
4. Confirm active permissions and approvals.
5. Verify target provider endpoints.
6. Only then invoke the deletion executor.

If inventory changed, **reconcile or regenerate** the manifest.

## 17. Deleting backups and incremental/archive copies

Special cases:

### Compacted backup chains

When full/incremental chains consolidate into a new full backup, verify:

- The new full backup completed and passed integrity checks.
- Required restore tests passed.
- Metadata/catalogs point cleanly to the new chain.
- RPO/RTO remains satisfied.
- Zero recovery points still depend on the old chain.
- Holds do not bar deleting source segments.

Only then mark old segments eligible.

### Archive tiers with long retrieval delays

Archive/cold storage often carries slow retrieval times and distinct fees. Never treat an archive object as a fast recovery point if RTO requires quicker restores.

Once archives expire, delete per provider semantics; while retained, enforce the same key, ACL, and inventory protections as hot backups.

### Object versioning and replication

Confirm whether delete calls apply to:

- Current version.
- Noncurrent versions.
- Delete markers.
- Replication destinations.
- Cross-account/cross-region versions.
- Archive copies and pending lifecycle transitions.

A delete on a source bucket may not propagate to every version or replica depending on provider config. Read exact semantics and verify.

## 18. Encryption at rest and key lifecycles

Encrypt backups at rest and in transit, yet remember encryption does not replace password KDFs. If attackers obtain both ciphertext and keys, password verifiers remain extractable for offline guessing.

### Illustrative key hierarchy

~~~text
KMS/HSM KEK
  └─ wraps dataset DEK
       └─ encrypts backup object
            └─ contains password verifier records
~~~

### Separate key purposes

- **DEK:** encrypts backup payload.
- **KEK:** protects DEKs.
- **Pepper/HMAC key:** participates in password verifier protection if used.
- **TLS keys/certificates:** protect network transport.
- **Signing keys:** authenticate manifests/integrity if used.

Never share one key across purposes for convenience. Enforce domain separation and explicit key purposes.

### Key deletion does not erase other secret copies

Crypto-erasure applies only when backups depend exclusively on the destroyed key and zero alternate key copies exist. It never erases plaintext inside:

- Temporary restore directories.
- Application memory/core dumps.
- Export files.
- Unencrypted logs.
- Support attachments.
- Other backups encrypted under different keys.

If a plaintext export sits outside the backup, destroying the backup key leaves that export exposed.

## 19. Pepper backups and recovery need separate policies

When using peppers, applications need pepper keys to verify passwords. Peppers are usually managed in KMS/HSM/secret managers under separate backup/recovery rules.

### Balancing availability and secrecy

- If a pepper is lost, logins may fail to verify dependent verifiers.
- If peppers are backed up loosely, leaking both a DB dump and key backup strips the extra defense layer.
- Deleting a pepper key before migration finishes locks out accounts still referencing it.
- Keeping retired keys unnecessarily long after zero verifiers depend on them extends secret exposure.

### Key inventory

~~~text
pepper_key_id
purpose = password-verifier-pepper
created_at
active_for_create
allowed_for_verify
rotation_state
dependent_credential_count_bucket
backup_reference
retirement_eligibility
hold_state
~~~

This is administrative metadata holding zero raw keys. Key retirement/deletion must verify **credential dependencies** and backup/restore obligations.

### Keep peppers out of credential backups

If DB backups include raw peppers, key separation collapses. When key backups are needed for DR, isolate them in dedicated key-management storage with separate approvals, encryption, dual control, and retention.

## 20. Restoring from backup: inspect security state before opening traffic

Backups can restore application data while holding:

- Password verifiers predating recent password changes.
- Revoked MFA factors.
- Stale session epochs.
- Reset tokens not marked used.
- Accounts not yet disabled.
- Retired KDF schemes or sunset policy versions.

Therefore, **database restore success does not authorize opening authentication traffic**.

### Restore checklist

1. Restore into an isolated environment closed to production logins.
2. Verify backup integrity and chain completeness.
3. Verify encryption keys/KMS access; never pull peppers from DB backups.
4. Check schema/library compatibility for Argon2id/bcrypt/scrypt/PBKDF2 verifiers.
5. Reconcile password secret versions, MFA factor versions, and session revocations against trusted post-backup security events.
6. Handle reset/recovery tokens potentially redeemed after backup time.
7. Identify accounts affected by lost credential changes.
8. Verify disabled/suspended account state and security holds.
9. Test login/password change/MFA/session revocation with synthetic fixtures.
10. Open traffic only after DR runbook sign-off.

### Why can old backups resurrect old passwords?

If a backup predates a password change, the old verifier remains inside the restored table. Opening login without reconciling security versions lets the old password verify again.

That is why **security event logs/outboxes and revocation states** require dedicated retention and recovery designs alongside credential tables.

Never use logs holding password hashes to reconstruct credentials. Events should carry only versions, outcomes, and safe metadata.

## 21. Deleting expired backups can affect incident investigations

If a backup serves as incident response evidence, normal lifecycle deletion can destroy evidence.

A **security incident hold** should define:

- Exact account/dataset/backup IDs in scope.
- Requester and approver.
- Reason and incident ID, free of verifiers.
- Review date.
- Hold release procedure.
- Auditing on all edits.

Never hold all backups indefinitely just because "they might help an investigation someday." Long retention inflates credential exposure, privacy risk, and cost. Holds require explicit **scope and review deadlines**.

### If a backup containing password hashes leaks

Upon unauthorized access to a backup, evaluate:

- Schemes and work factors present.
- Password quality/reuse risks.
- Whether peppers leaked too.
- Other sensitive account/security state inside the backup.
- Which regions, archives, or vendors hold copies.
- Post-backup credential changes.
- Whether password resets/session revocations are required by incident policy.

Never delete the leaked backup and assume the attacker has no copy. Deletion cannot recall exfiltrated data; **incident response and impact reduction** remain mandatory.

## 22. Auditing deletions: evidence must exclude password hashes

Deletion workflows require audits proving decisions and states without creating secondary verifier stores.

A deletion event may record:

~~~json
{
  "event_type": "BACKUP_DELETION_CONFIRMED",
  "job_id": "retention-job-2026-001",
  "backup_id": "backup-inventory-id",
  "dataset_class": "AUTH_CREDENTIALS",
  "policy_version": "backup-retention-v3",
  "decision": "eligible",
  "copy_count_expected": 3,
  "copy_count_confirmed": 3,
  "provider_confirmation": "confirmed",
  "timestamp_utc": "2026-01-15T03:10:00Z",
  "actor": "retention-worker-role"
}
~~~

Fields are illustrative. Never log:

- Password verifiers.
- Salts or derived digests.
- Raw pepper/DEK/KEK values.
- Backup payloads.
- Account password records.
- Reset/session tokens.

### Traceable operational evidence

Retain:

- Backup IDs / object version IDs.
- Retention policy versions.
- Hold/dependency eligibility outcomes.
- Approval references.
- Deletion request/operation IDs.
- Provider responses/statuses.
- Replica/archive reconciliation status.
- Timestamps and worker identities.
- Exception/retry states.

If checksums are needed to confirm object identity, record only policy-approved **object integrity metadata**; never hash password verifiers or sensitive contents into logs.

### Do not overstate claims

If a provider confirms only that an object version is unreachable via API, log that exact status. If archive copies remain or the provider gives no physical sanitization attestation, document the unverified scope explicitly.

## 23. Access control for retention/deletion workers

A retention worker needs no access to read password rows merely to delete backup objects.

### Least privilege

- Workers read metadata catalogs and policies.
- Workers check holds/dependencies via scoped APIs.
- Workers delete only approved backup/version IDs.
- Workers cannot query or export password verifiers.
- KMS key-deletion permissions are separated from object-deletion permissions.
- Manual overrides require approvals and audits.
- Separate backup creation, deletion approval, and deletion execution roles based on risk.

### Separating key deletion from object deletion

Deleting objects and destroying keys carry different failure modes. If one worker can wipe both all backups and all KEKs, compromising that worker can permanently destroy organizational recoverability.

Consider:

- Dual control for key retirement.
- Separate roles/approvals for crypto-erasure.
- Immutable backup locks.
- Rate limits and batch-size caps.
- Deletion allowlists per dataset/account/region.
- Alerts whenever deletion counts spike above baseline.

Never grant broad storage admin rights simply for convenience in running a retention script.

## 24. Error handling and idempotent retries

Batch deletions can encounter:

- Provider timeouts after accepting a request.
- One replica deleted while another stays pending.
- Object Locks still active.
- Newly added legal holds.
- Stale catalogs.
- Unreachable dependency graphs.
- KMS keys not yet past waiting periods.
- API throttling.
- Network partitions.

### Statuses to distinguish

| Outcome | Action |
| --- | --- |
| **ELIGIBLE** | Proceed to approval/deletion |
| **BLOCKED_HOLD** | Stop and retain object |
| **BLOCKED_DEPENDENCY** | Do not delete; inspect chain |
| **BLOCKED_RESTORE_COVERAGE** | Do not delete |
| **PROVIDER_PENDING** | Track operation; do not assume completion |
| **PARTIAL_COPIES_REMAIN** | Reconcile remaining copies |
| **RETRYABLE_ERROR** | Backoff retry using the same operation ID if supported |
| **PERMANENT_ERROR** | Escalate to manual review/incident |
| **CONFIRMED_WITHIN_SCOPE** | Provider confirmed within defined scope |

### Idempotency

- Assign stable IDs to every job/item.
- Record provider operation IDs.
- Retries must never accidentally select another backup due to shifted wildcards/prefixes.
- Re-check holds and eligibility before retrying.
- If an object is already gone, verify its ID and state before marking success.
- If partial copies remain, never mark the backup completely deleted.
- Never re-trigger key deletion solely because an object delete retried.

A timeout does not prove the provider rolled back. The provider may have completed deletion while the response dropped; reconcile via operation status or inventory instead of firing a broader delete command.

## 25. Practical exercise: building a deletion manifest for synthetic backups

Suppose inventory holds:

| Backup ID | Type | Retention | Hold | Dependency | Restore coverage |
| --- | --- | --- | --- | --- | --- |
| B-A | Full | Expired | None | I-A1 depends on it | Yes |
| B-B | Full | Expired | Legal hold | None | Yes |
| B-C | Independent snapshot | Expired | None | None | Yes |
| B-D | Incremental | Expired | None | Unknown | Unconfirmed |
| B-E | Full | Unexpired | None | None | Yes |

### Classification

- **B-A:** not yet eligible because incremental I-A1 still depends on it.
- **B-B:** blocked by legal hold.
- **B-C:** eligible once inventory, approvals, and provider versions are verified.
- **B-D:** review required; dependency and restore coverage are unknown.
- **B-E:** retain under active retention.

### Illustrative result manifest

~~~json
{
  "job_id": "dry-run-example",
  "items": [
    {"backup_id": "B-A", "decision": "BLOCKED_DEPENDENCY"},
    {"backup_id": "B-B", "decision": "BLOCKED_HOLD"},
    {"backup_id": "B-C", "decision": "ELIGIBLE"},
    {"backup_id": "B-D", "decision": "REVIEW_REQUIRED"},
    {"backup_id": "B-E", "decision": "KEEP_RETENTION"}
  ]
}
~~~

**Never delete an entire batch merely because most items are eligible.** Evaluate each backup individually and revalidate eligibility immediately before deletion.

## 26. Testing retention, deletion, and restores

| Scenario | Expected outcome |
| --- | --- |
| Backup within active retention | Not deleted |
| Expired backup, no holds/dependencies, sufficient coverage | Evaluated as eligible |
| Active legal hold | Deletion blocked |
| Security incident hold added post-dry-run | Revalidated and deletion blocked |
| Hold service unreachable | Review/block; never fail open |
| Full backup with active incremental child | Parent not deleted |
| Incremental chain missing metadata | Review required |
| Incomplete synthetic full | Source chain retained |
| Unconfirmed restore coverage | Recovery point not deleted |
| Object versioning enabled | Current and noncurrent versions handled per policy |
| Lingering delete marker | Not mistaken for deleting all versions |
| Unprocessed cross-region replica | Partial status recorded |
| Remaining archive copy | Full deletion not claimed |
| Active Object Lock | Lock not bypassed |
| KMS key shared with other backups | Key not destroyed |
| DEK has alternate wrapped copy | Crypto-erasure not claimed |
| Unencrypted backup | Crypto-erasure not applied |
| Provider delete API timeout | Operation reconciled before retry |
| Provider returns pending | Not marked confirmed |
| One of three copies fails deletion | `PARTIAL_COPIES_REMAIN` |
| Retry on same backup ID | Idempotent; zero unintended deletions |
| Wildcard/prefix matches more than manifest | Halts for review |
| Stale catalog | Inventory rebuilt/reconciled |
| Catalog entry deleted while object remains | Mismatch detected |
| Object deleted while catalog stale | Metadata reconciled |
| Pepper backup still exists | Key tracked per dependencies; secret not claimed erased |
| Credential DB restored from old backup | Password/MFA/session versions reconciled |
| Restore missing WAL/log chain | Production traffic withheld |
| Password reset after backup time | Old password rejected post-restore |
| MFA factor revoked post-backup | Old factor not resurrected |
| Stale session epoch restored | Reconciled/revoked before opening traffic |
| Deletion audit event | Contains no password hashes or peppers |
| Retention worker lacks DB row SELECT rights | Still deletes via minimal metadata/APIs |
| Unauthorized deletion attempt | Blocked and audited |
| Batch size exceeds cap | Throttled / requires approval |
| Restore test in isolated environment | Zero verifiers leaked into logs/traces |
| Backup exported into support ticket | Detected and blocked per policy |

## 27. Runbook when deletion breaks recovery coverage

If a backup needed by a recovery chain was deleted:

1. **Halt related batches/jobs** to prevent deleting more dependencies.
2. Identify backup IDs, parent/child chains, and surviving copies.
3. Inspect archives, cross-region copies, object versions, vaults, and provider recovery features.
4. Never fabricate catalog entries pretending the backup still exists.
5. If a valid copy survives, restore metadata/chains per tested runbooks.
6. Assess RPO/RTO impact and notify operations/DR teams.
7. If no compliant restore point remains, activate incident/continuity plans.
8. If the credential DB must restore from an older backup, reconcile security state before opening auth.
9. Investigate why dependency checks missed it.
10. Add regression tests and tighten deletion approval gates.

Never promise recovery of permanently deleted data. Ground actions in surviving copies and real provider recovery capabilities.

## 28. Runbook when a backup containing password verifiers leaks

If a backup or archive holding credential DB data suffers unauthorized access:

- Identify the backup, capture time, and data scope.
- Map scheme distribution: Argon2id, bcrypt, scrypt, PBKDF2.
- Assess work factors, password quality/reuse risks, and pepper status.
- Determine whether attackers could obtain keys or other exports.
- Identify post-backup account password changes; old hashes still aid guessing.
- Watch for unobservable offline cracking risk followed by online credential stuffing.
- Consider password resets, step-up auth, and session revocation per exposure and policy.
- Place remaining backups/replicas/archives under incident hold; never destroy evidence prematurely.
- Never paste verifiers into SIEM, chat, or emails as proof.
- Never claim deleting backups recalls exfiltrated copies.
- Log incident evidence by backup ID, scheme/cost bucket, and scope—never raw credentials.

**Backup deletion manages copies under your control; it never recalls data already stolen by an attacker.**

## 29. Common mistakes

| Mistake | Consequence | Correct approach |
| --- | --- | --- |
| Deleting immediately when retention date passes | Can break dependencies/holds | Full eligibility checks |
| Deleting full backup while incrementals depend on it | Breaks restore chain | Dependency graphs and consolidation |
| Deleting current object and assuming all versions vanished | Noncurrent versions linger | Delete/verify all versions in scope |
| Deleting source bucket while forgetting replicas | Copies survive elsewhere | Cross-region/cross-account inventories |
| Deleting catalog entries instead of objects | Data remains stored yet orphaned | Separate metadata from source data |
| Age-only lifecycle rules | Ignores holds/dependencies | Policy engines and hold checks |
| Deleting legal holds when retention ends | Destroys evidence or breaches mandates | Only authorized roles may release |
| Bypassing immutable object locks | Breaks WORM controls | Wait for lock expiry per governance |
| Crypto-erasing with a shared KEK | Breaks unrelated backups | Key dependency mapping |
| Deleting wrapped DEK while raw copies remain | Data stays decryptable | Key inventory and all-copy checks |
| Treating delete API success as physical secure erase | Overstated claims | State exact provider semantics |
| Overwriting SSD files and assuming erasure | Wear leveling / remapped blocks remain | Media/provider-specific sanitization |
| Deleting newest backup before restore-testing | Corrupt new backup goes unnoticed | Restore coverage evidence |
| Restoring old backup and immediately opening auth | Old passwords/MFA/sessions resurrect | Reconcile security state |
| Deleting pepper keys before migration ends | Users fail verification | Key dependency/retirement checks |
| Bundling raw peppers inside DB backups | One dump exposes both layers | Separate secret managers/KMS |
| Logging backup contents or password hash checksums | Multiplies sensitive copies | Minimal audit metadata |
| Retrying wildcard deletes after job timeouts | Accidental or duplicate deletions | Stable IDs and idempotent reconciliation |
| Acting on stale inventories | Misses new holds/copies | Revalidate right before deletion |
| Infinite retention "just in case" | Expands exposure and cost | Purposeful retention and reviews |
| Wiping all backups during an incident | Destroys evidence and DR | Security holds + controlled cleanup |
| Viewing old password hashes as harmless post-reset | Offline guessing still applies | Protect backups until end-of-life |
| Treating replicas as backups | Replicate production wipes/edits | Independent backups and recovery drills |
| Omitting deletion evidence | Cannot prove actions taken | Audit IDs, statuses, provider responses |

## 30. Case study exercise

A platform runs a credential database using Argon2id for new accounts and bcrypt/PBKDF2 for legacy accounts. Backups run daily with weekly full backups, daily incrementals, cross-region copies, and object versioning. Several backups carry immutable locks. Peppers live in a separate KMS.

Operations wants to delete a full backup past standard retention.

### Synthetic dataset

- **F-01:** full backup, past retention.
- **I-01:** incremental with 3 days retention left, depends on F-01.
- **I-02:** incremental past retention, depends on I-01.
- **F-02:** newer full backup, restore test incomplete.
- **F-03:** full backup past retention, active security incident hold.
- **F-04:** standalone full backup, zero holds, empty dependency set, confirmed restore coverage.
- **F-05:** full backup with unexpired Object Lock.

### Question 1. Can F-01 be deleted?

**Hint:** Not yet. I-01 still has retention and depends on F-01; I-02 sits in the chain too. Consolidate/materialize or wait for dependencies to expire.

### Question 2. Can F-02 be deleted because it is newer?

**Hint:** Do not rely on creation dates. Restore testing is incomplete, so restore coverage is unconfirmed.

### Question 3. F-03 passed retention; why can't it be deleted?

**Hint:** A security incident hold is active; only the designated authority may release it.

### Question 4. Can F-04 become eligible?

**Hint:** Yes, once inventory completeness, hold/dependency revalidation, object versions/copies, approvals, and provider semantics are satisfied.

### Question 5. Can F-05's Object Lock be bypassed?

**Hint:** No. Honor immutable retention and governance workflows.

### Question 6. Is deleting the current object version of F-04 sufficient?

**Hint:** Not necessarily. Inspect noncurrent versions, delete markers, cross-region replicas, archive copies, and restore staging copies.

### Question 7. Can you destroy a shared KMS KEK covering F-04 and active backups to crypto-erase F-04?

**Hint:** No. Destroying a shared KEK breaks decryption for other active backups. Use dedicated key scoping and dependency mapping.

### Question 8. If the DB backup leaked, does deleting the object stop offline guessing?

**Hint:** It cannot recall exfiltrated copies. Run incident assessment, execute password resets/session actions as warranted, and protect remaining controlled copies.

### Question 9. If restoring from F-04 predating recent password changes, should login open immediately?

**Hint:** No. Reconcile password secret versions, MFA factor versions, session revocations, and reset-token state before accepting traffic.

### Question 10. What should the deletion audit for F-04 contain?

**Hint:** Backup ID, policy version, eligibility decision, approval, copy/version counts, provider operation/status, and timestamp. Exclude password hashes, salts, peppers, and backup contents.

## 31. Self-check questions

**1. Why are backups containing password verifiers still sensitive?**  
Because verifiers alongside salts/parameters support offline password guessing.

**2. Does passing retention mean a backup can be deleted immediately?**  
No. Check holds, dependencies, restore coverage, and approvals first.

**3. Why not delete a full backup while incremental children still depend on it?**  
Because the recovery chain can become unrestorable.

**4. Does a delete marker mean every object version is gone?**  
No. Noncurrent versions may remain.

**5. Can immutable/WORM backups be deleted early under normal lifecycles?**  
Never bypass locks; follow platform semantics and governance rules.

**6. What conditions does crypto-erasure require?**  
Data must rely exclusively on the destroyed keys, every copy of those keys must be destroyed, and zero out-of-scope plaintext/copies may remain.

**7. Can you destroy a KEK shared across multiple backups to erase one backup?**  
No, if doing so breaks decryption for other active backups.

**8. Does a successful delete API call prove physical blocks were overwritten immediately?**  
No. It confirms state solely per the provider contract.

**9. Why must legal holds be revalidated right before deletion?**  
Holds can be added after a dry-run or while a job sits queued.

**10. Why should deletion manifests exclude password hashes?**  
Manifests only need IDs and metadata to orchestrate deletion, never credential material.

**11. Is a newer backup guaranteed to restore?**  
No. It might be corrupted, missing log chains, or undecryptable.

**12. Can restoring an old backup re-enable old passwords?**  
Yes, unless post-backup security state is reconciled.

**13. Does deleting an exfiltrated backup remove the attacker's copy?**  
No. Incident response and impact mitigation are still required.

**14. Should peppers be backed up inside credential databases?**  
No. Manage keys separately in KMS/HSM/secret managers under separate policies.

**15. What should deletion audits record?**  
Backup ID, policy/approvals, provider status, copy scope, and timestamps; never verifiers or secrets.

**16. Why shouldn't retention workers hold `SELECT` rights on password hashes?**  
They only need inventory/metadata and rights to delete approved backup objects; least privilege bounds blast radius.

## Core takeaways

**Deleting expired backups is a decision about retention, dependencies, recovery, and protecting credential material—not just running a delete command.** Backups hold Argon2id/bcrypt/scrypt/PBKDF2 password verifiers supporting offline guessing even after primary passwords change. Before deleting, verify **retention, legal/security holds, dependency chains, object versions, replicas, archives, and restore coverage**; delete exact copies, verify per provider semantics, and record audits free of hashes/peppers. **Crypto-erasure** works only when all dependent key copies are destroyed and zero out-of-scope plaintext/copies remain. On restore, reconcile password, MFA, reset-token, and session versions before opening authentication traffic. Keep backups sufficient for RPO/RTO without retaining indefinitely: **purposeful retention, verified deletion, and separated key management** curb both data loss and verifier exposure.

## References

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) — Argon2id, bcrypt, scrypt, PBKDF2, salts, peppers, and work factors.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html) — protecting stored data, key management, and encryption choices.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html) — secret lifecycles, rotation, permissions, and key storage.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — keeping passwords, tokens, and sensitive data out of logs.
- [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) — media sanitization concepts and methods; apply per device type and control boundary.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final) — managing lifecycles and protecting cryptographic keys.
- [NIST SP 800-34 Rev. 1 — Contingency Planning Guide](https://csrc.nist.gov/pubs/sp/800/34/r1/final) — contingency planning, backups, and recovery.
- [CISA — StopRansomware Guide](https://www.cisa.gov/stopransomware/ransomware-guide) — protecting backups, resilience, and ransomware defense.
- [AWS S3 — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html) — object version deletion semantics in versioned buckets.
- [AWS S3 — Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) — object retention modes and legal holds.
- [Google Cloud Storage — Object Versioning](https://cloud.google.com/storage/docs/object-versioning) — managing noncurrent object versions.
- [Azure Blob Storage — Immutable storage](https://learn.microsoft.com/azure/storage/blobs/immutable-storage-overview) — immutable storage and retention policies.
- [RFC 9106 — Argon2 Memory-Hard Function](https://www.rfc-editor.org/rfc/rfc9106) — Argon2id password KDF and parameters.
- [RFC 7914 — scrypt Password-Based Key Derivation Function](https://www.rfc-editor.org/rfc/rfc7914) — scrypt and N/r/p parameters.
- [RFC 8018 — PKCS #5 Password-Based Cryptography](https://www.rfc-editor.org/rfc/rfc8018) — PBKDF2-HMAC and metadata.
