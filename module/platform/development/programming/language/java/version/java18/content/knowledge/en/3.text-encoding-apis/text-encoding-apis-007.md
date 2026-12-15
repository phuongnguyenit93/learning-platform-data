# Files.newBufferedReader(), Files.newBufferedWriter(), and Explicit Charset Overloads

## 1. Reading and Writing Text Files in a Buffered Manner

In Java, `Files.newBufferedReader()` and `Files.newBufferedWriter()` are utility methods on `java.nio.file.Files`. They open a file and return a `BufferedReader` or `BufferedWriter` so an application can read or write text in a streaming manner.

These two methods are suitable when processing large files line by line or in chunks, because the program does not have to load the entire content into a single `String`. They also bundle the steps of creating the byte stream, transcoding, and character buffering.

The key point to master in the Java 18 module is that **the charset must match the file format**. The no-charset overloads of these two methods use UTF-8 by API contract. Overloads taking a `Charset` allow specifying another encoding when the file is created under a different convention.

````text
Read:
Path -> Files.newBufferedReader(path, charset)
     -> BufferedReader
     -> String / char / readLine()

Write:
String / char -> BufferedWriter
              -> Files.newBufferedWriter(path, charset, options)
              -> Path
````

After this lesson, you will be able to pick the right overload, understand how `OpenOption` affects the file, handle invalid data, manage reader/writer lifecycles, and test output bytes on modern JDKs.

## 2. The Two Methods and Their Overloads

### 2.1. `Files.newBufferedReader`

Two main overloads:

````java
BufferedReader newBufferedReader(Path path)
BufferedReader newBufferedReader(Path path, Charset cs)
````

| Call | Decoding Charset | Result |
| --- | --- | --- |
| `Files.newBufferedReader(path)` | UTF-8 per API contract | `BufferedReader` |
| `Files.newBufferedReader(path, StandardCharsets.UTF_8)` | Explicit UTF-8 | `BufferedReader` |
| `Files.newBufferedReader(path, StandardCharsets.ISO_8859_1)` | ISO-8859-1 | `BufferedReader` |
| `Files.newBufferedReader(path, charset)` | Passed-in charset | `BufferedReader` |

Omitting the charset is equivalent to passing `StandardCharsets.UTF_8`. These overloads have existed since Java 8, so the UTF-8 behavior of the parameterless overload **predates Java 18**.

The reader starts reading from the beginning of the file. The method opens the file and returns a reader with a default buffer; the application does not need to wrap it in another `BufferedReader` just to get buffering.

### 2.2. `Files.newBufferedWriter`

Two main overloads:

````java
BufferedWriter newBufferedWriter(Path path, OpenOption... options)
BufferedWriter newBufferedWriter(
        Path path, Charset cs, OpenOption... options)
````

| Call | Encoding Charset | Default Open Mode |
| --- | --- | --- |
| `Files.newBufferedWriter(path)` | UTF-8 per API contract | Create new or truncate existing file |
| `Files.newBufferedWriter(path, UTF_8)` | Explicit UTF-8 | Create new or truncate existing file |
| `Files.newBufferedWriter(path, UTF_8, CREATE, APPEND)` | Explicit UTF-8 | Append to the end |
| `Files.newBufferedWriter(path, ISO_8859_1)` | ISO-8859-1 | Create new or truncate existing file |

In the table, `UTF_8` is shorthand for `StandardCharsets.UTF_8`; `CREATE` and `APPEND` are constants from `StandardOpenOption`.

Omitting `OpenOption` is equivalent to `CREATE`, `TRUNCATE_EXISTING`, and `WRITE`. That means the file is created if it does not exist; if a regular file already exists, its previous content is truncated to 0 bytes before writing.

Both methods return a writer/reader buffered with the API's default size. They do not provide a buffer size parameter in their method signatures.

## 3. Files API's UTF-8 and JEP 400 Are Two Separate Contracts

JEP 400 made UTF-8 the standard default charset of Java SE starting in Java 18. This change affects APIs that rely on `Charset.defaultCharset()`.

Meanwhile, `Files.newBufferedReader(path)` and `Files.newBufferedWriter(path, options...)` have specified UTF-8 independently in their Javadoc since Java 8. Therefore:

- Omitting the charset in these two methods still uses UTF-8, even if the JVM's default charset differs.
- Passing a `Charset` to the corresponding overload uses that exact specified charset.
- You cannot infer that every Java API without a charset parameter uses UTF-8. Contracts must be checked per API.

Example checking the two concepts:

````java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

System.out.println(Charset.defaultCharset());
System.out.println(StandardCharsets.UTF_8);
````

In a standard JDK 18+ configuration, the first line usually prints `UTF-8`. Yet these are two different meanings: one value is the JVM default charset; the other is the charset explicitly defined by the API/file format.

| API | Charset When No Parameter Passed |
| --- | --- |
| `Files.newBufferedReader(path)` | UTF-8 per Files API contract |
| `Files.newBufferedWriter(path, options)` | UTF-8 per Files API contract |
| `Files.readString(path)` | UTF-8 per Files API contract |
| `new InputStreamReader(input)` | `Charset.defaultCharset()` |
| `new OutputStreamWriter(output)` | Usually default charset; exception for `PrintStream` |
| `new String(bytes)` | `Charset.defaultCharset()` |
| `text.getBytes()` | `Charset.defaultCharset()` |

This is why you should select APIs based on the data contract, not on guesses about the OS or JDK version.

## 4. Reading a UTF-8 File Line by Line

Example of reading a UTF-8 text file:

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

`process` represents the application's business processing. The loop ends when `readLine()` returns `null`, meaning end of data has been reached.

`readLine()` recognizes `\n`, `\r`, and `\r\n` line endings, but the returned string **does not contain** the line-ending characters. A blank line returns `""`, distinct from `null` at end-of-file.

If the file is specified in ISO-8859-1, switch the charset right at the file-opening site:

````java
try (BufferedReader reader = Files.newBufferedReader(
        Path.of("partner-export.txt"),
        StandardCharsets.ISO_8859_1)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
````

Do not decode data with another charset just because the displayed output looks easier to read. Determine the encoding from the producer's contract, metadata, or standard format.

### Preserving Line-Ending Characters

Because `readLine()` strips separators, reading line by line and writing back with `newLine()` can alter the original newlines. If you need to preserve the character sequence including `\r` and `\n`, read in chunks:

````java
try (var reader = Files.newBufferedReader(
        Path.of("input.txt"), StandardCharsets.UTF_8)) {
    StringBuilder content = new StringBuilder();
    char[] buffer = new char[4096];
    int count;

    while ((count = reader.read(buffer)) != -1) {
        content.append(buffer, 0, count);
    }
}
````

This approach preserves newline characters after decoding, though it still does not preserve raw original bytes if the byte content underwent transcoding. If you need a byte-for-byte copy, use `Files.copy` or byte streams instead of readers/writers.

## 5. Writing a UTF-8 File with `Files.newBufferedWriter`

Example of writing new content:

````java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path report = Path.of("report.txt");

try (BufferedWriter writer =
        Files.newBufferedWriter(report, StandardCharsets.UTF_8)) {
    writer.write("Báo cáo");
    writer.newLine();
    writer.write("Tiếng Việt có dấu 🌍");
    writer.newLine();
}
````

`BufferedWriter` buffers characters before sending them to the byte-writing layer. The UTF-8 charset is applied by the writer created by `Files.newBufferedWriter`. The application does not need to instantiate `OutputStreamWriter` manually in normal cases.

`newLine()` writes the current platform's line separator. If the file format mandates fixed LF, write `writer.write('\n')`; if it mandates CRLF, write `writer.write("\r\n")`. Do not assume every text format allows varying newlines by operating system.

If no options are passed, an existing file is truncated. Explicitly choose the open mode before using the writer in business logic where existing data must be kept.

## 6. Choosing `OpenOption`: Create New, Overwrite, Append

`OpenOption` describes how a file is opened. Common options belong to `StandardOpenOption`.

| Goal | Options | Behavior |
| --- | --- | --- |
| Write new or replace old file content | No options passed | Equivalent to `CREATE`, `TRUNCATE_EXISTING`, `WRITE` |
| Create if absent, then append at end of file | `CREATE`, `APPEND` | Keeps old bytes, writes new content at the end |
| Create only a new file, never overwrite existing | `CREATE_NEW`, `WRITE` | Throws `FileAlreadyExistsException` if the file already exists |
| Write to an existing file, truncate old content | `WRITE`, `TRUNCATE_EXISTING` | Does not create a new file |
| Open existing file to write without truncating | `WRITE` | Starts writing from the beginning of the file; does not create or truncate the file, old trailing bytes beyond the written region may remain |

### 6.1. Appending UTF-8

````java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path log = Path.of("events.log");

try (BufferedWriter writer = Files.newBufferedWriter(
        log,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND)) {
    writer.write("INFO|đã xử lý xong");
    writer.newLine();
}
````

`CREATE` allows creating the file if it does not exist; `APPEND` requests writing at the end of the file. When appending to an existing file, the charset of the new part must match the charset of the entire existing content.

`APPEND` does not automatically add a newline, delimiter, BOM, or record separator. For example, if the old file ends with `record-A` without a newline, writing `record-B` can result in `record-Arecord-B`. Manage the format's separator explicitly.

### 6.2. `CREATE_NEW` to Avoid Unintended Overwrites

````java
try (BufferedWriter writer = Files.newBufferedWriter(
        Path.of("daily-report.txt"),
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE)) {
    writer.write("Báo cáo ngày mới");
    writer.newLine();
}
````

If the path already exists, opening the file fails with `FileAlreadyExistsException`. This option is useful when filenames must be unique and overwriting could cause data loss.

### 6.3. Invalid Option Combinations

Do not combine `APPEND` and `TRUNCATE_EXISTING` on the same open call because their meanings conflict. `Files.newBufferedWriter` throws `IllegalArgumentException` if given an invalid option combination. Some options may not be supported by a filesystem provider and throw `UnsupportedOperationException`.

Do not pass `READ` expecting the writer to both read and write; `BufferedWriter` is a character-writing API. When random-access reading/writing is needed, consider `SeekableByteChannel` or another API with an appropriate contract.

## 7. Handling Invalid Bytes and Transcoding Errors

### 7.1. Decode Errors When Reading

For the charset overloads, the Javadoc specifies that read operations on the reader throw `IOException` when encountering malformed or unmappable byte sequences for that charset.

````java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("incoming.txt");

try (BufferedReader reader =
        Files.newBufferedReader(source, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
} catch (IOException e) {
    // May be a file open/read error or invalid UTF-8 bytes.
    reportInvalidInput(e);
}
````

Transcoding errors can occur **while reading**, not necessarily at the moment `newBufferedReader` is called, because data is consumed incrementally. If the file actually uses ISO-8859-1, use `StandardCharsets.ISO_8859_1` per the source contract.

Do not automatically try multiple charsets until a "readable" result appears. A byte sequence can be interpreted in multiple charsets; plausible-looking output does not prove the original content is accurate.

### 7.2. Encode Errors When Writing

With `Files.newBufferedWriter(path, charset, options)`, writing throws `IOException` if content cannot be encoded in the specified charset. Because the writer is buffered, unmappable/malformed errors may only surface during `write`, `flush`, or `close`.

````java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (BufferedWriter writer = Files.newBufferedWriter(
        Path.of("ascii.txt"), StandardCharsets.US_ASCII)) {
    writer.write("Tiếng Việt");
} catch (IOException e) {
    // US-ASCII cannot represent Vietnamese characters.
    reportEncodingFailure(e);
}
````

UTF-8 can represent every valid Unicode scalar value. Restricted charsets like US-ASCII or ISO-8859-1 cannot represent all Unicode content. Choose the charset per the target format and handle errors rather than silently dropping characters.

## 8. Default Buffer, readLine, newLine, and flush

`Files.newBufferedReader` and `Files.newBufferedWriter` return wrappers with a default buffer. The API signatures do not have a `bufferSize` parameter.

- There is no need to wrap them in another `BufferedReader` or `BufferedWriter` just for buffering.
- Do not assume the internal buffer size is a fixed constant across JDKs.
- Only customize the buffer when backed by performance measurements or specific requirements.

If you need to tune the size yourself, you can build the pipeline from a byte stream and transcoder, then pass `size` to the wrapper. Reading example:

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (BufferedReader reader = new BufferedReader(
        new InputStreamReader(
                Files.newInputStream(Path.of("large.txt")),
                StandardCharsets.UTF_8),
        16 * 1024)) {
    // Process line by line or chunk by chunk.
}
````

This creates a character buffer of an application-chosen size. Do this only when genuinely necessary; for most files, `Files.newBufferedReader` suffices.

`flush()` on `BufferedWriter` pushes buffered characters down to the underlying write layer. It does not guarantee data is physically synced to disk. `close()` finishes writing and closes the writer and underlying file; try-with-resources is the standard management pattern.

## 9. Resource Closing Responsibility

Readers/writers created by `Files` own the file handle opened during the call. Closing the reader/writer releases the corresponding resource. Use try-with-resources:

````java
try (var reader = Files.newBufferedReader(
             Path.of("input.txt"), StandardCharsets.UTF_8);
     var writer = Files.newBufferedWriter(
             Path.of("output.txt"), StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        writer.write(line);
        writer.newLine();
    }
}
````

Upon exiting the block, both reader and writer are closed, even if the block body throws an exception. If both a primary error and a close error occur, Java retains the primary exception and records the close error as a suppressed exception.

Do not keep readers/writers open longer than necessary. In particular, if reading a file and overwriting that same file, close the reader before opening the writer; otherwise, the writer could truncate the content while the reader is still using the file. For critical file replacements, consider a temporary file and `Files.move` instead of reading and overwriting simultaneously.

## 10. Processing Large Files and Related APIs

`Files.newBufferedReader`/`newBufferedWriter` are streaming APIs: data is read or written incrementally, suited to large files. This differs from `Files.readString(path)` or `Files.readAllLines(path)`, which hold the entire content in memory.

If you just need line-by-line processing, use a `readLine()` loop. If a stream pipeline is desired, you can use `Files.lines(path, charset)`; this stream must be closed:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

try (var lines = Files.lines(
        Path.of("access.log"), StandardCharsets.UTF_8)) {
    long errors = lines.filter(line -> line.contains("ERROR")).count();
    System.out.println(errors);
}
````

`Files.lines` reads lazily as consumed. Try-with-resources is critical because the stream holds an open file resource. When you need control over buffering, exception handling, or complex sequential processing, `BufferedReader` is often clearer.

| Need | Suggested API |
| --- | --- |
| Read file line by line | `Files.newBufferedReader(path, charset)` |
| Write file by lines/chunks | `Files.newBufferedWriter(path, charset, options)` |
| Read entire moderate file | `Files.readString(path, charset)` |
| Write a moderate string | `Files.writeString(path, text, charset, options)` |
| Stream lines to filter/aggregate | `Files.lines(path, charset)` |
| Copy raw bytes | `Files.copy(source, target)` |

## 11. Complete Example: Overwrite, Append, and Read Back

The following example writes a UTF-8 file, appends a line, and reads it back. It uses a temporary file so it does not overwrite user data:

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class BufferedFilesDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("buffered-files-", ".txt");

        try {
            // Default open: CREATE + TRUNCATE_EXISTING + WRITE.
            try (BufferedWriter writer =
                    Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {
                writer.write("Cà phê");
                writer.newLine();
            }

            // Append, preserving previous line.
            try (BufferedWriter writer = Files.newBufferedWriter(
                    file,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND)) {
                writer.write("Tiếng Việt 🌍");
                writer.newLine();
            }

            try (BufferedReader reader =
                    Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }

            byte[] bytes = Files.readAllBytes(file);
            System.out.println("UTF-8 bytes: " + bytes.length);
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
````

The output displays two lines. The file contains UTF-8 bytes, while the newline generated by `newLine()` depends on the platform. If the content belongs to a protocol with fixed newlines, replace `newLine()` with the specified separator.

## 12. Testing the Charset and Append Contract

A useful test verifies the output bytes, not just text displayed on a terminal:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.HexFormat;

Path file = Files.createTempFile("charset-check-", ".txt");

try {
    String value = "café - Tiếng Việt 🌍";

    try (var writer = Files.newBufferedWriter(file)) {
        writer.write(value);
    }

    byte[] actual = Files.readAllBytes(file);
    byte[] expected = value.getBytes(StandardCharsets.UTF_8);

    if (!Arrays.equals(expected, actual)) {
        throw new AssertionError("Default overload must write UTF-8");
    }

    System.out.println(HexFormat.of().formatHex(actual));

    String restored;
    try (var reader = Files.newBufferedReader(file)) {
        char[] buffer = new char[128];
        int count = reader.read(buffer);
        restored = new String(buffer, 0, count);
    }

    if (!value.equals(restored)) {
        throw new AssertionError("UTF-8 read-back mismatch");
    }
} finally {
    Files.deleteIfExists(file);
}
````

This test confirms that the no-charset overloads use UTF-8 per API contract. You can add cases for:

1. Reading a file with a charset other than UTF-8 using the corresponding `Charset` overload.
2. Reading a file with malformed UTF-8 bytes and verifying the read throws `IOException`.
3. Writing characters unrepresentable in the target charset and verifying errors on write/flush/close.
4. Appending to a file without a trailing newline and verifying the program manages delimiters itself.
5. `CREATE_NEW` when the file already exists.
6. Empty files, large files, and non-existent files.

## 13. Common Misconceptions

- **"Java 18 is what made `Files.newBufferedReader(path)` use UTF-8."** False. The no-charset overload has specified UTF-8 since Java 8.
- **"Files.newBufferedReader without a charset uses the JVM default charset."** False. It is equivalent to the overload passing `StandardCharsets.UTF_8`.
- **"newBufferedWriter appends by default."** False. Omitting options creates a new file or truncates an existing one.
- **"The charset is decided by BufferedReader/BufferedWriter."** False. The charset is decided by the Files API contract or the `Charset` parameter; the buffering layer only buffers characters.
- **"APPEND automatically adds a newline."** False. It only writes at the end of the file.
- **"Charset errors always occur right when opening the file."** False. Decode errors occur when reading; encode errors may appear during write, flush, or close due to buffering.
- **"Large files should use readAllLines."** Unsuitable if the entire list of lines cannot fit safely in memory; use a streaming reader.
- **"Closing the writer only frees the wrapper."** False. Closing the writer returned by `Files` also closes the underlying file resource.

## 14. Official References

- [Files — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): contracts for `newBufferedReader`, `newBufferedWriter`, charsets, buffers, options, and transcoding errors.
- [StandardOpenOption — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardOpenOption.html): meanings of `CREATE`, `CREATE_NEW`, `APPEND`, `TRUNCATE_EXISTING`, `WRITE`.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset from Java 18 and scope of impact.
- [BufferedReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html): reading lines, mark/reset, and character buffering.
- [BufferedWriter — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedWriter.html): writing, `newLine()`, `flush()`, and `close()`.
