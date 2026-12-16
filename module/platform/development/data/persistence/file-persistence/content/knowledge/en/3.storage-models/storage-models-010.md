# Designing Versioning, Verification, and Recovery Policies

A file-based persistence system must answer three questions before data is trusted: **which version is this, is the data still intact, and what should happen if the previous write was interrupted?** If an application simply overwrites an active file in place, a mid-write crash can leave partially written content. Without version info and verification, the program also struggles to distinguish old data, new data, and corrupted data.

Versioning, verification, and recovery policies turn isolated file operations into a controllable storage workflow. In Java, this workflow combines `Path`, `Files`, `FileChannel`, record framing, checksums, atomic moves, inter-process locking, and backups.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module. Examples use APIs available in Java 11 and later. Snippets illustrate method bodies; declare the checked exceptions shown or handle them per your application's policy.

## Objectives

After this lesson, you will be able to:

- Distinguish format versions, data versions, and backup versions.
- Design generation naming, manifests, and retention rules for older data copies.
- Verify sizes, checksums, structure, and business invariants before accepting data.
- Organize writing data into new generations and publishing the active version through controlled operations.
- Build a startup workflow to detect incomplete records, choose a valid copy, and recover.
- Design backups, retention, and restore testing suited to data criticality.

## 1. Three Types of Versions to Distinguish

The word "version" is often used with multiple meanings. Merging them into a single number makes it difficult to upgrade formats while preserving data history.

| Version Type | Question Answered | Example |
|---|---|---|
| Format/schema version | Which structure encodes the bytes in the file? | `formatVersion: 2` adds a `currency` field to records. |
| Data version (generation/revision) | Which sequential state of application data is this? | `generation: 42` is the 42nd published data snapshot. |
| Backup version | Under which backup run or retention policy was this copy created? | `backupId: backup-2026-12-09T010000Z`. |

Format version changes when byte layout or interpretation rules change. Generation increments when business state updates, even when the format stays unchanged. Backups follow their own creation schedule and retention window; a backup may hold an older generation yet remain a valuable recovery source.

For example, an application can read `formatVersion: 1`, convert data to schema version 2, and write generation 43. Generation 42 remains old data usable for rollback if conversion or verification of the new generation fails.

## 2. Choosing a Version Storage Policy

A versioning policy defines how the application creates, publishes, retains, and retires data states.

### Overwriting In Place

The application opens an active file and modifies contents directly. This is simple and space-efficient, but high-risk if the process stops mid-write: the beginning may already contain new data while the remainder still holds old data or remains unwritten. Without a journal, backup, or recovery copy, prior state can be lost.

Only use in-place overwriting when the format has its own recovery mechanism, data is regenerable, or the risk level is explicitly accepted. For critical data, create a new generation and publish it after verification.

### Immutable Snapshots by Generation

Each update creates a newly named dataset, such as:

```text
data/
  generations/
    generation-000041/
      records.dat
      manifest.json
    generation-000042/
      records.dat
      manifest.json
  CURRENT
```

Once published, a generation's contents are treated as immutable. To update, the application creates the next generation. The `CURRENT` file holds the active generation identifier. Readers read `CURRENT` once, then read files within that generation; thus they avoid reading half from an old generation and half from a new generation.

Immutable snapshots simplify verification and rollback, though they require storage for multiple copies. A retention policy is needed to specify how many generations to keep, how long to keep them, and when old generations can be deleted.

### Change Journals or Logs

Instead of creating a full snapshot after every update, the application can append events or change records to a journal. On startup, the program reads the latest snapshot and replays subsequent events. This reduces full-rewrite costs, though it requires sequence numbers, duplicate-replay prevention, checkpoints, and handling a final record truncated by a crash.

Journals fit well when changes are frequent and full snapshots are too expensive. The journal format must define record boundaries and how committed records are identified; seeing that a line or group of bytes exists is insufficient to conclude a record is complete.

### Choosing a Policy by Requirements

| Data Characteristics | Typically Suitable Policy |
|---|---|
| Small, easily regenerable data | Write temporary file and replace active file. |
| Critical, moderate-sized data | Immutable snapshots by generation, manifest, and backups. |
| Continuously changing data, long history | Sequenced journal combined with periodic snapshots. |
| Data needing rollback or auditing | Retain multiple immutable generations and timestamp/source metadata. |

No single retention number fits every system. Weigh storage capacity, update frequency, recovery time requirements, audit needs, and maximum acceptable data loss.

## 3. Manifest Describing a Generation

A manifest is application-managed metadata describing a generation's contents. It can contain these fields:

```json
{
  "formatVersion": 2,
  "generation": 42,
  "payload": "records.dat",
  "byteLength": 18432,
  "sha256": "base64-encoded-digest",
  "createdAt": "2026-12-09T01:00:00Z"
}
```

Field meanings:

- `formatVersion`: content structure version used for decoding.
- `generation`: sequence number of the created data state.
- `payload`: filename of the data file belonging to this generation.
- `byteLength`: expected byte size to detect truncated or wrong files.
- `sha256`: SHA-256 digest of the entire payload.
- `createdAt`: snapshot creation timestamp, helpful for operations and auditing.

Manifests must be validated like untrusted input. Never directly join an arbitrary path taken from a manifest and read files outside the generation directory. Restrict payload names by defined rules, rejecting absolute paths, `..` segments, and symbolic links unless storage policy permits them.

If the manifest is separate from the payload, both files must be published under a consistent protocol. A new manifest referencing an unfinished payload can cause startup failure. Immutable generation design solves this: finalize payload and manifest first, then switch `CURRENT` to the new generation.

## 4. Integrity Verification

Verification should be layered, as each check catches a different class of errors.

| Verification Layer | Detects | Does Not Prove |
|---|---|---|
| Byte size | Truncated files, unexpected size mismatches | Whether internal bytes hold valid content. |
| Checksum/hash | Byte changes relative to reference digest | Who created the data or whether the digest is trustworthy. |
| Format validation | Invalid headers, versions, fields, or record boundaries | Whether business data makes sense. |
| Business invariant validation | States violating application rules | Authenticity of data origin. |
| MAC/digital signature | Tampering when keys/certificates are properly protected | Business correctness of signed data. |

### Computing SHA-256 Over Actual Bytes

Java provides `MessageDigest` for computing hashes. Streaming bounds memory usage for large payloads:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

String sha256Base64(Path path)
        throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[8192];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return Base64.getEncoder().encodeToString(digest.digest());
}
```

This example assumes the payload is not modified while hashing. Ensure this by hashing only immutable generations, or using locks/protocols to prevent other writers from modifying the file during verification.

### Checking Size and Digest

When reading a manifest, check size first, then compute the digest and compare against the expected value:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;

void verifyPayload(Path payload, long expectedLength, String expectedDigest)
        throws IOException, NoSuchAlgorithmException {
    long actualLength = Files.size(payload);
    if (actualLength != expectedLength) {
        throw new IOException("Payload length mismatch");
    }

    byte[] expected = Base64.getDecoder().decode(expectedDigest);
    byte[] actual = Base64.getDecoder().decode(sha256Base64(payload));
    if (!MessageDigest.isEqual(expected, actual)) {
        throw new IOException("Payload checksum mismatch");
    }
}
```

`sha256Base64` is the method from the previous example. In production code, handle malformed Base64 strings, check expected digest length, and record the faulty generation. `MessageDigest.isEqual` is suitable for comparing digest bytes and avoids careless custom comparison loops.

A hash is only trustworthy when the reference digest is protected. If someone able to alter the payload can also alter the manifest, they can replace both to form a matching pair. For data requiring protection against intentional tampering, use HMAC with a secret key or digital signatures, while properly protecting and rotating keys.

### Structural and Business Validation

Even after size and checksum pass, the program must still parse the payload. For example:

- Header contains a supported magic number and format version.
- Field lengths are non-negative and within resource limits.
- Records are not truncated midway; record count matches header if declared by the format.
- Identifiers are unique if business rules require uniqueness.
- References to other records exist.
- Status values, dates, and monetary amounts satisfy domain rules.

Never accept a file merely because its checksum matches. Checksums confirm bytes match a reference value, whereas parsers and validators confirm data can be understood and used by the application.

## 5. Writing a New Generation and Publishing the Active Version

A safe workflow separates two tasks: **creating new data** and **publishing new data**. Readers only use the generation indicated by `CURRENT`; writers never edit a generation actively used by readers.

A reference sequence:

1. Acquire an inter-process writer lock so only one writer publishes a generation at a time.
2. Pick the next generation number and create a unique staging directory on the same filesystem as the generation directory.
3. Write the payload to staging; finish writing all bytes and call `FileChannel.force(true)` when durability requires syncing file content and metadata.
4. Compute size and SHA-256 from the written payload; create a manifest holding format version, generation, payload name, and digest.
5. Write the manifest, force manifest data, and re-verify payload and manifest.
6. Move staging into a finalized generation via a provider-appropriate move operation. Never publish incomplete staging to readers.
7. Write the new generation identifier to a temporary `CURRENT` file, force it, and replace `CURRENT` with an atomic move if supported by the filesystem.
8. Only after publishing succeeds, report completion and apply retention to older generations.

`FileChannel.force(true)` requests flushing file contents and metadata to the storage device per Java/provider contracts. This increases durability, though not all filesystems, disk controllers, or devices offer identical guarantees after power loss. Syncing directory entries after creation/rename also lacks a complete portable API in Java NIO.2. When strict durability is required, evaluate the deployment platform and run real failure tests.

### Writing All Bytes via FileChannel

`FileChannel.write` may write fewer bytes than remain in the buffer. Therefore, loop until the buffer is completely consumed:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeAndForce(Path path, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }
}
```

`CREATE_NEW` prevents accidentally overwriting an existing staging file. Staging names should be unique per attempt. On failure, record status and clean up staging only after confirming no other writer is using it.

### Publishing CURRENT via Atomic Move

After a generation is finalized and verified, the application can write a temporary pointer and rename it:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publishCurrent(Path root, String generationName) throws IOException {
    Path current = root.resolve("CURRENT");
    Path temporary = Files.createTempFile(root, "CURRENT-", ".tmp");

    try {
        byte[] bytes = (generationName + "\n")
                .getBytes(java.nio.charset.StandardCharsets.UTF_8);
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temporary, current,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException e) {
        // If atomic publish is mandatory, fail for recovery.
        // Do not fall back to regular move in this example.
        throw e;
    } finally {
        Files.deleteIfExists(temporary);
    }
}
```

This is a condensed example: production code must validate that `generationName` is strictly a valid generation name, confirm the generation exists, and confirm it passed validation. The temporary pointer file is forced before moving; syncing directory entries after moving remains platform-dependent. With `ATOMIC_MOVE`, behavior when the target already exists is implementation-dependent; `REPLACE_EXISTING` does not give identical replacement guarantees across all providers. Test on the target filesystem and define how to handle unsupported atomic moves.

Never place staging and destination on two different filesystems if atomic move is needed. Moving across filesystems can fail or degrade into copy-then-delete, losing atomicity.

## 6. Crash Recovery

Recovery is the workflow of reading persisted state, identifying a valid generation, and bringing the application to a consistent state. It must be designed upfront, not tacked on as a `catch` block when errors appear.

### Startup Recovery Sequence

A startup workflow can proceed as follows:

1. Acquire a recovery lock or writer lock to prevent two processes from modifying state concurrently during startup.
2. Read `CURRENT`; validate generation name syntax and reject invalid paths.
3. Read the manifest of the referenced generation; verify generation ID, format version, payload name, and size.
4. Recompute digest, parse payload structure, and check business invariants.
5. If all steps pass, adopt this generation as active state.
6. If the active generation is corrupted or missing, try prior finalized generations in descending order with the exact same verification suite.
7. If a valid copy is found, republish the pointer using the safe workflow and log a recovery event.
8. If no valid copy exists, transition the application to a controlled error state; restore from backup or trigger data regeneration per policy.

Scan and select only generations with complete manifests, valid names, and confirmed publication/completion per convention. Never pick a staging directory merely because its name carries the highest generation number. A new generation may have written a payload without ever committing.

### Possible States After a Crash

| Stopping Point | Possible Remaining State | Recovery Action |
|---|---|---|
| Before creating staging | Only current generation remains | Continue using current generation. |
| While writing payload | Staging missing bytes or lacks manifest | Ignore staging; clean up after confirming no active writer. |
| After writing payload, before writing manifest | Orphan payload in staging | Do not publish; clean up or quarantine for diagnostics. |
| After finalizing generation, before updating CURRENT | Complete new generation not yet selected | Continue using old CURRENT; optionally keep new generation to retry or clean per policy. |
| While updating CURRENT | CURRENT may be old or new depending on filesystem and durability level | Read pointer, verify referenced generation, fall back if invalid. |
| After CURRENT points to new generation | New generation published per workflow | Verify and use new generation; retain prior copy for rollback. |

The table above describes application logic. Actual post-power-loss state also depends on file forcing, directory syncing, device caches, and the filesystem. Atomic renames prevent observing a half-written pointer where supported by the provider, but do not automatically ensure all directory metadata is durable across power loss.

### Journals Need Commit Boundaries

When using a journal, each record should have a sequence number and a way to detect complete boundaries. A format might look like:

```text
recordLength | sequenceNumber | payload | checksum
recordLength | sequenceNumber | payload | checksum
...
```

At startup, read sequentially, verifying length, checksum, and sequence number. If the end of the file is truncated mid-record, stop at the last complete record and handle the tail per policy: truncate, quarantine, or require recovery. Never skip errors in the middle of the journal, as doing so can lose changes on which subsequent records depend.

Periodic checkpoints write a snapshot at sequence number N. On recovery, load the snapshot and replay only journal records with sequence numbers greater than N. Snapshots and checkpoints must be published consistently; if a checkpoint points to a deleted journal or the journal no longer retains the required replay range, recovered state will be missing data.

## 7. Rollback and Format Upgrades

Rollback switches active state back to a previously verified generation. It helps when a new generation causes business bugs or a new application release misinterprets data.

A safe rollback procedure:

1. Stop or lock writers to prevent concurrent updates.
2. Select an older generation that passed full verification.
3. Confirm the current application version can read that generation's format version.
4. Republish `CURRENT` pointing to the older generation via atomic publish.
5. Write an audit log recording prior generation, target generation, reason, and rollback timestamp.
6. Resume writes only after deciding how subsequent generation numbers will be assigned.

Do not delete the faulty generation immediately if needed for investigation. Quarantine it and record its checksum, manifest, and error details for analysis.

### Schema Upgrades by Creating a New Generation

When changing data structures, read the old generation with a compatible reader, convert each record, and write into a new generation. Only after verifying record counts, identity keys, checksums, and invariants do you publish the new generation. Retain the old generation for the configured rollback window.

Before upgrading, define a compatibility matrix:

| Reader | Old Format | New Format |
|---|---|---|
| Old application | Can read | May be unable to read |
| New application | Should support during transition if rollback is needed | Reads/writes per new schema |

If the new application cannot read the old format, rollback may require running the older application version alongside the older data. Never delete old data right after migrating merely because the new program started up once.

## 8. Backups and Retention Policies

Generations and backups solve different problems. Generations support updates and rollbacks inside an active store. Backups protect against hardware loss, filesystem corruption, accidental deletion, widespread software bugs, or incidents affecting the entire data directory.

A backup policy should specify:

- **Scope**: payloads, manifests, pointers, journals, configuration needed for decoding, plus keys/certificates under separate protection procedures.
- **Frequency**: by time, generation count, or change threshold.
- **Retention**: count of short-term copies, daily/weekly/monthly copies, and mandatory retention duration.
- **Location**: copies stored off the primary filesystem or device to reduce single-domain failure risk.
- **Encryption and access control**: protect sensitive data, encryption keys, and backup read/write permissions.
- **Verification**: verify checksums after copying and test decoding/re-reading.
- **Restoration**: documented restore ordering, target times, and responsible owners.

Never treat creating a backup file as finished. Backups must be periodically tested by restoring into an isolated test directory and verifying manifests, checksums, record counts, and business invariants. An untested backup may have missing files, wrong permissions, missing keys, or undecodable data.

### Retention Must Never Delete In-Use Generations

Before deleting an old generation, verify it is no longer referenced by `CURRENT` and no reader is actively using it. For long-running readers, use locks, leases, reference counts, or a sufficiently long retention window. Deleting immediately after swapping the pointer can cause a reader that read the old `CURRENT` but has not yet opened the payload to hit file-not-found errors.

Backup files should have separate lifecycles and deletion permissions. Never let a retention job delete the last valid backup simply because the active generation moved to a newer version.

## 9. Multi-Process Coordination

Two writers picking the next generation concurrently or swapping `CURRENT` concurrently can produce duplicate generations, overwritten pointers, or lost updates. Inter-process locking is required around generation allocation and state publication.

A simple rule is that every writer must:

1. Acquire a stable lock file in the data directory.
2. Re-read `CURRENT` after acquiring the lock—never reuse values read before locking.
3. Choose the next generation from the latest state.
4. Write and verify the new generation.
5. Publish `CURRENT`.
6. Release the lock upon completion.

Java's `FileLock` can support this protocol, though lock support and behavior on network filesystems must be tested. All processes must obey the same convention. Never delete and recreate a lock file while processes may hold locks on it; a filename can resolve to a different underlying file object after deletion and recreation.

Readers can avoid holding writer locks if generations are immutable. A reader reads the pointer once and keeps that generation name for the duration of its read session. If retention could delete a generation while a reader uses it, add reader leases/locks or a sufficiently long retention window.

## 10. Logging, Monitoring, and Recovery Operations

When corrupted data is detected, logs must contain enough details for operators to know which action the application took. Log:

- Requested generation and actually loaded generation.
- Format version and relative payload path.
- Expected/actual sizes and checksum outcomes.
- Failed validation layer: header, parse, sequence, checksum, or business invariants.
- Action taken: skipped staging, fell back to older generation, restored backup, quarantined data, or halted startup.
- Timestamp, application version, and incident ID for correlation.

Never log sensitive contents or secret keys. When checksums or manifests are invalid, preserve necessary evidence in compliance with system security and privacy policies.

Useful operational metrics include recovery time, skipped generation count, fallback count, latest backup age, restore-drill outcomes, and space consumed by generations/backups. Alert when backups are overdue or no valid fallback generation remains.

## 11. Common Design Mistakes

### Keeping Only a Single Copy

Overwriting the sole copy lets a logic bug or crash destroy the last known state. Retain at least one previously verified generation if data cannot be easily regenerated.

### Checking Only Checksums

A matching checksum does not guarantee a supported schema or valid business data. Combine format checks, resource bounds, and data invariants.

### Picking the Highest-Numbered Generation in the Directory

The highest-numbered directory may be staging or an uncommitted write. Use `CURRENT` as the publication point and fall back only to verified complete generations.

### Publishing the Pointer Before Data Completes

If `CURRENT` points to a payload still being written, readers can observe partial data. Finish writing, force, and verify the generation before publishing.

### Deleting Old Copies Immediately When a New Copy Arrives

This removes rollback capability and can break active readers. Retention must account for readers, backups, and recovery windows.

### Assuming Atomic Move Means Durability

Atomic move describes rename atomicity as supported by the provider. It does not replace `force`, directory metadata sync, backups, or power-loss testing.

### Untested Backups

A backup copy can lack manifests, have wrong permissions, miss keys, or hold corrupted bytes. Periodically test-restore and verify contents using the exact same validation workflow as live data.

## 12. Testing Versioning and Recovery Policies

Build a repeatable test suite using temporary directories and sample data with known checksums.

1. Create the first generation, write its manifest, compute its digest, and publish `CURRENT`.
2. Re-read the generation and verify size, digest, format version, and record count.
3. Create a new generation but intentionally stop before publishing the pointer; confirm readers still use the old generation.
4. Create a truncated payload, flip one byte, or tamper with the manifest; confirm validators catch the errors.
5. Point the pointer at a generation missing its payload; confirm startup falls back per policy.
6. Create a journal with a truncated final record; confirm replay stops at the last complete record.
7. Simulate two concurrent writers; confirm locking prevents duplicate generation numbers and lost updates.
8. Run retention cleanup on old generations while a reader is active; confirm the reader loses no data.
9. Create a backup, restore into another directory, and compare checksums, record counts, and invariants.
10. Simulate a schema upgrade, mid-way failure, and rollback to the previous generation.

For realistic crash testing, add deliberate stop points after every write, force, move, and publish step. Restart the application from each state to verify recovery. In-process exception tests alone do not fully simulate power loss or kernel crashes; distinguish which failure tiers the product commits to surviving.

## 13. Design Principles to Remember

- Separate `formatVersion`, `generation`, and backup versions because they have distinct lifecycles.
- Prefer immutable generations for critical data; publish only after payload and manifest are complete and verified.
- Combine size checks, checksums, structural validation, and business invariants.
- Use digests to detect corruption; use HMAC/signatures when origin authentication and tamper resistance are required.
- Write all bytes, force per durability requirements, and understand atomic move limits on the actual provider.
- During recovery, choose only finalized generations that passed validation; never blindly pick the highest-numbered directory.
- Retain generations and backups under clear retention policies; never delete the last recoverable copy.
- Test crashes, rollbacks, schema upgrades, writer contention, and backup restores as part of storage quality.

## Practice Exercise

Design a `generations/` directory with at least three snapshots. Each snapshot contains `records.dat` and `manifest.json`; the manifest stores format version, generation, byte length, SHA-256, and creation timestamp. Write a Java program that creates a new generation, forces the payload, writes and verifies the manifest, and updates `CURRENT`.

Next, implement startup recovery: read `CURRENT`, verify the payload, and fall back to the prior valid generation if needed. Create failure cases by truncating payloads, flipping bytes, altering checksums, and leaving incomplete staging directories. Log the selected generation along with the recovery reason.

Finally, create a backup outside the active data directory, restore it into a new directory, and run the same verification suite. Try upgrading the format version by creating a new generation, then roll back to the old generation and verify the application still reads data under the compatibility policy.
