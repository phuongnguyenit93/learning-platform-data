# Reading and Writing Text with Explicit Charsets Using `Files` in Java

## 1. Why Must the Charset Be Specified Explicitly?

A text file actually stores **bytes**; the content a program reads as a `String` depends on the **character encoding (charset)**. For example:

- UTF-8 represents ASCII characters in one byte, Vietnamese characters usually in multiple bytes, and emoji in multiple bytes.
- ISO-8859-1 represents `é` (U+00E9) as a single byte `E9`, but cannot represent emoji.
- Given the same input bytes, choosing an incompatible decoding charset can produce wrong characters, replacement characters, or exceptions.

Therefore, programs should **specify the charset according to the file/protocol format**, rather than "guessing" or relying on machine settings. Core APIs covered:

~~~java
Files.writeString(path, content, StandardCharsets.UTF_8);
String contentAgain = Files.readString(path, StandardCharsets.UTF_8);
~~~

This is an illustrative snippet requiring imports for `java.nio.file.Files`, `java.nio.file.Path`, and `java.nio.charset.StandardCharsets`, placed inside a method that handles `IOException`.

This lesson belongs to the **`Files`** topic (Java NIO.2) and focuses on **reading and writing text with an explicit charset**: `readString`, `writeString`, `newBufferedReader`, `newBufferedWriter`, `readAllLines`, and `lines`.

**After this lesson, you will be able to:**

1. Choose an explicit `Charset` when converting between bytes ↔ characters, including UTF-8 and narrower charsets.
2. Use the right `Files` methods based on file size and whether line endings must be preserved.
3. Distinguish **wrong-charset decoding**, **malformed bytes**, and **unmappable characters**.
4. Choose `StandardOpenOption` values to create, overwrite, or append text without unintended data loss.
5. Manage `BufferedReader`, `BufferedWriter`, and `Stream<String>` with `try-with-resources`.
6. Understand BOMs, platform newlines, data integrity, and common pitfalls.

**Version note:** `Files.newBufferedReader` / `newBufferedWriter` with a charset have existed since Java 7; `Files.readString` / `writeString` were added in Java 11. They **remain the standard APIs in active use** in modern Java. Examples run on **Java 21**, without recommending outdated techniques or legacy APIs.

## 2. `Charset` and `StandardCharsets`

A `Charset` defines conversion rules between a **byte sequence** and a **Unicode character sequence**. For common standard charsets, use constants from `java.nio.charset.StandardCharsets` rather than typing string names manually:

| Constant | Characteristics | Use Case |
| --- | --- | --- |
| `StandardCharsets.UTF_8` | Unicode, most modern text/protocols, variable byte length | Usually the preferred choice for new text files |
| `StandardCharsets.US_ASCII` | Encodes only basic ASCII characters | When the file specification strictly requires ASCII |
| `StandardCharsets.ISO_8859_1` | Single-byte charset, represents many Western European characters like `é`, lacks emoji/most Vietnamese | Reading/writing data compatible with a protocol specifying ISO-8859-1 |
| `StandardCharsets.UTF_16` | UTF-16 with BOM/byte-order rules defined by this charset | Only when required by the format |
| `StandardCharsets.UTF_16LE` / `UTF_16BE` | UTF-16 with explicit byte order | When the data source explicitly specifies endianness |

**There is no single right charset for all legacy files.** If a file comes from an external system, charset information must come from a **trusted contract or metadata** (such as file format or HTTP `Content-Type` where applicable). Do not blindly convert every byte sequence to UTF-8 without knowing how the source was encoded.

### 2.1. Do Not Confuse "System Default Charset" with `Files` Overloads

In Java 21, the following overloads **use UTF-8 per API documentation**, rather than picking `Charset.defaultCharset()`:

~~~java
Files.readString(path);                 // UTF-8
Files.writeString(path, content);       // UTF-8
Files.newBufferedReader(path);          // UTF-8
Files.newBufferedWriter(path);          // UTF-8
Files.readAllLines(path);               // UTF-8
Files.lines(path);                      // UTF-8
~~~

These are illustrative calls; `path` and `content` must be declared. **Omitting the charset** in these specific overloads still means UTF-8, not "depends on Windows/Linux". However, **explicitly writing `StandardCharsets.UTF_8`** often makes the file contract clear during code review, and is especially important when data is not UTF-8.

### 2.2. Writing and Reading Must Agree on the Charset

If a file was written with `ISO_8859_1`, read it with `ISO_8859_1` or transcode in a controlled manner. Consider `"Café"`:

~~~java
Files.writeString(path, "Café", StandardCharsets.ISO_8859_1);
String decoded = Files.readString(path, StandardCharsets.ISO_8859_1);
~~~

This is an illustrative snippet. `decoded` equals `"Café"`. If the bytes for `é` here are read as UTF-8, the standalone byte `E9` is invalid in UTF-8; the read method can report `MalformedInputException`. Not every wrong-charset read is automatically detected: some mismatched-charset data still yields valid text **with wrong meaning** (*mojibake*).

## 3. Reading/Writing Small Files with `Files.readString` and `Files.writeString`

### 3.1. Writing with a Chosen Charset

~~~java
Path path = Path.of("notes.txt");
String text = "Xin chào, Java!";
Files.writeString(path, text, StandardCharsets.UTF_8);
~~~

This is an illustrative snippet inside a method that may throw `IOException`. `writeString` encodes characters into bytes using UTF-8 and writes them to the file.

**When no `OpenOption` is passed**, `Files.writeString(path, text, charset)` uses behavior equivalent to `CREATE`, `TRUNCATE_EXISTING`, `WRITE`:

- If the file does not exist, create it and write.
- If the file already exists, **truncate to size 0 before writing**.
- Does not append content, does not add a trailing newline, and does not create missing parent directories.

This call is **not an atomic update**. If an I/O error occurs while writing, there is no guarantee the old file is preserved. For critical data, design a temporary-file/sync/rename workflow per filesystem support instead of assuming `writeString` is transactional.

### 3.2. Reading with the Right Charset

~~~java
String text = Files.readString(path, StandardCharsets.UTF_8);
~~~

`readString` returns the entire content as one `String`. It preserves **the newline characters** present in the file (such as LF or CRLF), without splitting into lines or normalizing all line endings.

Per Javadoc, this method is intended for files of a size suitable to fit completely in memory. For very large logs, multi-gigabyte files, or streaming data, use `newBufferedReader` or `Files.lines` instead of loading everything into a `String`.

### 3.3. Why Don't `Files.readString` and `writeString` Have `close()` in Caller Code?

These two all-in-one methods manage opening/closing the file internally. No `Reader` or `Writer` is returned for you to close manually. Conversely, `newBufferedReader` / `newBufferedWriter` return an open resource that you must close.

This differs from error handling: even though they close resources internally, `readString` and `writeString` **can still throw `IOException`**, so the caller must catch it or declare `throws IOException`.

## 4. A Complete Java 21 Example Testing Both UTF-8 and ISO-8859-1

The following program:

- Writes and reads Vietnamese text/emoji with UTF-8 and compares values.
- Compares the default UTF-8 overload with the overload accepting `Charset`.
- Checks how many bytes UTF-8 produces and whether it adds a BOM automatically.
- Writes `"Café"` in ISO-8859-1 and inspects actual bytes `43 61 66 E9`.
- Demonstrates **reading with the wrong charset** and **writing unrepresentable characters**.
- Uses `BufferedWriter` to write and append lines, and `BufferedReader`, `readAllLines`, and `Files.lines` to read lines.
- Shows a leading UTF-8 BOM read as character `U+FEFF`.
- Cleans up the temporary files/directory it created without touching existing learner files.

Create file `src/main/java/demo/ExplicitCharsetFilesExample.java`:

~~~java
package demo;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.charset.UnmappableCharacterException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HexFormat;
import java.util.List;
import java.util.stream.Stream;

public final class ExplicitCharsetFilesExample {
    private ExplicitCharsetFilesExample() {}

    public static void main(String[] args) throws IOException {
        Path folder = Files.createTempDirectory("charset-files-");
        Path utf8 = folder.resolve("utf8.txt");
        Path latin1 = folder.resolve("latin1.txt");
        Path lines = folder.resolve("lines.txt");
        Path rejected = folder.resolve("rejected.txt");
        Path bom = folder.resolve("bom.txt");

        try {
            String message = "Xin chào Java 👋\nDòng thứ hai";
            Files.writeString(utf8, message, StandardCharsets.UTF_8);
            System.out.println("utf8-roundtrip="
                    + message.equals(Files.readString(utf8, StandardCharsets.UTF_8)));
            System.out.println("utf8-no-charset="
                    + message.equals(Files.readString(utf8)));
            System.out.println("utf8-byte-count=" + Files.size(utf8));
            byte[] encoded = Files.readAllBytes(utf8);
            boolean hasBom = encoded.length >= 3
                    && (encoded[0] & 0xFF) == 0xEF
                    && (encoded[1] & 0xFF) == 0xBB
                    && (encoded[2] & 0xFF) == 0xBF;
            System.out.println("utf8-written-bom=" + hasBom);

            Files.writeString(latin1, "Café", StandardCharsets.ISO_8859_1);
            System.out.println("latin1-roundtrip="
                    + "Café".equals(Files.readString(latin1, StandardCharsets.ISO_8859_1)));
            System.out.println("latin1-hex=" + HexFormat.ofDelimiter(" ")
                    .withUpperCase().formatHex(Files.readAllBytes(latin1)));
            try {
                Files.readString(latin1, StandardCharsets.UTF_8);
            } catch (MalformedInputException ex) {
                System.out.println("latin1-as-utf8=MalformedInputException");
            }

            try {
                Files.writeString(rejected, "👋", StandardCharsets.ISO_8859_1);
            } catch (UnmappableCharacterException ex) {
                System.out.println("latin1-emoji=UnmappableCharacterException");
            }

            try (BufferedWriter writer = Files.newBufferedWriter(lines,
                    StandardCharsets.UTF_8)) {
                writer.write("Một");
                writer.newLine();
                writer.write("Hai");
            }
            try (BufferedWriter writer = Files.newBufferedWriter(lines,
                    StandardCharsets.UTF_8,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.APPEND)) {
                writer.newLine();
                writer.write("Ba");
            }
            try (BufferedReader reader = Files.newBufferedReader(lines,
                    StandardCharsets.UTF_8)) {
                System.out.println("first-line-match=" + "Một".equals(reader.readLine()));
            }
            System.out.println("all-lines-match="
                    + Files.readAllLines(lines, StandardCharsets.UTF_8)
                            .equals(List.of("Một", "Hai", "Ba")));
            try (Stream<String> stream = Files.lines(lines, StandardCharsets.UTF_8)) {
                System.out.println("line-count=" + stream.count());
            }

            Files.write(bom, new byte[] {(byte) 0xEF, (byte) 0xBB,
                    (byte) 0xBF, 0x41});
            String withBom = Files.readString(bom, StandardCharsets.UTF_8);
            System.out.println("bom-is-char="
                    + (withBom.length() == 2 && withBom.charAt(0) == (char) 0xFEFF));
        } finally {
            Files.deleteIfExists(utf8);
            Files.deleteIfExists(latin1);
            Files.deleteIfExists(lines);
            Files.deleteIfExists(rejected);
            Files.deleteIfExists(bom);
            Files.deleteIfExists(folder);
        }
    }
}
~~~

From the directory containing `src/`, using a JDK supporting `--release 21`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/ExplicitCharsetFilesExample.java
java -cp out demo.ExplicitCharsetFilesExample
~~~

**Exact stdout of the program** (verified on JDK 21, default filesystem in the test environment):

~~~text
utf8-roundtrip=true
utf8-no-charset=true
utf8-byte-count=35
utf8-written-bom=false
latin1-roundtrip=true
latin1-hex=43 61 66 E9
latin1-as-utf8=MalformedInputException
latin1-emoji=UnmappableCharacterException
first-line-match=true
all-lines-match=true
line-count=3
bom-is-char=true
~~~

### 4.1. Why 35 Bytes, Not the Java Character Count?

`message` contains Vietnamese letters, an emoji, and `\n` between the two lines. Different Unicode characters can take different numbers of UTF-8 bytes. The test measures `Files.size(utf8)` and gets **35 bytes**; this size is neither the number of Java `char` units nor necessarily the number of Unicode code points.

If you need the code point count in a Java `String`:

~~~java
int count = message.codePointCount(0, message.length());
~~~

This is an illustrative snippet in a context where `message` is defined. Do not use `String.length()` to measure the byte size of a UTF-8 file or the number of visual characters on screen.

### 4.2. Why Is `latin1-hex=43 61 66 E9`?

ISO-8859-1 encodes `C` = `43`, `a` = `61`, `f` = `66`, and `é` = `E9`. UTF-8 produces different bytes for `é`. Consequently, byte data **does not carry an embedded charset label**; you must know the right charset from metadata/contract.

When `Files.readString(latin1, UTF_8)` encounters `E9`, which is invalid UTF-8 in this context, it throws `MalformedInputException`. The exception occurs during **decoding**, not because the file "is not text".

### 4.3. Why Is Writing an Emoji to ISO-8859-1 Rejected?

The emoji `👋` is a valid Unicode character, but has no representation in ISO-8859-1. `Files.writeString(..., ISO_8859_1)` uses a strict encoder by contract and hits `UnmappableCharacterException`. This is **not** a `MalformedInputException`, because the emoji itself is valid.

The example uses a separate file `rejected.txt` to demonstrate the failure without overwriting the validly encoded data in `latin1.txt`. A failed write may still create or alter the target file; **do not assume a write error rolls back data**.

## 5. Reading Large Files with `Files.newBufferedReader`

For large text, you can read line by line without building a `String` containing the entire file:

~~~java
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        consume(line);
    }
}
~~~

The snippet above is an **illustrative pattern**, requiring `Path path`, `consume(...)`, and `IOException` handling; it is not a standalone program.

- `newBufferedReader(path, charset)` opens the file and decoder using the chosen charset.
- `readLine()` returns a line **without line-termination characters**; returns `null` after reaching end of data.
- `try-with-resources` ensures the reader is closed upon exiting the block, even if an exception occurs.
- `BufferedReader` is useful when processing lines streamingly, such as validating records, filtering data, or aggregating.
- If the format requires preserving exact newline styles (CRLF vs. LF), **`readLine()` does not preserve terminators**, so use `readString` or a character reader as appropriate.

**If bytes are invalid for the charset**, `newBufferedReader` may throw `IOException` during reading rather than necessarily when opening the file. Catch errors **around the entire loop**, not just when constructing the reader.

## 6. Writing Text Line by Line with `Files.newBufferedWriter`

~~~java
try (BufferedWriter writer =
        Files.newBufferedWriter(path, StandardCharsets.UTF_8)) {
    writer.write("First line");
    writer.newLine();
    writer.write("Second line");
}
~~~

This is an illustrative snippet. `BufferedWriter.newLine()` uses the runtime environment's separator, whereas `Files.writeString(path, "A\nB", charset)` writes the exact LF character in the input string without converting it to CRLF.

`BufferedWriter` is **buffered**, so encoding or I/O errors can surface at `write`, `flush`, or `close`. `try-with-resources` is a better lifecycle-management approach than forgetting to close and hoping the program flushes automatically.

### 6.1. Overwriting and Appending: Meaning of `StandardOpenOption`

| How the File Is Opened | Typical Behavior |
| --- | --- |
| No options passed to `writeString` or `newBufferedWriter` | `CREATE` + `TRUNCATE_EXISTING` + `WRITE`: creates or overwrites the file |
| `StandardOpenOption.CREATE_NEW` | Creates new, errors if file already exists; useful when overwriting is forbidden |
| `StandardOpenOption.CREATE` + `WRITE` + `APPEND` | Creates if missing, or **appends bytes to the end** of an existing file |
| `StandardOpenOption.WRITE` + `APPEND` | Appends to the end of an **existing** file; may error if missing |
| `StandardOpenOption.TRUNCATE_EXISTING` + `WRITE` | If file exists, clears old contents before writing; does not auto-create without `CREATE` |

**Do not mix `APPEND` and `TRUNCATE_EXISTING` as a valid write mode.** Many providers reject incompatible combinations; if you want to append, do not simultaneously tell the file to erase all contents.

Example of appending with an explicit charset:

~~~java
Files.writeString(path, "\nAnother line", StandardCharsets.UTF_8,
        StandardOpenOption.CREATE, StandardOpenOption.APPEND);
~~~

This is an illustrative snippet inside a method handling `IOException`. The program in Section 4 uses `newBufferedWriter` with `WRITE` + `APPEND` to add `"Ba"`. If the file already has a trailing newline, avoid writing two consecutive newlines when format rules forbid it.

**Especially important:** Append is merely a write-positioning mechanism and does not automatically create "an atomic logical record" when multiple writers or threads write concurrently. When preventing interleaved lines is needed, you must have an application-level synchronization/transaction policy or an appropriate logging design.

## 7. `Files.readAllLines` and `Files.lines` with Explicit Charsets

These are two distinct methods, even though both return line-oriented data.

### 7.1. `readAllLines` Returns `List<String>`

~~~java
List<String> lines = Files.readAllLines(path, StandardCharsets.UTF_8);
~~~

- Reads all lines into memory.
- Line terminators **are stripped from each `String`** in the list.
- Suitable only when data is sufficiently small.
- The file is closed inside the method; there is no `close()` on the returned `List`.
- Per API contract, modifiability of the returned list is **not guaranteed**; do not build logic depending on `add` or `remove` working on that list.

### 7.2. `lines` Creates a Lazily Read `Stream<String>`

~~~java
try (Stream<String> stream =
        Files.lines(path, StandardCharsets.UTF_8)) {
    long count = stream.filter(s -> !s.isBlank()).count();
    System.out.println(count);
}
~~~

This is an illustrative snippet with `Path path` and `import java.util.stream.Stream`. Key points:

- `Files.lines` **does not preload the whole file**; data is fed into the stream as operations execute.
- The stream holds an open file handle, so it **must be closed with try-with-resources**.
- Because reading happens after stream creation, I/O or malformed/unmappable errors may be wrapped in `UncheckedIOException` from terminal/intermediate stream operations.
- Do not modify the file concurrently while a terminal operation is traversing it, as the contract does not define clear results in that case.
- Even though the stream processes line by line, calling `stream.toList()` to collect everything still builds an in-memory collection holding lots of data.

**Choose the API for the task, not just for short syntax:**

| Need | Choose |
| --- | --- |
| Read an entire small text file into one string, keeping newlines | `Files.readString(path, charset)` |
| Write a short string as the entire file content | `Files.writeString(path, text, charset)` |
| Read a large file line by line and process sequentially | `Files.newBufferedReader(path, charset)` |
| Write a large file, generating content incrementally | `Files.newBufferedWriter(path, charset, ...)` |
| Small file, want a list of lines | `Files.readAllLines(path, charset)` |
| Want a stream pipeline backed by a file | `Files.lines(path, charset)` + try-with-resources |

## 8. Malformed Bytes and Unmappable Characters

**Decoding errors** and **encoding errors** have different meanings:

| Error | Example | Exception with strict overloads |
| --- | --- | --- |
| Byte sequence structurally invalid for the charset | Standalone byte `E9` under UTF-8 | `MalformedInputException` |
| Valid Unicode sequence cannot be represented in output charset | Emoji `👋` under ISO-8859-1 | `UnmappableCharacterException` |
| File missing or access/disk error | `path` does not exist, cannot read | `IOException` or situational subtype |
| Invalid UTF-16 input string | A lone *high surrogate* when encoding UTF-8 | Typically `MalformedInputException` |

`MalformedInputException` and `UnmappableCharacterException` both extend `CharacterCodingException`, then `IOException`. You can catch broadly with `IOException` in production code; in the lesson, subtypes are caught to demonstrate the two distinct causes.

### 8.1. Do Not Assume Java Always Replaces Bad Bytes with ``

Many convenience APIs converting bytes to `String` may apply a *replacement* policy on errors, but **`Files.readString(path, charset)` is documented to throw `IOException` on malformed/unmappable byte sequences**.

Similarly, `Files.writeString(path, csq, charset)` reports an error if any character cannot be encoded. It does not silently turn `👋` into `?` just to finish writing the file.

If business rules genuinely allow replacing or ignoring errors, use `CharsetDecoder` / `CharsetEncoder` with `CodingErrorAction.REPLACE` / `IGNORE`, or a custom decoding pipeline. **This is a decision accepting data loss**, not a harmless error-fixing step.

### 8.2. Reading with the Wrong Charset Does Not Always Throw an Exception

Suppose bytes of a UTF-8 text happen to also form a valid byte sequence in another charset; the decoder can produce a **different-meaning** character string without throwing an error. Therefore, merely "succeeding to read" does not prove the right charset was chosen. To verify reliability, use metadata/format specifications, structural validation, round-trip checks, and specific business rules.

For signed/hashed data, clarify whether you are signing **raw bytes** or decoded/normalized text; choosing the wrong charset or replacing bad bytes can break data integrity.

## 9. Byte Order Mark (BOM) and Line Endings

### 9.1. UTF-8 BOM Is Not Added Automatically

In the Section 4 example, `Files.writeString(utf8, message, UTF_8)` creates a file **without a UTF-8 BOM**: `utf8-written-bom=false`.

A UTF-8 BOM, if present, consists of bytes `EF BB BF` at the **start of the file**. Files produced by other tools may contain a BOM by export convention, so do not assume every UTF-8 file lacks a BOM.

### 9.2. UTF-8 BOM When Reading with `Files.readString`

The example writes raw bytes `EF BB BF 41` directly and then calls `Files.readString(bom, UTF_8)`. The result has **two Unicode characters**: `U+FEFF` and the letter `A`, as shown by `bom-is-char=true`.

In other words, do not implicitly assume `Files.readString(..., UTF_8)` will automatically strip a BOM. If the data format specifies stripping a leading BOM, handle it **conditionally at the very start of the string** or use a reader/parser compliant with that specification. Do not strip all `U+FEFF` characters at arbitrary positions without knowing the data contract.

### 9.3. Line Endings Matter

| API | Line Terminator Handling |
| --- | --- |
| `Files.writeString(path, "A\nB", charset)` | Writes the exact LF character in the string, does not produce `CRLF` |
| `BufferedWriter.newLine()` | Inserts the line separator according to `System.lineSeparator()` |
| `Files.readString(path, charset)` | Preserves newlines already in the file |
| `BufferedReader.readLine()` | Returns line content while **stripping line termination characters** |
| `Files.readAllLines` / `Files.lines` | Splits into lines, does not retain terminators in returned elements |

Thus, if processing a file requires **LF** (such as a text protocol specifying byte `0A`), explicitly writing `"\n"` is easy to control. If you want the OS-native newline, `newLine()` expresses that intent.

Do not take the fact that `Files.readAllLines` returns the expected lines as proof that the original newline bytes were preserved. `CRLF` and `LF` can yield identical elements in the list.

## 10. Notes on Integrity and Safety When Writing Files

### 10.1. Avoid Accidental Overwrites

Without options, `writeString` normally **truncates an existing file**. When a file holds critical configuration, you may need exclusive creation:

~~~java
Files.writeString(path, content, StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW);
~~~

This is an illustrative snippet; if the file already exists, the method may throw `FileAlreadyExistsException` instead of overwriting. Handle `IOException` appropriately.

### 10.2. Do Not Confuse Append with Transactional Write

Multiple calls to `writeString`/`BufferedWriter.write` do not automatically form an atomic transaction for the whole file. When there are multiple writers, locking or a sufficiently strong record-writing mechanism may be needed. When preventing file corruption from mid-write errors is required, design writing to a temporary file **on the same file system**, completing I/O, and moving/renaming with appropriate options (such as `ATOMIC_MOVE` if supported by the provider). Do not implicitly assert every file system supports atomic move or guarantees power-loss durability.

### 10.3. Do Not Concatenate User Paths Without Protection

Specifying a charset **does not** prevent path traversal, writing to the wrong file, symlinks, or permission violations. For externally supplied paths, check permissions, directory boundaries, and file-opening rules separately. Do not treat `normalize()` or an explicit charset as a complete security measure.

### 10.4. Java Source Encoding Differs from Data File Encoding

`javac -encoding UTF-8` specifies only **the charset of `.java` source files** during compilation. It does **not** replace `StandardCharsets.UTF_8` passed to `Files.writeString` or `readString`.

For example, source code containing the string `"Café"`: the source file is saved in UTF-8 so the compiler interprets `é` properly; at runtime, the code may deliberately write that same string as ISO-8859-1. The two charsets belong to **two different steps**.

## 11. Common Errors and How to Fix Them

| Misunderstanding or Error | Consequence | Resolution |
| --- | --- | --- |
| "`readString(path)` uses the OS default charset" | Wrong conclusion about the overload | Per modern Javadoc, that overload uses UTF-8 |
| Writing ISO-8859-1 but reading UTF-8 | Malformed errors or mojibake | Store/pass the charset per the actual format |
| Writing ISO-8859-1 for emoji | Cannot be represented | Use UTF-8 if spec allows, or report error |
| Using `readString` for huge files | High memory usage, possible failure | Use `BufferedReader`/`Files.lines` |
| Calling `Files.lines` without closing the stream | File handle stays open | Wrap the stream in try-with-resources |
| Calling `newBufferedWriter` without closing | Data may remain buffered | Close via try-with-resources |
| Using `readLine` and expecting CRLF preserved | Loses original terminators | Use `readString` if newlines must be kept |
| Using `newLine` when format requires LF | Output can differ across OSes | Write `"\n"` per protocol |
| Forgetting default overwrite of `writeString` | Old file gets truncated | Choose `CREATE_NEW` / `APPEND` and check existence semantics |
| Assuming `writeString` rolls back on encoding error | File may already be created or partially altered | Use temp-file/transactional workflow as appropriate |
| Assuming UTF-8 never has a BOM | Reading files from other tools may hit `U+FEFF` | Handle BOM per format, do not strip everywhere blindly |
| Confusing `javac -encoding` with `Files` charset | Tests give wrong results across environments | Specify both source charset and data charset explicitly |
| Enabling replacement to hide all errors | Data loss and potential identifier corruption | Strict decode/encode for data needing integrity |

## 12. Practice Exercises

**Exercise 1.** A file contains bytes `43 61 66 E9` in ISO-8859-1. To read it as `"Café"`, which call should be used?

**Answer:** `Files.readString(path, StandardCharsets.ISO_8859_1)`. Using UTF-8 for the standalone `E9` byte will report malformed input in this case.

**Exercise 2.** `Files.writeString(path, "Hello", UTF_8)` is called twice on the same file, the second time writing `"World"`. What will the file contain?

**Answer:** `"World"` if both writes succeed. Omitting options truncates the file before rewriting; it does **not** automatically append `"HelloWorld"`.

**Exercise 3.** When you want to append a line in UTF-8 to an existing file, what should you do?

**Answer:** Use the `APPEND` option and appropriate write access, e.g., `Files.newBufferedWriter(path, StandardCharsets.UTF_8, WRITE, APPEND)`; to create if missing, add `CREATE`. Manage newlines between lines explicitly.

**Exercise 4.** Why is `Files.readAllLines` unsuitable for a 20 GB file?

**Answer:** It loads all lines into memory. Better options are `newBufferedReader` for sequential reading or `Files.lines` inside try-with-resources, depending on processing needs.

**Exercise 5.** Does reading a UTF-8 file with a `EF BB BF` BOM via `Files.readString` automatically strip the BOM?

**Answer:** Do not assume so. The runnable example shows the BOM is read as `U+FEFF` at the beginning of the string. Strip it only if the file specification requires it.

**Exercise 6.** A valid UTF-8 string contains an emoji; can it be written with `ISO_8859_1`?

**Answer:** An emoji cannot be represented in ISO-8859-1. `Files.writeString` in the example throws `UnmappableCharacterException`; choose UTF-8 if the contract allows or handle the error deliberately.

**Exercise 7.** Do `reader.readLine()` and `Files.readString` preserve file newlines in the same way?

**Answer:** No. `readLine()` strips line terminators from each line; `readString` preserves the newline characters present in the file.

**Exercise 8.** If `Files.lines` returns a `Stream`, does it need to be closed?

**Answer:** Yes. The stream holds an open file resource; use try-with-resources. If an I/O error occurs while a terminal operation runs, it may be wrapped in `UncheckedIOException`.

**Exercise 9.** Does the charset of the `.java` file used during compilation determine the charset of the data file the program writes?

**Answer:** No. `javac -encoding UTF-8` only governs source parsing; the program selects the output charset via `StandardCharsets.UTF_8`, `ISO_8859_1`, or another charset parameter.

## 13. End-of-Lesson Checklist

- [ ] Determine and explicitly specify the actual charset of the file/protocol, preferring `StandardCharsets` when appropriate.
- [ ] Use `Files.readString/writeString(path, ..., charset)` for small files without needing to keep a reader/writer open.
- [ ] Use `newBufferedReader/newBufferedWriter` or `Files.lines` for large/streaming files.
- [ ] Remember that `Files` overloads without a charset parameter are documented as UTF-8, rather than inferring from the OS default charset.
- [ ] Choose `CREATE_NEW`, `CREATE`, `TRUNCATE_EXISTING`, `WRITE`, `APPEND` according to contract, avoiding unintended overwrites.
- [ ] Close readers/writers/streams with try-with-resources.
- [ ] Know how to distinguish `MalformedInputException` (invalid bytes) from `UnmappableCharacterException` (unencodable character).
- [ ] Do not assume a failed write rolls back, or that append is an atomic transaction.
- [ ] Understand `writeString` preserves newlines in the string; `newLine` uses the environment's line separator.
- [ ] If the format uses a UTF-8 BOM, handle the BOM policy explicitly.
- [ ] Test round-trip behavior with Vietnamese text, emoji, narrow charsets, BOMs, missing files, and I/O errors.
- [ ] Verify that file encoding and path protection are treated as two separate responsibilities.
- [ ] Prefer APIs supported on modern JDKs rather than relying on legacy knowledge.

## 14. Official References

- [Java SE 21 — Files](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): `readString`, `writeString`, `newBufferedReader`, `newBufferedWriter`, `readAllLines`, `lines`, charset configuration, and I/O handling.
- [Java SE 21 — StandardCharsets](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8, US-ASCII, ISO-8859-1, UTF-16, and endian variants.
- [Java SE 21 — StandardOpenOption](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE`, `CREATE_NEW`, `WRITE`, `TRUNCATE_EXISTING`, `APPEND`.
- [Java SE 21 — BufferedReader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/BufferedReader.html): `readLine()` and buffered reading mechanics.
- [Java SE 21 — BufferedWriter](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/BufferedWriter.html): `write`, `newLine`, and `flush`.
- [Java SE 21 — MalformedInputException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/MalformedInputException.html) and [UnmappableCharacterException](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/UnmappableCharacterException.html): distinguishing the two transcoding error types.
- [Java SE 21 — CodingErrorAction](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CodingErrorAction.html): when custom decode/encode error policies are needed instead of the strict defaults of `Files` overloads.

**Conclusion:** Reading and writing text properly is not just calling `Files.readString` / `Files.writeString`, but **knowing which charset the file is encoded in**, understanding whole-file API limits, error policies, resource management, and write options. For modern programs, use `StandardCharsets.UTF_8` or an explicitly specified charset; do not equate "getting a String back" with "having decoded the data correctly".
