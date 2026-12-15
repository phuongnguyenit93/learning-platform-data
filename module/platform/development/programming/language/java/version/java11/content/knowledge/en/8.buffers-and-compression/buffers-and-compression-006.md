# Inflater with ByteBuffer and Position Updates (Java 11+)

## 1. Core Concept: Decompression Advances Both Read and Write Positions

`java.util.zip.Inflater` is a stateful **DEFLATE** decompressor. With the default constructor `new Inflater()`, input is expected to be a **zlib**-formatted compressed stream (including header and checksum). Starting in **Java 11**, you can supply compressed input directly via a `ByteBuffer` and write decompressed output into a `ByteBuffer`:

```java
Inflater inflater = new Inflater();

inflater.setInput(compressedBuffer);       // Input: ByteBuffer
int produced = inflater.inflate(outputBuffer); // Output: ByteBuffer
```

A key detail of these two overloads is that **`Inflater` updates the `position()` of each buffer as it actually consumes or produces data**. You must understand independently:

1. `compressedBuffer.position()` increases as `Inflater` consumes **compressed bytes**, up to `compressedBuffer.limit()`.
2. `outputBuffer.position()` increases as `Inflater` emits **decompressed bytes**, advancing by the return value of `inflate(outputBuffer)` on success.
3. There is no rule that one compressed byte produces one output byte. **The two position increments generally differ**.
4. `inflate` is stateful: if the output buffer fills up, you may need to call it again with additional output space; if the input runs out, you may need to supply the next compressed chunk.
5. **Receiving all expected text bytes does not guarantee the compressed stream is complete**: check `inflater.finished()` to confirm the decompressor has reached a valid end of the compressed stream.

These API rules were introduced in Java 11 and remain supported in current Java releases. This lesson focuses on `ByteBuffer` management, `Inflater` state, and common mistakes when processing compressed data.

## 2. Review position, limit, and capacity Before Using Inflater

For a `ByteBuffer`:

- `capacity()`: size of the backing storage, constant over the buffer's lifetime.
- `position()`: index of the next read or write depending on usage context.
- `limit()`: boundary **not to be exceeded** during reads/writes.
- `remaining()`: number of elements from `position` to `limit`, equal to `limit - position`.
- `hasRemaining()`: indicates whether any elements remain in `[position, limit)`.

Example:

```java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.position(3);
buffer.limit(10);

System.out.println(buffer.remaining()); // 7
```

Here only indices `3..9` are treated as accessible data for reading or writing; `capacity = 16` does not make `Inflater` automatically read up to the 16th byte.

Two essential state operations:

```java
buffer.clear(); // position = 0, limit = capacity; prepare to overwrite with new data
buffer.flip();  // limit = previous position, position = 0; prepare to read written data
```

`clear()` **does not erase or zero out physical bytes**; it only resets the position/limit cursors. `flip()` neither transforms nor copies bytes.

When using `Inflater`, input is normally in **read mode**: the buffer has been `flip()`ped after being filled, with `position` pointing to the first compressed byte and `limit` just past the last compressed byte. The output buffer is normally in **write mode**, with the region from `position` to `limit` available to receive decompressed bytes.

### Step-by-step visualization

```text
INPUT (compressed bytes)
            position          limit
               |                |
[header...][ remaining compressed ][inaccessible]
         -- Inflater.consume -->
            position advances

OUTPUT (decompressed bytes)
           position                   limit
              |                         |
[written bytes][   available write region   ]
           -- Inflater.produce -->
              position advances
```

Consuming a completed output pass typically follows this sequence:

```java
output.flip();  // switch decompressed bytes into a readable window
// Consume output.get(...) or forward elsewhere
output.clear(); // only after all needed data has been consumed
```

Calling `clear()` before extracting the decompressed bytes allows the next pass to overwrite unprocessed data.

## 3. Exact Contract of the ByteBuffer API

| API | Effect on buffer | Meaning |
| --- | --- | --- |
| `setInput(ByteBuffer input)` | **Does not** advance position immediately on call; subsequent `inflate(...)` calls advance `input.position` by consumed compressed bytes | Supplies `[position,limit)` as compressed input |
| `inflate(ByteBuffer output)` | Writes starting at `output.position`, advancing output position by actual decompressed bytes produced | Returns `int produced`; may return 0 if nothing can be emitted yet |
| `inflate(byte[] output)` | No output `ByteBuffer` to update; still advances input position if `setInput(ByteBuffer)` was used | Changes destination buffer type without changing input tracking |
| `getRemaining()` | Does not modify buffer | Number of **unconsumed** input bytes in the supplied region |
| `needsInput()` | Does not modify buffer | `true` when `Inflater` has no supplied input left to process |
| `needsDictionary()` | Does not modify buffer | `true` when the compressed stream requires a preset dictionary |
| `finished()` | Does not modify buffer | `true` when the valid end of the compressed stream has been reached |
| `getBytesRead()` | Does not modify buffer | Total compressed bytes consumed since creation/reset |
| `getBytesWritten()` | Does not modify buffer | Total decompressed bytes produced since creation/reset |
| `end()` | Releases decompressor resources | Must be called when `Inflater` is no longer needed |

**Note:** `inflate(ByteBuffer)` throws `DataFormatException` if the compressed data is invalid and `ReadOnlyBufferException` if the **output** buffer is read-only. The **input** buffer may be read-only because `Inflater` only reads from it. Both heap buffers (`ByteBuffer.allocate`) and direct buffers (`ByteBuffer.allocateDirect`) are supported.

An easily missed detail in the API contract: if `DataFormatException` is thrown, **input/output positions may already have been updated** for bytes consumed/produced **before** the exception occurred; byte counters update as well. Do not assume an inflate call is atomic or can be rolled back by restoring old positions.

### Measuring progress in a single inflate call

```java
int beforeIn = input.position();
int beforeOut = output.position();

int produced = inflater.inflate(output);

int consumedCompressed = input.position() - beforeIn;
int producedUncompressed = output.position() - beforeOut;

System.out.println(producedUncompressed == produced); // true on success
```

In this snippet, `input` is the buffer passed to `setInput(input)`. `consumedCompressed` measures compressed bytes consumed **during this call**, while `produced` measures decompressed bytes just written. Typically `consumedCompressed != produced`. If input was supplied via `setInput(byte[])`, there is no input `ByteBuffer` whose position updates automatically; use `getBytesRead()`/`getRemaining()` instead to track progress.

A return value of `produced == 0` **does not imply EOF, does not imply an error, and is not sufficient to conclude decompression is done**. You must inspect `Inflater`'s state.

## 4. Standard Loop with a Small Output Buffer

On each pass with an output buffer, the program should:

1. Place the output buffer in a writable state, e.g., `output.clear()` once previous data has been drained.
2. Call `int n = inflater.inflate(output)`.
3. On a successful pass, check `n` and `output.position()` (which advanced by `n` from the start of the pass).
4. Call `output.flip()` to read only the newly emitted bytes; read only up to `output.limit()`.
5. Consume/copy/forward those output bytes.
6. If not yet `finished()`, repeat. When `n == 0`, check `needsDictionary()`, `needsInput()`, and lack-of-progress conditions to decide the next step.

**Skeleton example** (placed inside a method throwing `DataFormatException`/`IOException`; assumes complete compressed input was supplied and `ByteArrayOutputStream result` exists):

```java
ByteBuffer output = ByteBuffer.allocate(1024);

while (!inflater.finished()) {
    output.clear();
    int n = inflater.inflate(output);

    output.flip();
    while (output.hasRemaining()) {
        result.write(output.get() & 0xff);
    }

    if (n == 0 && !inflater.finished()) {
        if (inflater.needsDictionary()) {
            throw new IOException("A preset dictionary is required");
        }
        if (inflater.needsInput()) {
            throw new EOFException("Compressed stream is incomplete");
        }
        // If no output, input not exhausted, and no dictionary needed:
        // check actual progress to avoid an infinite loop.
    }
}
```

This is a **conceptual skeleton**, not a substitute for full progress checking. The complete program below checks `input.position()` and guards against looping without reading or writing any data.

### Why is a small output buffer still valid?

A decompressor can emit far more output bytes than the compressed bytes it consumed. If the output buffer only has 5 bytes `remaining()`, each `inflate(output)` call can write at most 5 bytes in that pass; remaining decompressed data will be emitted on subsequent calls. You do not need to size the output buffer to the full decompressed payload upfront, and **you must not assume a single `inflate` call outputs the whole payload**.

If the output buffer has `remaining() == 0`, there is no room to write; calling `inflate` normally makes no progress. You must `flip()` and drain old data before calling again rather than spinning on a full buffer.

## 5. Complete Example: Position Updates, Direct Output, and Trailing Bytes

Scenario: a byte region consists of a **2-byte prefix** not belonging to zlib data, followed by **a zlib stream**, followed by a **2-byte marker** belonging to the outer framing. We will:

- Set `input.position(2)` to start decompression right after the prefix.
- Pass `input` to `Inflater`.
- Decompress in multiple passes into `ByteBuffer.allocateDirect(5)`.
- Track input/output positions and cross-check counters.
- Once `finished()`, preserve the 2 marker bytes untouched by decompression.
- Test a read-only input buffer, a read-only output buffer, and a truncated stream.

Save file **`InflaterByteBufferDemo.java`**:

```java
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.zip.*;

public class InflaterByteBufferDemo {
    static byte[] compress(String value) throws IOException {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (DeflaterOutputStream output =
                new DeflaterOutputStream(bytes)) {
            output.write(value.getBytes(StandardCharsets.UTF_8));
        }
        return bytes.toByteArray();
    }

    public static void main(String[] args) throws Exception {
        String text = "Java 11 / ByteBuffer / Xin ch\u00E0o";
        byte[] expected = text.getBytes(StandardCharsets.UTF_8);
        byte[] compressed = compress(text);

        // [2-byte prefix][zlib stream][2-byte trailer]
        ByteBuffer input =
                ByteBuffer.allocate(2 + compressed.length + 2);
        input.put((byte) 0x11).put((byte) 0x22);
        input.put(compressed).put((byte) 0x33).put((byte) 0x44);
        input.flip();
        input.position(2);

        int start = input.position();
        Inflater inflater = new Inflater();
        ByteBuffer output = ByteBuffer.allocateDirect(5);
        ByteArrayOutputStream result = new ByteArrayOutputStream();
        boolean outputPositionsMatch = true;

        try {
            inflater.setInput(input);

            while (!inflater.finished()) {
                output.clear();
                int beforeInput = input.position();
                int beforeOutput = output.position();

                int produced = inflater.inflate(output);

                outputPositionsMatch &=
                        output.position() - beforeOutput == produced;

                output.flip();
                while (output.hasRemaining()) {
                    result.write(output.get() & 0xff);
                }

                if (produced == 0 && !inflater.finished()) {
                    if (inflater.needsDictionary()) {
                        throw new IOException("Dictionary required");
                    }
                    if (inflater.needsInput()) {
                        throw new EOFException("Truncated zlib stream");
                    }
                    if (input.position() == beforeInput) {
                        throw new IOException("No decompression progress");
                    }
                }
            }

            System.out.println("start=" + start);
            System.out.println("inputPositionOK=" +
                    (input.position() - start == compressed.length));
            System.out.println("outputPositionsOK=" +
                    outputPositionsMatch);
            System.out.println("bytesReadOK=" +
                    (inflater.getBytesRead() == compressed.length));
            System.out.println("bytesWrittenOK=" +
                    (inflater.getBytesWritten() == expected.length));
            System.out.println("inputRemaining=" + input.remaining());
            System.out.println("inflaterRemaining=" +
                    inflater.getRemaining());
            System.out.println("roundTrip=" +
                    Arrays.equals(expected, result.toByteArray()));
            System.out.println("marker1=" + (input.get() & 0xff));
            System.out.println("marker2=" + (input.get() & 0xff));
        } finally {
            inflater.end();
        }

        // Read-only input: valid because Inflater only needs to read.
        Inflater readOnlyIn = new Inflater();
        try {
            ByteBuffer source = ByteBuffer.wrap(compressed)
                    .asReadOnlyBuffer();
            readOnlyIn.setInput(source);
            ByteBuffer dest = ByteBuffer.allocate(expected.length + 8);
            int produced = readOnlyIn.inflate(dest);
            System.out.println("readOnlyInputOK=" +
                    (produced == expected.length && readOnlyIn.finished()));
        } finally {
            readOnlyIn.end();
        }

        // Read-only output: cannot write decompressed output.
        Inflater readOnlyOut = new Inflater();
        try {
            readOnlyOut.setInput(ByteBuffer.wrap(compressed));
            try {
                readOnlyOut.inflate(
                        ByteBuffer.allocate(expected.length + 8)
                                .asReadOnlyBuffer());
            } catch (ReadOnlyBufferException ex) {
                System.out.println("readOnlyOutputRejected=true");
            }
        } finally {
            readOnlyOut.end();
        }

        // Missing last 2 checksum bytes of the zlib stream.
        Inflater truncated = new Inflater();
        try {
            ByteBuffer source = ByteBuffer.wrap(
                    Arrays.copyOf(compressed, compressed.length - 2));
            truncated.setInput(source);

            ByteBuffer dest = ByteBuffer.allocate(expected.length + 8);
            int produced = truncated.inflate(dest);

            System.out.println("truncatedProducedAll=" +
                    (produced == expected.length));
            System.out.println("truncatedFinished=" +
                    truncated.finished());
            System.out.println("truncatedNeedsInput=" +
                    truncated.needsInput());
        } finally {
            truncated.end();
        }
    }
}
```

Run with JDK 11 or newer:

```bash
javac --release 11 InflaterByteBufferDemo.java
java InflaterByteBufferDemo
```

Stdout with the sample data:

```text
start=2
inputPositionOK=true
outputPositionsOK=true
bytesReadOK=true
bytesWrittenOK=true
inputRemaining=2
inflaterRemaining=2
roundTrip=true
marker1=51
marker2=68
readOnlyInputOK=true
readOnlyOutputRejected=true
truncatedProducedAll=true
truncatedFinished=false
truncatedNeedsInput=true
```

### Interpretation of results

- `start=2`: the inflater begins reading compressed data at position 2, skipping the two-byte outer prefix.
- `inputPositionOK=true`: once the zlib stream finishes, `input.position() - start` equals the exact compressed zlib length.
- `outputPositionsOK=true`: on every successful `inflate(output)`, `output.position()` increases by the exact byte count returned.
- `bytesReadOK`/`bytesWrittenOK`: Inflater's internal counters match total compressed bytes and total decompressed bytes. These are **cumulative totals**, unlike measuring position across a single call.
- `inputRemaining=2` and `inflaterRemaining=2`: Inflater stops at the zlib stream end right before the two marker bytes. Both markers remain in `input` and are read afterward as 51 (`0x33`) and 68 (`0x44`). This demonstrates **not reading past into the next outer structure**.
- `roundTrip=true`: after multiple decompression passes into a 5-byte output buffer, the recovered data matches the original.
- Read-only input is accepted; read-only output is rejected with `ReadOnlyBufferException`.
- The case missing the final 2 checksum bytes may **have already emitted all payload bytes**, yet `finished()==false` and `needsInput()==true`. Never treat a payload as valid merely because the expected byte count looks complete; verify valid termination of the compressed stream.

The **compressed** byte size can vary by zlib library version or compression options; the program deliberately prints boolean comparisons rather than asserting a fixed compressed size. Decompressed data and position relationships remain independently verifiable.

## 6. Working with Chunked Input

In applications reading from files, networks, or a `ReadableByteChannel`, compressed data can arrive in multiple segments. Only when `inflater.needsInput()` returns `true` should the program supply another chunk via `setInput(...)`. With `ByteBuffer`, ensure `position` and `limit` frame the exact number of bytes actually received.

The code below simulates compressed data **already in an array** being fed in chunks of at most 3 bytes to model a source yielding small fragments. This is a **helper method inside a class**, using the same imports `java.io.*`, `java.nio.ByteBuffer`, and `java.util.zip.*`.

```java
static byte[] inflateFragments(byte[] compressed, int maxOutputBytes)
        throws IOException, DataFormatException {
    Inflater inflater = new Inflater();
    ByteArrayOutputStream result = new ByteArrayOutputStream();
    ByteBuffer output = ByteBuffer.allocate(16);
    ByteBuffer activeInput = null;
    int nextOffset = 0;

    try {
        while (!inflater.finished()) {
            if (inflater.needsInput()) {
                if (nextOffset == compressed.length) {
                    throw new EOFException("Incomplete compressed stream");
                }

                int chunkLength = Math.min(
                        3, compressed.length - nextOffset);
                activeInput = ByteBuffer.wrap(
                        compressed, nextOffset, chunkLength);
                nextOffset += chunkLength;
                inflater.setInput(activeInput);
            }

            int beforeInput = activeInput.position();

            output.clear();
            int produced = inflater.inflate(output);

            if (produced > maxOutputBytes - result.size()) {
                throw new IOException("Decompressed output too large");
            }

            output.flip();
            while (output.hasRemaining()) {
                result.write(output.get() & 0xff);
            }

            if (produced == 0 && !inflater.finished()) {
                if (inflater.needsDictionary()) {
                    throw new IOException("Dictionary required");
                }
                if (!inflater.needsInput()
                        && activeInput.position() == beforeInput) {
                    throw new IOException("Inflate made no progress");
                }
            }
        }
        return result.toByteArray();
    } finally {
        inflater.end();
    }
}
```

An illustrative call (once `byte[] compressed` in zlib format is available):

```java
byte[] plain = inflateFragments(compressed, 1_000_000);
```

Meaning:

1. `ByteBuffer.wrap(compressed, nextOffset, chunkLength)` creates a buffer view for the fragment. Note that this overload sets **`position = nextOffset` and `limit = nextOffset + chunkLength`**, not position 0.
2. After `setInput(activeInput)`, each inflate call advances `activeInput.position()` by the compressed bytes consumed.
3. Supply the next fragment only when `needsInput()` is true; never discard the unread remainder of the current fragment.
4. The 16-byte output buffer is `clear()`ed, filled via `inflate`, `flip()`ped, and completely drained before reuse.
5. Check `maxOutputBytes` **before** appending bytes to the result. In real systems, pick an appropriate limit to prevent small compressed payloads from expanding enormously.
6. If all source bytes are exhausted before `finished()`, the method throws `EOFException` instead of returning success for a payload that may be missing its trailer or checksum.

This simulates chunking over a preloaded array. With a non-blocking `SocketChannel`, `read()` can also return 0; manage read readiness events and avoid CPU-spinning loops when no new bytes are available. With a blocking `InputStream`, manage timeouts and EOF per the outer protocol.

### When to use clear, flip, and compact for input?

Suppose the program fills a buffer via `channel.read(input)`:

```java
ByteBuffer input = ByteBuffer.allocate(4096);

// During the channel write phase:
input.clear();
int n = channel.read(input);

// Only after n > 0 and the buffer holds valid bytes:
input.flip();
inflater.setInput(input);
```

Afterward, **`Inflater` advances `input.position()` automatically** whenever it consumes compressed data. While `input.hasRemaining()` is true, do not `clear()` the buffer and overwrite unconsumed bytes. If you want to shift unprocessed bytes to the front to read more data behind them, `compact()` preserves the region from position to limit; however, only manipulate the buffer **between inflate passes** and manage `setInput(...)` cleanly.

When reading multiple frames from the same channel, leftover bytes after `finished()` may belong to the next frame. Preserve those trailing bytes or hand them back to the protocol parser; **do not wipe them out with `clear()`**.

## 7. Reading position with slice, duplicate, and wrap

### `slice()` yields an independent position/limit view

```java
ByteBuffer source = ByteBuffer.wrap(new byte[]{10, 20, 30, 40, 50});
source.position(1);
source.limit(4);

ByteBuffer slice = source.slice();

System.out.println(slice.position());  // 0
System.out.println(slice.limit());     // 3
System.out.println(source.position()); // 1
```

`slice` creates a view sharing data but with its own `position/limit`, so after calling `inflater.setInput(slice)`, Inflater updates **`slice.position()`**, not `source.position()`. This is helpful when an outer parser wants to keep the original buffer's cursor unchanged, though you must advance the outer parser yourself based on bytes consumed from the view.

`duplicate()` also shares data with independent `position/limit` cursors. Avoid calling `duplicate()` and assuming Inflater moved the original buffer's position.

### `ByteBuffer.wrap(byte[], offset, length)` does not reset position to 0

```java
byte[] bytes = {10, 20, 30, 40, 50};

ByteBuffer view = ByteBuffer.wrap(bytes, 2, 2);
System.out.println(view.position());  // 2
System.out.println(view.limit());     // 4
System.out.println(view.remaining()); // 2
```

If you want positions starting at 0, call `view.slice()`; otherwise remember that position is relative to the backing array. Whether heap or direct, the `position/limit` of the exact `ByteBuffer` instance **passed into `setInput`** are the cursors Inflater updates.

## 8. Reading State Properly: finished, needsInput, needsDictionary, and Returning 0

`int produced = inflater.inflate(output)` can return `0` in several distinct situations:

| State after inflate pass | Meaning | Next step |
| --- | --- | --- |
| `finished() == true` | Reached valid end of compressed stream | Finalize payload, handle trailing bytes per protocol |
| `needsInput() == true`, not finished | Supplied input chunk exhausted, stream may continue | Supply next chunk; if source is truly EOF, report truncated stream |
| `needsDictionary() == true` | zlib stream requires a preset dictionary | Identify the right dictionary per protocol and supply via `setDictionary` |
| Output has `remaining() == 0` | No space left to emit bytes | Drain existing output, `clear()` or supply fresh buffer |
| None of the above and no progress | Risk of infinite loop or broken assumption | Check position/counter deltas and error if truly stalled |

`needsInput()` is not synonymous with `finished()`. A zlib stream truncated at its checksum can emit every decompressed byte while `finished()==false`; treating `needsInput()` as success silently accepts invalid data.

### Preset dictionaries and dictionary buffer position

Some zlib streams are created with a *preset dictionary*. When `inflate(...)` returns 0 and `needsDictionary()` is true, `getAdler()` returns the Adler-32 checksum of the required dictionary (helping identify it within an agreed configuration set), and you supply the matching dictionary:

```java
if (inflater.needsDictionary()) {
    ByteBuffer dictionary = ByteBuffer.wrap(knownDictionaryBytes);
    inflater.setDictionary(dictionary);

    System.out.println(dictionary.position() == dictionary.limit());
    // true: setDictionary(ByteBuffer) consumes the entire dictionary region
}
```

`setDictionary(ByteBuffer)` has also been supported since Java 11, but unlike `setInput(ByteBuffer)`, it **consumes the entire dictionary immediately upon invocation**, so afterward `dictionary.position() == dictionary.limit()`. Only use a dictionary provided/defined by the protocol; never guess a dictionary from received data or ignore `needsDictionary`.

If the decompressor does not use a preset dictionary, do not call `setDictionary` out of habit.

## 9. Errors, Formats, and Resource Management

### `DataFormatException`: malformed compressed data must not be treated as success

```java
try {
    int count = inflater.inflate(output);
    // Process count bytes only on success and per protocol policy.
} catch (DataFormatException ex) {
    // Invalid compressed stream or format mismatch.
    // Do not treat partial decompressed output as a verified payload.
    throw ex;
}
```

Per the API contract, input/output positions and byte totals may already have advanced when a data format error occurs. When logging, capture the current cursors and parser context; **do not roll back by manually decrementing position** or continue calling `inflate` as if the stream were still valid. The decompressor is stateful and its compressed state may now be inconsistent. Fail the operation and discard the frame or apply a protocol-defined recovery strategy.

### Choosing the right container: zlib, raw DEFLATE, or GZIP

| Input format | Typical handling |
| --- | --- |
| A **zlib** stream with header/checksum | `new Inflater()`; typically matches default `new Deflater()`/`DeflaterOutputStream` |
| **Raw DEFLATE** without zlib wrapper | `new Inflater(true)` when specified by format; note native zlib behavior with `nowrap` |
| A full **GZIP** file or member | `GZIPInputStream` or an appropriate GZIP parser |
| A **ZIP** file with entries, metadata, headers | `ZipInputStream`/`ZipFile` or an appropriate ZIP parser |

**`new Inflater(true)` does not automatically understand full GZIP/ZIP containers.** It decompresses raw DEFLATE; container headers, trailers, and metadata must be handled separately. Feeding raw `.gz` bytes straight into `new Inflater()` typically throws `DataFormatException` due to the wrapper mismatch.

### `end()` and reusing with `reset()`

`Inflater` holds decompressor resources and requires `end()` when finished:

```java
Inflater inflater = new Inflater();
try {
    // setInput(...), inflate(...), check finished()...
} finally {
    inflater.end();
}
```

To reuse the object for **another independent compressed stream**, call `reset()` to reinitialize state before supplying new data. Never call `reset()` mid-way through an unfinished stream: doing so discards state needed to continue decompressing. Once `end()` is called, do not use that instance again.

Do not share a single `Inflater` instance across multiple threads operating concurrently. Beyond internal state issues, the `setInput(ByteBuffer)` documentation specifies that modifying the buffer's contents, position, or limit **concurrently with `inflate`** yields undefined behavior, risking wrong output or crashes.

## 10. Memory Safety and Correctness on Untrusted Data

DEFLATE data can expand to many times its compressed size. Even when calling `inflate(ByteBuffer)` in small increments, blindly appending to an unbounded `ByteArrayOutputStream` can still exhaust memory.

To process safely:

1. Enforce a limit on **total decompressed bytes** before storing or writing more output. If a header declares an uncompressed size, validate it and still enforce the actual byte count during decompression.
2. Cap total compressed input bytes, expansion ratio, processing time, and frame count based on the data source; never trust peer-declared sizes blindly.
3. Distinguish a **complete compressed stream** (`finished()`) from **provisional output bytes** (`inflate` emitting `n` bytes). Incomplete or checksum-unverified output should not be treated as a validated payload.
4. Never use `output.capacity()` as actual bytes written; use `inflate`'s return value and `output.position()`.
5. Preserve unconsumed input bytes for subsequent protocol framing; check `getRemaining()` and `input.remaining()` before freeing or reusing buffers.
6. Only mutate `ByteBuffer` between inflate calls under explicit ownership rules; never mutate concurrently.
7. Ensure proper lifecycle per compressed stream: `finished`/error, `reset` when starting a new stream, and `end` when releasing resources.

**Example output cap** while writing:

```java
int allowed = 1_000_000; // Illustrative cap, must match business rules
int alreadyWritten = result.size();
int justProduced = produced;

if (justProduced > allowed - alreadyWritten) {
    throw new IOException("Decompressed payload exceeds limit");
}
```

Safety does not end with direct buffers; direct buffers may reduce certain heap/native copies in specific setups, yet they do not cap data volume, verify CRC/Adler checksums, or defend against maliciously crafted compressed payloads.

## 11. Common Position-Related Bugs

| Symptom | Cause | Fix |
| --- | --- | --- |
| `inflate(output)` writes at wrong offset | Output `position` was not positioned properly before writing | Check `position/limit`, use `clear`/`compact` per data policy |
| Reading output sees 0 bytes | Forgot `flip()` before reading, or called `clear()` discarding bounds | `inflate -> flip -> read -> clear` |
| Compressed bytes exist yet `needsInput()` is true | Supplied chunk was consumed; remaining bytes are still in the source | Supply next chunk with `setInput`; do not expect buffer to refill itself |
| Infinite loop when `inflate` returns 0 | Ignored `finished`/`needsInput`/`needsDictionary` or output full | Check state and progress; empty output or supply input properly |
| Overread into next frame | Failed to inspect `input.remaining()` after `finished` | Hand leftover bytes back to outer protocol parser |
| Channel input does not decompress | Buffer still in write mode with `position` after data and `limit=capacity` | Call `flip()` before `setInput` |
| Lost unread bytes after `clear()` on input | Reused storage while unconsumed data remained | Refill only appropriately; preserve remainder with `compact`/slice/clear ownership |
| Used `slice()` yet original buffer's position didn't move | Slice maintains its own position | Track `slice.position()` and update outer parser if needed |
| Fed wrong compressed bytes to `Inflater` | Confused zlib/raw DEFLATE/GZIP/ZIP | Choose matching wrapper/API for the format |
| Output has expected byte count yet `finished=false` | Compressed stream lacks trailer/checksum or needs more input | Do not accept payload; keep reading or report truncated stream |
| `ReadOnlyBufferException` | Output `ByteBuffer` is not writable | Provide a writable buffer; read-only input is still fine |
| `DataFormatException` yet positions changed | State updated before invalid data was hit | Abort/recover frame per protocol; do not assume transactional rollback |
| High memory usage despite small buffers | Output accumulated unboundedly | Enforce output caps, streaming sinks, and resource limits |

## 12. Self-Check (with Answers)

**Question 1.** `input.position()` starts at 7 and becomes 12 after `inflater.inflate(output)`, while the call returns `produced=30`. Is anything wrong?

**Answer:** No. Inflater consumed 5 **compressed** bytes and produced 30 **decompressed** bytes. The two numbers measure different domains.

**Question 2.** `inflate(ByteBuffer)` succeeds and returns `17`. If `output.position()` was initially 3, what is it after the valid call?

**Answer:** **20**, provided enough space remained for 17 bytes; the API advances output position by the exact bytes written.

**Question 3.** Can you call `output.clear()` immediately after `inflate(output)` returns 5 to prepare the next pass?

**Answer:** Only if those 5 newly emitted bytes **have already been consumed or copied elsewhere**. Otherwise `clear` resets the cursors and the next inflate pass may overwrite old data.

**Question 4.** If `inflater.needsInput() == true`, is the compressed stream guaranteed finished?

**Answer:** **No.** You must check `finished()`. If the source is truly at EOF without `finished()`, the compressed stream is truncated/incomplete.

**Question 5.** For `ByteBuffer.wrap(data, 5, 3)`, what are the initial `position` and `limit`?

**Answer:** `position=5`, `limit=8`, `remaining=3`. To get a view starting at position 0, call `slice()` on that window.

**Question 6.** Once Inflater finishes and `getRemaining() == 2`, are those two remaining bytes lost?

**Answer:** No. They are unconsumed bytes in the current input buffer; with `setInput(ByteBuffer)`, position reflects consumed bytes, so the caller can read the remainder to handle trailers or subsequent protocol frames.

**Question 7.** The input buffer is `asReadOnlyBuffer()`; the output is `ByteBuffer.allocateDirect(1024)`. Is this valid?

**Answer:** Yes. Inflater only reads from input so read-only input is valid; direct output is writable. If the output were read-only, `inflate(ByteBuffer)` would throw `ReadOnlyBufferException`.

**Question 8.** `inflate(output)` throws `DataFormatException`. Are `input.position()` and `output.position()` guaranteed unchanged?

**Answer:** No. Per the Javadoc, positions may have advanced for bytes consumed/produced before the error occurred. Do not assume rollback.

**Question 9.** A zlib stream is missing its last two checksum bytes, yet it has already decompressed the expected number of content bytes. Can it be treated as a success?

**Answer:** No. You must confirm `finished()`; missing a valid trailer can leave `finished=false` even when all payload bytes were emitted.

**Question 10.** Does `new Inflater(true)` automatically decode any `.gz` file?

**Answer:** No. `nowrap=true` targets raw DEFLATE; GZIP includes extra headers/trailers and metadata. Use `GZIPInputStream` or an appropriate parser for full GZIP.

## Authoritative References Still Applicable

- [Oracle Java SE 11 — Inflater](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/Inflater.html): `setInput(ByteBuffer)`, `inflate(ByteBuffer)`, position updates, `needsInput`, `finished`, `needsDictionary`, `getRemaining`, `end`.
- [Oracle Java SE 25 — Inflater](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/zip/Inflater.html): confirms `ByteBuffer` overloads and position rules remain supported.
- [Oracle Java SE 11 — ByteBuffer](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/ByteBuffer.html): `position`, `limit`, `remaining`, `flip`, `clear`, `compact`, `slice`, and `duplicate`.
- [Oracle Java SE 11 — DeflaterOutputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/DeflaterOutputStream.html): generating compressed zlib/DEFLATE streams in examples.
- [Oracle Java SE 11 — DataFormatException](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/DataFormatException.html): reporting compressed data format errors.
- [Oracle Java SE 11 — GZIPInputStream](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/zip/GZIPInputStream.html): reading GZIP with proper wrapper/header/trailer handling.

**Takeaway:** When passing `ByteBuffer`s to `Inflater`, **input position tracks consumed compressed bytes; output position tracks written decompressed bytes**. Follow the `flip/clear` cycle, supply more input only when needed, preserve trailing bytes, and confirm `finished()` before trusting that a compressed stream is valid.
