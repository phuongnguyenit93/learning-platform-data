# BufferedReader and BufferedWriter: The Buffering Layer Does Not Redefine the Underlying Stream's Charset

## 1. The Role of the Buffering Layer in Text Processing

In Java, `Reader` and `Writer` operate on characters; `InputStream` and `OutputStream` operate on bytes. When a program exchanges text with a file, socket, or other byte source, two independent decisions are required:

- **Charset:** the rules for converting bytes to characters or vice versa.
- **Buffering:** how data is temporarily held in memory to reduce calls down to the underlying I/O layer.

`BufferedReader` and `BufferedWriter` address the second decision. They wrap an existing `Reader` or `Writer`, buffer characters, and provide convenience operations. **These two classes themselves do not select, detect, or change the charset.**

This is an important point to remember when learning the Java 18 changes that still apply on modern JDKs. JEP 400 sets UTF-8 as the typical default charset starting in Java 18, but wrapping a reader in `BufferedReader` does not automatically convert data to UTF-8. The charset is still determined by the underlying transcoding layer.

After this lesson, you will be able to cleanly distinguish the two layers, construct explicit UTF-8 read/write chains, use `readLine()` and `newLine()` according to their contracts, manage buffers and resources, and test actual bytes.

## 2. Two Separate Layers: Transcoding and Character Buffering

A text-reading pipeline from a byte source typically has this structure:

````text
File / Socket / byte source
          |
          | byte
          v
    InputStream
          |
          v
 InputStreamReader
 (decode using Charset)
          |
          | char
          v
   BufferedReader
 (buffer chars, readLine)
          |
          v
  Application logic
````

The writing direction flows in reverse:

````text
  Application logic
          |
          | char
          v
   BufferedWriter
 (buffer chars, newLine)
          |
          v
  OutputStreamWriter
 (encode using Charset)
          |
          | byte
          v
   OutputStream
          |
          v
File / Socket / byte destination
````

| Layer | Representative Classes | Responsibility |
| --- | --- | --- |
| Byte I/O | `InputStream`, `OutputStream` | Read and write bytes |
| Transcoding | `InputStreamReader`, `OutputStreamWriter` | Decode/encode according to charset |
| Character buffering | `BufferedReader`, `BufferedWriter` | Temporarily hold characters, reduce I/O calls, support line-oriented utilities |
| Application | `String`, business logic | Interpret and generate text content |

For example, when reading UTF-8, `InputStreamReader` is the component that decodes the UTF-8 byte sequence into characters. `BufferedReader` receives those characters, buffers them, and hands them to the application. If the underlying reader uses the wrong charset, the buffering layer forwards the misdecoded result.

## 3. Constructors and API Contract

### 3.1. `BufferedReader`

Common constructors:

| Constructor | Meaning |
| --- | --- |
| `new BufferedReader(Reader in)` | Wraps a reader with a default-sized character buffer |
| `new BufferedReader(Reader in, int size)` | Wraps a reader with a character buffer of the specified size |

The `in` parameter must be a `Reader`, such as `FileReader`, `InputStreamReader`, `StringReader`, or another reader. There is no constructor accepting an `InputStream` or `Charset` directly.

### 3.2. `BufferedWriter`

| Constructor | Meaning |
| --- | --- |
| `new BufferedWriter(Writer out)` | Wraps a writer with a default-sized character buffer |
| `new BufferedWriter(Writer out, int size)` | Wraps a writer with a character buffer of the specified size |

The `out` parameter must be a `Writer`, such as `FileWriter`, `OutputStreamWriter`, `StringWriter`, or another writer. `BufferedWriter` does not accept an `OutputStream` or `Charset` directly.

Buffer size must be positive. An invalid size throws `IllegalArgumentException`. When using the constructor without a size, the API selects a default size sufficient for most cases; do not rely on a fixed internal number across JDK versions.

**Core point:** The buffering API accepts an already-constructed `Reader`/`Writer`. It does not take a charset because charset responsibility belongs to the transcoding object in the layer below.

## 4. Why Adding BufferedReader Does Not Fix the Charset?

Here is a misleading pattern:

````java
// Still depends on the JVM's default charset.
BufferedReader reader = new BufferedReader(
        new InputStreamReader(inputStream));
````

`BufferedReader` merely wraps the reader. The inner `InputStreamReader(inputStream)` is what selects `Charset.defaultCharset()`. To read UTF-8 according to the data contract, specify the charset explicitly in the transcoder's constructor:

````java
import java.io.BufferedReader;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

BufferedReader reader = new BufferedReader(
        new InputStreamReader(inputStream, StandardCharsets.UTF_8));
````

The writing direction works the same way. The following snippet still uses the default charset at the `OutputStreamWriter` layer:

````java
// The buffer does not automatically turn data into UTF-8.
BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(outputStream));
````

The explicit pattern for UTF-8 data:

````java
import java.io.BufferedWriter;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;

BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(outputStream, StandardCharsets.UTF_8));
````

You can summarize the rule in this table:

| Construction | Charset | Does the Buffering Layer Change the Charset? |
| --- | --- | --- |
| `new BufferedReader(new InputStreamReader(in))` | JVM default charset | No |
| `new BufferedReader(new InputStreamReader(in, UTF_8))` | UTF-8 | No |
| `new BufferedWriter(new OutputStreamWriter(out))` | JVM default charset | No |
| `new BufferedWriter(new OutputStreamWriter(out, UTF_8))` | UTF-8 | No |
| `new BufferedReader(new StringReader(text))` | No byte transcoding | Not applicable |

In the table, `UTF_8` is shorthand for `StandardCharsets.UTF_8`. With `StringReader`, the text is already characters in memory, with no input bytes to decode.

## 5. Java 18, JEP 400, and Building Stable I/O Pipelines

Since Java 18, JEP 400 establishes UTF-8 as the default charset in standard Java SE configurations. As a result, APIs relying on `Charset.defaultCharset()` usually use UTF-8 on JDK 18+.

However:

- The default charset can differ under compatibility settings supported by the JDK, such as `-Dfile.encoding=COMPAT`.
- External files or protocols may mandate a charset other than UTF-8.
- `BufferedReader`/`BufferedWriter` neither check nor override those charset choices.

Therefore, the I/O pipeline should explicitly express the data contract at the transcoding layer:

````java
Reader decoded = new InputStreamReader(input, StandardCharsets.UTF_8);
BufferedReader reader = new BufferedReader(decoded);
````

Or use the convenience API for files:

````java
BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8);
````

`Files.newBufferedReader(path, charset)` returns a `BufferedReader` and accepts an explicit charset. This API combines creating the reader, decoder, and buffering layer into one call, but the principle remains: the charset comes from the `charset` parameter, not from the buffer.

## 6. Reading Line by Line with `BufferedReader.readLine()`

`BufferedReader` provides `readLine()` to read one line at a time. The method recognizes `\n`, `\r`, and `\r\n` line endings, and returns the content **without line-ending characters**.

````java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;

static void printLines(Reader source) throws IOException {
    try (BufferedReader reader = new BufferedReader(source)) {
        String line;
        while ((line = reader.readLine()) != null) {
            System.out.println("Line: " + line);
        }
    }
}
````

Three return values must be distinguished:

- A line with content returns a `String`.
- A blank line returns an empty string `""`.
- End of stream returns `null`.

Because `readLine()` strips line endings, you cannot read lines and write them back with `write(line)` expecting to preserve the original newline type. If the output format requires a delimiter, the program must write the delimiter explicitly.

Example of reading a UTF-8 file line by line:

````java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("messages.txt");

try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
````

`process` represents the application's business processing. Reading line by line allows processing large files without loading the entire content into a single `String`.

### When You Need to Preserve Line-Ending Characters

If you need to preserve character content including line-ending characters, read in chunks instead of using `readLine()`:

````java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.Reader;

static String readAllCharacters(Reader source) throws IOException {
    try (BufferedReader reader = new BufferedReader(source)) {
        StringBuilder result = new StringBuilder();
        char[] buffer = new char[4096];
        int count;

        while ((count = reader.read(buffer)) != -1) {
            result.append(buffer, 0, count);
        }
        return result.toString();
    }
}
````

This snippet preserves the characters provided by `Reader`, including `\r`, `\n`, and `\r\n`. It still does not preserve original bytes if decoding replaced invalid data or normalized according to another rule. If you need a byte-for-byte file copy, use byte streams or `Files.copy`, rather than routing through Reader/Writer.

## 7. Writing Text with `BufferedWriter`

`BufferedWriter` buffers characters before passing them down to the underlying writer. When writing many small segments, buffering can reduce calls to the underlying writer.

````java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.Writer;

static void writeReport(Writer destination) throws IOException {
    try (BufferedWriter writer = new BufferedWriter(destination)) {
        writer.write("Báo cáo");
        writer.newLine();
        writer.write("Đã hoàn thành");
        writer.newLine();
    }
}
````

`write()` writes characters; `newLine()` writes the line terminator according to the current operating system convention. `newLine()` takes no charset parameter and does not select a charset for the underlying writer either.

If the protocol requires a fixed newline, such as LF (`\n`) regardless of operating system, write it explicitly:

````java
writer.write("record-1");
writer.write('\n'); // LF per protocol specification
````

If the format requires CRLF, write `"\r\n"` per the specification. Use `newLine()` when the format permits the platform's line separator.

### Writing UTF-8

````java
import java.io.BufferedWriter;
import java.io.OutputStreamWriter;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;

static void writeUtf8(OutputStream output) throws IOException {
    try (BufferedWriter writer = new BufferedWriter(
            new OutputStreamWriter(output, StandardCharsets.UTF_8))) {
        writer.write("Xin chào, Tiếng Việt 🌍");
        writer.newLine();
    }
}
````

Here, `BufferedWriter` buffers characters; `OutputStreamWriter` encodes those characters into UTF-8 bytes. If `StandardCharsets.UTF_8` is replaced with the no-charset constructor, the buffer does not alter the default charset choice.

## 8. Flush, Close, and Data Ordering

There can be multiple buffering layers in a write pipeline:

````text
BufferedWriter
   | character buffer
   v
OutputStreamWriter
   | transcoding + byte buffer
   v
OutputStream
   | destination's own buffer or mechanism
   v
File / Socket / device
````

`BufferedWriter.flush()` pushes buffered characters down to the underlying writer and calls `flush()` at that layer. If the underlying writer is an `OutputStreamWriter`, the encoded bytes are also pushed down to the output stream.

`close()` on `BufferedWriter` completes writing and closes the underlying writer. Thus, closing the outermost wrapper closes the entire underlying resource chain.

| Operation | Effect | Limitation |
| --- | --- | --- |
| `write(...)` | Sends characters to the writer | Data is not guaranteed to have left the buffer |
| `flush()` | Pushes buffered data to the underlying layer | Does not guarantee data is durable on disk or acknowledged by the network |
| `close()` | Finishes writing and closes the writer and underlying resources | Not an atomic transaction |
| `read()` | Retrieves characters from the reader, possibly from the buffer | Does not correspond one-to-one with byte reads |

You do not need to call `flush()` before `close()` in normal cases because `close()` completes flushing. Only flush mid-stream when the stream must stay open while the consumer needs data immediately, such as after sending a complete message over a connection.

### Using try-with-resources on the Outermost Wrapper

````java
try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(output, StandardCharsets.UTF_8))) {
    writer.write("message");
    writer.flush(); // Only needed if the receiver needs data before closing.
}
````

Managing only the outermost wrapper is sufficient. You do not need to declare both `OutputStreamWriter` and `BufferedWriter` as separate resources if the wrapper owns the inner writer; closing the wrapper already closes the layer below.

However, if the stream is shared or owned by another layer, closing the wrapper also closes the original stream. Agree on resource ownership before wrapping it. Do not close `System.in`, `System.out`, or a shared stream when other parts of the application still need it.

## 9. Buffer Size and Performance

The buffering layer is useful when an application performs many small reads/writes. For example, instead of calling down to the underlying writer for every character, `BufferedWriter` can accumulate characters and send them in blocks.

However, a larger buffer is not always faster:

- Small payloads may not benefit noticeably from a very large buffer.
- Many concurrent streams with large buffers increase memory consumption.
- The right size depends on the source/destination, record size, and how the application processes data.
- Default `BufferedReader`/`BufferedWriter` already chooses a general-purpose size suitable for most cases; only pass `size` when backed by measurements or specific requirements.

Custom example:

````java
BufferedReader reader = new BufferedReader(inputReader, 16 * 1024);
BufferedWriter writer = new BufferedWriter(outputWriter, 16 * 1024);
````

The value `16 * 1024` is only an illustrative choice. Benchmark with real data and your actual deployment environment before tuning.

Do not confuse character buffer size with byte count. A buffer of 16,384 `char` units is not equivalent to a 16,384-byte UTF-8 buffer. A charset may encode each character into a varying number of bytes.

## 10. Mark, Reset, and Read-Ahead

`BufferedReader` supports `mark(int readAheadLimit)` and `reset()` to bookmark a position and return to it within the specified limit:

````java
import java.io.BufferedReader;
import java.io.StringReader;

try (BufferedReader reader = new BufferedReader(
        new StringReader("header\nbody\n"))) {
    reader.mark(64);
    String first = reader.readLine();

    reader.reset();
    String again = reader.readLine();

    System.out.println(first.equals(again)); // true
}
````

`BufferedReader` supports marking and resetting; `readAheadLimit` sets the limit on characters that can be read after the mark before the mark becomes invalid. Do not assume you can reset arbitrarily after reading an unbounded amount of data.

The buffering layer may read characters ahead from the underlying reader to fill its buffer. Therefore, **do not alternate between reading from `BufferedReader` and reading from the raw reader it wraps**. The underlying reader may already have been advanced past the position observed through the wrapper. Choose a single reading path and use it consistently.

## 11. `Files` Utility APIs and When You Do Not Need to Wrap Manually

When working with files, `Files` provides methods that create already-buffered readers and writers:

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path input = Path.of("input.txt");
Path output = Path.of("output.txt");

try (BufferedReader reader =
        Files.newBufferedReader(input, StandardCharsets.UTF_8);
     BufferedWriter writer =
        Files.newBufferedWriter(output, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
````

These methods already return a `BufferedReader` and `BufferedWriter`; there is no need to wrap them again just to get buffering.

A useful distinction: the overloads `Files.newBufferedReader(path)` and `Files.newBufferedWriter(path, options...)` without a charset have their own UTF-8 contract. Meanwhile, `new InputStreamReader(input)` or `new OutputStreamWriter(output)` use the JVM's default charset. When a specific charset is needed, use the overload taking `Charset`.

For `Files.newBufferedWriter(path, charset)` without `OpenOption`s, the default behavior corresponds to creating the file if absent, truncating an existing file, and opening for writing. To append, explicitly pass `StandardOpenOption.CREATE` and `StandardOpenOption.APPEND` along with the charset. `BufferedWriter` does not decide the file open mode; that is determined when creating the writer/stream.

If the data size is moderate and you need the entire content, `Files.readString(path, charset)` and `Files.writeString(path, text, charset)` can be simpler. If line-by-line streaming or large files are involved, `Files.newBufferedReader`/`newBufferedWriter` is more appropriate.

## 12. Controlling Decoding and Encoding Errors

`BufferedReader` has no mechanism to select how malformed bytes are handled, because it only receives characters from a `Reader`. The decoding policy is set on the `CharsetDecoder` used by `InputStreamReader`.

If valid UTF-8 is required and you want an error instead of silently replacing bad bytes with the replacement character, configure the decoder at the transcoding layer:

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(inputStream, decoder))) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
````

When a byte sequence is invalid, the read operation may throw `MalformedInputException` or a related coding exception (under `IOException`). The application must decide whether to reject the record, report the error to the sender, or log it for handling. Do not arbitrarily change the charset just to make the error disappear.

The same applies to writing: `BufferedWriter` does not decide how characters unrepresentable in the charset are handled. To detect data loss, configure a `CharsetEncoder` with `CodingErrorAction.REPORT` and pass that encoder to `OutputStreamWriter`.

## 13. Testing: Buffering Does Not Alter Charset Bytes

A good test verifies the actual bytes at the output layer and the content read back with the same charset. Use in-memory byte streams to avoid depending on the terminal or default charset:

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

String original = "café - Tiếng Việt 🌍";
ByteArrayOutputStream bytes = new ByteArrayOutputStream();

try (BufferedWriter writer = new BufferedWriter(
        new OutputStreamWriter(bytes, StandardCharsets.UTF_8))) {
    writer.write(original);
}

byte[] expected = original.getBytes(StandardCharsets.UTF_8);
byte[] actual = bytes.toByteArray();

if (!Arrays.equals(expected, actual)) {
    throw new AssertionError("Buffering changed the UTF-8 byte sequence");
}

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                new ByteArrayInputStream(actual),
                StandardCharsets.UTF_8))) {
    char[] buffer = new char[128];
    int count = reader.read(buffer);
    String restored = new String(buffer, 0, count);

    if (!original.equals(restored)) {
        throw new AssertionError("UTF-8 round-trip failed");
    }
}
````

The test illustrates that `BufferedWriter` does not change the encoding rules decided by `OutputStreamWriter`, and `BufferedReader` does not change the decoding rules decided by `InputStreamReader`.

In a real project, you should also add:

1. ASCII content, accented Vietnamese, and non-BMP characters like `🌍`.
2. Multiple lines with `\n`, `\r\n`, blank lines, and a final line without a newline.
3. Content larger than the buffer size.
4. Invalid UTF-8 bytes when using a `REPORT` decoder.
5. Testing flushing before closing if the protocol requires mid-stream delivery.
6. Verifying that the wrapper closes streams properly according to resource ownership.

## 14. Common Misconceptions

- **"Adding `BufferedReader` will cause the file to be read as UTF-8."** False. The charset is decided by `InputStreamReader` or the file-reading API.
- **"`BufferedWriter` picks the charset itself when writing."** False. It forwards characters down to the underlying `Writer`.
- **"The buffer is a byte buffer."** No. These two classes buffer characters; the byte layer and encoding layer may have their own buffers.
- **"`readLine()` keeps the line-ending characters."** False. The returned string does not include line-ending characters.
- **"`newLine()` always writes LF."** False. It writes the platform's line separator.
- **"Calling `flush()` means the data is durably stored."** False. Flushing pushes data through the writer layer, and does not replace storage sync or network acknowledgment.
- **"Reading part via the wrapper and then continuing from the original reader is safe."** False. The buffer may have already read ahead from the original reader.
- **"Increasing the buffer always makes the program faster."** Not guaranteed; measure against your workload.

## 15. Official References

- [BufferedReader — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedReader.html): constructors, buffer, `readLine()`, `mark()`, and `reset()`.
- [BufferedWriter — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/BufferedWriter.html): constructors, `write()`, `newLine()`, `flush()`, and `close()`.
- [InputStreamReader — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/InputStreamReader.html): converting bytes to characters via charset or decoder.
- [OutputStreamWriter — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/OutputStreamWriter.html): converting characters to bytes via charset or encoder.
- [Files — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, `newBufferedWriter`, `readString`, and `writeString`.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change from Java 18 and compatibility notes.
