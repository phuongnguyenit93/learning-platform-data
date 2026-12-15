# FileReader and FileWriter: Declaring Charset, Append Mode, and Resource Closing Responsibility

## 1. The Problem: Working with Text Files While Preserving Data

In the **JAVA_VERSION_JAVA18** module, an important change that continues to apply on modern JDKs is that **UTF-8 became the default charset under JEP 400 (Java 18)**. This change reduces differences across operating systems when reading and writing text. However, code must still express the **file's charset**, whether to **overwrite or append**, and **who is responsible for closing the stream**.

Two convenience classes in `java.io` are:

- `FileReader`: reads bytes from a file and decodes them into Java characters (`char`).
- `FileWriter`: accepts Java characters, encodes them into bytes, and writes them to a file.

They extend `InputStreamReader` and `OutputStreamWriter`, respectively. Therefore, even though they are **character** I/O APIs, the final result still depends on the **character ↔ byte conversion rules**. These two classes are meant for **text files**; for images, archives, and binary data, use byte streams or corresponding APIs.

After this lesson, you will be able to choose the right constructor, avoid accidentally truncating files, append text in a format-safe manner, close resources consistently, and verify actual bytes on Java 18+.

## 2. Java 18 and the Default Charset Issue

Consider two calls:

````java
FileReader reader = new FileReader("input.txt");
FileWriter writer = new FileWriter("output.txt");
````

These constructors use `Charset.defaultCharset()` for decoding and encoding. On Java 18+ in standard configurations, the default charset is **UTF-8** under **JEP 400 — UTF-8 by Default**. However, there are exceptions to recognize:

1. A JVM may support a compatibility setting `-Dfile.encoding=COMPAT`, causing the default charset to follow the operating system environment rather than UTF-8.
2. The file may have been created by another application using ISO-8859-1, Windows-1252, or a previously specified charset. Java 18 does not automatically convert legacy file contents to UTF-8.
3. The fact that a file contains only ASCII does not prove it is encoded as UTF-8; many charsets share the same bytes for common ASCII characters.

For a file with a UTF-8 contract, the clearest way to express it is:

````java
import java.nio.charset.StandardCharsets;

FileReader reader = new FileReader("input.txt", StandardCharsets.UTF_8);
FileWriter writer = new FileWriter("output.txt", StandardCharsets.UTF_8);
````

The `FileReader`/`FileWriter` constructors accepting a `Charset` parameter were introduced in **Java 11** and continue to be supported on modern JDKs. Thus, this is the right solution for Java 18+ without relying on the default charset. If the file is specified in a different charset, use that file's true charset rather than applying UTF-8 by default.

> Note: creating a `FileWriter` to write to an existing file can **truncate the old content immediately upon opening** if append mode is not enabled. The next section distinguishes these cases clearly.

## 3. Comparing Constructors: Charset and Append

### 3.1. `FileReader` — Which Charset Does It Read With?

| Constructor | Charset Selection | Behavior to Know |
| --- | --- | --- |
| `new FileReader(String name)` | JVM default charset | Opens file to read from the start; encoding not specified |
| `new FileReader(File file)` | JVM default charset | Equivalent charset selection to the constructor taking a name |
| `new FileReader(String name, Charset cs)` | Specified charset | Suitable when the file has a defined format |
| `new FileReader(File file, Charset cs)` | Specified charset | Suitable when you already have a `File` object |
| `new FileReader(FileDescriptor fd)` | JVM default charset | Used when you already have a descriptor; must understand descriptor ownership |

`FileReader` has no append mode because it is a **read** stream. To read a file while another application continues writing to it, synchronization requirements, observation timing, and handling of changing files must be designed separately.

### 3.2. `FileWriter` — Overwrite or Append?

| Constructor | Charset | Write Mode |
| --- | --- | --- |
| `new FileWriter("events.log")` | JVM default | Writes from the start, truncates existing file |
| `new FileWriter("events.log", true)` | JVM default | **Append**: writes additional bytes at the end |
| `new FileWriter("events.log", StandardCharsets.UTF_8)` | Explicit UTF-8 | Writes from the start, truncates existing file |
| `new FileWriter("events.log", StandardCharsets.UTF_8, true)` | Explicit UTF-8 | Appends in UTF-8 |
| `new FileWriter(file, charset, false)` | Specified charset | Overwrites from the start |
| `new FileWriter(file, charset, true)` | Specified charset | Appends to the end |

`file` can be a `File` object. Both `String` and `File` variants are supported; the versions taking both charset and append have existed since Java 11.

When the file does not exist yet, normal file-writing constructors attempt to create it; if permissions are missing, the path points to a directory, or the file cannot be opened, they throw `IOException`. When the file already exists:

- **`append == false`** (or omitting the append parameter): existing content is truncated before writing.
- **`append == true`**: new bytes are written at the **end of the file**; existing data remains ahead of them.

The `append` parameter only controls where bytes are written. It **does not automatically add** spaces, commas, line endings, a BOM, or any data structure.

### 3.3. Recommended Code Patterns

````java
import java.io.FileReader;
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;

// Reading a UTF-8 file:
try (FileReader reader = new FileReader(
        "config.txt", StandardCharsets.UTF_8)) {
    // Read characters via reader.
}

// Creating new or replacing entire content:
try (FileWriter writer = new FileWriter(
        "result.txt", StandardCharsets.UTF_8)) {
    writer.write("Kết quả mới\n");
}

// Appending to a file:
try (FileWriter writer = new FileWriter(
        "events.log", StandardCharsets.UTF_8, true)) {
    writer.write("2026-11-27,đã hoàn thành\n");
}
````

The code declares the charset in both directions and uses **try-with-resources** to close the streams. Before implementing, confirm whether overwrite or append is the actual business requirement.

## 4. Runnable Example: Overwrite, Append, Read Back, and Verify Bytes

The program below creates a temporary file, writes two UTF-8 lines, and reads them back. The temporary file is deleted in `finally` so no leftover data remains after running.

````java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HexFormat;

public class FileCharsetDemo {
    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("charset-demo-", ".txt");

        try {
            // First open: replace file content with a UTF-8 line.
            try (FileWriter writer = new FileWriter(
                    path.toFile(), StandardCharsets.UTF_8)) {
                writer.write("Cà phê\n");
            }

            // Second open: append bytes to the end of the file.
            try (FileWriter writer = new FileWriter(
                    path.toFile(), StandardCharsets.UTF_8, true)) {
                writer.write("Tiếng Việt 🌍\n");
            }

            // Only read after the writer has been closed.
            try (BufferedReader reader = new BufferedReader(
                    new FileReader(path.toFile(), StandardCharsets.UTF_8))) {
                System.out.println(reader.readLine()); // Cà phê
                System.out.println(reader.readLine()); // Tiếng Việt 🌍
                System.out.println(reader.readLine()); // null
            }

            byte[] bytes = Files.readAllBytes(path);
            System.out.println(HexFormat.of().formatHex(bytes));
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
````

Run with JDK 18+:

````text
javac FileCharsetDemo.java
java FileCharsetDemo
````

The `readLine()` calls output the two expected lines; `readLine()` returns `null` at end-of-file. The hex line verifies that the **bytes actually written** are UTF-8; for example, `à` is encoded as `C3 A0`, and `🌍` as `F0 9F 8C 8D`.

`Files.createTempFile` creates an empty file. `new FileWriter(..., UTF_8)` opens it in overwrite mode, and `new FileWriter(..., UTF_8, true)` appends bytes. If `true` is omitted on the second open, the first line is lost because the file is truncated on reopen.

**Why use `BufferedReader`?** `FileReader` reads individual characters or character arrays. When processing line by line, `BufferedReader.readLine()` is more convenient, though it **does not retain line-ending characters**. If exact bytes or specific newline types must be preserved, choose an appropriate read/write approach instead of reconstructing the file with `readLine()` and `newLine()`.

## 5. Append: Only Appends Bytes, Does Not Guarantee Text Structure

A common mistake:

````java
try (FileWriter writer = new FileWriter(
        "audit.log", StandardCharsets.UTF_8, true)) {
    writer.write("Bản ghi mới");
}
````

Suppose the existing file ends with `"Bản ghi cũ"` **without a newline**; the result after appending becomes `"Bản ghi cũBản ghi mới"`. `FileWriter` has no awareness of record formatting.

For a log format where each record sits on one line, specify the separator yourself:

````java
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;

String record = "INFO|đăng nhập thành công";

try (FileWriter writer = new FileWriter(
        "audit.log", StandardCharsets.UTF_8, true)) {
    writer.write(record);
    writer.write('\n'); // Log format specifies LF.
}
````

`'\n'` creates a consistent LF newline across environments. If the file format requires the OS-specific separator, use `System.lineSeparator()`. If appending to an existing file without knowing whether it ends with a newline, check or normalize the format before appending.

Other important limitations:

- **Charset must be consistent.** If old content is ISO-8859-1 while newly appended data is UTF-8, the file may contain two different encodings; a single `FileReader` cannot decode the entire file correctly with one charset.
- **No automatic synchronization across multiple writers.** Two processes or threads appending concurrently are not guaranteed atomic records by `FileWriter`. Appending to the end, record boundaries, and ordering across writers depend on filesystem behavior and coordination. When guarantees are needed, design a central writer or appropriate synchronization/file locking.
- **Do not use append assuming stateful formats.** For certain stateful charsets or encodings that emit markers like a BOM, initializing a new encoder on each append can result in an improperly formatted final file. UTF-8 normally avoids most BOM issues, though you must still ensure the existing file is complete and in the same charset.
- **Do not use append to update records in the middle of a file.** `FileWriter` only supports sequential stream writing, not random-access positional editing.

If the file is a critical data source, consider a record format with clear delimiters, a safe writing strategy, and a recovery plan if a process is interrupted mid-write.

## 6. Resource Closing Responsibility: try-with-resources

### 6.1. Why Can't You Just Call `write()` and Skip `close()`?

`FileWriter` inherits transcoding and byte buffering from `OutputStreamWriter`. After a `write()` call, data may still reside in the buffer. If the program exits without `flush()`/`close()`, data may be incomplete or release of the file handle delayed.

Recommended approach:

````java
try (FileWriter writer = new FileWriter(
        "report.txt", StandardCharsets.UTF_8)) {
    writer.write("Báo cáo hoàn tất\n");
} // close() is automatic, even if write() throws an exception.
````

`try-with-resources` guarantees calling `close()` when exiting the block, even if an error occurs in the body. If both the processing body and resource closing throw exceptions, Java preserves the primary exception and attaches the close exception as a **suppressed exception**, aiding root-cause diagnosis.

For `FileReader`, `close()` is also necessary to return the handle to the system:

````java
try (FileReader reader = new FileReader(
        "report.txt", StandardCharsets.UTF_8)) {
    char[] buffer = new char[4096];
    int count;
    while ((count = reader.read(buffer)) != -1) {
        // Process buffer[0..count-1], do NOT read past count.
    }
}
````

### 6.2. How Does `flush()` Differ from `close()`?

| Operation | Effect | What Is Not Guaranteed |
| --- | --- | --- |
| `writer.write(...)` | Writes characters into the transcoding stream | Does not guarantee all bytes have left the buffer |
| `writer.flush()` | Pushes buffered data to the underlying stream | Not equivalent to durable persistence on storage media |
| `writer.close()` | Completes output, closes writer and underlying resources | Does not turn the write into an atomic transaction |
| `reader.close()` | Releases reading resources | Does not change the encoding of the file already read |

You do not need to call `flush()` before `close()` in normal try-with-resources usage; `close()` completes the stream teardown. Only use `flush()` mid-stream when the stream must remain open while external readers need to see what has been written so far.

**Note:** `flush()` at the Java I/O layer does not replace disk durability mechanisms such as `FileChannel.force(...)` when the system requires strict storage durability.

### 6.3. Who Owns the Stream?

If the current method opens the `FileReader` or `FileWriter`, that method normally **owns** and closes the resource.

If a reader/writer is passed in from elsewhere, agree on whether the caller or callee is responsible for closing it. Closing a wrapper like `BufferedReader` also closes the underlying reader; for `BufferedWriter`, closing the wrapper closes the underlying `FileWriter` too:

````java
import java.io.BufferedWriter;
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;

try (BufferedWriter writer = new BufferedWriter(
        new FileWriter("report.txt", StandardCharsets.UTF_8))) {
    writer.write("Dòng 1");
    writer.newLine();
    writer.write("Dòng 2");
}
````

In this example, declaring only `BufferedWriter` as the resource is sufficient, because its `close()` closes the inner `FileWriter`.

## 7. Choosing Between FileReader/FileWriter and the Files API

On modern JDKs, `java.nio.file.Files` is often more convenient when working with `Path` objects.

| Need | Suitable Choice |
| --- | --- |
| Processing characters from a file in chunks | `FileReader(file, charset)` |
| Reading a text file line by line | `BufferedReader(new FileReader(file, charset))` or `Files.newBufferedReader(path, charset)` |
| Writing a moderate amount of text | `FileWriter(file, charset)` or `Files.writeString(path, text, charset)` |
| Writing many large lines | `BufferedWriter(new FileWriter(...))` or `Files.newBufferedWriter(path, charset)` |
| Opening a file with explicit `CREATE_NEW`, `APPEND`, `TRUNCATE_EXISTING` | `Files.newBufferedWriter(path, charset, OpenOption...)` |
| Handling binary bytes | `InputStream`, `OutputStream`, `Files` byte APIs |

### 7.1. Appending with `Files.newBufferedWriter`

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path log = Path.of("events.log");

try (var writer = Files.newBufferedWriter(
        log,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND)) {
    writer.write("Sự kiện mới");
    writer.newLine();
}
````

`CREATE` creates the file if it does not exist; `APPEND` writes at the end. When calling `Files.newBufferedWriter(path, charset)` **without options**, the default behavior is equivalent to `CREATE`, `TRUNCATE_EXISTING`, `WRITE`: an existing file is truncated before writing.

Do not combine `APPEND` with `TRUNCATE_EXISTING` on the same write stream; those options conflict.

### 7.2. Important Difference Regarding Default Charset

`Files.readString(path)`, `Files.writeString(path, text)`, `Files.newBufferedReader(path)`, and `Files.newBufferedWriter(path)` **default to UTF-8 by their own API contract**. They do not infer the charset from `Charset.defaultCharset()` like the `FileReader(file)` and `FileWriter(file)` constructors.

Even so, for files with a charset other than UTF-8, you must still pass the specific charset. And `Files.writeString` does not automatically append: to append, pass `StandardOpenOption.APPEND` along with the required open options.

### 7.3. Distinguishing Invalid-Byte Handling Strategies

Do not assume that all file-reading APIs share the same error-handling policy for invalid bytes. `Files.newBufferedReader(path, charset)` **throws `IOException`** when encountering malformed or unmappable byte sequences, whereas `FileReader(file, charset)` via `InputStreamReader` normally **replaces** invalid bytes with the default replacement character.

If strict input validation is required, pick a reporting API or configure `CharsetDecoder` with `CodingErrorAction.REPORT`:

````java
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("incoming.txt");
var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var reader = new InputStreamReader(
        Files.newInputStream(source), decoder)) {
    char[] buffer = new char[1024];
    while (reader.read(buffer) != -1) {
        // Process characters validated as UTF-8.
    }
}
````

Similarly, when writing must not lose characters due to an unrepresentable charset, consider `Files.newBufferedWriter(path, charset)` since it reports invalid encoding errors, or explicitly use a `CharsetEncoder` configured with `CodingErrorAction.REPORT`. For critical file reads/writes, design exception handling carefully and avoid leaving partially written files behind.

## 8. Common Errors and Real-World Scenarios

### Scenario A: Vietnamese file reads properly on this machine but breaks on another

````java
// Unpredictable if the program runs with different default charsets.
try (FileReader reader = new FileReader("catalog.txt")) {
    // ...
}

// Explicitly state the file's contract:
try (FileReader reader = new FileReader(
        "catalog.txt", StandardCharsets.UTF_8)) {
    // ...
}
````

If the file was actually created in Windows-1252 or another charset, do not blindly switch it to UTF-8. First verify the file's origin and the agreed format.

### Scenario B: Appending a line wipes out all old lines

````java
// Default open: truncates the old file.
new FileWriter("audit.log", StandardCharsets.UTF_8);

// Append open: preserves existing file content and appends bytes at the end.
new FileWriter("audit.log", StandardCharsets.UTF_8, true);
````

These lines only illustrate the **constructor difference**. In a real application, always wrap the writer in try-with-resources instead of leaving an object unclosed.

### Scenario C: After appending, lines run together or have the wrong charset

The cause may be that the original file did not end with a newline, the code did not write a separator, or the original file was encoded in another charset. Inspect the trailing bytes of the file and standardize the record format; toggling `append` randomly will not fix the root cause.

### Scenario D: `�` appears when reading without any error thrown

There may be invalid bytes for the chosen charset. When strict data validation is needed, use `Files.newBufferedReader(path, charset)` or a decoder with `CodingErrorAction.REPORT` to get an error instead of silent replacement.

### Scenario E: Partial write before an exception occurs

Normal file writing is not transactional. When replacing an important configuration file, consider **writing to a temporary file, verifying/closing it, and then replacing the target** using an appropriate filesystem move; atomic move has platform-specific support conditions. Do not treat `FileWriter` or `flush()` as guaranteeing all-or-nothing updates.

## 9. Checklist When Auditing Java 18+ Code

When reviewing text file read/write sites:

1. **Identify the data source**: who creates the file, which charset is specified, are there unconverted historical files?
2. **Check constructors**: do `FileReader(file)` and `FileWriter(file)` rely on the JVM default charset? If there is a charset contract, pass `StandardCharsets.UTF_8` or the appropriate charset.
3. **Check write mode**: is replacing the old file or appending intended? For append, define record boundaries and avoid mixing charsets.
4. **Check lifecycle**: are file writers/readers placed inside try-with-resources? Are any wrappers closed prematurely or any handles leaked?
5. **Error handling**: when opening, transcoding, flushing, or closing throws `IOException`, how should the application log or recover?
6. **Verify actual bytes**: compare UTF-8 output in hex rather than relying solely on terminal display. Test strings like `café`, `Tiếng Việt`, `🌍`.
7. **Check edge cases**: empty file, non-existent file, file missing a trailing newline, large files, non-UTF-8 charsets, and corrupted byte content.

### Minimal Test: Append Does Not Erase Existing Content

````java
import java.io.FileWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Files.createTempFile("append-check-", ".txt");
try {
    try (FileWriter writer = new FileWriter(file.toFile(), StandardCharsets.UTF_8)) {
        writer.write("dòng 1\n");
    }
    try (FileWriter writer = new FileWriter(file.toFile(), StandardCharsets.UTF_8, true)) {
        writer.write("dòng 2\n");
    }

    String actual = Files.readString(file, StandardCharsets.UTF_8);
    String expected = "dòng 1\ndòng 2\n";
    if (!expected.equals(actual)) {
        throw new AssertionError("Append must preserve previous lines");
    }
} finally {
    Files.deleteIfExists(file);
}
````

This test verifies both **append mode** and restored Unicode content, and does not depend on the JVM's default charset. In a real system, add tests for exception handling and log integrity if multiple processes write concurrently.

## 10. Common Misconceptions

- **"Java 18 uses UTF-8 by default, so the `Charset` parameter is unnecessary."** It is only true that standard configurations use UTF-8; external files or compatibility configurations may differ. Passing the charset per file format keeps behavior deterministic.
- **"`FileWriter(file, true)` means UTF-8 append."** False. This constructor still uses the JVM's default charset. For explicit UTF-8 append, use `FileWriter(file, StandardCharsets.UTF_8, true)`.
- **"Not calling `close()` is fine because `write()` was already called."** False. Buffered data may remain and the file handle may not be released.
- **"`flush()` is the same as `close()`."** False. `flush()` pushes buffered data while keeping the stream open; `close()` closes the resource.
- **"Append automatically writes a newline and guarantees atomicity per record."** False. You must handle delimiters yourself and coordinate multiple writers if needed.
- **"`FileReader` with UTF-8 not throwing an error means all bytes are valid."** False. Under a replacement policy, corrupted bytes may have been silently replaced.
- **"`Files.readString(path)` is the same as `FileReader(file)` regarding default charset."** False. `Files.readString(path)` has a UTF-8 contract, whereas `FileReader(file)` uses the JVM's default charset.

## 11. Official Documentation

- [JEP 400 — UTF-8 by Default (OpenJDK)](https://openjdk.org/jeps/400): default charset change from Java 18 and compatibility notes.
- [FileReader — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FileReader.html): constructors, charset selection, and reading behavior.
- [FileWriter — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/FileWriter.html): constructors supporting charset and append, exceptions when opening files.
- [Files — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `newBufferedReader`, `newBufferedWriter`, `readString`, `writeString`, and `OpenOption`s.
- [CharsetDecoder — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetDecoder.html) and [CharsetEncoder — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): error control in byte ↔ character conversion.
