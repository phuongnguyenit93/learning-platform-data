# Limiting File Sizes, File Counts, and Decryption Resources

A file-based storage system can suffer resource exhaustion even when every path stays inside a valid data directory. An uploaded file may be larger than expected; a small archive can expand into hundreds of gigabytes; a directory can accumulate millions of empty files; encryption metadata can request an enormous KDF iteration count; or many concurrent decryption requests can consume all CPU and memory.

Therefore, storage security controls must bound **the actual bytes read/written, the number of created objects, structural depth, and processing cost**. Never rely solely on sizes declared in headers or figures supplied by clients. Enforce limits while streaming data, prior to allocating resources, and at every step of import, extraction, decryption, and restore.

This lesson explains how to design resource budgets for a Java file store: byte and file count limits, directory and archive controls, bounded streaming for untrusted inputs, validating decryption parameters, bounding KDF costs, and publishing plaintext only after cryptographic authentication succeeds. The examples use Java 17 or later; the Foreign Function & Memory API is not needed for the mechanisms in this lesson.

## 1. Threat Model and Limit Scope

Inputs that must be treated as untrusted include:

- Files uploaded by users or imported from external systems.
- ZIP archives and other compressed formats.
- Encrypted files containing headers, KDF parameters, salt, nonce, and ciphertext.
- Manifests, indexes, record lengths, and metadata read from disk.
- Backups or snapshots restored from external sources.
- Filenames, paths, tenant IDs, and size metadata supplied by callers.

An attacker can intentionally send input causing the application to:

- Read or write more bytes than its quota allows.
- Create too many small files and deeply nested directories.
- Extract a massive amount of data from a small archive.
- Allocate buffers based on forged lengths.
- Execute a KDF with CPU- or RAM-intensive parameters.
- Open too many file descriptors, mappings, or concurrent tasks.
- Leave behind temp files, unauthenticated plaintext, or half-finished data after an error.
- Consume another tenant's quota or exhaust shared disk space.

The goal of resource limits is to guarantee each request has a predictable worst-case cost, total concurrent cost stays within the service's budget, and limit-exceeded failures never leave the store in a half-completed state.

### Distinguishing Three Layers of Limits

| Layer | Examples | Where Enforced |
|---|---|---|
| Input limits | Upload size, archive entry count, KDF iterations | Before deep parsing or allocation |
| In-flight processing limits | Actual bytes read, decompressed bytes, actual plaintext produced | Inside stream loops |
| System-wide limits | Total capacity, file counts, concurrent KDFs, worker counts | Quota manager and scheduler |

A single upfront input check does not replace runtime limits. `Content-Length`, `ZipEntry.getSize()`, or a `ciphertextLength` field can be missing, wrong, or tampered with. The application must count actual bytes.

## 2. Building a Resource Budget

Do not scatter limit constants across multiple layers. Define a centralized policy by data type and tenant, then pass that policy into import, archive, crypto, and storage components.

An example budget might include:

| Resource | Illustrative Limit | Rationale |
|---|---:|---|
| Single file size | 256 MiB | Prevents a single file from consuming the entire quota |
| Total bytes per import | 1 GiB | Bounds per-request impact |
| Files per import | 10,000 | Prevents inode/file-count exhaustion |
| Created directories | 2,000 | Bounds metadata and directory tree overhead |
| Archive entries | 10,000 | Bounds metadata and loop iterations |
| Directory depth | 32 | Prevents excessively deep nesting |
| Encrypted envelope size | 256 MiB | Bounds input size prior to decryption |
| Compressed archive size | 256 MiB | Bounds upload prior to extraction |
| Expanded size per entry | 128 MiB | Bounds each individual payload |
| Total expanded bytes | 1 GiB | Defends against archive expansion |
| Plaintext size after decryption | 256 MiB | Bounds output data |
| Password length | 1–1,024 chars | Bounds input and processing |
| PBKDF2 iterations | Per configured policy | Prevents arbitrary CPU cost |
| Concurrent KDFs | 2 tasks | Bounds CPU/RAM usage |
| Concurrent import tasks | 8 tasks | Bounds total active work |
| Stream buffer | 8–64 KiB | Bounds working memory |

These numbers are examples to illustrate how to structure a budget. Production values must be based on data types, host capacity, SLAs, tenant counts, and real workloads.

### Multi-Dimensional Limits

Limiting total bytes alone is insufficient. One million empty files can exhaust inodes or make directory listings slow even when total byte usage is near zero. Conversely, a single huge file can violate latency bounds or fill staging space.

Each operation should specify at least:

- `maxFileBytes`: maximum bytes for a single file.
- `maxTotalBytes`: maximum bytes for an entire operation.
- `maxFiles`: maximum regular files allowed; directory objects have their own limit.
- `maxDepth`: maximum structural depth.
- `maxPlaintextBytes`: output bytes after decompression/decryption.
- `maxConcurrentJobs`: number of active jobs.
- Deadline or processing time limit.
- `maxKdfMemory` and `maxKdfWork`: cost bounds of the key derivation algorithm.

Budgets interact with each other. For example, 20 concurrent requests each permitted to extract 1 GiB can demand up to 20 GiB of staging space. You need per-request, per-tenant, and global quotas.

Application quotas should pair with filesystem quotas or volume/container size limits as a last line of defense. Reserve dedicated space for WAL, manifests, recovery, and metadata; never allow uploads or backups to exhaust all free space and prevent the service from committing transactions or restarting. Set warning watermarks and reject new writes before volumes run dry.

### Policies Must Be Versioned

When changing limits, store a policy version or apply new policies consistently across active requests. Never let half a pipeline use an old `maxPlaintextBytes` while the other half uses a new limit. For legacy data, a dedicated read policy may be needed for compatibility, yet a hard ceiling protecting resources must still remain enforced.

## 3. Representing Limits Safely in Java

Use `long` for byte counts and file sizes. Never use `int` for total capacity because addition can overflow before exceeding quota.

Example immutable policy:

~~~java
record StorageLimits(
    long maxFileBytes,
    long maxImportBytes,
    long maxEntryBytes,
    long maxExpandedBytes,
    long maxPlaintextBytes,
    long maxEncryptedBytes,
    long maxCompressedArchiveBytes,
    long maxKdfMemoryBytes,
    int maxFiles,
    int maxDirectories,
    int maxArchiveEntries,
    int maxDirectoryDepth,
    int maxPasswordChars,
    int minPbkdf2Iterations,
    int maxPbkdf2Iterations,
    int maxConcurrentKdf,
    int maxConcurrentJobs
) {
    StorageLimits {
        if (maxFileBytes <= 0
                || maxImportBytes <= 0
                || maxEntryBytes <= 0
                || maxExpandedBytes <= 0
                || maxPlaintextBytes <= 0
                || maxEncryptedBytes <= 0
                || maxCompressedArchiveBytes <= 0
                || maxKdfMemoryBytes <= 0
                || maxFiles <= 0
                || maxDirectories < 0
                || maxArchiveEntries <= 0
                || maxDirectoryDepth < 0
                || maxPasswordChars <= 0
                || minPbkdf2Iterations <= 0
                || maxPbkdf2Iterations < minPbkdf2Iterations
                || maxConcurrentKdf <= 0
                || maxConcurrentJobs <= 0) {
            throw new IllegalArgumentException("Invalid storage limits");
        }
    }
}
~~~

Never accept an entire limits object from a request or file metadata. Policies must come from validated server configuration. Clients may request tighter limits, never raise server limits.

### Compare Before Adding

Avoid:

~~~java
if (currentBytes + incomingBytes > maxBytes) {
    throw new IOException("Quota exceeded");
}
~~~

Addition can overflow. Replace with:

~~~java
static void requireWithinLimit(
        long current,
        long incoming,
        long maximum) throws IOException {

    if (current < 0 || incoming < 0 || maximum < 0
            || current > maximum
            || incoming > maximum - current) {
        throw new IOException("Resource limit exceeded");
    }
}
~~~

The condition `incoming > maximum - current` prevents overflow during addition. Only after this check passes should you update `current += incoming`.

## 4. Do Not Trust Declared Sizes: Count Actual Bytes

`Files.size(path)` is helpful for rejecting an obviously oversized file early. However, it does not replace limits during reading: the file can change after the check, metadata may not reflect the input stream, and compressed/encrypted data can expand far beyond the source size.

For network uploads or streams, count the actual bytes read. A bounded copy writes at most `maxBytes`; if the stream still has a `(maxBytes + 1)`-th byte, it reports an exceeded limit.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

final class SizeLimitExceededException extends IOException {
    SizeLimitExceededException(String message) {
        super(message);
    }
}

static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("Negative maxBytes");
    }

    byte[] buffer = new byte[16 * 1024];
    long total = 0;

    while (total < maxBytes) {
        int allowed = (int) Math.min(
            (long) buffer.length,
            maxBytes - total
        );

        int count = input.read(buffer, 0, allowed);

        if (count < 0) {
            return total;
        }

        if (count == 0) {
            int oneByte = input.read();
            if (oneByte < 0) {
                return total;
            }

            output.write(oneByte);
            total++;
            continue;
        }

        output.write(buffer, 0, count);
        total += count;
    }

    // Reached exact maxBytes; attempt to read one more byte to distinguish EOF from exceeding limit.
    if (input.read() != -1) {
        throw new SizeLimitExceededException(
            "Data exceeds permitted limit"
        );
    }

    return total;
}
~~~

When `maxBytes` is `0`, the function writes no bytes and checks only whether the stream has any data. If the limit is exceeded, `output` may already contain the prefix of the data; the caller must delete the staging file and never publish it.

The function performs one extra read to distinguish a stream matching the exact limit from one with extra bytes. For network inputs, callers must enforce clear request framing, read timeouts, and deadlines; never call bounded copy on an infinite or unterminated stream.

### Checking Before and During Reading

For local files:

1. Read attributes with `NOFOLLOW_LINKS` and verify it is a regular file.
2. If the known size exceeds `maxFileBytes`, reject early.
3. Open the file under a policy not following symbolic links if supported by the provider.
4. Read via a bounded stream and count actual bytes.
5. Verify checksum/format after copying.
6. Publish the file only after all validation steps pass.

If another process can modify the file between the attribute check and open, that is a race condition. Use directory handles/`SecureDirectoryStream` when supported by the provider, private directory permissions, and locking protocols to prevent path replacement during processing. Bounded streams remain necessary because size can change after prechecks.

### Never Allocate Arrays from Untrusted Lengths

Never do:

~~~java
byte[] payload = new byte[header.readInt()];
~~~

A negative, huge, or overflowing length can trigger allocation failures or DoS. Validate the length within permitted bounds before allocating. For large payloads, prefer fixed-buffer streaming rather than buffering everything into a `byte[]` or `ByteArrayOutputStream`.

## 5. Limiting File Counts and Directory Depth

File count is an independent resource from total bytes. An import can create hundreds of thousands of empty files, slowing filesystems or exhausting inodes even with tiny total byte usage.

Limit:

- Total files and directory entries per import.
- File count per tenant or namespace.
- File count per directory if overly large directories must be avoided.
- Maximum depth of the directory tree.
- Filename length and total path length per application policy.
- Number of active temporary or staging directories.

### Bounded Directory Traversal

Do not collect an entire directory tree into a `List` before checking counts. Traverse incrementally, count entries as encountered, and abort when thresholds are exceeded. Never follow symbolic links when inventorying untrusted data.

Example using `DirectoryStream` and a stack to bound entry count and depth:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayDeque;
import java.util.Deque;

record PendingDirectory(Path path, int depth) {}

static long countEntriesBounded(
        Path root,
        long maxEntries,
        int maxDepth) throws IOException {

    if (maxEntries < 0 || maxDepth < 0) {
        throw new IllegalArgumentException("Invalid limits");
    }

    Deque<PendingDirectory> pending = new ArrayDeque<>();
    pending.push(new PendingDirectory(root, 0));

    long count = 0;

    while (!pending.isEmpty()) {
        PendingDirectory current = pending.pop();

        try (DirectoryStream<Path> children =
                Files.newDirectoryStream(current.path())) {

            for (Path child : children) {
                if (count == maxEntries) {
                    throw new SizeLimitExceededException(
                        "Allowed entry count exceeded"
                    );
                }
                count++;

                BasicFileAttributes attrs = Files.readAttributes(
                    child,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS
                );

                if (attrs.isSymbolicLink()) {
                    throw new IOException("Symbolic links are not accepted");
                }

                if (attrs.isDirectory()) {
                    if (current.depth() >= maxDepth) {
                        throw new SizeLimitExceededException(
                            "Allowed directory depth exceeded"
                        );
                    }
                    pending.push(new PendingDirectory(
                        child,
                        current.depth() + 1
                    ));
                } else if (!attrs.isRegularFile()) {
                    throw new IOException("Unsupported file type");
                }
            }
        }
    }

    return count;
}
~~~

This function illustrates inventorying an already-staged tree without concurrent writers modifying it. If the tree can change during traversal, the result is not a consistent snapshot; hold locks or use a private staging directory controlled exclusively by the current process. For directories modifiable by attackers, protect opening child paths against symlink races too; checking attributes and opening by path in two separate steps does not form an atomic primitive.

### Never Follow Symbolic Links When Calculating Quotas

If quotas count only files inside the store, a symbolic link could point outside the root. Following links causes the application to count or read out-of-scope data, or even enter loops. Define an explicit policy: reject symlinks, or store symlinks as a separate object type without dereferencing them during imports, scans, or backups.

Hard links must also be considered if other users can create links to the same inode. Summing bytes by path could count the same data multiple times or fail to reflect physical usage. For stores needing accurate accounting, use application-managed object IDs and a dedicated space ledger rather than inferring quotas solely by summing path sizes.

## 6. Per-Tenant Quotas and Resource Reservation

A "read current quota, then write file" check suffers from races:

1. Writer A sees 100 MiB remaining.
2. Writer B also sees 100 MiB remaining.
3. Both write 80 MiB.
4. Actual total exceeds quota by 60 MiB.

Reserve resources before writing and commit actual figures upon completion. For streams of unknown size, reserve chunk by chunk before writing each chunk.

### Reservation Lifecycle

A reservation has three states:

- **Reserved:** space/file count is held so other writers cannot consume it.
- **Committed:** data is published; usage moves from reserved to used.
- **Released:** operation failed; all reserved capacity is returned.

State transitions example:

~~~text
reserve(bytes, files)
       |
       v
   RESERVED
    /    \
   /      \
publish   failure
  |          |
  v          v
COMMITTED  RELEASED
~~~

A single-JVM quota manager can use a lock to update bytes and file counts together:

~~~java
import java.io.IOException;
import java.util.concurrent.locks.ReentrantLock;

final class QuotaLedger {
    private final ReentrantLock lock = new ReentrantLock();

    private final long maxBytes;
    private final long maxFiles;

    private long usedBytes;
    private long reservedBytes;
    private long usedFiles;
    private long reservedFiles;

    QuotaLedger(long maxBytes, long maxFiles) {
        if (maxBytes < 0 || maxFiles < 0) {
            throw new IllegalArgumentException("Negative quota");
        }
        this.maxBytes = maxBytes;
        this.maxFiles = maxFiles;
    }

    Reservation reserve(long bytes, long files) throws IOException {
        if (bytes < 0 || files < 0) {
            throw new IllegalArgumentException("Negative reservation");
        }

        lock.lock();
        try {
            long committedAndReservedBytes =
                Math.addExact(usedBytes, reservedBytes);
            long committedAndReservedFiles =
                Math.addExact(usedFiles, reservedFiles);

            if (bytes > maxBytes - committedAndReservedBytes
                    || files > maxFiles - committedAndReservedFiles) {
                throw new IOException("Quota exhausted");
            }

            reservedBytes += bytes;
            reservedFiles += files;
            return new Reservation(this, bytes, files);
        } finally {
            lock.unlock();
        }
    }

    private void finish(
            long reservedByteCount,
            long reservedFileCount,
            long actualBytes,
            long actualFiles,
            boolean commit) {

        lock.lock();
        try {
            if (commit
                    && (actualBytes > maxBytes - usedBytes
                        || actualFiles > maxFiles - usedFiles)) {
                throw new IllegalStateException(
                    "Quota state changed outside reservation"
                );
            }

            reservedBytes -= reservedByteCount;
            reservedFiles -= reservedFileCount;

            if (commit) {
                usedBytes += actualBytes;
                usedFiles += actualFiles;
            }
        } finally {
            lock.unlock();
        }
    }

    static final class Reservation implements AutoCloseable {
        private final QuotaLedger owner;
        private final long reservedBytes;
        private final long reservedFiles;
        private boolean completed;

        Reservation(
                QuotaLedger owner,
                long reservedBytes,
                long reservedFiles) {
            this.owner = owner;
            this.reservedBytes = reservedBytes;
            this.reservedFiles = reservedFiles;
        }

        synchronized void commit(long actualBytes, long actualFiles) {
            if (completed
                    || actualBytes < 0
                    || actualFiles < 0
                    || actualBytes > reservedBytes
                    || actualFiles > reservedFiles) {
                throw new IllegalStateException("Invalid reservation");
            }

            owner.finish(
                reservedBytes,
                reservedFiles,
                actualBytes,
                actualFiles,
                true
            );
            completed = true;
        }

        @Override
        public synchronized void close() {
            if (!completed) {
                owner.finish(
                    reservedBytes,
                    reservedFiles,
                    0,
                    0,
                    false
                );
                completed = true;
            }
        }
    }
}
~~~

Callers must use `try-with-resources` on the reservation and invoke `commit` only after the file has been successfully published. If the operation fails, `close` releases the reserved capacity.

This code is an in-memory ledger for a single JVM, not a durable quota ledger across multiple processes. If multiple processes or nodes write concurrently, you need a single writer service, a transactional database/ledger, or an inter-process lock coupled with durable ledger updates. When a process crashes, dangling reservations must be recovered via leases/expiration or reconciliation from staging and manifests.

This example ledger tracks only bytes and file counts. If tenant quotas also bound directory objects, add used/reserved directory counts to the same reservation and update them inside the same critical section; never update directory quotas in a separate step after publication.

### Never Reserve Based Solely on Client Metadata

If a client claims a file is 10 MiB while sending 5 GiB, a 10 MiB reservation will not protect the quota. For streams of unknown size, reserve chunk by chunk before writing each chunk, or reserve the operation's hard maximum and settle to actual bytes upon completion. Always enforce hard limits inside bounded streams even when the quota manager already holds a reservation.

## 7. Archive Limits and Preventing Decompression Bombs

Archives can compress repetitive data extremely well. A small ZIP file can decompress into a massive volume of data. Beyond total decompressed bytes, entry counts and path depths must also be bounded.

An archive policy should include:

- Max compressed archive bytes.
- Max archive entries, including directory entries.
- Max regular files and max directory objects created, including directories implicitly created from parent paths.
- Max expanded bytes for a single entry.
- Max expanded bytes for the entire archive.
- Max path depth and max name length.
- Max nested archive depth if nested archives are permitted.
- Policy rejecting duplicate paths, symbolic links, and special entry types.
- Deadline or CPU budget for extraction.

Never rely solely on `ZipEntry.getSize()` or `getCompressedSize()`. Those values can be `-1`, unavailable prior to reading, or untrusted. Count the actual bytes returned by `ZipInputStream`.

Bound compressed archive bytes at the outer layer before creating `ZipInputStream`—for instance, copy the archive into staging via `copyBounded` with `maxCompressedArchiveBytes` before opening `ZipInputStream`. That limit bounds upload capacity; `maxExpandedBytes` inside the extractor bounds capacity after decompression. Neither replaces the other.

### Example: Bounded ZIP Extraction into Staging

The following example creates only directories and regular files inside a fresh, private staging root. Every file is opened with `CREATE_NEW` so existing files are never overwritten. If any limit is exceeded, the caller must delete the entire staging tree and never publish it.

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

record ArchiveLimits(
    int maxEntries,
    int maxFiles,
    int maxDirectories,
    int maxDepth,
    int maxNameChars,
    long maxEntryBytes,
    long maxExpandedBytes
) {}

static Path resolveArchiveEntry(
        Path stagingRoot,
        String entryName,
        int maxDepth,
        int maxNameChars) throws IOException {

    if (entryName == null
            || entryName.isBlank()
            || entryName.length() > maxNameChars
            || entryName.indexOf('\\') >= 0
            || entryName.indexOf(':') >= 0
            || entryName.startsWith("/")) {
        throw new IOException("Invalid archive entry name");
    }

    Path relative;
    try {
        relative = Path.of(entryName);
    } catch (InvalidPathException invalidPath) {
        throw new IOException("Invalid archive path", invalidPath);
    }

    if (relative.isAbsolute()) {
        throw new IOException("Absolute paths are not accepted");
    }

    int depth = relative.getNameCount();
    if (depth > maxDepth) {
        throw new SizeLimitExceededException("Archive path too deep");
    }

    for (Path part : relative) {
        String name = part.toString();
        if (name.equals("..") || name.equals(".")) {
            throw new IOException("Archive path traversal");
        }
    }

    Path root = stagingRoot.toAbsolutePath().normalize();
    Path target = root.resolve(relative).normalize();

    if (!target.startsWith(root) || target.equals(root)) {
        throw new IOException("Archive entry lies outside staging root");
    }

    return target;
}

static void createDirectoriesBounded(
        Path root,
        Path targetDirectory,
        Set<Path> createdDirectories,
        int maxDirectories) throws IOException {

    List<Path> missing = new ArrayList<>();
    Path current = targetDirectory;

    while (current != null && !current.equals(root)) {
        if (Files.exists(current, LinkOption.NOFOLLOW_LINKS)) {
            var attrs = Files.readAttributes(
                current,
                java.nio.file.attribute.BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS
            );
            if (!attrs.isDirectory() || attrs.isSymbolicLink()) {
                throw new IOException("Archive parent is not a safe directory");
            }
            break;
        }

        missing.add(current);
        current = current.getParent();
    }

    if (current == null || !current.equals(root)) {
        throw new IOException("Archive directory lies outside staging root");
    }

    if (missing.size() > maxDirectories - createdDirectories.size()) {
        throw new SizeLimitExceededException(
            "Allowed directory count exceeded"
        );
    }

    for (int i = missing.size() - 1; i >= 0; i--) {
        Path directory = missing.get(i);
        Files.createDirectory(directory);
        createdDirectories.add(directory);
    }
}

static long extractZipBounded(
        ZipInputStream zip,
        Path stagingRoot,
        ArchiveLimits limits) throws IOException {

    Path root = stagingRoot.toAbsolutePath().normalize();
    var rootAttrs = Files.readAttributes(
        root,
        java.nio.file.attribute.BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
    if (!rootAttrs.isDirectory() || rootAttrs.isSymbolicLink()) {
        throw new IOException("Unsafe staging root");
    }

    int entries = 0;
    int files = 0;
    long expandedTotal = 0;
    Set<Path> seenEntries = new HashSet<>();
    Set<Path> createdDirectories = new HashSet<>();

    ZipEntry entry;
    byte[] buffer = new byte[16 * 1024];

    while ((entry = zip.getNextEntry()) != null) {
        if (entries == limits.maxEntries()) {
            throw new SizeLimitExceededException(
                "Archive entry count exceeded"
            );
        }
        entries++;

        Path target = resolveArchiveEntry(
            stagingRoot,
            entry.getName(),
            limits.maxDepth(),
            limits.maxNameChars()
        );

        if (!seenEntries.add(target)) {
            throw new IOException("Archive contains duplicate path");
        }

        if (entry.isDirectory()) {
            if (zip.read() != -1) {
                throw new IOException("Directory entry must not contain payload");
            }
            createDirectoriesBounded(
                root,
                target,
                createdDirectories,
                limits.maxDirectories()
            );
            zip.closeEntry();
            continue;
        }

        if (files == limits.maxFiles()) {
            throw new SizeLimitExceededException(
                "Allowed file count exceeded"
            );
        }
        files++;

        Path parent = target.getParent();
        if (parent == null) {
            throw new IOException("Archive entry missing parent");
        }
        createDirectoriesBounded(
            root,
            parent,
            createdDirectories,
            limits.maxDirectories()
        );

        long entryBytes = 0;

        try (OutputStream output = Files.newOutputStream(
                target,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {

            while (true) {
                int count = zip.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    continue;
                }

                if (count > limits.maxEntryBytes() - entryBytes
                        || count > limits.maxExpandedBytes() - expandedTotal) {
                    throw new SizeLimitExceededException(
                        "Archive exceeds expansion limit"
                    );
                }

                output.write(buffer, 0, count);
                entryBytes += count;
                expandedTotal += count;
            }
        }

        zip.closeEntry();
    }

    return expandedTotal;
}
~~~

This example enforces basic byte and path limits. In production, the staging root must be newly created with private permissions and unwritable by other users. You also need to verify entry types per the ZIP formats supported by the application; ZIP files can contain Unix symlinks or special metadata. If the parser cannot reliably determine entry types, accept only regular files and directories per an allowlisted format, or use a library that reads external attributes to reject links.

### Compression Ratio Is Only a Secondary Signal

You can reject archives with anomalous compression ratios when compressed and expanded sizes are verified. Yet ratio does not replace absolute limits: an archive can have a low ratio while still having an enormous total size, or size metadata may be missing/wrong. Hard caps on actual expanded bytes and entry counts are mandatory.

Never automatically extract nested archives without bounds. If business rules allow them, each nesting level must deduct from the operation's remaining budget; total bytes and entry counts must be accounted across the entire archive tree, never resetting quotas for each inner archive.

## 8. Protecting Paths and Staging Directories

Resource limits are ineffective if an archive can write outside the store or overwrite existing files. Entry names are untrusted data; never concatenate them onto the root as strings.

Basic rules:

- Accept only relative paths.
- Reject `..` components, absolute paths, drive prefixes, and UNC paths.
- Reject separators outside the defined format; for ZIP, require `/` in entry names.
- Normalize paths and verify targets still stay under the staging root.
- Use a fresh, private staging root where other users cannot create symlinks or swap files inside.
- Use `CREATE_NEW` so existing objects are never overwritten.
- Reject duplicate paths and file/directory type collisions.
- Never create symlinks or hard links from archives unless a format and use case define an explicit protocol.

Checking `normalize`/`startsWith` blocks `../outside` traversal, yet does not stop symlink races by itself. If the staging root resides in a directory where attackers have write permission, an attacker can swap a parent directory with a symlink after the check. Thus filesystem permissions and private staging directories are integral to protection.

### Stage First, Publish Later

Never extract or decrypt directly into the live directory. Create a staging directory on the same filesystem as the destination, process all files there, validate counts, total bytes, checksums, and structure, and only then publish via an appropriate atomic operation.

~~~text
incoming stream
      |
      v
private staging/
      |
      +--> bounded copy / bounded extraction
      |
      +--> validate paths, counts, sizes, checksums
      |
      v
verified staging generation
      |
      v
atomic publish / generation pointer
      |
      v
live store
~~~

If an entry exceeds quota or has an invalid path, delete the staging tree and leave the live store untouched. If atomic directory rename is unsupported by the filesystem or the destination directory already exists, use immutable generation directories and update a current pointer per a designed protocol. Never assume atomic move shares identical semantics across all providers or filesystems.

### Safe Staging Cleanup

Staging files can remain after crashes. Name them distinctly, record operation IDs and creation timestamps in metadata, and run a bounded cleanup job. Cleanup should delete only staging belonging to operations whose lease expired or that were marked failed; never delete files merely because their names look temporary.

Cleanup must also have a budget: limit entries deleted per run, bytes, and runtime duration. Never let a cleanup job traverse an inflated directory tree unboundedly.

## 9. Limiting Decryption Resources

An encrypted envelope typically contains:

- Format version and algorithm identifier.
- KDF identifier and KDF parameters.
- Salt.
- Nonce or IV.
- Ciphertext length.
- Ciphertext and authentication tag.

All of this metadata can be tampered with when the envelope comes from an untrusted source. Never allocate memory or run a KDF simply because a header asks for it.

Before deriving a key:

1. Check magic bytes and version with a header-bounded parser.
2. Allowlist supported algorithms and KDFs.
3. Validate salt, nonce, tag, and ciphertext lengths.
4. Validate iterations, memory cost, parallelism, and key length within policy bounds.
5. Verify total envelope length does not overflow and does not exceed `maxEncryptedBytes`.
6. Bound password length prior to constructing `PBEKeySpec`.
7. Limit the number of concurrently running KDF tasks.

For example, a policy for AES-GCM may require a 12-byte nonce and a 128-bit tag; salt for PBKDF2 may require at least 16 bytes. These are application-defined format rules, never inferred from arbitrary lengths inside the file.

### Never Let Metadata Pick Arbitrary KDF Costs

If a header requests billions of PBKDF2 iterations, the application can suffer CPU exhaustion before verifying the authentication tag. With memory-hard KDFs like Argon2id, a header could request multiple gigabytes of RAM.

Therefore:

- Allowlist KDFs and versions.
- Enforce server-side min/max iterations or memory costs.
- Bound parallelism and aggregate memory cost across concurrent tasks.
- Reject parameters exceeding hard ceilings before running the KDF.
- Never silently lower the cost parameter and proceed with decryption; that can alter the envelope's security semantics.
- Tie policy/version to the format for controlled upgrades.

When legacy compatibility is needed, use an approved migration policy while keeping hard ceilings enforced. Never let a file decide the maximum resources a process is allowed to consume.

## 10. Bounded Key Derivation and Concurrency Control

PBKDF2 consumes CPU proportional to iteration count. Argon2id consumes both CPU and RAM according to memory cost, iteration count, and parallelism. Regardless of KDF, many concurrent requests can exhaust resources.

### Example: Bounding PBKDF2 Iterations and Concurrency

~~~java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.concurrent.Semaphore;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

static SecretKey deriveAesKey(
        char[] password,
        byte[] salt,
        int iterations,
        int minIterations,
        int maxIterations,
        int maxPasswordChars,
        Semaphore kdfSlots) throws GeneralSecurityException {

    if (password == null
            || password.length == 0
            || password.length > maxPasswordChars) {
        throw new IllegalArgumentException("Invalid password length");
    }

    if (salt == null || salt.length < 16 || salt.length > 32) {
        throw new IllegalArgumentException("Invalid salt length");
    }

    if (iterations < minIterations || iterations > maxIterations) {
        throw new IllegalArgumentException("KDF cost outside policy");
    }

    if (!kdfSlots.tryAcquire()) {
        throw new IllegalStateException("KDF capacity busy");
    }

    PBEKeySpec spec = null;
    byte[] keyBytes = null;

    try {
        spec = new PBEKeySpec(password, salt, iterations, 256);

        SecretKeyFactory factory =
            SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");

        keyBytes = factory.generateSecret(spec).getEncoded();
        return new SecretKeySpec(keyBytes, "AES");
    } finally {
        if (spec != null) {
            spec.clearPassword();
        }
        if (keyBytes != null) {
            Arrays.fill(keyBytes, (byte) 0);
        }
        kdfSlots.release();
    }
}
~~~

In this example, the semaphore is configured with a fixed slot count and no unbounded task queue. Real applications should use a bounded executor or admission control before enqueuing requests. If a caller is rejected due to busy capacity, return an appropriate retryable error without starting the KDF.

This example uses PBKDF2 with a fixed 256-bit key length. Never accept an arbitrary key length from the file. The function assumes the caller manages the `password` char array lifecycle; if the function owns a copy of the password, clear that copy in `finally` after use. `SecretKeySpec` makes a copy of key bytes, though not every secret copy inside providers/JVM can be guaranteed erased immediately.

### For Argon2id or Memory-Hard KDFs

Use a maintained, vetted cryptographic library; never implement Argon2 yourself. Validate memory cost, iterations, and parallelism before invoking the library. Compute total expected memory:

\[
totalKdfMemory \leq maxConcurrentKdf \times memoryCostPerKdf
\]

Never let each request choose `memoryCostPerKdf` arbitrarily outside policy. Use a semaphore or resource scheduler weighted by memory cost; a single slot is insufficient when tasks consume varying amounts of RAM.

## 11. Streaming Decryption and Publishing Only After Authentication

Plaintext limits must be enforced on actual output bytes, not inferred from ciphertext size. For compressed or encrypted data, output size does not necessarily equal input size.

With AES-GCM, the authentication tag is verified only when decryption finishes. Some plaintext bytes may be emitted by `Cipher.update` calls before the tag is checked. Therefore:

- Write temporary plaintext into a private staging file.
- Disallow readers or other users from accessing this file.
- Bound both ciphertext bytes and plaintext bytes.
- Call `Cipher.doFinal` to verify the authentication tag.
- Only after `doFinal` succeeds, close the file, validate contents, and publish.
- If the tag fails or quota is exceeded, delete the staging file.

### Example: Bounded AES-GCM Decryption

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static long writePlaintextChunk(
        OutputStream output,
        byte[] plaintext,
        long currentBytes,
        long maxPlaintextBytes) throws IOException {

    if (plaintext == null || plaintext.length == 0) {
        return currentBytes;
    }

    if (currentBytes < 0
            || maxPlaintextBytes < 0
            || plaintext.length > maxPlaintextBytes - currentBytes) {
        throw new SizeLimitExceededException(
            "Plaintext exceeds limit"
        );
    }

    output.write(plaintext);
    return currentBytes + plaintext.length;
}

static long decryptGcmBounded(
        InputStream ciphertext,
        OutputStream stagingPlaintext,
        SecretKey key,
        byte[] nonce,
        byte[] authenticatedHeader,
        long maxCiphertextBytes,
        long maxPlaintextBytes)
        throws IOException, GeneralSecurityException {

    if (key == null
            || nonce == null
            || nonce.length != 12
            || authenticatedHeader == null
            || authenticatedHeader.length > 4096) {
        throw new IOException("Invalid AES-GCM parameters");
    }
    if (maxCiphertextBytes < 16 || maxPlaintextBytes < 0) {
        throw new IOException("Invalid decryption limits");
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonce)
    );
    cipher.updateAAD(authenticatedHeader);

    byte[] inputBuffer = new byte[16 * 1024];
    long ciphertextBytes = 0;
    long plaintextBytes = 0;

    while (true) {
        int count = ciphertext.read(inputBuffer);

        if (count < 0) {
            break;
        }
        if (count == 0) {
            int oneByte = ciphertext.read();
            if (oneByte < 0) {
                break;
            }
            inputBuffer[0] = (byte) oneByte;
            count = 1;
        }

        if (count > maxCiphertextBytes - ciphertextBytes) {
            throw new SizeLimitExceededException(
                "Ciphertext exceeds limit"
            );
        }
        ciphertextBytes += count;

        byte[] plaintext = cipher.update(inputBuffer, 0, count);
        plaintextBytes = writePlaintextChunk(
            stagingPlaintext,
            plaintext,
            plaintextBytes,
            maxPlaintextBytes
        );
    }

    if (ciphertextBytes < 16) {
        throw new IOException("Ciphertext missing authentication tag");
    }

    // doFinal verifies the GCM tag. Publish staging only after it succeeds.
    byte[] finalPlaintext = cipher.doFinal();
    plaintextBytes = writePlaintextChunk(
        stagingPlaintext,
        finalPlaintext,
        plaintextBytes,
        maxPlaintextBytes
    );

    return plaintextBytes;
}
~~~

This function takes a stream containing only ciphertext and the authentication tag; the header has already been parsed separately. The caller must bound the stream to the exact ciphertext length declared in the envelope, then verify the envelope has no trailing bytes outside the format. The raw header has been authenticated via AAD so version, KDF parameters, and nonce cannot be altered without causing tag verification to fail.

Plaintext produced by `Cipher.update` prior to `doFinal` is unauthenticated data. It is written solely to private staging and must be deleted if `doFinal` throws `AEADBadTagException` or any other error. Never return the staging path to callers or open this file through normal read APIs.

### Publishing the Plaintext File After doFinal Succeeds

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

static void decryptToPublishedFile(
        InputStream ciphertextPayload,
        Path privateStagingDirectory,
        Path destination,
        SecretKey key,
        byte[] nonce,
        byte[] header,
        long maxCiphertextBytes,
        long maxPlaintextBytes)
        throws IOException, GeneralSecurityException {

    Path staging = Files.createTempFile(
        privateStagingDirectory,
        ".decrypt-",
        ".part"
    );

    boolean published = false;

    try {
        try (InputStream input = ciphertextPayload;
             OutputStream output = Files.newOutputStream(
                 staging,
                 StandardOpenOption.WRITE,
                 StandardOpenOption.TRUNCATE_EXISTING)) {

            decryptGcmBounded(
                input,
                output,
                key,
                nonce,
                header,
                maxCiphertextBytes,
                maxPlaintextBytes
            );
        }

        // Tag verification succeeded and output has been closed.
        validatePlaintextFile(staging);

        Files.move(
            staging,
            destination,
            StandardCopyOption.ATOMIC_MOVE
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(staging);
        }
    }
}

static void validatePlaintextFile(Path path) throws IOException {
    // Check format, checksum, or schema per application rules.
}
~~~

This example assumes `destination` is a unique application-generated name residing on the same filesystem as staging. If atomic move is unsupported, an alternative publish protocol is required; never silently copy into the live path and treat it as atomic. In production, verify the final size and force data/metadata per durability protocols prior to publication.

The `ciphertextPayload` parameter in this publish example must be a stream containing strictly ciphertext and tag after the parser has read/validated the header. Do not pass the entire envelope into this function; the parser must verify the declared ciphertext length stays within hard limits and no trailing bytes remain outside the format.

### Do Not Use CipherInputStream as a Publish Boundary

`CipherInputStream` can be convenient for simple decryption streams, yet with AEAD you must understand precisely when authentication errors are reported (at EOF or stream close) and how exceptions are wrapped inside `IOException`. Regardless of API, never expose plaintext before tag verification completes. Calling `Cipher.update`/`doFinal` explicitly makes byte bounds and authentication boundaries far easier to control.

## 12. Protecting Encryption Metadata and Preventing Downgrade

The encryption header is part of the protocol, not a place for clients to freely choose algorithms or resource costs.

A versioned envelope should have a fixed structure or validated length prefixes:

~~~text
magic
formatVersion
cipherSuiteId
kdfId
kdfParameters
saltLength + salt
nonceLength + nonce
ciphertextLength
ciphertext + authenticationTag
~~~

The parser should read the header using a small bounded buffer. For each length:

1. Verify the length is non-negative.
2. Verify the length lies within the format's min/max bounds.
3. Verify total length addition does not overflow.
4. Verify total envelope size does not exceed `maxEncryptedBytes`.
5. Only then allocate buffers or read the payload.

Never accept an unrecognized algorithm identifier and fall back to a weaker cipher. If a version is unsupported, reject it explicitly. When upgrading ciphers or KDFs, use intentional migrations instead of automatic downgrades.

### Authenticating Headers with AAD

With AEAD such as AES-GCM, feed critical raw header bytes into Additional Authenticated Data prior to processing ciphertext. Fields to bind include:

- Format version and cipher suite.
- KDF identifier and KDF parameters.
- Salt and nonce.
- Object ID or tenant ID if the protocol must bind data to an object identity.

AAD is not encrypted, yet the tag protects its integrity. Header limits must still be validated before running the KDF; AAD is verified only after deriving the key and completing tag authentication, so it cannot prevent excessive KDF costs unless policy blocks them upfront.

### Nonce and Key Scope

With AES-GCM, nonces must never repeat under the same key. On envelope creation, use a sufficiently long random nonce or a counter/generation protocol guaranteeing uniqueness. On decryption, validate exact nonce length and never auto-correct malformed nonces. Manage key rotation and key versions explicitly so older data can still be decrypted under permitted policies.

## 13. Limiting Concurrency, Queues, and Processing Time

A single request may stay within bounds, yet many concurrent requests can still exhaust the machine. Bound concurrency by workload type, since file reading, decompression, KDF, and staging writes have distinct resource profiles.

| Task | Primary Resource | How to Bound |
|---|---|---|
| Upload/copy | Network, disk bandwidth, staging bytes | Bounded streams, quotas, concurrent upload cap |
| Archive extraction | CPU, disk, entry count | Expanded-byte budget, entry cap, bounded worker pool |
| PBKDF2 | CPU | Semaphore or dedicated worker pool |
| Argon2id | RAM and CPU | Weighted memory semaphore and concurrency cap |
| File scan | File descriptors, I/O, page cache | Concurrent reader cap and buffer limits |
| Cleanup | Metadata I/O, disk bandwidth | Batch sizes, deadlines, low-priority queue |

Never use cached thread pools or unbounded queues for extraction/decryption tasks. A burst of requests can spawn thousands of threads or huge queues consuming RAM. When capacity is exhausted, reject early or return a retryable status; do not accept requests and hold resources indefinitely.

### Deadlines and Cancellation

Set a deadline for the entire operation, not merely network reads. Check cancellation between chunks and before starting the next CPU-intensive step. For an active KDF, thread interruption does not always stop the provider's computation immediately; semaphores must still be released in `finally` and schedulers must cap actually running tasks.

Do not rely solely on client-supplied timeouts. The server sets its own maximum deadline and caps total CPU/disk work per operation. If an operation cannot stop safely mid-way, let it finish into staging and delete staging once the deadline is breached; never publish late results.

## 14. Resource Limits During Restore and Backup

Backups are often assumed trustworthy, yet files can be corrupted, altered, or originate from an environment with different policies. Restores must reapply limits just like imports.

Before and during restore:

- Verify manifest version, store ID, and checksums.
- Limit file count, directory count, and total bytes.
- Limit individual file sizes.
- Do not follow symbolic links or unsupported special files.
- Verify paths lie inside the restore staging root.
- Bound archive expansion if backups are packaged.
- Bound decryption costs and plaintext size.
- Validate schemas, record lengths, and indexes after reading.
- Publish the generation only after all restore validation passes.

Never let a manifest declare a huge file count or capacity and immediately allocate a matching list or array. Read entry by entry, check counts before appending, and stop at hard caps.

### Multi-Generation Backups

Keep separate quotas for backups and live data. A new backup must not fill the entire disk and block the application from writing transactions or logs. Retention can be enforced by generation count, age, and total bytes, yet cleanup must always preserve enough recovery points per policy.

If backups are encrypted, bound KDF/decryption under the same rules as user-supplied data. Never raise limits simply because a source is labeled backup.

## 15. Quota Monitoring and Anomaly Detection

Limits are useful only when the system observes actual usage. Track metrics by tenant, operation type, and resource class; avoid recording only a single service-wide total.

Useful metrics:

| Metric | Meaning |
|---|---|
| `stored_bytes` / `stored_files` | Storage size and file count counted toward quota |
| `reserved_bytes` / `reserved_files` | Resources currently reserved by incomplete operations |
| `staging_bytes` / `staging_files` | Unpublished temporary data |
| `upload_bytes_rejected` | Uploads exceeding `maxFileBytes` or `maxImportBytes` |
| `archive_entries_rejected` | Archives exceeding entry count or depth |
| `expanded_bytes` | Actual decompressed bytes |
| `plaintext_bytes` | Actual plaintext bytes produced |
| `kdf_active` / `kdf_rejected` | Running KDF count and requests rejected by admission control |
| `kdf_duration` | Key derivation latency |
| `decrypt_auth_failures` | Tag authentication failures |
| `cleanup_backlog` | Staging objects awaiting cleanup |

Set alerts when system-wide quotas near exhaustion, staging grows abnormally, KDF queues saturate continuously, or a tenant creates an unusual number of files.

### Controlled Logging

Log operation ID, internal tenant ID, resource budget, byte count, entry count, and rejection reason. Never log passwords, key bytes, plaintext, full ciphertext, or file contents. Avoid logging user-supplied filenames verbatim if they may contain sensitive data or control characters; use object IDs and encoded/escaped names.

Distinguish quota errors, format errors, authentication errors, and I/O errors in internal logs. For external APIs, standardize messages so they do not leak details aiding password guessing or probing exact states of sensitive objects.

## 16. Testing Limits and Abuse Scenarios

Tests must cover cases just below, equal to, and exceeding limits. A test that checks only small valid files does not prove bounded streams work.

### Test Matrix

| Scenario | Expected Outcome |
|---|---|
| Stream shorter than `maxBytes` | Copy completes and returns exact byte count |
| Stream equal to `maxBytes` | Copy completes after verifying EOF |
| Stream 1 byte larger than `maxBytes` | Rejected and caller deletes staging |
| `maxBytes` is `0`, empty stream | Succeeds with `0` bytes |
| `maxBytes` is `0`, non-empty stream | Rejected |
| Small declared size, long stream | Bounded stream still rejects |
| Empty files exceeding `maxFiles` | Stops before creating next file |
| Directory depth equal to `maxDepth` | Accepted per policy |
| Directory depth greater than `maxDepth` | Rejected |
| Archive with duplicate paths | Rejected without overwriting |
| Archive path traversal | Rejected; no files created outside staging |
| Archive with oversized entry | Stops when actual bytes exceed `maxEntryBytes` |
| Total expanded bytes exceed quota | Stops and deletes staging |
| Archive with thousands of empty entries | Stops per `maxEntries` |
| KDF header iterations exceed max | Rejected before running KDF |
| KDF slots full | Rejected or retried; no unbounded queue |
| Ciphertext missing GCM tag | Decryption fails |
| Invalid GCM tag | Plaintext never published |
| Plaintext exceeds `maxPlaintextBytes` | Stops and deletes staging |
| Crash mid-import | Live store has no half-finished objects; staging reconciled |
| Backup restore exceeds quota | Stops before publishing generation |

### Boundary Tests for Bounded Copy

With `maxBytes = 100`:

- A 99-byte stream must return `99`.
- A 100-byte stream must return `100`.
- A 101-byte stream must throw `SizeLimitExceededException`.
- Output in the 101-byte case may already hold 100 bytes; tests must verify the caller deletes staging.

Do not assert only the exception. Verify that quota reservations are released, staging files are deleted, and live destinations remain untouched.

### Concurrency and Quota Race Tests

Run multiple threads concurrently reserving near the quota ceiling. Total `committed + reserved` must never exceed `maxBytes` or `maxFiles`. For multi-process setups, test with separate processes to confirm ledgers/locks truly coordinate across processes; multi-threaded tests in one JVM are insufficient.

### KDF and Decryption Tests

Use valid fixtures alongside fixtures altered in each field:

- Unsupported KDF identifier.
- Iterations below minimum or above maximum.
- Invalid salt/nonce length.
- Ciphertext length overflowing or exceeding maximum.
- Tampered authentication tag.
- Tampered AAD header.
- Plaintext larger than max.
- Concurrent requests exceeding KDF concurrency.

Measure latency and resource usage at configured max thresholds to confirm policies do not starve normal requests.

## 17. Workflow for Handling a Safe Import

An import may combine upload, archive extraction, decryption, and file persistence. Carry a single operation budget through the entire pipeline rather than resetting limits at each step.

~~~mermaid
flowchart TD
    A["Receive request and apply server policy"] --> B["Admission control and reserve quota"]
    B --> C["Bounded read of ciphertext/archive"]
    C --> D["Validate envelope and archive header"]
    D --> E["Validate KDF cost and acquire KDF slot"]
    E --> F["Decrypt into private staging"]
    F --> G["Verify authentication tag"]
    G --> H["Extract with file/entry/expanded-byte caps"]
    H --> I["Validate paths, counts, sizes, checksums"]
    I --> J{"All limits satisfied?"}
    J -->|No| K["Delete staging and release reservation"]
    J -->|Yes| L["Force and publish generation"]
    L --> M["Commit quota with actual usage"]
    M --> N["Release worker and KDF slot"]
~~~

Actual ordering can vary by format. For instance, an archive may be extracted before decrypting if the format encrypts entries individually. Regardless of order, all steps must share one operation budget across ciphertext, expanded bytes, plaintext, file counts, temporary storage, and time.

If decryption succeeds yet extraction fails, never leave a plaintext archive in the live area. If extraction succeeds yet quota commit fails, roll back the generation or retain staging for reconciliation; never publish data that the ledger cannot record.

### Committing Quotas Together with Publication

Publishing files and updating the quota ledger are coupled state changes. If one succeeds while the other fails, state diverges. Use a transaction manager, single writer service, or recoverable manifest generation to bind them.

One design records total bytes, file count, and operation ID in the generation manifest. After a crash, reconciliation reads published manifests to update the ledger, or rolls back uncommitted generations. Never merely increment an in-memory counter and assume it is durable.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Trusting `Content-Length` or file metadata | Actual input can be larger | Count bytes in streams |
| Limiting only total bytes | Too many empty files exhaust inodes | Bound file counts and directory depth |
| Allocating buffers from header length | Memory exhaustion or overflow | Validate lengths upfront; stream in chunks |
| Checking `Files.size` once then copying | TOCTOU or file changes | Bounded reads and private staging |
| Using `Files.walk` and collecting all paths | Memory grows with entry count | `DirectoryStream` stopping immediately at cap |
| Following symlinks during quota scans | Reads/counts outside root; loops | `NOFOLLOW_LINKS` and private staging |
| Checking quota before writing without reserving | Concurrent writers exceed quota | Reservations/transactions |
| Limiting only compressed archive size | Decompression bomb | Limit expanded bytes and entry counts |
| Trusting `ZipEntry.getSize` | Metadata can be missing or forged | Count actual decompressed bytes |
| Unbounded archive path depth | Deep directory trees created | Max depth and name length limits |
| Writing archives directly to live store | Mid-way failure leaves partial data | Stage then validate/publish |
| Accepting arbitrary KDF parameters from files | CPU/RAM exhaustion | Allowlist and hard ceilings |
| Running KDF on unbounded thread pools | Queue/thread exhaustion | Admission control and bounded executors |
| Decrypting plaintext straight to destination | Invalid tag can still leave plaintext behind | Stage; publish only after `doFinal` |
| Treating `force` as a transaction | Data and metadata can diverge | WAL/manifests and publish protocols |
| Enforcing only per-request limits | Concurrent requests exhaust disk | Per-tenant and global budgets |
| Ignoring staging after crashes | Disk gradually fills | Leases, reconciliation, and bounded cleanup |
| Skipping quotas on restore | Backups can fill the store | Apply identical limits to restores |

## 19. Key Principles to Remember

- Treat all data from uploads, archives, encrypted envelopes, manifests, and backups as untrusted input.
- Enforce hard limits on bytes, file counts, directory depth, entry counts, plaintext, and KDF costs.
- Use `long` for byte counts and check before adding to avoid overflow.
- Inspect declared sizes for early rejection, yet still count actual bytes in streams.
- Never allocate arrays directly from lengths inside file headers.
- Limit file counts independently of total byte capacity.
- Never follow symbolic links when traversing untrusted data.
- Use reservations to prevent concurrent writers from overshooting quotas.
- Archives require max entries, max files, max entry bytes, max expanded bytes, and max depth.
- Compression ratio is only a secondary signal; expanded-byte caps are mandatory.
- Extract and decrypt into private staging; publish only after validation succeeds.
- Allowlist ciphers/KDFs and bound iterations, memory cost, parallelism, and key lengths.
- Limit KDF concurrency and use bounded worker queues.
- For AEAD, publish plaintext only after `doFinal` verifies the tag.
- Apply the same resource policies to imports, restores, and backups.
- Track used/reserved/staging bytes and file counts per tenant and globally.
- Staging cleanup must also be budgeted and crash-recoverable.
- Test below-limit, exact-limit, over-limit, concurrency races, archive bombs, and invalid tags.

## Self-Check Exercises

1. Why does limiting total bytes fail to prevent inode exhaustion?
2. Why are `Content-Length` and `Files.size` insufficient to protect a stream?
3. How does bounded copy detect a stream that is exactly one byte longer than `maxBytes`?
4. Why must overflow be checked before adding byte counts?
5. How do reservations resolve race conditions between two writers?
6. Why must per-request quotas be combined with per-tenant and global quotas?
7. What limits must be enforced when extracting ZIP archives?
8. Why must `ZipEntry.getSize` never be used as the sole metric?
9. What can compression ratios help detect, and which limits can they never replace?
10. Why do `normalize`/`startsWith` not prevent symlink races on their own?
11. Why do staging directories require private access permissions?
12. Why must KDF iterations and memory cost be bounded before execution?
13. How does a `Semaphore` help bound KDF concurrency?
14. Why can `Cipher.update` produce plaintext before the GCM tag is verified?
15. When is it permissible to publish plaintext after AEAD decryption?
16. Why must backup restores obey the same quotas as imports?
17. What states must be reconciled after a process crashes between publication and quota commit?
18. Which metrics help detect a tenant exhausting resources?

A secure file store must bound the actual cost of every operation as well as the aggregate cost of concurrent operations. Count bytes while streaming, count files while creating, validate KDF costs before running, keep unauthenticated data in staging, and publish only when the entire operation satisfies policy. When quotas and publish states are linked via transactions or reconciliation protocols, the system can reject oversized data while keeping the store consistent.
