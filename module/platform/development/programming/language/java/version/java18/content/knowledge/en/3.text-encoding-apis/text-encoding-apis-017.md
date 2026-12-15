# Incremental Decoding When UTF-8 Characters Are Split Across Buffers

## 1. Goal and Context

When reading UTF-8 data from a socket, large file, HTTP body, or byte stream, read boundaries do not necessarily align with character boundaries. A Unicode character can be encoded using 1 to 4 UTF-8 bytes. Consequently, a single read may end in the middle of a character's byte sequence.

For example, the **€** character is encoded in three bytes:

~~~text
E2 82 AC
~~~

If the first read only receives `E2 82` and the next read receives `AC`, the first two bytes are not yet enough to form a character. The decoder must retain them, wait for the next byte, and only then decode completely.

Java provides `CharsetDecoder` and `ByteBuffer` for this scenario. The key is using the same decoder throughout the stream, calling `decode(input, output, endOfInput)` with `endOfInput=false` while more data remains, and preserving unconsumed bytes when the decoder returns `UNDERFLOW`.

After this lesson, you will be able to:

- Explain why a UTF-8 character can be split across two reads.
- Distinguish independent chunk decoding from incremental decoding with `CharsetDecoder`.
- Use `flip()`, `compact()`, and `clear()` properly on `ByteBuffer`/`CharBuffer` state.
- Handle `UNDERFLOW`, `OVERFLOW`, and encoding errors.
- Signal EOF at the right time, call `flush()`, and detect truncated UTF-8 sequences.
- Build an incremental UTF-8 reader capable of processing data arriving in chunks.

This lesson focuses on modern NIO APIs such as `StandardCharsets`, `CharsetDecoder`, and `ByteBuffer`. For UTF-8, explicitly specify `StandardCharsets.UTF_8` so decoding rules do not depend on the environment's default charset.

## 2. Why Are Buffer Boundaries Not Character Boundaries?

UTF-8 encodes a Unicode code point with a variable number of bytes:

| Code Point Range | UTF-8 Byte Count | Example |
| --- | ---: | --- |
| U+0000 to U+007F | 1 | `A` → `41` |
| U+0080 to U+07FF | 2 | `é` → `C3 A9` |
| U+0800 to U+FFFF (excluding surrogates) | 3 | `€` → `E2 82 AC` |
| U+10000 to U+10FFFF | 4 | `😀` → `F0 9F 98 80` |

A byte stream does not know in advance where a character ends. For instance, data may arrive as follows:

**Logical data:** `A€B`

| Read | Bytes Received | Meaning at the Boundary |
| --- | --- | --- |
| 1 | `41 E2 82` | `41` is `A`; `E2 82` is only the start of `€`. |
| 2 | `AC 42` | `AC` completes `€`; `42` is `B`. |

Combined output: **`A€B`**.

If each read is decoded as an independent byte array, the first read's decoder sees an incomplete UTF-8 sequence at the end of the array. It cannot know that byte `AC` will arrive next. When creating a new `String` from each array, the incomplete bytes are typically replaced with the replacement character `�`; the next read starts with a continuation byte and can also trigger an error.

This is a common pitfall in streaming data processing: **a byte chunk is not necessarily a complete UTF-8 sequence**.

### Example of the Wrong Approach

~~~java
String first = new String(firstChunk, StandardCharsets.UTF_8);
String second = new String(secondChunk, StandardCharsets.UTF_8);
String text = first + second;
~~~

Each `String` constructor call decodes its chunk as independent data. If `firstChunk` ends mid-way through a multi-byte character, information about the incomplete bytes is not carried over to the second decode.

Do not use this approach to decode consecutive chunks of the same UTF-8 stream.

## 3. Stateful CharsetDecoder and the Input/Output Contract

Create a UTF-8 decoder with:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder();
~~~

`CharsetDecoder` is a stateful decoder. The standard workflow has these stages:

1. **Reset:** decoder is ready to accept new data.
2. **Decode:** call `decode(input, output, false)` for consecutive data chunks.
3. **End of input:** once the source ends, call `decode(input, output, true)`.
4. **Flush:** call `flush(output)` to complete the conversion process.
5. **Flushed:** decoder is finished; to reuse it, call `reset()` before starting a new stream.

The incremental method has the form:

~~~java
CoderResult result = decoder.decode(input, output, endOfInput);
~~~

Where:

- `input` is a `ByteBuffer` containing UTF-8 bytes.
- `output` is a `CharBuffer` receiving decoded UTF-16 code units.
- `endOfInput` is `false` if more data will arrive; `true` when no more bytes remain.
- The return value is a `CoderResult` indicating whether decoding ran out of current input, ran out of output space, or hit an error.

### The Decoder Does Not Hold Incomplete Bytes in an Internal Buffer Automatically

This is the most important point of the lesson. When `decode(..., false)` returns `UNDERFLOW` because an incomplete byte sequence sits at the end of input, the decoder **does not consume those bytes**. They remain in the `ByteBuffer` from its current position to `limit`.

The application must preserve that remainder, append new bytes after it, and call decode again. The common way is `input.compact()`.

For UTF-8, a character requires at most four bytes. Thus, at a valid chunk boundary, at most three leading bytes of a character can remain waiting for the next byte.

## 4. Understanding UNDERFLOW, OVERFLOW, and Errors

`CoderResult` has three states to handle:

| Result | Meaning | Action |
| --- | --- | --- |
| `UNDERFLOW` | Decoder processed all input it currently can; an incomplete byte sequence may remain at the end when `endOfInput=false`. | Keep remaining bytes and wait for the next data. |
| `OVERFLOW` | Output buffer no longer has enough space to write more characters. | Read/process output, empty the buffer, and keep calling decode with remaining input. |
| Error | Data is invalid or unmappable under the charset. | Choose an error policy and handle it, e.g., `throwException()`. |

### UNDERFLOW Does Not Mean an Error

If a chunk ends after bytes `E2 82` of `€` and `endOfInput=false`, this is normal. The decoder returns `UNDERFLOW` and leaves those two bytes in the input buffer.

When byte `AC` arrives, the application appends it after the two remaining bytes. The decoder now has the complete `E2 82 AC` to produce `€`.

### OVERFLOW Does Not Mean Invalid Input

The output buffer may be smaller than the amount of characters to be emitted. The decoder stops with `OVERFLOW`, leaving unconsumed input so the application can drain the output and continue. Do not discard input or create a new decoder just because overflow occurred.

### Errors Need an Explicit Policy

Behavior can be configured with `CodingErrorAction`:

- `REPORT`: returns an error so the application detects it and decides how to handle it. Suited when data must be exact.
- `REPLACE`: replaces invalid byte sequences with the replacement character.
- `IGNORE`: skips invalid data.

Strict configuration example:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
~~~

For UTF-8, every valid Unicode scalar value has a representation in this charset; the common concern is malformed or truncated byte sequences. Using `REPORT` prevents silently turning corrupted data into different text.

## 5. ByteBuffer Lifecycle: flip, compact, and clear

A `ByteBuffer` has three state properties to track:

- `capacity`: maximum number of bytes the buffer can hold.
- `position`: next read/write index.
- `limit`: boundary that read/write operations must not cross.

In the streaming example, the input buffer alternates between two modes.

~~~mermaid
flowchart TD
    A["Write mode: receive new bytes"] --> B["flip: switch to read mode"]
    B --> C["decode: process complete bytes"]
    C --> D["compact: keep unconsumed bytes"]
    D --> E["Read more bytes into free space"]
    E --> B
~~~

After `flip()`, `limit` equals the previous write position and `position` resets to 0. After `compact()`, remaining bytes are shifted to the start of the buffer, `position` is set right after the remainder, and `limit` returns to `capacity`.

Roles of the operations:

- `flip()`: finishes writing and prepares for reading.
- `compact()`: preserves unconsumed bytes, shifts them to the front of the buffer, and prepares for further writing.
- `clear()`: logically discards existing data and puts the buffer into write mode. Use for output after all characters have been drained; **do not call clear on input while incomplete bytes remain**.

The output `CharBuffer` also commonly uses `flip()` to read generated characters, then `clear()` to receive subsequent output.

## 6. Complete Example: Decoding an InputStream Chunk by Chunk

The following method reads an `InputStream` using fixed-size byte arrays. Each `read()` may end at any position, including mid-way through a UTF-8 character.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public final class Utf8StreamDecoder {
    private static final int CHUNK_SIZE = 4096;

    private Utf8StreamDecoder() {
    }

    public static String decode(InputStream source) throws IOException {
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        byte[] chunk = new byte[CHUNK_SIZE];

        // UTF-8 can leave up to 3 incomplete bytes between two reads.
        ByteBuffer input = ByteBuffer.allocate(CHUNK_SIZE + 4);
        CharBuffer output = CharBuffer.allocate(CHUNK_SIZE);
        StringBuilder decoded = new StringBuilder();

        int count;
        while ((count = source.read(chunk)) != -1) {
            input.put(chunk, 0, count);
            input.flip();

            decodeAvailable(decoder, input, output, decoded, false);

            // Keep bytes unconsumed by the decoder to join with the next read.
            input.compact();
        }

        // EOF: notify the decoder that no more bytes will arrive.
        input.flip();
        decodeAvailable(decoder, input, output, decoded, true);

        // Only flush after decode with endOfInput=true has completed.
        while (true) {
            CoderResult result = decoder.flush(output);
            output.flip();
            decoded.append(output);
            output.clear();

            if (result.isOverflow()) {
                continue;
            }
            if (result.isError()) {
                result.throwException();
            }
            break; // UNDERFLOW: flush complete.
        }

        return decoded.toString();
    }

    private static void decodeAvailable(
            CharsetDecoder decoder,
            ByteBuffer input,
            CharBuffer output,
            StringBuilder decoded,
            boolean endOfInput) throws IOException {

        while (true) {
            CoderResult result = decoder.decode(input, output, endOfInput);

            output.flip();
            decoded.append(output);
            output.clear();

            if (result.isOverflow()) {
                continue; // Output drained; continue with remaining input.
            }
            if (result.isError()) {
                result.throwException();
            }
            break; // UNDERFLOW: wait for next chunk or end of input.
        }
    }
}
~~~

Using with a file:

~~~java
Path path = Path.of("message.txt");

try (InputStream input = Files.newInputStream(path)) {
    String text = Utf8StreamDecoder.decode(input);
    System.out.println(text);
}
~~~

Add imports `java.nio.file.Files` and `java.nio.file.Path` for the usage snippet. The `decode` method does not close the stream owned by the caller; `try-with-resources` in the usage example is responsible for closing it.

The sample method returns the entire content as a `String`, so memory grows with text size. For very large streams, replace `StringBuilder` with a `Writer` or consumer processing each output piece right after decoding; the rules for retaining incomplete bytes and the decoder lifecycle remain unchanged.

### Why Is the Buffer Sized CHUNK_SIZE + 4?

Each read fetches at most `CHUNK_SIZE` bytes. After decoding, if UTF-8 ends mid-code-point, up to three leading bytes may remain. The buffer needs enough room for that remainder plus the next chunk. Adding four bytes provides a small margin and ensures `put` does not overflow the buffer.

### Why Loop on OVERFLOW?

`decodeAvailable` always drains generated characters from output before checking the result. If the result is `OVERFLOW`, input may still have unprocessed bytes. The loop continues calling decode with the same input and the cleared output.

If the result is `UNDERFLOW`, the loop stops. When `endOfInput=false`, input may still hold incomplete bytes; the `compact()` call right after preserves them for the next read.

### Why Is flush Needed?

`decode(input, output, true)` signals that this is the final call with source data. After decoding completes, `flush(output)` gives the decoder a chance to emit any output still held in conversion state. This is the final step of the `CharsetDecoder` contract and must be executed before discarding the decoder.

## 7. Illustrating a Character Split Across Two Reads

Suppose the stream contains characters `A€B` with UTF-8 bytes:

~~~text
41 E2 82 AC 42
~~~

The read source returns two chunks:

~~~text
Chunk 1: 41 E2 82
Chunk 2: AC 42
~~~

Progression:

| Step | Input After flip | Decode Result | Remaining Bytes |
| --- | --- | --- | --- |
| Read chunk 1 | `41 E2 82` | Emits `A`, returns `UNDERFLOW` | `E2 82` |
| compact | Shifts `E2 82` to front | Switches to write mode | `E2 82` |
| Read chunk 2 | `E2 82 AC 42` | Emits `€B`, returns `UNDERFLOW` | None |
| EOF | Empty input, `endOfInput=true` | No bytes left to decode | None |
| flush | Final output | Completes decoder | None |

Combined output across calls:

~~~text
A€B
~~~

There is no replacement character `�` because the decoder received all three bytes before the stream had to end.

## 8. EOF and Truncated UTF-8 Sequences

Two situations must be distinguished:

**Chunk temporarily ends mid-character:** the source has not ended, so call `decode(..., false)`. The decoder returns `UNDERFLOW` and leaves the incomplete bytes in input. This is normal.

**Entire stream ends mid-character:** no more bytes will arrive, so call `decode(..., true)`. The incomplete byte sequence is now malformed UTF-8 data. With the `REPORT` policy, the decoder returns an error and `throwException()` throws `MalformedInputException`.

For example, `€` requires three bytes, yet the stream only has:

~~~text
E2 82
~~~

If more data will arrive in the future, keep the two bytes. If EOF has been reached, those two bytes cannot form a valid character.

### Choosing Error Policy by Data Requirement

| Policy | Behavior When EOF Mid-Character | When Appropriate |
| --- | --- | --- |
| `REPORT` | Raises `MalformedInputException`. | Config, protocol, log data needing corruption or truncation detection. |
| `REPLACE` | Emits replacement character for invalid byte sequence. | Display content where absolute preservation is not critical. |
| `IGNORE` | Skips invalid byte sequence. | Only when data loss is explicitly acceptable. |

Do not use `REPLACE` to mask transmission errors if the application needs to guarantee accurate data. If the protocol provides a checksum or length prefix, verify them alongside decoding errors.

## 9. Common Implementation Mistakes

| Wrong Practice | Consequence | Right Practice |
| --- | --- | --- |
| Creating `new String(chunk, UTF_8)` for each read. | Split characters can turn into `�` or lose data. | Use a single `CharsetDecoder` for the entire stream. |
| Calling `decoder.decode(input)` on every chunk. | The convenience overload treats input as a complete sequence, resets, and finishes the decoder. | Use `decode(input, output, false)` while reading. |
| Calling `input.clear()` after UNDERFLOW. | Erases leading bytes of incomplete characters. | Call `input.compact()` to retain remaining bytes. |
| Failing to handle OVERFLOW. | Loses output or drops remaining input. | Drain output, clear output, and keep calling decode. |
| Always passing `endOfInput=true` for every chunk. | Temporary chunks are treated as the whole stream; split sequences are flagged malformed. | Only pass true when the source truly ends. |
| Not calling `flush()` after the final decode. | Does not properly complete the decoder lifecycle. | Decode with true until UNDERFLOW, then flush until UNDERFLOW. |
| Calling decode again after end-of-input and flush. | Violates decoder state. | Create a new decoder or call reset before a new stream. |
| Sharing one decoder across multiple concurrent threads. | Decoding state gets corrupted; CharsetDecoder is not thread-safe. | Each stream/thread gets its own decoder and buffers. |

## 10. Integrating with NIO and Streaming Protocols

The `InputStream` example above suits blocking sources. In NIO, the same principles apply when reading from a `FileChannel` or `SocketChannel`:

1. Read bytes into `ByteBuffer` in write mode.
2. `flip()` so the decoder can read.
3. Call `decode(input, output, false)` while the source remains open.
4. Process output and loop if `OVERFLOW`.
5. `compact()` to retain incomplete bytes.
6. When the channel reports EOF, call decode with `endOfInput=true`.
7. Flush the decoder after the final decode completes.

With a non-blocking `SocketChannel`, `read()` can return 0 when no bytes are currently available. In that case, do not busy-loop; return to the selector/event loop and only read again when the channel is ready. Managing incomplete UTF-8 bytes still uses `compact()` as above.

### Do Not Tie the Decoder to a Single Socket Read

A single `SocketChannel.read()` only reflects the bytes currently available in that read call. TCP is a byte stream and does not preserve message or character boundaries. If a protocol needs to know where messages end, the application must use separate framing such as a length prefix, delimiter, or protocol structure. A UTF-8 decoder only solves converting bytes into characters, not determining message boundaries.

### One Dedicated Decoder per Stream

`CharsetDecoder` holds internal state and is unsafe when called concurrently by multiple threads. Own the decoder inside the object handling a single stream/session, or create a local decoder per operation. Do not use a shared singleton decoder across concurrent connections.

## 11. Practice Exercises

### Exercise 1: Predicting UNDERFLOW

A chunk ends with two bytes `E2 82`. With UTF-8 and `endOfInput=false`, what result does the decoder return? Where are those two bytes located after decoding? Why must `clear()` not be called on input?

### Exercise 2: Tracking Buffer State

Given an input buffer with capacity 8, after writing `41 E2 82`, `flip()` and decode are called. The decoder consumes `41` but leaves `E2 82`. Record `position` and `limit` before and after `compact()`. Then state from which position new bytes must be written.

### Exercise 3: Distinguishing Temporary EOF from True EOF

For two chunks `E2 82` then `AC`, explain why the first call must use `endOfInput=false`. What happens if `true` is used on the first call? When may `flush()` be called?

### Exercise 4: Testing Truncated Sequences

Create a stream containing only `E2 82` and then ending. Configure `CodingErrorAction.REPORT` and call the final decode with `endOfInput=true`. Identify the exception thrown. Repeat with `REPLACE` and observe the replacement character.

### Exercise 5: Handling OVERFLOW

Shrink the output buffer to two characters, while supplying a chunk containing many ASCII characters. Trace how many times `decode()` is called and explain why input must be preserved between OVERFLOWs.

### Exercise 6: Comparing Decoding Approaches

Decode the bytes of `A€B` across two chunks `41 E2 82` and `AC 42`. Compare the results of two approaches: creating separate `String`s per chunk vs. using one `CharsetDecoder` with a compacted input buffer. Explain why only the second approach preserves characters.

**Self-check:** use one decoder for the whole stream; retain unconsumed bytes after UNDERFLOW; loop on OVERFLOW; only finish at true EOF; flush in the right order; handle malformed input under an explicit policy.

## 12. Takeaways

- **A UTF-8 code point can take 1 to 4 bytes.** Read boundaries are not guaranteed to align with character boundaries.
- **Do not decode each chunk independently.** A chunk may end mid-way through a multi-byte sequence and get replaced with an error character.
- **Use a single `CharsetDecoder` for the entire stream.** Call `decode(input, output, false)` until the source ends.
- **UNDERFLOW requires preserving remaining input.** Use `compact()` to shift incomplete bytes to the start of the buffer before reading more.
- **OVERFLOW requires draining output and continuing to decode.** Do not discard unconsumed input.
- **Only pass `endOfInput=true` at true EOF.** Remaining incomplete byte sequences at stream end become malformed input.
- **Call `flush()` after the final decode.** Complete the decoder lifecycle before discarding or resetting it.
- **Choose `REPORT`, `REPLACE`, or `IGNORE` intentionally.** Data requiring integrity should prioritize error detection over silently dropping or replacing bytes.
- **Javadoc, compiler, and decoder each have separate roles.** Test real data flows with tests splitting chunks at multiple positions, especially mid-way through UTF-8 byte sequences.

## Official References

- [Oracle – Java SE 26 API: CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle – Java SE 26 API: CoderResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CoderResult.html).
- [Oracle – Java SE 26 API: ByteBuffer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html).
- [Oracle – Java SE 26 API: StandardCharsets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html).
- [The Unicode Standard – UTF-8 encoding form](https://www.unicode.org/versions/latest/core-spec/chapter-3/).
