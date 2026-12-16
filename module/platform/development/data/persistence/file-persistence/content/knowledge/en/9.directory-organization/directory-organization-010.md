# Checking Consistency Between Manifests and Actual Files

In a file-based data store, a manifest describes the files belonging to a dataset or a published generation. It can record relative paths, object IDs, data types, sizes, checksums, format versions, and relationships among files. Over time, the manifest and filesystem can drift apart: the manifest points to a missing file, a file is truncated or altered, a new unregistered file appears, or files from multiple generations get mixed together.

Consistency checking is the process of reconciling **what the manifest declares** against **what actually exists and is readable on the filesystem**. Checks must distinguish missing files, extra files, size mismatches, checksum mismatches, unsafe paths, malformed records, and data from other generations. Detecting a discrepancy does not authorize automatically deleting or editing files; a separate recovery policy is needed to avoid losing valid data.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage with Java `Path`, `Files`, record formats, directory organization, atomic writes, integrity control, crash recovery, and backups. Examples use Java 11 or later. Manifest parsers and business-format validators are application-provided components.

## Objectives

After this lesson, you will be able to:

- Explain the role of manifests and determine how authoritative a manifest is.
- Reconcile expected file lists against actual filesystem inventories.
- Detect missing files, orphaned files, duplicate paths, size mismatches, and checksum mismatches.
- Validate schema versions, generations, record counts, and cross-file references.
- Traverse directory trees safely with Java NIO.2.
- Prevent path traversal and handle symbolic links per policy.
- Run checks against a consistent snapshot to avoid false positives from active writers.
- Design discrepancy reports and auditable reconcile/repair workflows.
- Test crashes, backup/restore, and manifest-to-data mismatches.

## 1. What Does a Manifest Describe?

A manifest is metadata describing a set of files managed as a unit. Depending on architecture, a manifest can serve as an inventory, a generation descriptor, a publication point, or a contract between writers and readers.

Example of a simple manifest:

```json
{
  "manifestVersion": 1,
  "dataset": "customers",
  "generation": 42,
  "files": [
    {
      "id": "C-1001",
      "path": "records/C-1001.json",
      "formatVersion": 2,
      "size": 184,
      "sha256": "a4f1..."
    },
    {
      "id": "C-1002",
      "path": "records/C-1002.json",
      "formatVersion": 2,
      "size": 201,
      "sha256": "b9c2..."
    }
  ]
}
```

Common meaningful fields:

- `manifestVersion`: structural version of the manifest itself.
- `dataset`: name of the dataset managed by the manifest.
- `generation`: published data version.
- `id`: logical identifier of the object.
- `path`: relative path beneath the data root.
- `formatVersion`: content format version of the file.
- `size`: expected size in bytes.
- `sha256`: digest used to detect content modification or corruption.

Real manifests may also include `recordCount`, `createdAt`, `sourceGeneration`, `indexVersion`, `previousGeneration`, `operationId`, `partition`, `mediaType`, or dependency lists. Add fields only with clear rules for how they are produced, validated, and evolved across schema versions.

### Manifests Are Not Automatically Business Data Sources

A manifest is typically authoritative metadata about the **published file set** and **their versions**, yet it does not necessarily hold business data itself. If the manifest declares a customer with ID `C-1001` whose record file is lost, the manifest cannot reconstruct the customer's contents.

The architecture must explicitly define:

- Which files are source data.
- Whether the manifest is an inventory derived from sources or the commit record publishing a generation.
- Which components can be rebuilt.
- When manifest and filesystem disagree, which side guides recovery and what evidence is required.

Never blindly choose "the manifest is always right" or "the filesystem is always right." A manifest can be half-written, stale, or corrupted; the filesystem can hold orphans, externally altered files, or missing data from storage failures.

## 2. Consistency Dimensions to Check

A thorough check does more than call `Files.exists()` on each path. There are multiple consistency layers:

| Check Layer | Question | Example Discrepancy |
|---|---|---|
| Manifest structure | Can the manifest be parsed and does it match the schema? | Missing `generation`, `files` is not an array, unsupported version. |
| Uniqueness | Are paths or object IDs duplicated? | Two entries both point to `records/C-1001.json`. |
| Existence | Does every entry have a corresponding file? | Manifest references `C-1002.json`, which is missing. |
| Object type | Is the path a regular file per policy? | Path is a directory or symbolic link. |
| Size | Does the byte count match? | Manifest states 184 bytes, actual file has 120 bytes. |
| Content | Does the checksum or hash match? | File altered by one byte or truncated during write. |
| Format | Are header, schema, version, and record count valid? | Unsupported `formatVersion` or truncated record. |
| Generation | Do files belong to the same generation? | Manifest is generation 42, file header reports generation 41. |
| References | Do related files exist and match IDs? | Index points to a nonexistent record. |
| Reverse inventory | Are managed files present that are absent from the manifest? | Orphan file left after crash or manual copy. |

Report each category distinctly. Codes such as `MISSING_FILE`, `UNEXPECTED_FILE`, `SIZE_MISMATCH`, `CHECKSUM_MISMATCH`, `UNSUPPORTED_FORMAT`, and `GENERATION_MISMATCH` tell operators the appropriate recovery step.

## 3. Defining the Inventory Scope

Before scanning the filesystem, define the exact root and file set managed by the manifest. Avoid scanning the entire application directory and flagging every undeclared file as an error.

Example:

```text
data/
  manifests/
    customers-g42.json
  generations/
    customers-g42/
      records/
      attachments/
      indexes/
  staging/
  quarantine/
  locks/
  logs/
```

In this layout, manifest `customers-g42.json` manages only contents inside `generations/customers-g42/`. Files in `staging/`, `quarantine/`, `locks/`, and `logs/` have separate lifecycles and should not be flagged as generation orphans.

Rules to state explicitly:

- Which root is scanned and which roots are excluded.
- Which extensions belong to the dataset.
- Whether temporary files are ignored or reported separately.
- Which subdirectories are managed partitions.
- Whether symbolic links are allowed.
- Whether manifest files and lock files sit inside or outside the inventory.

Compare inventory strictly within the defined scope. Otherwise, valid operational logs or backup files can be misclassified as orphans.

## 4. Two-Way Reconciliation: Expected vs. Actual

Checking can be modeled as comparing two sets:

- `expected`: paths declared by the manifest.
- `actual`: files actually found inside the managed data area.

Basic set comparisons:

| Set | Meaning |
|---|---|
| `expected ∩ actual` | Present in both manifest and filesystem; proceed to check size, hash, and format. |
| `expected - actual` | Missing files (referenced by manifest but absent on filesystem). |
| `actual - expected` | Files unreferenced by manifest; could be orphans or out-of-scope files. |

Example:

```text
Manifest expected:  A.json, B.json, C.json
Filesystem actual:  A.json, C.json, D.json

Basic match:        A.json, C.json
Missing:            B.json
Undeclared:         D.json
```

Do not automatically delete `D.json`. It could be newly written data awaiting publication, a file needing registration into the manifest, or a leftover file from an earlier generation. Determine its state and ownership before modifying anything.

## 5. Reading and Validating the Manifest Schema

Before accessing listed files, validate the manifest itself:

- Is the manifest file size within bounds?
- Does encoding match convention, e.g., UTF-8?
- Is `manifestVersion` supported?
- Is `generation` valid and within range?
- Is the `files` list within entry-count limits?
- Are all required fields present with correct types?
- Are paths unique after normalization?
- Are IDs unique under dataset rules?
- Are sizes non-negative and within bounds?
- Do checksums have valid length and hex format?

Enforce manifest size and entry limits to prevent malformed data from causing excessive allocations. If the manifest is invalid, do not blindly follow its paths. Preserve the file for investigation and locate another valid generation or backup per recovery policy.

## 6. Manifest Paths Must Be Safe

Manifests should store relative paths beneath a configured root, never machine-dependent absolute paths. For example:

```text
records/C-1001.json
attachments/2026/12/file-001.bin
```

When resolving paths, reject absolute paths, `..` segments, empty paths, and any normalized path escaping the root.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path resolveManagedPath(Path root, String relativeName) throws IOException {
    if (relativeName == null || relativeName.isBlank()) {
        throw new IOException("Manifest path is empty");
    }

    Path relative = Path.of(relativeName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new IOException("Absolute paths are not allowed in manifest");
    }

    for (Path part : relative) {
        String segment = part.toString();
        if (segment.equals("..") || segment.equals(".")) {
            throw new IOException("Path traversal segment is not allowed");
        }
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path resolved = normalizedRoot.resolve(relative).normalize();
    if (!resolved.startsWith(normalizedRoot)) {
        throw new IOException("Manifest path escapes managed root");
    }

    Path current = normalizedRoot;
    for (Path part : relative) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in managed paths");
        }
    }
    return resolved;
}
```

This checks path syntax and walks components for symlinks. Still, if another actor can swap entries concurrently, restrict parent directory write permissions so entries cannot be replaced between validation and read.

### Why Store Relative Paths?

Absolute paths like `D:\\app\\data\\records\\A.json` tie the manifest to one machine and one drive. When restoring to another host, the root changes. Relative paths preserve logical structure and let the application resolve beneath the new root.

Separator conventions in manifests should be standardized—for example `/`—and converted to `Path` via the current provider. Never concatenate paths with OS-specific separator strings.

## 7. Checking File Existence and Object Type

After resolving a path safely, verify the file per policy:

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

boolean isManagedRegularFile(Path path) {
    return !Files.isSymbolicLink(path)
            && Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS);
}
```

`Files.exists(path)` returns `false` even when existence cannot be determined due to access errors; it does not distinguish all failure reasons. For accurate reporting, use `readAttributes` and handle `NoSuchFileException`, `AccessDeniedException`, or `IOException` separately.

Avoid default `Files.isRegularFile(path)` when policy requires not following symbolic links. Pass `LinkOption.NOFOLLOW_LINKS` to inspect the target entry itself. If symbolic links are permitted, define strict target rules and confirm resolved targets remain inside a safe root.

Besides regular files, manifests may describe partition directories or special files by design. Check the expected object type per entry rather than applying a single condition to every entry.

## 8. Checking Sizes and Checksums

Size is an inexpensive check that catches truncated or abnormally altered files:

```java
long actualSize = Files.size(path);
if (actualSize != entry.expectedSize()) {
    reportSizeMismatch(path, entry.expectedSize(), actualSize);
}
```

Matching size does not prove valid content. A single byte can flip while size stays constant. Checksums such as SHA-256 catch content changes:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

String sha256(Path path) throws IOException, NoSuchAlgorithmException {
    MessageDigest digest = MessageDigest.getInstance("SHA-256");
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return toHex(digest.digest());
}

String toHex(byte[] bytes) {
    StringBuilder result = new StringBuilder(bytes.length * 2);
    for (byte value : bytes) {
        result.append(String.format("%02x", value & 0xff));
    }
    return result.toString();
}
```

`toHex` converts bytes to lowercase hex strings. When comparing, normalize case or compare raw digest bytes after decoding hex. Never compute hashes by loading entire files into a `byte[]`; streaming with a fixed buffer scales to large files.

### Checksums Do Not Prove Origin

If an attacker can alter both manifests and payloads, they can replace payloads and recompute manifest checksums. SHA-256 detects accidental corruption or drift against a trusted manifest, but does not authenticate origin. When defending against deliberate tampering, use HMACs or digital signatures and protect keys or root manifests in a separate trust domain.

## 9. Checking In-File Format and Generation

A file may exist, match size, and match its manifest checksum while still being unusable if the manifest was built from bad content or incompatible schemas. Validators should check:

- Magic number and format version.
- Header length, record count, and offsets.
- Length prefixes are non-negative, within bounds, and free of overflow.
- Final record is not truncated.
- Record-level checksums if supported by the format.
- Embedded ID matches the manifest ID.
- Embedded header generation matches the manifest generation.
- Referenced attachments/indexes exist with valid types.

For example, the manifest declares generation `42`, yet a record file header specifies generation `41`. That is a `GENERATION_MISMATCH` even when the checksum matches perfectly—a file from an older snapshot may have been copied into the new generation by mistake.

For large files, avoid loading everything onto the heap. Read headers, scan records via buffers, and stream checksums. Validation rules must match the parser used during normal application reads.

## 10. Two-Way Checking in Java

A checker typically runs in two phases:

1. Walk the manifest, verifying each entry has a matching file with valid contents.
2. Walk the managed data area, finding actual files unreferenced by the manifest.

The example below uses application-provided models and codecs. It demonstrates path validation, file type checking, size/checksum checks, and orphan detection. The manifest is stored outside `managedRoot` so scanning actual files does not treat the manifest itself as unexpected data.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.security.NoSuchAlgorithmException;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Stream;

final class ManifestEntry {
    private final String id;
    private final String relativePath;
    private final long size;
    private final String sha256;

    ManifestEntry(String id, String relativePath, long size, String sha256) {
        this.id = id;
        this.relativePath = relativePath;
        this.size = size;
        this.sha256 = sha256;
    }

    String id() { return id; }
    String relativePath() { return relativePath; }
    long size() { return size; }
    String sha256() { return sha256; }
}

final class Manifest {
    private final long generation;
    private final List<ManifestEntry> entries;

    Manifest(long generation, List<ManifestEntry> entries) {
        this.generation = generation;
        this.entries = entries;
    }

    long generation() { return generation; }
    List<ManifestEntry> entries() { return entries; }
}

interface ManifestCodec {
    Manifest read(Path manifestPath) throws IOException;
}

void checkManifest(Path manifestPath, Path managedRoot,
                   ManifestCodec codec) throws IOException,
                   NoSuchAlgorithmException {
    Manifest manifest = codec.read(manifestPath);
    Path root = managedRoot.toRealPath();
    Set<String> expected = new HashSet<>();
    Set<String> ids = new HashSet<>();

    for (ManifestEntry entry : manifest.entries()) {
        if (!ids.add(entry.id())) {
            report("DUPLICATE_ID", entry.id());
        }

        Path file;
        try {
            file = resolveManagedPath(root, entry.relativePath());
        } catch (IOException invalidPath) {
            report("INVALID_PATH", entry.relativePath());
            continue;
        }

        String key = root.relativize(file).toString();
        if (!expected.add(key)) {
            report("DUPLICATE_PATH", key);
            continue;
        }

        BasicFileAttributes attributes;
        try {
            attributes = Files.readAttributes(
                    file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        } catch (NoSuchFileException missing) {
            report("MISSING_FILE", key);
            continue;
        } catch (IOException inaccessible) {
            report("UNVERIFIABLE", key);
            continue;
        }
        if (attributes.isSymbolicLink()) {
            report("SYMBOLIC_LINK", key);
            continue;
        }
        if (!attributes.isRegularFile()) {
            report("WRONG_FILE_TYPE", key);
            continue;
        }

        long actualSize = attributes.size();
        if (actualSize != entry.size()) {
            report("SIZE_MISMATCH", key);
            continue;
        }

        String actualHash;
        try {
            actualHash = sha256(file);
        } catch (IOException unreadable) {
            report("UNVERIFIABLE", key);
            continue;
        }
        if (!actualHash.equalsIgnoreCase(entry.sha256())) {
            report("CHECKSUM_MISMATCH", key);
        }
    }

    try (Stream<Path> paths = Files.walk(root)) {
        paths.filter(path -> !path.equals(root))
             .forEach(path -> {
                 String key = root.relativize(path).toString();
                 if (Files.isSymbolicLink(path)) {
                     report("UNEXPECTED_SYMLINK", key);
                 } else if (Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS)
                         && !expected.contains(key)) {
                     report("UNEXPECTED_FILE", key);
                 }
             });
    }
}
```

`report` records issues into a report rather than being a Java API. `ManifestCodec` parses the manifest and enforces size/schema bounds. The helpers `resolveManagedPath` and `sha256` were shown earlier. This streamlined example assumes every regular file inside `managedRoot` belongs to the inventory; if the directory holds staging or auxiliary files, narrow the scan scope or add explicit exclusion rules.

In production code, handle per-entry errors individually so one unreadable file does not abort the whole report. Also verify `entry.id()`, `relativePath`, `size`, and `sha256` are non-null; bound entry counts; validate in-file format/generation; and never swallow I/O errors while traversing the actual tree.

## 11. Avoiding False Positives During Concurrent Updates

A checker can report `MISSING_FILE` if a writer deletes an old file before publishing the new manifest. It can also report `UNEXPECTED_FILE` if a writer creates new files in staging inside the same root before committing. These are not necessarily corruption; the checker and writer may simply be viewing different instants.

Ways to obtain a consistent snapshot:

### Scanning an Immutable Generation

Writers create a new generation directory, complete all files, verify, and publish the manifest/pointer. Once published, the generation is never modified in place. The checker scans the exact generation designated by the manifest.

### Using a Dataset-Level Read Lock

The checker holds a shared/read lock while reading the manifest and inventory. Writers require an exclusive/write lock when altering the file set or publishing a generation. This is straightforward, though long scans can block writers.

### Storage or Filesystem Snapshots

If supported by the platform, the checker can scan a consistent snapshot instead of the mutating tree. Verify snapshot semantics and how the manifest binds to that snapshot.

### Snapshot Plus Watermark

For journals, capture a watermark/sequence and inspect snapshots up to that watermark. If writers keep appending, changes past the watermark are handled in the next pass. Ensure manifests, snapshots, and journals share identical sequence rules.

Never read the manifest once and scan a mutating directory without a coordination protocol. Results can reflect mixed instants and provide no safe basis for automatic repair.

## 12. Time-of-Check to Time-of-Use (TOCTOU) Race Conditions

Suppose a checker verifies a file's checksum matches, and then a writer replaces the file before the application reads it. The check result no longer reflects what the reader consumes. This is a TOCTOU race.

Mitigations depending on model:

- Use immutable generations so published files cannot change.
- Hold a read lock across checking and reading if all writers obey the same lock.
- Open the file once and read via the same handle after verification, where platform replacement semantics fit.
- Re-check generation/version/checksum at consumption time.
- Deny write access to the directory tree to untrusted actors.

Reading `size` and hashing across two separate opens can also observe two different versions if the file changes mid-flight. In mutable environments, use snapshots/locks or before-and-after attribute/version checks; comparing timestamps/sizes is only supplementary detection, not a substitute for a consistent snapshot.

## 13. Classifying Discrepancies and Severity Levels

Not every discrepancy requires halting the entire application. Classify by business impact:

| Issue | Typical Severity | Recommended Action |
|---|---|---|
| Manifest parse/schema error | Critical | Do not use manifest; locate a valid generation/backup. |
| Referenced source file missing | Critical | Halt dependent operations; restore from backup/replica. |
| Source checksum mismatch | Critical | Quarantine, verify backups, never overwrite with unverified data. |
| Orphan file in staging | Warning/Expected | Inspect operation owner and age; clean up per lifecycle. |
| Orphan file in active generation | Warning or Critical | Determine whether unpublished file or out-of-protocol artifact. |
| Missing or stale index | Often Degraded | Rebuild from source if eligible. |
| Manifest generation mismatches pointer | Critical | Determine commit point and select a valid generation. |
| Optional auxiliary file missing | Per policy | Regenerate if possible or report degraded. |
| Unreadable file due to permissions | Operational | Fix permissions/config; do not misclassify as missing. |

Checkers should emit stable issue codes, relevant paths/IDs, generation, expected/actual values, check timestamp, and severity. Never dump sensitive full payloads into logs.

## 14. Reconciliation: Detect First, Repair After

Checking (validation) and reconciliation (repair) should be separate steps. The checker only reads and reports. The reconciler takes controlled action based on policy.

Safe workflow:

1. Select a consistent generation/snapshot.
2. Read the manifest and validate schema/version.
3. Scan actual inventory within the proper scope.
4. Produce a complete report without modifying data during scanning.
5. Classify each issue and determine the authoritative source.
6. Back up or quarantine before making risky data changes.
7. Restore missing files from verified backups/replicas or rebuild derived data.
8. Register orphaned files only after verifying ID, schema, generation, and ownership.
9. Build a new manifest in staging, compute checksums, and re-verify everything.
10. Publish the new manifest/generation via the designed atomic mechanism.
11. Retain the prior manifest/generation for rollback per retention.
12. Record an audit log of issues, actions, outcomes, and actor/system identity.

### Never Do the Following Automatically

- Never delete every file absent from the manifest just because it is an orphan.
- Never create empty placeholder files to replace missing source files.
- Never update manifest checksums to match altered files without verifying business validity.
- Never pick the highest generation directory by name while ignoring commit state.
- Never replace the active manifest with one generated from an inconsistent scan.

## 15. Publishing Manifests Safely

The manifest is typically the publication point for a generation's file set. To prevent readers from seeing a new manifest before member files are ready:

1. Create a new generation directory or isolated staging area.
2. Write all required payloads and indexes.
3. Force and close files per the durability contract.
4. Check sizes, checksums, formats, and cross-file relationships.
5. Write a temporary manifest pointing to the right generation.
6. Force and close the temporary manifest.
7. Publish the generation/manifest via atomic move or single pointer update.
8. Readers read the pointer/manifest once and stay on that generation.

If manifests and payloads live in separate locations, multiple individual moves do not form a transaction. A common pattern places all components inside an immutable generation directory and swaps only a small pointer like `CURRENT`. The pointer is the publication point; the manifest inside the generation describes its exact members.

Atomic move protects the namespace within provider capabilities; `force` protects file contents per the storage contract. Directory-entry durability across crashes remains platform-dependent and requires separate testing.

## 16. Recovery When Manifest and Filesystem Disagree

At startup or during scheduled checks, the application needs a state machine rather than picking files ad hoc:

```text
Read CURRENT / manifest
        |
        v
Manifest parse and version valid?
   | Yes                | No
   v                    v
Verify generation     Locate valid generation/backup
   |                    |
   v                    v
Reconcile files       Verify backup/manifest
   |
   v
Checksums/formats/refs valid?
   | Yes                | No
   v                    v
Allow serving         Quarantine / recover / degraded mode
```

If the active manifest is corrupted, locate an earlier generation or backup in defined order. If the manifest is valid but a source file is missing, restore it from a backup or replica with verified checksums. If only an index is missing, rebuild it from source. If orphaned files exist, preserve them until their originating operation is identified.

Recovery must log the chosen generation and rationale. Never rely solely on modification timestamps because timestamps may not reflect commit order.

## 17. Backups and Restores Must Verify Manifests Together with Payloads

A consistent backup preserves relationships among manifests, payloads, indexes, and generation metadata. Backing up a new manifest while omitting a payload file produces an unrestorable store. Backing up old payloads with a new manifest breaks checksum/generation matches.

During backup:

- Select an immutable generation or consistent snapshot.
- Back up the manifest and every file referenced by it.
- Record the checksum/manifest digest in a trusted backup catalog.
- Keep schema/format versions needed to read old data.
- Clarify which indexes can be rebuilt and which must be backed up to meet RTO.

During restore:

1. Restore into an isolated directory; do not overwrite active data immediately.
2. Check manifest schema and generation.
3. Run two-way reconciliation between manifest and inventory.
4. Recompute checksums and check formats.
5. Verify references across records, attachments, and indexes.
6. Run sample domain checks.
7. Publish only when all mandatory conditions pass.

A backup is considered usable only after a test restore succeeds and the application's validator accepts the data.

## 18. Performance of Consistency Checks

Verifying every checksum can be I/O-intensive, especially with millions of files or terabytes of data. Checks can be tiered:

| Tier | Work Performed | When to Use |
|---|---|---|
| Quick check | Parse manifest, check generation, existence, and sizes | Startup or frequent health checks. |
| Metadata check | Add file types, header/version, record counts, and reference checks | Scheduled jobs or before publication. |
| Full integrity scan | Hash full contents and run complete format checks | Scheduled audits, post-restore, or before major releases. |
| Targeted check | Hash new/changed files or flagged files | After commits or incident handling. |

Careful optimizations:

- Use streaming hashes with fixed buffers so large files stay off the heap.
- Partition work and bound parallelism so storage is not saturated.
- Cache checksums per generation and skip re-hashing only with proof of file immutability.
- Use manifest hashes or Merkle trees when fast verification of large partitions is needed.
- Measure latency and I/O impact under production-like workloads.

Never skip hashing based solely on size and modification time if actors can alter content while preserving metadata or if filesystems do not update timestamps as expected. Optimizations must rest on trust models and generation immutability.

## 19. Consistency Reporting and Operations

A useful report should include:

- Dataset, manifest path, manifest version, and generation.
- Start/end timestamps and checked snapshot.
- Total manifest entries and total actual files.
- Counts of matching, missing, extra, wrong-type, size-mismatch, hash-mismatch, and format-mismatch files.
- Counts of duplicate IDs/paths and broken references.
- List of issues with codes, relative paths, object IDs, and expected/actual values.
- Reconcile actions taken, results, and audit IDs.
- Overall conclusion: `CONSISTENT`, `DEGRADED`, `INCONSISTENT`, or `UNVERIFIABLE`.

`UNVERIFIABLE` differs from `INCONSISTENT`: the checker may have failed to read a file due to permissions or a storage outage rather than confirmed bad content. Preserving this state avoids triggering erroneous automatic repairs.

Track trends in orphans, checksum mismatches, full-scan durations, and fallback lookup rates. Increasing drift often indicates bugs in publication or cleanup protocols.

## 20. Common Mistakes

### Checking Only Files Referenced by the Manifest

You miss orphans and unpublished files. Always run two-way reconciliation within an explicit inventory scope.

### Treating Every Orphan as Garbage

Orphans may be uncommitted staging data, in-flight operation files, or recovery data. Classify before deleting.

### Checking Only `Files.exists()`

A file may have the wrong type, wrong size, corrupted content, or belong to another generation. Verify type, size, checksum, and format.

### Trusting Manifest Paths Blindly

Paths may contain `..`, be absolute, or traverse symbolic links outside the root. Resolve and validate before opening.

### Scanning While Writers Mutate Data

The checker can observe partial state. Use immutable generations, snapshots, or appropriate locks.

### Assuming a File Cannot Change After Hashing

Writers could replace a file after hashing. Use immutable generations, locks, or consumption-time version checks.

### Updating the Manifest to Match Files Without Validation

This can legitimize corrupted data or out-of-protocol files. Determine the authoritative source and run domain validation before reconciling.

### Restoring Payloads Without Manifests/Versions

Readers may not know how to interpret data or which generation is published. Back up and restore the entire coordinated dataset.

## 21. Implementation Process

1. Define the manifest schema, versions, generations, and managed root.
2. Specify relative paths, unique IDs, sizes, checksums, and format versions.
3. Clarify whether the manifest is an inventory, a commit record, or both.
4. Ensure writers publish generations in order: payloads complete, manifest complete, pointer published.
5. Build a checker reading the manifest and scanning actual inventory on a consistent snapshot.
6. Detect missing, unexpected, duplicate, wrong-type, and size/hash/format/generation mismatches.
7. Classify issues and produce a non-mutating report.
8. Design a separate reconciler with backups, quarantine, auditing, and explicit permissions.
9. Test crashes, concurrent writers, stale manifests, and restores.
10. Run quick checks routinely and full integrity scans on an appropriate schedule.

## Practical Exercise

Design a manifest for a generation containing customer records, attachments, and indexes. Each entry requires an ID, relative path, file type, format version, size, and SHA-256. Implement a manifest parser/codec, schema validator, and two-way checker to detect missing files, extra files, duplicate paths/IDs, size mismatches, and checksum mismatches.

Next, inject deliberate faults in a temporary directory: delete a referenced file, add an orphan, alter one byte, replace a file with a symbolic link, edit a header's generation, and corrupt the manifest. Verify the checker classifies each issue properly without automatically deleting or modifying data.

Finally, run a writer concurrently with the checker to observe false positives, then switch to checking an immutable generation or holding a dataset-level read lock. Perform a restore into an isolated directory, run a full integrity scan, and publish the generation only when the manifest and all payloads pass validation. Write a report detailing each issue, the authoritative source, the recovery action, and verification evidence.
