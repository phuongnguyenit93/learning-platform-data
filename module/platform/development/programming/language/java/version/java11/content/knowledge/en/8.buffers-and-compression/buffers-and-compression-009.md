# Finishing Compression, Decompression, and Resource Cleanup (Java 11+)

## 1. Why "Done with Data" Does Not Mean "Resources Released"

In Java NIO and binary data processing, a program frequently needs to **compress** a byte region, transfer the compressed bytes elsewhere, and then **decompress** them to recover the original data. The two classes `java.util.zip.Deflater` and `java.util.zip.Inflater` provide compression/decompression using the **zlib** format; they operate on `byte[]` or `ByteBuffer`.

When using these classes directly, you must distinguish three steps:

1. **Signaling there is no more input data to compress**: `Deflater.finish()`.
2. **Checking that compression/decompression has actually completed**: `Deflater.finished()` or `Inflater.finished()`.
3. **Releasing the compressor/decompressor resources**: `end()` (Java 11 compatible); on newer JDKs there is also `close()` where supported.

These are three **different** moments in time. Calling `finish()` does not mean all final compressed bytes have been generated. Calling `finished()` only checks status and **does not** release resources. Calling `end()` too early can discard unprocessed data.

The content below uses knowledge that **remains applicable today**, while accurately noting API differences between Java 11 and newer JDKs.

## 2. Key Lifecycle Table

| Class | Method | Role | Do not misunderstand |
| --- | --- | --- | --- |
| `Deflater` | `setInput(...)` | Supplies uncompressed bytes | Does not signal the end of all input |
| `Deflater` | `finish()` | Signals that **all** input has been supplied; requests stream termination | **Does not** return all remaining compressed bytes by itself |
| `Deflater` | `deflate(...)` | Emits compressed bytes into output buffer; may require multiple calls | A single call is not guaranteed sufficient |
| `Deflater` | `finished()` | `true` once **all compressed output** has been emitted | Does not release resources |
| `Deflater` | `end()` | Closes the compressor, releases resources, and discards unprocessed data | Does not replace draining all compressed data |
| `Inflater` | `setInput(...)` | Supplies compressed bytes | May supply only part of the stream |
| `Inflater` | `inflate(...)` | Recovers original bytes into output region | May return `0` even when the stream has not ended |
| `Inflater` | `finished()` | `true` once the valid end of the **compressed stream** is reached | Does not release resources |
| `Inflater` | `needsInput()` | Needs more compressed bytes to continue | **Does not** mean decompression is done |
| `Inflater` | `needsDictionary()` | Compressed stream requires a decompression dictionary | Does not supply the dictionary automatically |
| `Inflater` | `end()` | Closes the decompressor and releases resources | Does not prove data was completely decompressed |

**`Inflater` has no `finish()` method corresponding to `Deflater.finish()`.** The decompression side knows it is done by detecting the valid end of the compressed stream, at which point `Inflater.finished()` returns `true`.

Lifecycle model example:

```text
COMPRESSION
setInput → (all input supplied) → finish()
         → deflate(...) repeatedly → finished() == true
         → collect final compressed bytes → end() in finally

DECOMPRESSION
setInput → inflate(...) repeatedly → finished() == true
          → check trailing bytes / data policy → end() in finally
                  ├─ needsInput() and not finished: need more input / truncation error
                  ├─ needsDictionary(): need matching dictionary
                  └─ DataFormatException: malformed compressed data
```

## 3. Using Deflater Properly: finish, deflate, finished, end

### 3.1. `finish()` only marks the end of input

Once **all source bytes** have been passed to `Deflater` via `setInput`, call:

```java
deflater.finish();
```

This call signals that **no new input will follow**. It allows the compressor to emit the stream trailer and any buffered bytes required for a complete zlib stream. To collect all output, keep calling `deflate(...)` until `finished() == true`:

```java
byte[] chunk = new byte[1024];
while (!deflater.finished()) {
    int count = deflater.deflate(chunk);
    // Write exact count bytes [0, count) to destination.
}
```

This is an **illustrative code fragment**, not a standalone program. The complete code in Section 5 also handles no-progress conditions and guarantees `end()`.

**Never call `finish()` while more input still needs to be supplied.** When compressing data across multiple chunks, supply each chunk at the appropriate time and call `finish()` only after the **final chunk** has been handed to the compressor. Then continue draining all remaining output.

### 3.2. `finished()` indicates all compressed bytes have been emitted

`Deflater.finished()` returns `true` once the end of the compressed output stream has been reached. While `false`, compressed bytes or trailer bytes may still remain to be produced. Stopping early yields a truncated stream, causing decompression to fail or never reach `Inflater.finished()`.

Because output can exceed a temporary buffer, never assume one `deflate(chunk)` call suffices. When using a fixed-size buffer, always store the exact byte count returned by each call.

### 3.3. `end()` releases resources, even on errors

`Deflater` holds compressor state and underlying zlib library resources. On **Java 11**, the proper management pattern is:

```java
Deflater deflater = new Deflater();
try {
    // setInput, finish, deflate until finished...
} finally {
    deflater.end();
}
```

The `finally` block still executes if an exception is thrown inside `try`. **Do not wait for garbage collection to free zlib resources**; release them explicitly once the compressor is no longer needed. After `end()`, the instance can no longer be used for compression.

`reset()` can reinitialize state to compress a new stream while the compressor is **not yet closed**, but it **does not replace `end()`** and is not a final resource cleanup mechanism.

## 4. Using Inflater Properly: finished, needsInput, needsDictionary, end

### 4.1. Decompress to the end of the stream, not just until a buffer fills

`Inflater.inflate(...)` produces some original bytes on each call. Typically you must loop:

```java
while (!inflater.finished()) {
    int count = inflater.inflate(outputChunk);
    // Process count decompressed output bytes.
}
```

This is **illustrative code**; it needs `count == 0` state handling as shown in Section 5. When `inflate(...)` returns `0`, **never assume decompression is done**. Check:

- `inflater.finished()`: reached valid end of compressed stream; stop.
- `inflater.needsInput()`: insufficient compressed bytes; supply more input if the source still has data.
- `inflater.needsDictionary()`: requires the matching decompression dictionary; if unsupported by the application, report an error.
- None of the above yet no new bytes produced: do not infinite-loop; handle the no-progress condition per application design.

If decompressing from **a byte array representing the entire compressed stream**, `needsInput() == true` while `finished() == false` means the stream **lacks a complete ending**: report a missing/truncated data error. For streaming sources, `needsInput()` first means **feed more data**; only conclude truncation when the source hits EOF while still not `finished()`.

### 4.2. Detecting corrupt data and trailing bytes

`inflate(...)` can throw `DataFormatException` if zlib data is malformed. Handle it or wrap it in `IOException` for outer API layers as shown in the complete example.

`Inflater.getRemaining()` reports how many input bytes **already supplied to the inflater** remain unconsumed. When the format mandates **exactly one zlib stream**, you can check `getRemaining() == 0` after `finished()`.

**Note:** A real application may intentionally append metadata or multiple data frames right after a compressed stream; in that case, handle trailing bytes according to the **specific protocol** rather than assuming all leftover bytes are invalid. For multi-chunk streaming sources, `getRemaining()` reflects only input currently held by the inflater, not unread chunks still in the source.

### 4.3. `end()` must run even when decompression fails

`Inflater` likewise holds zlib state/resources. On Java 11:

```java
Inflater inflater = new Inflater();
try {
    // setInput, inflate, and check finished, data errors...
} finally {
    inflater.end();
}
```

`end()` cleans up resources, yet **does not prove decompression succeeded**. Therefore, checking `finished()` and validating results must occur **before** closing resources; final cleanup runs in `finally` regardless of success or failure.

## 5. Complete Example: Compressing, Decompressing, Checking Completion, and Cleanup

The following example runs standalone on **Java 11+** with no external libraries. It intentionally uses `try/finally` with `end()` for Java 11 compatibility, limits decompressed output size, and detects truncated streams, corrupt data, and trailing bytes.

Create the file **`CompressionLifecycleDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.DeflaterOutputStream;
import java.util.zip.Inflater;
import java.util.zip.InflaterInputStream;

public class CompressionLifecycleDemo {
    private static byte[] compress(byte[] data) throws IOException {
        Deflater deflater = new Deflater();
        try {
            deflater.setInput(data);
            deflater.finish();

            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] chunk = new byte[32];
            while (!deflater.finished()) {
                int n = deflater.deflate(chunk);
                if (n > 0) {
                    out.write(chunk, 0, n);
                } else if (!deflater.finished()) {
                    throw new IOException("Compression made no progress");
                }
            }
            return out.toByteArray();
        } finally {
            deflater.end();
        }
    }

    private static byte[] decompress(byte[] compressed, int maxBytes)
            throws IOException {
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be nonnegative");
        }

        Inflater inflater = new Inflater();
        try {
            inflater.setInput(compressed);
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] chunk = new byte[16];

            while (!inflater.finished()) {
                final int n;
                try {
                    n = inflater.inflate(chunk);
                } catch (DataFormatException ex) {
                    throw new IOException("Invalid compressed data", ex);
                }

                if (n > 0) {
                    if (n > maxBytes - out.size()) {
                        throw new IOException("Output limit exceeded");
                    }
                    out.write(chunk, 0, n);
                } else if (inflater.finished()) {
                    break;
                } else if (inflater.needsDictionary()) {
                    throw new IOException("Decompression dictionary required");
                } else if (inflater.needsInput()) {
                    throw new EOFException("Zlib stream did not finish");
                } else {
                    throw new IOException("Decompression made no progress");
                }
            }

            if (inflater.getRemaining() != 0) {
                throw new IOException("Trailing bytes after zlib stream");
            }
            return out.toByteArray();
        } finally {
            inflater.end();
        }
    }

    public static void main(String[] args) throws IOException {
        String text = "Xin ch\u00E0o Java 11! ".repeat(5);
        byte[] original = text.getBytes(StandardCharsets.UTF_8);
        byte[] compressed = compress(original);
        byte[] restored = decompress(compressed, 1024);

        System.out.println("round-trip = " + Arrays.equals(original, restored));
        System.out.println("utf8 = "
                + new String(restored, StandardCharsets.UTF_8)
                        .startsWith("Xin ch\u00E0o"));
        System.out.println("empty = "
                + Arrays.equals(new byte[0], decompress(compress(new byte[0]), 0)));

        try {
            decompress(Arrays.copyOf(compressed, compressed.length - 2), 1024);
            System.out.println("truncated = undetected");
        } catch (EOFException ex) {
            System.out.println("truncated = rejected");
        }

        byte[] corrupted = compressed.clone();
        corrupted[corrupted.length - 1] ^= 1;
        try {
            decompress(corrupted, 1024);
            System.out.println("corrupt = undetected");
        } catch (IOException ex) {
            System.out.println("corrupt = rejected");
        }

        try {
            decompress(compressed, 10);
            System.out.println("limit = missed");
        } catch (IOException ex) {
            System.out.println("limit = rejected");
        }

        byte[] withTrailing = Arrays.copyOf(compressed, compressed.length + 1);
        try {
            decompress(withTrailing, 1024);
            System.out.println("trailing = undetected");
        } catch (IOException ex) {
            System.out.println("trailing = rejected");
        }

        ByteArrayOutputStream sink = new ByteArrayOutputStream();
        try (DeflaterOutputStream zipped = new DeflaterOutputStream(sink)) {
            zipped.write(original);
        }
        try (InflaterInputStream unzipped =
                     new InflaterInputStream(
                             new ByteArrayInputStream(sink.toByteArray()))) {
            System.out.println("stream round-trip = "
                    + Arrays.equals(original, unzipped.readAllBytes()));
        }
    }
}
```

Compile and run with JDK 11 or later; `--release 11` verifies Java 11 syntax and APIs even when using a newer JDK:

```bash
javac --release 11 CompressionLifecycleDemo.java
java CompressionLifecycleDemo
```

**Actually verified output:**

```text
round-trip = true
utf8 = true
empty = true
truncated = rejected
corrupt = rejected
limit = rejected
trailing = rejected
stream round-trip = true
```

Explanation:

- **`round-trip = true`:** bytes after decompression match bytes before compression.
- **`utf8 = true`:** text containing Vietnamese characters is accurately restored via UTF-8.
- **`empty = true`:** an empty source payload also compresses and terminates validly; do not confuse with a missing compressed stream.
- **`truncated = rejected`:** intentionally strips the last two bytes of the compressed stream; the decompressor exhausts input before seeing a valid end marker and rejects it.
- **`corrupt = rejected`:** intentionally flips a bit in the trailing checksum byte; corrupt data is reported via `IOException` (wrapping `DataFormatException`).
- **`limit = rejected`:** the program blocks decompressed output exceeding `maxBytes`, preventing unbounded allocation.
- **`trailing = rejected`:** the program strictly requires **a single zlib stream** and rejects extra trailing bytes.
- **`stream round-trip = true`:** the example using `DeflaterOutputStream` and `InflaterInputStream` also recovers the data cleanly with `try`-with-resources.

Both `compress` and `decompress` place `end()` in `finally`, so native compressor/decompressor state and resources are released even on errors.

**Design limitation of the sample:** `decompress` accepts the entire compressed array upfront, so `needsInput()` inside the loop means the supplied array was insufficient to finish the stream. For large files or network streams, feed additional input as needed and enforce total decompressed byte caps chunk-by-chunk rather than reading everything into memory. The `getRemaining()` check here is an **application policy accepting only a single zlib stream**, not a requirement of every compressed format.

## 6. Distinguishing finish, finished, flush, close, and end

Similar method names across classes serve **different roles**:

| Method | Class | Meaning |
| --- | --- | --- |
| `finish()` | `Deflater` | Signals end of uncompressed input; must still call `deflate` until done |
| `finished()` | `Deflater` | Checks whether all compressed output has been generated |
| `finished()` | `Inflater` | Checks whether decompression reached a valid end of the compressed stream |
| `finish()` | `DeflaterOutputStream` | Writes remaining compressed bytes, **without closing** the underlying stream |
| `flush()` | `DeflaterOutputStream` | Flushes buffered data per flush policy; **does not complete the compressed stream** |
| `close()` | `DeflaterOutputStream` | Finishes remaining compressed output and closes the underlying stream |
| `close()` | `InflaterInputStream` | Closes the decompression stream and underlying stream, releasing associated resources |
| `end()` | `Deflater` / `Inflater` | Releases zlib resources of a directly used instance |

**Do not substitute `flush()` for `finish()`** when the goal is to produce **a complete compressed stream**. `flush()` merely pushes buffered data per flush mode rather than declaring the input source ended. Conversely, `DeflaterOutputStream.finish()` is used when you need to finalize a compressed stream while **keeping the underlying stream open** to apply further filters or write other protocol data.

When using streams, `try`-with-resources automatically calls `close()` even on exceptions:

```java
ByteArrayOutputStream sink = new ByteArrayOutputStream();

try (DeflaterOutputStream zipped = new DeflaterOutputStream(sink)) {
    zipped.write("Hello Java".getBytes(StandardCharsets.UTF_8));
}

byte[] compressedBytes = sink.toByteArray();
```

This is a **code fragment inside a method with appropriate declarations and imports**. Calling `close()` on `DeflaterOutputStream` finishes writing the remaining compressed bytes. `ByteArrayOutputStream` does not need to be closed to call `toByteArray()`; it merely holds bytes in memory.

### Compressor/decompressor ownership when using streams

Never assume every stream takes responsibility for freeing **an externally provided `Deflater`/`Inflater` instance**:

- If you construct `new DeflaterOutputStream(output)` or `new InflaterInputStream(input)` **without supplying** a compressor/decompressor, the stream creates an internal one and manages it on close.
- If you **create** a `Deflater`/`Inflater` yourself and pass it into the stream constructor, recognize that **the caller owns that instance** and must call `end()` after closing the stream.
- Closing a wrapper stream normally **closes the underlying stream** as well. Do not call `close()` if the application needs to keep the underlying stream open unless the design explicitly decouples lifecycles; `finish()` on `DeflaterOutputStream` does not close the underlying stream.

Java 11 pattern when the caller owns a compressor passed to a wrapper:

```java
Deflater custom = new Deflater(Deflater.BEST_SPEED);
try {
    try (DeflaterOutputStream zipped =
                 new DeflaterOutputStream(sink, custom)) {
        zipped.write(original);
    } // Closes stream; finishes the compressed stream.
} finally {
    custom.end(); // Releases the caller-created compressor.
}
```

This is an **illustrative snippet** assuming `sink`/`original` are declared inside a method handling `IOException`. Closing the stream first and calling `end()` afterward ensures the compressor stays alive while the wrapper writes the final trailer.

## 7. Version Differences: Java 11 vs. JDK 25 and Later

**This is a common source of version-incompatible code** if you read newer JDK Javadocs while forgetting Java 11 compatibility requirements.

- In **Java 11**, `Deflater` and `Inflater` **do not implement `AutoCloseable` directly**. Hence `try (Deflater d = new Deflater()) { ... }` **will not compile with `javac --release 11`**. Use `try/finally` and call `end()` as shown in the complete example.
- Starting in **JDK 25**, `Deflater` and `Inflater` implement `AutoCloseable`; `close()` invokes `end()`. In code targeting JDK 25+ only, you can use `try`-with-resources directly.
- **Stream classes** such as `DeflaterOutputStream` and `InflaterInputStream` have supported `AutoCloseable` since before Java 11; `try`-with-resources on those streams **works directly on Java 11**.

Illustrative code **for JDK 25+ only, not Java 11**:

```java
// Compiles only when targeting JDK 25+ APIs:
try (Deflater compressor = new Deflater()) {
    compressor.setInput(data);
    compressor.finish();
    // Continue deflate(...) until compressor.finished().
} // close() is equivalent to end().
```

Calls to `finish()`, `finished()`, and `end()` remain practically meaningful today; adding `AutoCloseable` does not collapse `finish` and `end` into a single operation. If you want **a single codebase compatible from Java 11 through newer releases**, the `try/finally + end()` pattern remains the right choice.

## 8. Using ByteBuffer for Input and Output

In Java 11, the `setInput(ByteBuffer)`, `deflate(ByteBuffer)`, and `inflate(ByteBuffer)` overloads let you compress and decompress without routing every byte through intermediate arrays. These methods operate on the **remaining region** and update each `ByteBuffer`'s `position` as bytes are consumed or written.

Standalone example **`ByteBufferZlibExample.java`**:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

public class ByteBufferZlibExample {
    public static void main(String[] args) throws Exception {
        ByteBuffer data = ByteBuffer.wrap("AAA".getBytes(StandardCharsets.UTF_8));
        ByteBuffer compressed = ByteBuffer.allocate(64);

        Deflater compressor = new Deflater();
        try {
            compressor.setInput(data);
            compressor.finish();
            while (!compressor.finished()) {
                int n = compressor.deflate(compressed);
                if (n == 0 && !compressor.finished()) {
                    throw new IllegalStateException("Output buffer is too small");
                }
            }
        } finally {
            compressor.end();
        }
        compressed.flip();

        ByteBuffer restored = ByteBuffer.allocate(64);
        Inflater decompressor = new Inflater();
        try {
            decompressor.setInput(compressed);
            while (!decompressor.finished()) {
                int n = decompressor.inflate(restored);
                if (n == 0 && !decompressor.finished()) {
                    if (decompressor.needsDictionary()) {
                        throw new IllegalStateException("Dictionary required");
                    }
                    if (decompressor.needsInput()) {
                        throw new IllegalStateException("Truncated compressed data");
                    }
                    throw new IllegalStateException("Cannot make progress");
                }
            }
        } finally {
            decompressor.end();
        }
        restored.flip();
        System.out.println("result = " + StandardCharsets.UTF_8.decode(restored));
        System.out.println("source remaining = " + data.remaining());
        System.out.println("compressed remaining = " + compressed.remaining());
    }
}
```

Commands:

```bash
javac --release 11 ByteBufferZlibExample.java
java ByteBufferZlibExample
```

**Verified output:**

```text
result = AAA
source remaining = 0
compressed remaining = 0
```

Key points to remember:

- `deflate(compressed)` writes compressed bytes into the output `ByteBuffer` and advances `position`; call `compressed.flip()` before turning it into **input** for `Inflater`.
- `inflate(restored)` writes decompressed bytes into `restored` and advances `position`; call `restored.flip()` before UTF-8 decoding.
- For the short `"AAA"` example, a 64-byte buffer is large enough. In real workloads, never fix a small buffer and assume it always fits: drain/read in chunks and handle full output buffers.
- A `ByteBuffer` can be heap or direct; what matters is having accurate **`position`, `limit`, and `remaining`** at call time.

## 9. Common Bugs and Fixes

| Issue | Why it happens | How to fix |
| --- | --- | --- |
| Calling `Deflater.end()` right after `finish()` | Compressed bytes or trailer remain unemitted | Call `deflate` until `finished() == true` **before** releasing |
| Calling `Inflater.end()` after a single `inflate` | Not all original data or the stream end may have been reached | Loop until `finished()`, handling `needsInput` / `needsDictionary` |
| `inflate()` returns `0` and loop spins forever | Failed to check stalled states | Check `finished`, `needsInput`, `needsDictionary` and fail if stalled |
| Concluding "decompression is done" from `needsInput()` | `needsInput` only means **current input** is exhausted | Consider complete only when `finished()`; if source hit EOF without finishing, report truncated stream |
| Calling `flush()` instead of `finish()` | Flush does not guarantee terminating the compressed stream | Use `finish()` or stream `close()` as required |
| Using `try/finally` only for output, forgetting `end()` | Caller-owned compressor/decompressor may retain native resources | Close/end owned objects in `finally` (Java 11) |
| Writing incomplete compressed bytes / not draining `deflate` | Decompressor never sees valid end marker | Only publish output after `Deflater.finished()` |
| Using `try (Deflater d = ...)` with `--release 11` | `Deflater` gained `AutoCloseable` only in JDK 25 | On Java 11, use `try/finally + end()` |
| Decompressing untrusted data with `readAllBytes()` | Can expand enormously and exhaust memory | Enforce limits on total bytes, memory, and resources before accepting all output |
| Confusing zlib, raw DEFLATE, and GZIP | Headers/trailers and framing do not match | Use matching encode/decode pairs; use `GZIPOutputStream`/`GZIPInputStream` for GZIP |
| Assuming `reset()` frees resources | `reset` only reuses the object | End the lifecycle with `end()` or `close()` when supported by the API |

**Compression formats must match.** `new Deflater()` and `new Inflater()` use the matching zlib format. `nowrap=true` alters header/trailer expectations; never pair zlib on one side with raw DEFLATE on the other. For GZIP or ZIP files, use the respective stream/format classes instead of feeding raw container bytes into a default `Inflater`.

**Decompression data safety:** small compressed payloads can expand into huge outputs. When input is untrusted, applications must cap decompressed size, record/chunk counts, time, and resources appropriately. The example code uses `maxBytes` to illustrate an output cap, not a complete security suite.

## 10. Self-Check Questions

**1.** After `deflater.finish()`, can you call `deflater.end()` immediately?  
**Answer:** No if you need complete compressed output; you must keep calling `deflate` until `finished()`. `end` only releases resources.

**2.** `inflater.inflate(...)` returns `0` and `needsInput() == true`. Is decompression definitely finished?  
**Answer:** No. If reading from a stream, feed more bytes; if already at EOF while `finished()` is false, the data is truncated/incomplete.

**3.** Does `Inflater` have a `finish()` method like `Deflater`?  
**Answer:** No. The decompression side uses `finished()` to detect when the end of the compressed stream has been reached.

**4.** On Java 11, can `Deflater` be placed directly in a `try`-with-resources statement?  
**Answer:** No. `Deflater` only implements `AutoCloseable` starting in JDK 25. On Java 11, use `try/finally` and `end()`; `DeflaterOutputStream`, however, supports `try`-with-resources.

**5.** If the caller creates a `Deflater` and passes it to `DeflaterOutputStream`, who is responsible for closing the `Deflater`?  
**Answer:** The caller; call `end()` after the wrapper stream has closed/finished, rather than assuming the wrapper owns an external compressor.

**6.** Why call `compressed.flip()` after writing compressed bytes into a `ByteBuffer`?  
**Answer:** Because `position` is at the end of the newly written bytes; `flip()` resets the buffer so those bytes become **remaining input** for `Inflater`.

## 11. Key Takeaways

A proper lifecycle **finishes data first** and **frees resources afterward**:

- **Compression:** supply full input → `Deflater.finish()` → keep calling `deflate` until `finished() == true` → collect all output → `end()` in `finally`.
- **Decompression:** supply compressed bytes → call `inflate` and inspect state → confirm `Inflater.finished() == true` → check trailing bytes/format policy → `end()` in `finally`.
- **Streams:** use `try`-with-resources on `DeflaterOutputStream` and `InflaterInputStream`; `close()` closes the stream, whereas `DeflaterOutputStream.finish()` completes the compressed data **without closing** the underlying stream.
- **Versions:** Java 11 requires manual `end()` for `Deflater`/`Inflater`; starting in JDK 25, both classes support `AutoCloseable` directly. Either approach is valid when matched to the target JDK version.

Never confuse **out of input**, **all output emitted**, **decompressed to valid stream end**, and **resources released** as a single event.

### Official Documentation

- [Java 11 — Deflater: finish, finished, deflate, end](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Deflater.html)
- [Java 11 — Inflater: inflate, finished, needsInput, needsDictionary, end](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Inflater.html)
- [Java 11 — DeflaterOutputStream: finish and close](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/DeflaterOutputStream.html)
- [Java 11 — InflaterInputStream: close and decompressed reads](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/InflaterInputStream.html)
- [Java 25 — Deflater and AutoCloseable/close (Since 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/Deflater.html)
- [Java 25 — Inflater and AutoCloseable/close (Since 25)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/Inflater.html)
