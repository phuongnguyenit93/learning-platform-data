# Protecting Temporary Files, Checkpoints, and Quarantined Data

## Learning Objectives

After studying this lesson, learners will be able to:

1. Identify sensitive data that persists in **temporary files**, **checkpoints**, and **quarantine areas** even after a pipeline finishes processing a record.
2. Build a threat model and define access permissions, sensitivity, lifecycle, retention period, and ownership for each type of intermediate data.
3. Apply the principle of least privilege, private directories, file permissions, encryption at rest and in transit, key management, integrity verification, and safe file writing.
4. Design recoverable checkpoints, define commit boundaries accurately, and protect against tampering with offsets, state, or contract versions.
5. Design quarantine flows that preserve error-handling evidence and lineage without exposing sensitive payloads in logs, dashboards, or published outputs.
6. Use Java NIO to practice writing private files via staging → complete write → publish, distinguishing local guarantees from system-level guarantees.
7. Test misconfigured permissions, power loss, disk full, file tampering, retries, malicious data, invalid checkpoints, recovery, and storage expiration in batch, streaming, and distributed systems.

## 1. Why Is Intermediate Data an Attack Surface?

In the **DATA_PROCESSING** module, data passes through many stages: reading, normalization, filtering, transformation, joining, grouping, aggregation, deduplication, state management, and publishing. Java Collections and the Stream API are commonly used to implement in-memory transformations, yet data can **leave memory** at any time:

- A reader writes a partially downloaded or decompressed file to disk.
- A sorting or grouping stage writes spill files when exceeding heap limits.
- A task snapshots deduplication state, offsets, time windows, or aggregation results to a checkpoint.
- Invalid records are routed to a quarantine directory, table, or topic for investigation.
- A job writes results to a temporary file and renames it to the published file.
- Backup systems, volume snapshots, logs, or core/heap dumps capture unintended copies.

A final output table may contain only total revenue by region, while a temporary file still holds **original orders, customer IDs, personal info, and linking keys**. Therefore, protecting only the destination table is insufficient.

### 1.1. Four Properties to Protect

| Property | Security Question | Failure Example |
| --- | --- | --- |
| **Confidentiality** | Who can read contents and metadata? | A temporary CSV file created in a shared directory with broad read permissions. |
| **Integrity** | Who can alter contents, offsets, or state? | A checkpoint modified from offset 180 to 240, skipping 60 events. |
| **Availability** | Is data preserved for timely recovery and reprocessing? | A cleanup script deletes a checkpoint currently used by a job. |
| **Auditability** | Can we trace origin, version, who accessed it, and processing reason? | Unable to determine who downloaded the entire quarantine dataset. |

These properties tie directly to pipeline correctness: a tampered checkpoint can cause **data loss or duplicate processing**; lost quarantine files can prevent fixing and reprocessing failed records.

## 2. Three Data Types with Distinct Purposes and Lifecycles

| Type | Purpose | What Can It Contain? | When May It Be Deleted? |
| --- | --- | --- | --- |
| **Temp / staging / spill files** | Support active stages, hold unpublished outputs, relieve memory pressure. | Raw records, normalized records, join data, incomplete chunks. | Once the stage completes and data is unneeded for retry/rollback; requires an orphan-file policy. |
| **Checkpoints / savepoints / state snapshots** | Mark progress and consistent state for recovery. | Offsets, versions, hashes/keys, dedup tables, windows, accumulators, state snapshots. | Once a newer checkpoint is confirmed safe and past retention/rollback windows per policy. |
| **Quarantine / dead-letter data** | Hold records failing contracts or unprocessable for investigation/rerun. | Raw payload or reference to it, error code, source, offset, contract version. | Per retention period, business needs, and data regulations; after resolution/expiration. |

**Quarantine is not an uncontrolled dumping ground.** Bad records are still real data and sometimes more sensitive than normalized records. A payload may fail specifically because it contains unexpected extra fields, control characters, HTML tags, or unmasked sensitive data.

Checkpoints are also not just a number. In streaming pipelines with stateful joins, windows, and deduplication, snapshots can hold **personal identifying keys, reference data, or even business values**, requiring production-grade controls.

### 2.1. Data Flow Diagram

```text
                SOURCE / broker / file
                         |
                  [READ / VERIFY]
                         |
            +------------+-------------+
            |                          |
      readable record          decode/schema error
            |                          |
    [NORMALIZE / FILTER]               v
            |                    [QUARANTINE]
            +-- invalid data --------> |
            |                           +--> error metadata / access permissions
    [JOIN / AGGREGATE]                  +--> separately protected raw payload
            |
            +---- spill/staging ----> [TEMP PRIVATE]
            |
        [CHECKPOINT] --------> [STATE + OFFSET + VERSION]
            |
         [PUBLISH] ----------> [SINK]
            |
     confirm commit + valid checkpoint
            |
     [RETENTION / CLEANUP / AUDIT]
```

The flow from checkpoint to cleanup is meaningful only when commit boundaries, recovery, and related tasks are properly designed. Writing a checkpoint file successfully **does not by itself guarantee exactly-once** delivery to the sink.

## 3. Threat Modeling Before Choosing Controls

To choose appropriate controls, describe the **data**, **storage paths**, **authorized people or processes**, and **impact** if read, modified, replayed, or deleted.

| Threat | Entry Point or Design Flaw | Consequence | Primary Control |
| --- | --- | --- | --- |
| Local user reads temp files | Overly broad directory/file permissions | Customer data exposure | Private directories, ACL/POSIX modes, separate identities. |
| Another job overwrites checkpoint | Shared directory, predictable filenames | Skipped or replayed data | Separate namespaces, atomic writes, access control, version/generation. |
| Path traversal from record ID | Concatenating ID directly into filename | Writing outside allowed directory | Server-generated filenames, path canonicalization/checks, never trust source names. |
| Symlinks or file replacement (*TOCTOU*) | Creating files in a directory writable by others | Writing/reading the wrong file | Non-writable directories for others, exclusive file creation, link checks, safe filesystem APIs. |
| Leaks from logs or metrics | Logging raw payloads or sensitive IDs | Data spreads into observability systems | Redaction, metadata allowlists, forbid raw payloads in logs. |
| Attacker reads volume snapshots | Unencrypted disks/snapshots/backups | Exposure of checkpoints and error files | Encryption at rest, backup permissions, KMS, and lifecycle. |
| Bad payload opened by operator | CSV formulas, HTML/scripts, or untrusted data | Deceiving investigators, executing formulas in viewer tools | Render as plain text, format-specific escaping, never auto-open in privileged tools. |
| Power loss or crash during write | Half-written new checkpoint file | Recovery from corrupted state | Write to new file, flush/force, atomic publish, and version/integrity verification. |
| Premature cleanup | TTL not tied to state and progress | No data left for replay | Owner-tracked retention, checkpoint references, grace periods, and audit. |
| Storage exhaustion | Unbounded temp/quarantine growth | Job stalls, commit failures, downtime | Quotas, alerts, backpressure, admission control, and controlled cleanup. |

Risk severity also depends on execution environment: developer laptop, container, Kubernetes pod, multi-service VM, shared volume, or object store. Not every measure applies at the same layer.

## 4. Data Classification and Purpose-Based Access Control

Before creating files, define **data category**, **lifetime**, **who may use it**, and **outbound paths**.

Illustrative policy example:

| Resource | Permitted Principal | Actions | Rules |
| --- | --- | --- | --- |
| `stage/<run-id>/` | Run worker identity | Create, read, modify, delete active files | Do not share system accounts with unrelated services. |
| `checkpoints/<job-id>/` | Job owner, recovery controller | Write new generation, read valid versions, conditional delete | Do not let dashboards/consumers read snapshot payloads directly. |
| `quarantine/raw/` | Ingest/quarantine service; privileged investigator role | Create and restricted access | Raw payloads must be protected according to their sensitivity level. |
| `quarantine/metadata/` | Monitoring service, authorized triage group | Read error codes and minimal metadata | Limit IDs/PII and disallow direct raw downloads from dashboards. |
| `published/` | Contracted consumers | Read committed outputs | Never mix staging/unvalidated data into published paths. |
| `backups/` | Backup service, recovery role | Controlled backup and restore | Control replicas, keys, retention, access, and audit. |

Apply **least privilege**: a processing job does not need permission to delete all checkpoints of all jobs; an output reader does not need permission to read quarantined records. In multi-tenant environments, separate identities and namespaces across filesystems, buckets, databases, brokers, and key management.

### 4.1. Clarify Trust Boundaries

1. **External source → parser:** payloads are untrusted data, including contents copied into error messages.
2. **Parser → staging area:** decoded, but not necessarily valid against business contracts.
3. **Stage → checkpoint:** state must match version, offset, and completion boundaries.
4. **Quarantine → investigation tool:** viewers may see raw data; grant access by role and per incident.
5. **Staging/checkpoint → object storage/backup:** copies can reside off-host and outlive original files.

## 5. Creating and Protecting Host Directories and Temp Files

### 5.1. Do Not Rely on Filenames and Shared Directories

Random filename suffixes prevent collisions and make guessing harder, but **they do not replace access controls**. For instance, creating a file with an unpredictable name inside a directory where everyone has list/read permissions still risks exposure.

In Java, avoid concatenating `"/tmp/job-" + customerId + ".csv"` or using an unvalidated `eventId` as a filename. Instead:

- Choose a **trusted base directory** pre-provisioned by the application or administrator.
- Create a **private directory** per run/task with minimal permissions.
- Use `Files.createTempDirectory` or `Files.createTempFile` to allocate unique names, passing a safe `dir` explicitly.
- Verify and set permissions at creation time; forbid other parties from modifying the parent directory.
- Restrict dynamic paths: use normalized internal identifiers or UUID-generated names; never derive paths from raw content.
- Close streams/file channels and clean up resources on job failure; do not blindly delete data still needed for recovery.

An open file is not automatically private merely because it is "temporary." Even after deletion from a namespace, data may persist in caches, snapshots, backups, or storage blocks.

### 5.2. POSIX Permissions, Windows ACLs, and Container Environments

| Environment | Control Direction | Notes |
| --- | --- | --- |
| Linux/POSIX | Directory mode `0700`, file mode `0600` for service account; check owner/group/umask. | Permissions can be affected by extended ACLs, mounts/volumes, or multiple containers sharing a UID. |
| Windows | DACLs/ACLs granting access only to the service account and designated admins. | `chmod 600` does not replace Windows ACLs; verify inherited ACEs and effective permissions. |
| Container | Volume mounts with permission policies, appropriate UID/GID, separate workload identities. | Other containers on the same volume or UID can see the data. |
| Kubernetes | Namespace/ServiceAccount, volumes, fsGroup/UID, and storage policies. | A mounted Secret does not mean generated data files are automatically encrypted. |
| Object storage | Precise bucket/prefix/IAM/KMS per run or tenant. | A prefix name is not an access boundary if IAM allows reading the whole bucket. |

Modes `0700`/`0600` protect against processes running under other UIDs in the standard POSIX model; processes sharing the same UID, privileged accounts, or anyone controlling the host can still access them. Hence separate identities, encrypted disks/snapshots, and runtime environment hardening are necessary.

### 5.3. Guarding Against Symlinks, Hardlinks, and Check-Then-Use

Calling `normalize()` or `startsWith()` alone does not guarantee safety. In a directory writable by others, a path can be swapped **between check and open** (TOCTOU). `NOFOLLOW_LINKS` mitigates part of symbolic-link risk but cannot replace controlling permissions on the parent directory and every path component.

Design principles:

- Never allow untrusted principals to write to directories used for staging/checkpoints.
- Create new files via exclusive allocation rather than "check non-existent → open fixed name" under concurrent processes.
- For stronger path-substitution resistance, consider directory-handle-based operations and APIs like `SecureDirectoryStream` when supported by the filesystem provider.
- Never follow symlinks from input payloads to read/transfer data; when deleting, delete only files verified to belong to the job's namespace.
- Define locking/fencing mechanisms when multiple workers might recover the same job.

`ATOMIC_MOVE` makes **publishing the filename** atomic on supported filesystems; it does not by itself guard source/target paths against all races or guarantee durable flushing of file contents.

## 6. Encryption at Rest and in Transit

File permissions are the first line of defense. When data sits on volumes, in backups, in object storage, or traverses networks, add appropriate cryptographic protections.

### 6.1. Encryption at Rest

Common options:

- **Full volume/disk encryption** for staging and checkpoint files; suitable for protecting against unauthorized physical storage or snapshot access.
- **Object store server-side encryption** with provider- or KMS-managed keys; control which principals may decrypt, not only who may read objects.
- **Application-level encryption** before writing files/quarantine data, useful when confidentiality must hold even against certain storage layers or across trust zones.

Encryption does not replace ACLs: an application permitted to decrypt can still leak data via logs, HTTP, or other copies. Likewise, full-volume encryption protects data at rest when powered off, while a running OS with a mounted volume can still read plaintext according to access permissions.

### 6.2. Authenticated Encryption and Key Management

When encrypting payloads at the application layer, use a supported, vetted **authenticated encryption** mechanism such as AES-GCM via appropriate libraries/APIs. Design requirements include:

- Source data keys from KMS/HSM or an organization-approved key management workflow; never hardcode keys or store them under the same permissions as ciphertext.
- Use a properly sized nonce/IV and **never reuse a nonce with the same key** in AES-GCM. A random 96-bit nonce is commonly used when generated via a cryptographic RNG with bounded per-key invocations.
- Bind metadata via additional authenticated data (AAD) such as `contractVersion`, `jobId`, or payload type; keep sensitive information out of AAD too.
- Store enough metadata for decryption and rotation: format version, key identifier, nonce, tag, and ciphertext; never store plaintext keys.
- Always verify the tag **before using** plaintext. Authentication failure must be treated as an integrity error, never ignored.
- Backup, restore, retention, and key rotation procedures must account for decrypting old checkpoints. Deleting a key can render even valid backups unrecoverable.

Never invent encryption algorithms, treat `Base64` as security, or rely on a plain SHA-256 checksum as tamper-proofing against an active attacker. Checksums detect accidental corruption; **MACs/signatures or authenticated encryption** verify origin and integrity under a proper key-management model.

### 6.3. Encryption in Transit

When copying checkpoints across nodes, sending records to dead-letter topics, uploading staging files to object stores, or querying reference services, enforce TLS and proper principal/endpoint authentication. A local `0700` directory does nothing for payloads sent over unencrypted HTTP.

Never write keys, access tokens, signed URLs, or secrets into `exception.getMessage()`, filenames, or logs. If quarantine download URLs must be issued, make them short-lived, narrowly scoped, audited, and excluded from metrics.

## 7. Safe File Writing: Stage, Verify, Publish

A common mistake is writing directly to a "finished" filename. If the process crashes midway, consumers may observe incomplete data.

### 7.1. Recommended Workflow

```text
[Prepare private namespace, verify permissions]
                     |
                     v
[Create new file, temp name, restricted permissions]
                     |
                     v
[Write contents + version metadata]
                     |
                     v
[Flush / force data if durability required]
                     |
                     v
[Close file, verify size/hash/format]
                     |
                     v
[Atomic rename / commit manifest when supported]
                     |
                     v
[Consumers accept only published file/generation]
                     |
                     v
[Reconcile, retain, and clean up orphan files]
```

Distinguish three guarantees:

1. **Atomic visibility:** consumers see either the old file or the new file, never a half-written file, when atomic rename is supported by the filesystem.
2. **Crash durability:** data and metadata survive power loss. May require `FileChannel.force(true)` and directory metadata sync depending on OS/filesystem; `ATOMIC_MOVE` **does not guarantee crash durability**.
3. **End-to-end exactly-once:** records are published once at the sink per commit/checkpoint protocol. Local atomic file writes on a single node **do not by themselves establish this guarantee**.

Never silently fall back to regular copy when `ATOMIC_MOVE` is unsupported if the publication contract requires atomicity. Instead, design an alternative protocol using immutable objects + conditional manifests, or require a supporting filesystem and fail cleanly.

### 7.2. Writing Multiple Files in One Batch

A batch with 50 chunk files may write each chunk separately; renaming each file does not create **an atomic transaction across all 50 files**. Consumers need a **manifest/commit marker** that appears only after all chunks are written and verified.

The manifest should record chunk count, version, checksums/sizes as needed, contract version, and run ID. Consumers read the manifest and process only committed file sets. On object stores, never assume `rename` is atomic; many stores actually perform copy-then-delete.

## 8. Protecting Checkpoints for Accurate Recovery

### 8.1. Checkpoints Must Describe a Consistent State

For simple read-and-write pipelines, a checkpoint may store only processed offsets. With stateful joins, deduplication, or time windows, checkpoints typically need:

- Job/task identity, source partitions, and corresponding offsets/sequences.
- Format version, schema, and code/contract version needed to deserialize state.
- Keyed state, processed ID sets, accumulators, windows, and timers/watermarks if present.
- Confirmed sink progress markers or transaction/commit references.
- Checksum/MAC/AEAD tag to detect corruption or tampering per the security model.
- Generation, checkpoint ID, and recovery metadata; restricted permissions for actors creating/reading/deleting them.

**Offsets cannot be decoupled from state.** For instance, state containing `eventId=E100` while the offset is saved before state updates finish can corrupt replay and deduplication. Produce consistent snapshots using the framework's barrier/checkpoint mechanism or an explicitly designed transaction protocol.

### 8.2. Snapshots, Checkpoint Publication, and Sink Commits

In a general model:

```text
Read record R from source
        |
  Transform + update state
        |
  Prepare output write
        |
  Sink ACK/commit per protocol
        |
  Checkpoint writes consistent generation
        |
  Confirm checkpoint is recoverable
```

This is **not a mandatory ordering** for every engine. Some engines snapshot state before finishing sink transactions and commit via callbacks/two-phase protocols; the framework coordinates them. Follow the exact commitments of your engine and sink rather than inventing a speculative sequence.

Explicitly state the pipeline's guarantee: at-most-once, at-least-once, or exactly-once **and within what scope** (state, output, target table, topic...). Multiple retries do not mean duplicate writes if the sink uses idempotency keys or transactions; conversely, a successful checkpoint can still write duplicates if the sink lacks the necessary mechanism.

### 8.3. Preventing Rollback and Offset Tampering

Encrypting and authenticating individual checkpoint files does not stop an authorized attacker from selecting an **older yet valid checkpoint**. Rewinding offsets can trigger replays, while jumping forward skips data. To prevent unauthorized rollback, use:

- Monotonically increasing generations (`generation`) tracked in a trusted catalog.
- Conditional updates/CAS, ETags, or transactions when updating the active checkpoint pointer.
- Fencing tokens for leaders/workers, blocking stale workers from writing state after replacement.
- Auditing generation selection and recovery roles, plus explicit approval workflows for intentional rollbacks.
- Never deleting the last confirmed generation merely because a new file started writing.

Complete snapshots should be verified for schema, checksum/AEAD, size, partition counts, and state boundaries before restoring.

### 8.4. Dependency-Aware Retention

Retain at least enough checkpoint generations **to support recovery per policy**, including active decryption metadata and keys. Before deleting a generation, verify no active job/task, savepoint, legal hold, or rollback procedure references it. Generation counts and retention windows are business/operational decisions—there is no single number valid for every system.

## 9. Designing the Quarantine Zone

Quarantine is a **controlled business outcome** for unprocessable records, not merely a dumping ground for every exception.

### 9.1. Separating Error Metadata from Raw Payloads

Separate:

- **Metadata:** stable error code, stage name, `contractVersion`, `pipelineRunId`, source partition/offset or file/line, detection timestamp, valid retry count, disposition status.
- **Raw payload:** sensitive or untrusted data; stored in an encrypted area with stricter access controls and a distinct retention period.
- **Link:** an internal ID sufficient to reference the raw payload from metadata during authorized investigations.

Illustrative metadata record example:

```yaml
caseId: q-9c2f
sourceRef: orders/partition-2/offset-12840
stage: normalize-amount
contractVersion: order-v3
reasonCode: INVALID_AMOUNT
firstSeenAt: 2026-01-02T10:00:00Z
disposition: PENDING_REVIEW
rawPayloadRef: encrypted-quarantine-object-id
```

Do not treat this YAML as a mandatory universal format. `sourceRef`, `caseId`, and filenames can also be sensitive when combined with other systems, so control read access to metadata too.

### 9.2. Never Trust Rejected Data

A quarantined payload may contain:

- Very long strings, unusual Unicode sequences, control bytes, or invalid encodings.
- CSV formulas starting with characters that spreadsheet software executes as formulas.
- HTML/JavaScript if rendered in a viewer UI without escaping.
- Deeply nested JSON/XML/ZIP archives causing CPU/RAM spikes when opened.
- Misleading URLs, file paths, or identifiers aimed at operators.
- Values that hang or exhaust memory in parsers/investigation tools.

When viewing quarantined data, render as **context-escaped plain text** with size and rate limits. If exporting CSV for investigators, enforce anti-formula-injection policies and safe opening guidelines. Never let payloads dictate paths, commands, templates, or retry destinations.

### 9.3. Distinguishing Data Errors from Infrastructure Errors

| Case | Typically Appropriate Action |
| --- | --- |
| Unparseable amount or contract violation | Quarantine or reject with a business error code. |
| Incompatible new schema | Halt or route to a controlled schema-inspection zone. |
| Missing reference data expected to arrive soon | Bounded retry/defer per contract or temporary quarantine. |
| DB timeout, network blip, service 503 | Retry with backoff/jitter and load limits; do not create a new raw record per attempt. |
| Exact duplicate payload already processed | Deduplicate per policy; do not treat normal replays as "data errors." |
| Same key/version with conflicting payloads | Quarantine or block publication per conflict rules. |

Quarantine must also avoid duplicate cases when events replay. A bad record can hit validation multiple times; distinguish `attempts`, `uniqueRejected`, and open case counts.

### 9.4. Controlled Access and Reprocessing

Typical workflow:

1. Receive case with error code and source reference without loading raw payloads onto dashboards by default.
2. Check role and access justification; log an audit entry when reading payloads.
3. Determine whether the bug is in the source or processing rules, contract version, and blast radius.
4. Fix the source or update rules via tested changes; avoid ad-hoc edits to quarantined raw payloads that destroy evidence.
5. Reprocess in a new run with explicit idempotency keys, version, and starting point.
6. Reconcile outputs and mark the case `RESOLVED`/`REJECTED_FINAL`; apply retention.
7. If data correction is required, preserve audit linkage between original and corrected versions per policy.

Never equate "retried" with "fixed"; confirm resolution only after the new output passes the contract and commits.

## 10. Retention, Cleanup, and Data Deletion

### 10.1. Orphan Cleanup vs. Deleting Valuable Data

- **Orphan staging files:** unpublished files with no active run owner; delete only after confirming the lease/run ended and no recovery is underway.
- **Old checkpoints:** delete only once a newer generation is confirmed usable and all generations required for rollback are preserved.
- **Quarantined payloads:** retain per business needs, investigation windows, retention mandates, and data-subject deletion rights (where applicable).
- **Backups/snapshots/object versions:** must be included in lifecycle policies; deleting the primary file may leave copies intact.
- **Encryption keys:** never destroy keys before all recoverable copies expire or are re-encrypted.

Cleanup jobs should have an **owner**, permission checks, safety windows, rate limits, audit logs, and metrics for bytes/records deleted. Never run recursive deletes built from payload-supplied paths.

### 10.2. Never Promise "Physical Erasure" via File Deletion APIs Alone

`Files.delete(...)` typically unlinks a filename from the filesystem; it does not guarantee physical blocks on SSDs, snapshots, replicas, backups, or copy-on-write storage are unrecoverable. When strong deletion is required, use storage-platform policies, lifecycle/version purging, and where appropriate **cryptographic erasure** by destroying scoped keys. Destroying keys can also make valid data unrecoverable, so verify dependencies first.

### 10.3. Capacity Limits and Backpressure

Monitor:

```text
stage_bytes_current
checkpoint_bytes_current
quarantine_bytes_current
quarantine_cases_open
oldest_quarantine_case_age
stale_temp_files_count
checkpoint_last_success_timestamp
checkpoint_restore_failures_total
cleanup_deleted_bytes_total
storage_write_failures_total
```

When storage nears capacity, blindly enlarging buffers can worsen failures. Slow ingestion, cap in-flight work, pause jobs, expand storage via procedure, or clean verified orphans. **Never delete the active checkpoint to free disk space.**

## 11. Protecting Object Storage, Brokers, and Distributed Systems

### 11.1. Object Stores Do Not Behave Like Local Filesystems

Object store APIs typically lack atomic multi-object `rename`. Use **immutable objects + manifests/commit markers**, with conditional writes or generation controls when updating state pointers. Explicitly govern:

- Buckets/prefixes by environment, application, and tenant; IAM policies without broad wildcards.
- Server-side encryption and KMS key usage permissions.
- TLS for uploads/downloads; avoid long-lived pre-signed URLs.
- Versioning, replication, lifecycle, and legal hold/object lock where required.
- Minimal metadata; never put tokens, PII, or sensitive raw payloads into object keys.
- Checksum/AEAD/manifest verification on read, plus object size and retry limits.
- Auditing read/write/delete actions; separating snapshot creation rights from checkpoint deletion rights.

An object key like `jobs/acme/checkpoint/42` does not prove only job `acme` can read it. Actual access is governed by IAM/policies and key management.

### 11.2. Message Brokers and Dead-Letter Topics

In streaming, quarantined records may go to a dedicated topic. Protect **both broker and consumers**:

- Publish/subscribe ACLs and transport encryption.
- Topic retention, replication, and quotas.
- Schema/size/metadata controls; never place secrets in headers.
- Consumers reading raw payloads must have a clear purpose, auditing, and sensitive-value redaction.
- Dedup/case IDs so retries do not blindly multiply error events.

If raw payloads must be kept longer than topic retention, store them in an appropriate encrypted store rather than treating dead-letter topics as permanent archives.

### 11.3. Parallel Processing, Leases, and Fencing

When multiple workers run one job:

- Use separate run/job/partition namespaces to avoid overwriting each other's files.
- Attach generation/epoch numbers to checkpoints and state pointers.
- Expired-lease workers must be blocked from publishing stale checkpoints.
- Multi-partition snapshots need a consistent barrier before being marked recoverable.
- Verify checksums, state schemas, and offset markers upon restore.
- Protect state-backend credentials; workers must never access another tenant's state.

A checkpoint combining 9 partitions from a new epoch and 1 partition from an old epoch may not represent a consistent state slice; the commit protocol must enforce consistency per the engine.

## 12. Java 17 Example: Creating Private Areas and Safely Writing Checkpoint/Quarantine Metadata

The example below focuses on **permissions, never logging raw payloads, writing via temp files, and atomic publication** on a POSIX filesystem. It uses non-sensitive metadata for easy self-testing. In real systems, **payloads require encryption** and may need framework snapshot/commit protocols.

**Run prerequisites:** the parent directory is prepared by an administrator/application, owned by the service account with mode `0700`; the filesystem must support POSIX permissions and `ATOMIC_MOVE` within the same filesystem. The example deliberately stops on Windows/ACL providers or filesystems lacking these requirements. On Windows, implement dedicated DACL checks and verify inherited permissions; do not assume `chmod` or POSIX modes apply.

Save the following as `SecureIntermediateFilesDemo.java` in a Java 17 POSIX-capable environment.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermission;
import java.nio.file.attribute.PosixFilePermissions;
import java.util.Set;

public class SecureIntermediateFilesDemo {

    private static final Set<PosixFilePermission> PRIVATE_DIR =
            PosixFilePermissions.fromString("rwx------");
    private static final Set<PosixFilePermission> PRIVATE_FILE =
            PosixFilePermissions.fromString("rw-------");

    private static final FileAttribute<Set<PosixFilePermission>> DIR_ATTR =
            PosixFilePermissions.asFileAttribute(PRIVATE_DIR);
    private static final FileAttribute<Set<PosixFilePermission>> FILE_ATTR =
            PosixFilePermissions.asFileAttribute(PRIVATE_FILE);

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new SecurityException(message);
        }
    }

    // Accept only a pre-administered and protected parent directory.
    static void checkTrustedParent(Path parent) throws IOException {
        check(Files.isDirectory(parent, LinkOption.NOFOLLOW_LINKS),
                "trusted parent must be a real directory");
        check(Files.getFileStore(parent)
                        .supportsFileAttributeView(PosixFileAttributeView.class),
                "POSIX permissions required for this demonstration");
        check(Files.getPosixFilePermissions(
                        parent, LinkOption.NOFOLLOW_LINKS
                ).equals(PRIVATE_DIR),
                "trusted parent must have exactly 0700 permissions");
    }

    static Path newPrivateDir(Path parent, String name) throws IOException {
        Path directory = Files.createDirectory(parent.resolve(name), DIR_ATTR);
        check(Files.getPosixFilePermissions(
                        directory, LinkOption.NOFOLLOW_LINKS
                ).equals(PRIVATE_DIR), "directory permissions mismatch");
        return directory;
    }

    // Filename supplied by controlled code; never accept paths from payloads.
    // Do not fall back to copy when ATOMIC_MOVE is unsupported.
    static Path writePrivateAtomic(
            Path directory, String fixedName, byte[] bytes
    ) throws IOException {
        check(!fixedName.contains("/") && !fixedName.contains("\\")
                        && !fixedName.equals(".") && !fixedName.equals(".."),
                "invalid fixed filename");

        Path destination = directory.resolve(fixedName);
        check(!Files.exists(destination, LinkOption.NOFOLLOW_LINKS),
                "destination unexpectedly exists");

        Path temporary = Files.createTempFile(
                directory, ".pending-", ".tmp", FILE_ATTR
        );

        try {
            check(Files.getPosixFilePermissions(
                            temporary, LinkOption.NOFOLLOW_LINKS
                    ).equals(PRIVATE_FILE), "temporary file permissions mismatch");

            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    LinkOption.NOFOLLOW_LINKS
            )) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            // Inside a newly created private directory, no untrusted process
            // may swap the target name or temp file during publish.
            Files.move(
                    temporary, destination, StandardCopyOption.ATOMIC_MOVE
            );

            check(Files.isRegularFile(
                            destination, LinkOption.NOFOLLOW_LINKS
                    ), "published file must be regular");
            check(Files.getPosixFilePermissions(
                            destination, LinkOption.NOFOLLOW_LINKS
                    ).equals(PRIVATE_FILE), "published file permissions mismatch");

            return destination;
        } finally {
            // If move succeeded, the temporary path no longer exists.
            // On failure, delete the partial file without touching published files.
            Files.deleteIfExists(temporary);
        }
    }

    public static void main(String[] args) throws IOException {
        check(args.length == 1, "provide one trusted parent directory");
        Path parent = Path.of(args[0]).toAbsolutePath().normalize();
        checkTrustedParent(parent);

        // Random run name; never derive from customerId or payload.
        Path runDir = Files.createTempDirectory(parent, "dp-run-", DIR_ATTR);
        Path stagingDir = newPrivateDir(runDir, "staging");
        Path checkpointDir = newPrivateDir(runDir, "checkpoints");
        Path quarantineDir = newPrivateDir(runDir, "quarantine-metadata");

        Path staged = writePrivateAtomic(
                stagingDir,
                "normalized-v1.txt",
                "accepted=2\nrejected=1\n".getBytes(StandardCharsets.UTF_8)
        );

        // Offset is illustrative only, not bound to a sink commit protocol.
        String checkpoint = "format=1\n"
                + "source=orders-partition-0\n"
                + "offset=128\n"
                + "accepted=2\n";

        Path checkpointFile = writePrivateAtomic(
                checkpointDir,
                "checkpoint-v1.txt",
                checkpoint.getBytes(StandardCharsets.UTF_8)
        );

        // Quarantine metadata; NEVER put raw payloads/PII in this file.
        String quarantineMetadata = "sourceRef=orders/0/129\n"
                + "contractVersion=order-v2\n"
                + "reasonCode=INVALID_AMOUNT\n"
                + "rawPayloadStored=false\n";

        Path caseFile = writePrivateAtomic(
                quarantineDir,
                "case-v1.txt",
                quarantineMetadata.getBytes(StandardCharsets.UTF_8)
        );

        check(Files.readString(
                checkpointFile, StandardCharsets.UTF_8
        ).equals(checkpoint), "checkpoint readback failed");
        check(Files.readString(
                caseFile, StandardCharsets.UTF_8
        ).equals(quarantineMetadata), "quarantine metadata readback failed");
        check(Files.exists(staged), "staging file missing");

        System.out.println("private directories=3");
        System.out.println("staging/checkpoint/quarantine=written");
        System.out.println("checkpoint/quarantine readback=PASS");
        System.out.println("CHECKS=PASS");
        // Keep demo files to inspect permissions; clean up per lab policy.
    }
}
```

Expected output (on a system meeting the prerequisites):

```text
private directories=3
staging/checkpoint/quarantine=written
checkpoint/quarantine readback=PASS
CHECKS=PASS
```

### 12.1. Why Is the Example Written This Way?

1. **Trusted parent directory:** never rely on public temp directories for security. Parent directories and run namespaces must be protected before creating files.
2. **Create with restricted permissions:** `FileAttribute` applies permissions atomically at creation, shrinking the window where a file exists with broad permissions. Reading permissions back catches unexpected umask/environment misconfigurations.
3. **Input-independent filenames:** prevents path traversal and identity leaks in filenames.
4. **`.pending-*` files:** consumers process only published target names, never files mid-write.
5. **`FileChannel.force(true)`:** asks the filesystem to flush file contents; this still does not guarantee durability across all hardware or directory metadata.
6. **`ATOMIC_MOVE`:** requires filesystem support for atomic renames. In the demo, the run directory is new and private so the target does not exist; production systems need generation/manifest protocols for multiple writes.
7. **Quarantine metadata:** stores only error codes and references; if raw payloads are needed, store them in a separate encrypted, access-controlled zone.
8. **Readback:** detects empty/corrupted writes before marking completion.

**Security limitations to understand:** this code does not inspect symlinks across every parent path component, does not defend against malicious processes with the same UID or host privileges, does not implement encryption or auditing, and does not provide crash-durable publication for an entire job. It demonstrates specific POSIX file operations assuming a properly administered parent directory. Protecting against actors who can alter parent directories requires stronger path, ownership, and filesystem-handle verification.

### 12.2. Connecting to Java Collections / Stream API

In real pipelines, `stream().filter(...).collect(...)` results or `Map` state snapshots may be serialized to staging/checkpoints. Processing in memory with the Stream API **does not automatically hide data when serialized**. With `groupingBy`, dedup state, or window accumulators, classify held values and avoid dumping `Map.toString()` with full records into checkpoint logs.

When reading/writing files with `Files.lines(...)`, the stream holds an underlying I/O resource and must be closed:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

Path approvedFile = Path.of("input-owned-by-pipeline.txt");

// approvedFile must have permissions/origin verified before use.
try (Stream<String> lines = Files.lines(
        approvedFile, StandardCharsets.UTF_8
)) {
    long count = lines.filter(line -> !line.isBlank()).count();
    System.out.println("nonEmptyLines=" + count);
}
```

In this short snippet, the filename is illustrative only. Actual path checks, data classification, and logging must be enforced by the application owning the file.

## 13. Testing Security Properties and Recoverability

Tests must verify **expected failure behavior**, not just the happy path.

| ID | Case | Expectation |
| --- | --- | --- |
| S01 | Base directory missing or is a symlink | Demo rejects; creates no files outside allowed namespace. |
| S02 | Parent directory mode allows group/other read/write | Demo rejects; refuses to proceed with sensitive data. |
| S03 | Creating POSIX run directory and files | Directory mode `0700`, file mode `0600`. |
| S04 | Filename contains `../`, `/`, `\`, or `..` | Rejected; cannot escape assigned directory. |
| S05 | Destination file already exists | Overwrite rejected in demo workflow; use distinct generations. |
| S06 | Write fails midway | No fake complete file published; temp file handled per cleanup policy. |
| S07 | Filesystem lacks atomic move support | Fails cleanly; never silently falls back to copy. |
| S08 | Checkpoint file tampered with | Detected via checksum/MAC/AEAD; restore halts if invalid. |
| S09 | Checkpoint has wrong format/schema version | Rejected or runs designed migration; never parsed blindly. |
| S10 | Old checkpoint selected after newer generation | Fencing/generation policy blocks unauthorized rollback; logs audit. |
| S11 | Old worker keeps writing after rebalance | Fencing rejects commits from lease-expired worker. |
| S12 | Error record contains PII and control characters | No raw data in logs/metrics; viewer UI escapes safely. |
| S13 | 100% of records quarantined | Rejected count accurate; no fake totals published and quota bounded. |
| S14 | Same failed record retried 3 times | Policy keeps one logical case with proper `attemptCount` rather than 3 meaningless cases. |
| S15 | Unauthorized role opens quarantined payload | Denied and audited per policy. |
| S16 | Quarantined data expires | Deleted per policy, including object versions/replicas where required; minimal audit metadata retained. |
| S17 | Orphan temp files after crash | Cleaned once lease expires and unreferenced; active jobs unaffected. |
| S18 | Quota/quarantine storage full | Controlled backpressure/fail-safe; never writes partial file as complete. |
| S19 | Backup holds old checkpoint needing restore | Key still decrypts, version compatible, recovered metrics accurate. |
| S20 | Sink commit succeeded but ACK lost | Retries follow idempotency/transaction protocol without duplicating outputs. |

S08–S20 are system-level test requirements once those components are implemented; the Java snippet in Section 12 only tests part of the local file behavior.

### 13.1. Data Reconciliation Upon Recovery

Verify over the same source range and state generation:

\[
N_{\text{read}} = N_{\text{accepted}} + N_{\text{filtered}} + N_{\text{rejected}}
\]

This equation holds only when each read record enters exactly one branch. With 1–n joins, fan-outs, or retries, do not plug post-stage row counts directly into it.

Also verify:

\[
\sum_{\text{accepted}} amount
=
\sum_{\text{groups}} total
\]

provided currency units match, no records are lost or duplicated, and rounding rules are consistent. After restoring from a checkpoint, verify no duplicate committed outputs are emitted and no uncommitted offsets are skipped. With windowed state, also compare watermarks, timers, keys, and late-update outcomes.

### 13.2. Time-Sequence Failure Testing

Useful scenario:

1. Ingest and validate batch `B1`.
2. Write staging and local snapshot without committing to sink.
3. Simulate a crash before publication.
4. Restart from the latest confirmed checkpoint.
5. Replay required records and verify dedup/idempotency.
6. Reconcile committed records, quarantined records, total amounts, and error case counts.
7. Confirm orphan staging files are cleaned after the run's lease expires.

Repeat crash injection **before/during/after** sink commits and checkpoints. Never treat the single-write ordering in a demo as a substitute for a real transaction protocol.

## 14. Observability, Auditing, and Alerting Without Leaking Data

Anomalies must be detectable without turning logs or dashboards into copies of sensitive data.

### 14.1. Log Events Instead of Dumping Payloads

A sound log entry might look like:

```text
event=CHECKPOINT_PUBLISHED
jobId=data-processing-01
generation=42
formatVersion=2
sizeBytes=184320
durationMs=87
result=SUCCESS
```

For error records:

```text
event=QUARANTINE_CASE_CREATED
stage=normalize-amount
reasonCode=INVALID_AMOUNT
contractVersion=order-v2
caseRef=internal-case-reference
result=SUCCESS
```

Even illustrative values may still fall under access-control policies. If `caseRef` or `jobId` links to a customer, do not expose them in broadly accessible metrics. Avoid logging `record.toString()`, full stack traces containing URL tokens, or library exception messages embedding payloads.

### 14.2. Useful Metrics

| Metric | Purpose |
| --- | --- |
| `temporary_files_current`, `temporary_bytes_current` | Detect growing spill/orphan files. |
| `checkpoint_write_failures_total` | Detect write/permission/storage failures. |
| `checkpoint_duration_seconds` | Track snapshot latency risking backpressure. |
| `checkpoint_age_seconds`, `checkpoint_generation` | Alert on stalled checkpoints. |
| `checkpoint_restore_failures_total` | Monitor recoverability. |
| `quarantine_cases_open`, `quarantine_bytes_current` | Manage quotas and investigation backlog. |
| `quarantine_age_seconds` | Detect overdue unresolved cases. |
| `quarantine_read_denied_total`, `quarantine_access_audit_total` | Track sensitive access attempts. |
| `storage_quota_usage_ratio`, `cleanup_errors_total` | Warn before disk exhaustion or cleanup failures. |

Metric labels should be low-cardinality values like `stage`, `outcome`, `reasonCode`, or `contractVersion`. **Never put `eventId`, account numbers, email addresses, or raw payloads into metric labels** due to cardinality explosion and leakage risk.

### 14.3. Auditing Access Events

Audit records must specify principal, action, logical resource, timestamp, outcome, and reason or request ID per policy. Audit logs must be tamper-resistant with dedicated retention; over-logging raw payloads can turn the audit log itself into a sensitive data store.

## 15. Operations Scenario: Temporary Files Left Behind After a Crash

Suppose a batch job normalizes 200,000 rows, writes 12 staging files, and crashes before publishing the manifest. Upon restart, `pending-*` files remain in the old run's directory.

Operational procedure:

1. Verify the run/lease has genuinely terminated; cross-check the orchestrator and checkpoint generations.
2. Determine whether the manifest/commit marker was published. Never infer completion merely from 12 files existing.
3. If unpublished and no longer needed for recovery, mark them as orphan files.
4. Clean files inside the **verified private namespace** per policy; record byte count, file count, and actor.
5. If consumers could already see some files, inspect the publication protocol to prevent partial-data reads.
6. Replay from a valid checkpoint and reconcile accepted/rejected/filtered counts and totals.

Blindly deleting the entire `temp/` directory on any exception can wipe another job's data or active recovery state.

## 16. Operations Scenario: Tampered Checkpoint or Lost Decryption Key

A streaming pipeline has dedup state, window aggregates, and periodic checkpoints. On restore, a checkpoint file has a valid generation, but its AEAD tag fails verification.

Required steps:

1. **Never proceed as if the checkpoint were valid**; classify whether this is an integrity error or key error.
2. Inspect metadata: format version, key ID, generation, source, size, and verification error.
3. Distinguish file corruption from missing key access, revoked key, or wrong AAD.
4. Restrict access and preserve audit evidence per incident policy; never log plaintext or keys.
5. Select an older **recoverable** snapshot from the generation catalog or rebuild state from the source if the contract allows; account for replay impact.
6. Verify sink idempotency and correctness of offsets, windows, totals, and record counts before resuming normal traffic.
7. Remediate root cause: storage corruption, KMS permissions, key rotation, version migration, or unauthorized access.

Never bypass verification tags or "patch" a checkpoint by setting the latest broker offset and discarding state. That silently produces inaccurate results that are hard to spot.

## 17. Operations Scenario: Quarantine Spike

After updating a parser contract, quarantine rate jumps from 0.2% to 40% with unchanged source traffic. Storing all raw records unboundedly could fill storage and halt the pipeline.

Sound response requires:

- Check error codes by version, stage, schema, and source to see if the contract change was incompatible.
- Apply rate/quota limits, throttle ingestion, and alert per SLO rather than silently dropping errors.
- Separate concise logs/metrics from encrypted raw payloads; enforce retention and auditing.
- Ensure a single logical record cannot spawn infinite cases via retries.
- Once the parser is fixed, determine which cases can be replayed from source and which require keeping raw payloads.
- Reconcile published outputs before and after; never loosen validation just to lower quarantine rates.

During an abnormal error spike, the safest reaction is sometimes pausing admission and leaving source data unacknowledged. Decisions must follow the processing contract, source retention, and SLA.

## 18. Common Mistakes

1. **Encrypting only the destination table:** staging/spill/checkpoint files still hold raw data.
2. **Using one shared system directory for all jobs:** namespaces and permissions are unseparated.
3. **Relying on hard-to-guess filenames instead of ACLs:** anyone with directory read access can list files.
4. **Using `tempFile.deleteOnExit()` as the sole cleanup:** killed/crashed processes do not guarantee shutdown hooks run; files linger indefinitely.
5. **Deleting all files immediately in `catch`:** can destroy data needed for retries or valid checkpoints.
6. **Treating `ATOMIC_MOVE` as exactly-once:** local rename is not transactional with brokers, DBs, or remote sinks.
7. **Saving only offsets without state/windows/dedup:** recovery diverges from published data.
8. **Lacking checkpoint rollback protection:** valid older files can be chosen mistakenly or replayed maliciously.
9. **Putting full raw payloads in debug logs:** log aggregation has different access rights and retention.
10. **Treating quarantine as a trusted zone:** rejected content may be unsafe to render or open.
11. **Using plain public checksums for security verification:** an attacker who modifies a file can recompute its checksum.
12. **Hardcoding AES keys or reusing nonces:** breaks the security guarantees of ciphertext.
13. **Ignoring Windows/object-store ACLs:** POSIX `0600` does not automatically apply across backends.
14. **Purging checkpoints purely by file age:** an older generation might still be the only recoverable baseline.
15. **Counting quarantine cases by retry attempts:** makes bad data appear far larger than reality.
16. **Omitting quotas:** unbounded temp and quarantine data can exhaust storage and disrupt other apps.
17. **Skipping negative access tests:** assuming configuration is fine because the service runs, while unauthorized principals can still read raw data.
18. **Forgetting copies in snapshots/backups:** deleting the source file does not guarantee all copies are gone.

## 19. Practice Exercises

### Exercise 1: Classify the Three Storage Areas

For a pipeline reading orders, joining customer catalogs, and aggregating revenue, list what data can appear in staging, checkpoints, and quarantine. Assign sensitivity levels per field; design least-privilege ACLs/IAM and purpose-based retention. Explain why the final aggregate does not represent the sensitivity of checkpoint data.

### Exercise 2: Verify File Permissions

In a dedicated POSIX lab environment, prepare a parent directory owned by the service user with mode `0700`. Run `SecureIntermediateFilesDemo` and inspect directory/file permissions using OS tools. Change the parent directory to `0755`; the program must reject it. Describe the equivalent setup using Windows DACLs if running on Windows.

### Exercise 3: Simulate Crashes During Checkpoint Writes

Extend the example to simulate failures mid-write, before move, and after move. Use distinct generation files; verify consumers see only published checkpoints and never read `.pending-*`. Discuss what else is required to guarantee durability across power loss.

### Exercise 4: Separate Quarantine Metadata and Payloads

Create bad test records containing synthetic personal fields, control characters, and strings starting with `=`. Build metadata with error codes and raw references; verify logs and metrics contain no raw payloads. Design payload viewing permissions restricted to investigators, and escaping rules for CSV export or HTML rendering.

### Exercise 5: Multi-Partition Recovery

Simulate two partitions, dedup state, and generation-stamped offsets. Create one inconsistent snapshot, one tampered snapshot, and one valid older snapshot. Explain how to detect each, select the generation, and run pre-replay checks. State why file integrity alone does not prevent rollback.

### Exercise 6: Quotas and Retention

Assume 5 million records arrive daily, 2% are quarantined, and average raw payload size is 2 KiB. Estimate 7-day quarantine storage, adding metadata/replica overhead under explicit assumptions. Design alerts at 70%, 85%, and 95% capacity and responses when thresholds are hit without dropping mandatory records. Define cleanup rules for orphan files and old checkpoint generations.

### Exercise 7: Optimize While Preserving Security

A pipeline using `List<RawOrder>` and `groupingBy` causes heap growth, so you switch to chunking and spilling to disk. Compare temporary file counts, permissions, storage footprint, cleanup frequency, and exposure risks between the two approaches. Test totals and dedup across chunk boundaries while proving spill files carry proper permissions.

## 20. Pre-Deployment Checklist

- [ ] Inventoried all data that may appear in temporary files, snapshots, quarantine, logs, and backups.
- [ ] Assigned owner, sensitivity classification, retention period, and cleanup mechanism for each area.
- [ ] Separated namespaces by application, environment, tenant, job/run, and partition as needed.
- [ ] Worker identities hold least privilege; unauthorized principals are denied access.
- [ ] File/directory permissions, POSIX modes, or Windows ACLs/IAM verified in the real runtime environment.
- [ ] No paths built from unvalidated payloads/IDs; symlinks/TOCTOU mitigated where untrusted actors exist.
- [ ] Sensitive data encrypted at rest and in transit; keys and nonces managed properly and excluded from logs.
- [ ] Integrity/authenticity verification on checkpoints plus version/generation constraints.
- [ ] Write staging → flush/force as required → atomic/manifest publish; consumers never read files mid-write.
- [ ] Sink, checkpoint, and replay guarantees explicitly stated; exactly-once never claimed from atomic rename alone.
- [ ] Quarantine separates metadata from raw payloads; investigators view payloads via narrow permissions and safe escaping.
- [ ] Retention covers backups, snapshots, object versions, legal holds, and recovery needs.
- [ ] Orphan cleanup verifies owner/lease and never deletes the active checkpoint.
- [ ] Quotas, backpressure, storage/quarantine/checkpoint alerts, and disk-full handling are in place.
- [ ] Logs, traces, and metrics avoid sensitive identifiers; quarantine/checkpoint access is audited.
- [ ] Tested power loss/crashes, partial writes, wrong permissions, wrong keys, wrong generations, retries, and reprocessing.
- [ ] Post-recovery reconciliation checks counts, group sums, watermarks, dedup state, and committed output counts.
- [ ] Incident response and key rotation procedures have owners, recovery paths, and result verification.

## Conclusion

**Protecting temporary files, checkpoints, and quarantined data** means protecting the copies and state that a data pipeline generates while operating. In **DATA_PROCESSING**, normalization, filtering, transformation, joining, and aggregation may make final outputs look harmless, while staging, spill, checkpoints, and quarantine still hold raw content or keys linkable back to sources. Combine **least-privilege access, private directories/namespaces, encryption and key management, consistent writes and recovery, storage lifecycles, reconciliation, and auditing**. When scaling from Java Collections/Stream API to batch, streaming, and distributed systems, these controls must follow data across every storage and commit boundary.
