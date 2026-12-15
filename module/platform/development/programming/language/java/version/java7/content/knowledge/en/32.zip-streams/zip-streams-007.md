# Checking for Corrupt Data and Output Size When Reading ZIP Streams in Java

## 1. Objective

When processing `.zip` files, an application needs to verify **two independent concerns**:

1. **Data integrity:** can each entry's content be read and decompressed, and does it match the CRC-32 and size declared by the ZIP format?
2. **Decompressed output size:** do the actual decompressed bytes stay within the allowed budget, even when the compressed input is very small?

For example, a 2 MB ZIP file can expand to hundreds of MB or many GB. Checking `Files.size(archive)` or `ZipEntry.getCompressedSize()` **does not replace** counting *decompressed* bytes. Conversely, counting bytes alone does not verify CRC or the structural validity of the entire ZIP.

This lesson uses APIs still supported in modern Java: `ZipInputStream`, `ZipOutputStream`, `ZipEntry`, `ZipException`, `ZipFile`, `CRC32`, `InputStream`, and try-with-resources. These are standard capabilities of `java.util.zip` applicable to Java applications today.

## 2. Where Can ZIP Data Be Corrupt?

A ZIP entry typically carries data and metadata such as name, compression method, uncompressed/compressed sizes, and CRC-32. Depending on how the ZIP was created, these fields may reside in the local file header, data descriptor, or central directory.

| Signal | Meaning During Inspection | Limitations to Remember |
| --- | --- | --- |
| `ZipEntry.getSize()` | Declared **uncompressed** size | May be `-1` if unknown; do not use as a read limit |
| `ZipEntry.getCompressedSize()` | Declared **compressed** data size | May be `-1` during streaming; not the output size |
| `ZipEntry.getCrc()` | Declared CRC-32 of decompressed content | May be `-1` before known; CRC is not a signature or authentication code |
| `CRC32.update(...)` / `getValue()` | CRC-32 computed on **actually decompressed** bytes | Catches many accidental errors; does not prevent someone from intentionally altering data and updating CRC |
| Total bytes returned by `read(...)` | Measured output size | Must be summed **per entry** and **across the whole archive** |
| `ZipException` / `IOException` | Structural, compressed-data, CRC, premature-EOF, or I/O error | Not every corrupt ZIP is detected by `ZipInputStream` |

**Key takeaway:** ZIP metadata is **untrusted input**. Read in bounded chunks, count actual bytes, and then compare against declared metadata when available. If results violate application rules, reject the archive.

### What Does CRC-32 Help With?

CRC-32 is a 32-bit checksum of an entry's uncompressed content. In ordinary storage/transfer scenarios, a CRC mismatch usually indicates corrupted bytes or metadata mismatch. For `STORED` and `DEFLATED` entries supported by `ZipInputStream`, Java performs size/CRC checks when reading an entry to completion; errors may surface during `read(...)` or when finishing the entry in `closeEntry()`.

Do not treat `CRC32` as a security mechanism: a malicious ZIP creator can modify both the data and the CRC. For provenance verification or tamper-resistance, use hashes/digital signatures or authentication over a trusted channel outside ZIP checks.

## 3. Safe Reading Workflow with ZipInputStream

A suitable workflow for ZIPs from files or network streams:

1. **Limit compressed input size** before receiving/saving the archive. For stored files, `Files.size(path)` can block oversized inputs; for network streams, also count source bytes.
2. Use `ZipInputStream` and loop over `getNextEntry()`; cap the **entry count** to avoid archives packed with tiny files.
3. Read each entry using a fixed-size buffer (e.g., 8 KiB). Add actual decompressed bytes read to `entryBytes` and `totalBytes`, checking limits **before incrementing counters**.
4. Update `CRC32` on the exact bytes just read. Consume the entry to EOF (`read(...) == -1`) so the ZIP engine can complete checksum/size checks.
5. Compare against `ZipEntry.getSize()` and `getCrc()` when those values are known (`>= 0`). Call `closeEntry()`, then move to the next entry.
6. Reject immediately upon decompression, CRC, size, or budget errors; close streams with try-with-resources. Only use results/output after all policy checks complete.

Do not use `InputStream.available()` to estimate total bytes: it does **not** represent decompressed size. Never call unbounded `readAllBytes()` or `transferTo(...)` on untrusted ZIPs, as they can allocate or write excessive data before size is known.

## 4. Standalone Java Example: Valid ZIP, Over-Limit, and Corrupt CRC

This example runs without needing an external ZIP file. It generates a `STORED` entry containing `hello`, scans it, tests an output limit smaller than the content, and flips one payload byte to simulate data corruption. Finally, if a `.zip` path is supplied on the command line, it scans a real archive via a file stream.

Create **`ZipSafetyDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.zip.CRC32;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;
import java.util.zip.ZipOutputStream;

public class ZipSafetyDemo {
    static final long MAX_INPUT_BYTES = 10L * 1024 * 1024;
    static final long MAX_ENTRY_BYTES = 20L * 1024 * 1024;
    static final long MAX_TOTAL_BYTES = 100L * 1024 * 1024;
    static final int MAX_ENTRIES = 500;

    static long scan(InputStream compressed, long entryLimit,
                     long totalLimit, int entryLimitCount)
            throws IOException {

        if (entryLimit <= 0 || totalLimit <= 0 || entryLimitCount <= 0) {
            throw new IllegalArgumentException("limits must be positive");
        }

        byte[] buffer = new byte[8192];
        long total = 0;
        int entries = 0;

        // Closing ZipInputStream also closes compressed.
        try (ZipInputStream zin = new ZipInputStream(compressed)) {
            ZipEntry entry;
            while ((entry = zin.getNextEntry()) != null) {
                if (++entries > entryLimitCount) {
                    throw new IOException("entry count limit exceeded");
                }

                long size = 0;
                CRC32 crc = new CRC32();
                int read;

                while ((read = zin.read(buffer)) != -1) {
                    // Subtract before comparing to avoid addition overflow.
                    if (read > entryLimit - size) {
                        throw new IOException("entry output limit exceeded");
                    }
                    if (read > totalLimit - total) {
                        throw new IOException("total output limit exceeded");
                    }

                    size += read;
                    total += read;
                    crc.update(buffer, 0, read);
                }

                // Metadata may be -1 if unknown.
                if (entry.getSize() >= 0 && entry.getSize() != size) {
                    throw new IOException("declared size mismatch");
                }
                if (entry.getCrc() >= 0
                        && entry.getCrc() != crc.getValue()) {
                    throw new IOException("declared CRC mismatch");
                }

                zin.closeEntry();
            }
        }

        // Example policy: reject ZIPs with no entries.
        if (entries == 0) {
            throw new IOException("empty or malformed ZIP");
        }

        System.out.printf("OK: %d entries, %d bytes%n", entries, total);
        return total;
    }

    // Create a STORED ZIP to illustrate payload bytes and CRC.
    static byte[] makeStoredZip(String text) throws IOException {
        byte[] content = text.getBytes(StandardCharsets.UTF_8);
        CRC32 crc = new CRC32();
        crc.update(content);

        ByteArrayOutputStream out = new ByteArrayOutputStream();
        try (ZipOutputStream zout = new ZipOutputStream(out)) {
            ZipEntry entry = new ZipEntry("note.txt");
            entry.setMethod(ZipEntry.STORED);
            entry.setSize(content.length);
            entry.setCompressedSize(content.length);
            entry.setCrc(crc.getValue());

            zout.putNextEntry(entry);
            zout.write(content);
            zout.closeEntry();
        }
        return out.toByteArray();
    }

    // For STORED demo only; intentionally flips a payload byte.
    static byte[] corruptStoredPayload(byte[] zip, byte[] target) {
        byte[] modified = zip.clone();
        for (int i = 0; i <= modified.length - target.length; i++) {
            boolean match = true;
            for (int j = 0; j < target.length; j++) {
                if (modified[i + j] != target[j]) {
                    match = false;
                    break;
                }
            }
            if (match) {
                modified[i] ^= 1;
                return modified;
            }
        }
        throw new IllegalStateException("payload not found");
    }

    public static void main(String[] args) throws IOException {
        if (args.length == 1) {
            Path path = Paths.get(args[0]);

            // Cap compressed archive bytes on disk.
            if (Files.size(path) > MAX_INPUT_BYTES) {
                throw new IOException("ZIP input limit exceeded");
            }

            scan(Files.newInputStream(path),
                    MAX_ENTRY_BYTES, MAX_TOTAL_BYTES, MAX_ENTRIES);
            return;
        }

        if (args.length != 0) {
            throw new IllegalArgumentException(
                    "Usage: java ZipSafetyDemo [file.zip]");
        }

        byte[] zip = makeStoredZip("hello");

        scan(new ByteArrayInputStream(zip), 100, 200, 10);

        try {
            scan(new ByteArrayInputStream(zip), 3, 200, 10);
        } catch (IOException ex) {
            System.out.println("REJECTED limit: " + ex.getMessage());
        }

        byte[] damaged = corruptStoredPayload(
                zip, "hello".getBytes(StandardCharsets.UTF_8));

        try {
            scan(new ByteArrayInputStream(damaged), 100, 200, 10);
        } catch (IOException ex) {
            System.out.println("REJECTED corrupt: "
                    + ex.getClass().getSimpleName());
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 ZipSafetyDemo.java
java ZipSafetyDemo
```

**Verified output:**

```text
OK: 1 entries, 5 bytes
REJECTED limit: entry output limit exceeded
REJECTED corrupt: ZipException
```

- First run: one entry of 5 uncompressed bytes, with both size and CRC valid.
- Second run: `entryLimit = 3`, while decompression yields 5 bytes; the program rejects **before overflowing the limit**.
- Third run: a payload byte was modified while the CRC stored in the ZIP stayed unchanged; `ZipInputStream` detects the error and throws `ZipException` when reading to the end of the entry. The exact exception message/name can vary by corruption mode and JDK; the example prints only the exception class.

Scanning a real file:

```bash
java ZipSafetyDemo archive.zip
```

For external files, the program caps the compressed archive at 10 MiB, each entry's output at 20 MiB, total output at 100 MiB, and at most 500 entries. These are **illustrative values** and must be tuned to real business/resource limits. Output on external files depends on contents, e.g., `OK: 3 entries, 1800 bytes` for three valid entries totaling 1,800 uncompressed bytes.

### Why Use STORED to Simulate Corrupt Data?

`STORED` stores the payload verbatim, letting us flip a single byte and deterministically observe a CRC mismatch. When creating a `ZipEntry.STORED` with `ZipOutputStream`, you must set size, compressed size, and CRC before `putNextEntry()`. With `DEFLATED`, Java can compute metadata while writing; the output-size checking workflow in `scan(...)` applies identically.

## 5. What Can and Cannot Be Verified from a ZIP Stream?

`ZipInputStream` iterates over **local entry headers** in stream order. An entry read cleanly may have a valid CRC and size while the **central directory** or archive end is missing or damaged. For instance, if you truncate a ZIP's central directory after its entry data is complete, `ZipInputStream` can still read the entry and finish without throwing an error. Therefore:

- **Scanning all decompressed bytes via `ZipInputStream`** is effective for catching many payload errors and bounding output bytes; do not conclude the entire ZIP structure is valid solely from this result.
- **`ZipFile`** reads archives via the central directory, making it suitable when random entry lookup is needed and a readable directory structure is required. However, do not assume creating a `ZipFile` or calling `getInputStream(entry)` has already verified CRCs across every entry.
- When strict verification is required, design checks for both **archive structure** and **every entry's contents**: open with `ZipFile` to confirm central directory readability, read every entry completely, count output yourself, compute CRC/compare sizes, and enforce quotas. Having a central directory still does not turn CRC into cryptographic authentication.

**Key distinction:** a multi-entry ZIP cannot be deemed valid just because its first entry decompressed cleanly. Never ignore exceptions, stop early after a few bytes and mark `PASS`, or let one entry's metadata speak for the whole archive.

## 6. Bounding Output Size and Preventing ZIP Bombs

A **ZIP bomb** is an archive with an extreme compression ratio or structure that imposes excessive decompression cost. Some ZIPs contain huge numbers of tiny entries; some compress massive outputs; others nest ZIPs inside ZIPs if an application extracts recursively.

Enforce independent limits:

| Limit | Protection Example | Practical Check |
| --- | --- | --- |
| Compressed input archive size | Block oversized uploads/network streams | Count received bytes or `Files.size` on a stable file |
| Decompressed bytes **per entry** | Block a single oversized file | Sum bytes returned by `read(...)` inside the entry |
| Total decompressed bytes **across ZIP** | Block many entries summing too high | Sum `read(...)` across all entries |
| **Entry count** | Block tens of thousands of tiny files | Increment each time `getNextEntry()` returns an entry |
| Time/CPU, nesting depth | Avoid runaway jobs or infinite recursive extraction | Application-layer task/resource limits and recursive-extraction budgets |

The **actual** byte count is decisive. Never use checks like this as your only guard:

```java
// NOT safe enough for untrusted input:
if (entry.getSize() <= MAX_ENTRY_BYTES) {
    // entry.getSize() can be -1 or untrustworthy metadata.
    byte[] all = zipInputStream.readAllBytes(); // Can allocate excessive RAM.
}
```

Instead, read bounded chunks like `scan(...)`. When **extracting to disk**, do not write past the limit and delete later: check byte counts before writing, use a controlled staging area, clean up partial output if rejected, and only then move verified results into active use. Protect entry paths against **ZIP Slip** (e.g., `../`, absolute paths), avoid following symlinks or overwriting files outside the target directory; path checks are separate from CRC and output limits.

Byte limits do not replace CPU/time limits. With extremely high-ratio compression, decompressing up to the byte threshold still takes CPU time and resources. Execution time/resource limits should be enforced at the task-processing layer for untrusted inputs. Compression ratios from metadata can only serve as a **secondary signal**, because compressed or uncompressed sizes may be unknown or unreliable during reading.

## 7. Error Handling and Result States

| Case | Possible Symptom | How to React |
| --- | --- | --- |
| Payload altered, CRC mismatch | `ZipException` or manual CRC check fails | Reject entry and archive; report data error |
| Truncated/undecompressable data | `EOFException`, `ZipException`, or `IOException` on read | Reject, close stream; discard partial extraction |
| Declared size differs from actual data | Exception at end of read, or measured count differs from `getSize()` | Reject |
| Single entry decompression exceeds cap | `entry output limit exceeded` in example | Abort operation; stop writing output |
| Combined entries exceed cap | `total output limit exceeded` | Abort operation across entire archive |
| Too many entries | `entry count limit exceeded` | Abort operation |
| Missing central directory while local entries still read | `ZipInputStream` may not detect it | Add structural check via `ZipFile` if required |
| Empty archive | `getNextEntry()` returns `null` immediately | Define explicit policy; e.g., reject proactively |

For user-facing systems, categorized error codes are far more helpful than exposing stack traces: e.g., `INVALID_ZIP`, `ZIP_SIZE_LIMIT`, and `ZIP_TOO_MANY_ENTRIES`; log technical details safely on the backend without leaking sensitive filenames/paths. Note that exceptions can vary depending on compression method and corruption offset; never build business logic solely on JDK **exception message text**.

## 8. Ensuring Created ZIP Files Are Complete

On the writing side, each entry must end with `ZipOutputStream.closeEntry()` after all data is written. `ZipOutputStream.close()` finalizes the ZIP structure and closes resources (including the central directory); `flush()` **does not replace** archive finalization. Try-with-resources ensures closing even when exceptions occur.

If writing a ZIP to disk fails mid-way, never publish that file as a successful archive. The standard pattern is to write to a temporary file, finalize/close `ZipOutputStream`, validate the temp file, and move it into the target location. Incomplete output may contain local entries without a central directory, causing different ZIP readers to behave inconsistently.

## 9. Self-Check

1. **1 MiB compressed ZIP, 500 MiB output; 50 MiB output limit.** Should you read all 500 MiB before rejecting? **No.** Stop immediately when bytes returned by `read` would exceed the limit, and do not expose partially extracted data.
2. **`getSize() == -1` while reading an entry.** Should this be treated as a data error? **Not necessarily.** Metadata may be unavailable during streaming reads; measure actual bytes and verify once metadata becomes available.
3. **Does a valid CRC prove the file is safe?** **No.** CRC detects accidental errors, not malware, ZIP Slip, resource abuse, or intentional tampering.
4. **If `ZipInputStream` finishes reading an entry without error, does the ZIP have a valid central directory?** **No.** Verify archive structure with an appropriate tool/API if business rules require it.
5. **ZIP contains 1,000 files, 1 KiB each.** Is a 2 KiB per-entry limit enough? **No.** You must also limit entry count and total output, and consider file system overhead during extraction.

### Official API Documentation

- [`ZipInputStream` — streaming entry reads](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipInputStream.html)
- [`ZipEntry` — size, compressed size, and CRC](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipEntry.html)
- [`ZipFile` — central-directory entry access](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipFile.html)
- [`CRC32` — checksum](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/CRC32.html)
- [`ZipOutputStream` — finalizing entries and ZIPs](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/ZipOutputStream.html)
