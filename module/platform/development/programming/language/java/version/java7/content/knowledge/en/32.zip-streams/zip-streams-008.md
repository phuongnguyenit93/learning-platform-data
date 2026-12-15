# Bounding Paths and Resources When Extracting ZIPs in Java

## 1. Problem to Solve

Extracting a ZIP seems as simple as reading a `ZipEntry` and writing its bytes to a directory. Yet externally supplied archives can contain **path names crafted to escape the destination directory** (*Zip Slip*), tiny compressed files that expand into massive payloads (*ZIP bombs*), tens of thousands of entries, deeply nested paths, or mid-stream data corruption. Simply calling `Files.copy(...)` without validation can allow an application to overwrite out-of-scope files, fill disks, exhaust RAM, or leave incomplete output behind.

The goal is to build an extraction pipeline **within strict boundaries**: every entry may be written only inside the chosen destination; data volume, file count, and processing time must be bounded; on error, partial output is cleaned up and never published as valid.

This lesson focuses on APIs **still supported** in Java 17+ (`java.util.zip.ZipInputStream`, `ZipEntry`, `java.nio.file.Path`, `Files`, and try-with-resources). The same techniques and limits apply when using `ZipFile` or third-party libraries. This article covers **path and resource controls during extraction**, not creating ZIPs or surveying every ZIP API.

## 2. Threat Model: Which Inputs Are Untrusted?

A ZIP entry has at least a name and data. A valid name looks like `docs/guide.txt`; dangerous names include:

- `../secret.txt` or `folder/../../secret.txt`: `..` segments break out of the destination directory.
- `/etc/config` or OS-equivalent absolute paths: bypass the target directory if paths are joined carelessly.
- `C:\temp\file.txt`, `..\outside.txt`: variants with backslashes `\`, drive letters, or Windows-specific syntax.
- `a/b/c/...` with excessive depth: creates overly deep directory trees, triggering filesystem errors or exhausting resources.
- Duplicate entry names or file-vs-directory name collisions: can overwrite files or abort extraction mid-way.
- An entry with huge decompressed size, many tiny entries, or nested ZIPs: can exhaust CPU, disk space, memory, inodes, or processing time.

**Never trust `entry.getName()` as a safe path.** Entry names come from the archive, not from the OS for the destination directory. Nor do `getSize()` and `getCompressedSize()` enforce quotas: they may be `-1`, missing when read, or untrustworthy for security decisions.

A `.zip` extension also proves nothing about valid formatting, trustworthiness, or prior scanning. Always handle `IOException`/`ZipException`, validate business contents after extraction, and admit only fully processed data into the system.

## 3. Path Boundaries: Preventing Zip Slip

### 3.1. The Core Bug

Example of unsafe path joining (shown solely to recognize the bug; **never use on untrusted ZIPs**):

```java
Path output = destination.resolve(entry.getName());
Files.copy(zipInputStream, output);
```

With an entry named `../../outside.txt`, the resulting path can land outside `destination`. If the application holds broad write permissions, this bug can affect configuration files or other data. Attackers do not need to control the ZIP's filename on disk; they only control the **internal entry name**.

### 3.2. Proper Checking with `Path`

Given a trusted destination directory `root`, the minimum steps are:

1. Read and validate the entry name; for cross-platform inputs, reject absolute paths, NUL characters, `\`, `:`, and `.`/`..` segments. This is an **intentionally conservative policy**; not every rejected ZIP name is malicious.
2. Convert the valid name into a **relative** `Path`, enforcing length and directory-depth limits.
3. Compute `target = root.resolve(relative).normalize()`.
4. Proceed only if `target.startsWith(root)`. `Path.startsWith` compares **path segments**, unlike `String.startsWith` which can confuse `/data/safe` with `/data/safe-backup`.
5. **Validate before creating** directories or files. Use `CREATE_NEW` for files to prevent silently overwriting colliding entries.
6. Create files inside a **fresh, dedicated staging directory**, preventing untrusted processes or users from injecting symbolic links or altering structure between check and file open.

String/path checks alone are not enough: `normalize()` processes paths **syntactically**; it does not protect against pre-existing symbolic links in parent directories or filesystem race conditions (*TOCTOU*). Extracting directly into a shared directory lets a symlink redirect a path inside root to a location outside root even when `startsWith` returns true.

A more controllable approach is a **fresh staging directory under a trusted parent with restricted permissions**, creating no symlinks or hardlinks from ZIP contents. When adversaries can modify the same directory tree during extraction, use directory-relative safe opening such as `SecureDirectoryStream` where supported by the filesystem provider, or equivalent OS isolation; `Path` string checks alone cannot defeat races.

### 3.3. Names Requiring Explicit Policy

- **Separators:** standard ZIP names use `/`. To avoid divergent interpretations between Linux and Windows, the example in Section 6 rejects `\` and `:`, even when treated as ordinary characters on one platform.
- **Absolute paths and traversal:** check them even on single-OS deployments; never wait for file creation errors to block them.
- **Duplicate names, case sensitivity, Unicode, and filesystem-restricted characters:** depending on the OS, two distinct names may map to the same file. A `CREATE_NEW` policy or pre-publication collision detection prevents unintended overwrites.
- **Executables, extensions, and special names:** if business rules only accept CSV/JSON, enforce an allowlist after path checks; never execute extracted files by default.
- **Symlinks and external metadata:** `ZipInputStream` reads local headers and does not expose all central directory metadata, including external file attributes. The safe example below creates only directories and **regular files**, never restoring symlinks, permissions, or executable bits from the ZIP. Any library that restores symlinks/hardlinks must enforce its own validation policy.

## 4. Resource Limits: Mitigating ZIP Bombs and Denial of Service

A small input ZIP file does not mean small decompressed data. Compression handles repetitive data very efficiently, and archives can hold many entries. Count the **actual decompressed bytes** inside the `read(...)` loop and **check limits before calling `write(...)`**.

Independent limits to consider:

| Boundary | What to Restrict | Appropriate Measurement Point |
| --- | --- | --- |
| Input archive size | Oversized uploaded ZIP files | During upload/temp file write; `Files.size` works once a stable snapshot file exists |
| Entry count | Huge numbers of empty/tiny entries exhausting inodes, CPU | Increment counter after each `getNextEntry()` |
| Single entry size | One file decompressing too large | Add `n` on every read inside the entry |
| Total decompressed size | Many individually valid entries summing too large | Add `n` across **all** entries |
| Name length and depth | Path errors or overly deep directory trees | Check before creating files/directories |
| Time / CPU | Abnormally slow decompression | Deadlines, cancellation, I/O timeouts, execution-layer CPU quotas |
| Concurrent ZIPs | Multiple small archives exhausting total capacity | Worker pools, queues, and per-user/tenant quotas |
| Nested ZIPs | Bypassing limits via repeated extraction | Forbid automatic recursion or share one global quota across the entire tree |

**Important:** never rely solely on `ZipEntry.getSize()` or compression ratio. `ZipInputStream` reads local headers where size may still be unknown when `getNextEntry()` returns; metadata may also misrepresent how many bytes the application will process. High compression ratios can be legitimate for repetitive data; limits on **actual decompressed bytes**, entry count, and time are the core safeguards.

Use a fixed buffer (e.g., `byte[8192]`), never calling `readAllBytes()` on unbounded input; `transferTo(...)` and `Files.copy(...)` also provide no decompressed-byte quotas. When summing integers, use `long` and check before adding to avoid overflow. Per-stream limits do not replace disk quotas, CPU quotas, or external cancellation when handling concurrent sessions.

**Time:** checking `System.nanoTime()` inside each read loop is a *best-effort* control: it cannot unblock a stalled I/O call indefinitely. When reading directly from a network stream, enforce request size limits, socket/read timeouts, and server-layer task cancellation. When extracting a stable stored file, a deadline remains useful though not a hard CPU guarantee.

## 5. An Extraction Workflow Safe to Publish

A practical workflow suited for user-uploaded files:

1. **Accept bounded input:** authenticate/authorize, cap HTTP request size, save to an application-controlled temp file. Prevent external modifications during inspection and extraction.
2. **Create isolated staging** under a permission-controlled parent. Never write directly into primary data directories or overwrite active files.
3. **Iterate ZIP with controls:** validate **every entry's** path; enforce limits on entry count, per-entry size, total decompressed bytes, depth, and deadline. Use `CREATE_NEW` for new files.
4. **Fail closed on errors:** stop immediately on quota exceedance, invalid names, or corrupt ZIPs; close streams, delete staging, log concisely, and never publish partial output.
5. **Validate business content:** allowed file types, schemas, trusted-source checksums/signatures if required by the product, and malware scanning where appropriate. Successful extraction alone does not establish trust.
6. **Publish after verification:** move verified data to its final destination cleanly, avoiding unintended overwrites; handle rollbacks and storage quotas. If atomic renaming is needed, ensure filesystem/destination conditions permit atomic move; never assume every `move` is atomic.

A ZIP parser is **not** an OS sandbox. Least-privilege user/process isolation, disk quotas, worker limits, private temp areas, and monitoring together provide defense in depth. Do not recursively extract ZIPs inside ZIPs unless required and governed by a global quota.

## 6. Java 17+: Runnable Program with Concrete Limits

The following example generates three self-testing archives: a valid ZIP, an entry attempting to escape the target directory, and an entry exceeding the decompressed byte threshold. Extraction runs inside a fresh staging directory, creates only regular files/directories, caps per-entry and total bytes, and cleans up on error.

**Illustrative limits:** ZIP on disk ≤5 MiB; up to 256 entries; ≤1 MiB/entry; ≤4 MiB decompressed bytes/ZIP; max 16 directory levels; entry name ≤240 UTF-16 chars; 20-second inspection deadline. These figures are for learning and must be calibrated to actual system requirements and risks.

Save verbatim as **`SafeZipDemo.java`**:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Comparator;
import java.util.List;
import java.util.stream.Stream;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public final class SafeZipDemo {
    private static final long MAX_ARCHIVE = 5L * 1024 * 1024;
    private static final long MAX_ENTRY = 1L * 1024 * 1024;
    private static final long MAX_TOTAL = 4L * 1024 * 1024;
    private static final int MAX_ENTRIES = 256;
    private static final int MAX_DEPTH = 16;
    private static final long MAX_TIME_NANOS = 20_000_000_000L;

    public static Path extract(Path archive, Path trustedParent) throws IOException {
        if (Files.size(archive) > MAX_ARCHIVE) {
            throw new IOException("ZIP input exceeds limit");
        }
        if (!Files.isDirectory(trustedParent, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Trusted parent must be a real directory");
        }

        Path stage = Files.createTempDirectory(trustedParent, "unzipped-");
        try {
            int entries = 0;
            long total = 0;
            long started = System.nanoTime();
            try (ZipInputStream zip = new ZipInputStream(
                    Files.newInputStream(archive), StandardCharsets.UTF_8)) {
                ZipEntry entry;
                byte[] buffer = new byte[8192];
                while ((entry = zip.getNextEntry()) != null) {
                    if (++entries > MAX_ENTRIES) {
                        throw new IOException("Too many ZIP entries");
                    }
                    checkDeadline(started);
                    Path target = checkedTarget(stage, entry.getName());
                    if (entry.isDirectory()) {
                        // Reject a directory entry that unexpectedly contains payload.
                        if (zip.read(buffer) != -1) {
                            throw new IOException("Directory entry contains data");
                        }
                        Files.createDirectories(target);
                    } else {
                        Files.createDirectories(target.getParent());
                        long entryBytes = 0;
                        try (OutputStream out = Files.newOutputStream(target,
                                StandardOpenOption.CREATE_NEW,
                                StandardOpenOption.WRITE)) {
                            int n;
                            while ((n = zip.read(buffer)) != -1) {
                                checkDeadline(started);
                                if (entryBytes > MAX_ENTRY - n || total > MAX_TOTAL - n) {
                                    throw new IOException("Uncompressed data exceeds limit");
                                }
                                out.write(buffer, 0, n);
                                entryBytes += n;
                                total += n;
                            }
                        }
                    }
                    zip.closeEntry();
                }
            }
            return stage;
        } catch (IOException | RuntimeException failure) {
            try {
                deleteTree(stage);
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    private static void checkDeadline(long started) throws IOException {
        if (System.nanoTime() - started > MAX_TIME_NANOS) {
            throw new IOException("ZIP processing deadline exceeded");
        }
    }

    private static Path checkedTarget(Path root, String name) throws IOException {
        if (name.isBlank() || name.length() > 240 || name.startsWith("/")
                || name.indexOf('\\') >= 0 || name.indexOf(':') >= 0
                || name.indexOf('\0') >= 0) {
            throw new IOException("Unsafe ZIP entry name: " + name);
        }
        String[] segments = name.split("/", -1);
        int depth = 0;
        for (int i = 0; i < segments.length; i++) {
            String part = segments[i];
            if (part.isEmpty() && i == segments.length - 1) {
                continue;
            }
            if (part.isEmpty() || part.equals(".") || part.equals("..")) {
                throw new IOException("Unsafe ZIP path segment: " + name);
            }
            depth++;
        }
        if (depth == 0 || depth > MAX_DEPTH) {
            throw new IOException("ZIP path depth exceeds limit");
        }
        try {
            Path relative = Path.of(name).normalize();
            Path target = root.resolve(relative).normalize();
            if (relative.isAbsolute() || !target.startsWith(root)) {
                throw new IOException("ZIP path escapes destination");
            }
            return target;
        } catch (InvalidPathException failure) {
            throw new IOException("Invalid ZIP entry path", failure);
        }
    }

    private static void deleteTree(Path root) throws IOException {
        try (Stream<Path> paths = Files.walk(root)) {
            List<Path> deletionOrder = paths.sorted(Comparator.reverseOrder()).toList();
            for (Path path : deletionOrder) {
                Files.deleteIfExists(path);
            }
        }
    }

    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("zip-limits-demo-");
        try {
            Path good = work.resolve("good.zip");
            try (ZipOutputStream zip = new ZipOutputStream(
                    Files.newOutputStream(good), StandardCharsets.UTF_8)) {
                zip.putNextEntry(new ZipEntry("docs/"));
                zip.closeEntry();
                zip.putNextEntry(new ZipEntry("docs/hello.txt"));
                zip.write("Hello ZIP".getBytes(StandardCharsets.UTF_8));
                zip.closeEntry();
            }
            Path result = extract(good, work);
            System.out.println("Valid: " + Files.readString(result.resolve("docs/hello.txt")));

            Path traversal = work.resolve("traversal.zip");
            try (ZipOutputStream zip = new ZipOutputStream(
                    Files.newOutputStream(traversal), StandardCharsets.UTF_8)) {
                zip.putNextEntry(new ZipEntry("../escape.txt"));
                zip.write("blocked".getBytes(StandardCharsets.UTF_8));
                zip.closeEntry();
            }
            try {
                extract(traversal, work);
                System.out.println("Traversal: NOT BLOCKED");
            } catch (IOException expected) {
                System.out.println("Traversal: blocked");
            }

            Path expansion = work.resolve("expansion.zip");
            try (ZipOutputStream zip = new ZipOutputStream(
                    Files.newOutputStream(expansion), StandardCharsets.UTF_8)) {
                zip.putNextEntry(new ZipEntry("large.bin"));
                byte[] zeros = new byte[8192];
                for (int i = 0; i < 129; i++) {
                    zip.write(zeros);
                }
                zip.closeEntry();
            }
            try {
                extract(expansion, work);
                System.out.println("Expansion: NOT BLOCKED");
            } catch (IOException expected) {
                System.out.println("Expansion: blocked");
            }
        } finally {
            deleteTree(work);
        }
    }
}
```

Run from the directory containing the file:

```bash
javac -encoding UTF-8 SafeZipDemo.java
java SafeZipDemo
```

Expected stdout, independent of temporary directory path:

```text
Valid: Hello ZIP
Traversal: blocked
Expansion: blocked
```

The program has been compiled and run on **JDK 21** and is compatible with Java 17+ syntax. The third scenario writes 129 blocks of 8,192 bytes each (1,056,768 decompressed bytes), exceeding the 1 MiB/entry cap even though zero-filled data compresses down tiny. The traversal scenario is blocked **before any output file is created**. On exception, the program attempts to delete staging; if cleanup fails, the cleanup error is attached as a `suppressed exception` so the caller still sees the root cause.

### 6.1. Explaining Decisions in the Code

- `Files.size(archive)` checks the size of the **input file already saved on disk**. The prerequisite is that the archive is stored in an application-controlled area and **cannot be modified concurrently**; for HTTP uploads, enforce byte limits while receiving data rather than relying only on `Files.size` afterwards.
- `Files.createTempDirectory(trustedParent, ...)` creates a fresh staging directory. `trustedParent` must be a real directory that is sufficiently private with proper permissions. This code is not a standalone solution for filesystems where attackers have permission to alter parent directories.
- `checkedTarget` enforces naming rules, blocks `.`/`..`, checks depth, `normalize()`, and `startsWith(root)`. These are complementary layers: suspicious names are rejected early, and the resolved path is verified again before creation.
- For file entries, `CREATE_NEW` refuses to overwrite existing files, including duplicate entries with the same name. For directories, `createDirectories` allows previously created directories.
- An entry marked as a directory that unexpectedly contains bytes is **rejected**; do not call `closeEntry()` to skip uninspected directory payload, because skipping could decompress data outside the byte counters.
- For file entries, bytes returned from `zip.read(buffer)` are counted against both per-entry and total limits. The condition `entryBytes > MAX_ENTRY - n` prevents integer addition overflow; excess bytes are never written.
- When an entry reaches EOF, `closeEntry()` moves to the next entry. `try-with-resources` guarantees streams close even on error. Archives with invalid checksums or structure may throw `ZipException`/`IOException` and get rejected.
- `deleteTree(...)` uses `Files.walk`, which **does not follow symbolic links** by default, sorting so files delete before directories. The `main` example cleans up the entire test area, while `extract` deletes staging on failure.

**Example limitations:** thresholds are hardcoded for learning; this is not a complete upload service. Production systems need request-body caps, storage quotas, directory permissions, concurrency limits, cancellation handling, logging, and verified-data publication workflows. The deadline check in code is *best effort*. The example also does not verify digital signatures, scan for malware, or validate business semantics of each file.

## 7. When Using `ZipFile` Instead of `ZipInputStream`

If the input is already a stable ZIP on disk and entry lookup by name is needed, `ZipFile` can be more convenient. It reads the ZIP central directory and provides `getEntry(name)`, `entries()`, and `getInputStream(entry)`. However, **`ZipFile` does not inherently prevent Zip Slip or ZIP bombs**: every entry written to disk still needs `checkedTarget`, actual-read byte quotas, entry-count quotas, isolated staging, and error handling.

With `ZipInputStream`, metadata typically comes only from local headers as each entry is read. `getSize()` may return `-1`; never assume full information is available at the top of the loop. With `ZipFile`, directory metadata allows earlier rejection, yet does not replace counting actual decompressed bytes. Never treat opening a ZIP cleanly as proof of signature, origin, or content safety.

## 8. Failure Scenarios and Testing Checklist

| Test Scenario | Expected Behavior |
| --- | --- |
| `../outside.txt`, `a/../../b.txt`, absolute paths | Reject before writing any file |
| `..\outside.txt`, `C:\temp\x.txt` | Never write via Windows or host path interpretation |
| Duplicate file entries, or collisions under filesystem rules | Reject overwrites or handle duplicates via an explicit policy |
| Subdirectory is a symlink pointing outside | Do not follow links; in the example, operate only inside trusted isolated staging |
| Single entry expands past limit | Stop, delete partial file/chunk and staging |
| Many entries exceed total bytes or entry count | Stop, do not publish data |
| Directory entry containing unexpected data | Reject without skipping an unbounded stream |
| Corrupt ZIP, bad CRC, read exception | Stop, close resources, delete staging |
| Impact of nested ZIPs | Do not recursively extract automatically; if needed, enforce a shared quota |
| Out of disk space, permission errors, deadline, client disconnect | Never treat extraction as succeeded; clean up and log |
| Two concurrent requests | Separate staging and global/concurrency quotas |
| Archive containing JavaScript, executables, or config files | Enforce allowlists, content-type validation, and post-extraction permissions |

Always test on both **Linux and Windows** if the product runs cross-platform: filenames, case sensitivity, forbidden characters, symbolic links, and absolute paths differ. If users can freely name files, design an explicit rename/reject policy; never silently collapse two distinct names onto the same path.

## 9. Common Implementation Mistakes

1. **Calling only `normalize()` before writing:** you must also block traversal, verify root containment, and handle symlinks and races.
2. **Using `String.startsWith` on paths:** use `Path.startsWith` to compare by directory segments.
3. **Trusting size metadata:** limits must measure actual decompressed bytes read; `getSize()` can be `-1` and untrustworthy.
4. **Capping only per-entry size:** many tiny files can exceed total bytes or exhaust inodes; enforce global and entry-count quotas.
5. **Calling `readAllBytes()`/`transferTo()` on unknown ZIPs:** can allocate or write unbounded data.
6. **Using `closeEntry()` to skip unmeasured payloads:** can consume decompression resources outside counters; govern skip paths too.
7. **Extracting directly into the final destination directory:** failures easily leave half-written files, corrupt data, or overwrites.
8. **Allowing others to modify the staging directory:** syntactically safe paths can still be redirected via symlinks/TOCTOU.
9. **Treating a loop timeout as a hard timeout:** blocked I/O still requires application-layer cancellation and infrastructure limits.
10. **Recursive extraction without a global budget:** nested ZIPs can bypass single-archive quotas.

## 10. Official Documentation and Further Reading

- [Java SE — `ZipInputStream`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipInputStream.html): `getNextEntry`, `read`, `closeEntry`, and local header metadata.
- [Java SE — `ZipFile`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/ZipFile.html): looking up entries by name and reading from a ZIP on disk.
- [Java SE — `Path`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Path.html): `resolve`, `normalize`, `startsWith`.
- [Java SE — `Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): creating temp directories, opening streams, creating new files, filesystem operations.
- [OWASP Web Security Testing Guide — Upload of Malicious Files](https://owasp.org/www-project-web-security-testing-guide/): learn about archive upload risks, symlinks, ZIP bombs, and testing.

**Remember:** validate **entry names before creation**, extract into **isolated trusted staging**, enforce **actual-read quotas** per entry and per archive, and **publish only complete, valid results**. All three layers must work together.
