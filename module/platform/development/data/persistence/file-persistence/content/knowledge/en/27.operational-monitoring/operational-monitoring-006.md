# Distinguishing Data Errors from Device Errors and Access Errors

When a file-based storage application fails, the same general message such as `IOException` can appear in vastly different situations. A record may have an invalid checksum; a disk may return an I/O error; a filesystem may run out of space or switch to read-only; or a process may lack permission to read a file or create files in a directory. If misclassified, the system may retry uselessly, accidentally delete data, widen permissions dangerously, or continue serving corrupted data.

Reliable diagnosis must combine multiple pieces of evidence: the exception type, the operation being executed, the path and `FileStore`, the write/force/publish phase, the commit state, checksum verification results, process identity, and OS-level telemetry. A checksum mismatch proves the data does not match the expected digest, yet does not by itself prove the disk is failing. An `AccessDeniedException` indicates the operation was denied, yet the root cause could be ACLs, parent directory traverse permissions, mount options, or OS-level file sharing locks.

This lesson explains how to distinguish data integrity failures, device/filesystem errors, and access errors in Java. It covers failure taxonomy, limitations of Java NIO exceptions, evidence collection procedures, classification examples, safe responses, metrics, alerts, and testing on real filesystems.

## 1. Three failure groups to distinguish

| Group | Typical symptoms | Critical evidence |
|---|---|---|
| Data error (data integrity) | Checksum mismatch, malformed record, invalid length, sequence gap, invalid authentication tag | Bytes read, expected digest, actual digest, record/offset, schema version, commit state |
| Device or filesystem error | I/O error, volume disconnected, read-only filesystem, out of space, quota, force failure | Exception/provider reason, `FileStore`, mount state, OS/device logs, repeated errors across multiple files |
| Access error | Access denied, cannot open file, cannot create/delete/rename | Process identity, owner, ACL/POSIX permissions, parent directory permissions, mount options, file sharing/locks |

This is a symptom-based classification used to choose the next investigation step. Root causes can overlap. For example, a device failure can cause read bytes to fail checksums; an access error can occur after service account or ACL changes; a volume mounted read-only can look like a write permission error.

## 2. Distinguishing symptoms from root causes

Never conclude root cause from a single exception:

- A checksum mismatch proves bytes do not match the stored digest, yet the cause could be media corruption, a wrong manifest, buggy write software, reading the wrong generation, or a mismatched key/codec.
- An `AccessDeniedException` proves the provider/OS denied the operation, yet does not isolate ACLs, ownership, share mode, or mount policy.
- An `IOException` during read/force indicates the I/O operation failed, yet is insufficient to conclude physical device failure.
- A `NoSuchFileException` indicates the path did not exist at check time; the cause could be misconfiguration, a cleanup race, an unmounted volume, or a deleted file.

Record two separate layers:

1. **Observed failure:** what the application has direct evidence of, such as checksum mismatch or `AccessDeniedException`.
2. **Root-cause hypothesis:** hypotheses such as disk failure, ACL change, software bug, or mount outage, requiring additional evidence.

Dashboards and incident reports should keep these two fields separate to avoid turning guesses into conclusions.

## 3. Classifying data errors

Data errors occur when read bytes or structures violate the format contract:

- CRC/SHA checksum mismatch.
- Record header has invalid magic or unsupported version.
- Negative length, out-of-bounds length, or length past EOF.
- Payload truncated mid-record.
- Gap in sequence or transaction chain.
- Missing or invalid commit marker.
- Unverifiable signature/HMAC/authentication tag.
- Missing required field or invariant violation.
- Index pointing to an out-of-segment offset or wrong generation.

Data errors can be detected even after a successful I/O read. Do not endlessly retry reading the same bytes hoping the checksum will fix itself. Preserve evidence, identify the generation/offset, and compare against an independent copy.

## 4. Normal EOF vs. truncated data

EOF is not always an error:

- Reading a stream to the end of a file where `read()` returns `-1` is normal termination.
- Reading a frame declaring length 4096 bytes and receiving only 3000 bytes is an incomplete/truncated record.
- An append-only journal may have an incomplete tail after a crash; the tail may be discarded only if the protocol determines it was uncommitted.
- Corruption inside the committed region must never be treated as an incomplete tail.

You must know how many bytes the parser expects and whether the record was committed. Do not classify every EOF as a device failure or every EOF as corruption.

## 5. Classifying device and filesystem errors

Signals that may relate to the volume, filesystem, or device:

- `IOException`/`FileSystemException` during open, read, write, or force.
- Provider reports out of space or quota exceeded.
- Filesystem switches to read-only.
- Volume unmounts, disconnects, or stops responding.
- OS logs record I/O errors, media errors, controller resets, or filesystem remounts.
- Multiple independent files on the same `FileStore` fail together within a short interval.
- Sudden I/O latency spikes, stalled requests, or `force` failures.

Some errors are reported via `FileSystemException` with an OS-dependent reason. Java NIO does not normalize all hardware and filesystem error codes into a portable taxonomy. Therefore, the application should log exception type, `file`, `otherFile`, and `reason` if present, then cross-check OS/provider telemetry.

## 6. Out of space and quota do not mean hardware failure

Cases that must be separated:

| Case | Interpretation |
|---|---|
| Filesystem out of data blocks | No space left to write contents |
| Out of inodes or metadata quota | Free bytes remain, yet new files cannot be created |
| User/project quota | Volume has space, yet service account's quota is exhausted |
| Container ephemeral-storage limit | Runtime enforces a separate limit |
| Read-only mount | Writes disallowed even when space remains |
| Device I/O failure | Device or I/O path cannot execute the operation |

Do not raise quotas or delete data simply upon seeing a generic “disk full” message. First verify the exact volume, user/project quota, inodes, and mount state.

## 7. Classifying access errors

Access errors can arise when:

- Process lacks file read permission.
- Process lacks write or append permission.
- Process lacks traverse permission on a parent directory.
- Process lacks permission to create a directory entry in the target directory.
- Process lacks permission to delete or rename a file.
- ACLs or ownership changed after deployment.
- Service runs under a different account than the one that created the data.
- JVM security provider or policy denies the operation.
- Windows share mode or open handles block replacement/deletion.

File permissions and directory permissions are distinct. A process may be able to read a file when knowing its name without permission to list the directory; it may be able to write to an existing file without permission to create a new file in the parent directory.

## 8. Parent directory permissions are often overlooked

To create a new file, a process normally needs write and traverse permissions on the parent directory. To delete or rename an entry, permissions on the containing directory can matter more than write permissions on the file's contents.

Example:

~~~text
/srv/app-data                 owner=storage, mode=0750
  /generations                owner=storage, mode=0750
    /gen-120                  owner=storage, mode=0750
      /manifest.json          owner=storage, mode=0640
~~~

If the service runs under a different user, it might be able to read a file or fail before reaching it, or fail to create a new generation. Inspect the entire directory chain from root down to the file, including ACLs, group membership, and traverse permissions.

## 9. Useful Java NIO exceptions

| Exception | Approximate meaning | Investigation path |
|---|---|---|
| AccessDeniedException | Operation denied | Process identity, ACL, parent permissions, mount/share policy |
| NoSuchFileException | Path does not exist | Path resolution, mount, cleanup race, deployment config |
| NotDirectoryException | Path component is not a directory | Layout or modified path |
| FileSystemLoopException | Symlink loop | Inspect symbolic links and paths |
| FileAlreadyExistsException | Target already exists | Transaction naming or race |
| DirectoryNotEmptyException | Directory still contains entries | Cleanup ordering and ownership |
| AtomicMoveNotSupportedException | Provider does not support requested atomic move | Filesystem/provider capability |
| FileSystemException | General filesystem error | Reason, OS logs, volume state |
| EOFException | Insufficient bytes while parser expects data | Record length, tail state, commit marker |
| ClosedChannelException | Channel already closed | Lifecycle and concurrency bugs |
| OverlappingFileLockException | Overlapping lock within same JVM | Local lock coordination |
| SecurityException | Policy/runtime denied operation | Security policy and provider |

These exceptions are not standardized hardware error codes. In particular, `FileSystemException` is a general class that can cover many different situations.

## 10. Why a generic IOException is insufficient for conclusions

`IOException` can appear when:

- The device returns a read/write error.
- The filesystem or network share is temporarily unreachable.
- A stream closes unexpectedly.
- The provider encounters an error resolving a path.
- An error occurs inside a wrapper or codec.
- A library throws `IOException` for its own logic error.

Never write a rule like `catch IOException => disk failure`. Preserve the cause chain, operation, path, and execution phase. Without supporting evidence, classify as `UNKNOWN` or `FILESYSTEM_OR_DEVICE_UNCONFIRMED`.

## 11. Classifying by operation phase

The same exception type carries different meanings depending on the operation:

| Phase | Question to answer |
|---|---|
| Resolve path | Is the path correct, mount present, and symlink valid? |
| Open | Are permissions and file handles granted? |
| Read | Did I/O complete? Are enough bytes present? |
| Parse | Do bytes match format, version, and length? |
| Verify | Do checksum/signature match? |
| Write | Was there a partial write or ENOSPC? |
| Force | Were data/metadata flush requests successful? |
| Publish | Did rename/pointer update succeed? Did the commit point change? |
| Cleanup | Was file deletion blocked by permissions, locks, or reader leases? |

Recording the phase separates pre-commit errors from post-commit errors. For instance, a `force` failure before publish leaves the candidate uncommitted; a cleanup error after publish does not mean the main transaction failed.

## 12. Commit state determines the response

For a write transaction:

~~~text
WRITE TEMP
   |
   v
FORCE TEMP
   |
   v
VERIFY TEMP
   |
   v
PUBLISH CURRENT / RENAME
   |
   v
VERIFY COMMIT POINT
   |
   v
CLEANUP OLD FILES
~~~

If failure occurs before publish, keep the active file and treat the candidate as uncommitted. If failure occurs after publish but before verification, the outcome may be unclear; re-read the commit point and recovery metadata before retrying. If failure occurs only during cleanup, never roll back a verified commit simply because deleting old files failed.

## 13. Never retry blindly when write outcome is unclear

A write or `force` may have partially or fully completed before throwing an exception. If the application resends a balance increment or record append without an operation ID, data can be duplicated.

Rules:

- Retry reads only when the error is recoverable and retrying does not mask an integrity failure.
- Write retries must carry a stable transaction/operation ID.
- After a `force` or publish error, re-read the journal, manifest, and `CURRENT` to determine commit state.
- Do not overwrite candidates or create new attempts until knowing whether the prior transaction committed.
- If commit state cannot be verified, enter recovery/maintenance instead of guessing.

## 14. Gathering evidence before making changes

On failure, record at minimum:

- Timestamp with timezone.
- Service instance, process ID, and service account.
- Operation ID, transaction ID, and generation.
- Operation phase: open/read/parse/verify/write/force/publish/cleanup.
- Resolved path and corresponding `FileStore`.
- Exception class, cause chain, message, and `FileSystemException` reason.
- Expected bytes, actual bytes, offset, and record ID if applicable.
- Expected checksum and actual checksum if verification failed.
- Commit state before/after the error.
- Retry count and outcome of each attempt.
- OS, filesystem/provider, and volume identity.

Never log payloads, secrets, encryption keys, or sensitive information. Digests, anonymized record IDs, and offsets may be logged for investigation.

## 15. Java: evidence-based failure classification

The following snippet separates identifiable cases from filesystem/device errors lacking sufficient evidence:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.NonReadableChannelException;
import java.nio.channels.NonWritableChannelException;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.AccessDeniedException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.FileSystemException;
import java.nio.file.FileSystemLoopException;
import java.nio.file.InvalidPathException;
import java.nio.file.NoSuchFileException;
import java.nio.file.NotDirectoryException;

final class StorageFailureClassifier {

    enum Kind {
        DATA_INTEGRITY,
        ACCESS,
        PATH_OR_CONFIGURATION,
        CONFLICT,
        CAPABILITY_OR_COORDINATION,
        FILESYSTEM_OR_DEVICE_UNCONFIRMED,
        IO_UNCLASSIFIED,
        UNKNOWN
    }

    static Kind classify(
            Throwable failure,
            boolean parserExpectedMoreBytes) {

        if (failure == null) {
            return Kind.UNKNOWN;
        }
        if (hasCause(failure, DataIntegrityException.class)
                || (parserExpectedMoreBytes
                    && hasCause(failure, EOFException.class))) {
            return Kind.DATA_INTEGRITY;
        }
        if (hasCause(failure, AccessDeniedException.class)
                || hasCause(failure, SecurityException.class)) {
            return Kind.ACCESS;
        }
        if (hasCause(failure, NoSuchFileException.class)
                || hasCause(failure, NotDirectoryException.class)
                || hasCause(failure, FileSystemLoopException.class)
                || hasCause(failure, InvalidPathException.class)) {
            return Kind.PATH_OR_CONFIGURATION;
        }
        if (hasCause(failure, FileAlreadyExistsException.class)
                || hasCause(failure, DirectoryNotEmptyException.class)) {
            return Kind.CONFLICT;
        }
        if (hasCause(failure, AtomicMoveNotSupportedException.class)
                || hasCause(failure, NonReadableChannelException.class)
                || hasCause(failure, NonWritableChannelException.class)
                || hasCause(failure, OverlappingFileLockException.class)) {
            return Kind.CAPABILITY_OR_COORDINATION;
        }
        if (hasCause(failure, FileSystemException.class)) {
            return Kind.FILESYSTEM_OR_DEVICE_UNCONFIRMED;
        }
        if (hasCause(failure, IOException.class)) {
            return Kind.IO_UNCLASSIFIED;
        }
        return Kind.UNKNOWN;
    }

    private static boolean hasCause(
            Throwable failure,
            Class<? extends Throwable> expectedType) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {
            if (expectedType.isInstance(current)) {
                return true;
            }
            if (current.getCause() == current) {
                break;
            }
        }
        return false;
    }

    static final class DataIntegrityException extends IOException {
        DataIntegrityException(String message) {
            super(message);
        }
    }
}
~~~

Java 17 or newer is required if adding the `record` in the diagnostics section below; this classifier uses exception APIs from Java NIO. The `parserExpectedMoreBytes` parameter should be enabled only when the parser has read a valid header and is awaiting mandatory payload bytes. EOF at the normal end of a stream is not a data error.

`FILESYSTEM_OR_DEVICE_UNCONFIRMED` intentionally avoids asserting hardware failure. Correlate `reason`, volume state, and OS telemetry before escalating to device failure.

## 16. Preserving cause chains and suppressed exceptions

Try-with-resources can attach channel-close errors as suppressed exceptions when another error has already occurred. When logging, preserve:

- Primary exception.
- Cause chain.
- Suppressed exceptions.
- Operation phase and transaction ID.

Never log only `getMessage()` and discard stack traces/causes. An outer `IOException` may wrap an `AccessDeniedException` or a specific provider error underneath.

## 17. Inspecting paths without mutating data

First determine:

- Is the configured path absolute or relative?
- What is the service's working directory?
- Where did the path normalize and resolve to?
- Which parent directory components exist?
- Are there unexpected symlinks or mount points?
- Does the path reside on the expected `FileStore`?

`Files.exists(path)` can return `false` when the JVM cannot determine existence due to permission or I/O errors. Therefore, `false` does not always mean the file definitely does not exist. `Files.isReadable`/`isWritable` are likewise point-in-time checks and do not guarantee subsequent operations will succeed.

Do not automatically create files or directories upon encountering `NoSuchFileException` without verifying it is a permitted directory to create. Auto-creating the wrong path can make a service write to the root filesystem or an empty directory when a mount is detached.

## 18. Inspecting FileStore and capacity

Java NIO can obtain the `FileStore` for an existing path:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

record FileStoreSnapshot(
        String name,
        String type,
        long totalBytes,
        long usableBytes,
        long unallocatedBytes) {
}

static FileStoreSnapshot inspectFileStore(Path existingPath)
        throws IOException {
    FileStore store = Files.getFileStore(existingPath);
    return new FileStoreSnapshot(
            store.name(),
            store.type(),
            store.getTotalSpace(),
            store.getUsableSpace(),
            store.getUnallocatedSpace());
}
~~~

`existingPath` must exist and lie on the volume being diagnosed. If the target file does not exist, use the nearest existing parent directory. If `getFileStore` or `getUsableSpace` also throws `IOException`, record that as an independent observation failure; do not substitute `0` and conclude the volume is full.

`getUsableSpace` is a snapshot and may not fully reflect container, user, or project quotas. Cross-check with platform metrics.

## 19. Checking access permissions

Verification steps:

1. Confirm the actual service account.
2. Confirm owner/group of the file and all parent directories.
3. Check read/write/execute or traverse permissions.
4. Check ACLs if supported by the filesystem.
5. Check read-only mount options.
6. Check file handles, locks, and share modes.
7. Compare against another path on the same volume that the service can access.

POSIX permissions are not available on all providers. Java provides `PosixFileAttributeView` and `AclFileAttributeView`; check view support before using them. Never assume a POSIX permission mask fully describes ACLs on Windows or network shares.

## 20. Example reading POSIX permissions conditionally

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;

static String readPosixMode(Path path) throws IOException {
    PosixFileAttributeView view = Files.getFileAttributeView(
            path, PosixFileAttributeView.class);
    if (view == null) {
        return "POSIX permissions are not supported by provider";
    }
    return PosixFilePermissions.toString(
            view.readAttributes().permissions());
}
~~~

Never use this check to automatically `chmod` or loosen permissions. If permissions are missing, fix owner/group/ACL within proper scope per administrative procedure; never apply overly broad permissions like `777` to make errors disappear.

## 21. Read-only filesystems vs. AccessDeniedException

Two scenarios can look alike:

- The process lacks write permission under ACLs.
- The filesystem is mounted read-only.

`AccessDeniedException` often suggests permissions or policy, though providers may use other exceptions for read-only mounts. Check mount state and OS/provider reasons. If all files on the volume fail writes and the OS reports read-only, it is likely a mount/filesystem state; if only one path is denied, inspect ACL/owner/parent directories.

Never remount a filesystem read-write after it switched read-only due to integrity errors before reading OS logs and identifying the cause. Some filesystems proactively remount read-only to protect data after errors.

## 22. Detecting device errors with independent evidence

A suspected I/O error should be cross-checked against:

- OS event logs or kernel logs showing device/media/controller errors.
- Whether the volume disconnected, reset, or remounted.
- Whether multiple independent files on the same device share the error.
- Whether a copy/replica on another device has a valid checksum.
- Whether re-reading yields identical bytes/digest.
- Whether the error affects one process or multiple processes.
- Whether the storage provider shows rising latency, timeouts, or error rates.

Do not run read/write stress tests on a production volume suspected of failing. Use approved diagnostic tools and prioritize preserving evidence before repairs.

## 23. Investigating checksum mismatches systematically

When a checksum fails:

1. Record generation, segment, record ID, offset, and expected digest.
2. Record actual digest from the bytes just read.
3. Verify whether the manifest/checkpoint digest itself is trustworthy.
4. Check version, encoding, compression, and encryption keys.
5. Read an independent copy or replica if available, without overwriting the failing source.
6. Compare bytes or digests from another source.
7. Cross-check OS/device logs and prior I/O errors.
8. Select restore/rebuild/quarantine per recovery policy.

If the replica has a valid digest while the primary does not, the fault lies in a specific stored copy or read path. If all copies hold identical bytes that differ from the expected digest, investigate the manifest/version/software pipeline before concluding media corruption.

## 24. Initial decision table

| Observation | Initial classification | First action |
|---|---|---|
| Checksum mismatch after read completes | Data integrity failure | Isolate artifact, preserve bytes, verify independent copy |
| Record length exceeds file size | Truncation/format failure | Inspect commit state and tail protocol |
| `AccessDeniedException` on open | Access failure suspected | Check service identity, ACLs, parent traversal |
| `NoSuchFileException` | Path/configuration or cleanup race | Verify path, mount, and ownership |
| `IOException` during force | Unclear I/O outcome | Inspect commit point, `FileStore`, and OS logs |
| `FileSystemException` with ENOSPC reason | Capacity/quota | Stop admission, check quota/inodes/free space |
| Volume switched read-only | Filesystem state | Reduce/stop writes, collect OS evidence |
| Multiple paths on same volume fail I/O | Device/filesystem failure suspected | Inspect volume and fail over per runbook |
| `AtomicMoveNotSupportedException` | Provider capability | Inspect filesystem and commit protocol |
| `OverlappingFileLockException` | Coordination bug | Inspect local mutexes and lock lifecycle |

This is a triage step, not a final conclusion. Update the classification as new evidence arrives.

## 25. Responding to data errors

When an integrity failure is detected:

- Stop using the failed-checksum artifact for business decisions.
- Preserve the file and metadata for investigation.
- Mark the generation/segment ineligible to serve.
- Read from a verified replica or backup if policy allows.
- Rebuild indexes only after source data is verified.
- Never alter manifest checksums to match corrupted bytes.
- Never skip corrupted records in the middle of a committed log.

If only an uncommitted tail was truncated, recovery may drop the tail per protocol. If corruption lies inside the committed region, stop or enter degraded mode per policy; do not assume subsequent entries remain trustworthy.

## 26. Responding to device/filesystem errors

When volume/device failure evidence exists:

1. Stop accepting new writes on the affected volume.
2. Determine which transactions committed and which have unknown outcomes.
3. Do not automatically delete staging, journals, or old files.
4. Collect OS/provider logs and volume metrics.
5. Fail over to a replica or standby volume per rehearsed runbooks.
6. Verify checksums after reading/copying from the alternate source.
7. Return the volume to service only after integrity and capacity checks pass.

Bounded retries can fit recognized transient errors, yet infinite retries or continued writes on a failing device can worsen damage and destroy evidence.

## 27. Responding to access errors

When an error is confirmed as access-related:

- Confirm the running service account.
- Inspect owner, group, ACLs, and permissions on every parent directory.
- Verify mount options and share modes.
- Apply the minimal required permissions.
- Re-test the specific operation: open, append, create, rename, or delete.
- Record permission changes and timestamps.

Never automatically change ownership or run broad `chmod` from within the application. The application may lack privileges and is not the right place to alter security policy.

## 28. Cleanup errors do not mean commit errors

A transaction can publish successfully yet fail old-file cleanup due to `AccessDeniedException` or a device error:

~~~text
candidate written and forced
        |
        v
CURRENT published and verified
        |
        v
delete old generation -> AccessDeniedException
~~~

In this situation, the new generation is committed; the leftover old generation consumes space but does not invalidate the new transaction. Record cleanup failures separately, retry per policy, and preserve the commit point.

Conversely, if an error occurs while publishing `CURRENT` and it is unknown whether the pointer changed, re-read the pointer and journal to determine state. Do not report transaction failure and blindly launch a new transaction with a different operation ID.

## 29. Liveness, readiness, and health checks

Health checks should distinguish:

- Liveness: process is alive and responds to basic checks.
- Readiness: service can perform required operations on current storage.
- Storage integrity: manifest/segments/checkpoints verified per policy.
- Capacity: volume has enough headroom for incoming operations.

Do not let a secondary backup or cleanup error fail liveness if the service can still serve data safely. Conversely, if `CURRENT` is unreadable or integrity is unverified, readiness must reflect degraded/not-ready per contract.

Health checks must not write arbitrary files into data directories. If testing write permission is required, use a designated health directory, uniquely named probe files, and controlled cleanup. Never delete or modify business files to test permissions.

## 30. Metrics to track

| Metric | Meaning |
|---|---|
| storage_read_failures_total | Read errors |
| storage_write_failures_total | Write errors |
| storage_force_failures_total | Force errors |
| storage_publish_failures_total | Commit/publish errors |
| storage_cleanup_failures_total | Cleanup errors |
| data_checksum_failures_total | Checksum mismatches |
| data_parse_failures_total | Record/manifest parse failures |
| data_truncation_failures_total | Missing bytes in required regions |
| access_denied_total | Denied operations |
| path_resolution_failures_total | Path/mount/configuration errors |
| filesystem_exception_total | Unclassified `FileSystemException`s |
| filesystem_usable_bytes | Usable capacity reported by provider for JVM |
| filesystem_read_only | Read-only state if platform provides it |
| storage_io_latency | Read/write/force latency |
| recovery_required_total | Number of times recovery was needed |

Label by volume ID, operation phase, exception class, and service instance. Avoid high-cardinality labels like full paths or transaction IDs in metrics; such details belong in controlled logs.

## 31. Structured diagnostic logs

An event might look like:

~~~json
{
  "event": "storage_operation_failed",
  "operation": "FORCE",
  "failureKind": "FILESYSTEM_OR_DEVICE_UNCONFIRMED",
  "exceptionClass": "java.nio.file.FileSystemException",
  "pathId": "data-volume-a",
  "generation": "gen-120",
  "transactionId": "tx-882",
  "phase": "BEFORE_PUBLISH",
  "commitState": "NOT_CONFIRMED",
  "retryable": false
}
~~~

Never put unfiltered exception messages into metric labels. Logs should carry correlation IDs and stack traces/causes where appropriate, stripping secrets, user data, and sensitive paths.

## 32. Alerts and operational thresholds

Alerts should factor in counts, rates, duration, and scope:

- Even a single checksum mismatch on committed data warrants a high-severity alert.
- Spikes in access denied after deployment suggest a wrong service account or ACLs.
- Multiple `FileSystemException`s on the same volume in a short time suggest a storage outage.
- Rising force latency can foreshadow I/O issues.
- Low usable space or near-exhausted inodes require reducing admission.
- Read-only mounts require halting writes and investigating.
- Persistent cleanup failures grow orphan bytes, though they are not necessarily commit failures.

Do not set a single threshold for all failures. Data integrity, access, and device failures have distinct impacts and need appropriate alert routing.

## 33. Avoiding side-effect-producing checks

Some diagnostic checks mutate state:

- Creating probe files in the data directory.
- Writing bytes into live files.
- Running `fsck` or repair tools on a mounted volume.
- Changing ACLs/ownership to retry.
- Deleting temporary files without verifying ownership.
- Remounting filesystems read-write.

Perform mutating operations only with an approved runbook and authorization. Initial diagnosis should favor read-only inspection, logs, and metrics. If a write probe is needed, use a dedicated path and safe cleanup protocol.

## 34. Testing failure classification

Unit tests for the classifier should cover:

- `DataIntegrityException` directly and wrapped inside `IOException`.
- `EOFException` when parser expects mandatory payload bytes.
- Normal EOF when a stream finishes.
- `AccessDeniedException`.
- `SecurityException`.
- `NoSuchFileException` and `NotDirectoryException`.
- `FileSystemLoopException`.
- `FileAlreadyExistsException`.
- `AtomicMoveNotSupportedException`.
- `OverlappingFileLockException`.
- `FileSystemException` without a reason.
- Generic `IOException`.
- Multi-level cause chains and suppressed exceptions.

Verify the classifier does not label generic `IOException` as a device failure. Verify it does not miss `AccessDeniedException` just because it subclasses `FileSystemException`.

## 35. Testing on real filesystems or isolated environments

Integration tests should simulate:

- Files truncated mid-record.
- Modified bytes causing checksum mismatch.
- Manifest pointing to the wrong generation.
- Revoked file permissions.
- Missing traverse permission on parent directories.
- Missing create or rename permissions.
- Read-only mounts.
- Full volumes or exceeded quotas.
- Inode exhaustion where the test environment supports it.
- Symlink loops or missing paths.
- Unsupported atomic move.
- Files held/locked by another process.
- Temporary network share disconnection.
- `force`/read returning I/O errors if supported by the test platform.

Never fill or unmount production volumes for testing. Use test volumes, container quotas, filesystem images, or provider-level fault injection.

## 36. Testing response correctness

Do not verify only that exceptions are classified properly. Verify the system responds correctly:

| Failure | Invariant to verify |
|---|---|
| Checksum mismatch | Do not serve bad artifact; do not rewrite expected digest |
| Corrupt committed record | Do not silently skip or truncate log |
| ENOSPC before publish | Old `CURRENT` remains valid |
| Unknown force outcome | Recovery determines commit state before retrying |
| Access denied during cleanup | Verified commit is preserved |
| Access denied during read | Readiness reflects inability to serve data |
| Read-only mount | Stop accepting writes |
| Device I/O error | Preserve evidence; failover includes verification |
| Missing path | Do not auto-create wrong directories outside policy |

## 37. Recommended triage procedure

When a storage operation fails:

1. Record operation ID, transaction ID, generation, and phase.
2. Preserve the exception, cause chain, and suppressed exceptions.
3. Identify observed failure: integrity, access, path, filesystem/device, conflict, or unknown.
4. Verify commit state before retrying or cleaning up.
5. Check path, service identity, and `FileStore`.
6. Check quotas, usable space, inodes, and read-only state if applicable.
7. Check ACL/owner/parent traversal when access symptoms appear.
8. Check OS/device logs when I/O symptoms appear.
9. For integrity failures, preserve the artifact and compare independent replicas/backups.
10. Choose a response per runbook; do not alter data before gathering evidence.
11. Record root-cause hypothesis separately from observed failure.
12. After remediation, run integrity checks and smoke tests before opening readiness.

## 38. Common mistakes

- **Labeling every `IOException` a disk failure:** `IOException` is too broad. Preserve causes and operation phases.
- **Labeling every `AccessDeniedException` an ACL mistake:** could be share modes, mount policies, or provider behavior.
- **Labeling checksum mismatch a dead disk:** inspect manifests, versions, codecs, keys, and replicas.
- **Treating `NoSuchFileException` as a permission error:** inspect paths, mounts, and cleanup races.
- **Retrying every error:** integrity and access failures rarely self-heal; write outcomes may be unclear.
- **Running broad `chmod` for a quick fix:** creates security holes and masks misconfigurations.
- **Auto-creating paths on missing files:** risks writing into an unmounted mount point.
- **Deleting temporary files on I/O errors:** risks destroying evidence or undetermined transactions.
- **Rolling back commits on cleanup failure:** cleanup and commit are separate phases.
- **Relying on `Files.exists`/`isReadable` as absolute proof:** they are snapshots and cannot distinguish all errors.
- **Looking only at application logs:** cross-check `FileStore`, OS, filesystem, and device telemetry.
- **Merging symptoms with root causes:** keep the two fields separate in incidents.

## 39. Recommended operational workflow

To distinguish errors in production:

1. Standardize operation phases and failure categories in the storage layer.
2. Log exception class, cause chain, path ID, volume ID, and commit state.
3. Separate data-integrity validation from I/O operations.
4. Use checksum/record validation to detect corrupted bytes.
5. Use `FileStore` and platform telemetry to monitor volumes/capacity.
6. Inspect service identity, owner, ACLs, and parent directory permissions on access failures.
7. Never infer device failure from a generic `IOException`.
8. Never infer ACL failure solely from a single `AccessDeniedException`.
9. Halt writes when a read-only volume or device error is confirmed.
10. Preserve failed artifacts for investigation; restore from verified independent sources when needed.
11. Retry writes using a stable operation ID after determining commit state.
12. Open readiness only after storage and served data pass verification.

## Conclusion

Distinguishing data errors, device/filesystem errors, and access errors requires combined evidence rather than a single exception or message. Checksums, framing, and semantic validation identify integrity failures; `FileStore`, provider reasons, and OS/device telemetry guide volume error investigation; service identity, ACLs, and parent directory permissions identify access failures. Generic `IOException`s must remain unclassified until additional data is gathered. Before retrying, rolling back, or cleaning up, always verify commit state to avoid duplicating changes or destroying evidence. When the cause is uncertain, record observed failures and root-cause hypotheses separately, preserve data, and choose a conservative response.
