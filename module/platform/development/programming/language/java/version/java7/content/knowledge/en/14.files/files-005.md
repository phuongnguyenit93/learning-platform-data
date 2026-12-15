# Opening InputStream, OutputStream, Reader, and Writer with `java.nio.file.Files`

## 1. Problem and Objectives

When working with files in Java, you need to choose the right **data representation** and **file open mode**. A PNG image, a ZIP archive, or binary data must be read/written as **bytes**. Vietnamese text must be converted between **bytes and characters** using an **explicit charset**, typically UTF-8. If a file is opened for writing in the wrong mode, existing data can be erased right at open time, even before the program calls `write()`.

Since **Java 7**, the `java.nio.file.Files` class provides four core methods:

~~~java
Files.newInputStream(path, options);
Files.newOutputStream(path, options);
Files.newBufferedReader(path, charset);
Files.newBufferedWriter(path, charset, options);
~~~

These are **illustrative call signatures**, not a standalone program: `path` is a `java.nio.file.Path`, `charset` is a `java.nio.charset.Charset`, and `options` is a list of `OpenOption` values if needed. For simple cases, the `options` parameter can be omitted to use default modes. For Reader/Writer, **Java 8** also added overloads without a charset parameter, defaulting to UTF-8 per API contract. Examples in this lesson use Java 17+ while explaining only mechanisms that remain currently applicable.

After this lesson, you will be able to:

1. Choose **InputStream/OutputStream** for bytes and **BufferedReader/BufferedWriter** for text; never confuse the two layers.
2. Understand default read/write open behavior, especially **CREATE + TRUNCATE_EXISTING + WRITE** when omitting options on `OutputStream`/`BufferedWriter`.
3. Use `StandardOpenOption.CREATE_NEW`, `APPEND`, `CREATE`, `TRUNCATE_EXISTING`, and `READ/WRITE` with their exact semantics, without accidental overwrites.
4. Use **try-with-resources** (available since Java 7) to close streams, readers, and writers even when errors occur.
5. Use `StandardCharsets.UTF_8` when reading/writing Vietnamese text, recognize encoding errors, and distinguish Reader/Writer from raw byte tools.
6. Read/write via buffers to handle large files without loading the whole file into memory.
7. Handle missing files, missing parent directories, path issues, and access-permission errors.
8. Understand how to compose `InputStreamReader`/`OutputStreamWriter` when converting a byte stream to a character stream.
9. Predict exact stdout in the compiled/executed Java 17+ examples and apply the checklist to production code.

**Overarching principle:** Choose the right **bytes vs. text**, the right **charset**, the right **open options**, and **close resources** on time. Do not treat all methods as interchangeable merely because they return a "stream".

## 2. Four Methods Corresponding to Four Purposes

| API | Return Type | Data Worked With | Buffered by Default? | Common Mode |
| --- | --- | --- | --- | --- |
| `Files.newInputStream(Path, OpenOption...)` | `InputStream` | Input **bytes** | **No**, per Javadoc; wrap if buffering is needed | Read file from the start |
| `Files.newOutputStream(Path, OpenOption...)` | `OutputStream` | Output **bytes** | **No**, per Javadoc | Create/overwrite file, append |
| `Files.newBufferedReader(Path, Charset)` | `BufferedReader` | **Characters/text** | **Yes**, character read buffer | Read UTF-8 line by line |
| `Files.newBufferedWriter(Path, Charset, OpenOption...)` | `BufferedWriter` | **Characters/text** | **Yes**, character write buffer | Write UTF-8 text file |

### 2.1. Byte Streams and Character Streams

- `InputStream.read()` returns an **int** representing a byte value `0..255`, or **`-1`** at end of data. Do not treat `0xFF` (255) as an end marker.
- `OutputStream.write(int)` writes the **low 8 bits** of the integer to the stream; `write(byte[])` writes a byte sequence.
- `Reader.read()` returns a **UTF-16 code unit** as an `int`, or `-1` at end of characters. It does **not directly** promise to return a complete Unicode code point for supplementary characters needing a surrogate pair.
- `Writer.write(...)` accepts characters/strings; the underlying charset converter **encodes** them into bytes to write to the file.
- `BufferedReader.readLine()` reads a logical line and **strips the line terminator**; if at EOF with no data left to read, it returns **`null`**.
- `BufferedWriter.write(...)` **does not add a newline automatically**. Call `newLine()` when you want the platform separator, or write `'\n'` when a format strictly requires LF.

For example, `.png` images, `.zip` files, digital signatures, or byte-verified fixtures: use `InputStream`/`OutputStream`. UTF-8 text needing line-by-line reads or String writes: use `BufferedReader`/`BufferedWriter`. **A filename extension alone is not enough to decide** if the actual content does not match that assumption.

### 2.2. Opening by `Path`

`Files` accepts a `Path`, instead of requiring you to concatenate path strings:

~~~java
Path root = Path.of("data");
Path target = root.resolve("notes.txt");
~~~

This snippet is inside a method with `import java.nio.file.Path;`. `Path.of` is a Java 11+ API; targeting Java 7 can use `Paths.get("data", "notes.txt")`. Do not hardcode `"\\"` for Windows or `"/"` for Unix unnecessarily. Let `resolve` rely on the filesystem provider to handle path syntax.

**A file is an external resource:** A syntactically valid path does not guarantee the file exists, is permitted to open, will not be replaced mid-operation, or has enough disk space. Opening/reading/writing can throw `IOException`. Therefore, all sample file-handling programs use `throws Exception` in `main` for clarity, whereas production code should handle or propagate errors per application-layer contracts.

## 3. Opening `InputStream` — Reading Bytes Without Auto-Decoding Text

Typical usage:

~~~java
try (InputStream in = Files.newInputStream(path)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = in.read(buffer)) != -1) {
        // Process only buffer[0..count), not the full buffer.length.
    }
}
~~~

This snippet is inside a method with `Path path` and imports for `Files`/`InputStream`. `read(buffer)` returns the actual number of bytes read, not necessarily equal to the buffer size; `-1` marks EOF. When reading chunks, always use exact **`count`** for that read.

Per the current Javadoc for `Files.newInputStream`:

- Default when no options are passed is **`READ`**.
- Reading starts **at the beginning of the file**.
- The returned stream is **unbuffered** and is not required to support `mark()`/`reset()`.
- The API specifies the stream is safe for concurrent access from multiple threads, but that **does not mean** each thread gets an independent read position. Multiple threads reading the same stream still share read state; if each task needs to read the whole file from the start, open separate streams.
- To optimize many small reads, you can wrap with `BufferedInputStream`, though with reasonably sized block `read(byte[])` calls, an extra buffer wrapper need not be added mechanically.
- Opening can fail due to missing files or denied permissions, depending on the filesystem.

### 3.1. Java 17+ Program: Distinguishing Byte `0xFF` from EOF `-1`

Create file `BinaryOpenDemo.java`:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class BinaryOpenDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("binary-demo-", ".bin");
        byte[] payload = {0, 65, (byte) 0xFF, 10};

        try {
            try (OutputStream out = Files.newOutputStream(file)) {
                out.write(payload);
            }

            ByteArrayOutputStream data = new ByteArrayOutputStream();
            try (InputStream in = Files.newInputStream(file)) {
                byte[] buffer = new byte[2];
                int count;
                while ((count = in.read(buffer)) != -1) {
                    data.write(buffer, 0, count);
                }
            }

            byte[] restored = data.toByteArray();
            System.out.println("sameBytes=" +
                    Arrays.equals(payload, restored));
            System.out.println("byteCount=" + restored.length);
            System.out.println("unsignedFF=" + (restored[2] & 0xFF));

            try (InputStream in = Files.newInputStream(file)) {
                while (in.read() != -1) { }
                System.out.println("eof=" + in.read());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 --release 17 BinaryOpenDemo.java
java BinaryOpenDemo
~~~

Verified stdout:

~~~text
sameBytes=true
byteCount=4
unsignedFF=255
eof=-1
~~~

**Explanation:**

1. `newOutputStream(file)` writes the exact four bytes, including `(byte)0xFF`, which looks like `-1` when viewed as a signed Java `byte`.
2. `InputStream.read()` still distinguishes **byte 0xFF returning int 255** from **EOF returning int -1**.
3. `read(buffer)` does not guarantee filling the buffer in a single call; the loop accumulates exact `count` bytes.
4. Compare bytes with `Arrays.equals`; **never** force a binary file into a `String` for comparison.
5. `ByteArrayOutputStream` is illustrative for **very small files** only; when handling large files, stream buffers directly to the destination rather than holding the whole file in RAM.
6. The try-with-resources block closes `OutputStream` **before** opening `InputStream` to read data after writing completes.

Source: [Files.newInputStream Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newInputStream(java.nio.file.Path,java.nio.file.OpenOption...)) and [InputStream Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStream.html).

## 4. Opening `OutputStream` — Writing Bytes and Watching Out for Overwrites

Syntax:

~~~java
try (OutputStream out = Files.newOutputStream(path)) {
    out.write(bytes);
}
~~~

This is an illustrative snippet requiring `path`, `bytes`, and appropriate imports. When **no options are supplied**, `Files.newOutputStream(path)` behaves as if passed:

~~~java
StandardOpenOption.CREATE
StandardOpenOption.TRUNCATE_EXISTING
StandardOpenOption.WRITE
~~~

These three lines are **three option names**, not a standalone Java program.

Meaning:

- **CREATE:** if the file does not exist, create it; if it already exists, open the existing file.
- **TRUNCATE_EXISTING:** if the regular file already exists and is opened for writing, truncate it to **0 bytes immediately upon opening**.
- **WRITE:** open for writing.

**Crucial consequence:** If a file already contains data, merely calling `Files.newOutputStream(path)` can **erase old content** before the first `write` call even happens. `newBufferedWriter` with a charset and no options has the same default.

Therefore, never use the default no-options method to "add a few bytes at the end of the file" when the goal is appending. Pass `APPEND`, and consider `CREATE` if a new file should be created when absent.

The `OutputStream` opened by `Files` is also **unbuffered**; you can wrap it in `BufferedOutputStream` to reduce small write calls. When using a wrapper, let try-with-resources close the outer wrapper so it flushes and closes the underlying stream, rather than closing only the underlying stream and leaving buffered writer/stream data unsent.

### 4.1. What Do `flush()` and `close()` Mean?

- For `BufferedWriter` or `BufferedOutputStream`, `flush()` pushes buffered data down to the underlying layer.
- `close()` releases resources; for buffered writers/streams, closing also flushes remaining buffered data and **can throw IOException**.
- Flushing/closing does not automatically mean data is **durable** on the storage device under all conditions. If the product requires power-loss guarantees, design data/metadata sync policies suited to the filesystem and APIs.
- Never assume `close()` can never fail just because every preceding `write()` call succeeded.

## 5. Opening `BufferedReader` — Reading Text with an Explicit Charset

Use when you want **characters or lines**, not bytes. Java 17+ pattern:

~~~java
try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Each line does not contain line termination characters.
    }
}
~~~

This is an illustrative snippet with `Path path`, and imports for `BufferedReader`, `Files`, and `StandardCharsets`.

- `newBufferedReader` returns a **`BufferedReader`** that already has a character read buffer; no need to wrap it in another `BufferedReader` just to iterate lines.
- `StandardCharsets.UTF_8` specifies how file bytes map to Unicode characters.
- `readLine()` recognizes CR, LF, and CRLF as line terminators, yet **does not include the separator** in the returned line string.
- At EOF, `readLine()` returns **`null`**. A valid empty line returns **`""`**, distinct from `null`.
- If file bytes are invalid for the charset, reading can throw `IOException` (typically `MalformedInputException`); do not believe that `newBufferedReader` succeeding means the entire file decodes cleanly.
- `Reader.read()` returns code units, and does not promise each call returns a complete non-BMP Unicode code point.

**Version difference:** In Java 7, use the `Files.newBufferedReader(Path, Charset)` overload. Since Java 8, `Files.newBufferedReader(Path)` exists using UTF-8 by default per API contract; new code can still pass `StandardCharsets.UTF_8` to make the format explicit.

## 6. Opening `BufferedWriter` — Writing Text Without Confusing It with OutputStream

Pattern:

~~~java
try (BufferedWriter writer =
             Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    writer.write("Xin chào");
    writer.write('\n');
}
~~~

This snippet is inside a method with `path` declared. `BufferedWriter` writes characters, converting them to bytes in UTF-8 via an encoder.

- `write("...")` does **not** add a newline automatically.
- `writer.newLine()` adds the **system line separator**. For files with a strict LF format requirement, write `'\n'` explicitly instead of relying on `newLine()`.
- The buffer can hold text in RAM before passing it to the file; encoding/I/O errors can appear on `write`, `flush`, or `close`.
- `newBufferedWriter(path, UTF_8)` defaults to **CREATE, TRUNCATE_EXISTING, WRITE**, just like `newOutputStream(path)`.
- Java 8+ adds `Files.newBufferedWriter(path, options...)` using UTF-8; Java 7 uses the overload taking an explicit charset.

### 6.1. Standalone Program: Reading/Writing Vietnamese Text and Emoji

Create file `TextOpenDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TextOpenDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("text-demo-", ".txt");
        String first = "Xin chào, Nguyễn";
        String second = "Ký tự: 🚀";

        try {
            try (BufferedWriter writer =
                         Files.newBufferedWriter(file,
                                 StandardCharsets.UTF_8)) {
                writer.write(first);
                writer.write('\n');
                writer.write(second);
                writer.write('\n');
            }

            try (BufferedReader reader =
                         Files.newBufferedReader(file,
                                 StandardCharsets.UTF_8)) {
                System.out.println("first=" +
                        first.equals(reader.readLine()));
                System.out.println("second=" +
                        second.equals(reader.readLine()));
                System.out.println("eof=" +
                        (reader.readLine() == null));
            }

            String expected = first + "\n" + second + "\n";
            System.out.println("exactText=" +
                    expected.equals(Files.readString(
                            file, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 TextOpenDemo.java
java TextOpenDemo
~~~

Stdout:

~~~text
first=true
second=true
eof=true
exactText=true
~~~

Explanation:

1. The filename is created as a temp file and cleaned up in `finally`; project files are unaffected.
2. The file holds Vietnamese characters and an emoji, while assertions print ASCII booleans for easy comparison on terminals lacking fonts.
3. `write('\n')` writes a **fixed LF** regardless of which OS the program runs on.
4. `readLine()` strips newline characters; therefore the program also uses `Files.readString` to verify **the entire content, including the trailing LF**.
5. Closing the writer before reading ensures data has left the writer's buffer; do not open a reader concurrently and rely on luck.

**Note:** `Files.readString` is from Java 11 and fits small files. For large files, read sequentially with `BufferedReader` as shown rather than loading everything into one `String`.

## 7. Open Options: Controlling Creation, Overwriting, and Appending

Write methods accept `OpenOption...`, most commonly values from `java.nio.file.StandardOpenOption`:

| Option | Effect | Warning |
| --- | --- | --- |
| `READ` | Request opening for reading | Default for `newInputStream`; **must not** be used with `newOutputStream` |
| `WRITE` | Request writing | Use alongside write options when explicit clarity is needed |
| `CREATE` | Create if absent; if present, open existing file | Does not prevent overwriting an existing file |
| `CREATE_NEW` | Create new file, fail if file exists or is a symbolic link | Suitable when **overwriting is forbidden**; check-and-create is atomic per API |
| `TRUNCATE_EXISTING` | Truncate existing regular file to 0 bytes when opened for writing | Risk of erasing old data |
| `APPEND` | Write at the end of the file | Cannot be combined with `READ` or `TRUNCATE_EXISTING` per the byte-channel contract |
| `SYNC` / `DSYNC` | Request syncing data/metadata per API semantics | Evaluate provider support and performance; do not use blindly |

**No options passed** to `newOutputStream` or `newBufferedWriter(path, UTF_8)` → defaults to **CREATE + TRUNCATE_EXISTING + WRITE**.

**Options passed** → you must evaluate **the complete new configuration**, rather than assuming truncate always tags along automatically. Common usages:

~~~java
// Read:
Files.newInputStream(path); // Defaults to READ.

// Overwrite / create:
Files.newOutputStream(path); // CREATE + TRUNCATE_EXISTING + WRITE.

// Append to an existing file:
Files.newOutputStream(path, StandardOpenOption.APPEND);

// Create if missing, append to end:
Files.newOutputStream(path,
        StandardOpenOption.CREATE, StandardOpenOption.APPEND);

// Create new file only; must not overwrite:
Files.newOutputStream(path,
        StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
~~~

These are **illustrative statements**; in applications, store the stream and close it via try-with-resources. Never copy unclosed resource calls directly into production code.

**Notes on APPEND:**

- `APPEND` **alone** expects the file to already exist; if missing, opening can fail.
- `CREATE + APPEND` creates the file when absent, and appends to the end when present.
- `APPEND + TRUNCATE_EXISTING` is an **invalid** combination, trying simultaneously to append to the file and erase its content on open.
- When multiple processes/threads append concurrently, **do not assume** each logical record is written intact without interleaving with others. Atomicity of append depends on filesystem/provider; if atomic records are required, design accordingly.
- `CREATE_NEW` differs from `CREATE`. Checking `Files.exists(path)` and then opening with `CREATE` does not prevent a race when another process creates the file in between; use `CREATE_NEW` when needing a "create only if absent" policy.

Source: [Files.newOutputStream Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newOutputStream(java.nio.file.Path,java.nio.file.OpenOption...)), [StandardOpenOption Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardOpenOption.html).

### 7.1. Program Verifying Truncate and Append

Create `OpenOptionsDemo.java`:

~~~java
import java.io.BufferedWriter;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class OpenOptionsDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("options-demo-", ".txt");

        try {
            try (OutputStream out = Files.newOutputStream(file)) {
                out.write("AB".getBytes(StandardCharsets.UTF_8));
            }
            try (OutputStream out = Files.newOutputStream(file)) {
                out.write("C".getBytes(StandardCharsets.UTF_8));
            }
            System.out.println("truncated=" +
                    "C".equals(Files.readString(
                            file, StandardCharsets.UTF_8)));

            try (OutputStream out = Files.newOutputStream(
                    file, StandardOpenOption.APPEND)) {
                out.write("D".getBytes(StandardCharsets.UTF_8));
            }

            try (BufferedWriter writer = Files.newBufferedWriter(
                    file, StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE, StandardOpenOption.APPEND)) {
                writer.write("E\n");
            }

            System.out.println("appended=" +
                    "CDE\n".equals(Files.readString(
                            file, StandardCharsets.UTF_8)));

            try (BufferedWriter writer = Files.newBufferedWriter(
                    file, StandardCharsets.UTF_8,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE)) {
                writer.write("Z");
            }

            System.out.println("explicitTruncate=" +
                    "Z".equals(Files.readString(
                            file, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 OpenOptionsDemo.java
java OpenOptionsDemo
~~~

Stdout:

~~~text
truncated=true
appended=true
explicitTruncate=true
~~~

Step by step:

1. After the first write, the file contains `AB`.
2. Reopening `newOutputStream(file)` **truncates by default** and writes `C` → file contains `C`, not `ABC`.
3. Opening with `APPEND` and writing `D` → file contains `CD`.
4. Opening `newBufferedWriter` with `CREATE + APPEND` and writing `E\n` → file contains `CDE\n`.
5. Opening with `TRUNCATE_EXISTING + WRITE` and writing `Z` → file contains only `Z`.

This is one of the most important checks when reviewing code that writes logs, reports, or exports: **a tiny change in options can turn an append into an overwrite**.

## 8. Using `CREATE_NEW` When Existing Files Must Not Be Replaced

If the system needs to create a new output file and **does not accept overwrites**, use `CREATE_NEW` instead of a manual "check existence then create" step.

Create file `CreateNewDemo.java`:

~~~java
import java.io.OutputStream;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class CreateNewDemo {
    public static void main(String[] args) throws Exception {
        Path directory = Files.createTempDirectory("create-new-demo-");
        Path file = directory.resolve("fresh.bin");

        try {
            try (OutputStream out = Files.newOutputStream(file,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                out.write(7);
            }
            System.out.println("created=" + Files.isRegularFile(file));

            boolean rejected = false;
            try (OutputStream ignored = Files.newOutputStream(file,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                // Not reached if file already exists.
            } catch (FileAlreadyExistsException expected) {
                rejected = true;
            }

            System.out.println("duplicateRejected=" + rejected);
            System.out.println("bytePreserved=" +
                    (Files.readAllBytes(file)[0] == 7));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CreateNewDemo.java
java CreateNewDemo
~~~

Stdout:

~~~text
created=true
duplicateRejected=true
bytePreserved=true
~~~

**What to know:**

- Per the API, `CREATE_NEW` performs the check for non-existence and creation of the new file **atomically** with respect to other filesystem operations.
- If the file already exists, the second open is rejected; the test catches the specific subclass `FileAlreadyExistsException` in the running environment.
- Catching `FileAlreadyExistsException` **does not** mean every open failure is "duplicate file"; I/O errors and access permissions must still be handled separately.
- `CREATE_NEW` protects the file creation condition, and **does not** make subsequent multi-step writes an atomic transaction or guarantee data has been synced to storage.

## 9. Missing Parent Directories and Missing Input Files

By default, `Files.newOutputStream`/`newBufferedWriter` with `CREATE` creates **the target file if needed**, not the entire **parent directory** tree. If the path is `reports/2026/export.txt` and `reports/2026` does not exist yet, opening to write can fail.

Similarly, `Files.newInputStream` for reading a missing file will not automatically create an empty file; it reports an I/O error. Do not "fix" a missing-input read error by opening an `OutputStream` to create an empty file, as that alters processing semantics.

### 9.1. Program Testing and Creating Parent Directories

Create file `MissingParentDemo.java`:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class MissingParentDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("parent-demo-");
        Path parent = root.resolve("nested");
        Path file = parent.resolve("data.txt");

        try {
            boolean missingParent = false;
            try (BufferedWriter writer =
                         Files.newBufferedWriter(file,
                                 StandardCharsets.UTF_8)) {
                writer.write("X");
            } catch (IOException expected) {
                missingParent = true;
            }
            System.out.println("missingParentRejected=" + missingParent);

            Files.createDirectories(parent);

            try (BufferedWriter writer =
                         Files.newBufferedWriter(file,
                                 StandardCharsets.UTF_8)) {
                writer.write("created");
            }
            System.out.println("text=" +
                    Files.readString(file, StandardCharsets.UTF_8));

            boolean missingInput = false;
            try (InputStream ignored =
                         Files.newInputStream(parent.resolve("absent.txt"))) {
                // Input file does not exist.
            } catch (IOException expected) {
                missingInput = true;
            }
            System.out.println("missingInputRejected=" + missingInput);
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(parent);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 MissingParentDemo.java
java MissingParentDemo
~~~

Stdout:

~~~text
missingParentRejected=true
text=created
missingInputRejected=true
~~~

**Explanation:**

1. Opening the writer the first time fails on I/O because directory `nested` is missing.
2. `Files.createDirectories(parent)` creates the necessary directories, after which the writer opens the file and writes content.
3. Opening `InputStream` for `absent.txt` still fails because it is a non-existent read file.
4. The test catches `IOException` rather than relying on exact message text or a subclass that is identical on every filesystem.
5. In real systems, if the path is user-supplied, validate policy, permissions, traversal, and symlinks; `createDirectories` is not a license to create directories anywhere.

**Do not replace every exception with `false`/empty string when a file incident is a real error.** Decide whether the application layer should fail, retry, or fall back based on business rules.

## 10. Charsets and Invalid Text Data Errors

Reader/Writer differ from byte streams in that they must **decode/encode** using a charset.

- With `newBufferedReader(path, StandardCharsets.UTF_8)`, invalid UTF-8 bytes can cause reading to throw `IOException`, typically `MalformedInputException`.
- With `newBufferedWriter(path, StandardCharsets.UTF_8)`, a `String` containing an unpaired surrogate can cause an encoding error. Because the writer is buffered, the error can occur at **write, flush, or close**.
- `Files.newInputStream`/`newOutputStream` operate on **raw bytes** and do not validate whether those bytes form valid UTF-8.
- Do not run a conversion through another charset or a replacing decoder to "fix" a corrupted file and treat the data as unchanged.
- If special `REPORT`/`REPLACE` handling is required, create a `CharsetDecoder`/`CharsetEncoder` with the appropriate `CodingErrorAction`. Distinguish convenience methods that default to replacement from those whose contract reports errors.

### 10.1. Java 17+ Program: Reader/Writer Reporting Malformed Data

Create file `StrictTextIoDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class StrictTextIoDemo {
    public static void main(String[] args) throws Exception {
        Path invalid = Files.createTempFile("invalid-utf8-", ".txt");
        Path output = Files.createTempFile("invalid-text-", ".txt");

        try {
            Files.write(invalid,
                    new byte[]{(byte) 0xC3, (byte) 0x28});

            boolean readRejected = false;
            try (BufferedReader reader =
                         Files.newBufferedReader(invalid,
                                 StandardCharsets.UTF_8)) {
                while (reader.read() != -1) { }
            } catch (MalformedInputException expected) {
                readRejected = true;
            }
            System.out.println("badUtf8Rejected=" + readRejected);

            boolean writeRejected = false;
            try (BufferedWriter writer =
                         Files.newBufferedWriter(output,
                                 StandardCharsets.UTF_8)) {
                writer.write("\uD83D");
            } catch (IOException expected) {
                writeRejected = true;
            }
            System.out.println("badSurrogateRejected=" + writeRejected);
        } finally {
            Files.deleteIfExists(invalid);
            Files.deleteIfExists(output);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 StrictTextIoDemo.java
java StrictTextIoDemo
~~~

Stdout:

~~~text
badUtf8Rejected=true
badSurrogateRejected=true
~~~

Explanation:

1. Bytes `C3 28` do not form a valid UTF-8 sequence. `Files.write(byte[])` writes the raw bytes, while `BufferedReader` with UTF-8 detects the error during decoding.
2. `"\uD83D"` is a lone high surrogate missing its low surrogate, so it cannot be encoded as a valid Unicode scalar value.
3. `BufferedWriter` may report the error only **at close**, because data is buffered. Try-with-resources ensures closing executes inside the `try/catch` scope.
4. The example uses invalid data strictly to observe the contract; never inject lone surrogates into production text.
5. If a file contains critical bytes that must be preserved verbatim, use byte streams only; do not decode and re-encode without understanding error-handling rules.

Source: [Files.newBufferedReader/newBufferedWriter Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html), [CharsetDecoder](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html).

## 11. Does `readLine()` Read Empty Lines and Preserve Newlines?

`BufferedReader.readLine()` reads up to LF, CR, CRLF, or EOF; **it does not return newline characters**. On an empty line, the method returns `""`; **`null` is used only for EOF when no lines remain**.

Because newlines are stripped from each line result, you cannot use `readLine()` and rejoin strings with the system newline to claim the original file is byte-for-byte unchanged.

### 11.1. Program Demonstrating CRLF, LF, CR

Create file `ReaderLinesDemo.java`:

~~~java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ReaderLinesDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("lines-demo-", ".txt");
        String raw = "mot\r\nhai\nba\r";

        try {
            Files.writeString(file, raw, StandardCharsets.UTF_8);

            try (BufferedReader reader =
                         Files.newBufferedReader(file,
                                 StandardCharsets.UTF_8)) {
                String a = reader.readLine();
                String b = reader.readLine();
                String c = reader.readLine();
                String end = reader.readLine();

                System.out.println("joined=" +
                        a + "|" + b + "|" + c);
                System.out.println("endIsNull=" + (end == null));
                System.out.println("withoutEol=" +
                        "mot|hai|ba".equals(a + "|" + b + "|" + c));
            }

            System.out.println("rawPreserved=" +
                    raw.equals(Files.readString(
                            file, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ReaderLinesDemo.java
java ReaderLinesDemo
~~~

Stdout:

~~~text
joined=mot|hai|ba
endIsNull=true
withoutEol=true
rawPreserved=true
~~~

Different newline types are interpreted by `readLine()` as logical line boundaries. To recover original bytes, retain the separator rules from the start or use `Files.readAllBytes`/raw text reading; you cannot infer each original line ending from `readLine()` alone.

**Additional note:** `BufferedWriter.newLine()` uses the separator defined by the system's `line.separator`, so it can produce different bytes across platforms. For a data format specifying LF, use `writer.write('\n')` or write formatted strings with explicit LF.

## 12. When You Need to Bridge a Byte Stream to a Reader/Writer

The four main APIs cover many scenarios:

- Just need text from a file: `Files.newBufferedReader(path, UTF_8)`.
- Just need to write text to a file: `Files.newBufferedWriter(path, UTF_8)`.
- Need to receive an `InputStream` from another API (e.g., a streaming data source) and process **characters**: wrap with `InputStreamReader(stream, UTF_8)`, optionally wrapping with `BufferedReader`.
- Need to write a `String` to an existing `OutputStream`: wrap with `OutputStreamWriter(stream, UTF_8)`, optionally wrapping with `BufferedWriter`.

Diagram:

~~~text
InputStream (bytes)
       |
       | InputStreamReader(..., UTF_8)
       v
Reader (UTF-16 code units)
       |
       | BufferedReader (optional)
       v
readLine(), read(char[])

Writer.write(String)
       |
       | BufferedWriter (optional)
       v
OutputStreamWriter(..., UTF_8)
       |
       v
OutputStream (bytes)
~~~

**Resource ownership by wrappers:** In a typical chain, **closing the outermost wrapper** closes the underlying layers. Avoid keeping a reference to the underlying stream and reusing it after the wrapper is closed. If an API returns a stream where **the caller does not own closing rights**, define an explicit ownership contract before wrapping and closing.

### 12.1. Standalone Program: Bridging the Layers

Create file `StreamReaderWriterBridgeDemo.java`:

~~~java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class StreamReaderWriterBridgeDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("bridge-demo-", ".txt");
        String value = "Nội dung: 💡";

        try {
            try (BufferedWriter writer = new BufferedWriter(
                    new OutputStreamWriter(Files.newOutputStream(file),
                            StandardCharsets.UTF_8))) {
                writer.write(value);
            }

            try (BufferedReader reader = new BufferedReader(
                    new InputStreamReader(Files.newInputStream(file),
                            StandardCharsets.UTF_8))) {
                System.out.println("sameText=" +
                        value.equals(reader.readLine()));
                System.out.println("endIsNull=" +
                        (reader.readLine() == null));
            }

            System.out.println("hasUtf8=" +
                    value.equals(Files.readString(
                            file, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 StreamReaderWriterBridgeDemo.java
java StreamReaderWriterBridgeDemo
~~~

Stdout:

~~~text
sameText=true
endIsNull=true
hasUtf8=true
~~~

In this example, `OutputStreamWriter` **encodes characters to UTF-8**, `InputStreamReader` **decodes UTF-8 to characters**, and `BufferedReader/BufferedWriter` provide buffered text operations. Closing the outer wrapper closes the chain.

**A difference worth reviewing:** `OutputStreamWriter`/`InputStreamReader` may apply a **replacement** policy for invalid encoded data depending on the constructor/decoder; do not assume they handle errors identically to `Files.newBufferedWriter/newBufferedReader`. When strict mode is needed, configure a `CharsetEncoder/CharsetDecoder` with `CodingErrorAction.REPORT` per contract and test error cases. For standard text files, `Files.newBufferedReader/newBufferedWriter` are concise and avoid unnecessary wrapper layering.

## 13. Copying Large Files in Blocks with try-with-resources

Reading an entire file with `Files.readAllBytes` and writing it out is easy to understand for small files, but can consume excessive memory for large files. To copy in **byte chunks**, read each block into a buffer and write the exact number of bytes read.

Standalone example:

Create file `CopyStreamsDemo.java`:

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class CopyStreamsDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("copy-streams-");
        Path source = root.resolve("source.bin");
        Path target = root.resolve("target.bin");
        byte[] payload = {0, 1, 10, 127, (byte) 0xFF};

        try {
            Files.write(source, payload);
            long transferred = 0;

            try (InputStream in = Files.newInputStream(source);
                 OutputStream out = Files.newOutputStream(target)) {
                byte[] buffer = new byte[3];
                int n;
                while ((n = in.read(buffer)) != -1) {
                    out.write(buffer, 0, n);
                    transferred += n;
                }
            }

            System.out.println("copiedBytes=" + transferred);
            System.out.println("sameBytes=" +
                    Arrays.equals(payload, Files.readAllBytes(target)));
        } finally {
            Files.deleteIfExists(target);
            Files.deleteIfExists(source);
            Files.deleteIfExists(root);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CopyStreamsDemo.java
java CopyStreamsDemo
~~~

Stdout:

~~~text
copiedBytes=5
sameBytes=true
~~~

**Learning points:**

- The loop copies `buffer[0..n)`, never using `buffer.length` as the count just read.
- Use `InputStream`/`OutputStream` to **preserve bytes**, without accidentally decoding/encoding the file.
- Both resources are declared in the same try-with-resources; upon exiting the block, Java closes them in **reverse declaration order** (first `out`, then `in`).
- If an error occurs mid-write, `target` **may already have been created and hold partial data**. For safe file publishing, write to a temporary file, verify, and move/replace using an appropriate workflow, considering filesystem `ATOMIC_MOVE` support.
- The example file is only 5 bytes long for deterministic stdout; for large files, use an 8 KiB buffer or tune to workload. Do not infer a single buffer size is optimal for every environment.

**Simpler alternative:** If you only need to copy an entire file verbatim, `Files.copy(source, target, options...)` is the high-level API. Use manual streams only when you need chunk processing/transfer, progress tracking, or custom logic. Note that `Files.copy` and stream output have different overwrite contracts; never swap one for the other without checking options.

## 14. Try-with-resources Is the Baseline Safety Condition

All four objects returned by `Files` are closeable resources:

- `InputStream`, `OutputStream`.
- `BufferedReader`, `BufferedWriter`.

Since Java 7, try-with-resources closes them automatically when exiting the block, **even if reading/writing throws an exception**.

~~~java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(target)) {
    byte[] buffer = new byte[8192];
    int n;
    while ((n = in.read(buffer)) != -1) {
        out.write(buffer, 0, n);
    }
}
~~~

This snippet is inside a method with `Path` variables `source`/`target`. It demonstrates declaring two resources; the complete program in Section 13 uses the same mechanism.

**Things to remember:**

1. Resources are closed in **reverse order** of declaration.
2. If both the body and `close()` throw errors, the close error can be preserved as a **suppressed exception** on the primary error. Do not mask the original error inside a handwritten `finally` block.
3. `close()` can throw `IOException`; do not ignore the risk of flush failures when writing text.
4. If you return a stream from a method for the caller to use later, **do not close the stream before returning**. Clearly document that the caller owns closing it.
5. If a stream is used within a single method, prefer try-with-resources right where it is opened.
6. When using wrapper readers/writers, close the outermost wrapper and do not retain a closed underlying stream for reuse.
7. Try-with-resources does not automatically turn multi-step file operations into a transaction/atomic publish. A separate workflow is required if complete target content must be guaranteed.

## 15. Errors and Edge Cases When Opening Files

| Scenario | What Happens | Resolution |
| --- | --- | --- |
| Reading a non-existent file | `newInputStream`/`newBufferedReader` throws `IOException`, typically `NoSuchFileException` | Validate source per business rules; never auto-create a file while reading |
| Writing a file in a missing parent directory | Open call may fail | Use `Files.createDirectories(parent)` when permitted |
| Writing an existing file without wanting to erase it | Default writer/output stream **truncates** | Use `APPEND` or design with `CREATE_NEW`, depending on requirements |
| Writing a file that must be brand new | Using `CREATE` can open an old file | Use `CREATE_NEW` |
| Combining `APPEND` with `TRUNCATE_EXISTING` | Invalid combination | Choose one write policy |
| Passing `READ` to `newOutputStream` | Incompatible with write API | Use `newInputStream` to read |
| Passing the wrong charset for a text file | Mojibake or `IOException` | Specify the true charset, typically UTF-8 |
| Corrupted UTF-8 bytes | Reader may throw `MalformedInputException` when reading | Catch and handle per contract; do not guess charsets |
| Unpaired surrogate when writing | Strict writer may fail at write/flush/close | Validate text source; avoid splitting surrogate pairs |
| Multi-line handling needing original CRLF/LF | `readLine` strips newlines | Use raw text/bytes and define canonicalization |
| Software accepts user-supplied paths | May point outside allowed area or hit symlinks | Validate path/ownership/permissions; handle races per threat model |
| Two tasks appending concurrently | Ordering and logical-record atomicity are not automatically guaranteed | Use coordination, a logging framework, or single-owner writer architecture |
| Data must survive power loss | Flush/close is not a sufficient durability policy | Evaluate sync/atomic move/provider and storage requirements |
| Very large file | `readAllBytes`/`readString` loads too much data | Stream via `InputStream`/`BufferedReader` by chunk/line |

**Do not treat exception messages as a stable API** for business parsing. Select error types at an appropriate level, preserve causes/suppressed exceptions, and log safely.

## 16. Comparing Related APIs in Java 17+

The four file-opening APIs are central, though in modern code you also have more concise options:

| Task | Suitable API | Note |
| --- | --- | --- |
| Read an entire **small** text file | `Files.readString(path, UTF_8)` | Java 11+, reads whole file into `String` |
| Write a `String` to a file | `Files.writeString(path, text, UTF_8, options...)` | Java 11+, pay attention to open options |
| Read an entire small binary file | `Files.readAllBytes(path)` | Convenient, but memory scales with file size |
| Write a byte array | `Files.write(path, bytes, options...)` | Similarly requires knowing create/truncate/append |
| Copy a file verbatim | `Files.copy(source, target, options...)` | Overwrite contract differs from default output streams |
| Read large multi-line text | `Files.newBufferedReader(path, UTF_8)` | Always close the reader |
| Write text incrementally | `Files.newBufferedWriter(path, UTF_8, options...)` | Buffered String/line writing |
| Streaming binary read/write | `newInputStream/newOutputStream` | Process bytes via buffers; no automatic encoding |
| Convert byte stream to text | `InputStreamReader/OutputStreamWriter` | Set charset, manage wrapper ownership |
| Need random access / seeking | `Files.newByteChannel` or `FileChannel` | Streams are not general seek/position APIs |

Choose the API based on **data, size, and semantics**. There is no need to open streams when a single `Files.readString` on a tiny config file suffices, nor should you load a multi-GB video file into a `byte[]`.

## 17. A Safe Practical Workflow

When implementing file I/O in a system:

1. **Identify data type:** binary or text? If text, which charset, and must original bytes be preserved?
2. **Determine target Path:** `root.resolve(...)`, do not hardcode separators; verify the path is permitted.
3. **Specify open options:** read, overwrite, append, or create-new only? Do not use write defaults unless truncation is intended.
4. **Check parent directories:** create when needed and permitted; avoid confusing `CREATE` with creating multi-level directories.
5. **Open resources in try-with-resources.** Do not hold file handles across excessive layers unnecessarily.
6. **Read/write in the right unit:** `byte[]` with `count`; `Reader`/`Writer` with `String`/`char`; never decode binary data.
7. **Write newlines per format:** CRLF/LF can alter bytes; if byte-exactness is needed, preserve verbatim.
8. **Test malformed data:** malformed UTF-8 files, unpaired surrogates, `IOException` during flush/close.
9. **Test edge cases:** empty file, non-existent file, pre-existing content, missing parent directory, append vs. truncate, `CREATE_NEW` duplicate.
10. **Test contents after closing the writer:** verify bytes/text accordingly; do not rely solely on `write` not throwing.
11. **For large files:** prefer streaming and measure performance under realistic workloads instead of loading the entire file.
12. **For transactionally safe writes:** consider temp file + validation + move/replace according to filesystem semantics and durability needs.
13. **For multiple threads/processes:** define ownership and coordination; do not assume appending logical records is atomic.
14. **For portability:** run tests on target OSes/JDKs; avoid hardcoding exception messages, temp paths, and line separators.
15. **For code review:** clarify who owns closing, which charset is used, and what overwrite rules apply.

## 18. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`Files.newInputStream` automatically reads UTF-8 into characters." | It reads bytes, **does not decode**. Use a Reader/decoder for text. |
| "`Files.newBufferedReader` works for any file, including images." | `BufferedReader` is only suitable for **text** data under a charset. |
| "`newBufferedReader` needs to be wrapped in another `BufferedReader`." | The API already returns a buffered `BufferedReader`. |
| "`newOutputStream` appends bytes to the end by default." | Default is **CREATE + TRUNCATE_EXISTING + WRITE**. |
| "`newBufferedWriter` preserves old content by default." | It also defaults to **truncate**, not append. |
| "`APPEND` always creates a file if it does not exist." | Use `CREATE + APPEND` if creation when missing is needed. |
| "`CREATE` never writes to an existing file." | `CREATE` opens existing files if present; use `CREATE_NEW` to reject them. |
| "`CREATE_NEW` makes multi-step file writes atomic." | Only the existence check/file creation step is protected per contract; written data can still be incomplete on failure. |
| "Calling `Files.exists` before writing prevents races." | File state can change between check and open; use appropriate options. |
| "Once buffered `write()` finishes, the file definitely has all bytes." | Data may still sit in the buffer; `close`/`flush` can still fail. |
| "Try-with-resources closes only when no exception occurs." | It still closes when exiting due to an exception, attaching suppressed exceptions when applicable. |
| "`readLine()` returns `""` at EOF." | EOF returns **`null`**; an empty line returns `""`. |
| "`readLine()` keeps original CRLF or LF in the returned String." | It **strips line terminators**. |
| "`newLine()` always writes LF." | It uses the platform's line separator. |
| "`InputStream.read() == -1` could be byte 0xFF." | No. Byte 0xFF returns int **255**; `-1` means EOF only. |
| "Byte streams do not need a charset when writing text." | Whenever **converting a String to bytes**, you must know the charset, even if the final API is `OutputStream`. |
| "Using the default encoding is always consistent across machines." | Not guaranteed across all JDKs/configs; use explicit UTF-8. |
| "Concurrent-safe InputStream means each thread has its own file offset." | Thread-safe access does not mean independent read positions. |
| "Closing a Writer successfully always means data is durable on disk." | Durability requires dedicated design per filesystem and requirements. |
| "Opening a file to create it also creates parent directories." | None of the four APIs automatically creates a directory tree. |

## 19. Self-Check Questions

**1.** To read a `.png` file, should you use `newBufferedReader` or `newInputStream`?  
**Answer:** `newInputStream`, because binary data must preserve raw bytes.

**2.** Want to read Vietnamese UTF-8 text line by line without creating a manual decoder?  
**Answer:** `Files.newBufferedReader(path, StandardCharsets.UTF_8)`.

**3.** What does `Files.newOutputStream(path)` do if the file already exists?  
**Answer:** By default it opens for writing and **truncates an existing regular file to 0 bytes**.

**4.** Want to append to the end of an existing file without creating a new one?  
**Answer:** Use `Files.newOutputStream(path, StandardOpenOption.APPEND)` per contract/provider support.

**5.** Want to append and create the file if missing?  
**Answer:** `Files.newOutputStream(path, StandardOpenOption.CREATE, StandardOpenOption.APPEND)`; `BufferedWriter` takes corresponding options.

**6.** Allow only a brand-new file, without overwriting an old file?  
**Answer:** Use `CREATE_NEW` instead of checking `Files.exists` first and then opening with `CREATE`.

**7.** What does `readLine()` return at EOF when no data remains?  
**Answer:** `null`. A valid empty line is `""`.

**8.** Does calling `writer.newLine()` always produce LF on every OS?  
**Answer:** No. It uses the platform line separator.

**9.** Why can an invalid UTF-8 file succeed in opening a `Reader` and fail only later?  
**Answer:** Decoding happens as data is read, not necessarily across the entire file upon opening.

**10.** Can `Files.newBufferedWriter` report an encoding error during `close()`?  
**Answer:** Yes; because of buffering, encoding/flushing may happen at close time.

**11.** If `InputStream.read()` returns `-1`, did it just read byte `FF`?  
**Answer:** No. Byte value `0xFF` is returned as int `255`; `-1` indicates EOF.

**12.** Should you use `Files.readAllBytes` for a multi-GB video file?  
**Answer:** Not by default; use a buffered stream to bound RAM usage.

**13.** Does `Files.newOutputStream` automatically create missing parent directories?  
**Answer:** No; call `Files.createDirectories` when permitted and needed.

**14.** Why must a `BufferedWriter` be closed before reading the file that was just written?  
**Answer:** Data may still reside in the buffer, and flush/close errors must be handled.

**15.** How does `OutputStreamWriter` differ from `BufferedWriter`?  
**Answer:** `OutputStreamWriter` is the bridge encoding characters to a byte stream; `BufferedWriter` adds a **character buffer** and writing helpers like `newLine()`.

**16.** If you need to read text from an `InputStream` returned by an API, which class helps?  
**Answer:** `InputStreamReader(in, UTF_8)`, optionally wrapped in `BufferedReader`.

**17.** To read a text file preserving exact original CRLF/LF bytes, is `readLine()` alone enough?  
**Answer:** No; `readLine()` strips separators, so check raw bytes or read verbatim to preserve that information.

**18.** In what order does try-with-resources close two streams?  
**Answer:** It closes them in **reverse order of declaration** inside the try resources.

**19.** Does `CREATE_NEW` guarantee that an append record written concurrently with another thread will not interleave?  
**Answer:** No. Those are two separate concerns: creating a new file vs. atomic appending/record writing.

**20.** If code must run on Java 7, can you use `Files.newBufferedReader(path)`?  
**Answer:** Do not use that charset-less overload at Java 7 source level; use `Files.newBufferedReader(path, StandardCharsets.UTF_8)`. The charset-less overload was added in Java 8.

## 20. Official Documentation

- [Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): the four file-opening methods, opening with options, and I/O errors.
- [Java SE 26 — Files.newInputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newInputStream(java.nio.file.Path,java.nio.file.OpenOption...)): default `READ`, unbuffered, no `mark`/`reset` guarantee.
- [Java SE 26 — Files.newOutputStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newOutputStream(java.nio.file.Path,java.nio.file.OpenOption...)): default `CREATE`, `TRUNCATE_EXISTING`, `WRITE`; `APPEND`, `CREATE_NEW`.
- [Java SE 26 — Files.newBufferedReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newBufferedReader(java.nio.file.Path,java.nio.charset.Charset)): reading text with `Charset`, malformed bytes.
- [Java SE 26 — Files.newBufferedWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newBufferedWriter(java.nio.file.Path,java.nio.charset.Charset,java.nio.file.OpenOption...)): buffered text writing, default modes, encoding errors on flush/close.
- [Java SE 26 — StandardOpenOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardOpenOption.html): `READ`/`WRITE`/`CREATE`/`CREATE_NEW`/`APPEND`/`TRUNCATE_EXISTING` and sync options.
- [Java SE 26 — StandardCharsets](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): explicit UTF-8.
- [Java SE 26 — BufferedReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedReader.html): reading line by line, `null` at EOF.
- [Java SE 26 — BufferedWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/BufferedWriter.html): buffer, newline, and flush/close.
- [Java SE 26 — InputStreamReader](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html) and [OutputStreamWriter](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/OutputStreamWriter.html): bridges between byte streams and character streams.
- [Java SE 26 — Path](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Path.html): `Path.resolve`, paths interpreted by the filesystem provider.
- [Java SE 7 — Files](https://docs.oracle.com/javase/7/docs/api/java.base/java/nio/file/Files.html): historical confirmation that the four APIs have existed since Java 7; not a substitute for current Javadoc.
- [Java SE 7 — Try-with-resources](https://docs.oracle.com/javase/tutorial/essential/exceptions/tryResourceClose.html): automatic closing mechanism, suppressed exceptions.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change in Java 18 and compatibility boundaries.

**Remember:** `Files.newInputStream/newOutputStream` work with **bytes**, while `Files.newBufferedReader/newBufferedWriter` work with **characters with a charset**. Before opening for writing, understand **CREATE/TRUNCATE_EXISTING/APPEND/CREATE_NEW** so you do not lose data. Use **explicit UTF-8**, **try-with-resources**, handle errors across **read/write/close**, and choose **streaming** for large files.
