# Testing Truncated Data, Corrupt Data, and Oversized Output in Compression/Decompression (Java 11+)

## 1. Why Test These Three Failure Scenarios?

When working with **buffers and compression** in Java, a compressed stream can come from files, networks, user uploads, or memory. Input is not always complete, valid, or as small upon decompression as the programmer expects.

Three failure categories need dedicated tests:

1. **Truncated data**: trailing bytes are lost, the stream is cut mid-way, or payload/integrity trailer is missing. Part of the output may already have been read before the error surfaces.
2. **Corrupt data**: malformed header, flipped bits in the payload, invalid checksum/trailer, or data violating the compression format.
3. **Oversized decompressed output**: compressed input starts tiny yet expands into many MB or GB. Reading everything into memory or writing unchecked can exhaust RAM, fill disks, or enable a *decompression bomb* attack.

**The goal of testing** is not merely "does the program throw an exception?", but also to ensure:

- Valid data decompresses accurately, including empty content.
- Truncated or corrupt inputs are rejected at the proper point rather than treated as success.
- **Decompressed** size is enforced incrementally while reading chunks, before accepting or writing excess data.
- I/O resources are closed even when tests fail.
- Partially decompressed, unverified data is never published as a valid result.
- Tests are repeatable and do not depend on JDK-specific error message strings.

This lesson uses **`GZIPInputStream`/`GZIPOutputStream`** and **`byte[]`** as Java 11+ examples. These are the standard current APIs in `java.util.zip`, well suited for learning how to test a GZIP stream. For multi-entry ZIP archives, additional checks noted at the end are required.

## 2. Understanding the Data Flow and Where Failures Occur

Simplified flow:

```text
Compressed source bytes (file/network/byte[])
    |
    v
GZIPInputStream -- read/decompress in chunks --> fixed byte[] buffer
    |                                               |
    |                                               v
    |                                    Accumulate decompressed byte count
    |                                               |
    |                                  Check threshold before writing
    |                                               |
    v                                               v
Validate structure, checksum                 Valid destination OutputStream
and termination state
```

Key points:

- **`GZIPInputStream` decompresses bytes**. It does not enforce an application-chosen total output byte limit; the application must count bytes itself.
- A `buffer` only limits **one read chunk**, not total output. An `8192`-byte buffer can be reused millions of times.
- For GZIP, the stream holds a header, DEFLATE compressed payload, and a trailer containing verification fields (CRC32 of uncompressed data and uncompressed size modulo \(2^{32}\)). Decompression must reach the end of the stream to catch errors that only surface when verifying the trailer.
- **CRC32 detects accidental corruption, not cryptographic tampering**. An adversary who modifies content can recompute a valid CRC for the altered stream; authenticity requires mechanisms such as digital signatures/MACs or an appropriate security protocol.
- Successfully reading the first few bytes **does not mean** the entire compressed payload is valid.

In the illustrative code, we use `try-with-resources` to close both the decompression source and destination buffer. When an error occurs, Java still closes all opened resources.

## 3. Designing a Test Matrix

| Test case | How to craft input | Expected behavior to verify |
| --- | --- | --- |
| Valid data | Compress a known `byte[]` with `GZIPOutputStream` and close the stream completely. | Decompress completely and compare all bytes with the original. |
| Valid empty data | Compress `new byte[0]` into **a valid GZIP stream**. | Decompresses to `byte[0]`, **not** treated as an error. |
| Exact limit | `maxOutputBytes == original.length`. | Succeeds without exceeding the limit. |
| Exceeds limit by 1 byte | `maxOutputBytes == original.length - 1`. | Blocked by the application's size-limiting check. |
| Cut mid-stream | Keep half of the GZIP byte array. | Rejected; does not return a valid result. |
| Missing trailer | Strip the last few bytes of the GZIP stream. | Rejected while reading/verifying stream end. |
| Corrupt header | Flip one byte of the GZIP magic signature. | Rejected as malformed input. |
| Corrupt checksum | Flip a CRC32 byte in the trailer. | Rejected when reaching the integrity verification section. |
| Small compressed input, huge output | Compress a large array of repeated characters. | Decompression past the threshold is blocked despite tiny compressed input. |

**Do not confuse the two "empty" cases:**

- `compress(new byte[0])` creates a **structurally valid** GZIP stream that decompresses to 0 bytes.
- Passing `new byte[0]` straight to `GZIPInputStream` **is not a complete GZIP stream**. It lacks a header and can fail immediately upon construction.

**Distinguish detection mechanisms:** truncated/corrupt input typically throws `IOException` (sometimes `EOFException` or `ZipException`), whereas our lesson's size guard **explicitly throws `IOException` with an application reason**. Avoid writing tests that require all failures to produce the exact same exception subtype or verbatim JDK message text.

## 4. Writing a Bounded Decompression Helper

The method below will be used in the complete program:

```java
private static byte[] decompressLimited(byte[] compressed, long maxOutputBytes)
        throws IOException {
    if (maxOutputBytes < 0) {
        throw new IllegalArgumentException("Negative size limit");
    }
    try (GZIPInputStream input = new GZIPInputStream(
                new ByteArrayInputStream(compressed), 8192);
         ByteArrayOutputStream output = new ByteArrayOutputStream()) {
        byte[] buffer = new byte[8192];
        long total = 0;
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n > maxOutputBytes - total) {
                throw new IOException("Uncompressed size limit exceeded");
            }
            output.write(buffer, 0, n);
            total += n;
        }
        return output.toByteArray();
    }
}
```

This is an **illustrative method inside a class**, requiring the corresponding imports. The program in Section 6 contains all imports, class wrapper, and `main` to run standalone.

Explanation of design choices:

1. **Loop until `-1`:** reads everything supplied up to valid completion so the library can verify the trailer/checksum. Never return success merely because one chunk succeeded.
2. **Fixed `8192`-byte buffer:** chunked processing avoids allocating a buffer matching an unknown total payload size.
3. **`long total`:** reduces counter overflow risk when measuring cumulative bytes; the sample cap is small, yet the counter scales properly.
4. **`n > maxOutputBytes - total`:** checks **before** `output.write(...)`; avoids computing `total + n` first, which could overflow if `maxOutputBytes` is very large. Given `maxOutputBytes >= 0` and `total <= maxOutputBytes`, subtraction is safe.
5. **Allows exact threshold:** `n == maxOutputBytes - total` remains valid. One additional byte will be rejected.
6. **`ByteArrayOutputStream` is only for controlled-scale tests:** when decompressing huge files or untrusted data in production, stream to a bounded sink rather than holding all bytes in RAM.
7. **`try-with-resources`:** the compressed source is closed even on format errors or limit violations.

Keep in mind: this cap bounds **total decompressed bytes accepted into the destination**, not total RAM used across the entire process. Input `byte[]`, buffers, decompressor state, and `ByteArrayOutputStream` each consume their own memory; production systems must apply additional input and memory limits.

## 5. Crafting Faulty Inputs Deterministically

Do not test with "randomly corrupted" files without knowing what was altered. Create a valid GZIP stream first, then **mutate one exact characteristic**:

### 5.1. Truncating data

```java
byte[] cutMiddle = Arrays.copyOf(valid, valid.length / 2);
byte[] cutTrailer = Arrays.copyOf(valid, valid.length - 4);
```

These are **illustrative snippets** assuming `valid` exists; the complete program is in Section 6. Cutting mid-stream tests missing compressed payload. Cutting the tail tests an incomplete trailer. Both cases may be detected at **different stages**: while reading DEFLATE blocks or while checking the trailer.

Do not merely chop off 1 byte at one position and assume all truncation cases are covered. Other useful cuts include: empty header, header only, mid-payload cut, missing final 1–8 bytes, and ending right after a block boundary.

### 5.2. Deterministically corrupting header and CRC

```java
byte[] wrongHeader = valid.clone();
wrongHeader[0] ^= 1; // Flip a bit in the first GZIP magic byte.

byte[] wrongCrc = valid.clone();
wrongCrc[valid.length - 8] ^= 1; // First byte of CRC32 in the GZIP trailer.
```

These are two independent, reproducible fault injections. For a **GZIP stream created by `GZIPOutputStream` and closed properly**, the final 8-byte trailer consists of CRC32 (4 bytes) and ISIZE (4 bytes). Flipping a CRC bit causes the integrity check to fail once the stream reaches the end.

Note: flipping an arbitrary byte inside DEFLATE payload data **does not guarantee** failing at the same spot or with the same exception. One mutation might fail decompression immediately, while another only triggers a checksum mismatch near the end. In tests, choose deterministic mutation offsets and **avoid asserting exact error message strings** returned by the library.

### 5.3. Generating large output from small compressed input

```java
byte[] repeated = new byte[2_000_000];
Arrays.fill(repeated, (byte) 'A');
byte[] compressedLarge = compress(repeated);
```

Repeated bytes compress tightly, so `compressedLarge` is typically far smaller than `repeated`. Yet decompression still yields **2,000,000 bytes**. With a limit of **1,000,000 bytes**, decompression must be blocked.

This creates **bounded, harmless** test data. Never craft gigantic or multi-gigabyte bombs just to test a simple rule. Resource-guard tests should use small, deterministic thresholds that run reliably in CI.

## 6. Complete Java 11+ Program: Self-Testing All Scenarios

Save the code below into **`GzipRobustnessDemo.java`**. It uses only Java SE with no external libraries. `assertRejected` and `assertLimited` throw `AssertionError` if results **deviate from expectations**, so execution fails if any test case breaks.

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class GzipRobustnessDemo {
    private static final int BUFFER_SIZE = 8192;
    private static final long MAX_OUTPUT_BYTES = 1_000_000;

    private static byte[] compress(byte[] data) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write(data);
        }
        return output.toByteArray();
    }

    private static byte[] decompressLimited(byte[] compressed, long maxOutputBytes)
            throws IOException {
        if (maxOutputBytes < 0) {
            throw new IllegalArgumentException("Negative size limit");
        }
        try (GZIPInputStream input = new GZIPInputStream(
                    new ByteArrayInputStream(compressed), BUFFER_SIZE);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[BUFFER_SIZE];
            long total = 0;
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (n > maxOutputBytes - total) {
                    throw new IOException("Uncompressed size limit exceeded");
                }
                output.write(buffer, 0, n);
                total += n;
            }
            return output.toByteArray();
        }
    }

    private static void assertRejected(String name, byte[] bad) {
        try {
            decompressLimited(bad, MAX_OUTPUT_BYTES);
            throw new AssertionError(name + " unexpectedly accepted");
        } catch (IOException expected) {
            System.out.println(name + "=rejected");
        }
    }

    private static void assertLimited(String name, byte[] input, long limit) {
        try {
            decompressLimited(input, limit);
            throw new AssertionError(name + " unexpectedly accepted");
        } catch (IOException expected) {
            if (!"Uncompressed size limit exceeded".equals(expected.getMessage())) {
                throw new AssertionError(name + " failed for wrong reason", expected);
            }
            System.out.println(name + "=limit-rejected");
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] original = "Java 11: gzip corruption and truncation test\n"
                .getBytes(StandardCharsets.UTF_8);
        byte[] valid = compress(original);

        if (!Arrays.equals(original, decompressLimited(valid, original.length))) {
            throw new AssertionError("Valid gzip round-trip failed");
        }
        System.out.println("valid=ok");

        if (decompressLimited(compress(new byte[0]), 0).length != 0) {
            throw new AssertionError("Empty gzip round-trip failed");
        }
        System.out.println("empty=ok");

        assertLimited("oneByteShort", valid, original.length - 1);

        assertRejected("truncatedBody", Arrays.copyOf(valid, valid.length / 2));
        assertRejected("truncatedTrailer", Arrays.copyOf(valid, valid.length - 4));

        byte[] corruptHeader = valid.clone();
        corruptHeader[0] ^= 1;
        assertRejected("corruptHeader", corruptHeader);

        byte[] corruptChecksum = valid.clone();
        corruptChecksum[valid.length - 8] ^= 1;
        assertRejected("corruptChecksum", corruptChecksum);

        byte[] large = new byte[2_000_000];
        Arrays.fill(large, (byte) 'A');
        byte[] compressedLarge = compress(large);
        System.out.println("largeCompressedSmaller=" +
                (compressedLarge.length < large.length));
        assertLimited("largeOutput", compressedLarge, MAX_OUTPUT_BYTES);
    }
}
```

Compile with a JDK whose compiler supports Java 11 level, then run:

```bash
javac -encoding UTF-8 --release 11 GzipRobustnessDemo.java
java GzipRobustnessDemo
```

**Verified output when run on JDK 24 (compiled with `--release 11`):**

```text
valid=ok
empty=ok
oneByteShort=limit-rejected
truncatedBody=rejected
truncatedTrailer=rejected
corruptHeader=rejected
corruptChecksum=rejected
largeCompressedSmaller=true
largeOutput=limit-rejected
```

### Interpreting the results properly

- `valid=ok`: the program **compares the full byte arrays** after decompression, rather than checking length alone.
- `empty=ok`: a valid GZIP source can represent empty content without being flagged as corrupt.
- `oneByteShort=limit-rejected`: the boundary check works at exact boundaries; the stream is completely valid, yet its output exceeds the application's limit.
- `truncatedBody` and `truncatedTrailer`: both truncation shapes are rejected without assuming identical exception subtypes or messages.
- `corruptHeader` and `corruptChecksum`: format errors and CRC failures are caught at different stages.
- `largeCompressedSmaller=true`: compressed data has far fewer bytes than original data, proving that capping **compressed file size** alone is insufficient.
- `largeOutput=limit-rejected`: decompression is halted once output would exceed 1,000,000 bytes, before appending the exceeding chunk.

Two details prevent false-passing tests:

1. `assertRejected` catches only `IOException`. If faulty decompression **succeeds**, it throws `AssertionError` and **does not catch** its own test failure.
2. `assertLimited` verifies the size-limit error thrown by **the application**, refusing to accept an unrelated `IOException` from corrupt data as a substitute for size enforcement.

In modern test suites you can express similar assertions with JUnit 5; the program above intentionally uses pure Java SE so it runs directly with verifiable output without external dependencies.

## 7. Why Must You Read to the End of the Stream to Verify Integrity?

Suppose a program reads only the first 100 bytes, sees plausible content, and returns "success". If a checksum mismatch or missing trailer sits at the end, the code may **never reach the point where the failure is detected**.

For inputs expected to be valid, the minimum workflow is:

1. Open `GZIPInputStream`.
2. Read/decompress in chunks while enforcing size caps and processing data.
3. **Keep reading until EOF (`-1`)** so the library can validate the trailer and framing.
4. Only **confirm completion** once no exception occurred and all business rules pass.
5. Close source/destination per contract.

If a size limit is exceeded at step 2, **stopping immediately is correct** since the input must already be rejected; there is no reason to keep decompressing oversized data just to see if a CRC error follows. However, never treat the provisional output as valid.

**GZIP checks are not authentication checks.** CRC32 catches common transmission/storage errors; it does not stop an attacker from modifying data and writing a matching CRC. For untrusted inputs with security requirements, add an independent authentication layer and explicit acceptance policy.

## 8. Designing Safe Limits for Oversized Output

### 8.1. A fixed buffer is not enough

Looping over an `8192`-byte buffer many times can still produce gigabytes of output. **Proper protection counts cumulative decompressed bytes.** Choose maximums based on file type and business requirements:

- Small config files warrant small caps.
- Large logs or reports require streaming storage/processing and appropriately sized limits.
- Systems accepting user uploads need limits on compressed input bytes, decompressed output bytes, and processing time/resources.

Never hardcode one universal limit for every application. The **1,000,000-byte** threshold in the demo is purely a fixed constant for test illustration.

### 8.2. Enforcing the limit before writing and avoiding overflow

```java
long total = 0;
long maxBytes = 1_000_000;
// n is the actual number of bytes decompressed in this read.
if (n > maxBytes - total) {
    throw new IOException("Uncompressed size limit exceeded");
}
total += n;
```

This is an **illustrative snippet** with `n` returned from `input.read(buffer)`. Ensure `maxBytes >= 0` and maintain the invariant `total <= maxBytes` before subtracting. Do not rely on `if (total > maxBytes)` after writing, because the oversized chunk **has already been written to output**. Use `long` for totals rather than `int` to avoid overflow bugs at large byte counts.

### 8.3. Avoid reading everything into RAM on untrusted input

Convenience methods like `input.readAllBytes()` or `InputStream.transferTo(output)` **do not enforce business decompression limits**. For streams of unknown scale, drive the read loop yourself and track cumulative byte counts while transferring to a bounded output.

The demo uses `ByteArrayOutputStream` because test payloads are **small and controlled**. In production, stream compressed input directly from files/network to an appropriate sink; also bound wrapper memory and avoid loading entire compressed files via `Files.readAllBytes` when input could be huge.

### 8.4. Never publish partial output as a finished file

A GZIP stream with a bad CRC can emit many decompressed bytes before failing at the end. Writing straight to the final destination file leaves that file **half-written** when an exception is thrown.

A safer design is:

1. Write output to a **managed temporary file** with a size limit.
2. Read/decompress the entire stream and complete all validations.
3. Only after every step succeeds, publish/rename the temporary file to the final path via an appropriate mechanism.
4. On failure, delete the temporary file according to cleanup policy.

If moving files atomically, availability of `Files.move(..., ATOMIC_MOVE)` depends on the filesystem/provider. Never assume every filesystem supports atomic moves, and do not ignore concurrency and permission controls in production systems.

### 8.5. Other resource limits

Capping decompressed byte count is **necessary but not sufficient**. Depending on the environment, also enforce:

- Limits on **compressed input bytes**, preventing unbounded uploads or downloads.
- Limits on **processing time, CPU, concurrency**, and cancellation support.
- Limits on **expansion ratio** where helpful, though never use compression ratio as the sole limit because legitimate data can compress very well.
- File access controls, disk quotas, and service output bounds.
- Observability/logging of bytes read, bytes decompressed, failure categories, and cleanup **without** exposing sensitive data or stack traces to end users.

Some limits (such as wall-clock timeout or CPU quotas) must be enforced at the system, job, or network layer; `GZIPInputStream` alone does not implement comprehensive resource governance.

## 9. What Additional Cases Do ZIP Tests Need?

**GZIP** is typically a single compressed byte stream. **ZIP** is an archive format capable of holding **multiple entries**, filenames, and metadata. You cannot copy GZIP assumptions straight onto `ZipInputStream` or `ZipFile` while ignoring ZIP structure:

| ZIP test category | Additional conditions |
| --- | --- |
| Corrupt/truncated entry | Read each entry completely; verify exceptions and integrity per API contract. |
| Multiple entries | Enforce byte limits **per entry** and **across the whole archive**. |
| Too many files | Cap **entry count**, directory depth, and resources created. |
| Untrusted entry names | Prevent **Zip Slip**: forbid archive paths escaping the target extraction directory; consider symlinks and race conditions. |
| Declared size metadata | Do not trust `ZipEntry.getSize()` or `getCompressedSize()` alone: values may be unknown or insufficient to enforce real limits. |
| Archive truncated at central directory | `ZipInputStream` reads entries sequentially while `ZipFile` reads archive structures differently; test the actual parser used. |

Do not assume `ZipInputStream` detects every form of trailing truncation or validates the entire central directory the same way `ZipFile` does. Pick the appropriate API and craft fixtures corrupting the exact structure under test. If whole-archive integrity is required, define requirements for the **entire ZIP**, not merely succeeding on the first entry.

When extracting ZIP entries to disk, validate destination paths using `Path` components rather than naive string checks for `".."`; handle symlinks and filesystem differences according to your application's threat model.

## 10. Optimizing Automated Test Design and Avoiding False Positives

A solid test suite should include:

- **Fixtures generated in tests** or version-controlled, never relying on files on a developer's local machine.
- **Positive tests** for valid data, valid empty input, and Unicode text encoded with an explicit charset when testing text.
- **Negative tests** for truncation at multiple offsets, bad headers, bad checksums, mutated payloads, and source I/O errors.
- **Size-boundary tests** at `limit - 1`, `limit`, and `limit + 1`, including sources producing 0 output bytes.
- **Expansion tests** using a moderately sized, highly compressible block; never generate massive payloads that starve CI RAM.
- **Resource tests**: verify streams/temp files are closed and cleaned up on both success and failure.
- **Bounded performance tests**: test timeouts/cancellation at the right layer if the app decompresses untrusted input.

Do not write:

```java
try {
    decompressLimited(bad, limit);
} catch (Exception ignored) {
    // No assertion: test can falsely PASS.
}
```

This is an **anti-pattern**, not acceptable test logic. To verify the right failure, expect the anticipated exception type; for application-enforced limits, use a **clear error type or identifier**. In the self-contained demo, `assertLimited` checks the message defined by the helper itself; in production code, prefer a dedicated exception subclass to avoid relying on message strings.

**Do not assert exact JDK exception message text** like `"Unexpected end of ZLIB input stream"` or `"Corrupt GZIP trailer"`. When an error triggers and its wording can vary across implementations, input chunking, and JDK versions. What to assert is that the input is **rejected**, produces no accepted output, and leaks no resources.

In particular, negative test helpers must **never catch the `AssertionError` thrown by the test itself**. That guarantees the test fails if broken code accepts bad data and returns normally.

## 11. Exercises and Answers

**Question 1.** Is decompressing with an `8192`-byte buffer enough to guarantee output never exceeds 1 MB?

**Answer:** No. The buffer only bounds a single read; you must sum bytes across reads and check **before writing**.

**Question 2.** Why can a GZIP file yield thousands of valid bytes before throwing `IOException`?

**Answer:** Header and initial payload blocks may decode cleanly; truncation/checksum/trailer errors only appear when reading reaches the affected trailing region. Never declare success before reading to completion and verifying stream end.

**Question 3.** Is a GZIP stream that decompresses to 0 bytes always corrupt?

**Answer:** No. A valid GZIP stream can encode empty content. Distinguish that from a raw `new byte[0]` input lacking any GZIP structure.

**Question 4.** Given a 10,000-byte limit, should decompressing exactly 10,000 bytes be rejected?

**Answer:** No, if policy allows **up to** 10,000 bytes. Reject when the 10,001st byte would be written; test `limit-1`, `limit`, and `limit+1`.

**Question 5.** If GZIP's CRC32 check passes, can you conclude the file is authenticated against intentional tampering?

**Answer:** No. CRC32 catches accidental data errors but is not a signature/MAC; use cryptographic authentication when an attacker could alter the data.

**Question 6.** If half of a file was written to the final destination before a bad CRC is detected, what should you do?

**Answer:** Never publish the partial file as complete. Write to a temporary file and promote it only after full verification; delete the temp file on failure.

**Question 7.** Can you rely solely on `ZipEntry.getSize()` to decide whether a ZIP archive is resource-safe?

**Answer:** No. Metadata can be missing or misleading; you must **count actual decompressed bytes**, enforce per-entry, archive-total, and entry-count limits, and validate extraction paths.

**Question 8.** When testing corrupt data, why avoid asserting the exact text of `ZipException`?

**Answer:** Rejection should be verified via exception type/category and application contract; Java's internal message strings can change, causing brittle false failures across JDK updates.

## 12. Summary and References

- For compressed data, always test **valid data**, **valid empty data**, **truncation**, **corrupt structure/checksum**, and **oversized decompressed output**.
- For GZIP, **reading to EOF** is necessary to verify a complete stream; succeeding on the first few chunks is not enough.
- Use a bounded buffer, **count decompressed bytes**, check before writing, and cap total output by explicit policy.
- Do not rely on `readAllBytes()`, compression ratios, or compressed file size as your sole safeguard.
- Errors may arise when **opening** or **reading** the stream; negative tests should accept expected I/O failures without coupling to JDK message strings.
- Clean up resources with `try-with-resources`; when writing final files, avoid exposing partial output before full validation and completion.
- For multi-entry ZIP archives, add per-entry/total caps, entry-count caps, target path validation, and tests matching the actual parser used.
- **CRC32 is not cryptographic authentication**. If input can be tampered with intentionally, add independent authenticity verification.

Technical references still applicable in modern Java:

- [Oracle Java SE 11 — GZIPInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPInputStream.html).
- [Oracle Java SE 11 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPOutputStream.html).
- [Oracle Java SE 11 — ZipInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/ZipInputStream.html).
- [Oracle Java SE 11 — ZipFile](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/ZipFile.html).
- [Oracle Java SE 11 — InputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html).
- [RFC 1952 — GZIP file format specification](https://www.rfc-editor.org/rfc/rfc1952).
