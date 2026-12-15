# ZIP Format Limits and Large Archives (Java 7+)

## 1. Understanding the Problem

A `.zip` file may hold a few huge files or hundreds of thousands of small ones. The question “how many GB can a ZIP hold?” has no single answer: you must distinguish **individual entry size**, **total archive size**, **entry count**, **index table size**, and **reader/writer software capabilities**.

In modern Java, `java.util.zip` remains useful for creating and reading large ZIPs. The governing principles are **ZIP64 for size-representation limits**, **streaming data to avoid loading entire files into RAM**, **resource management**, **compatibility testing**, and **resource limits when handling untrusted ZIPs**. ZIP64 is not a new compression algorithm.

## 2. ZIP Structure and the Origin of Limits

A standard ZIP consists of the following components:

```text
[Local file header][Entry 1 data][Data descriptor if used]
[Local file header][Entry 2 data][Data descriptor if used]
...
[Central directory: entry info and offsets]
[ZIP64 EOCD + locator if needed]
[End of central directory (EOCD)]
```

- **Local file header** precedes each entry's data. When writing sequentially without knowing the final CRC/size upfront, extra information may follow the entry content as a `data descriptor`.
- **Central directory** sits near the end of the ZIP, storing the entry list, sizes, CRC, compression method, and offsets so tools can locate each item.
- **EOCD** marks the end of the central directory and stores summary counts. Because the central directory is finalized at the end, a ZIP stream aborted before `finish()`/`close()` may be unreadable even if entry data was already written.

The “classic” ZIP format uses many **16-bit** or **32-bit unsigned** integer fields. Thus limits stem from the bit-width of metadata fields, not because Java's `InputStream` can only read 4 GB.

| Classic ZIP Field | Width | Classic Representation Threshold | Impact |
| --- | ---: | --- | --- |
| Compressed/uncompressed size of **one entry** | 32 bit | `0xFFFFFFFF` = 4,294,967,295 bytes (~4 GiB) | Large files require ZIP64 |
| Offset to entry header, central directory size/offset | 32 bit | Near 4 GiB | Even small entries may need ZIP64 if the archive is large enough |
| Total entry count in EOCD | 16 bit | `0xFFFF` = 65,535 | High-entry-count archives need ZIP64 metadata beyond this threshold; implementations may use the boundary value as a ZIP64 sentinel |
| Entry name, comment, and some extra field lengths | 16 bit (in bytes) | Max 65,535 bytes for each respective field | **ZIP64 does not remove these name/comment limits** |

**Unit note:** `4 GiB = 4 × 1,024³ = 4,294,967,296 bytes`; decimal `4 GB` is `4,000,000,000 bytes`. References to a “4 GB limit” usually refer to the ~**4 GiB** boundary of 32-bit fields.

## 3. What Does ZIP64 Solve?

**ZIP64** extends metadata with **64-bit** fields and extended records—specifically the **ZIP64 extended information extra field**, **ZIP64 end of central directory record**, and **ZIP64 locator**. When classic fields cannot represent a value, the ZIP stores the true value in ZIP64 metadata.

ZIP64 is used when one or more conditions occur:

1. An entry's compressed or uncompressed size exceeds 32-bit representation.
2. The central directory offset or size exceeds 32-bit representation because the archive is too large.
3. The entry count exceeds the classic EOCD counter's representation.

For example, a 9 GiB ZIP holding three 3 GiB videos may still require ZIP64 due to **offsets** and total archive size. Conversely, a 700 MiB archive holding over 70,000 entries may require ZIP64 due to **entry count**. Each scenario hits a different metadata field.

**In Java practice:** modern OpenJDK/Oracle JDK builds support ZIP64 in `java.util.zip`; `ZipOutputStream` automatically emits the necessary metadata when size/entry-count thresholds are met. The API does not require calling `setZip64(true)`. However, the Java specification allows some `java.util.zip` implementations to support ZIP64 as an optional feature: when running on an unfamiliar Java runtime, **verify the runtime and test reading back large archives**.

ZIP64 does **not** make archives infinite: library, memory, disk, file system, processing time, entry name limits, partner software compatibility, and operational design remain practical limits. ZIP tools lacking ZIP64 support may reject or misread large archives.

## 4. Choosing the Right Java API

| API | Purpose | Notable Characteristics for Large Archives |
| --- | --- | --- |
| `ZipOutputStream` | Writes entries sequentially to an `OutputStream` | Streams content incrementally; writes central directory on completion; requires `close()`/`finish()`. Per-entry management metadata still consumes resources if entry counts are huge. |
| `ZipInputStream` | Reads entries sequentially from a stream | Ideal for network/stream input; no need to load the whole archive. Reads from local headers rather than the full central directory; some metadata may be unknown during reading. |
| `ZipFile` | Opens an archive file on disk and looks up entries | Reads the central directory; `getEntry(name)`/`getInputStream(entry)` are convenient for selective access; must be closed and consider metadata memory cost with massive entry counts. |
| `ZipEntry` | Represents an entry's metadata | `getSize()`, `getCompressedSize()` use `long`; may return `-1` when unknown, especially during sequential streaming. |
| `Files.newInputStream`, `Files.newOutputStream`, `InputStream.transferTo` | Buffered byte transfer | Avoids storing entire entries in heap byte arrays. `transferTo` arrived in Java 9; the examples below use Java 17+. |

### DEFLATED vs. STORED

- `ZipEntry.DEFLATED` is standard DEFLATE compression; `ZipOutputStream` can compute compressed size and CRC while writing. For new entries, you normally **do not need** to call `setSize()`, `setCompressedSize()`, or `setCrc()` beforehand.
- `ZipEntry.STORED` keeps content uncompressed. Before `putNextEntry()`, Java requires the exact **size, compressed size, and CRC-32** of the entry; these usually must be computed in a prior pass. `STORED` fits already-compressed data with known metadata, though it does not automatically save RAM.
- ZIP64 is **how sizes/offsets are stored**, independent of DEFLATED/STORED. ZIP64 does not mandate stronger compression and does not guarantee a smaller ZIP file.

## 5. Runnable Example: Creating a ZIP from a Large File Without Holding It in RAM

Create `LargeZipExample.java`:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.ZipEntry;
import java.util.zip.ZipFile;
import java.util.zip.ZipOutputStream;

public class LargeZipExample {
    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java LargeZipExample <input-file> <new-zip-file>");
        }

        Path input = Path.of(args[0]);
        Path output = Path.of(args[1]);
        if (!Files.isRegularFile(input)) {
            throw new IOException("Input is not a regular file: " + input);
        }

        try (InputStream in = new BufferedInputStream(
                    Files.newInputStream(input));
             ZipOutputStream zip = new ZipOutputStream(
                    new BufferedOutputStream(Files.newOutputStream(
                            output,
                            StandardOpenOption.CREATE_NEW,
                            StandardOpenOption.WRITE)),
                    StandardCharsets.UTF_8)) {

            ZipEntry entry = new ZipEntry(input.getFileName().toString());
            zip.putNextEntry(entry);  // DEFLATED by default
            in.transferTo(zip);       // Stream read/write, no readAllBytes()
            zip.closeEntry();
        } // close() finalizes the central directory and closes the file

        try (ZipFile check = new ZipFile(
                output.toFile(), StandardCharsets.UTF_8)) {
            ZipEntry entry =
                    check.getEntry(input.getFileName().toString());
            if (entry == null) {
                throw new IOException("Entry missing from ZIP");
            }
            System.out.println(
                    "ZIP created; entry metadata read successfully.");
        }
    }
}
```

Compile and run with JDK 17+ (replace `large.bin` with an actual file path; `archive.zip` must not already exist):

```bash
javac -encoding UTF-8 LargeZipExample.java
java LargeZipExample large.bin archive.zip
```

On success, stdout is exact:

```text
ZIP created; entry metadata read successfully.
```

**Explanation:**

1. `transferTo(zip)` streams data incrementally without allocating an array sized to the original file. A 6 GiB file is still processed chunk by chunk; RAM pressure mainly comes from buffers, compressor state, and ZIP metadata.
2. `ZipOutputStream` defaults to DEFLATED, updates entry info while writing, and finalizes the ZIP structure on close. On a JDK with ZIP64, extended fields are emitted as needed; no upfront CRC/size calculation is needed for DEFLATED.
3. `StandardOpenOption.CREATE_NEW` refuses to overwrite an existing `archive.zip`. In real applications, write to a temporary file, verify it, and rename upon completion to avoid publishing an incomplete archive on mid-run errors.
4. `ZipFile` reopens and looks up the entry from the central directory. This example only verifies that **metadata is readable**, not byte-by-byte content, end-to-end hashes, or compatibility with other software.
5. Time and compression ratio depend on the data. Already-compressed video/JPEG files rarely shrink noticeably; repetitive text can shrink dramatically. Never infer decompressed size from ZIP file size.

## 6. Runnable Example: Streaming a ZIP Scan and Blocking Over-Quota Decompression

An input archive might declare a small size or `getSize() == -1`, yet decompress into huge numbers of bytes. Therefore **you must count actual bytes read**, in addition to checking metadata. The example below **only scans without extracting to disk**, using illustrative limits for a system (adjust to match real requirements).

Create `BoundedZipScan.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

public class BoundedZipScan {
    private static final int MAX_ENTRIES = 100_000;
    private static final long MAX_ENTRY_BYTES =
            2L * 1024 * 1024 * 1024;  // 2 GiB
    private static final long MAX_TOTAL_BYTES =
            8L * 1024 * 1024 * 1024;  // 8 GiB

    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Usage: java BoundedZipScan <zip-file>");
        }

        long totalBytes = 0;
        int entries = 0;
        byte[] buffer = new byte[8192];

        try (ZipInputStream zip = new ZipInputStream(
                Files.newInputStream(Path.of(args[0])),
                StandardCharsets.UTF_8)) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                if (++entries > MAX_ENTRIES) {
                    throw new IOException("Too many ZIP entries");
                }
                if (entry.getSize() > MAX_ENTRY_BYTES) {
                    throw new IOException("Declared entry too large");
                }

                long entryBytes = 0;
                int read;
                while ((read = zip.read(buffer)) != -1) {
                    entryBytes += read;
                    totalBytes += read;
                    if (entryBytes > MAX_ENTRY_BYTES
                            || totalBytes > MAX_TOTAL_BYTES) {
                        throw new IOException(
                                "Decompressed data quota exceeded");
                    }
                }
                zip.closeEntry();
            }
        }

        System.out.printf(
                "Entries: %d, uncompressed bytes: %d%n",
                entries, totalBytes);
    }
}
```

```bash
javac -encoding UTF-8 BoundedZipScan.java
java BoundedZipScan archive.zip
```

Stdout has the form `Entries: <count>, uncompressed bytes: <bytes>`; actual values depend on the archive. The program caps **entry count, per-entry size, and total decompressed bytes** even when metadata is unknown. It does not by itself enforce time/CPU limits, compression ratios, directory depth, or signature verification; when used in an upload-accepting service, add appropriate limits and cancellation mechanisms.

**Key distinction:** `ZipInputStream` follows local headers and lacks full central directory metadata; it is a good choice for sequential processing, **not a substitute** for full archive structure validation using a suitable reader when the application needs to inspect/look up the central directory. Avoid `readAllBytes()` for large or untrusted entries: it can allocate massive heap memory and trigger `OutOfMemoryError`.

## 7. Operational Limits That Still Apply with ZIP64

### 7.1. File Systems, Disk Space, and Network Transfers

- Check disk space **during** creation/extraction; total decompressed data can far exceed the ZIP size. File system or container quotas can block huge files even when ZIP64 allows them.
- Expect I/O errors, out-of-space conditions, network drops, source files changing during compression, or truncated uploads. Successful compression requires closing the stream and verifying the complete ZIP file was written.
- Write to a temporary file and publish the final file only after completion. If you must guarantee no broken files are released, add archive extraction/test verification and clean up temp files on failure.
- When transferring large ZIPs over the network or storing on object storage, use multipart/resumable uploads and verify sizes/checksums per storage capabilities; ZIP64 does not solve interrupted transfers.

### 7.2. Entry Count and Metadata Memory

- Streaming **one** large entry avoids heap usage proportional to entry size, but **millions of entries** create numerous metadata objects, filenames, and central directory records. RAM, file handles, archive open time, and indexing can become bottlenecks.
- If an application needs to look up a few entries in a completed ZIP, `ZipFile` is usually far better than repeatedly scanning the entire archive with `ZipInputStream`.
- If you must sequentially process input not yet on disk, `ZipInputStream` is a better fit; it does not support random access to later entries.
- When packaging vast numbers of tiny files, consider splitting into multiple manageable archives and checking recovery/partner requirements. Splitting into multiple **independent ZIPs** differs from a multi-volume “split ZIP”; do not assume every Java library understands multi-volume archives.

### 7.3. ZIP64 Compatibility, Compression Methods, and Filenames

- Not every tool claiming “ZIP support” handles ZIP64, split-volume ZIPs, password/AES-encrypted ZIPs, or every compression method. Standard `java.util.zip` focuses on **STORED/DEFLATED**; do not assume it can read every ZIP extension.
- Choose UTF-8 when creating entry names (`StandardCharsets.UTF_8`) and test reading on target systems. ZIP has a UTF-8 flag mechanism; when enabled, a caller-supplied charset on `ZipFile`/`ZipInputStream` does not override UTF-8-marked names.
- Entry names inside a ZIP sensibly use `/` as the internal path separator; do not record raw absolute paths from the source machine. Length limits on names and some comment fields are **byte counts**, not Unicode character counts.
- CRC-32 detects accidental corruption, **not malicious tampering**. For distribution packages requiring integrity/provenance, use verifiable cryptographic hashes and signatures outside the ZIP.

## 8. Untrusted ZIPs: Risks That Scale with Size

**ZIP bomb:** A tiny archive that decompresses into massive byte counts or huge entry counts; high compression ratios exhaust CPU, RAM, and disk. Do not check only ZIP file size or `ZipEntry.getSize()`. Count actual bytes, cap per-entry size, total entries, total bytes, processing time, and resource budgets. Sample limits in `BoundedZipScan` are illustrative only.

**ZIP Slip/path traversal:** Entries named like `../../outside.txt`, absolute names, or OS-specific path variants can cause extractors to write outside the destination directory. Any program writing entries to disk must at minimum normalize and check containment:

```java
Path root = Path.of("extract").toAbsolutePath().normalize();
Path target = root.resolve(entry.getName()).normalize();
if (!target.startsWith(root)) {
    throw new IOException("Entry escapes extraction root");
}
```

This is **only one path check step**, not a complete secure extractor: you must handle platform-specific dangerous names, pre-existing or archive-created symlinks in the destination directory, path modification races (TOCTOU), name collisions, file overwrites, and resource limits. In practice, extract inside an isolated directory controlled by the program, reject unauthorized links, prevent overwriting critical files, and publish results only after validation.

**Corrupt/maliciously malformed archives:** Catch `IOException`/`ZipException`, close resources, and never treat declared metadata as truth; avoid leaving half-extracted files in active use. When strict verification of a critical package is required, test reading all contents, verify trusted-source checksums/signatures, and inspect structure with a compatible tool.

## 9. Scenario Decision Table

| Scenario | Sensible Approach | Why |
| --- | --- | --- |
| Compressing a 6 GiB log | `ZipOutputStream` + stream + ZIP64-capable runtime | Single entry exceeds classic size range; avoids loading log into heap |
| Compressing 100,000 small JSONs | ZIP64 + monitor entry count/memory; optionally split into independent ZIPs | Entry counter limit; central directory overhead |
| Reading one specific file inside a 20 GiB ZIP on disk | `ZipFile.getEntry()` + `getInputStream()` | Looks up via central directory and reads only the selected entry |
| Receiving an archive over an HTTP stream | `ZipInputStream` + byte/entry quotas + timeouts | Sequential read without saving the whole ZIP first; metadata may be incomplete |
| Accepting user-uploaded ZIPs and extracting | Path validation, symlink controls, quotas, isolated staging | Prevents traversal, ZIP bombs, and unsafe overwrites |
| Sending large ZIPs to a third party | Test extraction with the recipient's exact tool and version | ZIP64/compression support varies across software |

## 10. Common Mistakes to Avoid

1. **Confusing “archive > 4 GiB” with “each entry > 4 GiB”.** Offsets, central directory size, and entry count can all trigger ZIP64.
2. **Assuming switching to ZIP64 is enough.** Reader software, disk quotas, resource limits, and security checks still govern viability.
3. **Using `int` to sum sizes.** Use `long` for byte counts; check bounds before adding to avoid overflow in general-purpose code.
4. **Using `readAllBytes()`/`ByteArrayOutputStream` for large files.** Stream chunks instead; do not treat `getSize() == -1` as a zero-byte file.
5. **Using STORED without exact upfront CRC and size.** Choose DEFLATED for easier streaming, or compute metadata in one pass before writing STORED.
6. **Forgetting to close `ZipOutputStream`.** Central directory/EOCD may remain unwritten; an unclosed archive is invalid.
7. **Trusting declared paths and sizes from unknown ZIPs.** Enforce real runtime quotas, validate paths, and block symlinks/overwrites.
8. **Assuming CRC-32 guarantees authenticity.** CRC does not replace digital signatures or authentication mechanisms.
9. **Not testing ZIP64 against the receiving software.** A file generated cleanly on your JDK may still be rejected by external tools.

## 11. Pre-Production Checklist

- [ ] Clearly define **entry**, **archive**, **entry count**, and decompressed byte limits for the workload.
- [ ] Verify the Java runtime and recipient tools support ZIP64 when needed.
- [ ] Use streams and `long`, avoid loading full entries into RAM; close all resources with try-with-resources.
- [ ] Finalize/close the ZIP, check disk space, and verify the archive before publishing.
- [ ] For untrusted ZIPs: block path traversal/symlinks, limit entries, total bytes, CPU/time, and prevent unintended overwrites.
- [ ] Test with realistic data: files larger than 4 GiB, more than 65,535 entries, truncated ZIPs, highly compressible payloads, Unicode names, and target systems.

## References

- [PKWARE — ZIP File Format Specification (APPNOTE, official specification)](https://www.pkware.com/documents/casestudies/APPNOTE.TXT)
- [Oracle Java SE — `java.util.zip` package](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/package-summary.html)
- [Oracle Java SE — `ZipOutputStream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipOutputStream.html)
- [Oracle Java SE — `ZipInputStream`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipInputStream.html)
- [Oracle Java SE — `ZipFile`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipFile.html)
- [Oracle Java SE — `ZipEntry`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipEntry.html)
- [OWASP WSTG — Upload of Malicious Files (archive traversal and ZIP bombs)](https://wstg.owasp.org/latest/4-Web_Application_Security_Testing/10-Business_Logic/09-Upload_of_Malicious_Files/)
