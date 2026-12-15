# Buffered Text and Binary File I/O in Java 27

**File I/O (Input/Output)** is the process of reading data from files and writing data to files. In Java, data is typically handled in two ways: **text** (characters, lines, Unicode encoding) and **binary** (byte sequences, images, compressed archives, structured data formats). When performing many small operations on a file, **buffering** groups small reads/writes into more efficient I/O operations.

This article belongs to the **File and I/O** chapter in the **Java 27 and Related Topics** module. It uses current Java APIs—especially `java.nio.file.Path`, `Files`, `BufferedReader`, `BufferedWriter`, `BufferedInputStream`, `BufferedOutputStream`, `DataInputStream`, and `DataOutputStream`. It does not rely on legacy approaches as the primary choice and requires no preview features.

## 1. Learning Objectives

After studying this lesson, you will be able to:

- Distinguish text files, binary files, bytes, characters, and charsets.
- Use `Path` and `Files` instead of string concatenation for paths.
- Read and write UTF-8 text using `Files.newBufferedReader` and `Files.newBufferedWriter`.
- Read and write bytes in blocks using `BufferedInputStream` and `BufferedOutputStream`.
- Use `DataInputStream` and `DataOutputStream` for primitive values in custom binary formats.
- Close resources with **try-with-resources**, understand `flush()`, and handle `IOException`.
- Avoid common mistakes with buffering, encoding, EOF, overwriting files, and storing large data.
- Write complete Java examples to inspect text, copy files, and read/write binary records.

## 2. Text and Binary Are Not the Same Abstraction Layer

A file on a storage system is fundamentally a sequence of bytes. How an application **interprets** that byte sequence determines whether it is treated as text or binary.

| Aspect | Text | Binary |
|---|---|---|
| Application-level unit | Characters, strings, lines | Bytes or byte structures |
| Examples | `.txt`, `.csv`, `.json`, source code | Images, audio, archives, custom record formats |
| Convenient APIs | `Reader`, `Writer`, `BufferedReader` | `InputStream`, `OutputStream`, `DataInputStream` |
| Role of charset | Required when converting bytes to characters and vice versa | Does not encode characters automatically unless defined by the binary format |
| Line endings | Can be significant depending on format | Just bytes if defined as such by the format |
| Common bugs | Wrong UTF-8 decoding, lost line endings, unintended normalization | Short reads, wrong field order, wrong byte order |

For example, the string `"Chào"` consists of Unicode characters; its **byte** count in UTF-8 is not necessarily equal to the number of Java `char` units or the number of user-perceived characters. When reading text content, use a `Reader` and a charset. When preserving **exact bytes**, use an `InputStream`.

**Core principle:** do not read an image or ZIP file with `BufferedReader` and write it back with `BufferedWriter`. Decoding and re-encoding can alter bytes and corrupt the format. Conversely, when processing text, do not cast individual bytes into `char` without an explicit charset.

## 3. java.nio.file.Path and Files

`Path` represents a path in a file system; `Files` provides operations to open, read, write, copy, and manage files.

```java
import java.nio.file.Path;
import java.nio.file.Files;

Path directory = Path.of("data");
Path file = directory.resolve("notes.txt");

Files.createDirectories(directory);
```

In this example:

- `Path.of("data")` creates a relative path object without creating a directory on disk.
- `resolve("notes.txt")` appends a path component using `Path` rules.
- `Files.createDirectories(directory)` creates the directory if it does not exist, and does not fail merely because the directory already exists.

### 3.1. Relative and Absolute Paths

```java
Path relative = Path.of("data", "notes.txt");
Path absolute = relative.toAbsolutePath();

System.out.println(relative);
System.out.println(absolute);
```

A relative path is resolved against the process working directory and the file system provider. Do not assume a program always runs from the same directory when deployed in an IDE, container, or server.

`Path` abstracts how paths are represented on each operating system. Avoid manually joining path components with `"/"` or `"\\"` without control.

### 3.2. Opening Files According to Intent

**Reading** an existing file is different from **creating** or **overwriting** one:

| Need | Common API / option |
|---|---|
| Read UTF-8 text line by line | `Files.newBufferedReader(path, UTF_8)` |
| Write text, create new or overwrite | `Files.newBufferedWriter(path, UTF_8)` |
| Append to end of file | `CREATE` and `APPEND` |
| Create only if absent | `CREATE_NEW` |
| Read bytes via stream | `Files.newInputStream(path)` |
| Write bytes, create new or overwrite | `Files.newOutputStream(path)` |
| Direct copy | `Files.copy(source, target, ...)` |

When no options are passed, `Files.newBufferedWriter` and `Files.newOutputStream` create the file if needed and **truncate** any existing content before writing. If existing data must be preserved, explicitly choose `APPEND` or design another update strategy.

Do not rely on `Files.exists(path)` as a final permission or precondition check before opening: the file can change between the check and use. Open with the right options and handle the corresponding exceptions.

## 4. What Is Buffering and How Does It Help?

Imagine a program needing to write 100,000 small pieces into a file. If every small piece triggered a separate I/O operation across multiple layers, the system interaction cost could be substantial. Buffering maintains a temporary memory area:

```text
Writing:
  Program -> BufferedWriter/BufferedOutputStream
          -> in-memory buffer -> file/OS layer

Reading:
  File/OS layer -> in-memory buffer
                -> BufferedReader/BufferedInputStream
                -> Program
```

### 4.1. Write Buffer

When calling `write`:

1. Data can be placed into an in-memory buffer.
2. When the buffer fills up or is flushed/closed, pending data is passed down to the underlying stream/writer.
3. The underlying stream hands the data to the file system layer.

As a result, the program can call `write` many times for small chunks without each call corresponding to an independent physical write operation.

### 4.2. Read Buffer

When calling `read`:

1. If the buffer already holds data, the application receives data directly from the buffer.
2. When the buffer runs empty, it can be refilled from the source.
3. The program continues reading character by character, line by line, or block by block.

**Buffering does not change the meaning of data.** It only changes how and when data is transferred across layers.

### 4.3. What Buffering Does Not Guarantee

- It does not make the program automatically asynchronous.
- It does not guarantee every `write` call is immediately visible in the file to other processes.
- It does not guarantee data is durably persisted on the physical storage device when `flush` returns.
- It does not turn write operations into a transaction.
- It does not automatically resolve contention if multiple threads or processes modify the same file concurrently.
- It does not decode UTF-8 by itself: encoding belongs to `Reader`, `Writer`, and `Charset`.

`Files.newBufferedReader` and `Files.newBufferedWriter` **already return buffered objects**; there is no need to wrap another `BufferedReader` or `BufferedWriter` of the same kind just out of habit "for performance".

## 5. Reading UTF-8 Text with Files.newBufferedReader

Line-by-line reading example:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class ReadTextExample {
    static void showFile(Path file) throws IOException {
        try (BufferedReader reader =
                Files.newBufferedReader(file, StandardCharsets.UTF_8)) {

            String line;
            while ((line = reader.readLine()) != null) {
                System.out.println(line);
            }
        }
    }
}
```

Explanation:

- `Files.newBufferedReader` opens a buffered reader for the file.
- `StandardCharsets.UTF_8` specifies how bytes are decoded into characters.
- `reader.readLine()` returns a line of text **without line-termination characters**.
- At end-of-file, `readLine()` returns `null`.
- The `try-with-resources` block calls `close()` upon exiting the block, even if an exception occurs.

### 5.1. EOF Is Different from an Empty Line

A file can contain a valid blank line. In that case, `readLine()` returns `""`, not `null`.

Wrong:

```java
// Wrong: stops immediately upon encountering a blank line.
// while (!(line = reader.readLine()).isEmpty()) {
//     ...
// }
```

Right:

```java
String line;
while ((line = reader.readLine()) != null) {
    // line may be "", yet it is still a valid line of data.
}
```

Therefore, **EOF** is the `null` condition, not an empty string.

### 5.2. Which Line Endings Does readLine Handle?

`BufferedReader.readLine()` recognizes common line terminators such as LF (`\n`), CR (`\r`), or CRLF (`\r\n`). The returned string strips the line terminator.

Consequence: reading with `readLine()` and writing back with `newLine()` can **normalize line endings** to the current environment. If you need an exact byte-for-byte copy or must preserve original line endings, use a byte stream or a reading mechanism that does not discard line-ending information.

### 5.3. Do Not Use ready() to Detect End of File

`BufferedReader.ready()` tells whether a read call can proceed without blocking per its contract; **it is not an EOF check**.

Do not use:

```java
// Avoid:
// while (reader.ready()) {
//     ...
// }
```

Read until EOF using `readLine() != null` or `read(...) != -1` depending on the data type.

### 5.4. Files with Extremely Long Lines

Buffering makes line-based reading convenient, but each `readLine()` call must construct a `String` for the entire line. If an untrusted source contains a single line hundreds of MBs long, calling `readLine()` can still consume massive memory.

When resource limits are needed, enforce file size limits, line length limits, or use a streaming parser designed for large inputs.

## 6. Writing UTF-8 Text with Files.newBufferedWriter

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

class WriteTextExample {
    static void write(Path file) throws IOException {
        try (BufferedWriter writer =
                Files.newBufferedWriter(file, StandardCharsets.UTF_8)) {

            writer.write("First line");
            writer.newLine();
            writer.write("Second line");
            writer.newLine();
        }
    }
}
```

`writer.write(...)` sends characters through a buffered, encoding writer; `newLine()` writes the system-defined line separator. When `try` ends, the writer is closed and any remaining buffered data is flushed down to the underlying writer/stream.

If a **data format mandates LF** on all operating systems (for example, a specific protocol), replace `newLine()` with `write("\n")` per that format's contract. Do not assume `newLine()` is always `\n` in every environment.

### 6.1. Overwriting, Appending, and Creating New

Common `StandardOpenOption` choices:

```java
import static java.nio.file.StandardOpenOption.*;

// Create if absent; overwrite existing content.
try (var writer = Files.newBufferedWriter(
        file, StandardCharsets.UTF_8,
        CREATE, TRUNCATE_EXISTING, WRITE)) {
    writer.write("New content");
}

// Create if absent; append to the end.
try (var writer = Files.newBufferedWriter(
        file, StandardCharsets.UTF_8,
        CREATE, APPEND)) {
    writer.write("Appended line");
    writer.newLine();
}

// Prevent accidentally overwriting an existing file.
try (var writer = Files.newBufferedWriter(
        file, StandardCharsets.UTF_8,
        CREATE_NEW, WRITE)) {
    writer.write("New file");
}
```

These three snippets are **separate choices** and should not be run sequentially on the same file to simulate a single operation: the `CREATE_NEW` snippet will fail if the file already exists.

- `TRUNCATE_EXISTING` discards previous content when opened for writing.
- `APPEND` writes at the end of the file, though when multiple processes append concurrently, atomicity depends on the filesystem/provider.
- `CREATE_NEW` is for cases where the file must not already exist, avoiding a race between existence checks and file creation.
- Do not arbitrarily combine `APPEND` with `TRUNCATE_EXISTING`: these two meanings conflict and the combination may be rejected.

### 6.2. A Note on BOM

UTF-8 does not require a **byte order mark (BOM)**. Files written by `Files.newBufferedWriter(..., UTF_8)` do not need a BOM inserted for UTF-8 encoding to work.

If an input has a BOM, the reading layer may include `U+FEFF` at the beginning of the content depending on how it is decoded and processed. If data flows across multiple systems, define an explicit BOM policy and test it rather than blindly stripping the first character of every file.

## 7. Complete Example: Creating, Writing, and Reading a Text File

Create `BufferedTextDemo.java`:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

public class BufferedTextDemo {

    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("java-text-demo-");
        Path file = directory.resolve("notes.txt");

        try {
            List<String> lines = List.of(
                    "Hello Java 27",
                    "",
                    "This is a buffered I/O example",
                    "Last line"
            );

            try (BufferedWriter writer = Files.newBufferedWriter(
                    file,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {

                for (String line : lines) {
                    writer.write(line);
                    writer.newLine();
                }
            }

            try (BufferedReader reader = Files.newBufferedReader(
                    file, StandardCharsets.UTF_8)) {

                String line;
                int lineNumber = 0;

                while ((line = reader.readLine()) != null) {
                    lineNumber++;
                    System.out.printf("%d: [%s]%n", lineNumber, line);
                }
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

Compile and run:

```bash
javac BufferedTextDemo.java
java BufferedTextDemo
```

Expected output:

```text
1: [Hello Java 27]
2: []
3: [This is a buffered I/O example]
4: [Last line]
```

**Points to observe:**

1. `Files.createTempDirectory` creates a fresh demo directory, avoiding overwriting existing data.
2. `CREATE_NEW` creates `notes.txt` only if it does not already exist.
3. `try-with-resources` closes the writer before the reader begins reading.
4. The blank line is still printed as `[]` and is not mistaken for EOF.
5. The `finally` block deletes the demo file/directory. This is a learning example; real applications need their own data retention policies.

In a real program, a deletion failure in `finally` is also an `IOException` that must be handled according to business goals. For important data, do not automatically delete a file after writing it successfully.

## 8. Files.readString/writeString and Files.lines: Choosing the Right Case

Alongside buffered readers/writers, `Files` offers shorter APIs:

```java
Path file = Path.of("data", "message.txt");

// When content is small and fits comfortably in memory:
Files.writeString(file, "Hello\n", StandardCharsets.UTF_8);
String content = Files.readString(file, StandardCharsets.UTF_8);
```

`Files.readString` is convenient for small files, but it reads the entire content into a `String`. `Files.readAllLines` likewise loads all lines into memory. When content is large, process line by line or block by block.

### 8.1. Files.lines Is a Stream That Must Be Closed

```java
import java.util.stream.Stream;

try (Stream<String> lines =
        Files.lines(file, StandardCharsets.UTF_8)) {

    long nonBlankCount = lines.filter(line -> !line.isBlank())
            .count();

    System.out.println(nonBlankCount);
}
```

`Files.lines` returns a `Stream<String>` backed by the file resource, so the stream must be closed with `try-with-resources`. An I/O error occurring while actually traversing lines may be reported via `UncheckedIOException` during stream execution.

### 8.2. Quick API Selection

| Goal | Choice |
|---|---|
| Small text configuration file | `Files.readString` |
| One-shot small text write | `Files.writeString` |
| Line-by-line traversal with loop logic and specific error handling | `Files.newBufferedReader` |
| Pipeline-style line processing | `Files.lines` with try-with-resources |
| Writing multiple lines as data is generated | `Files.newBufferedWriter` |
| Preserving exact bytes of a file | `Files.copy` or byte streams |

## 9. InputStream and OutputStream for Binary Data

`InputStream` reads bytes; `OutputStream` writes bytes. They do not assume a charset; the bytes might be image content, compressed data, a binary protocol, or undecoded text.

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("data", "source.bin");
Path target = Path.of("data", "copy.bin");

try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    // Read/write individual bytes or blocks here.
}
```

At the byte stream level:

- `read()` returns a byte value as an `int` in the range 0..255, or `-1` at EOF.
- `read(byte[])` returns the **actual number of bytes read** in that call, or `-1` at EOF.
- `write(int)` writes the low byte of the supplied value.
- `write(byte[], offset, length)` writes a slice of bytes according to offset and length.

### 9.1. Do Not Assume read(byte[]) Always Fills the Buffer

This is a common mistake:

```java
byte[] buffer = new byte[8192];

// Wrong if assuming every read returns all 8192 bytes:
int read = in.read(buffer);
// out.write(buffer); // Wrong: may write leftover bytes from the unread portion.
```

The right approach uses the **return value**:

```java
int count;
while ((count = in.read(buffer)) != -1) {
    out.write(buffer, 0, count);
}
```

The `count` value can be smaller than the array length, especially across many kinds of data sources. For `InputStream.read(byte[])` with a positive-length buffer, the EOF condition is `-1`; do not treat a fixed byte count as an end-of-stream signal.

## 10. BufferedInputStream and BufferedOutputStream

`BufferedInputStream`/`BufferedOutputStream` wrap another byte stream to add buffering:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;

try (InputStream in =
             new BufferedInputStream(Files.newInputStream(source));
     OutputStream out =
             new BufferedOutputStream(Files.newOutputStream(target))) {

    byte[] buffer = new byte[16 * 1024];
    int count;

    while ((count = in.read(buffer)) != -1) {
        out.write(buffer, 0, count);
    }
}
```

This is a **byte-preserving copy** flow: it does not decode to characters, so it works for many file formats.

### 10.1. Do You Need Both BufferedInputStream and a byte[] Array?

The two mechanisms serve different roles:

- `BufferedInputStream` manages a buffer between the I/O source and `read` calls.
- The `byte[] buffer` array is an **application**-managed staging area used to transfer data in blocks.

In a copy loop, reading in blocks already reduces small read calls; adding `BufferedInputStream` can help in some cases, though **it does not necessarily make copying faster**. Performance depends on source, target, provider, and block size.

When you simply need to copy a file, `Files.copy(source, target)` may be simpler and more appropriate than writing a manual loop. Choose manual streams when you need to count bytes, compute checksums, enforce limits, or transform each block.

### 10.2. Do Not Use available() as Total File Size

`InputStream.available()` is only an estimate of the number of bytes that can be read without blocking at the moment of the call per the stream contract. It is **not** the file size and not an EOF check.

Do not use:

```java
// Avoid:
// byte[] allBytes = new byte[in.available()];
```

If you need the file size, `Files.size(path)` can help for a `Path`, though that value can change if the file is modified concurrently and does not replace checking the actual number of bytes read.

## 11. Complete Example: Block-Based Binary File Copy

Create `BufferedCopyDemo.java`:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class BufferedCopyDemo {

    static long copy(Path source, Path target) throws IOException {
        long totalBytes = 0L;
        byte[] buffer = new byte[16 * 1024];

        try (InputStream in = new BufferedInputStream(
                    Files.newInputStream(source));
             OutputStream out = new BufferedOutputStream(
                    Files.newOutputStream(
                            target, StandardOpenOption.CREATE_NEW))) {

            int count;

            while ((count = in.read(buffer)) != -1) {
                out.write(buffer, 0, count);
                totalBytes = Math.addExact(totalBytes, count);
            }
        }

        return totalBytes;
    }

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            System.err.println(
                    "Usage: java BufferedCopyDemo <source> <target>");
            return;
        }

        Path source = Path.of(args[0]);
        Path target = Path.of(args[1]);

        long copied = copy(source, target);

        System.out.println("Copied bytes: " + copied);
    }
}
```

Compile and invoke with **two different paths**:

```bash
javac BufferedCopyDemo.java
java BufferedCopyDemo source.bin copy.bin
```

This example creates a new `copy.bin` without overwriting if the target already exists. `Copied bytes` equals the number of bytes actually transferred through the loop.

**Important note:** if an error occurs after the target has been created, the target file may contain only **partial data**. The demo does not include cleanup rules or transactional replacement. Production systems must decide whether to delete the failed file, write through a temp file and rename, or apply an appropriate recovery strategy. Never automatically treat the target file's existence as proof that copying succeeded.

### 11.1. If You Only Need to Copy, Use Files.copy

```java
import java.nio.file.StandardCopyOption;

Files.copy(
        source,
        target,
        StandardCopyOption.REPLACE_EXISTING
);
```

This expresses intent more directly and lets the provider handle the copy. However, atomicity or target cleanup on failure is not automatically guaranteed just by calling `Files.copy`. Do not pass `REPLACE_EXISTING` if overwriting is not intended.

## 12. DataInputStream and DataOutputStream: Storing Structured Data

When a binary format contains Java primitive fields, these two classes are useful:

- `DataOutputStream` provides `writeInt`, `writeLong`, `writeDouble`, `writeBoolean`, ...
- `DataInputStream` provides `readInt`, `readLong`, `readDouble`, `readBoolean`, ...

They are commonly combined with buffering:

```text
Write:
DataOutputStream
    -> BufferedOutputStream
        -> Files.newOutputStream(path)

Read:
DataInputStream
    -> BufferedInputStream
        -> Files.newInputStream(path)
```

### 12.1. Read Order Must Match Write Order

```java
// Write:
out.writeInt(42);
out.writeLong(150_000L);

// Corresponding read:
int id = in.readInt();
long amount = in.readLong();
```

If you call `readLong()` before `readInt()`, you will misinterpret the bytes across fields. This is not an error Java's generic type checking can prevent: the file format is a **contract between writer and reader**.

`DataInputStream` and `DataOutputStream` use the byte order defined for Java Data Streams (big-endian for supported multi-byte values). If you need to interoperate with an external little-endian format, use an API that supports specifying byte order, such as `ByteBuffer.order(ByteOrder.LITTLE_ENDIAN)`, or encode according to that format's specification.

### 12.2. EOFException When Reading Truncated Structures

`DataInputStream.readInt()` requires 4 full bytes to form an `int`; `readLong()` requires 8 full bytes. If the stream ends before enough bytes are available, they throw `EOFException`.

Do not pre-check with `available()` or assume that "because the file exists", the structure is complete. Validate headers, versions, and record counts, and handle unexpected EOF.

### 12.3. Why Are Magic Numbers and Versions Needed?

An application-defined binary format should typically include:

1. **Magic number**: a few leading bytes identifying the file type.
2. **Format version**: version number so the reader knows how to decode it.
3. **Count/length**: number of records or length of each section.
4. **Payload**: the actual data.
5. If needed: checksums, validation info, or other metadata.

A simple layout:

```text
Offset        Data                Size
0             MAGIC               4 bytes (int)
4             VERSION             4 bytes (int)
8             COUNT               4 bytes (int)
12            record[0].id        4 bytes (int)
16            record[0].amount    8 bytes (long)
28            record[1].id        4 bytes (int)
32            record[1].amount    8 bytes (long)
...
```

Note: record offsets depend on record count; the table illustrates the first 2 records in a format where each record is 12 bytes.

## 13. Complete Example: Reading and Writing Versioned Binary Records

Create `BufferedBinaryDemo.java`:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public class BufferedBinaryDemo {

    private static final int MAGIC = 0x4A444154; // "JDAT"
    private static final int VERSION = 1;
    private static final int MAX_RECORDS = 100_000;

    record Entry(int id, long amountVnd) {
        Entry {
            if (id <= 0 || amountVnd < 0) {
                throw new IllegalArgumentException("Invalid entry");
            }
        }
    }

    static void writeEntries(Path file, List<Entry> entries)
            throws IOException {
        if (entries.size() > MAX_RECORDS) {
            throw new IllegalArgumentException("Too many entries");
        }

        try (DataOutputStream out = new DataOutputStream(
                new BufferedOutputStream(Files.newOutputStream(file)))) {

            out.writeInt(MAGIC);
            out.writeInt(VERSION);
            out.writeInt(entries.size());

            for (Entry entry : entries) {
                out.writeInt(entry.id());
                out.writeLong(entry.amountVnd());
            }
        }
    }

    static List<Entry> readEntries(Path file) throws IOException {
        try (DataInputStream in = new DataInputStream(
                new BufferedInputStream(Files.newInputStream(file)))) {

            if (in.readInt() != MAGIC) {
                throw new IOException("Wrong file format");
            }

            if (in.readInt() != VERSION) {
                throw new IOException("Unsupported format version");
            }

            int count = in.readInt();

            if (count < 0 || count > MAX_RECORDS) {
                throw new IOException("Invalid record count");
            }

            List<Entry> result = new ArrayList<>(count);

            for (int i = 0; i < count; i++) {
                int id = in.readInt();
                long amount = in.readLong();

                try {
                    result.add(new Entry(id, amount));
                } catch (IllegalArgumentException ex) {
                    throw new IOException("Invalid record at index " + i, ex);
                }
            }

            if (in.read() != -1) {
                throw new IOException("Unexpected trailing data");
            }

            return List.copyOf(result);
        }
    }

    public static void main(String[] args) throws IOException {
        Path file = Files.createTempFile("java-binary-demo-", ".dat");

        try {
            List<Entry> entries = List.of(
                    new Entry(100, 120_000L),
                    new Entry(101, 350_000L)
            );

            writeEntries(file, entries);
            List<Entry> restored = readEntries(file);

            for (Entry entry : restored) {
                System.out.printf(
                        "id=%d, amount=%d%n",
                        entry.id(),
                        entry.amountVnd()
                );
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run:

```bash
javac BufferedBinaryDemo.java
java BufferedBinaryDemo
```

Output:

```text
id=100, amount=120000
id=101, amount=350000
```

### 13.1. Why Does the Program Validate Data?

- `MAGIC` rejects files in the wrong format.
- `VERSION` detects unsupported format versions.
- `MAX_RECORDS` prevents an unreasonable count from causing excessive memory allocation.
- The record constructor validates domain invariants.
- `readInt`/`readLong` fail when a record is truncated.
- Checking `in.read() != -1` rejects unexpected trailing bytes outside the version 1 format.

This alone is not enough for a comprehensive defense against malicious input: a production system may need file size limits, checksums, timeouts, and additional resource bounds.

### 13.2. Why Not Use Java Object Serialization?

For custom file formats, an explicitly versioned primitive structure is usually easier to maintain than tying data persistence to Java object representations. This lesson does not use native Java object serialization as the default approach; it is not an open data interchange format, and deserializing untrusted data carries serious security risks.

When exchanging data across multiple languages or platforms, consider formats with clear specifications and compatibility rules (such as JSON for text, or a schema-based binary format), rather than assuming the receiver understands Java's byte layout.

## 14. Text Inside Binary Formats

A binary record sometimes contains a user name or description. Two approaches should be distinguished:

1. `DataOutputStream.writeUTF` / `DataInputStream.readUTF` use **modified UTF-8** with a bounded length representation, specific to Java.
2. If you need **standard UTF-8** for cross-platform interoperability, define your own length field and write bytes produced via `StandardCharsets.UTF_8`.

**Do not treat `writeUTF` as writing a standard UTF-8 string** for non-Java applications to read without knowing the format.

### 14.1. Length-Prefixed UTF-8 Example

```java
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

static void writeUtf8(DataOutputStream out, String text)
        throws IOException {

    byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
    out.writeInt(bytes.length);
    out.write(bytes);
}

static String readUtf8(DataInputStream in, int maxBytes)
        throws IOException {

    int length = in.readInt();

    if (length < 0 || length > maxBytes) {
        throw new IOException("Invalid text length");
    }

    byte[] bytes = new byte[length];
    in.readFully(bytes);

    return new String(bytes, StandardCharsets.UTF_8);
}
```

These two methods are **snippets to place inside a class containing helper methods**. They do not form a standalone Java file on their own.

Workflow: write the **byte count** of the UTF-8 string, then write those bytes. When reading, validate `length` before allocating the array, then use `readFully` to read all required bytes.

### 14.2. When You Need to Detect Invalid UTF-8

`new String(bytes, StandardCharsets.UTF_8)` may replace invalid byte sequences with a replacement character according to its decoding rules. If the contract requires **reporting an error instead of silent replacement**, use `CharsetDecoder` with `CodingErrorAction.REPORT`:

```java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static String decodeUtf8Strict(byte[] data)
        throws java.nio.charset.CharacterCodingException {

    return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(data))
            .toString();
}
```

Here, binary data is validated at the boundary before being converted to text. Likewise, for data transferred between systems requiring high accuracy, define an explicit policy for handling unmappable characters.

## 15. flush(), close(), and Data Durability

### 15.1. What Does flush Mean?

Calling `flush()` on a buffered writer or buffered output stream requests pushing data still held in the buffer down to the underlying write layer.

```java
try (var writer = Files.newBufferedWriter(
        file, StandardCharsets.UTF_8)) {

    writer.write("Part of the data");
    writer.flush();

    writer.write(" and the rest");
}
```

`flush` can be useful when the underlying layer must receive data **before the writer is closed**, such as writing messages for a reader consuming an interactive stream.

### 15.2. What Does close Do?

`close()` releases I/O resources and handles buffered data according to the stream/writer contract. With `try-with-resources`, closing happens automatically even if code inside the block throws an exception.

**There is no need to call `flush()` right before `close()` just out of fear of losing data** if a successful `close` already fulfills flushing the buffer. However, errors during flush/close can still happen and must be handled.

### 15.3. flush Does Not Mean fsync

Data flushed out of Java's buffer is not necessarily persisted durably to the physical device. The operating system may still hold data in its page cache or other storage layers.

When strong storage durability is required, APIs such as `FileChannel.force(...)` can be considered within the provider's contract and limitations. Even then, directory metadata, power-loss scenarios, and filesystem behavior must be analyzed; do not promise that "flushed = impossible to lose data".

## 16. Try-with-resources and Stream Closing Order

A resource implementing `AutoCloseable` can be placed in `try-with-resources`:

```java
try (BufferedReader reader =
        Files.newBufferedReader(file, StandardCharsets.UTF_8)) {

    System.out.println(reader.readLine());
}
```

If multiple resources are declared in the same `try` statement, they are closed in the **reverse order** of declaration.

When wrapping an underlying stream inside an outer stream, you typically only need to manage the **outermost stream**:

```java
try (DataInputStream in = new DataInputStream(
        new BufferedInputStream(Files.newInputStream(file)))) {

    int value = in.readInt();
}
```

Closing `DataInputStream` also closes the wrapped stream underneath. This avoids leaking resources without manually closing each layer.

### 16.1. Exceptions During Closing

If code inside the `try` block throws an exception and `close()` also throws an exception, Java attaches the closing exception as a **suppressed exception** on the primary exception. When investigating I/O failures, inspect `getSuppressed()` as well if needed.

Do not ignore errors when closing a writer: some write errors only surface when the final buffered data is flushed out.

## 17. Exception Handling and File State After Errors

Common error groups:

| Situation | Possible exception | How to handle |
|---|---|---|
| Source file does not exist | `NoSuchFileException` | Check path/input and business policy |
| Missing access permission | `AccessDeniedException` or `IOException` depending on provider | Report error appropriately; do not attempt to bypass permissions |
| Out of storage space or corrupted I/O | `IOException` | Do not assume the result was completely written |
| Truncated binary data | `EOFException` | Report invalid file; optionally quarantine the file |
| File fails magic/version check | `IOException` explicitly thrown by application | Reject or apply a defined upgrade path |
| Target path exists with `CREATE_NEW` | `FileAlreadyExistsException` | Do not overwrite; choose a new name or ask for replacement permission |
| Bytes fail decoding policy | `CharacterCodingException` or related `IOException` | Reject or log encoding error |

Not all providers throw the exact same `IOException` subclass in every situation. Catching `IOException` at application boundaries is often appropriate, then distinguishing specific types if needed.

### 17.1. Do Not Stay Silent When Writing Fails

Avoid:

```java
// Avoid in important code:
// try (var writer = Files.newBufferedWriter(file, UTF_8)) {
//     writer.write(data);
// } catch (IOException ignored) {
//     // Error is swallowed and the caller thinks the write succeeded.
// }
```

Depending on business needs, propagate the error to the caller, log with appropriate context, or perform controlled recovery. Do not leak sensitive paths or content into public logs via error messages.

### 17.2. Write to a Temporary File Before Replacing Important Files

To reduce the risk of leaving a partially written target file:

1. Create a temporary file on the same filesystem or in the target directory.
2. Write all content and close the writer/stream.
3. If needed, verify content/size/checksum.
4. Attempt to replace the target file with an atomic move **if supported by the provider**.
5. Handle fallback and cleanup if atomic move is unavailable.

Java provides `Files.move` with `StandardCopyOption.ATOMIC_MOVE` and `REPLACE_EXISTING`. However, support, option combinations, and atomicity depend on the provider. If `ATOMIC_MOVE` is unsupported, `AtomicMoveNotSupportedException` may be thrown; fallback moves are not automatically atomic. A safe write strategy also needs to consider crash recovery and durability policies.

Do not open an important data file in truncate mode and merely hope that every write succeeds.

## 18. Performance, Buffer Size, and Memory Usage

Buffering usually helps when an application performs many small I/O operations, but performance also depends on:

- Storage device speed or data source speed.
- Filesystem, network, OS caching, and provider behavior.
- Size of each read/write and total volume.
- Cost of charset conversion, record parsing, or compression/decompression.
- Computation and synchronization overhead across threads.

### 18.1. Choosing Buffer Size

Copy array example:

```java
byte[] buffer = new byte[16 * 1024];
```

`16 KiB` is an illustrative starting point, not the best size for every system. Do not assume Java uses the exact same default buffer size across all APIs and versions.

For especially large or performance-sensitive operations, measure on realistic workloads and compare with `Files.copy` or other suitable I/O APIs.

### 18.2. Avoid Loading Entire Large Files into RAM

`Files.readAllBytes`, `Files.readString`, and `Files.readAllLines` are convenient, but memory grows with content size. For large files or user-supplied files, prefer line-based or block-based reading with resource limits.

### 18.3. Adding More Buffers Is Not Always Better

`Files.newBufferedReader` and `Files.newBufferedWriter` already provide buffering. Wrapping another layer of the same type can complicate the system without improving speed. Likewise, block reads through `Files.newInputStream` with a byte array can already be efficient without wrapping `BufferedInputStream`.

**Measuring and choosing a clear structure** matters more than stacking every `Buffered...` class by default.

## 19. Security When Reading and Writing Files

File I/O is not just about performance. For paths from requests, uploads, or external configuration, security must be designed in:

### 19.1. Do Not Trust Client-Supplied Paths

Do not concatenate a user-submitted file name directly onto a storage directory and allow arbitrary access:

```java
// Unsafe sketch if fileName is untrusted:
// Path target = uploadDir.resolve(fileName);
```

Components such as `..`, absolute paths, or *symbolic links* can cause access outside the allowed scope.

Validate filename policies, apply appropriate normalize/resolve checks, enforce permissions, check symlinks, and account for path changes between check and open. Simply comparing strings after `normalize()` is not enough for every threat model.

### 19.2. Limit Size and Record Counts

Reading length/count values from an untrusted binary file without checking can cause the program to allocate huge memory or spin for a long time. Before allocating or looping, validate bounds and check size multiplications to prevent integer overflow.

### 19.3. Do Not Treat Buffering as Concurrency Control

Two tasks writing to the same file can overwrite data or leave inconsistent content. If multiple writers exist, you need locking policies, versioning, or safe storage structures. Buffering does not create transactions and does not provide file locking.

### 19.4. Do Not Infer Data Safety from File Extensions

A file named `report.txt` can still contain invalid bytes or be huge. A file named `image.png` might not be a PNG image. When format correctness matters, inspect headers, parsers, or appropriate validators.

## 20. Quick API Selection Table

| Need | Recommended API | Reason |
|---|---|---|
| Read large text file line by line | `Files.newBufferedReader` | Easy loop/EOF control, line-level memory |
| Write text across multiple writes | `Files.newBufferedWriter` | Explicit charset and built-in buffering |
| Read small text completely | `Files.readString` | Concise when size is controlled |
| Write small text once | `Files.writeString` | Minimal boilerplate |
| Process lines in a pipeline | `Files.lines` | Uses Stream; remember to close |
| Byte-exact copy from Path to Path | `Files.copy` | Direct expression of intent |
| Stream copy with checksum calculation | `BufferedInputStream` / `BufferedOutputStream` or block loop | Control over each block |
| Read/write primitives in custom format | `DataInputStream` / `DataOutputStream` with buffering | Explicit field order |
| Write UTF-8 strings in cross-platform binary files | `StandardCharsets.UTF_8` + length-prefixed bytes | Standard encoding and explicit size |
| Special durability requirements | Combine I/O, `FileChannel.force`, move, and filesystem policy | `flush` does not guarantee durability |

**Selection rule:** prefer the highest-level API that accurately describes the task; drop to lower-level APIs only when you need control over byte layout, streaming, or recovery mechanisms.

## 21. Common Mistakes

| Mistake | Problem | How to avoid |
|---|---|---|
| Not specifying charset | Risk of context-dependent encoding / unclear format | Use `StandardCharsets.UTF_8` explicitly |
| Reading image files with `Reader` | Bytes may be decoded/re-encoded incorrectly | Use byte streams |
| Using `readLine().isEmpty()` as EOF | Stops on blank lines, risks NPE | Use `readLine() != null` |
| Using `ready()` to detect EOF | `ready` is not an EOF flag | Check `read` return value |
| Writing full buffer after a short read | Writes garbage or stale bytes | `out.write(buffer, 0, count)` |
| Assuming `read(byte[])` fills the array | Many sources return fewer bytes | Loop until EOF or use `readFully` |
| Using `available()` as file size | Not total byte count | Use `Files.size` when appropriate or stream |
| Forgetting to close reader/writer | Resource leak, data left in buffer | `try-with-resources` |
| Treating `flush` as durable persistence | OS and storage still have caches | Design durability per requirements |
| Opening critical files in truncate mode carelessly | Old content lost on write failure | Use temp/atomic move or safe update flow |
| Using `writeUTF` as standard UTF-8 | Modified UTF-8 is a custom format | Write UTF-8 bytes + explicit length |
| Reading binary fields out of order | Bytes are misinterpreted | Use a versioned/schema-defined format |
| Allocating based on unchecked count | Risk of OOM/DoS | Validate upfront and enforce resource limits |
| Reading large files with `readAllBytes` | Memory grows with file size | Stream in blocks |
| Stacking unnecessary Buffered layers | Added complexity, no guaranteed speedup | Know which APIs already buffer |
| Assuming `Files.copy` is always atomic | Copy can leave partial target on error | Design recovery |
| Ignoring exceptions on close | Can hide delayed write errors | Monitor flush/close errors |
| Accepting untrusted paths | Path traversal / symlink race | Validate at boundaries and enforce access permissions |

## 22. Practice Exercises

### Exercise 1. Writing and Reading UTF-8 Text

Create `students.txt` containing three lines of Vietnamese text and one blank line. Use `Files.newBufferedWriter` to write and `Files.newBufferedReader` to read. Print line numbers while demonstrating that the blank line is not EOF.

### Exercise 2. Appending to a File

Write a method `appendLog(Path file, String message)` using `CREATE`, `APPEND`, and UTF-8. Contrast the result of calling this method twice against opening a default writer twice. Why is a coordination policy needed when multiple processes append logs?

### Exercise 3. Binary File Copy

Write `copy(Path source, Path target)` reading with an 8192-byte array. Always use the byte count returned by `read`. Test with files of size 1 byte, 8192 bytes, and 8193 bytes. Compare the result with `Files.copy`.

### Exercise 4. Counting Bytes and Size Limits

Extend the copy loop: stop and throw an error if total bytes exceed a configurable limit, such as 10 MiB. Use `Math.addExact` or check for overflow before adding; decide how to handle the target file if stopped halfway.

### Exercise 5. Writing Binary Data

Design a format containing magic, version, count, and a list of `SensorReading(int sensorId, long timestamp, double value)` records. Use buffered `DataOutputStream` and `DataInputStream`. Validate count and handle truncated files.

### Exercise 6. Handling File Versions

Bump the version in Exercise 5 from 1 to 2. Design version-aware reading code: reject unsupported versions or provide a controlled migration function. Explain why a version 2 file must never be read as if it were version 1.

### Exercise 7. Comparing readString and Buffered Reader

Create a large text file and test both `Files.readString` and `Files.newBufferedReader`. Explain the structural difference in memory usage. When timing them yourself, control warm-up, environment, and number of trials.

### Exercise 8. UTF-8 Strings in Binary Files

Write `writeUtf8` and `readUtf8` with an `int` length prefix and a maximum limit of 4096 bytes. Test strings with Vietnamese diacritics, emojis, and an empty string. Explain why `String.length()` is not the UTF-8 byte count.

### Exercise 9. Write Failures

Simulate a target write failure or source read failure. Identify what state the target file might be left in and propose a strategy using a temporary file to avoid publishing incomplete data.

### Exercise 10. API Selection

Choose the appropriate API for four tasks: reading a 2 KiB configuration file; processing a multi-GB log file line by line; copying a 20 MB image unchanged; storing 50,000 versioned binary records. Explain your reasoning, resource-closing requirements, and risks to control.

## 23. Summary

In Java 27, **buffered text I/O** typically starts with `Files.newBufferedReader` and `Files.newBufferedWriter` alongside an explicit charset such as `StandardCharsets.UTF_8`. Use `readLine() != null` for EOF, remembering that `readLine` strips line terminators and `newLine` can depend on the operating system.

For **binary data**, `InputStream` and `OutputStream` preserve raw bytes. `BufferedInputStream` and `BufferedOutputStream` batch small operations; when reading blocks, always use the actual byte count returned. `DataInputStream` and `DataOutputStream` are helpful for laying out primitive values, but the designer must manage field order, version, count, EOF, and encoding rules.

**Try-with-resources** closes streams safely, while `flush` only pushes data to the underlying layer without guaranteeing durability. When working with large files or untrusted inputs, read line by line or block by block, validate sizes and formats, control paths, and plan how to handle partially written files on error.

## References

- [Java SE 27 API — java.nio.file.Files](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 27 API — java.nio.file.Path](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/Path.html)
- [Java SE 27 API — java.io.BufferedReader](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/BufferedReader.html)
- [Java SE 27 API — java.io.BufferedWriter](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/BufferedWriter.html)
- [Java SE 27 API — java.io.BufferedInputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/BufferedInputStream.html)
- [Java SE 27 API — java.io.BufferedOutputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/BufferedOutputStream.html)
- [Java SE 27 API — java.io.DataInputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/DataInputStream.html)
- [Java SE 27 API — java.io.DataOutputStream](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/DataOutputStream.html)
- [Java SE 27 API — java.nio.charset.StandardCharsets](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE 27 API — java.nio.file.StandardOpenOption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/file/StandardOpenOption.html)
