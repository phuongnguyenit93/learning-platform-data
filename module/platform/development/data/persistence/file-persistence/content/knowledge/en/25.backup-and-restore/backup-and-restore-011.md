# Managing Backup Retention and Access Permissions

A backup is part of a persistent storage system, not merely a file copied into another folder. Backups may contain entire business datasets, personal data, identity keys, or data already deleted from the primary system. Retaining backups too long can violate retention policies and widen data exposure. Deleting them too early, missing a generation, or accidentally deleting the base of an incremental chain degrades recoverability. Granting overly broad permissions lets an attacker read, alter, or delete all copies at once.

Therefore, backup management must combine two axes:

- **Retention:** which copies must be retained, until when, when they become eligible for expiration, and how they are deleted.
- **Access control:** which human or service principal is allowed to create, list, read, verify, restore, hold, and delete copies.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, these decisions must be implemented consistently with `Path`, `Files`, directory layout, manifests, checksums, atomic publication, and recovery procedures. A backup is valuable only when it is retained for the right duration, protected from unauthorized access, and readable/restorable when needed.

## 1. Objectives and threat model

Backups typically hold large, historical datasets and may preserve information no longer present in the live system. Treat backups, manifests, catalogs, snapshots, and staging files as sensitive assets.

Key risks:

- **Data exposure:** application users, operational accounts, or other processes read backup files outside their authorized scope.
- **Data tampering:** attackers alter backup content, manifests, checksums, or expiration timestamps.
- **Premature deletion:** retention job bugs or overly broad delete permissions wipe out needed recovery points.
- **Over-retention:** expired backups linger in directories, replicas, offline media, or catalogs.
- **Out-of-order deletion:** deleting a full backup while incremental backups still depend on it.
- **Ransomware:** the same account holds permissions to write live data and delete backups.
- **Restore abuse:** restoring a backup into a live store without verifying origin, integrity, approvals, or target destination.
- **Key loss:** backup bytes remain intact, yet encryption keys were deleted or access was lost.
- **Metadata drift:** clock, timezone, or manifest errors cause incorrect retention calculations.
- **Temporary-copy leaks:** decrypted files, downloads, and staging copies are not cleaned up or protected like primary backups.

The objective is not merely holding enough copies. A sound design guarantees:

1. Every backup has an explicit identity, creation timestamp, data scope, integrity state, and retention policy.
2. Retention is calculated against reliable time, accounting for dependencies, legal holds, and recovery requirements.
3. Only authorized identities perform each specific action.
4. An account permitted to create backups does not implicitly have permission to delete backups.
5. Data, manifests, and audit logs cannot all be modified simultaneously by a regular identity.
6. Expiration does not mean immediate deletion while a copy remains a dependency or under hold.
7. All hold, lock, restore, and delete decisions are auditable and crash-recoverable.

## 2. Distinguishing retention, lifecycle, and access control

These three concepts are often conflated, yet they solve distinct problems.

| Concept | Question to answer | Example |
|---|---|---|
| Retention policy | How long must data be retained? | Retain daily backups for 35 days |
| Lifecycle | What stage is the backup in and how does it transition? | Creating → verifying → active → expired → pending deletion → deleted |
| Access control | Who is allowed to do what with a backup? | Backup writer can create; restore operator can read and restore; retention service can delete |

Retention is not access permission. A backup within its retention period may still be forbidden for reading by unauthorized users. Conversely, someone permitted to read a backup must not be able to arbitrarily extend or delete it.

Lifecycle is also more than renaming files. State must be persisted in a durable manifest/catalog and updated through a recoverable protocol. If a process crashes between marking expiration and deleting files, subsequent runs must recognize the in-progress operation and resume safely.

### Timestamps to distinguish

- `createdAt`: when the backup was created and finalized.
- `verifiedAt`: when the most recent integrity check succeeded.
- `expiresAt`: when the backup becomes eligible for expiration evaluation.
- `holdUntil` or legal hold: date/reason temporarily blocking deletion.
- `deletedAt`: when the system confirmed deletion of the logical object and managed components.
- `lastRestoredAt`: when the backup was last used for restore.

Do not use `lastAccessedAt` to automatically extend retention unless explicitly specified by policy. Listing or reading a backup should never silently prolong its retention period. If "sliding retention" is needed, name and specify it explicitly, as it can keep data alive indefinitely.

## 3. Designing retention policies

Retention policies must stem from business, legal, security, and recovery requirements—never from cron-job convenience or currently available disk space.

### 3.1. Defining scope and recovery objectives

For each data class or tenant group, specify:

- What data is backed up: entire store, namespace, tenant, object, or metadata.
- Backup cadence: continuous, hourly, daily, weekly.
- Recovery Point Objective (RPO): maximum acceptable data loss.
- Recovery Time Objective (RTO): target time to complete restore.
- Minimum copy count and minimum retention duration.
- Storage locations: same host, separate volume, different host, different region, or offline.
- Data classification level and encryption requirements.
- Rules for legal holds, incident investigations, or data-erasure requests.
- Policy owner and exception approvers.

RPO/RTO shape backup cadence and full/incremental layout; retention shapes how far back you can return to a recovery point. Never confuse "retained for 30 days" with "restorable to any point within 30 days": weekly backups alone do not provide daily recovery points.

### 3.2. Tiered policy example

The table below illustrates policy modeling only. Actual durations must be approved by the organization per data type and applicable regulations.

| Backup tier | Schedule | Illustrative retention | Purpose |
|---|---|---:|---|
| Hourly incremental | Hourly | 48 hours | Recover recent changes |
| Daily backup | Daily | 35 days | Routine operational recovery |
| Weekly full | Weekly | 12 weeks | Weekly point-in-time recovery |
| Monthly archive | Monthly | 12 months | Audits and long-term recovery |
| Incident snapshot | On incident | Per incident/legal hold | Investigation and evidence |

A GFS (Grandfather-Father-Son) model can be used: keeping a set of hourly/daily copies, weekly copies, and monthly copies. What matters is that each tier has an explicit policy and owner rather than relying solely on folder names like `daily`, `weekly`, or `monthly`.

### 3.3. Retention must account for dependencies

Incremental backups typically store only changes since another backup. If incremental `I3` needs full backup `F1` and incrementals `I1`, `I2`, you cannot delete `F1` merely because its individual age passed its retention window.

Two design approaches exist:

1. **Self-contained backup sets:** each generation contains enough data to restore independently. Retention and deletion are simpler, at higher storage cost.
2. **Dependency-linked backup chains:** manifests explicitly record the base generation and parents. Retention must compute the entire dependency closure before deleting.

Example:

~~~text
F1 (full)
 |
 +--> I1
       |
       +--> I2
             |
             +--> I3

F2 (full) ---> I4 ---> I5
~~~

To retain `I3`, every ancestor required to reconstruct its state must be retained. When a generation expires, delete it only when no valid generation still depends on it, or after creating and verifying an independent replacement backup set.

Never infer dependencies from filenames or timestamp order. Record parent IDs, generation ID, backup set ID, and format version in the manifest.

### 3.4. Retention can vary by data type

A single file store may hold multiple data categories with distinct rules. For example:

- Business objects: retained per contract or data policy.
- Audit logs: separate retention, potentially longer than primary objects.
- Rebuildable caches/indexes: shorter retention.
- Key metadata: must exist at least as long as backups requiring those keys are retained.
- Backup staging: short-lived and cleaned up after operation completion.
- Incident snapshots: never deleted until an authorized person releases the hold.

Never lump everything into a single `retentionDays` variable. Determine policy by `backupType`, data classification, tenant, and jurisdiction if required by the business.

## 4. Calculating retention deadlines accurately

### 4.1. Use `Instant` and `Clock`, not arbitrary date-time strings

In Java, use `Instant` for absolute timestamps and `Clock` for testing time-dependent logic. Avoid `LocalDateTime` for `expiresAt`, as it lacks a timezone/offset and becomes ambiguous during daylight saving transitions.

Example:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static Instant calculateExpiry(
        Instant completedAt,
        Duration retention,
        Clock clock) {

    if (completedAt == null
            || retention == null
            || retention.isNegative()
            || retention.isZero()) {
        throw new IllegalArgumentException("Invalid retention");
    }

    Instant now = clock.instant();
    if (completedAt.isAfter(now)) {
        throw new IllegalArgumentException(
            "Completion timestamp is in the future"
        );
    }

    return completedAt.plus(retention);
}
~~~

In real applications, `createdAt` should be recorded when the backup generation completes and is verified, not when the job starts. If a backup takes many hours to create, using start time can leave a newly completed copy close to expiration.

If policy specifies retention in calendar days, define the organization's official timezone and day-rollover rules. If policy specifies exact elapsed intervals, use `Duration` and `Instant`. Never mix "30 days" with "end of month" without clear rules.

### 4.2. Minimum copy counts and recovery points

Age-based retention should be paired with minimum copy counts. For example, a policy might require keeping at least 7 daily backups and a minimum of 35 days. When backup schedules are interrupted, the count floor retains older copies longer.

Never delete the newest or sole verified copy simply because another file has a newer timestamp. Evaluate across valid, verified, restorable backups scoped to the exact tenant/store.

### 4.3. Legal holds and exceptions

Legal holds, incident holds, or preservation requests must be modeled as standalone records containing:

- Unique hold ID.
- Target object or backup scope held.
- Person/role who placed the hold.
- Reason and ticket/case reference.
- `createdAt` and approver.
- `releasedAt`, releaser, and release reason.
- Tamper-evident signature or audit event if required by the system.

An active hold always overrides normal expiration rules. Never let a retention job auto-release a hold just because the backup is old. Releasing holds requires a separate permission and must be audited.

### 4.4. Retention decision rules

A backup is eligible for deletion only when all conditions hold:

1. Past `expiresAt` under the applicable policy.
2. No active legal hold or incident hold exists.
3. Not the sole copy satisfying `minCopies`/`minRecoveryPoints`.
4. Not an ancestor of any retained backup chain.
5. Replacement exists if policy requires full/incremental consolidation.
6. Not currently being restored, verified, or exported.
7. Manifest, catalog, and deletion state are consistent.
8. Delete operation has been claimed by an authorized retention service.

If any condition is uncertain, retain the copy and raise an alert for authorized review. A retention engine should fail closed: missing metadata or catalog read errors are never grounds for deletion.

## 5. Backup metadata model and lifecycle

Each generation needs a manifest with a schema version and stable identity. Never use filenames as the sole source of truth.

Manifest example:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

enum BackupType {
    FULL,
    INCREMENTAL,
    SNAPSHOT,
    ARCHIVE
}

enum BackupState {
    CREATING,
    VERIFYING,
    ACTIVE,
    EXPIRED,
    DELETE_PENDING,
    DELETED,
    QUARANTINED
}

record BackupManifest(
    int schemaVersion,
    String generationId,
    String backupSetId,
    String storeId,
    String tenantId,
    BackupType backupType,
    List<String> parentGenerationIds,
    Instant createdAt,
    Instant expiresAt,
    String retentionPolicyId,
    int retentionPolicyVersion,
    BackupState state,
    String contentDigest,
    String encryptionKeyId,
    String encryptionAlgorithm,
    Set<String> holdIds
) {
    BackupManifest {
        if (schemaVersion <= 0
                || generationId == null || generationId.isBlank()
                || backupSetId == null || backupSetId.isBlank()
                || storeId == null || storeId.isBlank()
                || tenantId == null || tenantId.isBlank()
                || backupType == null
                || createdAt == null
                || expiresAt == null
                || !expiresAt.isAfter(createdAt)
                || retentionPolicyId == null
                || retentionPolicyId.isBlank()
                || retentionPolicyVersion <= 0
                || state == null
                || contentDigest == null || contentDigest.isBlank()
                || parentGenerationIds == null
                || holdIds == null
                || (encryptionKeyId != null && encryptionKeyId.isBlank())
                || (encryptionAlgorithm != null && encryptionAlgorithm.isBlank())
                || ((encryptionKeyId == null) != (encryptionAlgorithm == null))) {
            throw new IllegalArgumentException("Invalid backup manifest");
        }

        if (parentGenerationIds.stream().anyMatch(id -> id == null || id.isBlank())
                || holdIds.stream().anyMatch(id -> id == null || id.isBlank())
                || new java.util.HashSet<>(parentGenerationIds).size()
                    != parentGenerationIds.size()
                || parentGenerationIds.contains(generationId)) {
            throw new IllegalArgumentException(
                "Backup manifest contains invalid references"
            );
        }
        parentGenerationIds = List.copyOf(parentGenerationIds);
        holdIds = Set.copyOf(holdIds);

        if (backupType == BackupType.FULL
                && !parentGenerationIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Full backup must not have parents"
            );
        }
        if (backupType == BackupType.INCREMENTAL
                && parentGenerationIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Incremental backup must declare parents"
            );
        }
    }
}
~~~

This is an application-layer schema example; real parsers must still bound manifest size, parent count, hold ID count, and string lengths before instantiating objects. Never deserialize an untrusted file into a huge object graph just because the JSON/YAML looks valid.

Manifests should be stored with checksums or authenticating signatures. If an attacker can edit both the manifest and an adjacent checksum, plain checksums fail to protect metadata. Use a MAC/signature with a separate key or an integrity-protected catalog. Never store a secret key inside the very backup that the key decrypts.

### 5.1. Lifecycle state machine

~~~mermaid
stateDiagram-v2
    [*] --> CREATING
    CREATING --> VERIFYING: data write finished
    VERIFYING --> ACTIVE: checksum and manifest valid
    VERIFYING --> QUARANTINED: verification failed
    ACTIVE --> EXPIRED: past expiresAt
    EXPIRED --> ACTIVE: approved policy extension
    EXPIRED --> DELETE_PENDING: eligible for deletion
    DELETE_PENDING --> DELETED: deleted and confirmed
    DELETE_PENDING --> EXPIRED: new hold/dependency appeared before tombstone
    QUARANTINED --> ACTIVE: inspected and approved
~~~

Transitions must check the current state and valid preconditions. Never arbitrarily move `DELETED` back to `ACTIVE`; if data must be retained after deletion, create a new generation from a valid source. Never move `QUARANTINED` to `ACTIVE` solely because the manifest checksum passes; verify both content and origin.

### 5.2. Retention decisions are evaluations, not deletions

Separate evaluation logic from deletion logic to support dry-runs, testing, and approvals:

~~~java
import java.time.Instant;
import java.util.List;

record RetentionDecision(
    boolean eligibleForDeletion,
    Instant evaluatedAt,
    List<String> reasons
) {}

static RetentionDecision evaluateRetention(
        BackupManifest backup,
        Instant now,
        Instant eligibleAt,
        boolean activeHold,
        boolean requiredByRetainedBackup,
        boolean restoreInProgress,
        boolean minimumRecoveryPointsSatisfied) {

    if (now == null || eligibleAt == null) {
        throw new IllegalArgumentException("Missing retention evaluation timestamp");
    }

    var reasons = new java.util.ArrayList<String>();

    if (backup.state() != BackupState.ACTIVE
            && backup.state() != BackupState.EXPIRED) {
        reasons.add("State does not permit deletion evaluation");
    }
    if (now.isBefore(eligibleAt)) {
        reasons.add("Before expiresAt and deletion grace period");
    }
    if (activeHold) {
        reasons.add("Active legal/incident hold present");
    }
    if (requiredByRetainedBackup) {
        reasons.add("Required dependency of a retained backup");
    }
    if (restoreInProgress) {
        reasons.add("Currently in use for restore");
    }
    if (!minimumRecoveryPointsSatisfied) {
        reasons.add("Minimum recovery point count not satisfied");
    }

    boolean eligible = reasons.isEmpty();
    return new RetentionDecision(
        eligible,
        now,
        List.copyOf(reasons)
    );
}
~~~

In this example, an expired backup still in `ACTIVE` state can be evaluated. The function neither edits the manifest nor deletes files. The caller must read a trusted catalog, verify the latest state, and record the decision/audit event. When a decision is stored long before execution, re-evaluate it since holds, dependencies, or restores may arise in the interim.

## 6. Backup directory organization and trust boundaries

A layout can separate by store, tenant, and generation:

~~~text
backup-root/
  tenant-<opaque-id>/
    store-<opaque-id>/
      generations/
        <generation-id>/
          manifest.json
          data/
          checksums/
      catalog/
        current-index
      staging/
        <operation-id>/
      quarantine/
      audit/
~~~

Principles:

- Directory IDs should be application-generated opaque IDs, never raw user-supplied tenant names.
- Manifest records `backupSetId`, `generationId`, parent IDs, policy version, and digests.
- Staging must never be exposed via backup read APIs.
- Quarantine is separated from valid generations and readable only by authorized roles.
- Audit logs live where backup writers and retention workers cannot arbitrarily modify them.
- Catalogs can be rebuilt from verified manifests, yet filenames must never be trusted for identity.
- Never place backups, staging, and live data under the same broad write permissions if filesystem identities can be separated.

Never assume placing files in a subdirectory creates a security boundary. Access is governed by owner, group, ACLs, process identity, mount options, and parent directory permissions.

### 6.1. Staging and publication

Backups must be built in isolated staging and promoted to active generations only after verification:

~~~text
source snapshot
      |
      v
private staging generation
      |
      +--> write data + manifest
      |
      +--> compute digest / verify
      |
      +--> force data and metadata
      |
      v
publish immutable generation
      |
      +--> update catalog
      |
      v
ACTIVE
~~~

Use unique, non-reused generation names. Where possible, place staging and destination on the same filesystem so atomic moves work; otherwise design a copy-and-verify protocol. After publication, never mutate generation contents in place; retention or hold updates should be separate, audited metadata/catalog events.

## 7. Designing access control around least privilege

Never use a single `backup-admin` account for everything. Divide permissions by duty, apply least privilege, and segregate dangerous operations.

### 7.1. Role matrix

| Identity/role | Allowed | Not allowed by default |
|---|---|---|
| Backup writer | Read source snapshot; create staging; write new generation | Delete active generations; read another tenant's backups |
| Backup verifier | Read generation; verify digests/manifest; write verification result | Modify backup content; delete backups |
| Restore operator | Select verified backup; read/decrypt; write restore staging | Modify retention; delete backups; read out-of-scope tenants |
| Retention service | Read policies/catalog; mark expired; delete eligible backups | Decrypt contents; self-release legal holds |
| Key service / KMS identity | Encrypt/decrypt per key policy | List or download entire backups unnecessarily |
| Audit reviewer | Read audit events and reports | Modify logs, backups, or policies |
| Storage administrator | Manage volumes, ACLs, quotas, replicas | Decrypt backup contents by default |
| Break-glass operator | Time-boxed, approved emergency permissions | Unbounded permanent privileges |

Roles only group permissions. At enforcement time, still verify scope: tenant, store, backup generation, action type, and current state. A restore operator for tenant A must never use the same role to read tenant B.

### 7.2. Separating create, read, delete, and key management permissions

These four actions carry different risk profiles:

- **Create:** allows writing new copies without deleting existing ones.
- **Read:** allows retrieving backup contents; tightly controlled because backups hold historical data.
- **Delete:** can destroy recoverability; belongs to a separate identity and requires policy evaluation.
- **Decrypt:** turns ciphertext into sensitive plaintext; separated from listing or storage administration.

If the backup writer can write but cannot delete, ransomware compromising the writer cannot easily wipe published generations. If the retention worker can delete without decrypting, credential compromise has a smaller blast radius. KMS key policies must likewise separate key usage from key administration/deletion.

### 7.3. Dual approval and break-glass

Consider separate approvals for:

- Bulk deletions or deleting generations prior to expiration.
- Releasing a legal hold.
- Shortening retention or changing policies across multiple tenants.
- Exporting backups outside the managed environment.
- Restoring into production or overwriting live data.
- Deleting encryption keys or altering key policies.
- Granting break-glass privileges.

Enforce separation of duties: the requester cannot be the final approver. Break-glass access requires justification, a ticket/incident ID, MFA, short duration, tight scope, and audit events that the emergency account itself cannot erase. Once expired, access must auto-revoke.

## 8. Enforcing filesystem permissions in Java

Filesystem ACLs/permissions are an important defense layer, but do not replace application-level authorization. If all requests execute under one service account, the OS sees a single identity; the application must still authenticate callers and check tenant/action scope before opening files.

### 8.1. Creating private directories with POSIX permissions

On POSIX-supporting filesystems, create directories accessible only to the owner:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateDirectory(Path parent, String name)
        throws IOException {

    Path directory = parent.resolve(name);

    return Files.createDirectory(
        directory,
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------")
        )
    );
}
~~~

This example assumes a new directory with an application-generated name inside a protected parent. Never create a directory with broad permissions and tighten them later, as another process could access it in the window between the two steps. If the provider does not support POSIX attributes, do not assume the call above will work; use ACLs or OS-level permission configuration.

For new files, apply owner-only permissions at creation time where supported by the provider. Example:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateFile(Path directory, String fileName)
        throws IOException {

    Path target = directory.resolve(fileName);

    return Files.createFile(
        target,
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        )
    );
}
~~~

Filenames must be server-generated IDs, never taken directly from user input. Use `CREATE_NEW` or `createFile` to avoid overwriting existing objects.

### 8.2. Reading and verifying POSIX permissions

Permissions can be inspected via `PosixFileAttributeView`, though pre-checks do not replace safe file opening:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.BasicFileAttributes;

static void requireOwnerOnly(Path path) throws IOException {
    var view = Files.getFileAttributeView(
        path,
        PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (view == null) {
        throw new IOException("Filesystem does not support POSIX attributes");
    }

    var attrs = view.readAttributes();
    var permissions = attrs.permissions();
    BasicFileAttributes basic = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
    var expected = basic.isDirectory()
        ? PosixFilePermissions.fromString("rwx------")
        : PosixFilePermissions.fromString("rw-------");

    if (!basic.isDirectory() && !basic.isRegularFile()) {
        throw new IOException("Backup path is not a regular file or directory");
    }
    if (!permissions.equals(expected)) {
        throw new IOException("Backup path has overly broad permissions");
    }
}
~~~

This function illustrates checking; production code must distinguish files from directories to apply the right permission set, verify owner/group, and check permissions on all parent directories. Checking permissions and then opening a path can still suffer TOCTOU races if an attacker can replace the path. Keep the backup root and parent directories owned by a trusted service account, preventing untrusted users from writing there.

### 8.3. ACLs on Windows or ACL-supporting filesystems

Java NIO provides `AclFileAttributeView` to read and set ACLs on supporting providers. Policies can restrict read/write backup access exclusively to the service identity without inheriting unwanted permissions from parent directories.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;

static void requireAclSupport(Path path) throws IOException {
    AclFileAttributeView view = Files.getFileAttributeView(
        path,
        AclFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (view == null) {
        throw new IOException("Filesystem does not support ACL view");
    }

    // Read ACL and compare against deployment's principal/permission allowlist.
    var acl = view.getAcl();
    if (acl.isEmpty()) {
        throw new IOException("ACL is empty or unconfigured");
    }
}
~~~

This snippet does not construct a full ACL because principals, file/directory flags, and inheritance depend on deployment. Before enabling production, configure ACLs on the backup root, inspect inherited rights, and test under actual service identities. Never apply a sample ACL granting broad write access to `Everyone` or `Authenticated Users`.

### 8.4. Parent directory permissions matter as much as file permissions

A file with owner-only permissions can still be deleted or replaced if an attacker has write permission on its parent directory. Protect the whole hierarchy:

- Backup root: only storage service/admin can modify ACLs.
- Published generation directories: writers lack permission to alter contents.
- Staging: accessible only to the operation owner/service.
- Catalog: retention service updates per protocol; backup writer cannot arbitrarily edit it.
- Audit: append-only or shipped to an isolated logging system.
- Quarantine: readable and manageable only by verifier/security roles.

Never use `Files.isReadable`, `Files.isWritable`, or `Files.isExecutable` as final authorization gates. These reflect current process access at check time and can change between check and use. Perform authorization in the application, then open controlled paths/handles and handle access-denied errors.

## 9. Backup encryption and key lifecycle management

Filesystem permissions prevent unauthorized local opens, yet are insufficient if volumes are detached, snapshots are cloned, or storage accounts are compromised. Sensitive backups should be encrypted at rest and in transit.

### 9.1. Envelope encryption

A common model:

1. Generate a random data encryption key (DEK) per backup generation or backup set.
2. Encrypt payloads with the DEK using an approved AEAD cipher.
3. Wrap the DEK using a key encryption key (KEK) inside KMS/HSM.
4. Store ciphertext, nonce, authentication tag, key ID, wrapped DEK, and format version in the manifest/envelope.
5. During restore, an authorized identity asks KMS to unwrap the DEK and decrypts data inside staging.

Never store plaintext DEKs or KEKs in the backup directory. Never log passwords, key bytes, or KMS tokens. Encryption does not replace authorization: holding ciphertext must not grant permission to invoke KMS decrypt.

### 9.2. Separating key usage from key administration

KMS policies should restrict:

- Which identities may encrypt or wrap DEKs.
- Which identities may decrypt or unwrap DEKs.
- Which keys apply to which tenant/store/generation.
- Mandatory context/AAD, such as `backupSetId`, `tenantId`, and format version.
- Who may rotate, disable, schedule deletion, or destroy keys.
- MFA/approval conditions for sensitive operations.

Never grant broad decrypt permissions to a retention worker that only deletes files. Never let a backup writer schedule key deletion. Separate key administrators from restore operators; a valid restore may require both application authorization and KMS authorization.

### 9.3. Key retention must cover backup retention

An unexpired backup whose key was deleted is unrecoverable. Calculate key retention across every generation and dependency using that key.

- Retain keys at least until every backup encrypted under them has expired, carries no holds, and has no active dependencies.
- If a key is shared across multiple generations, never delete it just because one generation expired.
- On key rotation, record older key IDs/versions in manifests and preserve unwrap capability per policy.
- Test restoring with rotated keys, disabled keys, and during KMS outages.
- Maintain KMS/HSM recovery procedures, emergency access, and key metadata backups per provider design.

If crypto-erasure is required, scope keys per generation or independently deletable dataset. Destroying a shared key can wipe out all associated backups.

### 9.4. Authenticating content and manifests

AEAD protects ciphertext and AAD integrity. Additionally, the manifest should bind:

- Generation ID, backup set ID, and tenant/store ID.
- Schema version, cipher suite, and KDF/key ID.
- Parent generation IDs.
- Per-file or per-chunk digests and total digest.
- `createdAt`, `expiresAt`, and retention policy version.

Unkeyed digests detect accidental corruption, not an attacker altering both data and digests. Under a threat model where an attacker can write to the catalog, use MACs/signatures or metadata protected by an independent system.

## 10. Immutable, offline, and isolated copies

A backup residing on the same host or credential domain as live data can be wiped out simultaneously during ransomware attacks, administrative errors, or infrastructure outages.

### 10.1. The 3-2-1 model and failure domains

A guiding principle is maintaining multiple copies, across more than one media type, with at least one copy in a different failure domain. Verify independence:

- Do hosts and volumes share power or controllers?
- Does the backup replica use the same admin account?
- Can live application credentials delete the replica?
- Are snapshots deleted when the source volume is deleted?
- Does another region share the same disaster domain?
- Are offline copies periodically tested for readability and restore?

Copy counts mean little if every copy shares the same credential or failure mode.

### 10.2. Immutable/WORM retention

Immutable storage or WORM (Write Once, Read Many) prevents published generations from being modified or deleted before lock expiration. Depending on the system, locks may offer governance or compliance modes; override capabilities and bypass permissions must be evaluated carefully.

When using object locks or immutable filesystems:

- Apply retention locks immediately when generations are published, without waiting for backups to age.
- Never allow backup writers to bypass locks.
- Separate permissions to set locks, extend locks, and delete after lock expiration.
- Never shorten retention locks without valid approval.
- Record lock mode, `lockedUntil`, and policy version.
- Verify whether replicas or exports also preserve immutability if required.
- Test restoring from immutable copies and verify behavior when writer credentials are compromised.

Immutability does not replace backup verification. A corrupted file locked immutably remains corrupted; verify before publishing/locking.

### 10.3. Offline and air-gapped copies

Offline copies reduce simultaneous ransomware deletion risks, yet introduce catalog, media handling, key availability, and inventory challenges. Record media IDs, physical locations, creation dates, checksums, retention, and custodians in a separate catalog. Control check-out/check-in, sealing, transport, and destruction procedures.

Never consider "written to tape" complete until verified and readable. Sample-read or test-restore on a schedule.

## 11. Safe and recoverable backup deletion

Expiration is a policy state; deletion is a destructive operation. Separate the two steps so a cron job never deletes immediately upon seeing an old timestamp.

### 11.1. Distinguishing logical deletion from physical erasure

- **Logical deletion:** the generation is marked deleted/tombstoned and no longer appears in restorable backup listings.
- **Physical erasure:** data is removed from storage, replicas, caches, media, and system-managed copies per platform capabilities.
- **Crypto-erasure:** destroying keys required to decrypt, when key scoping permits independent erasure and policy allows it.

`Files.deleteIfExists` removes only the directory entry per filesystem semantics. It does not guarantee blocks are overwritten or all snapshots/replicas are gone. On SSDs, copy-on-write filesystems, snapshotted volumes, and versioned object storage, "deleting a file" does not mean physical bytes vanished.

Document explicitly the deletion guarantee provided by the system. When physical erasure is required, rely on provider secure-erase/crypto-erase features and procedures; never claim Java `Files.delete` wiped every copy.

### 11.2. Two-phase deletion workflow

~~~text
ACTIVE
  |
  v
EXPIRED
  |
  +--> evaluate retention, hold, dependency, restore usage
  |
  v
DELETE_PENDING + operationId + lease
  |
  +--> re-check hold/dependency and authorization
  |
  +--> tombstone catalog / block new restore
  |
  +--> delete data and replicas according to policy
  |
  +--> verify absence / record provider result
  |
  v
DELETED + audit event
~~~

Before deleting:

1. Run the retention evaluator and record eligibility reasons.
2. Claim the generation with a lease or compare-and-set so only one worker processes it.
3. Re-check holds, dependencies, restore/export leases, and minimum recovery points.
4. Check approvals and executing identity.
5. Mark `DELETE_PENDING` and block new restores from starting.
6. Delete data in a safe order; retain manifests/tombstones/audits per policy.
7. Verify status across storage and replicas.
8. Record `deletedAt`, outcome, remaining errors, and an audit event.
9. Reconcile if the process crashes between steps.

If a new hold or restore lease appears before the tombstone commits, abort deletion and return to the appropriate state. Once the tombstone is committed, restore APIs must reject that generation; emergency hold workflows require separate approval and recovery state rather than automatically reversing an in-progress deletion.

### 11.3. Idempotent deletion and partial failure handling

The retention worker must be safe to re-run. If a file is already gone, `deleteIfExists` makes retries idempotent; however, never treat a missing local file as proof that all replicas were deleted.

Record the operation ID and each completed step in the catalog/audit. When one replica fails:

- Mark deletion incomplete.
- Preserve retry state and backoff.
- Never report `DELETED` while in-scope copies remain.
- Alert the storage owner if SLA thresholds pass.
- Never delete keys while ciphertext still exists anywhere requiring retention or verification.
- Once the provider confirms deletion, record receipts/references and timestamps.

### 11.4. Deleting directory trees without following symbolic links

When a generation is stored as a directory tree, never follow symbolic links during deletion. `Files.walkFileTree` does not follow symbolic links by default unless `FOLLOW_LINKS` is enabled. Example:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

static void deleteGenerationTree(
        Path trustedBackupRoot,
        Path generationDirectory,
        int maxDepth) throws IOException {

    Path root = trustedBackupRoot.toRealPath();
    Path target = generationDirectory.toAbsolutePath().normalize();

    if (!target.startsWith(root) || target.equals(root)) {
        throw new IOException("Generation path escapes backup root");
    }

    Files.walkFileTree(
        target,
        EnumSet.noneOf(java.nio.file.FileVisitOption.class),
        maxDepth,
        new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attrs) throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path directory,
                    IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(directory);
                return FileVisitResult.CONTINUE;
            }
        }
    );
}
~~~

This is a basic example. Before invoking, the generation must be in `DELETE_PENDING` state with no active writer/reader leases. The root must be service-managed so no attacker can write into parent directories. If the target is a symbolic link, never follow it; policy should reject or delete the link object separately. `maxDepth` does not replace entry-count limits; for massive generations, batch deletion with checkpoints/operation IDs to bound execution time and enable retries.

## 12. Auditing, monitoring, and compliance evidence

Sensitive backup operations must leave audit events. Auditing serves not only investigations; it proves retention policies were enforced, who read/restored data, who placed holds, and who deleted copies.

### 12.1. Events to log

| Event | Minimum fields |
|---|---|
| Backup created | generation ID, tenant/store scope, backup type, actor, `createdAt` |
| Backup verified | digest result, verifier identity, `verifiedAt` |
| Retention evaluated | policy ID/version, `expiresAt`, decision, reason codes |
| Hold applied/released | hold ID, scope, actor, approver, reason, timestamp |
| Backup read/exported | generation ID, requester, scope, purpose/ticket, result |
| Restore started/completed | source generation, target scope, approver, result |
| Delete claimed/completed | operation ID, actor, decision, replicas, result |
| Key operation | key ID/version, operation type, principal, result |
| Access denied | principal, action, resource scope, denial reason |

Record UTC/`Instant` timestamps, correlation IDs, and operation IDs to link steps across a workflow. Never log backup contents, plaintext, passwords, DEKs, KEKs, or tokens. If object names could contain personal data, log opaque IDs instead of raw names.

### 12.2. Protecting audit logs

Audit logs must not share write permissions with backup writers or retention workers. Ship events to a centralized logging system or append-only store; restrict edit/delete rights and maintain separate audit retention.

Hash chaining or signatures can detect tampering/deletion of events, provided checkpoints/keys are stored outside the reach of audited actors. A hash chain does not prevent an actor with write access from deleting the entire log file unless an independent copy exists.

Never log only after an entire operation succeeds. Log start, decision, and outcome events; if a process crashes, an incomplete event flags the need for reconciliation. For critical audits, use a durable outbox/journal so sensitive operations never succeed unlogged.

### 12.3. Metrics and alerts

Track at minimum:

- Counts of active, expired, delete-pending, and quarantined backups.
- Storage usage by tenant, store, backup type, and storage tier.
- Unverified backups and verification failure counts.
- Access-denied, export, and restore counts.
- Active legal holds and holds due for review.
- Pending deletions, failed deletions, and unconfirmed replicas.
- Generations lacking available keys.
- Time elapsed from `expiresAt` to completed deletion.
- Restore test pass rate and age of the last restore test.

Alert when backups are deleted off-schedule, retention policies change unexpectedly, ACLs widen, keys approach disablement, audit logging fails, or valid copy counts drop below thresholds.

## 13. Protecting the restore workflow

Restoring brings historical data back into an active environment. A backup with valid checksums can still contain stale data, malicious payloads, or manifests with inappropriate scope. Restore requires authorization independent of file read permission.

### 13.1. Controlled restore workflow

1. Authenticate requester and verify permissions for tenant/store/target.
2. Require approval for production, cross-tenant, or data-overwriting restores.
3. Select an `ACTIVE`, verified generation that is neither quarantined nor deleted.
4. Read the manifest and verify signature/MAC, schema version, digests, and dependency chain.
5. Confirm the generation is not in `DELETE_PENDING`/`DELETED` and has no active deletion; enforce any hold/incident restrictions if policy limits restores or exports.
6. Request KMS decryption with matching identity and context.
7. Decrypt into private staging; verify authentication tags before publishing.
8. Validate paths, file counts, byte counts, schemas, and checksums within restore budgets.
9. Run business validation or compatibility migrations in staging.
10. Publish via generation/atomic pointer protocol—never overwrite live files piecemeal.
11. Record audit events, release leases, and clean up staging.

Restore should not automatically "restore" old ACLs from backups if those permissions could grant unintended access in the new environment. Restore data and required metadata, then reapply ACLs per the destination's current policy.

### 13.2. Never restore directly from user-supplied paths

Callers should supply only a backup ID or generation ID. The application resolves the ID via a trusted catalog, validates tenant/store scope, and then locates paths under the backup root.

Never concatenate paths from requests, and never permit path traversal, absolute paths, or symlinks. Use server-generated generation names. If the catalog cannot locate the object or the manifest mismatches the path ID, reject the restore and quarantine the object when appropriate.

### 13.3. Restore staging is a sensitive area

Plaintext decrypted inside staging can be just as sensitive as live data. Enforce:

- Owner-only permissions or dedicated ACLs upon creation.
- Never allow users to download staging via static file servers.
- Dedicated quotas and cleanup.
- Auditing of who reads staging.
- Never share staging across tenants.
- Delete staging on restore failure or after publication.
- Prevent cleanup jobs from deleting staging with an active restore lease.

For long-running restores, hold leases with expiration and heartbeats; retention/deletion jobs must check leases before deleting source generations. If a process crashes, the lease expires and recovery cleans staging or resumes the restore.

## 14. Safely updating retention policies

Retention policies are control data capable of either losing or retaining data. Never allow arbitrary operators to hand-edit configuration files or manifests to change retention durations.

A policy should have:

- Stable policy ID and monotonically increasing version.
- Target scope: tenant, store, backup type, data classification.
- Explicit retention duration or calendar schedule.
- `minCopies`/`minRecoveryPoints`.
- Dependency rules for full/incremental chains.
- Legal/incident hold precedence.
- Deletion grace period and approval requirements.
- Owner, approver, `createdAt`, `effectiveAt`, and reason.
- Immutable version history or audit trail.

When policies change, define clearly whether they apply only to new backups or also to existing ones. Never arbitrarily shorten `expiresAt` on existing generations. If a new policy must shorten retention, run impact analysis, report affected backups, check holds/dependencies, and require approval.

### Dry-run before enforcement

The retention job should offer a dry-run mode producing a report:

- Number of generations evaluated.
- Number expired.
- Number eligible for deletion.
- Number retained due to legal holds.
- Number retained as dependencies.
- Number actively used by restores/exports.
- Reclaimable storage capacity.
- Metadata or integrity errors.
- Policy version used for evaluation.

Dry-runs never modify manifests, place tombstones, or delete files. Approvers can review the report before enabling deletion.

### Grace period and execution schedule

A grace period after `expiresAt` can precede physical deletion to catch schedule bugs, late holds, or unfinished newer backups. Grace periods do not replace legal holds and should not serve as official retention periods if regulations dictate otherwise.

Retention jobs must run bounded by batch size, concurrency, maximum runtime, and retry limits. If the catalog errors or the audit sink is unavailable, halt destructive actions rather than deleting unlogged.

## 15. Implementing a retention job in a Java application

The retention job should be an isolated service, not ad-hoc code running inside the backup writer. It reads approved policies, pages candidates from the catalog, evaluates, claims leases, and executes deletions per the state machine.

### 15.1. Immutable policy model

~~~java
import java.time.Duration;
import java.time.Instant;

record BackupRetentionPolicy(
    String policyId,
    int version,
    Duration keepFor,
    Duration deletionGracePeriod,
    int minRecoveryPoints
) {
    BackupRetentionPolicy {
        if (policyId == null || policyId.isBlank()
                || version <= 0
                || keepFor == null || keepFor.isNegative() || keepFor.isZero()
                || deletionGracePeriod == null
                || deletionGracePeriod.isNegative()
                || minRecoveryPoints < 1) {
            throw new IllegalArgumentException("Invalid retention policy");
        }
    }

    Instant expiresAt(Instant verifiedAt) {
        return verifiedAt.plus(keepFor);
    }

    Instant eligibleAt(Instant verifiedAt) {
        return expiresAt(verifiedAt).plus(deletionGracePeriod);
    }
}
~~~

This example uses `verifiedAt` as the retention start milestone once verified. If organizational policy measures from backup completion, use `completedAt` consistently and document it in the policy. Never mix milestones across versions.

### 15.2. Retention job algorithm

Each run should execute these steps:

1. Load approved policy versions; never accept policies from user requests.
2. Page candidates from the catalog; never load the entire backup list into RAM.
3. For each candidate, verify tenant/store scope, manifest signature/MAC, and schema.
4. Evaluate `expiresAt`, grace period, minimum recovery points, dependency closure, and holds.
5. Record the dry-run decision or request approval if required by policy.
6. Claim the generation with a lease carrying owner, operation ID, and expiry.
7. Reload the latest metadata and re-evaluate all conditions.
8. Transition state to `DELETE_PENDING` via compare-and-set or transaction.
9. Block new restores/exports and wait for active leases to finish or expire.
10. Delete generations/replicas per protocol; update checkpoints after each step.
11. Record deletion outcomes and audits; transition to `DELETED` only when all in-scope copies confirm.
12. Release the lease and proceed to the next batch.

Never use a cached path list from an earlier scan hours later to delete files. Candidates may have gained holds, restores, or re-parenting since the scan. Always re-check immediately before committing destructive state.

### 15.3. Preventing races between restore and delete

Restore and deletion must participate in a shared lease/lock protocol. For example:

- Restore acquires a read lease before opening a generation.
- The retention worker claims deletion only when no read lease exists.
- Once `DELETE_PENDING` commits, no new read leases are granted.
- Leases carry expirations and heartbeats; worker crashes never lock generations forever.
- Before deleting each replica, verify the deletion claim remains valid.

Merely checking "is any restore running?" and then deleting leaves a window where a new restore starts right after the check. State transitions and blocking new leases must synchronize through the catalog or lock service.

### 15.4. Never delete when audit or catalog is unavailable

If decisions cannot be recorded, leases cannot be claimed, or mandatory audit events cannot be written, halt destructive actions. Keeping an expired backup slightly longer is far less risky than deleting without accountability or recoverable state.

## 16. Testing retention, access permissions, and deletion

Tests must verify more than file disappearance. They must prove backups are retained when required, denied to invalid identities, and deleted only when every precondition holds.

### 16.1. Retention test matrix

| Scenario | Expected result |
|---|---|
| `now` before `expiresAt` | Not eligible for deletion |
| `now` equal to `expiresAt` | Time condition met; must still check remaining conditions |
| `now` before `eligibleAt` due to grace period | Not deleted yet |
| `now` equal to `eligibleAt` | Eligible for deletion review after hold/dependency checks |
| Legal hold active | Retain backup even though expired |
| Hold released by unauthorized role | Reject and audit access denied |
| Backup is parent of a retained incremental | Do not delete parent |
| Remaining recovery points below minimum | Do not delete |
| Restore lease active | Do not claim deletion |
| Hold added after dry-run | Re-check must block deletion |
| Policy version changes between scan and claim | Re-evaluate under approved policy |
| Catalog or audit sink fails | Fail closed, do not delete |
| Process crashes in `DELETE_PENDING` | Re-run resumes idempotently |
| One replica fails deletion confirmation | Do not mark `DELETED` |
| Key still used by another backup | Do not destroy key |

### 16.2. Testing time boundaries with `Clock.fixed`

Use `Clock.fixed` to test exact time boundaries without real-time waiting:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static Clock testClock(String isoInstant) {
    return Clock.fixed(
        Instant.parse(isoInstant),
        ZoneOffset.UTC
    );
}
~~~

Test timestamps immediately before, equal to, and immediately after `expiresAt`/`eligibleAt`. For calendar-day policies, also test timezones, month boundaries, and DST transitions where applicable.

### 16.3. Access permission matrix

| Identity | List | Read | Create | Restore | Hold release | Delete |
|---|---:|---:|---:|---:|---:|---:|
| Backup writer | Scoped | No by default | Yes | No | No | No |
| Verifier | Scoped | Yes | No | No | No | No |
| Restore operator | Scoped | Scoped | No | With approval when needed | No | No |
| Retention service | Metadata | No decrypt needed | No | No | No | Policy-only |
| Audit reviewer | Audit | No content read | No | No | No | No |
| Key administrator | No by default | No by default | No | No by default | No | Never deletes backups |

Test both positive and negative authorization: a valid identity for tenant A must be denied access to tenant B. Never test exclusively with admin accounts.

### 16.4. Filesystem and deletion tests

- Backup root blocks regular users from listing or opening.
- Generation files have exact permissions; parent directories do not grant unintended write rights.
- Symlinks inside generations never direct deletion outside the root.
- Path traversal and absolute paths are rejected.
- `CREATE_NEW` refuses to overwrite existing generations.
- Tampered manifest files fail integrity verification.
- Backups whose key ID lost decrypt access fail restore cleanly without deleting the backup.
- Deletion jobs restarting after crashes never delete the wrong generation.
- Partial replica deletion failure stays incomplete and retries.
- Concurrent restore and deletion cannot both claim the same generation.

### 16.5. Restore drills

Periodically pick backups across each retention tier, restore into an isolated environment, and measure:

- Time to locate catalog and dependency chain.
- Time to obtain keys and decrypt.
- Time to verify digests/schemas.
- Time to publish.
- Rate of accurately recovered objects/records.
- Applying new destination ACLs and policies.
- Audit results and staging cleanup.

An untested backup is merely an assumption about recoverability. Feed drill outcomes into RTO/RPO reports and adjust schedules, capacity, key availability, or runbooks as needed.

## 17. Operational lifecycle from backup to expiration

Suppose a service runs weekly full backups and daily incrementals. A safe operational workflow proceeds as follows.

### Phase A — Creation and publication

1. Backup scheduler fetches the current policy version and a consistent snapshot of the store.
2. Backup writer creates a new generation ID, creates an isolated staging directory, and reserves capacity.
3. Writer writes data, checksums, manifest, parent IDs, key ID, and `expiresAt`.
4. Verifier checks manifest, digests, schema, and dependency chain.
5. Contents are forced per durability protocol and the immutable generation is published.
6. Catalog records `ACTIVE` state, retention metadata, and an audit event.
7. Replica/offline copies are created on schedule; each copy receives its own verification result.

Never publish a generation merely because files exist. Verify that data and metadata are complete, key references are valid, and the manifest matches contents.

### Phase B — Retention and monitoring

1. Retention service pages through the catalog and calculates `eligibleAt`.
2. Active backups, backups with dependents, or backups under holds are retained.
3. Verifier runs scheduled integrity checks and checks after tier migrations.
4. Audits record who read, exported, restored, or altered policies.
5. Alerts detect keys nearing disablement, replica errors, or recovery point counts dropping below thresholds.

Backups can be moved to lower-cost storage tiers if permitted by policy. Tier transitions must preserve manifests, key references, locks, and restorability; re-verify after moving.

### Phase C — Expiration and deletion

1. Backup passes `expiresAt` and grace period.
2. Retention evaluator verifies holds, dependencies, minimum recovery points, and restore leases.
3. Dry-run generates a report for owners/approvers.
4. Deletion worker claims a lease and re-checks latest metadata.
5. Catalog transitions to `DELETE_PENDING`; APIs deny new restore leases.
6. Worker deletes replicas in order, recording checkpoints and retrying failures.
7. Once all in-scope copies confirm, catalog marks `DELETED`.
8. Audit records operation ID, actor, policy version, `deletedAt`, and receipts/references.
9. Keys are disabled/destroyed only when zero generations require them and the key lifecycle process is approved.

### Phase D — Incident restore

1. Incident commander identifies the recovery point and target.
2. Appropriately scoped restore operator selects a verified generation.
3. Approval is logged for production or cross-tenant restores.
4. KMS unwraps keys per context; payloads decrypt inside private staging.
5. Dependency chain is reconstructed per manifest; checksums/schemas verified.
6. Destination receives the new generation via the publication protocol.
7. ACLs are applied per current policy rather than blindly restoring old permissions.
8. Audit trails, RPO/RTO, and restore results are saved; staging is cleaned up.

If restore fails, keep the current live generation untouched, quarantine suspect data, and investigate. Never delete source backups simply because one restore attempt failed.

## 18. Principles to remember

- Backups are sensitive data; enforce retention and access control as two independent policies.
- Define RPO/RTO, data classes, backup frequency, minimum recovery points, and owners before setting retention periods.
- Use `Instant`/UTC for absolute timestamps; use `Clock` for testing.
- Measure retention from a clearly defined milestone, typically when the backup completes and is verified.
- Legal holds and incident holds must override normal expiration rules.
- Never delete a full backup while incrementals still depend on it.
- Manifests must record generation ID, parent IDs, policy version, digests, key ID, and timestamps.
- Never rely on filenames or directory names as the sole source of truth.
- Separate backup writer, verifier, restore operator, retention service, key administrator, and audit reviewer.
- Grant permissions by least privilege, tenant scope, and action; create rights never imply delete rights.
- Protect parent directories, ACLs, staging, catalogs, audits, and quarantine.
- OS POSIX permissions/ACLs do not replace application-level authorization.
- Never use `Files.isReadable`/`isWritable` as final authorization checks.
- Encrypt backups and keep keys available at least as long as backup retention.
- Separate decrypt rights from storage administration; retention workers should never need plaintext access.
- Immutable/WORM and offline copies shrink blast radius, yet still require verification and restore drills.
- Expiration is not immediate deletion; verify holds, dependencies, minimum counts, leases, and approvals.
- Logical deletion does not prove physical erasure; understand filesystem, snapshot, replica, and object-versioning semantics.
- Deletion must be two-phase, idempotent, with operation IDs, checkpoints, audits, and reconciliation.
- Restore must verify manifest, dependencies, keys, digests, paths, and target permissions before publishing.
- Policy changes need versioning, impact analysis, dry-runs, and approval when shortening retention.
- Monitor unverified backups, deletion backlogs, access denials, key availability, and restore outcomes.
- Test `expiresAt` boundaries, legal holds, dependencies, restore/delete races, ACLs, and crash recovery.
- Run periodic restore drills; untested backups do not prove recoverability.

## Self-check exercises

1. Why must retention policy and access control be independent mechanisms?
2. Which three distinct questions do RPO, RTO, and retention answer?
3. Why should `createdAt` be established after a backup completes or is verified?
4. When can a full backup be deleted while incrementals still exist?
5. Which metadata and audit events must a legal hold record?
6. Why should `LocalDateTime` never be used for `expiresAt`?
7. Why do manifests need both generation IDs and parent generation IDs?
8. Is a checksum enough to protect a manifest if an attacker can modify both data and checksums?
9. Should a backup writer have permission to delete published generations? Why or why not?
10. Why do parent directory permissions matter as much as file permissions?
11. Can `Files.isReadable` serve as an authorization gate?
12. Why must key retention cover backup retention?
13. Which scenarios does immutable storage prevent, and which problems does it not solve?
14. How does logical deletion differ from physical erasure?
15. Why must holds and dependencies be re-checked right before deletion?
16. How do leases resolve races between restore and deletion?
17. Why must deletion have an operation ID and checkpoints?
18. When can a backup be marked `DELETED` if multiple replicas exist?
19. Why should restore apply ACLs per destination policy instead of always restoring old ACLs?
20. Which events must be recorded in the audit log?
21. What should a dry-run retention job report?
22. How do you accurately test `expiresAt` boundaries using `Clock.fixed`?
23. Why run periodic restore tests instead of relying solely on checksum verification?
24. When a KMS key is disabled or loses decrypt permissions, what must the system detect?

Safe backup management is more than keeping enough copies. The system must know which copies remain necessary, who may access them, which keys protect the data, and how far deletion has progressed. Only when retention is governed by versioned policies, permissions are separated by duty, deletions are recoverable, and restores are regularly tested can a file store protect data across its entire lifecycle.
