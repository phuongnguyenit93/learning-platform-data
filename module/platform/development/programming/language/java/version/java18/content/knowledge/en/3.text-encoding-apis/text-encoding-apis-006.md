# Files.readString() and Files.writeString(): UTF-8 Is Already the Contract of No-Charset Overloads

## 1. Convenience APIs for Text Files and a Common Misunderstanding About UTF-8

`Files.readString()` and `Files.writeString()` are methods on `java.nio.file.Files`, added in **Java 11**. They read an entire file's contents into a `String` or write a `CharSequence` to a file in a single call.

The key takeaway of this Java 18 lesson is: **the overloads of these two methods that do not take a `Charset` already specify UTF-8 in their API contract**. For example:

````java
String text = Files.readString(Path.of("notes.txt"));
Files.writeString(Path.of("notes.txt"), "Xin chào");
````

These two calls use UTF-8 even if the JVM's `Charset.defaultCharset()` has another value. This has been true since Java 11, before Java 18 made UTF-8 the standard default charset under JEP 400.

Therefore, two concepts must be kept separate:

- **JVM default charset:** the value returned by `Charset.defaultCharset()`, applicable to APIs that actually specify using the default charset.
- **UTF-8 in the contract of `Files.readString`/`writeString`:** the fixed choice of the no-charset overloads, not taken from the JVM's default charset.

After this lesson, you will be able to select the right overload, read and write UTF-8 reliably, use another charset when required by a file format, control overwrite/append modes, handle errors, and know when to use streaming APIs.

## 2. The Overloads and Selected Charsets

The two methods have the following main overloads:

| API | Call | Charset |
| --- | --- | --- |
| Read entire file | `Files.readString(path)` | UTF-8 per API contract |
| Read entire file | `Files.readString(path, charset)` | Passed-in charset |
| Write content | `Files.writeString(path, text, options...)` | UTF-8 per API contract |
| Write content | `Files.writeString(path, text, charset, options...)` | Passed-in charset |

These overloads have existed since Java 11 and continue to be supported on modern JDKs. When no charset is passed, the API behaves identically to passing `StandardCharsets.UTF_8`:

````java
String a = Files.readString(path);
String b = Files.readString(path, StandardCharsets.UTF_8);

// Both reads share the same UTF-8 charset contract.
````

````java
Files.writeString(path, content);
Files.writeString(path, content, StandardCharsets.UTF_8);

// Both writes share the same UTF-8 charset contract.
````

The `Charset` overloads exist to state the format explicitly when the file does not use UTF-8. For example, if a legacy system specifies an ISO-8859-1 file, pass `StandardCharsets.ISO_8859_1` instead of trying to change the JVM-wide default charset.

## 3. Why Is This Not a Consequence of JEP 400?

JEP 400 — UTF-8 by Default — took effect in Java 18 and set UTF-8 as the default charset in standard Java SE configurations. That change affects APIs that rely on the default charset.

`Files.readString(path)` and `Files.writeString(path, text)` have had their own UTF-8 contract since Java 11. They did not have to wait for JEP 400 to have UTF-8 behavior.

You can inspect the two independent values:

````java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

System.out.println(Charset.defaultCharset());
System.out.println(StandardCharsets.UTF_8);
````

In a standard JDK 18+ configuration, the first line usually prints `UTF-8`. However, that does not mean every API without a charset parameter uses UTF-8. One API may use the default charset, another may mandate UTF-8, and another may require a charset from configuration or a protocol.

### Behavior Comparison

| Call | Charset |
| --- | --- |
| `Files.readString(path)` | Fixed UTF-8 per contract |
| `Files.readString(path, charset)` | Passed `charset` |
| `Files.writeString(path, text)` | Fixed UTF-8 per contract |
| `Files.writeString(path, text, charset)` | Passed `charset` |
| `new String(bytes)` | `Charset.defaultCharset()` |
| `text.getBytes()` | `Charset.defaultCharset()` |
| `new InputStreamReader(input)` | `Charset.defaultCharset()` |
| `new OutputStreamWriter(output)` | Usually default charset; exception for `PrintStream` |

Therefore, do not infer an API's charset solely from whether an overload takes a `Charset` parameter. Read the Javadoc of the exact method.

## 4. Reading Files with `Files.readString()`

### 4.1. Reading UTF-8 Using the Default Overload

````java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path config = Path.of("config.txt");

try {
    String content = Files.readString(config);
    System.out.println(content);
} catch (IOException e) {
    // Handle file read errors or invalid UTF-8 data.
    throw new IllegalStateException("Cannot read config", e);
}
````

There is no need to manually create a `FileReader`, `InputStreamReader`, or `BufferedReader` when you only need the entire content of a moderately sized file. `Files.readString` automatically manages opening and closing the file during the read.

### 4.2. Reading with a Specific Charset

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path legacyFile = Path.of("legacy-export.txt");

String content = Files.readString(
        legacyFile,
        StandardCharsets.ISO_8859_1);
````

Only use a charset specified by the file format or the producing system. Do not arbitrarily choose ISO-8859-1, Windows-1252, or another charset just because it makes a few characters look "seemingly right."

### 4.3. `readString` Preserves Line Content

`Files.readString` reads the entire content, including line-ending characters in the middle and at the end of the file. For example, if a file has UTF-8 bytes corresponding to:

````text
line one\r\n
line two\n
line three
````

The resulting string still contains `\r\n` between line one and line two, `\n` between line two and line three, and does not add a trailing newline.

This differs from `BufferedReader.readLine()` or `Files.readAllLines()`, which split lines and omit line terminators from each element. If you need to preserve newlines for comparison, parsing, or rewriting, `readString` is a convenient choice.

## 5. Writing Files with `Files.writeString()`

### 5.1. Writing UTF-8 per API Contract

````java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path report = Path.of("report.txt");
String content = "Báo cáo\nTiếng Việt có dấu 🌍\n";

try {
    Files.writeString(report, content);
} catch (IOException e) {
    throw new IllegalStateException("Cannot write report", e);
}
````

The overload without a charset encodes the content in UTF-8. The content is written exactly as provided in the string, including any line-ending characters already inside the string.

`Files.writeString` **does not automatically add a newline** after the content. If the file should end with a newline, add `\n`, `\r\n`, or `System.lineSeparator()` depending on the format contract.

### 5.2. Writing with Another Charset

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path export = Path.of("partner-export.txt");

Files.writeString(
        export,
        "café",
        StandardCharsets.ISO_8859_1);
````

If the target charset cannot represent the content, the API throws `IOException` due to an encoding error. For instance, ISO-8859-1 cannot represent `🌍`. Do not silently change the charset just to get the data written if doing so breaks the contract with the receiving system.

## 6. File Open Mode: Overwrite or Append?

`Files.writeString` accepts `OpenOption`s as its trailing parameters. When **no options are passed**, the default behavior is equivalent to:

- `CREATE`: create the file if it does not exist.
- `TRUNCATE_EXISTING`: if the file already exists, truncate its content to 0 bytes before writing.
- `WRITE`: open the file for writing.

Therefore, the call:

````java
Files.writeString(path, "Nội dung mới");
````

typically means creating a new file or **replacing the entire content** of an existing file. It is not append.

### 6.1. Appending UTF-8 Content

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path log = Path.of("events.log");

Files.writeString(
        log,
        "Sự kiện mới\n",
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND);
````

The no-charset overload still uses UTF-8. `CREATE` allows creating the file if absent; `APPEND` writes content at the end of the file. If another charset is needed, add the `Charset` argument before the `OpenOption`s:

````java
Files.writeString(
        log,
        "Sự kiện cũ\n",
        StandardCharsets.ISO_8859_1,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND);
````

Do not mix charsets when appending to the same file. If the beginning of the file is UTF-8, appended content must also be UTF-8; if the file uses another charset, continue using that exact charset or transcode the entire file in a controlled manner.

### 6.2. Append Does Not Automatically Add Delimiters

`APPEND` only specifies writing at the end of the file. If the old content does not end with a newline, new content may stick right next to it:

````java
// If the old file ends with "old" without a newline,
// the result may become "oldnew".
Files.writeString(
        log,
        "new",
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND);
````

The application must manage record delimiters itself, such as `"\n"` or `System.lineSeparator()`, according to the actual format.

### 6.3. Valid Option Combinations

| Goal | Common Options |
| --- | --- |
| Create new or overwrite file | Pass no options |
| Append, create if absent | `CREATE`, `APPEND` |
| Write only if file does not yet exist | `CREATE_NEW` |
| Write to an existing file, do not create new | `WRITE`, `TRUNCATE_EXISTING` |

`APPEND` cannot be combined with `TRUNCATE_EXISTING`. Passing an invalid option combination throws `IllegalArgumentException`. When specifying options, deliberately understand each option's effect instead of assuming the API automatically supplies all defaults.

## 7. Reading and Writing in a Complete Program

The following example creates a temporary file, writes UTF-8, appends a line, reads it back using the default overload, and verifies the content. It uses `Path.of`, `Files.readString`, and `Files.writeString`, all available since Java 11.

````java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FilesStringDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("files-string-", ".txt");

        try {
            // Write initial content; defaults to UTF-8 and overwrite.
            Files.writeString(file, "Cà phê\n");

            // Append more content; still UTF-8 per overload contract.
            Files.writeString(
                    file,
                    "Tiếng Việt 🌍\n",
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND);

            // Read entire content using UTF-8 per contract.
            String actual = Files.readString(file);
            String expected = "Cà phê\nTiếng Việt 🌍\n";

            if (!expected.equals(actual)) {
                throw new AssertionError("Read-back content does not match");
            }

            System.out.println(actual);
            System.out.println("Round-trip OK");
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
````

To inspect the actual bytes, you can read the file's bytes and print hex:

````java
import java.util.HexFormat;

byte[] bytes = Files.readAllBytes(file);
System.out.println(HexFormat.of().formatHex(bytes));
````

`HexFormat` has been available since Java 17. Inspecting bytes is useful when verifying that a file adheres to the UTF-8 contract rather than just looking at characters displayed in a terminal, where console encoding may follow separate rules.

## 8. Handling Malformed Data and I/O Errors

### 8.1. Input Bytes Are Not Valid UTF-8

`Files.readString(path)` uses UTF-8 and throws `IOException` if it encounters malformed or unmappable byte sequences. It does not silently guess another charset and does not replace invalid bytes with an arbitrary display character.

For example, a standalone byte `E9` is not a valid UTF-8 sequence:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("invalid-utf8.bin");

try {
    String text = Files.readString(file);
} catch (java.io.IOException e) {
    // May be an I/O error or invalid UTF-8 bytes.
    System.err.println("Cannot read content as UTF-8: " + e);
}
````

If the file was actually created in ISO-8859-1, use the charset overload:

````java
import java.nio.charset.StandardCharsets;

String text = Files.readString(
        file,
        StandardCharsets.ISO_8859_1);
````

Charset selection must rely on a contract or trustworthy metadata, not on trying multiple charsets until the output looks plausible.

### 8.2. Unencodable Characters When Writing

When calling the overload with a charset, if the content cannot be encoded in that charset, `Files.writeString` throws `IOException`. For example:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Files.writeString(
        Path.of("ascii.txt"),
        "Tiếng Việt",
        StandardCharsets.US_ASCII);
````

US-ASCII cannot represent Vietnamese characters. Choose the right encoding per the receiving system, or reject the data if the contract forbids character replacement.

### 8.3. I/O Errors Can Occur After a File Has Been Created or Truncated

`Files.writeString` guarantees closing the file after writing finishes or when an error occurs, but it is not a transaction. When overwriting an existing file, an error may occur after the file has already been truncated or partially written.

For important configurations or data, consider a safer workflow:

1. Write the complete content to a temporary file on the same filesystem.
2. Close the file and verify its content.
3. Move the temporary file to the target location using `Files.move`, requesting `ATOMIC_MOVE` if the filesystem supports it and the business logic needs atomic replacement.
4. Handle cases where atomic move is unsupported or the target file cannot be replaced under platform policies.

Do not treat a single `writeString` call as an atomic transaction or a guarantee that data has been physically synced to storage media.

## 9. When Should You Not Use `readString`/`writeString`?

These two APIs are very convenient when the entire content fits comfortably in a single `String`. However, `readString` reads **the entire file into memory**. The Javadoc explicitly states the method is not intended for very large files; extremely large files can cause `OutOfMemoryError`, for example exceeding around 2 GB.

Use streaming APIs if:

- The file is large and the entire content cannot be kept in the heap.
- You need to process line by line or chunk by chunk.
- You want control over read/write and flush timing.
- You need to process data incrementally from a file or pipeline.

UTF-8 streaming example:

````java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("large-input.txt");
Path target = Path.of("filtered-output.txt");

try (BufferedReader reader =
             Files.newBufferedReader(source, StandardCharsets.UTF_8);
     BufferedWriter writer =
             Files.newBufferedWriter(target, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        if (line.contains("ERROR")) {
            writer.write(line);
            writer.newLine();
        }
    }
}
````

`Files.newBufferedReader` and `Files.newBufferedWriter` also allow passing an explicit charset. They suit processing large files line by line, whereas `readString`/`writeString` suit moderately sized content.

## 10. Distinguishing Similarly Named Files APIs

| API | Behavior |
| --- | --- |
| `Files.readString(path)` | Reads entire file into one `String`, UTF-8 |
| `Files.readString(path, charset)` | Reads entire file using specified charset |
| `Files.readAllLines(path)` | Reads lines into `List<String>`, UTF-8; line endings are excluded from each element |
| `Files.readAllBytes(path)` | Reads raw bytes, no charset decoding |
| `Files.writeString(path, text)` | Writes exact string content, UTF-8; does not add a newline |
| `Files.writeString(path, text, charset)` | Writes exact string content using specified charset |
| `Files.write(path, lines)` | Writes each element as a line and adds the platform line separator |
| `Files.write(path, bytes)` | Writes raw bytes, no text encoding |

Do not replace `readString` with `readAllBytes` followed by `new String(bytes)` if explicit UTF-8 is the goal. `new String(bytes)` uses the JVM's default charset; if you want to decode bytes manually, you must pass the charset:

````java
String text = new String(bytes, StandardCharsets.UTF_8);
````

However, if the goal is simply to read a UTF-8 text file into a string, `Files.readString(path)` expresses intent more clearly and has an explicit charset contract.

## 11. Testing Independent of the Default Charset

A good test verifies both content and bytes without relying on `Charset.defaultCharset()`:

````java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

Path file = Files.createTempFile("utf8-contract-", ".txt");

try {
    String text = "café - Tiếng Việt 🌍";
    Files.writeString(file, text);

    byte[] actual = Files.readAllBytes(file);
    byte[] expected = text.getBytes(StandardCharsets.UTF_8);

    if (!Arrays.equals(expected, actual)) {
        throw new AssertionError("writeString did not produce expected UTF-8 bytes");
    }

    String restored = Files.readString(file);
    if (!text.equals(restored)) {
        throw new AssertionError("readString did not restore exact content");
    }
} finally {
    Files.deleteIfExists(file);
}
````

The test confirms that the no-charset overloads follow UTF-8. To verify that this behavior is not confused with the default charset, you can run the program in a test environment supporting a compatibility default charset configuration; the byte output of `Files.writeString(path, text)` must still be UTF-8, while APIs that genuinely use the default charset may produce different results.

You should add cases for:

1. Empty file and non-existent file.
2. File containing Vietnamese, emojis, and `\r\n`, `\n` newlines.
3. File with malformed UTF-8 bytes, verifying `IOException`.
4. Writing with a charset unable to represent the content, verifying encoding error.
5. Overwrite, append, `CREATE_NEW`, and existing destination file.
6. Large file to decide on switching to streaming.

## 12. Common Misconceptions

- **"Java 18 is what made `Files.readString(path)` use UTF-8."** False. The API has existed since Java 11 and the no-charset overload already specified UTF-8 prior to Java 18.
- **"`Files.readString(path)` uses `Charset.defaultCharset()`."** False. It is equivalent to the overload passing `StandardCharsets.UTF_8`.
- **"Every Java API that leaves out charset uses UTF-8."** False. Contracts depend on each API; no-argument `new String(bytes)` and `getBytes()` still depend on the default charset.
- **"`writeString` automatically adds a newline."** False. It writes characters exactly as supplied in the string.
- **"`writeString` appends by default."** False. If no options are passed, an existing file is truncated.
- **"Reading a file with invalid UTF-8 will auto-guess the charset."** False. `readString` throws `IOException` when encountering malformed or unmappable bytes.
- **"`readString` is suitable for any large file."** False. The method loads the entire content into a `String`; use streaming for large files.
- **"Finishing a write means the file was updated atomically."** False. `writeString` does not provide transactions and errors can happen after the file has been created or truncated.

## 13. Official References

- [Files — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): contracts for `readString`, `writeString`, charsets, `OpenOption`, I/O errors, and size limits.
- [StandardOpenOption — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/StandardOpenOption.html): `CREATE`, `CREATE_NEW`, `APPEND`, `TRUNCATE_EXISTING`, `WRITE`.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change from Java 18 and scope of impact.
- [StandardCharsets — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets such as UTF-8, ISO-8859-1, and US-ASCII.
