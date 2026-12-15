# Java 11+ — `Files.readString` with UTF-8 or an Explicit `Charset`

## 1. Purpose and Two Ways to Call It

Since **Java 11**, `java.nio.file.Files` provides `readString` to read the **entire contents of a text file** into a `String`. Content on disk exists as **bytes**; the method needs a *charset* to decode bytes into Unicode characters in Java.

There are two overloads used in modern Java:

```java
public static String readString(Path path) throws IOException;
public static String readString(Path path, Charset cs) throws IOException;
```

| Call | Decoding Charset | When to Use |
| --- | --- | --- |
| `Files.readString(path)` | **UTF-8**, fixed by the API specification. | When you know the file is UTF-8 encoded, the most common case. |
| `Files.readString(path, StandardCharsets.UTF_8)` | Explicit **UTF-8**. | When you want to state the encoding contract explicitly in code, or stay consistent with other read/write calls. |
| `Files.readString(path, StandardCharsets.UTF_16LE)` | UTF-16 little-endian. | Only when you **already know** the file's bytes were written in UTF-16LE. |
| `Files.readString(path, StandardCharsets.ISO_8859_1)` | ISO-8859-1. | When you must read input genuinely provided in this charset. |

The first two calls are **equivalent in how they decode**. The single-argument overload does not choose an encoding based on the operating system, machine locale, environment variables, or `Charset.defaultCharset()`. The UTF-8 guarantee belongs to the `Files.readString(Path)` API itself starting in Java 11 and remains in effect.

Here `Charset` is an object of `java.nio.charset.Charset`; constants like `StandardCharsets.UTF_8` come from `java.nio.charset.StandardCharsets`. Common standards are predefined, helping avoid typos in charset names.

## 2. Reading a UTF-8 File: Practical Usage

Suppose `data/notes.txt` exists and is UTF-8 encoded:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

// Illustrative snippet; place inside a method with throws IOException or try/catch.
Path path = Path.of("data", "notes.txt");

String implicitUtf8 = Files.readString(path);
String explicitUtf8 = Files.readString(path, StandardCharsets.UTF_8);

// For the same unchanged file, both strings have the same content.
System.out.println(implicitUtf8.equals(explicitUtf8));
```

In a real program, you must specify `Path` clearly:

- `Path.of("data", "notes.txt")` creates a **relative path** to the Java process's current working directory; it does not implicitly search in `src` or on the classpath.
- `Path.of("/absolute/path/to/notes.txt")` illustrates a Unix-style absolute path; on Windows, absolute paths are written differently. Prefer configuring paths suited to the deployment environment.
- `Path.of(...)` only creates a path object; it **does not** guarantee the file exists or is readable. Errors will be detected during the I/O operation.

The method returns the entire text in a single `String`. It **does not add a trailing newline**, does not split lines, does not skip blank lines, and does not trim leading/trailing whitespace. A valid empty file yields `""`.

## 3. Choosing the Right `Charset`: Depends on the Actual File Bytes

UTF-8 is the right choice for new content when the system controls the format. However, if external data **was already written in another charset**, the program must use that exact charset when reading. Choosing a charset is a contract of the format/file/providing service; a `.txt` extension alone says nothing about the encoding.

For example, a file created with UTF-16LE:

```java
Files.writeString(path, "Xin chào", StandardCharsets.UTF_16LE);
String text = Files.readString(path, StandardCharsets.UTF_16LE);
```

In the example above, both **writing bytes** and **reading bytes** agree on UTF-16LE. Reading these bytes with UTF-8 may produce wrong results or cause decoding to fail. Conversely, reading a UTF-8 file with ISO-8859-1 can produce garbled characters **without throwing an exception**, because the decoder can still find a mapping for every byte. A wrong charset is not always caught by an exception.

What to avoid:

```java
// Semantically wrong if the file does not actually use that charset:
String text = Files.readString(path, StandardCharsets.ISO_8859_1);

// Do not read via intermediate byte arrays with a guessed charset:
String guessed = new String(Files.readAllBytes(path), StandardCharsets.UTF_8);
```

The second `new String(...)` statement can decode UTF-8, but reading indirectly via `readAllBytes` brings no benefit when the goal is simply a `String`. Use `Files.readString` with the right charset from the start. When a format needs an encoding without a constant in `StandardCharsets`, you can use `Charset.forName("supported-charset-name")`, provided you know the exact name and the environment supports it.

**There is no automatic charset detection** in either `readString` overload. If the input encoding is unknown, determine it from the specification, header, or producing source before decoding; do not treat UTF-8 as the result of a "guessing" algorithm.

## 4. Are Line Endings and Unicode Preserved?

`Files.readString` reads all characters, **including line terminators between lines and at the end of the file**, and preserves them in the decoded `String`. For example, a file containing:

```text
Dòng 1\r\nDòng 2\n
```

In the representation above, `\r\n` and `\n` are **escape notations explaining control bytes/characters**: the two lines have different line ending styles. After reading with the right charset, the string still has `\r\n` in its original place and `\n` at the end of the file. `readString` does not replace them with `System.lineSeparator()`.

Distinguish this from `Files.readAllLines`, `Files.lines`, or `BufferedReader.readLine()`: those line-oriented APIs return **each line's content without keeping the line terminator characters**. If the requirement is verbatim comparison, computing a checksum over text data, or preserving newline formatting, `readString` is usually more convenient (provided the file is small enough).

For Unicode, Java `String` uses UTF-16 code units. An emoji 🌍 read properly from UTF-8 is still one Unicode code point, but in a Java `String.length()` it occupies two UTF-16 code units. This **does not** mean UTF-8 decoded it incorrectly:

```java
String earth = "\uD83C\uDF0D"; // 🌍
earth.length();                           // 2 UTF-16 code units
earth.codePointCount(0, earth.length()); // 1 Unicode code point
```

When reading Unicode from a file, check the **string value** and use `codePointCount` when you actually need to count code points, rather than assuming one visible character always equals one unit of `length()`.

## 5. UTF-8 BOM: Situations to Recognize

Some UTF-8 files start with the three bytes `EF BB BF` (*byte order mark*, BOM). When using Java's `StandardCharsets.UTF_8`, the resulting string may begin with `U+FEFF`; **`Files.readString` does not automatically strip that leading character**.

For example, if a file has bytes `EF BB BF 41` (UTF-8 BOM followed by `A`), the result may be a string consisting of `U+FEFF` followed by `A`. Check with:

```java
String text = Files.readString(path, StandardCharsets.UTF_8);
boolean hasLeadingBom =
        !text.isEmpty() && text.charAt(0) == '\uFEFF';
```

If the **input specification** treats BOM as a marker to strip, you can use `text = text.substring(1)` when `hasLeadingBom` is `true`. You should not remove `U+FEFF` everywhere or automatically delete the first character without knowing the input structure. Choosing `UTF_16`, `UTF_16LE`, or `UTF_16BE` has its own rules for byte order and BOM; pick the right charset per the specific format instead of guessing.

## 6. Complete, Standalone Java 11+ Example

The program creates a temporary directory, writes files with **known** encodings, reads them back, compares the results, and deletes the test data. Because stdout only prints booleans/exception names, it stays consistent across operating systems and console encodings.

Save to **`ReadStringCharsetsDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class ReadStringCharsetsDemo {
    public static void main(String[] args) throws IOException {
        Path dir = Files.createTempDirectory("read-string-");
        Path utf8 = dir.resolve("utf8.txt");
        Path latin1 = dir.resolve("latin1.txt");
        Path empty = dir.resolve("empty.txt");
        Path bom = dir.resolve("bom.txt");

        try {
            String expected = "Xin ch\u00E0o \uD83C\uDF0D\r\nD\u00F2ng 2\n";
            Files.writeString(utf8, expected, StandardCharsets.UTF_8);
            Files.writeString(latin1, "Caf\u00E9", StandardCharsets.ISO_8859_1);
            Files.writeString(empty, "", StandardCharsets.UTF_8);
            Files.write(bom, new byte[] {
                    (byte) 0xEF, (byte) 0xBB, (byte) 0xBF, (byte) 'A'
            });

            String fromDefault = Files.readString(utf8);
            String fromExplicit = Files.readString(utf8, StandardCharsets.UTF_8);

            System.out.println("utf8-default=" + fromDefault.equals(expected));
            System.out.println("utf8-explicit=" + fromExplicit.equals(expected));
            System.out.println("line-endings-kept=" +
                    (fromDefault.contains("\r\n") && fromDefault.endsWith("\n")));
            System.out.println("latin1-correct=" +
                    Files.readString(latin1, StandardCharsets.ISO_8859_1)
                            .equals("Caf\u00E9"));

            try {
                Files.readString(latin1, StandardCharsets.UTF_8);
                System.out.println("wrong-utf8=unexpected-success");
            } catch (MalformedInputException ex) {
                System.out.println("wrong-utf8=MalformedInputException");
            }

            System.out.println("empty-is-empty=" + Files.readString(empty).isEmpty());

            String fromBom = Files.readString(bom, StandardCharsets.UTF_8);
            System.out.println("utf8-bom-retained=" +
                    (fromBom.length() == 2 && fromBom.charAt(0) == '\uFEFF'));
        } finally {
            Files.deleteIfExists(utf8);
            Files.deleteIfExists(latin1);
            Files.deleteIfExists(empty);
            Files.deleteIfExists(bom);
            Files.deleteIfExists(dir);
        }
    }
}
```

Compile and run with **JDK 11 or later**:

```bash
javac -encoding UTF-8 --release 11 ReadStringCharsetsDemo.java
java ReadStringCharsetsDemo
```

Stdout:

```text
utf8-default=true
utf8-explicit=true
line-endings-kept=true
latin1-correct=true
wrong-utf8=MalformedInputException
empty-is-empty=true
utf8-bom-retained=true
```

Result explanation:

- The first two lines show that the default overload and the `StandardCharsets.UTF_8` overload read the same Unicode data properly.
- `line-endings-kept=true` verifies that the combination of `\r\n` mid-file and `\n` at the end was not altered.
- `latin1-correct=true` shows that you must use the charset matching the written bytes.
- The `latin1` file contains byte `E9` for `é`. When attempting to decode as UTF-8, this byte forms an invalid UTF-8 sequence and leads to `MalformedInputException`. This is an **intentional error test case**; it does not mean every wrong charset choice throws an exception.
- An empty file returns an empty `String`, not `null`.
- The leading UTF-8 BOM bytes are decoded to `U+FEFF`, so `fromBom.length() == 2` when followed by `A`.
- `finally` deletes the temporary files so the example can run standalone without leaving learning data in the project directory. The `Files.writeString` calls are only used to **create verification inputs**; the main purpose is demonstrating how `readString` decodes them.

## 7. Exceptions to Handle

`Files.readString` has the signature `throws IOException`. Common issues:

| Situation | What Happens / How to Handle |
| --- | --- |
| File does not exist | May throw `NoSuchFileException` (a subclass of `IOException`); check path, working location, configuration, and file name. |
| No read permission | May throw `AccessDeniedException` or a provider/OS-related `IOException`. |
| Bytes cannot be decoded with the chosen charset | `IOException`, typically `MalformedInputException` or an appropriate character coding exception; check the charset from the data source. |
| Empty file | `readString` returns `""`; this is a normal result, not an exception. |
| Extremely large file | May hit `OutOfMemoryError`; `readString` is not intended for oversized inputs. |
| Path is a directory or unsuitable resource | The operation may fail with `IOException`; never assume every `Path` is an ordinary text file. |

Example of error handling at the I/O boundary:

```java
// Illustrative snippet inside a method; import java.io.IOException.
try {
    String content = Files.readString(path, StandardCharsets.UTF_8);
    // Process content...
} catch (IOException ex) {
    // Log appropriate path/cause and report failure to the caller.
    // Do not treat a read/decode failure as a valid empty file.
    throw ex;
}
```

`MalformedInputException` is a subtype of `IOException`; you can catch it separately when you need to inform the user that the input charset is invalid. Catch `IOException` for unified handling if deep classification is unnecessary.

**Resource management:** `Files.readString` **closes the file automatically** after reading finishes or when a read error occurs, so you do not need to open a `Reader` manually or wrap a `String` in try-with-resources. When using `Files.newBufferedReader`/`Files.lines`, closing the resource is again your code's responsibility.

## 8. Whole-File Read or Streaming Read?

`Files.readString` is convenient for reasonably sized text files: small configs, Markdown, JSON, controlled text input. It constructs the entire string in memory; for large or untrusted files, enforce a limit beforehand, because huge files can cause allocation failures.

If the goal is to **process line by line without holding the entire file** in a `String`, use `Files.newBufferedReader` with an explicit charset and close via try-with-resources:

```java
// Illustrative snippet; requires importing java.io.BufferedReader and IOException.
try (BufferedReader reader =
        Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        // Process each line without storing all lines in memory.
        System.out.println(line);
    }
}
```

Note that `readLine()` does not return line ending characters. If business logic must preserve **exact order and line ending characters**, read in character chunks with `Reader.read(char[])` or use `readString` when the file is small enough. With `Files.lines`, you must close the `Stream<String>` after use. Switching to streaming does not eliminate the need for data size limits and I/O error handling.

## 9. Common Misconceptions and Corrections

| Misconception | Correct Fact |
| --- | --- |
| "`readString(path)` uses the machine's default charset." | This overload is **always UTF-8**, by API contract. |
| "`readString` auto-detects the file's encoding." | No; the charset must come from the specification or be determined by the application. |
| "Reading with the wrong charset always throws an exception." | It can return corrupted text; only certain invalid byte sequences trigger decoding errors. |
| "Use `ISO_8859_1` for any Vietnamese display issue." | No. You must know the actual encoding; for new content, prefer UTF-8 per system contract. |
| "`readString` only takes the first line / strips newlines." | It reads the **entire file**, including line endings. |
| "`readString` opens the file and the caller must `close()` it." | The method manages closing the resource internally; the result is a `String`, not a file handle. |
| "An empty file causes an error or returns `null`." | A valid empty file returns `""`. |
| "`readString` can safely be used for any multi-GB file." | Reading the whole file can run out of memory; use streaming for large data. |
| "`Path.of("notes.txt")` automatically finds resources in `src/main/resources`." | It is a filesystem path, resolved relative to the current working directory. |
| "UTF-8 BOM is always automatically stripped." | BOM bytes can appear as `U+FEFF` at the start of the string and must be handled per the file contract. |

## 10. Checklist When Writing Code

1. **Know the path:** determine the relative/absolute `Path` and runtime environment.
2. **Know the encoding:** if the file is UTF-8, choose `Files.readString(path)` or write `StandardCharsets.UTF_8` explicitly. If the format differs, use the charset **matching the source bytes**.
3. **Preserve text verbatim when needed:** `readString` keeps decoded line ending characters; avoid accidentally calling `trim()`/`strip()` or altering line endings unless required.
4. **Distinguish errors from empty content:** handle `IOException`, and do not swallow errors and return `""` for every case.
5. **Mind Unicode and BOM:** check the resulting string, especially at the start of the file and with multi-unit UTF-16 characters.
6. **Bound scale:** use `readString` for reasonably sized files; for large data sources, stream and manage resources.
7. **Test with files of known charsets:** create fixtures with `Files.writeString(path, value, charset)` and compare strings after reading. Add cases for wrong charset, empty files, and line endings if they matter to the application.

### Official References

- [Java SE 11 — `Files.readString(Path)` and `Files.readString(Path, Charset)`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 25 — Current `Files` documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html)
- [Java SE 11 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/charset/StandardCharsets.html)