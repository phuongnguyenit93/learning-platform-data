# Processing Loops When Input or Output Is Insufficient During Compression and Decompression

## 1. Nature of the Problem

When working with `ByteBuffer`, `java.util.zip.Deflater`, and `java.util.zip.Inflater`, **a single call to `deflate()` or `inflate()` is not guaranteed to process all data**. Input data may arrive in chunks while the output buffer has a bounded size. For instance, output might require 8,000 bytes while the buffer holds only 128 bytes, so the program must consume the 128 bytes produced and then continue processing.

Since Java 11, `Deflater` and `Inflater` directly support `ByteBuffer` via the overloads `setInput(ByteBuffer)`, `deflate(ByteBuffer)`, and `inflate(ByteBuffer)`. These APIs remain available in modern JDKs. The same loop-control rules also apply to the `byte[]` overloads.

You must clearly distinguish **three conditions**: the compressor/decompressor lacks input, the output buffer lacks space, and the entire compressed stream has actually finished. Never treat a `0` return value from a single call as the sole completion signal.

## 2. States That Determine the Next Action

| Condition | Meaning | Action |
| --- | --- | --- |
| `deflater.needsInput()` | Compressor has consumed the supplied input | If the source still has data, supply the next chunk; when EOF is known, call `finish()` at the right time. |
| `deflater.finished()` | Compression completed after `finish()` and all output drained | Stop the compression loop. |
| `inflater.needsInput()` | Decompressor has no pending compressed bytes | Supply more compressed bytes if the source has more; if truly at EOF yet not `finished()`, handle as an incomplete compressed stream. |
| `inflater.needsDictionary()` | Compressed stream requires a preset dictionary | Supply the matching dictionary or report an unsupported error. |
| `inflater.finished()` | Reached a valid end of the compressed stream | Stop the decompression loop; inspect trailing bytes if required by protocol. |
| `produced > 0` | Current call wrote `produced` output bytes | Consume that exact number of bytes, clear output, and call again if needed. |
| `produced == 0` | Current call produced no output bytes | Check the states above, buffer capacity, and forward progress; **never infinite-loop**. |

**`needsInput()` does not mean the external source has ended.** It only indicates that the data already supplied to the compressor/decompressor is exhausted. If a socket is waiting for new data, wait or return to the event loop instead of calling `inflate()` repeatedly in the same state.

Likewise, `finished()` is the true completion condition. Filling the output buffer in a single call does not prove all input has been processed.

## 3. `ByteBuffer` Mechanics: `clear()`, `flip()`, and Consuming Data

When using `deflate(ByteBuffer)` or `inflate(ByteBuffer)`, the result buffer is in **write mode**:

1. `output.clear()` resets `position = 0` and `limit = capacity` to prepare write space. Only do this **after** previous output data has been consumed; `clear()` does not erase memory or transmit data.
2. `int n = inflater.inflate(output)` or `deflater.deflate(output)` writes at most `output.remaining()` bytes and advances `position` by the actual bytes produced. `n` gives the output byte count for this pass.
3. `output.flip()` sets `limit` to the end of the newly written data and resets `position` to 0 so the exact output region can be read.
4. Read/write all bytes in `position..limit` before preparing for the next write pass.

If output is written to a channel and `channel.write(output)` accepts only **part** of the data, retain the unwritten portion. Calling `clear()` too early loses data. Continue writing until `!output.hasRemaining()`; a more complex pipeline may use `compact()` to preserve unconsumed bytes.

With `setInput(ByteBuffer)`, `Deflater` and `Inflater` advance the **input buffer's** `position` by the bytes consumed. Never arbitrarily modify that buffer's content, `position`, or `limit` while an operation is actively using it. When feeding in chunks, only supply the next chunk when `needsInput()` indicates it is appropriate.

## 4. Runnable Java 11+ Example: 3-Byte Input, 5–7-Byte Output

This example intentionally uses tiny buffers to demonstrate why looping is necessary. `Deflater` receives the full input yet has only a 7-byte output buffer. `Inflater` receives compressed data in chunks of at most 3 bytes and writes output into a 5-byte buffer. Both sides use the compatible **default zlib format**.

Create the file **`CompressionBufferLoopDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.io.EOFException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.DataFormatException;
import java.util.zip.Deflater;
import java.util.zip.Inflater;

public class CompressionBufferLoopDemo {
    public static void main(String[] args) throws Exception {
        String text = "Java11-".repeat(16);
        byte[] original = text.getBytes(StandardCharsets.UTF_8);

        byte[] compressed = compress(original);
        byte[] restored = decompress(compressed);

        System.out.println("originalBytes=" + original.length);
        System.out.println("compressedNonEmpty=" + (compressed.length > 0));
        System.out.println("roundTrip=" + Arrays.equals(original, restored));
        System.out.println("prefix=" +
                new String(restored, StandardCharsets.UTF_8).substring(0, 14));
    }

    private static byte[] compress(byte[] data) {
        Deflater deflater = new Deflater();
        try {
            deflater.setInput(ByteBuffer.wrap(data));
            deflater.finish(); // Example has supplied all source data.

            ByteArrayOutputStream sink = new ByteArrayOutputStream();
            ByteBuffer output = ByteBuffer.allocate(7);

            while (!deflater.finished()) {
                output.clear();
                int produced = deflater.deflate(output);

                if (produced == 0 && !deflater.finished()) {
                    throw new IllegalStateException(
                            "Deflater made no progress after finish()");
                }

                output.flip();
                byte[] part = new byte[output.remaining()];
                output.get(part);
                sink.writeBytes(part);
            }
            return sink.toByteArray();
        } finally {
            deflater.end();
        }
    }

    private static byte[] decompress(byte[] compressed)
            throws DataFormatException, EOFException {
        Inflater inflater = new Inflater();
        try {
            ByteArrayOutputStream sink = new ByteArrayOutputStream();
            ByteBuffer output = ByteBuffer.allocate(5);
            int nextInputOffset = 0;

            while (!inflater.finished()) {
                if (inflater.needsDictionary()) {
                    throw new IllegalStateException(
                            "Compressed stream requires a dictionary");
                }

                if (inflater.needsInput()) {
                    if (nextInputOffset == compressed.length) {
                        throw new EOFException(
                                "Input exhausted before decompression finished");
                    }

                    int length = Math.min(
                            3, compressed.length - nextInputOffset);
                    ByteBuffer fragment = ByteBuffer.wrap(
                            compressed, nextInputOffset, length);
                    inflater.setInput(fragment);
                    nextInputOffset += length;
                }

                output.clear();
                long bytesReadBefore = inflater.getBytesRead();
                int produced = inflater.inflate(output);

                if (produced > 0) {
                    output.flip();
                    byte[] part = new byte[output.remaining()];
                    output.get(part);
                    sink.writeBytes(part);
                    continue;
                }

                if (inflater.finished()) {
                    break;
                }
                if (inflater.needsDictionary()) {
                    throw new IllegalStateException(
                            "Missing decompression dictionary");
                }
                if (inflater.needsInput()) {
                    continue; // Next iteration supplies more input.
                }
                if (inflater.getBytesRead() > bytesReadBefore) {
                    continue; // Input was consumed even though no output was emitted yet.
                }
                throw new IllegalStateException(
                        "Inflater made no progress");
            }
            return sink.toByteArray();
        } finally {
            inflater.end();
        }
    }
}
```

Compile and run commands (JDK 17+; the code uses only APIs from Java 11):

```bash
javac CompressionBufferLoopDemo.java
java CompressionBufferLoopDemo
```

**Exact stdout:**

```text
originalBytes=112
compressedNonEmpty=true
roundTrip=true
prefix=Java11-Java11-
```

The string `"Java11-"` is 7 UTF-8 bytes, repeated 16 times for **112 bytes**. The decompressed bytes match the source bytes, so `roundTrip=true`. The compressed length depends on the algorithm/configuration and must not be assumed constant, so the example only verifies non-empty compressed output.

**Compression loop:** after `setInput` and `finish`, `deflate(output)` writes at most 7 bytes per call. The program calls `flip()`, reads the exact generated bytes, writes them to `ByteArrayOutputStream`, and calls `clear()` for the next pass until `deflater.finished()`. The `finish()` flag signals that **no more input is coming**; it does not mean the very next call will fit all remaining output.

**Decompression loop:** if `inflater.needsInput()` and compressed bytes remain, the program supplies a fragment of at most 3 bytes. Each `inflate(output)` call can produce at most 5 bytes; if output is produced, it is consumed before calling again. If input truly runs out before `finished()`, the example throws `EOFException`. If the stream demands an unsupplied dictionary, the example throws a clear error. If there is no output, no request for new input, and no input consumed, the example treats it as a stalled state rather than looping forever.

`ByteArrayOutputStream` here merely collects output for comparison. For large data, transfer each `part` to a destination stream/channel chunk-by-chunk with size bounds.

## 5. When Input Is Insufficient

`Inflater.needsInput()` indicates that the input already supplied to the inflater is exhausted; next steps depend on the **actual data source**:

- Source has more bytes: read more and call `setInput(...)`.
- Asynchronous source currently has no data: wait for a readable event rather than calling `inflate()` in a tight loop.
- Source hit EOF and `finished()==false`: when decoding a stream expected to be complete zlib, report truncated/incomplete compressed data.
- Stream requires a dictionary (`needsDictionary()==true`): supply the dictionary matching the compressor; simply reading more input will not satisfy this condition.

Distinguish return values from I/O sources: `-1` on `InputStream.read` signals end of stream; on a non-blocking `SocketChannel`, `read(ByteBuffer)` can return `0` because **no bytes were available right now**, not EOF. Follow the specific API contract and I/O model of your program.

When using a reusable input `ByteBuffer`, handle unconsumed bytes properly and do not overwrite them before the decompressor finishes. For example, use `ByteBuffer.wrap(compressed, nextInputOffset, length)` per fragment without repurposing that region elsewhere.

## 6. When Output Space Is Insufficient

If `inflate(output)` produces `n > 0` bytes and fills the buffer, **that is a normal, valid result**. The compressed stream may not be finished yet. Consume those newly emitted bytes, reset the output region, and continue calling `inflate()`.

Illustrative logic snippet (input feeding and dictionary handling omitted, so **not a standalone program**):

```java
output.clear();
int n = inflater.inflate(output);
if (n > 0) {
    output.flip();
    while (output.hasRemaining()) {
        consumeOneByte(output.get()); // Application-defined helper method.
    }
}
```

`consumeOneByte` is not part of the JDK; in the runnable program above, consumption is done via `output.get(part)` and `sink.writeBytes(part)`.

If the destination is a channel that can perform partial writes, **do not call `clear()` while output still has `hasRemaining()`**. Keep writing or preserve the remainder with `compact()` per your pipeline design. A buffer with `capacity == 0` or `remaining() == 0` cannot accept new output, so calling `deflate`/`inflate` repeatedly cannot make progress.

## 7. Streaming Compression: Waiting for Input and Calling `finish()` at the Right Time

When compressing from a source read incrementally:

1. If `deflater.needsInput()` and the source has more data, supply the next chunk via `setInput(...)`.
2. After each `deflate(...)`, forward the `n` produced bytes to the destination and continue.
3. If the source temporarily has no data, wait for the source; **do not busy-loop**.
4. When the source hits **true EOF** and all input has been supplied, call `deflater.finish()` once.
5. Keep draining output after `finish()` until `deflater.finished()`.

Never call `finish()` right after the first chunk if the application may still supply subsequent chunks. `needsInput()==true` does not mean "end of all input". For continuous streams, flush mode (`NO_FLUSH`, `SYNC_FLUSH`, `FULL_FLUSH`) also affects when compressed bytes are emitted; use default `NO_FLUSH` unless timely intermediate flushing is explicitly required.

The `byte[]` overloads follow the exact same control logic: `int n = deflater.deflate(buffer)` or `int n = inflater.inflate(buffer)`; process only `buffer[0..n)`, and loop until finished or more source data is needed. You cannot infer completion from `n < buffer.length`.

## 8. Detecting and Handling No-Progress States

The following snippet is **intentionally buggy**:

```java
while (!inflater.finished()) {
    inflater.inflate(output);
}
```

If input runs out, output has no space left, or a dictionary is missing, the loop can run forever without advancing. A safe loop must check:

1. **Output:** were new bytes produced (`n > 0`)? If so, process them.
2. **Completion:** is `finished()` true?
3. **Dictionary:** is `needsDictionary()` true? Can the right dictionary be supplied?
4. **Input:** is `needsInput()` true? Does the source have more bytes or has it hit EOF?
5. **Progress:** if `n == 0` and the checks above do not resolve it, was any input actually consumed or did state advance? Track `getBytesRead()` and `getBytesWritten()` (of type `long`). Never loop indefinitely when everything stands still.

In an asynchronous application, "wait for input" usually means yielding to an event loop or awaiting readiness; avoid calling `Thread.sleep` repeatedly as a workaround for loop architecture. Report errors clearly when a stream is truncated/corrupt or requires unavailable data.

## 9. Notes on Formats, Trailing Bytes, and Safety

- `Deflater()`/`Inflater()` default to **zlib** format, not GZIP. For GZIP use `GZIPInputStream`/`GZIPOutputStream`; raw DEFLATE requires matching `nowrap` settings on both sides.
- `Inflater.inflate(...)` can throw the checked `DataFormatException` on malformed compressed data; handle or declare it.
- A compressed stream may require a dictionary; handle `needsDictionary()` rather than assuming supplying input alone suffices.
- After `Inflater.finished()`, `getRemaining()` reports how many supplied compressed bytes remain unused; this matters when input contains multiple packets or data trailing the stream.
- Small compressed payloads can expand into huge outputs. For untrusted sources, enforce **limits on total decompressed bytes**, buffer sizes, and processing time; avoid unbounded accumulation in RAM.
- `Deflater` and `Inflater` hold native resources; call `end()` in `finally` to release them. This is compatible with Java 11 and remains good practice.
- Do not modify the input buffer or the compressor/decompressor concurrently from another thread while an operation is using it; synchronize if shared.

## 10. Self-Check

**Question 1:** `inflate()` returns `0`. Is decompression finished?

**Answer:** Not necessarily. Check `finished()`, `needsInput()`, `needsDictionary()`, and progress; `0` only means no output bytes were produced on this pass.

**Question 2:** A 128-byte output buffer is full, yet `inflater.finished()==false`. What should you do?

**Answer:** Consume the 128 produced bytes, reset the buffer, and keep calling. Never discard output or conclude the stream ended.

**Question 3:** `deflater.needsInput()` is true and the socket source has not hit EOF. Should you call `finish()`?

**Answer:** No. Wait for or supply more input. Only call `finish()` when you know no further source data will arrive for this stream.

**Question 4:** The compressed source hit EOF and `inflater.needsInput()==true`, yet `finished()==false`. What should you do?

**Answer:** For a zlib stream expected to be complete, report missing input/truncation; do not call `inflate()` in an infinite loop.

**Question 5:** Why must you call `flip()` after `inflate(ByteBuffer)`?

**Answer:** Because `inflate` writes into the buffer and advances `position`; `flip()` switches the buffer to read mode spanning the newly written bytes.

**Takeaway:** Each `deflate()`/`inflate()` call processes only **part** of the available data. Keep looping while output is produced, supply more input when `needsInput()`, provide a dictionary when required, track forward progress to avoid busy loops, and treat a stream as complete only when `finished()` or terminated with a clear error.

**API documentation:** [Oracle Java SE 11 — Deflater](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Deflater.html), [Inflater](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Inflater.html); [Oracle Java SE 25 — Inflater](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/Inflater.html).
