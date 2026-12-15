# Files.writeString with CharSequence — Writing Text Files Properly (Java 11+)

> **Context:** Java 11 introduced `Files.writeString` in `java.nio.file.Files`. This API remains supported on modern JDKs. It writes a `CharSequence` to a text file via `Path`, encoding as UTF-8 by default. It is a concise choice for moderately sized content that can be prepared in memory as a character sequence.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the roles of `Path`, `CharSequence`, `Charset`, `OpenOption`, and the returned `Path` in `Files.writeString`.
2. Write text files from `String`, `StringBuilder`, or any Java 11-compatible `CharSequence`.
3. Distinguish **default overwrite**, **append**, and **create-new-only**; avoid losing content due to choosing the wrong options.
4. Identify accurately how **UTF-8**, **newlines**, and **bytes on disk** differ.
5. Read content back, handle `IOException`, and understand the limits of a single-shot write operation.
6. Choose `Files.writeString`, `Files.write`, or `Files.newBufferedWriter` for the right scenario.

## 2. API Signatures and Key Contracts

There are two main overloads of `Files.writeString`, both introduced in **Java 11**:

~~~java
// Defaults to UTF-8 encoding
static Path writeString(
    Path path,
    CharSequence csq,
    OpenOption... options
) throws IOException;

// Specifies the encoding charset
static Path writeString(
    Path path,
    CharSequence csq,
    Charset cs,
    OpenOption... options
) throws IOException;
~~~

These are **abbreviated signatures for explanation**, not a standalone Java program. The method is actually called as `Files.writeString(...)`; you do not rewrite the signatures yourself.

| Component | Role | Key Points to Remember |
| --- | --- | --- |
| `path` — `java.nio.file.Path` | Locates the file to write | `Path.of("notes.txt")` is a relative path; `Files` handles I/O |
| `csq` — `CharSequence` | Character content to write | Can be `String`, `StringBuilder`, `StringBuffer`, `CharBuffer`, or another implementation |
| `cs` — `Charset` | Converts characters into bytes stored on disk | If omitted, **UTF-8**; does not pick up the OS default charset |
| `options` — `OpenOption...` | Controls creation, overwriting, appending, etc. | Passing no options means creating the file if missing and **erasing old content** if it already exists |
| Returned `Path` | Returns the same `path` that was passed in | Does not return a string, character count, or byte count written |
| `IOException` | Reports file creation/write errors or encoding errors | Caller must handle or declare `throws IOException` |

**Default contract:**

~~~java
Files.writeString(path, csq);
~~~

This is equivalent in charset and file open mode to:

~~~java
Files.writeString(
    path,
    csq,
    StandardCharsets.UTF_8,
    StandardOpenOption.CREATE,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
~~~

In other words: if the file does not exist yet, create it; if a regular file already exists, **write the new content in place of the old content**. Do not call the default form when you intend to *append* a log line.

**Every character is written verbatim from `CharSequence`:** if the sequence contains `"\n"`, that newline is written; if not, `writeString` **does not automatically add** a trailing newline, separator, or BOM. The Java character count and UTF-8 byte count may differ.

## 3. Why Is the Parameter CharSequence, Not Just String?

`CharSequence` is an interface representing a sequence of characters, declaring operations such as `length()`, `charAt(int)`, and `subSequence(int,int)`. `String` is a common implementation, but not the only one.

Example **illustrating the calls**, assuming `path` already points to a writable file:

~~~java
Files.writeString(path, "Hello");                 // String

StringBuilder builder = new StringBuilder();
builder.append("Xin chào");
builder.append(" Java 11");
Files.writeString(path, builder);                  // StringBuilder

CharSequence message = new StringBuilder("Ready");
Files.writeString(path, message);                  // CharSequence-typed variable
~~~

The calls above **replace the file's contents** sequentially; the final content of the file is `Ready`. This snippet is not a standalone program; to run it, you must create `Path`, import the classes, and handle `IOException`.

Further distinctions:

- `String` is immutable after creation. `StringBuilder` can insert, delete, or replace characters; it is **not thread-safe** if modified concurrently by multiple threads.
- `Files.writeString(path, builder)` writes the content **at the time of the write call**. Modifying `builder` after the method returns does not update the file automatically.
- Avoid mutating a `CharSequence` while another thread is writing it, because the API does not guarantee a consistent snapshot when a mutable source changes concurrently. If stable content is needed, create a `String` snapshot before writing.
- `CharSequence` represents **characters**, whereas a file stores **bytes**. `Charset` determines how characters map to bytes; do not infer file size from `csq.length()`.

**When should you use `StringBuilder`?** When building content from multiple pieces, such as combining a header, body data, and a summary line. You can pass the builder directly to `Files.writeString` without having to call `toString()` just to satisfy the parameter type.

## 4. Complete Program: Writing, Reading Back, Appending, Overwriting, and Creating New

The following example intentionally creates a **dedicated temporary directory** to avoid modifying any existing files of yours. After printing the results, it deletes the test files and temporary directory. The `Files.writeString` calls use the standard Java 11 API.

Create the file **`WriteStringDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class WriteStringDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("write-string-demo-");
        Path note = dir.resolve("note.txt");
        Path ascii = dir.resolve("ascii.txt");

        try {
            // 1. CharSequence can be a StringBuilder.
            CharSequence original = new StringBuilder("Xin chao");
            Path returned = Files.writeString(note, original);

            System.out.println("samePath=" + returned.equals(note));
            System.out.println("initial=" + Files.readString(note));

            // 2. Append exactly one newline character and one line of text.
            Files.writeString(
                    note,
                    "\nJava 11",
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND
            );
            System.out.println(
                    "append=" + Files.readString(note).replace("\n", " | ")
            );

            // 3. No options: old content is replaced by new content.
            Files.writeString(note, "Moi");
            System.out.println("replace=" + Files.readString(note));

            // 4. CREATE_NEW refuses to write over an existing file.
            try {
                Files.writeString(
                        note,
                        "failed",
                        StandardOpenOption.CREATE_NEW
                );
            } catch (FileAlreadyExistsException ex) {
                System.out.println("createNew=exists");
            }

            // 5. Specify a charset when the protocol/file requires it.
            Files.writeString(
                    ascii,
                    "A-B",
                    StandardCharsets.US_ASCII,
                    StandardOpenOption.CREATE_NEW
            );
            System.out.println(
                    "ascii=" + Files.readString(ascii, StandardCharsets.US_ASCII)
            );
        } finally {
            Files.deleteIfExists(ascii);
            Files.deleteIfExists(note);
            Files.deleteIfExists(dir);
        }
    }
}
~~~

Compile and run with JDK 11 or later:

~~~bash
javac WriteStringDemo.java
java WriteStringDemo
~~~

If using a newer JDK and you still need to restrict the source to Java 11, you can compile with `javac --release 11 WriteStringDemo.java` when the compiler supports that target release.

**Stdout verified on JDK with the default filesystem:**

~~~text
samePath=true
initial=Xin chao
append=Xin chao | Java 11
replace=Moi
createNew=exists
ascii=A-B
~~~

Step-by-step explanation:

1. `Files.writeString` creates `note.txt` because no file existed yet. It returns the exact `Path` passed in, so `returned.equals(note)` evaluates to true.
2. `Files.readString(note)` (also introduced in Java 11) reads the content and defaults to UTF-8.
3. `CREATE` combined with `APPEND` appends `"\nJava 11"` to the end of the file; `replace("\n", " | ")` **only changes how it displays on the console** for readability, without altering the file content.
4. Calling `Files.writeString(note, "Moi")` with no options truncates and writes the new content, so only `Moi` remains.
5. `CREATE_NEW` requires creating **a new file**; when the file already exists, typical JDK filesystems throw `FileAlreadyExistsException`. Javadoc notes this as the specific exception that may be thrown; other implementations/providers may still report an appropriate I/O error.
6. The overload with `StandardCharsets.US_ASCII` writes and reads a file containing only ASCII characters. If the text contains Vietnamese, prefer UTF-8.

**Note:** `finally` attempts to clean up the temporary files/directory, though deletion can throw `IOException` (for example, if a file is locked by another process). In real applications, handle cleanup according to your program's error policy. The test avoids printing the temporary directory path so stdout does not depend on the machine.

## 5. File Open Options: Choosing the Right Behavior

The `OpenOption...` argument typically uses constants from `StandardOpenOption`. The table below shows common combinations:

| Requirement | Call | Key Behavior |
| --- | --- | --- |
| Write new text, create if absent and **overwrite** if present | `Files.writeString(path, text)` | Defaults to `CREATE` + `TRUNCATE_EXISTING` + `WRITE` |
| Create only if the file does not yet exist | `Files.writeString(path, text, CREATE_NEW)` | Prevents overwriting an existing file |
| Append to the end of the file, create if absent | `Files.writeString(path, text, CREATE, APPEND)` | Does not add a newline automatically; include separator in `text` |
| Write new content only to an existing file | `Files.writeString(path, text, WRITE, TRUNCATE_EXISTING)` | `CREATE` is omitted, so a missing file causes an error |
| Explicitly create if missing or rewrite | `Files.writeString(path, text, CREATE, TRUNCATE_EXISTING, WRITE)` | Explicit way to express overwrite intent |

In the table, `CREATE`, `APPEND`, `WRITE`, `TRUNCATE_EXISTING`, and `CREATE_NEW` are `StandardOpenOption` constants; in full code, import them or write `StandardOpenOption.CREATE`, etc.

### 5.1. APPEND does not add a newline

Two calls:

~~~java
Files.writeString(path, "Dòng 1");
Files.writeString(path, "Dòng 2", StandardOpenOption.APPEND);
~~~

produce **`Dòng 1Dòng 2`** because neither call adds `\n`. If you want newlines:

~~~java
Files.writeString(path, "Dòng 1" + System.lineSeparator());

Files.writeString(
        path,
        "Dòng 2" + System.lineSeparator(),
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND
);
~~~

`System.lineSeparator()` uses the platform's line terminator; if the file format or protocol requires consistent LF `\n`, use `\n` explicitly. You do not need `System.lineSeparator()` in every situation.

### 5.2. Invalid combinations

- **`APPEND` and `TRUNCATE_EXISTING`** represent contradictory intents; do not combine them. The `StandardOpenOption` documentation specifies that this combination is invalid in certain file-opening contexts.
- `CREATE_NEW` differs from `CREATE`: `CREATE` accepts an existing file; `CREATE_NEW` requires no file to exist and creates it atomically with respect to the existence-check-and-creation under the filesystem contract.
- `CREATE` does not automatically create all **parent directories**. It can only create a file inside an already-existing parent directory.
- Invalid `OpenOption` values or options unsupported by the filesystem provider can result in `IllegalArgumentException` or `UnsupportedOperationException`.
- Do not rely on "the command worked once" to conclude that an option combination is supported on every filesystem.

### 5.3. When is CREATE_NEW appropriate?

If a user generates a report for the first time and the program **must not overwrite an old report**, use `CREATE_NEW`. Avoid the unsafe check-then-write pattern:

~~~java
// There is a window between check and action: unsuitable
// when multiple processes may create the file concurrently.
if (!Files.exists(path)) {
    Files.writeString(path, text);
}
~~~

Using `CREATE_NEW` combines checking existence and creating the file into a single creation request that gives stronger guarantees against concurrent file creation races. However, you must still handle `IOException` properly and understand your specific filesystem/provider behavior.

## 6. UTF-8, Charsets, and Vietnamese Data

`CharSequence` holds **characters**, not bytes. `Files.writeString(path, text)` encodes characters into **UTF-8**, **even on Windows**. This is the rule of this overload itself since Java 11; there is no need to guess `Charset.defaultCharset()` or depend on the user's locale settings.

~~~java
Path path = Path.of("loi-chao.txt");

// Default UTF-8.
Files.writeString(path, "Xin chào Java");

// Explicit charset form, equivalent in encoding.
Files.writeString(path, "Xin chào Java", StandardCharsets.UTF_8);

// When reading back, use the same charset used for writing.
String content = Files.readString(path, StandardCharsets.UTF_8);
~~~

The snippet above is an illustrative example that **requires imports, `IOException` handling, and an appropriate working directory**. The two `writeString` calls replace the file's contents; they do not append automatically.

An example closer to real-world structure:

~~~java
Path directory = Path.of("output");
Files.createDirectories(directory);

Path file = directory.resolve("message.txt");
CharSequence content = new StringBuilder()
        .append("Tác giả: An")
        .append("\n")
        .append("Trạng thái: hoàn thành")
        .append("\n");

Files.writeString(file, content, StandardCharsets.UTF_8);
~~~

When executed inside a method that handles `IOException` with the appropriate imports, this snippet creates the `output` directory if needed and writes `output/message.txt`. `Files.createDirectories(directory)` is a separate step; `Files.writeString` does not automatically create parent directories.

### 6.1. Character length differs from byte count

For example, the ASCII character `A` takes one UTF-8 byte; many accented Vietnamese characters need multiple bytes; some Unicode characters can use four UTF-8 bytes. Therefore:

~~~java
String content = "Xin chào";
// content.length() is not the UTF-8 file size.
int numberOfBytes = content.getBytes(StandardCharsets.UTF_8).length;
~~~

- `String.length()` counts **UTF-16 code units**, not Unicode code points and not encoded bytes.
- `Files.size(path)` (after writing) reports the file size in **bytes**, which may differ from both `length()` and the code point count.
- If the sequence contains characters unencodable by the chosen `Charset`, `Files.writeString` can report `IOException` per its contract; do not silently expect replacement with question marks.
- Do not write as UTF-8 and read back with a different charset. Doing so can corrupt text or cause decoding errors.

### 6.2. Does not automatically add a BOM

`writeString` does not automatically add a BOM or file prefix. If an external format requires a BOM, that is a separate format requirement that must be implemented and verified explicitly. For ordinary UTF-8 files, you do not need to add a BOM just for Vietnamese accents to display properly.

## 7. CharSequence Holds Lines, Not a List of Lines

Compare two API approaches:

~~~java
Files.writeString(path, "A\nB");  // Writes exact characters A, LF, B
~~~

and:

~~~java
Files.write(
        path,
        java.util.List.of("A", "B"),
        StandardCharsets.UTF_8
);
~~~

In the first approach, `writeString` writes **the raw string**, without adding a newline after `B`. In the second approach, the `Files.write(path, Iterable<? extends CharSequence> lines, Charset, ...)` overload writes **each element as a line** and appends the platform line separator after each element, per its method contract.

Therefore:

- Writing ready-made full text content, including newlines: **`Files.writeString`**.
- Having a list of lines and wanting the API to handle line separators: you can use **`Files.write` with `Iterable<? extends CharSequence>`**.
- If data is large, generated continuously, or needs streaming: use **`Files.newBufferedWriter`** with `try-with-resources` to write incrementally, instead of building a huge `StringBuilder`.

Illustrative example of streaming line-by-line writes, inside a method declaring `throws IOException`:

~~~java
try (var writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING
)) {
    writer.write("Hàng 1");
    writer.newLine();
    writer.write("Hàng 2");
    writer.newLine();
}
~~~

`var` has been supported since Java 10, so the example above is Java 11 compatible. With `newBufferedWriter`, you **must** close the writer using `try-with-resources` or an equivalent mechanism; `Files.writeString` manages opening and closing the resource automatically per call.

## 8. Exceptions, Partial Writes, and Data Safety

`Files.writeString` declares `throws IOException` because creating/writing the file can fail. Common causes: missing parent directory, no write permission, disk full, path pointing to a directory, filesystem errors, characters unencodable in the chosen charset, or concurrent operations by another process.

Related exceptions:

| Error Type | Typical Context | Appropriate Response |
| --- | --- | --- |
| `IOException` | I/O or encoding error, including errors occurring after the file is opened | Handle at the I/O boundary, report path/operation, and preserve the cause |
| `NoSuchFileException` | Parent directory does not exist or target file to open is missing | Verify/`createDirectories` for permitted directories; do not blindly auto-create arbitrary paths |
| `FileAlreadyExistsException` | `CREATE_NEW` when the name already exists, if the provider reports this specific error | Rename, prompt for confirmation, or keep the old file |
| `IllegalArgumentException` | Invalid combination of `OpenOption`s | Fix the option combination in code |
| `UnsupportedOperationException` | Option unsupported by the provider | Choose options valid for the actual filesystem |
| `NullPointerException` | Passing `null` for a required parameter | Validate/reject nulls at the appropriate calling layer |

Example handling pattern for a CLI application:

~~~java
try {
    Files.writeString(path, text, StandardCharsets.UTF_8);
    System.out.println("File written");
} catch (IOException ex) {
    System.err.println("Cannot write: " + path + " (" + ex + ")");
}
~~~

This is an **illustrative snippet inside a method**, using already-declared `path` and `text`; it is not a standalone runnable file.

### 8.1. Successful write does not mean atomic write

Especially in overwrite mode, a single `Files.writeString` call **does not promise** updating the file as an atomic transaction. If an I/O error occurs, the target file may have already been created, truncated, or partially written. Nor should this call be treated as guaranteeing durable flushing of data to hardware in all situations.

If the task requires preserving the old version until the new version is complete, consider the pattern of **writing to a temporary file on the same filesystem, then replacing with an appropriate move operation**. Use `StandardCopyOption.ATOMIC_MOVE` only when the provider supports it; you must still handle move failures and test on the deployment filesystem. That is an advanced reliability concern, not the default behavior of `Files.writeString`.

### 8.2. Multiple threads/processes writing concurrently

- `Files.writeString` does not automatically lock or guarantee that **each append call of the entire text** is an atomic block when multiple processes/threads write concurrently.
- If writers must update the same file together, design synchronization, queued writing, or a suitable storage system; do not expect arbitrary write ordering to stay safe.
- For multi-threaded application logging, using a properly configured logging framework is better than calling `Files.writeString` in append mode from many places.

## 9. Writing a Helper for Application Use

`Files.writeString` fits well inside a small I/O helper rather than scattering file write calls throughout business logic.

Example method that could be placed in a utility class:

~~~java
static Path saveText(Path file, CharSequence text) throws IOException {
    Path parent = file.toAbsolutePath().getParent();
    if (parent != null) {
        Files.createDirectories(parent);
    }
    return Files.writeString(
            file,
            text,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE
    );
}
~~~

This is an **illustrative method**, not a standalone program; it requires importing `Path`, `Files`, `IOException`, `StandardCharsets`, and `StandardOpenOption`, along with an enclosing class.

This helper accepts a `CharSequence`, creates parent directories for the given path, and then **overwrites the file** according to the policy stated in code. Therefore:

- For files containing important data, decide the overwrite policy at the calling layer; do not assume every task is allowed to replace content.
- If the application accepts paths from users, verify permissions and allowed directory scope at the business layer; calling `toAbsolutePath()` does not automatically make a path "safe".
- Use `Files.writeString` when the content is already in memory. If content is so large that building the entire `CharSequence` consumes too much RAM, switch to line-by-line or chunked writing.

## 10. Testing Properly

When writing tests for file write operations, verify **actual content** and **open conditions**, not just file existence.

Cases worth testing:

1. **Non-existent file:** default `writeString` creates the file and returns the expected `Path`.
2. **File with existing content:** the default call must replace the content, not append.
3. **Append:** `CREATE, APPEND` must preserve old content and append the exact new string, including newlines if provided by the caller.
4. **Unicode:** write/read using the same UTF-8, such as Vietnamese text, multibyte characters, or emojis; compare the read-back string with the original.
5. **Existing file with CREATE_NEW:** creation must fail; old content must not be overwritten.
6. **Missing parent directory:** verify either the error or directory creation logic per design.
7. **Empty data:** passing `""` is valid; when overwriting, it can leave a 0-byte file. Do not confuse with `null`.
8. **I/O errors:** tests must handle exceptions properly and clean up temporary resources even on failure.

The short verification snippet below (inside a method declaring `throws IOException`) demonstrates the principle:

~~~java
Path temp = Files.createTempFile("content-check-", ".txt");
try {
    String expected = "Tiếng Việt\nJava 11";
    Files.writeString(temp, expected, StandardCharsets.UTF_8);
    String actual = Files.readString(temp, StandardCharsets.UTF_8);

    if (!expected.equals(actual)) {
        throw new AssertionError("Readback does not match");
    }
} finally {
    Files.deleteIfExists(temp);
}
~~~

Use `Files.createTempFile` to avoid depending on hardcoded file names and modifying user files. Do not only assert `Files.exists(temp)`: an existing file can still contain incomplete data or the wrong charset.

## 11. Common Mistakes and How to Fix Them

| Misconception | Consequence | Correct Practice |
| --- | --- | --- |
| "Calling `writeString` multiple times appends content." | Each default call overwrites previous content | Use `CREATE, APPEND` when appending is needed |
| "The method automatically adds a newline." | Lines get concatenated together | Include `"\n"` or `System.lineSeparator()` in the content |
| "Windows machines use the Windows charset by default." | Wrong assumptions about byte output | The overload without `Charset` **always uses UTF-8** |
| "`StringBuilder` must call `toString()` to be written." | Unnecessary step in simple cases | `StringBuilder` implements `CharSequence` and can be passed directly |
| "`csq.length()` equals the byte count in the file." | Wrong size calculation with Unicode | Compute UTF-8 byte length or read `Files.size(path)` after writing |
| "`CREATE` automatically creates all parent directories." | Fails with `NoSuchFileException` | Explicitly create directories with `Files.createDirectories` when permitted |
| "`CREATE_NEW` and `CREATE` are the same." | Accidental overwrite of existing file or creation failure | Choose `CREATE_NEW` when overwriting must be prevented |
| "`writeString` completing means an atomic file update." | Can leave partial data on error | Design temp-write and move if high integrity is required |
| "Catch all exceptions and ignore them." | Data loss without the application knowing | Handle `IOException` with context and preserve error details |
| "Reading back with any charset still works." | Corrupted content or decoding errors | Write and read using the same charset |
| "Using `Files.writeString` for huge datasets." | High RAM usage because the full string must be in memory | Write line-by-line or in chunks with `BufferedWriter` |

## 12. Self-Check Questions

**Question 1.** Given `CharSequence text = new StringBuilder("A");` and a non-existent file `a.txt`. What file and encoding will calling `Files.writeString(Path.of("a.txt"), text)` create?

**Answer:** Creates `a.txt` in the working directory if permitted; writes character `A` in **UTF-8**. `StringBuilder` is accepted because it implements `CharSequence`.

**Question 2.** Run `Files.writeString(path, "A");` followed by `Files.writeString(path, "B");`. What is the final content?

**Answer:** `B`. Without `APPEND`, the second write replaces the first write's content.

**Question 3.** You want the file to have `A` and `B` on two separate lines without losing previous data. What must you keep in mind?

**Answer:** Use `APPEND` mode (usually with `CREATE`), and add the appropriate newline character yourself between parts. `APPEND` does not split lines automatically.

**Question 4.** Is `Files.writeString(path, text, StandardCharsets.UTF_16)` the same as the default overload?

**Answer:** No. It uses **UTF-16** instead of UTF-8. When reading back, you must use the matching charset, such as `Files.readString(path, StandardCharsets.UTF_16)`.

**Question 5.** Why does calling `Files.writeString` not guarantee keeping the old file intact if a disk write error occurs?

**Answer:** By default it can truncate the file before writing, and an error can happen after only part of the data has been written. You need a safer update mechanism if business logic requires atomic replacement or recovery.

## 13. Checklist for Production Code

- `Path` points to the right location, has an existing parent directory, and has write permission.
- Input data is a valid `CharSequence` and is not mutated concurrently during writing.
- Overwrite, append, or no-overwrite policy is explicitly decided.
- Write and read charsets match, preferring **UTF-8** for new text.
- Line terminators are included in the content when needed; do not expect the API to add them.
- Data is small enough to construct a single in-memory sequence; otherwise use a writer/stream.
- `IOException` is handled or propagated to the right application layer; remember that failures can leave a partially written file.
- Tests verify read-back content and existing-file cases.

## Official Documentation Comparing Java 11 and Modern JDKs

- [Java SE 11 — `Files` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html): `writeString`, `readString`, UTF-8 default, `Charset`, and `OpenOption`s.
- [Java SE 26 — `Files` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): reference for the `writeString` contract still supported in modern JDKs.
- [Java SE 11 — `StandardOpenOption`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/StandardOpenOption.html): meanings of `CREATE`, `CREATE_NEW`, `APPEND`, `WRITE`, and `TRUNCATE_EXISTING`.
- [Java SE 11 — `CharSequence`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/CharSequence.html): character sequence contract and implementations.
- [Java SE 11 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets such as `UTF_8`, `US_ASCII`, and `UTF_16`.

**Remember:** `Files.writeString(path, csq)` **writes a `CharSequence` as UTF-8 and replaces old content by default**. To append, protect an existing file, or use a different charset, you must specify the corresponding parameters. These rules remain valid in Java 11 and modern JDKs.