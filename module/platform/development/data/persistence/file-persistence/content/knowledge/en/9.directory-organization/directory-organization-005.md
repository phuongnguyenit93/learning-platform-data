# Designing a Manifest File for a Data Generation

When an application stores many records across multiple files, simply knowing which directory holds the data is not enough. After an update or backup, the application needs to know exactly which set of files belongs to the same data state, how large each file is, which schema created it, and whether it remains intact. A **manifest** solves this by describing the contents of a data generation.

In this lesson, a **data generation** is a dataset created and published as a single unit. The manifest records the generation identifier, format version, creation timestamp, and the list of member files with verification metadata. The application uses the manifest to verify data, select the active generation, restore state, or clean up old generations.

Manifest design is part of durable file-based storage architecture in Java. It must coordinate with `Path`, `Files`, record formats, atomic writes, data synchronization, inter-process locking, integrity verification, and backups. A partially written manifest or one pointing to nonexistent files can render an entire generation unusable.

After this lesson, learners will be able to:

- Explain the role of manifests and generations in a file-based data store.
- Design directory structures and versioned manifest schemas.
- Describe member files using relative paths, sizes, and checksums.
- Create and publish generations in a crash-recoverable sequence.
- Read and verify manifests and check the integrity of member files.
- Handle incomplete generations, old generations, and unsafe path errors.
- Design retention and backup policies without accidentally deleting data still in use.

## 1. What Problems Do Manifests and Generations Solve?

Suppose an application stores each customer record in a JSON file. After many updates, the directory may hold thousands of files. A backup job needs to know exactly which files belong to the same point-in-time snapshot. If the application merely walks the directory during backup, another process may be adding, deleting, or replacing files concurrently. The result can be a mixture of pre-update and post-update state.

A manifest provides an intentional catalog:

- The generation has its own ID.
- The manifest lists the files belonging to that generation.
- Each entry has a relative path and verification metadata.
- The manifest has its own format version so readers know how to interpret it.
- A control pointer such as CURRENT identifies the published generation.

For example, instead of treating the entire records directory as the current state, the application builds immutable generations:

    file-store/
      CURRENT
      LOCK
      staging/
      generations/
        gen-000041/
          manifest.json
          records/
            customer-001.json
            customer-002.json
        gen-000042/
          manifest.json
          records/
            customer-001.json
            customer-002.json
            customer-003.json

CURRENT points to the active generation. Each published generation is never modified in place; the next update creates a new generation. Readers using an older generation can continue reading its files while writers prepare the new generation.

### 1.1. A Generation Is a Logical Unit

A generation does not have to map to a single directory in every design, but it needs a clear logical boundary. In this lesson's examples, a generation is a directory containing the manifest and all data files the manifest describes.

The sample generation is treated as a **full snapshot**: the manifest lists every file needed to read that generation independently. With this type, parentGenerationId (if present) only records provenance or lineage; it does not mean readers must fetch additional payloads from a parent generation. If an incremental/delta model is chosen, the manifest must explicitly describe the parent generation, changes, and tombstones representing deleted files; readers must merge the generation chain according to fixed rules. Never mix full snapshots and deltas in the same format without a distinguishing kind or version field.

### 1.2. The Manifest Is Not Record Data

The manifest describes the generation; member files hold business data. Do not embed all record payloads inside the manifest if the goal is managing a multi-file store. The manifest should stay small enough to read quickly, validate, and store alongside the generation.

Nor does the manifest guarantee durability on its own. It is useful only when files are fully written, synced as required, verified, and published in a safe sequence.

## 2. Responsibilities of a Manifest

A well-designed manifest should support these tasks:

| Responsibility | Required Information | Purpose |
| --- | --- | --- |
| Generation identification | Generation ID, generation kind | Identify the dataset |
| Compatibility | Manifest format version, data schema version | Select the proper reader |
| Inventory | List of paths, file count, total bytes | Know what the generation contains |
| Integrity verification | Size and checksum per file | Detect missing or corrupted data |
| Provenance | Creation time, parent generation if any | Investigation and recovery |
| Publication | CURRENT pointer or commit record | Select a completed generation |
| Maintenance | Retention metadata or creator source | Plan backups and cleanup |

Not every field is mandatory in every system. Select fields based on actual operational and recovery workflows. Core fields like ID, versions, file list, sizes, and checksums generally carry high value.

## 3. Organizing Directories by Generation

A reference structure:

    file-store/
      CURRENT
      LOCK
      staging/
        gen-000043.tmp/
      generations/
        gen-000041/
          manifest.json
          records/
            customer-001.json
        gen-000042/
          manifest.json
          records/
            customer-001.json
            customer-002.json
      backups/

Meaning:

- CURRENT is a small pointer to the published generation.
- LOCK is a file used to coordinate writers or readers under a locking policy.
- staging holds generations currently under construction, not yet considered active data.
- generations holds generations whose construction is complete.
- backups holds copies managed under backup policy; not necessarily on the same device as the primary store.

Each generation has its own directory:

    generations/
      gen-000042/
        manifest.json
        records/
        indexes/

manifest.json describes the data files and indexes belonging to that generation. The manifest should not list itself as a payload entry, as that creates a self-referential cycle when computing the manifest's checksum. If verifying the manifest is needed, the CURRENT pointer can store the checksum of the manifest file itself.

### 3.1. Naming Generations

Generation IDs must be unique and never reused. You can use UUIDs, monotonically increasing sequence numbers, or identifiers combining timestamp and random entropy. Do not use second-precision timestamps alone because two creations can fall in the same second.

The ID should be a safe single name segment with bounded length and no path separators. For example:

- gen-000042
- gen-20261209-7f3a9c
- UUID form 8f6c...

Never take an arbitrary external string directly as a generation directory name. Validate against an allowed character set.

### 3.2. Paths in the Manifest Are Relative Paths

The manifest should record paths relative to the generation root directory, for example:

    records/customer-001.json

Never record machine-specific absolute paths from the generating host such as D:\... or /var/lib/.... Absolute paths tie the manifest to a specific machine and hinder moving the store or restoring backups into another environment.

Relative path rules should be consistent:

- Use `/` in manifest strings for a portable representation.
- Disallow absolute paths.
- Disallow segments consisting of two consecutive dots.
- Disallow empty paths or paths consisting solely of separators.
- Normalize separators and detect duplicate paths.
- Explicitly define whether symbolic links are permitted; for typical data stores, reject them.

On read, convert relative paths to a `Path` for the current platform and verify they remain inside the generation root directory.

## 4. Designing the Manifest Schema

A manifest schema should have two separate version layers:

- manifestFormatVersion: structural version of the manifest itself.
- dataSchemaVersion: format version of the contents of the data files.

These two versions serve different purposes. You can change how the manifest is represented without altering record contents; conversely, record schemas can be upgraded while the manifest structure remains unchanged.

### 4.1. JSON Manifest Example

    {
      "manifestFormat": "file-store-generation",
      "manifestFormatVersion": 1,
      "generationId": "gen-000042",
      "kind": "FULL",
      "createdAt": "2026-12-09T03:00:00Z",
      "dataSchemaVersion": 3,
      "parentGenerationId": "gen-000041",
      "fileCount": 2,
      "totalBytes": 1842,
      "files": [
        {
          "path": "records/customer-001.json",
          "sizeBytes": 912,
          "sha256": "..."
        },
        {
          "path": "records/customer-002.json",
          "sizeBytes": 930,
          "sha256": "..."
        }
      ]
    }

The sha256 values in the example are abbreviated for readability; an actual manifest must store all 64 hex characters of SHA-256. Paths should be sorted lexicographically before serialization so output is deterministic and easy to compare.

### 4.2. Field Definitions

| Field | Type | Meaning |
| --- | --- | --- |
| manifestFormat | String | Identifies the document type |
| manifestFormatVersion | Integer | Manifest structural version |
| generationId | String | Unique ID of the generation |
| kind | Enum/String | FULL or another defined generation type |
| createdAt | UTC Timestamp | Creation time of the manifest |
| dataSchemaVersion | Integer | Schema version of member data |
| parentGenerationId | String/null | Source or parent generation if applicable |
| fileCount | Integer | Number of data entries |
| totalBytes | Integer | Total byte size of entries |
| files | Array | List of member files |

Each element in files should minimally contain:

- path: relative path within the generation.
- sizeBytes: exact size of the file.
- sha256: checksum of file content.

Additional fields like mediaType, recordCount, contentVersion, or file role can be added if operational tasks need them. Avoid putting easily derived fields into the manifest if they add maintenance cost without aiding any decisions.

### 4.3. fileCount and totalBytes

fileCount must equal the number of entries in files. totalBytes must equal the sum of sizeBytes across entries. Readers should recompute and compare these rather than trusting aggregate values.

When summing sizes, use overflow-checked arithmetic:

    totalBytes = Math.addExact(totalBytes, entry.sizeBytes());

If the sum exceeds the `long` range, reject the manifest. Never allow addition to overflow to a negative number and continue verification.

### 4.4. Do Not Embed the Manifest's Checksum Inside the Manifest Itself

If a manifest contains the checksum of its own full byte sequence, changing the checksum alters the bytes being hashed. That creates a self-referential loop.

A simpler approach is:

1. Serialize the manifest to bytes using a deterministic rule.
2. Compute SHA-256 over those exact bytes.
3. Write the checksum into the CURRENT pointer alongside the generation ID.

Thus, the pointer verifies the manifest without the manifest needing to contain its own checksum.

## 5. Choosing Serialization Formats and Rules

JSON is easy to inspect visually and convenient for operational tooling. However, Java SE has no built-in standard JSON API. The application must choose a project-managed JSON library or another well-specified format.

If using JSON:

- Write UTF-8.
- Do not emit duplicate keys.
- Preserve deterministic entry ordering.
- Use a consistent timestamp format, usually ISO-8601 UTC.
- Bound manifest size and entry counts when reading.
- Specify how unknown fields and unsupported versions are handled.

If the manifest checksum is stored in CURRENT, compute the checksum over the exact bytes written. Do not parse and re-serialize to compute the checksum, because whitespace, field order, or string escaping can change.

For manifests that must be signed or compared byte-for-byte across systems, define a concrete canonical serialization rule. Simply sorting the files list is insufficient if the serializer can alter field ordering, number formatting, or string escaping.

### 5.1. Java Data Model

The manifest can be modeled using records:

    public record FileEntry(
        String path,
        long sizeBytes,
        String sha256
    ) {}

    public record GenerationManifest(
        String manifestFormat,
        int manifestFormatVersion,
        String generationId,
        String kind,
        Instant createdAt,
        int dataSchemaVersion,
        String parentGenerationId,
        long fileCount,
        long totalBytes,
        List<FileEntry> files
    ) {}

This is a Java data model, not a serializer. When using Jackson or a similar library, configure and test how it maps `Instant`, records, and unknown fields. Do not assume Java reads/writes JSON automatically just from declaring a record.

## 6. Generating a Manifest from a Generation

A generation should be built from a well-defined dataset. Never traverse a continuously mutating directory and treat the result as a consistent snapshot. Build the generation in isolated staging where the writer controls all files before publication.

General workflow:

1. Generate a new generation ID and dedicated staging directory.
2. Write data files into staging following the defined structure.
3. Close and sync each file per durability requirements.
4. Compute file size and SHA-256 from each file's final content.
5. Sort the entry list by canonical path.
6. Compute fileCount and totalBytes.
7. Serialize the manifest and write it into staging.
8. Sync the manifest, then read back and verify the generation.
9. Publish the generation directory and update the current pointer.

### 6.1. Creating the Staging Directory

The staging directory should live on the same filesystem as the target generations directory if atomic rename is required. The staging name must be unique so two writers do not overwrite each other.

    Path storeRoot = configuredRoot.toAbsolutePath().normalize();
    Path stagingRoot = storeRoot.resolve("staging");
    Path generationsRoot = storeRoot.resolve("generations");

    Files.createDirectories(stagingRoot);
    Files.createDirectories(generationsRoot);

    String generationId = "gen-" + UUID.randomUUID();
    Path stagingGeneration = stagingRoot.resolve(generationId + ".tmp");
    Files.createDirectory(stagingGeneration);

createDirectory fails if the name already exists, preventing reuse of staging from a previous run. On startup, recovery tasks can handle old staging directories according to age and lock policies.

### 6.2. Writing Individual Files and Syncing Content

When writing critical files, use `FileChannel` to invoke `force(true)` after writing completes:

    try (FileChannel channel = FileChannel.open(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        OutputStream out = Channels.newOutputStream(channel);
        writeRecordBytes(out, record);
        out.flush();
        channel.force(true);
    }

In this example, do not close the wrapper `OutputStream` separately before calling `force`, because closing the wrapper closes the channel. The channel is closed by try-with-resources after syncing.

force(true) requests synchronizing file content and metadata within system capabilities. Actual guarantees depend on the provider, OS, filesystem, and hardware. Syncing file contents does not automatically sync parent directory metadata.

### 6.3. Computing SHA-256 and Size

JDK `MessageDigest` can compute SHA-256:

    static String sha256(Path file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }

        try (InputStream in = Files.newInputStream(file);
             DigestInputStream digestIn = new DigestInputStream(in, digest)) {
            byte[] buffer = new byte[64 * 1024];
            while (digestIn.read(buffer) != -1) {
                // DigestInputStream updates the digest as bytes are read.
            }
        }

        return HexFormat.of().formatHex(digest.digest());
    }

This snippet uses `HexFormat` from Java 17. On older Java versions, convert the digest byte array to a hex string with a helper method.

Relevant imports for the method above:

    import java.io.IOException;
    import java.io.InputStream;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.security.DigestInputStream;
    import java.security.MessageDigest;
    import java.security.NoSuchAlgorithmException;
    import java.util.HexFormat;

After a file is closed and no longer modified, read its size with `Files.size(file)` and its checksum with the helper above. If writers can still modify the file after hashing, the manifest risks describing a different version than the actual content. Thus, a generation should be immutable once data writing finishes.

### 6.4. Creating Entries from Relative Paths

When walking staging to build the manifest, include only valid data files:

- Skip manifest.json since the manifest is not a payload.
- Skip temporary files, lock files, and operational markers.
- Reject symbolic links if generation policy forbids them.
- Do not add directories to the files list if the schema describes only files.
- Normalize paths to `/` form and detect duplicates.

Do not rely on the filesystem's default listing order. Sort entries by path so manifests remain deterministic and easy to diff.

## 7. Publishing a Generation Safely

Finishing file creation does not make a generation the active state. An explicit publish/commit step is needed so readers see only complete generations.

A reference workflow:

1. Writer holds an exclusive lock per store policy.
2. Create all data inside staging/<generation>.tmp.
3. Sync all data files.
4. Write the final manifest and sync the manifest.
5. Re-verify the manifest and member files.
6. Move the staging directory to generations/<generationId>.
7. Write pointer CURRENT.tmp containing generation ID and manifest checksum.
8. Sync CURRENT.tmp, then replace CURRENT using an atomic rename if supported.
9. Sync parent directory metadata when supported by the platform and required for power-loss durability.
10. Release the lock.

Readers use only the generation pointed to by CURRENT. A directory inside staging or an unreferenced generation directory must never automatically be treated as active.

### 7.1. Atomic Renames and Same-Filesystem Placement

`Files.move(source, target, StandardCopyOption.ATOMIC_MOVE)` requests an atomic move per provider capabilities. Keeping staging on the same filesystem as the target increases the likelihood that atomic rename is supported.

Not every provider supports `ATOMIC_MOVE`. If `AtomicMoveNotSupportedException` is thrown, never silently treat copy-then-delete as equivalent. Policy can:

- Abort publish and keep the previous generation active.
- Use an alternative commit mechanism designed and tested for that platform.
- Accept a fallback only if readers can identify incomplete generations and never mistakenly point to them.

If updating CURRENT is non-atomic, readers may observe truncated contents or a half-written pointer. Therefore, atomic replacement of the pointer is a core design requirement.

### 7.2. Contents of the CURRENT Pointer

CURRENT can use a tiny text format rather than containing the full manifest:

    gen-000042
    7d2f...64-hex-characters...

The first line is the generation ID; the second line is the full SHA-256 of the bytes in `manifest.json`. When reading, validate syntax, checksum length, and characters of the generation ID before constructing paths.

The pointer is not the sole source of data verification. Readers must also read the manifest, verify `generationId` matches the pointer, and verify the manifest checksum.

### 7.3. Syncing Directory Metadata

`FileChannel.force(true)` on a file requests syncing the file's own contents and metadata. To improve durability of directory entry creation/renames across power loss, some systems require syncing the parent directory as well. Java does not provide a guaranteed portable way to open and force a directory across all platforms.

If strict power-loss durability is required, test the exact behavior of the deployment OS, filesystem, and hardware. Do not claim a workflow is fully power-loss safe solely because `force(true)` was called on data files.

## 8. Writer Locking and Inter-Process Consistency

Two writers concurrently creating generations or replacing CURRENT can cause lost updates or inconsistent state. A writer coordination rule is required.

File locks can be used:

    try (FileChannel lockChannel = FileChannel.open(
            storeRoot.resolve("LOCK"),
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {
        publishGeneration();
    }

Java file locks typically wrap OS locking mechanisms and may be advisory. All writers must follow the same protocol. Handle `OverlappingFileLockException`, `IOException`, timeouts, and shared filesystem behavior. Do not assume all network storage or providers support inter-process locks identically.

Readers can read CURRENT without locking if the pointer is replaced atomically and published generations are immutable. However, retention must not delete an old generation while readers are still using it. Shared locks/leases, open handles, or a minimum retention duration based on reader duration can be used. The mechanism must work across processes if the application is multi-process.

## 9. Reading and Verifying the Manifest

Readers should not trust a manifest merely because the file exists. The manifest might be truncated, altered, from an unsupported version, or contain dangerous paths.

Reading sequence should be:

1. Read CURRENT once and parse the generation ID and manifest checksum.
2. Validate generation ID syntax before constructing paths.
3. Locate the corresponding generation directory.
4. Read manifest bytes, compute SHA-256, and compare with the checksum in CURRENT.
5. Parse the manifest under a supported `manifestFormatVersion`.
6. Verify `generationId`, `kind`, and schema versions are valid.
7. Check `fileCount`, `totalBytes`, absence of duplicate paths, and validity of all sizes.
8. For each entry, verify the path stays within the generation root, the object type is a regular file, and size and SHA-256 match.
9. Expose the generation to the business layer only once the verification policy is satisfied.

For very large stores, manifest verification and full payload verification can be split into two levels:

- **Fast check:** manifest checksum, structure, entry count, paths, and basic metadata.
- **Full check:** read every file and recompute content checksums.

Important backup or restore tasks should perform a full check before publishing restored data.

### 9.1. Validating Relative Paths

An entry like `../../outside/secret.txt` must not escape the generation root. Normalize and inspect components:

    Path generationRoot = generationDirectory
        .toRealPath();
    Path relative = Path.of(entry.path());

    if (relative.isAbsolute()) {
        throw new IOException("Manifest contains an absolute path");
    }

    Path resolved = generationRoot.resolve(relative).normalize();
    if (!resolved.startsWith(generationRoot)) {
        throw new IOException("Path escapes generation");
    }

Lexical checks must be paired with a symbolic link policy. If a parent directory inside the generation is allowed to be a symbolic link, it could point outside even after normalization. `NOFOLLOW_LINKS` applies only to the final path entry in a check call; it does not prevent symbolic links in parent components. A simpler design rejects backslashes, `.` or `..` segments, and checks each component from the generation root to ensure no symbolic links exist.

### 9.2. Checking for Duplicate Paths

A manifest should never list the same path twice. Readers must detect duplicates after normalization. If the store may move between case-sensitive and case-insensitive systems, enforce portable naming rules and check for case-folded collisions as well.

Do not check only raw string duplicates. Forms like `records/./a.json` and `records/a.json` resolve to the same target after normalization. Canonical path rules must be applied before comparison.

### 9.3. Verifying Checksums and Sizes

File size detects missing or truncated files; SHA-256 detects content differing from what the manifest recorded. Both should be checked:

    if (Files.size(file) != entry.sizeBytes()) {
        throw new IOException("Size mismatch: " + entry.path());
    }

    if (!sha256(file).equalsIgnoreCase(entry.sha256())) {
        throw new IOException("Checksum mismatch: " + entry.path());
    }

Checksums detect unintended data corruption, but do not prove authenticity if an attacker can modify files, manifests, and CURRENT together. If tamper resistance is required, use HMAC with a protected secret key or digital signatures, managing keys outside the modifiable data area.

## 10. Crash Recovery

Generations can be in various states when the application restarts after a failure:

| Location / State | Interpretation | Action |
| --- | --- | --- |
| Directory in staging without a complete manifest | Generation build interrupted | Do not read as active data; keep or clean up per policy |
| Complete generation not referenced by CURRENT | Built but not yet published | Do not activate automatically unless recovery rules specify |
| CURRENT points to a valid generation | Published generation | Safe to open after policy verification |
| CURRENT corrupted or manifest checksum mismatch | Pointer or metadata corrupted | Halt writes, locate last known good generation or restore from backup |
| Referenced generation missing payloads | Incomplete or corrupted data | Do not report success; enter recovery workflow |

### 10.1. Do Not Blindly Pick the Latest Directory

If CURRENT is corrupted, choosing the directory with the highest timestamp or lexicographical name does not guarantee it is a committed generation. The newest generation may have been partially written or unverified.

Recovery policies should rely on commit evidence:

- An older CURRENT pointer saved safely.
- A journal/commit record with checksums and clear ordering.
- A verified backup.
- An operator-specified recovery action.

If no valid generation can be determined, the application should fail and preserve data for investigation rather than guessing.

### 10.2. Orphan Generations

A complete generation not referenced by CURRENT can occur if a process stops after moving the generation directory but before updating the pointer. This is an orphan generation.

It does not have to be deleted immediately. Keep it for a period for inspection, comparison, or controlled recovery. Clean up only after confirming no readers or backups reference it and it falls outside retention rules.

### 10.3. Stale Staging Directories

Staging directories can remain after an abrupt process termination. The recovery task should:

1. Confirm no writer holds the lock.
2. Inspect the age and state of the staging directory.
3. Check whether the generation has a complete manifest.
4. Retain, move to quarantine, or delete according to policy.

Do not delete all staging directories immediately on startup if another process could be actively building a generation.

## 11. Retention, Backup, and Restore

Manifests determine which generation contains which files, but retention must consider active references and readers.

A retention policy might retain:

- The current generation.
- A few prior generations for rollback.
- Generations marked as backup checkpoints.
- Generations actively used by readers or referenced by a backup job.

Before deleting a generation, verify it is no longer referenced by CURRENT, leases, readers, or backup jobs. If a generation is the parent in a delta chain, it cannot be deleted until child generations are compacted or a new base exists.

### 11.1. Backing Up Manifests Together with Data

A backup copying only `manifest.json` without payloads does not produce a restorable backup. Back up all files listed in the manifest while preserving relative directory structure.

A copy of the manifest can accompany the backup for verification after transfer to another device. During restore:

1. Extract or copy into a new staging directory.
2. Verify paths do not escape the restore directory.
3. Verify sizes and checksums of all payloads.
4. Verify manifest version and data schema version are supported.
5. Publish the restored generation via the defined commit mechanism.

Never replace CURRENT until the entire restored generation meets required verification levels.

### 11.2. Checksums Do Not Replace Backups

Checksums only detect mismatches. They cannot restore lost bytes. Recovery requires another copy, a prior generation, or a reproducible data source.

Backups should reside on an independent device or failure domain if protection against disk failure, host loss, or full-filesystem corruption is required. Test backups periodically by performing actual test restores rather than merely checking that backup files exist.

## 12. Java Example: Verifying a Manifest Entry

The following snippet illustrates core steps when verifying a file entry. It assumes `FileEntry` has been parsed from the manifest and the generation root has been resolved:

    static Path resolveAndVerify(
            Path generationDirectory,
            FileEntry entry) throws IOException {

        Path root = generationDirectory.toRealPath();
        if (entry.path() == null || entry.path().isBlank()
                || entry.path().contains("\\")) {
            throw new IOException("Non-canonical manifest path");
        }
        if (entry.sizeBytes() < 0 || entry.sha256() == null
                || !entry.sha256().matches("[0-9a-fA-F]{64}")) {
            throw new IOException("Invalid entry metadata");
        }

        Path relative = Path.of(entry.path());

        if (relative.isAbsolute()) {
            throw new IOException("Path must be relative");
        }

        if (relative.getRoot() != null) {
            throw new IOException("Path has an invalid root");
        }
        Path current = root;
        for (Path part : relative) {
            String name = part.toString();
            if (name.equals(".") || name.equals("..")) {
                throw new IOException("Path contains invalid segment");
            }
            current = current.resolve(part);
            if (Files.isSymbolicLink(current)) {
                throw new IOException("Symbolic links are not allowed");
            }
        }

        Path file = root.resolve(relative).normalize();
        if (!file.startsWith(root)) {
            throw new IOException("Path escapes generation");
        }

        if (Files.isSymbolicLink(file)
                || !Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Entry is not a regular file");
        }

        if (Files.size(file) != entry.sizeBytes()) {
            throw new IOException("Size mismatch: " + entry.path());
        }

        String actualHash = sha256(file);
        if (!MessageDigest.isEqual(
                actualHash.getBytes(StandardCharsets.US_ASCII),
                entry.sha256().toLowerCase(Locale.ROOT)
                    .getBytes(StandardCharsets.US_ASCII))) {
            throw new IOException("Checksum mismatch: " + entry.path());
        }

        return file;
    }

Relevant imports:

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.security.MessageDigest;
    import java.util.Locale;

This method must be extended if the system needs protection against another process swapping symbolic links or files between validation and opening. In environments where untrusted actors can write into a generation, enforce directory permissions and use safe open primitives supported by the platform; checking paths before opening later does not eliminate all race conditions.

## 13. Constraints and Design Decisions to Document Explicitly

Before putting manifests into production, document these decisions:

- Is a generation a full snapshot or a delta?
- Is a generation immutable after publication?
- What separator and canonicalization rules do manifest paths follow?
- Are symbolic links allowed?
- Which checksum algorithm is used and what failure classes does it protect against?
- How are manifest versions and data schema versions upgraded?
- How is CURRENT replaced atomically on each target platform?
- How do writer locks behave across multiple processes and network filesystems?
- How are readers protected against retention deleting active generations?
- How does recovery handle staging directories and orphan generations?
- How many generations are retained and in which failure domain are backups stored?

These decisions belong in the storage specification. Documenting only the JSON schema without specifying commit, locking, and recovery protocols is insufficient to guarantee a consistent generation.

## 14. Key Principles to Remember

- A manifest describes a generation; payloads remain in member files.
- A full-snapshot generation should be self-contained and immutable once published.
- Use unique, non-reusable generation IDs.
- Store relative, canonical paths and forbid escaping the generation root.
- Separate `manifestFormatVersion` from `dataSchemaVersion`.
- Record size and SHA-256 for each payload; recompute during verification.
- Never embed a manifest's own checksum inside itself; store the manifest checksum in CURRENT.
- Write data to staging, sync, build the manifest, verify, and only then publish.
- Use locks to coordinate writers and never delete generations actively used by readers.
- Read only a verified CURRENT pointer; never pick the newest directory blindly if the pointer is corrupted.
- Retain or handle staging and orphan generations in a controlled manner after failures.
- Backups must include both the manifest and every payload it references.
- Checksums detect discrepancies but do not replace backups or tamper-proof signatures.
- Test crash/recovery, restore, and retention procedures on the target filesystem.

A clearly designed manifest lets the application know exactly which generation is published and which files belong to it. When combined with staging, checksums, writer locks, a commit pointer, and recovery procedures, a file store can be updated and backed up generation by generation while preserving verifiability and data recoverability.
