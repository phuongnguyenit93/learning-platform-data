# Limiting Memory When Input Is Untrusted — Byte Streams in Java 11+

> **Context:** Data read from networks, uploads, user-supplied files, decompression streams, or external systems can be larger than expected, lack a known size beforehand, or stream for a very long time. With `InputStream`, the safe principle is to **choose a trusted threshold first**, **count the bytes actually read**, and **stop once the threshold is exceeded**. The Java 11 APIs in this lesson remain supported on modern JDKs.

## 1. What Will You Be Able to Do After This Lesson?

1. Understand why `InputStream.readAllBytes()`, `Files.readAllBytes()`, `ByteArrayOutputStream`, and `String` can spike memory usage when data is unbounded.
2. Distinguish **declared size** of data from **actual bytes read**; know why `InputStream.available()` cannot measure total input size.
3. Write a bounded read helper returning `byte[]`, accurately detecting inputs longer **than the threshold by even one byte**.
4. Copy from `InputStream` to `OutputStream` using a fixed buffer and `long` counter, avoiding holding the entire content on the heap.
5. Enforce limits at the **right processing layer**, especially when decompressing or parsing data that can fan out into many objects.
6. Test threshold 0, exact limit, over-limit, empty input, partial-returning sources, and cleanup after failure.

## 2. Threat Model: What Does "Untrusted Input" Mean?

Untrusted input does not necessarily come from a deliberate attacker. It can be a client accidentally uploading an oversized file, a remote service returning more data than promised, a corrupt file, or small compressed data that expands dramatically upon decompression.

For example, the program wants to accept at most **1 MiB** for a request body, yet the user sends a **200 MiB** stream. If the application calls:

~~~java
byte[] body = input.readAllBytes();
~~~

the API will attempt to read all remaining bytes of `input` and hold the contents in a single array. When the stream is huge, the application can consume heavy heap, suffer long GC pauses, or throw `OutOfMemoryError`. `readAllBytes()` suits small cases **known to be safe**, rather than enforcing protective bounds for the application.

A stream can contain **more bytes than available free memory**, or never terminate if the remote side keeps sending data. Reading a stream unbounded lets the external source dictate how many resources your program consumes.

**Limits must be set by the application** according to functionality and resource budgets; never adopt a client-declared value directly as a security limit.

### Different Kinds of Limits

| Limit | What does it measure? | Where must it be placed? |
| --- | --- | --- |
| **Raw-body limit** | Actual bytes received from source, e.g., HTTP request body | While reading the network/raw stream |
| **Expanded-data limit** | Decompressed bytes (`GZIPInputStream`, ZIP entries, etc.) | **After** the decompression step |
| **In-memory payload limit** | Maximum bytes kept as `byte[]`, plus copy overhead | Before accumulating content in RAM |
| **Output-size limit** | Maximum bytes allowed to be written to a file or target system | Inside the copy loop |
| **Time limit** | Data wait time, read duration, or request deadline | At network/application layer, independent of byte limits |
| **Concurrency limit** | Number of large requests/tasks running simultaneously | In coordinator, server, or queue |

**1 MiB = 1,048,576 bytes.** In a real program, cap values must come from **trusted configuration** suited to available resources. Do not treat the illustrative MiB figures in this lesson as universal defaults for all data types.

## 3. Understanding `InputStream` API Contracts Properly

`InputStream` is a **byte** stream; a `read(byte[])` call can return **fewer bytes** than the buffer size even when data remains. Only **`-1`** indicates end of stream. Do not infer termination simply because `read` returned less than `buffer.length`.

| API | Relevant Java 11 contract | Risk with untrusted sources |
| --- | --- | --- |
| `InputStream.readAllBytes()` | Reads all remaining bytes until EOF into one `byte[]` | No application-supplied cap; can consume massive RAM |
| `Files.readAllBytes(path)` | Reads an entire file into one array | Large files make huge arrays; external size check does not replace checking while reading |
| `InputStream.readNBytes(int len)` | Reads up to `len` bytes, stopping when fulfilled or at EOF | **Caps returned data**, yet allocates memory proportional to `len`; does not itself reject excess data |
| `InputStream.readNBytes(byte[], off, len)` | Reads into caller-supplied buffer, up to `len` bytes | Needs extra loop/logic to handle full requests and detect limit excess |
| `InputStream.transferTo(out)` | Transfers **all** remaining bytes until EOF to `out` | No cap parameter; with `ByteArrayOutputStream` still piles data into RAM; with files can fill disk |
| `InputStream.available()` | **Estimate** of bytes readable without blocking, not total size | Never use to size arrays or police input |
| `ByteArrayOutputStream` | Accumulates bytes in a growable memory buffer; `toByteArray()` makes a copy | Can use more than 1× payload size at copy time |
| `InputStream.read(buf,off,len)` | Reads up to `len` bytes per call; `-1` is EOF | Suitable for building bounded loops with fixed buffers |

Java 11 Javadoc explicitly states `readAllBytes()` is not intended for large data streams. Nor does `readNBytes(int)` turn an enormous `len` into low RAM usage; it only bounds **returned bytes** to the passed parameter.

### Why Is `available()` Not a Reliable Limit?

~~~java
int guessedSize = input.available();
byte[] data = new byte[guessedSize];
~~~

This is an **incorrect pattern** for reading an entire stream. `available()` can return 0 even when more data will arrive later, because it describes bytes readable without blocking. Some stream types may return something close to remaining size; many others do not. Never rely on `available()` to size a buffer for the whole input or prove an input is small.

Similarly, an HTTP client's `Content-Length` or `Files.size(path)` is only **information for an early check**. You can reject immediately if the declared size exceeds the limit, yet you must still **count real bytes while reading** to handle streams without declared lengths, faulty metadata, files modified between check and read, or streams mismatching external metadata.

## 4. Design Pattern: Count Bytes, Read Up to the Limit, Then Probe One More Byte

Suppose `maxBytes = 5` and inputs have lengths:

- 0 bytes: valid.
- 1–4 bytes: valid.
- **Exactly 5 bytes:** valid; must prove **EOF** was reached, not just that the buffer filled up.
- **6 bytes:** reject; detecting only the **sixth byte** suffices to know the limit was exceeded.

A reliable design has three parts:

1. An application-chosen `maxBytes` cap and a fixed buffer (e.g., 8 KiB).
2. After each `read`, increment `total` by **actual bytes received**; ensure `total` does not exceed `maxBytes` before accepting/writing bytes.
3. Upon hitting the exact limit, **probe-read 1 byte** to distinguish "at exact limit and EOF" from "more data remains". If the probe returns `-1`, accept; if it returns a byte, report limit exceeded.

This avoids a very common bug:

~~~java
// WRONG: reaching the cap does not prove the rest of the stream has ended.
if (total == maxBytes) {
    return result;
}
~~~

There is no need to download the entire remainder to reject: a single byte past the threshold suffices. Probing that final byte **may wait** on an unclosed network stream; therefore, the system also needs independent timeouts/deadlines.

### Counting with `long` to Avoid Integer Overflow

Use `long` for total bytes passing through a stream, especially when writing to files. Never write:

~~~java
// Can overflow if total is large:
if (total + count > maxBytes) {
    throw new IOException("too large");
}
~~~

Instead, while maintaining the invariant `0 <= total <= maxBytes`:

~~~java
long remaining = maxBytes - total;
if (count > remaining) {
    throw new IOException("too large");
}
~~~

Comparing against **remaining allowance** avoids overflowing addition and checks before sending bytes to the destination.

## 5. Complete Java 11+ Program: Capped `byte[]` and Bounded Copy

The file **`LimitByteStreamsDemo.java`** below contains a core helper `copyAtMost`. This helper allocates only an **8,192-byte** buffer and counts transferred bytes. Another helper `readAtMost` reuses the same cap while accumulating the result into `byte[]` when payloads are small enough.

The example uses in-memory test data and a temporary file created via `Files.createTempFile`, requiring no network or external service.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class LimitByteStreamsDemo {
    static final class LimitExceededException extends IOException {
        LimitExceededException(long cap) {
            super("Input exceeds " + cap + " bytes");
        }
    }

    // Copy at most maxBytes; the next byte (if present) triggers an error.
    // Does not close in/out: caller owns the resources.
    static long copyAtMost(InputStream in, OutputStream out, long maxBytes)
            throws IOException {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }

        byte[] buffer = new byte[8192];
        long copied = 0;

        while (true) {
            long remaining = maxBytes - copied;

            // Once at the cap, probe-read only 1 byte to check for EOF.
            int request = (int) Math.min((long) buffer.length,
                    remaining > 0 ? remaining : 1L);
            int n = in.read(buffer, 0, request);

            if (n == -1) {
                return copied; // Reached EOF without exceeding cap.
            }
            if (n == 0) {
                // A compliant InputStream must make progress when request > 0.
                throw new IOException("InputStream made no progress");
            }
            if (n > remaining) {
                // Do not write bytes exceeding the limit to destination.
                throw new LimitExceededException(maxBytes);
            }

            out.write(buffer, 0, n);
            copied += n;
        }
    }

    // Use only when cap is small, chosen by trusted application config.
    static byte[] readAtMost(InputStream in, int cap) throws IOException {
        if (cap < 0) {
            throw new IllegalArgumentException("cap must be >= 0");
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        copyAtMost(in, out, cap);
        return out.toByteArray();
    }

    static void check(byte[] payload, int cap) throws IOException {
        try (InputStream in = new ByteArrayInputStream(payload)) {
            try {
                byte[] bytes = readAtMost(in, cap);
                System.out.println(
                        "cap=" + cap + ": OK (" + bytes.length + " bytes)"
                );
            } catch (LimitExceededException ex) {
                System.out.println("cap=" + cap + ": REJECTED");
            }
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] six = "ABCDEF".getBytes(StandardCharsets.UTF_8);

        check(six, 6);         // Equal to cap.
        check(six, 5);         // Exceeds cap by exactly 1 byte.
        check(new byte[0], 0); // Empty, cap is 0.

        Path temp = Files.createTempFile("bounded-input-", ".bin");
        try {
            try (InputStream in = new ByteArrayInputStream(six);
                 OutputStream out = Files.newOutputStream(temp,
                         StandardOpenOption.WRITE,
                         StandardOpenOption.TRUNCATE_EXISTING)) {
                System.out.println(
                        "copied=" + copyAtMost(in, out, 6)
                );
            }
            System.out.println("onDisk=" + Files.size(temp));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Run with JDK 11 or later:

~~~bash
javac LimitByteStreamsDemo.java
java LimitByteStreamsDemo
~~~

**Exact stdout for the test data:**

~~~text
cap=6: OK (6 bytes)
cap=5: REJECTED
cap=0: OK (0 bytes)
copied=6
onDisk=6
~~~

### Why Is This Example Correct?

1. `readAtMost` returns `byte[]` only after `copyAtMost` reaches EOF without encountering any byte over the limit.
2. When the payload is **6 bytes** and cap = **5**, the helper accepts up to 5 bytes into `ByteArrayOutputStream`, then tries reading 1 more byte. Since a sixth byte exists, it throws `LimitExceededException`; the program prints `REJECTED`.
3. When the payload is **exactly 6 bytes**, after 6 bytes are copied, the EOF probe read returns `-1`. The helper accepts all 6 bytes.
4. Cap = 0 with an empty stream succeeds because the 1-byte probe receives `-1`. Cap = 0 with a non-empty stream is rejected.
5. `copyAtMost` uses a fixed buffer array, so the **read buffer** alone never grows with input size. When `out` is a file, bytes stream incrementally to disk. When `out` is `ByteArrayOutputStream`, bytes accumulate on the heap — an intentional trade-off of `readAtMost`.
6. `in.read(...)` can return fewer bytes than requested; the code always uses the exact `n`, never assuming one read suffices.
7. Streams are closed via `try-with-resources`. The temp file is deleted in `finally`; if deletion encounters a filesystem error, `deleteIfExists` can throw `IOException`.

**Memory note:** `readAtMost` still allocates enough RAM for valid data. `ByteArrayOutputStream` holds an accumulating buffer and `toByteArray()` allocates **a new copy array**; thus **peak heap usage can exceed the cap**. Use the `byte[]` variant only with **small caps approved against your real memory budget**. Bounding input prevents unbounded growth, but does not make large data free.

## 6. Keeping Memory Low for Large Inputs: Stream to File, Do Not Pile Into RAM

If business logic needs to process or store content larger than is reasonable to keep on the heap, use `InputStream` and `OutputStream` with a **fixed buffer**:

~~~text
Untrusted source --> InputStream --(8 KiB/chunk)--> byte counter
                                                        |
                                                 exceeds limit?
                                                 /            \
                                               yes             no
                                               |                |
                                             reject       OutputStream
                                                     (file/processing layer)
~~~

In section 5's program, `copyAtMost` already follows this shape. When `out` is `Files.newOutputStream(temp)`, the application never holds the entire payload in a `byte[]`. Switching to a file does **not** mean dropping limits: a sender could fill the disk if you used `InputStream.transferTo(fileOut)` without checking byte counts.

### Temporary Files and Output Integrity

For a real upload, write to a **bounded temporary file**, promoting it to the final filename only **after all data is received and validated**:

~~~java
// Illustrative example in a method with throws IOException.
// input, targetDir, and targetName have been validated in the calling layer.
Path temporary = Files.createTempFile(targetDir, "upload-", ".part");
boolean completed = false;
try {
    try (OutputStream out = Files.newOutputStream(
            temporary, StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        copyAtMost(input, out, MAX_UPLOAD_BYTES);
    }

    // Set completed=true only when all content checks succeed.
    validateUploadedFile(temporary);
    completed = true;
} finally {
    if (!completed) {
        Files.deleteIfExists(temporary);
    }
}

// Continue processing/moving temporary to final location per application policy.
~~~

This is an **illustrative design snippet**, not a standalone program: you must define `input`, `targetDir`, `MAX_UPLOAD_BYTES`, `validateUploadedFile`, and the file-publishing step. It emphasizes that if data is rejected, the temp file containing partial writes **must be deleted**; an exception does not automatically roll back bytes already written to disk. Production code must manage target naming policy, write permissions, cleanup, and move operations per data-consistency requirements.

### A Fixed Buffer Is One Piece, Not All of Memory

A loop with an 8 KiB buffer has low RAM cost for **moving bytes**, yet:

- If output is `ByteArrayOutputStream`, data still accumulates; a fixed read buffer does not cap the heap.
- If you subsequently call `Files.readAllBytes(temp)`, the application loads the whole file into RAM anyway.
- If a parser builds a large object list from the input, parser memory can spike even though input was read in chunks.
- If 100 concurrent requests each hold 1 MiB, payloads alone already take ~100 MiB, excluding array copies, thread stacks, and other objects. Limit **concurrency** alongside per-request caps.

## 7. Using `readNBytes(int)` Safely for Small Inputs

`InputStream.readNBytes(int len)` (since Java 11) is concise when the application **permits accumulating bytes in memory** and has chosen a small cap.

To reject data exceeding `limit`, you can read **`limit + 1`** bytes to create an over-limit signal:

~~~java
int limit = 1 * 1024 * 1024;  // Example 1 MiB set by application.
byte[] payload;

try (InputStream in = openUntrustedStream()) {
    byte[] candidate = in.readNBytes(limit + 1);
    if (candidate.length > limit) {
        throw new IOException("Input too large");
    }
    payload = candidate;
}
~~~

**This is an illustrative snippet**, requiring an implementation of `openUntrustedStream()` and a specific error policy.

Points to read carefully:

- `readNBytes(limit)` only guarantees returning **no more than `limit` bytes**; reading `limit` bytes does not mean the input ended. Thus calling only `readNBytes(limit)` and assuming "all valid data was read" can **silently truncate excess bytes**.
- Reading `limit + 1` distinguishes over-limit cases without reading the entire remainder. Pick `limit` small enough that the needed allocation fits within your heap budget.
- `limit` must be non-negative and **strictly less than `Integer.MAX_VALUE`** before adding 1; an untrusted or huge limit can cause integer overflow / `OutOfMemoryError`.
- `readNBytes(int)` may use **temporary memory** proportional to bytes read; it does not promise allocating only a single array matching the returned length.
- `readNBytes(int)` does not close the stream; caller's `try-with-resources` handles closing.
- If payloads can be large or concurrency high, use `copyAtMost` writing to a file/processor instead of allocating `byte[]`.

Never write `readNBytes(Integer.MAX_VALUE)` thinking "it's safe because a limit was passed": that still permits gigabytes of data onto the heap.

## 8. HTTP, Content-Length, Uploads, and Slow Inputs

A web request can arrive via **chunked transfer** or lack a reliable length. Even when a length header is present:

1. **Early check:** if `Content-Length` is valid and exceeds the cap, reject before reading the body.
2. **Actual enforcement:** while reading chunks, count bytes and stop immediately upon exceeding the cap, regardless of what headers claim.
3. **Do not trust headers for array allocation:** avoid `new byte[(int) contentLength]` when the value is unvalidated, as casting can overflow or the client may declare a false size.
4. **Configure timeouts/deadlines:** a byte cap does not stop a client sending 1 byte every few seconds forever. Read duration, minimum throughput, or deadlines must be handled at the server/network layer.
5. **Limit concurrent connections/tasks:** per-request caps are not enough when many simultaneous requests consume RAM/CPU/disk together.
6. **Use built-in framework/server limits** for request size, multipart, file count, part count, and parser layers; enforce application-layer limits as well when needed. Because some frameworks buffer before application code ever sees `InputStream`, limits placed only after buffering arrive too late.

If a client exceeds the cap, stream/connection closing, error responses, and temp-file cleanup depend on the protocol/framework. `copyAtMost` only detects the threshold; it neither chooses HTTP status codes nor manages sockets.

## 9. Compressed Data: Bounding Decompressed Bytes

A gzip/zip file can be **small compressed yet huge once decompressed**. Limiting raw upload size alone is not enough to protect heap, disk, and CPU during decompression.

Illustrative example showing a cap placed **after** decompression (assuming `raw` is the gzip file stream and `output` is a managed output):

~~~java
try (GZIPInputStream expanded = new GZIPInputStream(raw)) {
    copyAtMost(expanded, output, MAX_EXPANDED_BYTES);
}
~~~

Requires `import java.util.zip.GZIPInputStream` and `MAX_EXPANDED_BYTES`, `raw`, `output` in scope. In real cases, the **raw source also needs its own limit** before/during decompression; an untrusted request must not be allowed to stream infinite compressed data.

Why does cap placement matter? `GZIPInputStream.read(...)` returns **decompressed bytes**. Counting `expanded` after the decompressor measures the size the consumer actually has to process. For ZIP archives, track **per-entry and total entry sizes**, entry counts, path depth, CPU/time limits, and extraction targets. Never blindly trust uncompressed-size metadata recorded inside archives.

**Byte limits do not solve every parser risk.** For instance, a few MiB of JSON can still make a parser allocate huge numbers of objects or deeply nested structures. For complex formats, add depth, element count, string length, and processing-cost limits in the appropriate parser.

## 10. Calculating Heap Budgets Under Concurrent Requests

A cap of `C` bytes per request **does not mean** peak heap is only `C`:

- `ByteArrayOutputStream` may retain an internal buffer larger than active bytes; `toByteArray()` allocates a new array and copies data.
- After converting to `String` or parsing JSON, a second object representation may coexist with `byte[]`.
- Decoders, libraries, collections, caches, and other requests share memory simultaneously.
- The garbage collector may not immediately reclaim unreferenced buffers.

Visualize a capacity-planning calculation:

~~~text
Peak memory ≈ concurrent requests
              × (max payload + copy/decoder/parser/buffers)
              + application baseline memory
~~~

This is a **budgeting model** for planning, not an exact memory guarantee for every JVM.

For example, with **50 concurrent requests**, each allowed up to **2 MiB** payload: payload arrays alone can occupy **100 MiB**; factoring in internal buffers and copies per request, usage can be substantially higher. Therefore a service typically needs all of:

- Per-request byte cap;
- Concurrent in-flight request cap;
- Throttling/queuing for large tasks;
- Post-parse / post-decompression data caps;
- Metrics on actual sizes, rejection rates, heap, and GC;
- Deadlines/read timeouts and cancellation mechanisms.

Without a clear memory budget, prefer streaming to disk or chunked processing, avoiding holding untrusted data entirely on the heap.

## 11. When to Throw Errors vs. Return Results?

**Data of exact length `maxBytes` is valid** when the rule allows "at most N bytes"; `maxBytes + 1` is rejected. Helpers should make this contract explicit in names, Javadoc, and tests.

Suggested signature:

~~~java
static long copyAtMost(InputStream in, OutputStream out, long maxBytes)
        throws IOException
~~~

It returns bytes accepted/written upon reaching EOF within the limit. When exceeded, throw a recognizable exception such as `LimitExceededException extends IOException`. That lets callers distinguish "too large" (which can map to HTTP 413 at the web layer) from genuine disk/network failures. HTTP status codes are an **application/framework decision**, outside `InputStream`'s contract.

**Do not return the initial bytes and treat the input as complete** when excess data remains. If a feature only needs a *prefix* (e.g., sniffing magic bytes), design a separate `readPrefix` API, document clearly that the remainder **has not been processed**, and bound subsequent reads. Reading a prefix and validating a full payload are two distinct problems.

Also never catch `OutOfMemoryError` as a size-control mechanism. Prevention through caps, streaming, resource budgets, and concurrency limits is far more effective and reliable.

## 12. Easy-to-Miss Failure Modes

| Practice | Why is it wrong or incomplete? | Remedy |
| --- | --- | --- |
| `input.readAllBytes()` on unbounded uploads | Accepts unlimited data onto the heap | Use a capped byte-counting loop or preconfigured server limit |
| `Files.readAllBytes(path)` on user-created files | File may be huge or change between check and read | Read via `Files.newInputStream` and count actual bytes |
| `input.available()` to compute total size | It estimates non-blocking readable data only | Never use as total length or limit |
| Blindly trusting HTTP `Content-Length` | Header may be absent, wrong, or mismatch actual bytes | Check early and re-verify while streaming |
| `readNBytes(cap)` then assuming EOF | Reading `cap` bytes does not say stream ended | Read up to `cap + 1` or probe 1 byte after `cap` |
| `transferTo(new ByteArrayOutputStream())` | Can pile the whole input onto the heap | Use a bounded helper and suitable output |
| 8 KiB read buffer yet unbounded `ByteArrayOutputStream` output | Read buffer stays small while target buffer grows | Count and reject before exceeding |
| Checking `total + count > cap` on large values | Sum can overflow | Compare `count > cap - total` |
| Limiting only compressed bytes | Decompressed data can still explode | Cap after decompressor plus separate raw cap |
| Checking file/stream only before parsing | Parser can allocate huge numbers of objects | Also limit structure/depth/element counts |
| Throwing on cap excess while keeping temp file | Leaves partial garbage filling disk | Clean up temp file in `finally` |
| Not closing streams on error | Leaks file descriptors/sockets | `try-with-resources` according to resource ownership |
| Having byte caps without timeouts | Slow sources can tie up requests indefinitely | Timeouts/deadlines and task cancellation |
| Setting cap from client-supplied values | Client can pick any cap it wants | Take caps only from trusted config/policy |

## 13. Minimum Recommended Test Suite

For `copyAtMost` or `readAtMost`, test these scenarios:

1. **Empty input, cap = 0:** returns empty / count 0, no error.
2. **1-byte input, cap = 0:** throws limit-exceeded exception.
3. **Input shorter than cap:** receives all bytes then EOF.
4. **Input equal to cap:** receives all bytes, probing next byte yields EOF.
5. **Input exceeding cap by 1 byte:** rejected.
6. **Input exceeding cap by many bytes:** rejected without reading the entire remainder.
7. **Input larger than 8 KiB buffer:** counts accurately across multiple `read` calls.
8. **`InputStream` returning small chunks:** processes to EOF; does not treat short reads as termination.
9. **File destination:** output file capped at accepted bytes; temp file deleted on failure.
10. **Compressed input:** cap enforced on decompressed bytes, not just raw compressed size.
11. **Huge/negative limits:** rejected by policy before allocating arrays or causing arithmetic overflow.
12. **Mid-stream I/O failure:** caller receives error and cleans up resources; incomplete payload is never published as success.

You can build a test stream that omits total size or returns at most 2–3 bytes per call to verify loop resilience. Also test blocking streams to validate **deadlines**, while avoiding flaky timing-dependent tests.

For quantitative tests, specify caps in **bytes**; strings with Vietnamese diacritics or emojis have UTF-8 byte counts different from UTF-16 code unit counts. When the limit is in bytes, never measure with `String.length()`.

## 14. Code Review Checklist

- [ ] Caps for each input type are chosen by the application, clearly in **bytes**, and fit memory budgets.
- [ ] Untrusted inputs **count actual bytes while reading**, rather than trusting headers or `available()`.
- [ ] **Exact-cap** inputs are accepted; byte **cap + 1** is rejected.
- [ ] Counter arithmetic cannot overflow; read buffer has fixed size.
- [ ] Payloads are not held entirely in `ByteArrayOutputStream` or `byte[]` unless small enough.
- [ ] Decompressed data and parsers have separate limits where needed.
- [ ] `InputStream`, `OutputStream`, and temporary files are lifecycle-managed; partial files are never published.
- [ ] Concurrency and time limits exist at connection/application layers; byte caps are not confused with timeouts.
- [ ] Tests cover empty input, exact limit, limit + 1, short reads, EOF, I/O errors, and cleanup.
- [ ] Code targets the intended Java version cleanly without experimental APIs or obsolete Java mechanisms.

## 15. Self-Check

**Question 1.** `readNBytes(1024)` returns a 1024-byte array. Is the input guaranteed to be only 1024 bytes long?

**No.** The method only guarantees reading at most 1024 bytes. Byte 1025 may still remain. To reject payloads longer than 1024, probe one extra byte or use `readNBytes(1025)` with a small enough cap.

**Question 2.** If an 8 KiB buffer is used, does `transferTo` into `ByteArrayOutputStream` bound RAM?

**No.** The `ByteArrayOutputStream` destination still accumulates bytes. A small read buffer does not stop the target buffer from growing with input size.

**Question 3.** A gzip upload is 200 KiB and the raw-body cap is 1 MiB. Can it be decompressed straight into `ByteArrayOutputStream` without another cap?

**No.** Expanded contents can be vastly larger; place a cap **after** `GZIPInputStream`, and consider chunked streaming to a file or processor.

**Question 4.** If a client stops sending EOF right after sending the exact cap, can the `cap + 1` byte probe block?

**Yes.** Byte caps do not replace connection timeouts or deadlines. The application needs both.

**Question 5.** When rejecting an oversized input after partially writing to a file, what should you do?

**Close the stream and delete the temporary file**, never treating partial data as a valid file. Publish a file only after full content verification within limits.

## Official API Documentation

- [`InputStream` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html): `read`, `readAllBytes`, `readNBytes`, `available`, `transferTo`, and contract bounds.
- [`InputStream` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html): verify these APIs and principles on modern JDKs.
- [`ByteArrayOutputStream` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/ByteArrayOutputStream.html): growable buffer; `toByteArray` allocates a new array.
- [`Files` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): opening file streams, file size, temp files, and `readAllBytes`.
- [`GZIPInputStream` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPInputStream.html): `read` returns **decompressed** bytes.
- [`ZipInputStream` — Java SE 11](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/ZipInputStream.html): handling individual ZIP entries and decompressed bytes.

**Takeaway:** Application-protective limits must be **enforced inside the read loop**, using **actual bytes received**. Use a fixed byte buffer, reject upon seeing an excess byte, handle EOF, and close resources. When data is large, stream to a bounded sink; when data is compressed or structured, additionally cap post-decompression/post-parse costs. These principles apply to Java 11 and modern JDKs.
