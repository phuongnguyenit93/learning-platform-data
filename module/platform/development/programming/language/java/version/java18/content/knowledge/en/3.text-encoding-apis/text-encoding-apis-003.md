# InputStreamReader and OutputStreamWriter: Choosing Constructors with a Charset for Byte Streams

## 1. Why Care About Charset When Working with Streams?

In Java, `InputStream` and `OutputStream` exchange **bytes**, whereas `Reader` and `Writer` handle **characters**. When bridging between these two stream types, a program must know which rule (**charset**) encodes the text data.

`InputStreamReader` and `OutputStreamWriter` are the two bridge classes:

````text
FILE / SOCKET / MESSAGE / BYTE ARRAY
           |
           | bytes in a charset
           v
     InputStream (bytes)
           |
           | InputStreamReader: decode bytes -> characters
           v
         Reader
           |
           v
     Text processing

     Text processing
           |
           v
         Writer
           |
           | OutputStreamWriter: encode characters -> bytes
           v
    OutputStream (bytes)
           |
           v
FILE / SOCKET / MESSAGE / BYTE ARRAY
````

Problems arise when code uses constructors that omit the charset:

````java
Reader reader = new InputStreamReader(inputStream);
Writer writer = new OutputStreamWriter(outputStream);
````

These calls can depend on the runtime environment's charset. Since Java 18, UTF-8 is the **typical default charset** under JEP 400; however, a data stream with its own contract (such as ISO-8859-1) must still be read or written using that exact charset. In particular, the no-charset constructor of `OutputStreamWriter` has an exception when the input `OutputStream` is a `PrintStream` (see section 3).

**Learning objectives:** After this lesson, you will be able to choose the appropriate constructor, read/write UTF-8 streams and streams using a specified charset, manage buffers and stream lifecycles, detect invalid bytes, and build checks independent of the deployment machine. These techniques apply on Java 18 and modern JDKs.

## 2. Distinguishing Byte Streams, Character Streams, and Transcoders

| Category | Representative APIs | Processing Unit | Performs Charset Decode/Encode? |
| --- | --- | --- | --- |
| Byte input | `InputStream`, `FileInputStream`, `ByteArrayInputStream` | `byte` | No |
| Byte output | `OutputStream`, `FileOutputStream`, `ByteArrayOutputStream` | `byte` | No |
| Character input | `Reader`, `InputStreamReader`, `BufferedReader` | Java character (`char`) | Yes when going through `InputStreamReader` |
| Character output | `Writer`, `OutputStreamWriter`, `BufferedWriter` | Java character (`char`) | Yes when going through `OutputStreamWriter` |

For example, the character `é` is encoded as **two bytes** `C3 A9` in UTF-8, but as **one byte** `E9` in ISO-8859-1. Therefore, a single byte read from an `InputStream` does not necessarily form a character; `InputStreamReader` must accumulate enough bytes to decode.

`String` in Java stores text with Unicode semantics; `char` is a UTF-16 code unit. A Unicode character outside the BMP such as `🌍` is represented by **two `char`s (a surrogate pair)**, while UTF-8 uses **four bytes**. Consequently:

- Do not convert byte counts to character counts by counting positions.
- Do not assume each `read()` call corresponds to reading exactly one byte.
- When storing or transmitting data, the charset must be part of the contract between producer and consumer.

## 3. Choosing the Right Constructor

### 3.1. Common Constructors of `InputStreamReader`

| Constructor | Applied Charset | When to Use? |
| --- | --- | --- |
| `new InputStreamReader(in)` | `Charset.defaultCharset()` | Only when the input format is **defined** as the JVM's default charset |
| `new InputStreamReader(in, StandardCharsets.UTF_8)` | Explicit UTF-8 | Text stream specifying UTF-8 |
| `new InputStreamReader(in, charset)` | Charset from a `Charset` variable | Format allowing charset selection per contract |
| `new InputStreamReader(in, "UTF-8")` | Charset by name | Supports code using string config; this constructor can throw `UnsupportedEncodingException` |
| `new InputStreamReader(in, decoder)` | Configured `CharsetDecoder` | Need to report errors on malformed bytes or custom handling rules |

### 3.2. Common Constructors of `OutputStreamWriter`

| Constructor | Applied Charset | When to Use? |
| --- | --- | --- |
| `new OutputStreamWriter(out)` | Usually uses default charset; **if `out` is a `PrintStream`, uses that `PrintStream`'s charset** | Only when the stream's contract is well understood |
| `new OutputStreamWriter(out, StandardCharsets.UTF_8)` | Explicit UTF-8 | Sending or saving UTF-8 text |
| `new OutputStreamWriter(out, charset)` | Charset from a `Charset` variable | Data using a separately specified charset |
| `new OutputStreamWriter(out, "UTF-8")` | Charset by name | Code receiving string config; can throw `UnsupportedEncodingException` |
| `new OutputStreamWriter(out, encoder)` | Configured `CharsetEncoder` | Need explicit control over handling unrepresentable characters |

**Prefer `Charset` over charset name strings** in code when the standard is known: `StandardCharsets.UTF_8`, `StandardCharsets.ISO_8859_1`, `StandardCharsets.US_ASCII`, etc. These constants convey intent clearly and prevent spelling errors in charset names.

Note: the `OutputStreamWriter(OutputStream)` constructor has an exception for `PrintStream` according to the current Javadoc. For example, `new OutputStreamWriter(System.out)` may pick `System.out`'s encoding rather than `Charset.defaultCharset()`. If the contract requires UTF-8, pass `StandardCharsets.UTF_8` directly.

## 4. Connection to Java 18: JEP 400 and What Still Needs Explicit Specification

Java 18 introduced **JEP 400: UTF-8 by Default**, making `Charset.defaultCharset()` typically UTF-8 across platforms. This rule remains useful and in force on modern JDKs.

````java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
````

In a standard JDK 18+ configuration, the output is `UTF-8`. However, remember:

1. A JVM can be launched with a compatibility configuration, such as `-Dfile.encoding=COMPAT`, which changes the default charset according to the environment; details depend on the JDK and startup flags.
2. The default charset is **not the charset of every data source**. Legacy files, network payloads, and external systems may specify other encodings.
3. Reading keyboard input via `System.in` and displaying via `System.out`/`System.err` follow separate rules related to `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`. They cannot be blindly equated with `Charset.defaultCharset()`.

Therefore, to make byte and character conversion deterministic, choose a constructor **taking `Charset`** tied to the stream's format. This is durable coding practice even when the current environment already uses UTF-8.

## 5. Complete Example: Writing UTF-8 and Reading Back from a Byte Stream

Use `ByteArrayOutputStream` and `ByteArrayInputStream` to observe bytes without creating real files:

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

public class Utf8StreamRoundTrip {
    public static void main(String[] args) throws Exception {
        String original = "Xin chào 🌍";

        ByteArrayOutputStream destination = new ByteArrayOutputStream();

        // Specify the UTF-8 contract right when creating the Writer.
        try (BufferedWriter writer = new BufferedWriter(
                new OutputStreamWriter(destination, StandardCharsets.UTF_8))) {
            writer.write(original);
        } // close() finishes writing and flushes remaining buffered bytes.

        byte[] payload = destination.toByteArray();
        System.out.println("UTF-8 hex: " + HexFormat.of().formatHex(payload));

        // Use the same charset declared by the sender.
        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                        new ByteArrayInputStream(payload),
                        StandardCharsets.UTF_8))) {
            String restored = reader.readLine();
            System.out.println("Restored: " + restored);
            System.out.println("Matches: " + original.equals(restored));
        }
    }
}
````

Run:

````text
javac Utf8StreamRoundTrip.java
java Utf8StreamRoundTrip
````

The output contains `Matches: true`. The bytes are encoded strictly in UTF-8, independent of the JVM's default charset. `HexFormat` has been available since Java 17, so it fits Java 18+ environments.

In this example, `BufferedReader.readLine()` reads a line without line terminators. If the requirement is to preserve line-ending characters **verbatim**, read characters in chunks and append them; `readLine()` strips `\n`, `\r`, or `\r\n`.

### When the Actual Stream Comes from a File

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("input.txt");
Path target = Path.of("output.txt");

try (BufferedReader reader = Files.newBufferedReader(source, StandardCharsets.UTF_8);
     BufferedWriter writer = Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
````

`Files.newBufferedReader`/`Files.newBufferedWriter` are convenient APIs when working directly with text files. In the snippet above, the line endings in the destination file are generated by `newLine()` according to the environment, which may differ from the original file. If you need to preserve exact bytes or line endings, use a copy method suited to that requirement; if copying binary files, do not use readers/writers to transcode.

## 6. Real-World Scenario: Reading Data According to a Partner's Charset

Suppose a data source specifies ISO-8859-1 and sends four bytes `63 61 66 E9` (`café`). The byte `E9` alone is **not** valid UTF-8:

````java
import java.io.ByteArrayInputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

byte[] legacyPayload = {
    (byte) 0x63, (byte) 0x61, (byte) 0x66, (byte) 0xE9
};

try (InputStreamReader reader = new InputStreamReader(
        new ByteArrayInputStream(legacyPayload),
        StandardCharsets.ISO_8859_1)) {
    char[] chars = new char[16];
    int count = reader.read(chars);
    String value = new String(chars, 0, count);
    System.out.println(value); // café
}
````

If `StandardCharsets.ISO_8859_1` is replaced with `StandardCharsets.UTF_8`, the decoder treats byte `E9` as invalid UTF-8 data, resulting in an error or a replacement character depending on the policy. That does not mean the partner's data is wrong; **the charset used for reading does not match the agreed format**.

When diagnosing `�`, `Ã`, garbled Vietnamese characters, or differing outputs across deployment machines, check the charset **where the bytes are created** and **where the bytes are decoded**. No API can reliably determine the right charset from arbitrary bytes alone.

## 7. Buffering, Flushing, and Closing: Safe Usage Patterns

`InputStreamReader` converts bytes to characters and may read ahead multiple bytes from the `InputStream` to satisfy a single `read()`. Therefore, do not alternate between reading directly from `InputStream` and reading through an `InputStreamReader` wrapping the same source: the underlying byte stream position may have moved past the character position seen by the program.

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

BufferedReader textReader = new BufferedReader(
        new InputStreamReader(input, StandardCharsets.UTF_8));
````

On the output side, `OutputStreamWriter` encodes characters into bytes while also **buffering bytes** before passing them down to the `OutputStream`. Wrapping it with `BufferedWriter` often reduces the number of transcoding calls when performing many small writes:

````java
import java.io.BufferedWriter;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

BufferedWriter textWriter = new BufferedWriter(
        new OutputStreamWriter(output, StandardCharsets.UTF_8));

textWriter.write("xin chào");
textWriter.newLine();
textWriter.flush(); // Pushes buffered characters/bytes to the underlying stream.
````

Important behaviors:

- `flush()` pushes buffered data through the writer layer and down to the output stream. It does **not** append a newline and does not mean the data has been physically synced to disk or received in full by the partner.
- `close()` on `OutputStreamWriter` flushes before closing. With try-with-resources, resource closing is managed automatically when exiting the block.
- Closing a reader/writer normally **closes the underlying stream as well**. For files opened by the current method, try-with-resources is appropriate. For shared streams managed by another layer, clarify who owns closing before creating a wrapper.
- For large inputs, use a loop reading in chunks or lines; there is no need to load the entire content into a `String` if the business logic allows streaming.

**Protocol warning:** If a connection mixes binary and text fields, design clear byte boundaries (length, frame, or delimiter) and maintain a consistent buffering strategy. `InputStreamReader` may read ahead past boundaries; never assume that "reading one line leaves all subsequent bytes untouched in the original InputStream."

## 8. When You Want to Detect Corrupted Bytes: Using CharsetDecoder

For ordinary text display, a character-replacement policy is sometimes acceptable. But when reading business files, verifying text checksums, or importing critical data, **silently turning corrupted bytes into `�` can mask data loss**.

`InputStreamReader` has a constructor accepting a `CharsetDecoder`. Configure the decoder to report errors instead of replacing them:

````java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.CharsetDecoder;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] input) throws IOException {
    CharsetDecoder decoder = StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);

    try (BufferedReader reader = new BufferedReader(
            new InputStreamReader(new ByteArrayInputStream(input), decoder))) {
        StringBuilder text = new StringBuilder();
        char[] buffer = new char[1024];
        int count;
        while ((count = reader.read(buffer)) != -1) {
            text.append(buffer, 0, count);
        }
        return text.toString();
    }
}
````

For instance, calling `decodeUtf8Strict(new byte[] {(byte) 0xE9})` throws `MalformedInputException` (a subclass of `IOException`) because the UTF-8 byte sequence is invalid. At the business layer, the payload can be rejected and the sender asked to fix the data.

In the writing direction, `OutputStreamWriter` under normal usage may replace characters unrepresentable in the target charset. When strict control is required, use `CharsetEncoder` with `CodingErrorAction.REPORT` and the `OutputStreamWriter(out, encoder)` constructor, or encode directly via `CharsetEncoder`; ensure stream writing/closing handles exceptions properly. For example, writing `🌍` into ISO-8859-1 has no corresponding representation and must not be silently treated as a success if the protocol requires preserving data.

## 9. Stdin, Stdout, and Stream Design Mistakes

Several scenarios should be distinguished:

| Scenario | Approach |
| --- | --- |
| Reading UTF-8 data from network, file, or message | `new InputStreamReader(in, StandardCharsets.UTF_8)` |
| Writing UTF-8 to a byte stream | `new OutputStreamWriter(out, StandardCharsets.UTF_8)` |
| Reading data from a legacy system with an ISO-8859-1 contract | `new InputStreamReader(in, StandardCharsets.ISO_8859_1)` |
| Reading interactive keyboard input via `System.in` | Consider `stdin.encoding` per JDK/console guidance, since terminal encoding can differ from the default charset |
| Writing terminal output via `System.out` | Respect console encoding or UI configuration; do not blindly apply UTF-8 file rules |
| Need data input with strict byte validation | `InputStreamReader(in, CharsetDecoder)` and `CodingErrorAction.REPORT` |
| Need to write large numbers of lines | Use `BufferedWriter` wrapping `OutputStreamWriter` or `Files` utility APIs |

For example, current Javadoc recommends using the `stdin.encoding` property when creating a reader directly from `System.in`:

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;

BufferedReader consoleInput = new BufferedReader(
        new InputStreamReader(
                System.in,
                System.getProperty("stdin.encoding")));
````

This approach is specifically for **stdin** and assumes the property is validly supplied by the environment/JDK. For a stream from a file or network connection, the charset must come from that data's contract. In interactive applications, `System.console()` and console APIs are also worth considering when a real console exists; avoid closing `System.in` if other parts of the application still need to read from it.

## 10. Testing to Catch Issues When Upgrading JDKs

Use `ByteArrayOutputStream` to compare **actual bytes**, rather than relying on visual inspection in a terminal:

````java
import java.io.ByteArrayOutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

static void verifyEncoding() throws Exception {
    ByteArrayOutputStream out = new ByteArrayOutputStream();
    try (OutputStreamWriter writer =
            new OutputStreamWriter(out, StandardCharsets.UTF_8)) {
        writer.write("café");
    }

    byte[] expected = {
        (byte) 0x63, (byte) 0x61, (byte) 0x66,
        (byte) 0xC3, (byte) 0xA9
    };
    if (!Arrays.equals(expected, out.toByteArray())) {
        throw new AssertionError("UTF-8 encoding mismatch");
    }
}
````

Test at least:

1. ASCII and accented Unicode content: `café`, `Tiếng Việt`.
2. Non-BMP characters, e.g., `🌍`, to verify that surrogate pairs are not split during character processing.
3. Payloads in non-UTF-8 encodings allowed by the contract, e.g., ISO-8859-1.
4. Malformed or incomplete UTF-8 bytes, verifying error-reporting behavior when using a strict decoder.
5. Output strings longer than the buffer, ensuring streams are `flush()`ed/`close()`d properly.
6. Protocols with multiple consecutive messages, especially if mixing text and binary on the same connection.

Byte-level testing detects regressions even when `Charset.defaultCharset()` differs between test runners and production environments.

## 11. Misconceptions to Avoid

- **"Java 18 defaults to UTF-8, so `StandardCharsets.UTF_8` can be omitted."** Does not guarantee the data contract across all environments or byte sources. Pass the charset explicitly when exchanging a defined format.
- **"`OutputStreamWriter(out)` always picks `Charset.defaultCharset()`."** There is an exception when `out` is a `PrintStream`; consult the constructor Javadoc.
- **"The reader reading one character means the InputStream reads one byte."** False for UTF-8 and many charsets; the reader may also read ahead.
- **"`BufferedReader.readLine()` preserves all line endings."** False. The method returns the line content without line-ending characters.
- **"`flush()` guarantees the data is durably persisted."** No. Flushing at the Java I/O layer is not equivalent to `fsync` or network delivery acknowledgment.
- **"Readers/writers can be used to copy any bytes."** No. Readers/writers are text conversion tools; use byte streams for images, ZIPs, encrypted payloads, or binary data.
- **"If UTF-8 decoding fails, Java will guess the right other charset."** No. The charset must be determined from a contract or reliable metadata.

## 12. Official References

- [JEP 400 — UTF-8 by Default (OpenJDK)](https://openjdk.org/jeps/400): default charset change starting in Java 18.
- [InputStreamReader — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): constructors, `CharsetDecoder`, read-ahead behavior.
- [OutputStreamWriter — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html): constructors, `PrintStream` exception, buffering, and error replacement behavior.
- [CharsetDecoder — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CharsetEncoder — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): controlling transcoding errors.
- [Supported Encodings — Java SE 25](https://docs.oracle.com/en/java/javase/25/intl/supported-encodings.html): default charset, `stdin.encoding`, `stdout.encoding`, and `stderr.encoding`.
