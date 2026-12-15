# Compressing Data Using `Deflater` with Input and Output `ByteBuffer` (Java 11+)

## 1. Purpose and Scope

`java.util.zip.Deflater` uses the **DEFLATE** algorithm to compress a sequence of **bytes**. Starting in **Java 11**, the API directly supports `java.nio.ByteBuffer` on both sides:

```java
deflater.setInput(inputBuffer);
int bytesWritten = deflater.deflate(outputBuffer);
```

This makes it possible to work with NIO buffers, including **heap buffers** created via `ByteBuffer.allocate(...)` or `ByteBuffer.wrap(...)` and **direct buffers** created via `ByteBuffer.allocateDirect(...)`. Callers no longer need to convert every buffer into `byte[]` just to pass it to `Deflater`.

This lesson focuses on contracts that **still apply in modern Java**:

- How to prepare `position` and `limit` of an input `ByteBuffer`.
- How `setInput(ByteBuffer)` consumes bytes and updates `position`.
- How `deflate(ByteBuffer)` writes compressed bytes and updates the output's `position`.
- How to handle a small output buffer, call `finish()`, and loop until `finished()`.
- How to release resources with `end()`, verify with `Inflater`, and distinguish **zlib**, **raw DEFLATE**, and **GZIP** data.

`Deflater` compresses **bytes**; it does not compress `String` directly or automatically choose UTF-8. If the source data is text, encode it to bytes with `StandardCharsets.UTF_8` first, then decode with the same charset after decompression.

## 2. Core Java 11 APIs

| API | Role | Key points to remember |
| --- | --- | --- |
| `new Deflater()` | Creates a compressor with default compression level, outputting **zlib** format | Must call `end()` when finished |
| `setInput(ByteBuffer input)` | Supplies bytes in `input.position()..input.limit()` | Since Java 11; input position advances as bytes are consumed across `deflate` calls |
| `deflate(ByteBuffer output)` | Compresses and writes bytes to the buffer, defaulting to `NO_FLUSH` | Since Java 11; returns bytes written and advances output position |
| `deflate(ByteBuffer output, int flush)` | Compresses and controls flushing | Since Java 11; modes `NO_FLUSH`, `SYNC_FLUSH`, `FULL_FLUSH` |
| `needsInput()` | Indicates the currently supplied input has been completely consumed | Primarily used in chunked streaming compression |
| `finish()` | Signals that **no more input will be supplied**; requests stream completion | Does not mean all bytes have immediately been emitted |
| `finished()` | Indicates the end of the compressed stream has been reached | Used as the loop termination condition when draining output |
| `getBytesRead()` / `getBytesWritten()` | Total input bytes consumed / output bytes produced | Useful for metrics and monitoring |
| `end()` | Frees compression resources used by native zlib | Should be placed in `finally` |

The `byte[]` overloads remain valid as well. `ByteBuffer` support was added in Java 11 and does not deprecate the array-based methods.

## 3. Mechanics of `position`, `limit`, and `remaining()`

A `ByteBuffer` has:

- `capacity()`: maximum buffer capacity.
- `position()`: index of the next read or write.
- `limit()`: boundary that must not be exceeded during relative access.
- `remaining()`: number of bytes from current position to limit, equal to `limit - position`.

Only the **remaining** bytes of the input at the time it is passed to `Deflater` are treated as the input region. For the input buffer, `setInput` does not automatically switch the buffer to read mode or call `flip()`. The caller must set `position`/`limit` properly beforehand.

### 3.1. Preparing input: `put` then `flip`

```java
byte[] plain = "ABC".getBytes(java.nio.charset.StandardCharsets.UTF_8);
ByteBuffer input = ByteBuffer.allocateDirect(16);

input.put(plain); // position = 3, limit = 16
input.flip();     // position = 0, limit = 3: ready to read 3 bytes
deflater.setInput(input);
```

The snippet above is illustrative: the `deflater` variable must be created and managed as shown in the complete example in Section 5. As bytes are consumed by compression, `input.position()` advances by the bytes used; `input.limit()` does not change automatically.

When a buffer has a **prefix** that does not need compression—for example, the first two bytes are an application-managed header—you can set `input.position(2)` after `flip()`. Only the region from position 2 to limit is fed into the compressor. The complete example below demonstrates this exact case.

### 3.2. Collecting output: `clear`, `deflate`, `flip`, `get`

```java
ByteBuffer output = ByteBuffer.allocateDirect(64);

output.clear(); // position = 0; limit = capacity
int written = deflater.deflate(output);
// On success: output.position() advances by exactly written bytes.

output.flip();  // position = 0; limit = number of bytes just written
byte[] chunk = new byte[output.remaining()];
output.get(chunk);
```

Notes:

1. `clear()` **does not erase data in memory**; it only resets `position = 0` and `limit = capacity` so the buffer can be overwritten.
2. `deflate(output)` returns the number of **compressed output bytes written in that call**, not the number of input bytes read. `output.position()` advances by that exact number of bytes written.
3. `flip()` switches the output buffer from **written** state to **readable** state. If you forget `flip()` and read up to capacity, you may pull stale data or invalid bytes.
4. For a **direct buffer**, `hasArray()` is typically `false`; calling `output.array()` will fail. Use `get(byte[])` or a compatible NIO operation to extract the data.
5. The output `ByteBuffer` must be **writable**. Passing a read-only buffer (`asReadOnlyBuffer()`) causes `deflate(ByteBuffer)` to throw `ReadOnlyBufferException`.

In simple examples, allocating a fresh output buffer per pass avoids `clear`, but when compressing large volumes of data, **reusing** a small buffer keeps memory usage controlled.

## 4. Why Must `finish()` and `finished()` Be Combined?

`Deflater` is a **stateful** compressor. A single `deflate(ByteBuffer)` call does not necessarily emit all compressed data, even if all input has been read. Bytes may still be buffered inside the compressor, and zlib data also includes a trailer/checksum.

When the input is known to be complete, the proper sequence is:

1. Create `Deflater`.
2. Supply input via `setInput(ByteBuffer)` once the buffer is ready for reading.
3. Call `finish()` to signal **no new input will follow**.
4. Loop `deflate(output)`, extracting **the exact bytes written**, until `finished() == true`.
5. Concatenate chunks in order.
6. Call `end()` in `finally`, even if compression fails.

`needsInput() == true` only indicates the current input has been exhausted; **it does not prove** the compressor has emitted all bytes. In a single-shot compression flow, `finished()` is the reliable completion condition.

For **chunked streaming input**, there is an extra step: only call `setInput(nextInput)` when `needsInput()` allows supplying more; after supplying the final chunk, call `finish()` and continue draining output until `finished()`. Do not call `finish()` mid-stream and expect to keep feeding data into an already finalized compression stream.

When `deflate(...)` returns `0`, do not assume compression is done. No progress can happen because no new input was supplied, because the output buffer has no remaining space, or due to compression/flush state. Check `needsInput()`, `finished()`, and buffer capacity. In single-shot code after `finish()`, if the output buffer has positive remaining capacity and no error occurred, unexpected zero progress should be treated as an error to prevent an infinite loop.

## 5. Complete Example: Direct ByteBuffers on Both Sides and Decompression Verification

Create the file **`DeflaterByteBufferDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

public class DeflaterByteBufferDemo {
    static byte[] compress(ByteBuffer input) {
        Deflater deflater = new Deflater();
        try {
            deflater.setInput(input);
            deflater.finish();

            ByteBuffer output = ByteBuffer.allocateDirect(7);
            ByteArrayOutputStream result = new ByteArrayOutputStream();
            int chunks = 0;

            while (!deflater.finished()) {
                output.clear();
                int written = deflater.deflate(output);
                if (written == 0) {
                    throw new IllegalStateException("No compression progress");
                }
                if (written != output.position()) {
                    throw new IllegalStateException("Unexpected output position");
                }
                output.flip();
                byte[] chunk = new byte[output.remaining()];
                output.get(chunk);
                result.write(chunk, 0, chunk.length);
                chunks++;
            }

            System.out.println("output chunks > 1: " + (chunks > 1));
            System.out.println("input fully consumed: " + !input.hasRemaining());
            return result.toByteArray();
        } finally {
            deflater.end();
        }
    }

    static byte[] decompress(byte[] compressed, int capacity)
            throws DataFormatException {
        Inflater inflater = new Inflater();
        try {
            inflater.setInput(ByteBuffer.wrap(compressed));
            ByteBuffer output = ByteBuffer.allocate(capacity);

            while (!inflater.finished()) {
                if (!output.hasRemaining()) {
                    throw new DataFormatException("Output limit reached");
                }
                int read = inflater.inflate(output);
                if (read == 0) {
                    if (inflater.needsInput()) {
                        throw new DataFormatException("Truncated compressed data");
                    }
                    if (inflater.needsDictionary()) {
                        throw new DataFormatException("Dictionary required");
                    }
                    throw new DataFormatException("No decompression progress");
                }
            }

            output.flip();
            byte[] restored = new byte[output.remaining()];
            output.get(restored);
            return restored;
        } finally {
            inflater.end();
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] original = "Java 11 ByteBuffer | ".repeat(6)
                .getBytes(StandardCharsets.UTF_8);

        ByteBuffer input = ByteBuffer.allocateDirect(original.length + 4);
        input.position(2);
        input.put(original);
        input.flip();
        input.position(2);
        int sourceLimit = input.limit();

        byte[] compressed = compress(input);
        byte[] restored = decompress(compressed, original.length + 8);

        System.out.println("input position == limit: "
                + (input.position() == sourceLimit));
        System.out.println("compressed length > 0: " + (compressed.length > 0));
        System.out.println("round trip equals: " + Arrays.equals(original, restored));
        System.out.println("restored bytes: " + restored.length);
        System.out.println("direct hasArray: " + input.hasArray());

        Deflater readOnlyCheck = new Deflater();
        try {
            readOnlyCheck.setInput(ByteBuffer.wrap(original));
            readOnlyCheck.finish();
            try {
                readOnlyCheck.deflate(ByteBuffer.allocate(32).asReadOnlyBuffer());
            } catch (ReadOnlyBufferException expected) {
                System.out.println("read-only output: ReadOnlyBufferException");
            }
        } finally {
            readOnlyCheck.end();
        }
    }
}
```

Compile and run with **JDK 11+**. If using a newer JDK, `--release 11` forces the compiler to accept only APIs and language features available in Java 11:

```bash
javac --release 11 -encoding UTF-8 DeflaterByteBufferDemo.java
java DeflaterByteBufferDemo
```

**Verified exact output:**

```text
output chunks > 1: true
input fully consumed: true
input position == limit: true
compressed length > 0: true
round trip equals: true
restored bytes: 126
direct hasArray: false
read-only output: ReadOnlyBufferException
```

### Analysis of results

1. The string `"Java 11 ByteBuffer | "` has **21 ASCII bytes**; repeating it 6 times yields **126 bytes**. `StandardCharsets.UTF_8` encodes the entire string to bytes.
2. `input` is a **direct buffer** holding two bytes outside the range to compress: after `flip()`, `position(2)` skips the two-byte prefix. `Deflater` reads only the bytes from this position up to `limit`.
3. `deflater.setInput(input)` receives that exact remaining input slice; once compression finishes, `input.position() == sourceLimit` and `input.hasRemaining() == false`.
4. `output` is a direct buffer with a **capacity of only 7 bytes**. The compressed output exceeds 7 bytes, so it must be drained across multiple chunks. Each iteration calls `clear()` before writing, `flip()` before reading, and appends the chunk to `ByteArrayOutputStream`.
5. `Inflater` using the matching zlib format decompresses it back. `Arrays.equals(original, restored)` proves the decompressed output matches the input **byte-for-byte**, regardless of the exact compressed length produced by different zlib versions.
6. `input.hasArray() == false` is a property of direct buffers; calling `input.array()` would fail. `ByteBuffer.get(...)` is the valid way to read the data.
7. The separate check using `asReadOnlyBuffer()` output shows that `Deflater.deflate(ByteBuffer)` throws `ReadOnlyBufferException`. Never use a read-only output buffer for compression.

The `decompress` method in the example allocates an output buffer with a **known bound** (slightly above 126 bytes) and errors if that limit is exceeded. This allows safe round-trip testing for small data. For untrusted input, **do not allocate based on an unverified size**, and never decompress unboundedly into memory due to the risk of massive compressed-data expansion.

## 6. Heap Buffers, Direct Buffers, and Read-Only Buffers

| Buffer type | Created with | Valid as input? | Valid as output? |
| --- | --- | --- | --- |
| Heap, writable | `ByteBuffer.allocate(...)`, `ByteBuffer.wrap(byte[])` | Yes | Yes |
| Direct, writable | `ByteBuffer.allocateDirect(...)` | Yes | Yes |
| Read-only | `asReadOnlyBuffer()` | Yes, because `Deflater` only reads from input | **No**: output must be writable |

Direct buffers can be helpful when interfacing with NIO I/O operations and can reduce copying in certain scenarios. However, **you must not claim direct is always faster than heap**: performance, allocation cost, and copying overhead depend on data type, JVM, native libraries, and workload. When performance matters, measure with benchmarks on the real system.

Note that `Deflater` can take input from a buffer whose data is shared via `slice()`/`duplicate()`. For such buffers, isolate the `position..limit` region carefully so prefix/suffix bytes are not accidentally compressed. **Do not concurrently modify the content, position, or limit of the input** while `deflate` is executing; the API contract warns of undefined behavior.

## 7. Flushing and Stream Termination

The overload:

```java
int n = deflater.deflate(output, Deflater.NO_FLUSH);
```

is equivalent in flush mode to `deflater.deflate(output)`. The three modes are:

- **`NO_FLUSH`:** the standard mode. The compressor may buffer data for optimal compression; it does not force pending data out after every call.
- **`SYNC_FLUSH`:** flushes pending data at a synchronization point so the decompressor can process all data received so far; may reduce compression efficiency.
- **`FULL_FLUSH`:** in addition to flushing, resets compression state so the decompressor can restart from an appropriate point; frequent use can significantly degrade compression ratio.

For the **single-shot** compression program in Section 5, calling `finish()` and draining output until `finished()` is sufficient; **`SYNC_FLUSH` or `FULL_FLUSH` is not needed**.

If `SYNC_FLUSH`/`FULL_FLUSH` is genuinely required, per the Javadoc you must ensure the output buffer has room for the flush marker (**at least 6 bytes remaining** is recommended). If a call writes up to the entire remaining capacity, keep calling with the same flush mode and fresh output space to complete the flush. In flush loops, be careful not to loop blindly when no progress is made or no new output space is provided.

`finish()` does not automatically close the compressor; `finished()` does not automatically call `end()`. You must release resources with `end()`, even if compression fails mid-way.

## 8. Distinguishing zlib, raw DEFLATE, and GZIP

`Deflater` is a **DEFLATE compressor**, but the framing wrapped around the compressed bytes matters greatly:

| Format | How to compress in Java | Corresponding decompression |
| --- | --- | --- |
| **zlib** (default) | `new Deflater()` or `new Deflater(level, false)` | `new Inflater()` or `new Inflater(false)` |
| **Raw DEFLATE** (no zlib header/trailer) | `new Deflater(level, true)` | `new Inflater(true)` |
| **GZIP** | Use `GZIPOutputStream` to produce proper GZIP framing | Use `GZIPInputStream` |

**Do not write out the default `Deflater` output, label it `.gz`, and assume it is a valid GZIP file.** GZIP has its own header and trailer. Similarly, a ZIP archive contains entry metadata; a lone DEFLATE buffer is not a complete ZIP file.

When integrating APIs or protocols, both sides must agree on the format. If the receiver expects raw DEFLATE while the sender produces a zlib wrapper, decompression can fail even though the underlying compression algorithm is identical.

## 9. Common Mistakes and Fixes

| Symptom or false assumption | Cause | How to fix |
| --- | --- | --- |
| Empty output array | Input was not `flip()`ped, `position == limit`, or not enough `deflate` calls were made | Ensure input has `remaining() > 0`; call `finish()` and loop until `finished()` |
| Truncated tail in output | Stopped as soon as `needsInput() == true` or after a single `deflate` call | Keep draining output until `finished()` |
| Garbage or extra bytes read out | Reading `capacity` instead of actual bytes written | Use `written` or `flip()` + `remaining()` per chunk |
| `UnsupportedOperationException` on `buffer.array()` | Direct buffer or buffer without an accessible backing array | Use `get(byte[])`, `ByteBuffer.put/get`, or other NIO APIs |
| `ReadOnlyBufferException` | Passed a read-only output buffer | Supply a writable output buffer |
| Compression loop makes no progress | Output buffer is full, input not supplied, or state unmet | Check `remaining()`, `needsInput()`, `finished()`; never infinite-loop when returning `0` |
| Incorrect decompression output | Chunks concatenated out of order, dropped bytes, or zlib/raw/GZIP wrapper mismatch | Concatenate in order and decompress with matching format |
| `DataFormatException` in `Inflater` | Malformed, corrupted, or truncated compressed data | Check framing, length, and source integrity |
| Corrupted Vietnamese characters | Input encoded/decoded with mismatched charsets | Choose an explicit charset such as UTF-8 and use the same charset when decoding |
| Compressor leaks resources | Forgot to call `end()` when done | Use `try/finally` to always call `end()` |
| Assuming direct buffers are always optimal | Allocation/GC/native memory costs depend on workload | Benchmark and reuse buffers if appropriate |

**Scope limit of the example:** `DeflaterByteBufferDemo` collects all compressed bytes into a `ByteArrayOutputStream` and decompressed data into an in-memory buffer. For large streams, **write each output chunk directly to the destination** (file, channel, or output stream) and enforce size bounds; do not buffer everything in memory when size is unknown upfront.

## 10. Applying to Chunked Streaming Data

When data arrives from a `SocketChannel` or `FileChannel` in small `ByteBuffer` chunks, a typical flow is:

1. **Receive an input chunk**, putting the buffer into read mode with `flip()` if bytes were just read into it.
2. When `deflater.needsInput()`, supply the chunk via `setInput(buffer)`. While the compressor has not yet consumed it all, avoid modifying the buffer's `position`, `limit`, or content from another thread.
3. **Produce output chunks** by calling `deflate(output)` and processing the exact number of newly generated bytes. If the output buffer fills up, `flip()`, write the chunk to the destination, and `clear()` to continue.
4. Once all input chunks are exhausted and no more bytes remain to supply, call `finish()` once and keep draining output until `finished()`.
5. Release resources with `end()` even on I/O errors. To compress another independent message, create a new `Deflater` or intentionally call `reset()` while the compressor is still active, taking care not to mix old state with new data.

This is a **conceptual flow** for streaming, not a complete production program. A production implementation must also handle backpressure, partial channel writes, incomplete streams, input/output size limits, and retry policies. `deflate(...)` does not transmit generated bytes to a socket or file on its own.

**When to use `Deflater` directly?** When you need explicit control over input/output `ByteBuffer`s, NIO pipelines, or flushing behavior. If you simply compress into an `OutputStream` without direct buffer management, `DeflaterOutputStream` or `GZIPOutputStream` can be simpler depending on the required output format.

## 11. Self-Check Questions

**Question 1:** Does `setInput(ByteBuffer)` automatically call `flip()` on the buffer?  
**Answer:** No. The caller must prepare the valid byte region in `position..limit`.

**Question 2:** After `int n = deflater.deflate(out)`, what count does `n` represent?  
**Answer:** The number of **compressed bytes written into `out`**, and `out.position()` advances by `n` bytes.

**Question 3:** Does `needsInput() == true` mean compression is completely finished?  
**Answer:** No. Pending output may still remain; only `finished()` confirms the end was reached after `finish()`.

**Question 4:** Can `deflate` be called with `ByteBuffer.allocateDirect(...).asReadOnlyBuffer()` as the output?  
**Answer:** No. `ReadOnlyBufferException` will be thrown.

**Question 5:** Is the output of `new Deflater()` equivalent to a GZIP file?  
**Answer:** No. By default it produces compressed data with a **zlib** wrapper. For GZIP, use the corresponding GZIP APIs.

**Question 6:** Why should you avoid `output.array()` on a direct buffer?  
**Answer:** Direct buffers do not expose a `byte[]` via `array()`. Read the valid bytes with `get(...)` or APIs that work directly with `ByteBuffer`.

**Question 7:** When should `end()` be called?  
**Answer:** When the compressor is no longer needed; place it in `finally` after ensuring all required bytes have been processed in the normal path.

## 12. Key Takeaways

- **Java 11+** provides `Deflater.setInput(ByteBuffer)` and `Deflater.deflate(ByteBuffer)` to compress data using NIO buffers.
- **Input:** `position..limit` defines the remaining bytes; position advances as `Deflater` consumes bytes. **Output:** position advances by the exact number of compressed bytes written; use `flip()` to read the chunk.
- For complete input data, **`setInput` → `finish` → loop `deflate` until `finished` → `end`** is the pattern to remember.
- `needsInput()` only reflects whether supplied input is exhausted; **do not use it in place of `finished()`**.
- Direct buffers **do not require conversion to arrays before compression**, though the output buffer must still be writable; never call `array()` on buffers without a backing array.
- By default `Deflater` emits **zlib** format; raw DEFLATE and GZIP require their respective configuration/APIs.
- For large or untrusted inputs, manage native resources, byte counts, buffers, and decompression limits carefully.

**Official documentation:** [Oracle JDK 11 — Deflater](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Deflater.html), [Oracle JDK 11 — Inflater](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Inflater.html), [Oracle Java Current API — Deflater](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/zip/Deflater.html), [Oracle Java API — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html).
