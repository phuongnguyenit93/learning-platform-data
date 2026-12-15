# Hands-On: Building a UTF-8 Text Reader and Writer with Error Validation and Diagnostic Messages

## 1. Objective and Context

Applications routinely read and write text across many boundaries: configuration files, logs, exchange payloads, HTTP bodies, or exported data. When text is governed by a UTF-8 contract, the program must validate input bytes and output characters strictly under UTF-8 rules. When data fails validation, diagnostics must pinpoint the file and location so operators can fix the data source.

Starting in **JDK 18**, UTF-8 is the default charset for Java SE APIs that use the default charset under JEP 400. Even so, an exchange-data reader/writer utility should still specify `StandardCharsets.UTF_8` explicitly. Doing so makes the format contract visible directly in code and avoids relying on compatibility settings or APIs with separate charset rules. Console streams like `System.out` and `System.err` follow console-specific charset rules; do not assume all outputs share the default charset.

This hands-on lesson builds a utility with two operations:

- Strictly reading a UTF-8 file, detecting malformed byte sequences or truncated multibyte sequences.
- Strictly writing a Java string as UTF-8, detecting invalid surrogates before replacing the target file's contents.

After this lesson, you will be able to:

- Distinguish replacement decoding from error-validating decoding.
- Configure `CharsetDecoder` and `CharsetEncoder` with `CodingErrorAction.REPORT`.
- Generate diagnostics containing file path, byte offset, or UTF-16 character position.
- Write through a temporary file so encoding errors never overwrite prior content.
- Test round-trips, malformed input, truncated data, and invalid surrogates.
- Choose between reading whole files or streaming based on data size.

## 2. UTF-8 Contract and Error Types to Detect

UTF-8 encodes Unicode code points using one to four bytes. A valid byte sequence must conform to UTF-8 structure, including leading bytes, continuation bytes, and range limits for each encoding length. Not every byte sequence is valid UTF-8.

Examples:

| Character | UTF-8 bytes |
| --- | --- |
| `A` | `41` |
| `é` | `C3 A9` |
| `€` | `E2 82 AC` |
| `😀` | `F0 9F 98 80` |

Common read errors:

- Invalid leading byte, such as a standalone continuation byte.
- Out-of-place continuation byte.
- Multibyte sequence truncated at EOF, such as `E2 82` without a third byte.
- Invalid UTF-8 forms such as overlong encodings or encoded surrogates.

On write, Java `String` stores text as UTF-16 code units. A non-BMP code point is represented by a valid surrogate pair. A high surrogate without a trailing low surrogate, or a standalone low surrogate, is invalid UTF-16 data for UTF-8 encoding.

Example:

~~~java
String valid = "Tiếng Việt – € – 😀";
String invalid = "broken " + (char) 0xD800;
~~~

The first string encodes cleanly to UTF-8. The second contains a lone high surrogate; the encoder must catch it instead of silently substituting a default character.

## 3. Why Use REPORT Instead of REPLACE?

Convenience APIs often substitute invalid data upon encountering errors. That helps display applications where strict integrity is non-critical, yet is dangerous when reading configuration, business data, or exchange files requiring preservation.

`CodingErrorAction` provides three policies:

| Policy | Behavior | When appropriate |
| --- | --- | --- |
| `REPORT` | Surfaces errors for the application to handle. | Configuration, business data, protocols, and verification tasks. |
| `REPLACE` | Substitutes invalid data with a replacement string. | Display content where information loss is acceptable. |
| `IGNORE` | Drops the invalid portion of data. | Only when data loss is explicitly accepted. |

For a validating reader/writer, select `REPORT` for both malformed and unmappable errors:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);
~~~

Although UTF-8 can represent every valid Unicode scalar value, explicitly setting both policies communicates intent and stays consistent if the charset changes later. For a UTF-8 decoder, the common failure is a malformed byte sequence; for a UTF-8 encoder, the critical failure is a Java string holding invalid surrogates.

## 4. Designing Diagnostic Messages

Diagnostic messages should answer four questions:

1. Which operation failed: read or write?
2. Which file contains the invalid data?
3. In what unit is the error position measured?
4. What kind of error occurred and where can the root cause be inspected?

Offset units must be stated explicitly:

| Operation | Offset | Meaning |
| --- | --- | --- |
| Read UTF-8 | 0-based byte offset | Index of the first byte in the malformed byte sequence in the file. |
| Write UTF-8 | 0-based UTF-16 char offset | Index of the first code unit in the invalid Java character sequence. |

`CoderResult.length()` reports the number of input units belonging to the erroneous sequence: bytes for a decoder and input chars for an encoder. Never call a write offset a "byte offset," because at encoding time the error sits in the UTF-16 string prior to generating UTF-8 bytes.

Example messages:

~~~text
Cannot decode UTF-8 file 'config/app.txt' at byte offset 128 (malformed length 1)
Cannot encode UTF-8 for 'output.txt' at UTF-16 char offset 42 (malformed length 1)
~~~

With a byte offset, an operator can inspect the exact spot using a hex editor or script. This offset is not automatically a line/column number; if line/column is needed, scan the valid prefix before the failure or add a separate position tracker.

## 5. Building the Strict UTF-8 Reader

For small or medium files, the simplest way to obtain an exact byte offset is to read bytes via `Files.readAllBytes` and call the decoder directly with `endOfInput=true`. When the decoder fails, `ByteBuffer.position()` points to the offending byte offset.

Example class `StrictUtf8Files`:

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CoderResult;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.util.Objects;

public final class StrictUtf8Files {
    private StrictUtf8Files() {
    }

    public static String read(Path path) throws IOException {
        Objects.requireNonNull(path, "path");

        byte[] bytes = Files.readAllBytes(path);
        CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer input = ByteBuffer.wrap(bytes);

        // UTF-8 yields at most one UTF-16 code unit per input byte.
        // Allocate at least one slot so empty files stay valid.
        CharBuffer output = CharBuffer.allocate(Math.max(1, bytes.length));

        CoderResult result = decoder.decode(input, output, true);
        if (result.isError()) {
            throw codingFailure("decode", path, "byte", input.position(), result);
        }
        if (result.isOverflow()) {
            throw new IOException("Unexpected UTF-8 decoder output overflow for " + path);
        }

        result = decoder.flush(output);
        if (result.isError()) {
            throw codingFailure("flush decoder", path, "byte", input.position(), result);
        }
        if (result.isOverflow()) {
            throw new IOException("Unexpected UTF-8 decoder flush overflow for " + path);
        }

        output.flip();
        return output.toString();
    }

    private static IOException codingFailure(
            String operation,
            Path path,
            String offsetUnit,
            int offset,
            CoderResult result) {

        try {
            result.throwException();
        } catch (CharacterCodingException cause) {
            return new IOException(
                    "Cannot " + operation + " UTF-8 file '" + path
                            + "' at " + offsetUnit + " offset " + offset
                            + " (malformed length " + result.length() + ")",
                    cause);
        }

        throw new AssertionError("Expected an error CoderResult");
    }
}
~~~

### Why Size the Output Buffer to the Byte Count?

In valid UTF-8:

- One ASCII byte produces one UTF-16 code unit.
- Two or three bytes produce one UTF-16 code unit.
- Four bytes produce a surrogate pair of two UTF-16 code units.

Thus, the output UTF-16 code unit count never exceeds the input byte count. A buffer of size `max(1, bytes.length)` suffices for any valid result. If the decoder encounters a malformed byte sequence under `REPORT`, it signals an error before substituting replacement characters.

This approach fits small/medium files. Both `Files.readAllBytes` and the output buffer allocate memory proportional to file size; do not use this pattern for unbounded files.

### Why Call `decode` with `endOfInput=true`?

This operation processes all bytes already in hand. No further chunks will follow, so the decoder must be told input has ended. If the file terminates mid-sequence, the decoder reports a malformed error instead of waiting for more bytes.

After `decode` returns `UNDERFLOW`, call `flush()` to complete the decoder lifecycle. For UTF-8, flush typically produces no additional characters, yet remains proper per the `CharsetDecoder` contract.

## 6. Building the Strict UTF-8 Writer

The writer must validate the entire Java string before replacing the target file. Writing directly via `Files.newBufferedWriter` or `OutputStreamWriter` with a charset gives the application less explicit control over replacement policies than configuring the encoder directly.

Safer implementation pattern:

1. Create a temporary file in the same directory as the target file.
2. Encode into the temporary file using a `CharsetEncoder` configured with `REPORT`.
3. Only after encoding and closing the temporary file succeed, move the temporary file over the target file.
4. If encoding fails, delete the temporary file; the existing contents of the target file remain untouched.

Add the following methods to `StrictUtf8Files`:

~~~java
    public static void write(Path target, String text) throws IOException {
        Objects.requireNonNull(target, "target");
        Objects.requireNonNull(text, "text");

        Path absolute = target.toAbsolutePath().normalize();
        if (absolute.getFileName() == null) {
            throw new IOException("Target must name a file: " + target);
        }

        Path parent = absolute.getParent();
        Files.createDirectories(parent);

        Path temporary = Files.createTempFile(
                parent, "." + absolute.getFileName() + ".", ".tmp");
        boolean committed = false;

        try {
            try (OutputStream output = Files.newOutputStream(temporary)) {
                encode(text, absolute, output);
            }

            Files.move(temporary, absolute, StandardCopyOption.REPLACE_EXISTING);

            committed = true;
        } finally {
            if (!committed) {
                Files.deleteIfExists(temporary);
            }
        }
    }

    private static void encode(
            String text,
            Path target,
            OutputStream destination) throws IOException {

        CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        CharBuffer input = CharBuffer.wrap(text);
        ByteBuffer output = ByteBuffer.allocate(8192);

        while (true) {
            CoderResult result = encoder.encode(input, output, true);
            drain(output, destination);

            if (result.isError()) {
                throw codingFailure(
                        "encode", target, "UTF-16 char",
                        input.position(), result);
            }
            if (result.isOverflow()) {
                continue;
            }
            break; // UNDERFLOW: all input has been encoded.
        }

        while (true) {
            CoderResult result = encoder.flush(output);
            drain(output, destination);

            if (result.isError()) {
                throw codingFailure(
                        "flush encoder", target, "UTF-16 char",
                        input.position(), result);
            }
            if (result.isOverflow()) {
                continue;
            }
            break;
        }
    }

    private static void drain(ByteBuffer output, OutputStream destination)
            throws IOException {

        output.flip();

        if (output.hasRemaining()) {
            byte[] bytes = new byte[output.remaining()];
            output.get(bytes);
            destination.write(bytes);
        }

        output.clear();
    }
~~~

The `codingFailure` helper from the reader section is shared by both decoder and encoder. For the encoder, the offset is reported as a UTF-16 char offset because `CharBuffer.position()` counts Java code units.

### Why Encode into a Temporary File?

Suppose the string contains a lone high surrogate near the end. If you open the target file in truncate mode before encoding, the program can wipe out prior contents before discovering the error. Using a temporary file ensures validation and encoding complete before replacing the target file.

The temporary file is created in the same directory so the move stays within the same filesystem. `REPLACE_EXISTING` replaces the target file if it already exists. The move step is not guaranteed atomic on every filesystem/provider; if your application needs atomic replacement to guard against mid-flight interruption, request `ATOMIC_MOVE` after verifying provider support and checking overwrite behavior on the target filesystem. Either way, encoding or temp-write failures occur before the move, so the target file is never truncated.

## 7. Using the Reader and Writer

Once the methods are assembled into `StrictUtf8Files`, you can use them as follows:

~~~java
import java.io.IOException;
import java.nio.file.Path;

public class TextFileJob {
    public static void main(String[] args) throws IOException {
        Path source = Path.of("input.txt");
        Path destination = Path.of("output.txt");

        try {
            String text = StrictUtf8Files.read(source);
            StrictUtf8Files.write(destination, text);
            System.out.println("UTF-8 copy completed");
        } catch (IOException ex) {
            System.err.println("[UTF-8] " + ex.getMessage());
            throw ex;
        }
    }
}
~~~

If an operation fails, the message includes the path and offset to help locate the data needing inspection. For example:

~~~text
[UTF-8] Cannot decode UTF-8 file 'input.txt' at byte offset 15 (malformed length 1)
~~~

Do not catch the error and continue processing an empty string or replacement string as if the data were valid. Decide explicitly whether the job should skip the file, request retransmission from the sender, or abort the transaction.

## 8. Testing Critical Cases

A validating reader/writer must be tested with both valid and corrupted data. You can write JUnit tests or a small standalone verification program without external libraries.

The test snippets below assume setup has created a shared temporary directory:

~~~java
Path temporaryDirectory = Files.createTempDirectory("strict-utf8-test-");
~~~

In JUnit, replace this variable with a directory injected via `@TempDir`.

### 8.1. Round-Trip with Multilingual Text

~~~java
String expected = "Tiếng Việt – café – € – 😀";
Path file = temporaryDirectory.resolve("valid.txt");

StrictUtf8Files.write(file, expected);
String actual = StrictUtf8Files.read(file);

if (!expected.equals(actual)) {
    throw new AssertionError("UTF-8 round-trip changed the text");
}
~~~

This test verifies Vietnamese diacritics, extended Latin characters, currency symbols, and non-BMP code points represented by surrogate pairs.

### 8.2. UTF-8 Bytes Truncated at EOF

The character `€` requires three bytes `E2 82 AC`. Create a file with only the first two bytes:

~~~java
Path broken = temporaryDirectory.resolve("truncated.txt");
Files.write(broken, new byte[] {
        (byte) 0xE2,
        (byte) 0x82
});

try {
    StrictUtf8Files.read(broken);
    throw new AssertionError("Expected malformed UTF-8");
} catch (IOException ex) {
    if (!ex.getMessage().contains("byte offset 0")) {
        throw new AssertionError("Missing byte offset diagnostic", ex);
    }
}
~~~

The decoder receives `endOfInput=true`, so it does not wait for the third byte. Under `REPORT`, it reports a malformed error at byte offset 0.

### 8.3. Invalid Continuation Byte

A continuation byte cannot follow an arbitrary leading byte. For instance, `E2 28 A1` is not a valid UTF-8 sequence:

~~~java
Path invalid = temporaryDirectory.resolve("invalid-sequence.txt");
Files.write(invalid, new byte[] {
        (byte) 0xE2,
        (byte) 0x28,
        (byte) 0xA1
});

try {
    StrictUtf8Files.read(invalid);
    throw new AssertionError("Expected malformed UTF-8");
} catch (IOException ex) {
    System.err.println(ex.getMessage());
}
~~~

Diagnostics should preserve the byte offset and malformed sequence length from `CoderResult.length()`. Never hard-code that every failure has length 1; the length depends on the sequence the decoder identifies as malformed.

### 8.4. Java String with Invalid Surrogates

Create a lone high surrogate:

~~~java
Path target = temporaryDirectory.resolve("existing.txt");
Files.writeString(target, "old content", StandardCharsets.UTF_8);

String malformed = "new content " + (char) 0xD800;

try {
    StrictUtf8Files.write(target, malformed);
    throw new AssertionError("Expected malformed UTF-16 input");
} catch (IOException expectedFailure) {
    String remaining = Files.readString(target, StandardCharsets.UTF_8);
    if (!remaining.equals("old content")) {
        throw new AssertionError("Existing file was changed after encode failure");
    }
}
~~~

The `REPORT` encoder rejects the malformed string. Because encoding happens in a temporary file, the target file retains `old content`.

### 8.5. Minimum Test Matrix

| Case | Input | Expected result |
| --- | --- | --- |
| ASCII | `Hello` | Read/write succeeds. |
| Vietnamese | `Xin chào` | Lossless round-trip. |
| 3-byte character | `€` | Lossless round-trip. |
| 4-byte code point | `😀` | Lossless round-trip. |
| Invalid leading byte | Invalid UTF-8 byte | Reports error and byte offset. |
| Truncated sequence | `E2 82` at EOF | Reports malformed input. |
| Invalid continuation sequence | `E2 28 A1` | Reports malformed input. |
| Lone high surrogate | `(char) 0xD800` | Encoder rejects and reports char offset. |
| Lone low surrogate | `(char) 0xDC00` | Encoder rejects and reports char offset. |
| Existing target file | Write malformed string | Existing target file remains intact after encode failure. |

## 9. Line and Column Diagnostics

Byte offset is an exact file-level diagnostic, yet users often ask for line and column numbers. You can extend this in two ways:

- For small/medium files, once the decoder identifies the failing byte offset, scan the valid byte prefix before the offset to count newlines and position within the line. Agree on whether newlines are LF or CRLF and whether columns count bytes, code points, or UTF-16 code units.
- For large files, stream while maintaining a consumed-byte counter alongside line/column state. Account for UTF-8 characters split across reads; do not increment column counts while receiving only a partial sequence.

Never report byte offset as a character column. In text containing multibyte characters, byte offsets and code-point columns diverge. Furthermore, tabs, CRLF, and non-BMP characters make display columns differ from UTF-16 code unit counts.

Practical diagnostics can include both once computed properly:

~~~text
Invalid UTF-8 in config.txt at byte offset 128 (line 7, code-point column 12)
~~~

Without a reliable line/column calculation step, reporting an accurate byte offset alone is far better than guessing a line/column.

## 10. For Large Files: Switching to Streaming

`Files.readAllBytes` is simple to implement and exposes the failing offset directly via `ByteBuffer.position()`, yet memory grows with file size. For large logs or multi-GB files, use `InputStreamReader` with a strict decoder to process chunks:

~~~java
CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Reader reader = new BufferedReader(
        new InputStreamReader(Files.newInputStream(path), decoder))) {

    char[] chars = new char[8192];
    int count;

    while ((count = reader.read(chars)) != -1) {
        process(chars, 0, count);
    }
}
~~~

`InputStreamReader` manages calling the decoder as chunks arrive and signaling EOF. When the decoder uses `REPORT`, malformed sequences throw a coding exception instead of silently substituting replacements. This bounds memory to the buffer and whatever data the application retains.

The snippet above requires imports `java.io.Reader`, `java.io.BufferedReader`, `java.io.InputStreamReader`, along with `java.nio.file.Files` and `java.nio.file.Path`; `process(char[], int, int)` is an application-provided chunk handler.

In exchange, `Reader` does not expose exact failing byte offsets to callers directly. If diagnostics strictly require an exact byte offset on very large files, manage `ByteBuffer` and `CharsetDecoder` manually in an incremental loop while accumulating consumed byte counts. The partial-decoding lesson covered `UNDERFLOW`, `OVERFLOW`, `compact()`, EOF, and `flush()`; the exact same mechanics can build an offset-tracking streaming reader.

For streaming writes, follow the same principles: encoder with `REPORT`, write to a temporary file, handle `OVERFLOW` by draining encoded bytes, call `flush()` after `encode(..., true)`, and replace the target file only upon completion.

## 11. BOM and File Conventions

UTF-8 files may start with a byte order mark (BOM) `EF BB BF`. UTF-8 does not need a BOM to determine byte order. The `StandardCharsets.UTF_8` decoder decodes a BOM into a leading `U+FEFF` character; it does not strip this character automatically.

Define the file format's convention explicitly:

- If the format permits a BOM and the application wants verbatim content, preserve `U+FEFF`.
- If the format calls for stripping a leading BOM, check and remove only a single leading `U+FEFF` after decoding.
- Never delete all `U+FEFF` characters in the middle of text, as they can be meaningful content.

When writing with `StandardCharsets.UTF_8.newEncoder()`, the standard UTF-8 encoder does not emit a BOM automatically. If the format requires a BOM, write the BOM bytes explicitly per convention and test accordingly.

## 12. Common Pitfalls

| Mistake | Consequence | Proper approach |
| --- | --- | --- |
| Using the default charset without stating a contract. | Behavior depends on API or compatibility mode. | Specify `StandardCharsets.UTF_8`. |
| Using decoder/encoder with `REPLACE` for integrity-critical data. | Invalid bytes or characters are silently replaced. | Use `REPORT` and emit diagnostics. |
| Writing directly to target file before validating the string. | Old file can be truncated before detecting invalid surrogates. | Encode into a temporary file, then move. |
| Reporting encoder offset in bytes. | Wrong position unit. | Specify UTF-16 char offset clearly. |
| Assuming `CoderResult.length()` is always 1. | Wrong malformed sequence length in diagnostics. | Use the exact value returned by `CoderResult`. |
| Calling `flush()` before `encode/decode(..., true)` finishes. | Violates coder lifecycle. | Finish input, handle UNDERFLOW, then flush. |
| Reading huge files with `readAllBytes()`. | Memory usage scales with full file size. | Use streaming reader/decoder. |
| Stripping BOMs anywhere in the text. | Drops valid content. | Handle only a leading BOM per format contract. |
| Treating valid UTF-8 as valid business data. | Can miss structural, schema, or checksum errors. | Validate charset first, then validate format and business rules. |

## 13. Project Implementation Workflow

1. **Define the file contract:** UTF-8 encoding, BOM presence/absence, newlines, and content format.
2. **Choose explicit APIs:** use `StandardCharsets.UTF_8` instead of the default charset.
3. **Choose the error policy:** use `REPORT` for data requiring integrity.
4. **Build the reader:** obtain bytes, decode strictly, and report byte offsets on malformed input.
5. **Build the writer:** encode strictly, report UTF-16 char offsets, and write through a temporary file.
6. **Set size limits:** use read-all for small/medium files, streaming for large datasets.
7. **Test edge cases:** bad continuation bytes, truncated sequences, 4-byte characters, lone surrogates, and BOMs.
8. **Verify diagnostics:** confirm path, offset, offset unit, and cause.
9. **Integrate into CI:** run reader/writer tests whenever text-handling APIs or file contracts change.
10. **Verify runtime environment:** test on target JDKs and deployment filesystems, especially if relying on replacement or atomic move semantics.

## 14. Hands-On Exercises

### Exercise 1: Locate Invalid Bytes

Create a file containing bytes `41 E2 82` followed by EOF. Use the strict reader to find the byte offset and malformed sequence length. Explain why the last two bytes are not an error while more chunks remain, yet become an error at EOF.

### Exercise 2: Compare REPORT and REPLACE

Create one file with invalid bytes. Read it with a `REPORT` decoder and a `REPLACE` decoder. Compare exceptions, output strings, and ability to detect corrupted data. Choose a policy for configuration files and explain why.

### Exercise 3: Validate Surrogates

Create strings containing a lone high surrogate and a lone low surrogate. Write them using the strict encoder. Find the UTF-16 char offset of the failure and explain why valid UTF-8 cannot be produced from those code units.

### Exercise 4: Protect the Target File

Create a target file containing `original`. Call the writer with a malformed string. Confirm the operation fails and the target file stays intact. Then write a valid string and confirm the file is replaced.

### Exercise 5: Add Line/Column Tracking

Given the byte offset, write a function scanning the valid byte prefix before the error to compute line and code-point column. Test with LF, CRLF, tabs, Vietnamese, and emoji. State the column convention used by your program.

### Exercise 6: Streaming for Large Files

Replace the `readAllBytes()` reader with `InputStreamReader` backed by a `REPORT` decoder. Process char arrays incrementally and compare memory usage against reading the whole file. Note which diagnostics remain available and which must be tracked manually.

**Self-check:** reader rejects malformed UTF-8; writer rejects invalid surrogates; diagnostics state exact offset units; target file is untouched on encode errors; round-trip preserves valid text; streaming bounds memory appropriately.

## 15. Key Takeaways

- **JDK 18 sets UTF-8 as the default charset for Java SE APIs**, yet file and protocol contracts should still specify `StandardCharsets.UTF_8` explicitly.
- **Use `CharsetDecoder` and `CharsetEncoder` with `CodingErrorAction.REPORT`** when corrupted data must be detected.
- **Byte offset and UTF-16 char offset are different units.** Diagnostics must state the unit clearly.
- **`CoderResult.length()` gives the malformed sequence length.** Never assume errors are always one byte or one char long.
- **Replace the target file only after the encoder finishes.** Temporary files prevent encoding errors from truncating prior contents.
- **`Files.readAllBytes()` fits small/medium files.** Large files require streaming to bound memory.
- **BOMs are file-format conventions.** The UTF-8 decoder keeps a BOM as `U+FEFF`; the standard encoder does not add one automatically.
- **Test both valid data and edge-case errors.** Round-trips, truncated sequences, invalid continuations, and lone surrogates all require coverage.

## Official References

- [Oracle – Java SE 26 API: CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html).
- [Oracle – Java SE 26 API: CharsetEncoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetEncoder.html).
- [Oracle – Java SE 26 API: CoderResult](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CoderResult.html).
- [Oracle – Java SE 26 API: CodingErrorAction](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CodingErrorAction.html).
- [Oracle – Java SE 26 API: Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html).
- [Oracle – JDK 18 Release Notes, JEP 400: UTF-8 by Default](https://www.oracle.com/java/technologies/javase/18-relnote-issues.html).
- [OpenJDK – JEP 400: UTF-8 by Default](https://openjdk.org/jeps/400).
