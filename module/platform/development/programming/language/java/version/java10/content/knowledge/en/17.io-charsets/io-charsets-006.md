# PrintStream Accepting Charset When Writing to Streams or Files

## 1. Why Does PrintStream Need an Explicit Charset?

`java.io.PrintStream` is a convenient output class: it supports `print`, `println`, `printf`, `format`, and many Java data types. It wraps an `OutputStream` to send data down a **byte stream**, yet before writing text, it must convert Java's Unicode characters into bytes using a **charset**.

Since **Java 10**, `PrintStream` includes additional constructors taking `java.nio.charset.Charset` directly. The three key forms:

~~~java
// Constructor signatures of java.io.PrintStream, Java 10+:
new PrintStream(outputStream, autoFlush, charset);
new PrintStream(file, charset);
new PrintStream(fileName, charset);
~~~

Here `outputStream` has type `OutputStream`, `autoFlush` is `boolean`, `file` is `java.io.File`, `fileName` is `String`, and `charset` is `java.nio.charset.Charset`.

These constructors still exist and are supported on modern JDKs. They allow selecting an encoding with a type-checked object such as `StandardCharsets.UTF_8`, rather than relying on the JVM's default encoding or a `String` charset name.

**Quick example:**

~~~java
// Illustrative snippet inside a method, with appropriate imports.
var bytes = new ByteArrayOutputStream();

try (var printer = new PrintStream(
        bytes, false, StandardCharsets.UTF_8)) {
    printer.print("Tiếng Việt: Hà Nội");
}

String restored = bytes.toString(StandardCharsets.UTF_8);
System.out.println(restored.equals("Tiếng Việt: Hà Nội")); // true
~~~

Data is encoded to bytes as UTF-8, then read back using the matching UTF-8 charset. The example uses an in-memory buffer so verification does not depend on terminal fonts or charsets.

**Principle:** writer and reader must agree on the encoding. A character string can look right inside a Java program yet become corrupted text if UTF-8 bytes are decoded under a different charset.

## 2. Three `Charset`-Taking Constructors Added in Java 10

### 2.1. Writing to an OutputStream

~~~java
PrintStream(OutputStream out, boolean autoFlush, Charset charset)
~~~

- `out`: byte stream receiving data, such as `ByteArrayOutputStream`, `FileOutputStream`, or an application-owned network stream.
- `autoFlush`: enables/disables automatic flushing on events defined for `PrintStream`.
- `charset`: encoding used to convert **printed characters** into bytes.

~~~java
// Snippet inside a method.
OutputStream out = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        out, true, StandardCharsets.UTF_8)) {
    ps.println("Xin chào");
}
~~~

This constructor takes all **three arguments**. On Java 17, there is **no** two-argument constructor `new PrintStream(out, StandardCharsets.UTF_8)` taking only `OutputStream` and `Charset`. To write to a stream with a Charset, supply the `autoFlush` flag.

Using `PrintStream` to wrap an OutputStream fits when you want `println`, formatting, and full control over where bytes are sent. Do not mistake PrintStream for an API returning a pure character `Writer`: it is a subclass of `FilterOutputStream`.

### 2.2. Writing Directly by File Name

~~~java
PrintStream(String fileName, Charset charset) throws IOException
~~~

~~~java
// Illustrative snippet inside a method declaring throws IOException.
try (PrintStream ps = new PrintStream(
        "report.txt", StandardCharsets.UTF_8)) {
    ps.println("Báo cáo");
}
~~~

The `fileName` constructor creates a PrintStream writing to a file using the chosen charset. If the file already exists, old content is **truncated to length 0**; if it does not exist, the file is created when system conditions permit. It does **not** default to append mode.

**Caution:** with real data, do not carelessly use example file names that overwrite important files. The complete program in Section 9 creates a temporary file and cleans it up safely.

### 2.3. Writing Directly with File

~~~java
PrintStream(File file, Charset charset) throws IOException
~~~

~~~java
// Illustrative snippet, java.io.File and java.nio.charset.StandardCharsets.
File file = new File("notes.txt");

try (PrintStream ps = new PrintStream(
        file, StandardCharsets.UTF_8)) {
    ps.print("Một dòng UTF-8");
}
~~~

Compared to the file-name variant, this constructor takes an existing `File` object. The key rules remain the same: the charset is explicit and the destination file is truncated if it already exists.

### Quick Comparison Table

| Constructor | Since Java | Destination | Specified Charset | autoFlush |
| --- | --- | --- | --- | --- |
| `PrintStream(OutputStream)` | Before 10 | Byte stream | Default/depends on constructor | No |
| `PrintStream(OutputStream, boolean)` | Before 10 | Byte stream | Default/depends on constructor | Per argument |
| `PrintStream(OutputStream, boolean, String encoding)` | Before 10 | Byte stream | String encoding name | Per argument |
| `PrintStream(OutputStream, boolean, Charset)` | **10** | Byte stream | Charset object | Per argument |
| `PrintStream(String, Charset)` | **10** | File by name | Charset object | Not auto-enabled |
| `PrintStream(File, Charset)` | **10** | File object | Charset object | Not auto-enabled |

The older `String`-name constructors **still exist**—do not claim they were removed. The `Charset` forms express the encoding more clearly and avoid typos when using `StandardCharsets` constants.

## 3. Charset, Unicode, and Bytes: The Conversion Mechanism

Java `String` stores Unicode text data. When `PrintStream` prints text, it must convert each character sequence into bytes through an *encoder* for the chosen Charset.

For example, the letter `"é"`:

- In UTF-8, this character takes **2 bytes**.
- In ISO-8859-1, that character takes **1 byte**.
- In US-ASCII, that character **cannot be represented** in the encoding.

~~~java
// Illustrative snippet inside a method.
String word = "café";

byte[] utf8 = word.getBytes(StandardCharsets.UTF_8);
byte[] latin1 = word.getBytes(StandardCharsets.ISO_8859_1);

System.out.println(utf8.length);   // 5: c a f (1 byte each) + é (2).
System.out.println(latin1.length); // 4: c a f é (1 byte each).
~~~

**Do not confuse Charset with font:** Charset determines the **bytes** produced. The font/terminal determines how glyphs are displayed on screen. Even with valid UTF-8 bytes, a terminal decoding with another charset or lacking glyph support can display text wrongly.

### 3.1. Writing Valid UTF-8 Text and Decoding Properly

~~~java
// Inside a method, requires importing java.util.Arrays.
String original = "Tiếng Việt";
var target = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        target, false, StandardCharsets.UTF_8)) {
    ps.print(original);
}

byte[] actual = target.toByteArray();

System.out.println(Arrays.equals(
        actual, original.getBytes(StandardCharsets.UTF_8)
)); // true

System.out.println(original.equals(
        new String(actual, StandardCharsets.UTF_8)
)); // true
~~~

`ByteArrayOutputStream` itself carries no charset; it only holds bytes. `PrintStream` chooses how bytes are encoded; the reading side chooses how they are decoded. If both sides disagree, the resulting text may not match the original.

### 3.2. Writing with Another Charset Is Valid If Both Sides Agree

~~~java
String original = "café";
var bytes = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        bytes, false, StandardCharsets.ISO_8859_1)) {
    ps.print(original);
}

String restored = new String(
        bytes.toByteArray(), StandardCharsets.ISO_8859_1);

System.out.println(original.equals(restored)); // true
~~~

Because `"café"` is fully representable in ISO-8859-1, writing and reading with the same charset produces the exact result. "Always use UTF-8" is a good choice for many modern text formats, yet if a protocol/receiver mandates another charset, follow that protocol.

### 3.3. Standard Charsets to Know

`java.nio.charset.StandardCharsets` provides built-in constants guaranteed by standard Java, such as:

- `StandardCharsets.UTF_8`: Unicode UTF-8, the common choice for modern text files and protocols.
- `StandardCharsets.UTF_16`: Unicode UTF-16 with the charset's byte-order rules.
- `StandardCharsets.UTF_16LE` and `UTF_16BE`: explicit byte order.
- `StandardCharsets.US_ASCII`: 7-bit ASCII character set.
- `StandardCharsets.ISO_8859_1`: Latin-1 encoding, which cannot cover all Vietnamese characters.

When a charset must come from dynamic configuration, use `Charset.forName(name)` after validating the name and allowed policy. For fixed UTF-8, `StandardCharsets.UTF_8` is easier to read and avoids lookups.

## 4. Key Difference: print/println Process Characters, write Sends Bytes

### 4.1. print(String) Encodes Using PrintStream's Charset

~~~java
var bytes = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        bytes, false, StandardCharsets.UTF_8)) {
    ps.print("é");
}

System.out.println(bytes.size()); // 2: letter é in UTF-8.
~~~

The `print` and `println` overloads use PrintStream's encoding/charset to turn text representations into bytes. `printf`/`format` likewise format text and encode it with PrintStream's charset.

### 4.2. write(byte[]) Does Not Re-Encode Existing Bytes

~~~java
var bytes = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        bytes, false, StandardCharsets.UTF_8)) {
    ps.write(new byte[] {65, 66, 67});
}

System.out.println(bytes.toString(StandardCharsets.UTF_8)); // ABC
~~~

Here bytes `65, 66, 67` are written directly. They match the ASCII bytes for `A, B, C`, yet that is not because PrintStream transcoded characters.

**Common pitfall:**

~~~java
// Anti-pattern: bytes already encoded in ISO-8859-1,
// PrintStream with UTF-8 does NOT auto-convert from Latin-1 to UTF-8.
var latin1Bytes = "café".getBytes(StandardCharsets.ISO_8859_1);

try (PrintStream ps = new PrintStream(
        outputStream, false, StandardCharsets.UTF_8)) {
    ps.write(latin1Bytes);
}
~~~

`outputStream` is an OutputStream provided by the application. The destination stream receives **Latin-1 bytes**, not UTF-8 bytes, even though the wrapper was constructed with `StandardCharsets.UTF_8`. If the goal is UTF-8 text, print a **String** via `ps.print(...)` or decode the input bytes with the right charset and re-encode to UTF-8.

### 4.3. print(Object) Does Not Automatically Produce JSON

`PrintStream.print(Object)` uses the string representation (typically via `String.valueOf` / `toString`), rather than serializing objects into JSON, XML, or a protocol format. Charset only changes **how the string is written as bytes**, not the structural content.

If a system requires JSON/CSV with specific escaping, ordering, locale, or schema, produce the formatted content **first**, then use PrintStream or a Writer to write it with the declared charset.

## 5. Writing to Files: UTF-8, Truncation, Appending, and Resource Cleanup

### 5.1. Opening Files with Charset Constructors

~~~java
// Illustrative snippet inside a method declaring throws IOException.
Path path = Path.of("report.txt");

try (PrintStream ps = new PrintStream(
        path.toFile(), StandardCharsets.UTF_8)) {
    ps.println("Báo cáo UTF-8");
}
~~~

With the `(File, Charset)` constructor, PrintStream creates/writes the file and **overwrites any existing file content**. `try-with-resources` closes the stream on both normal exit and when an exception is thrown in the body, preventing resource leaks.

`PrintStream(String fileName, Charset charset)` behaves identically for a file name.

### 5.2. Append Mode Must Configure the OutputStream Separately

If you want to **append to the end of the file** instead of truncating:

~~~java
// Snippet inside a method declaring throws IOException.
Path path = Path.of("report.txt");

try (PrintStream ps = new PrintStream(
        Files.newOutputStream(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.APPEND
        ),
        false,
        StandardCharsets.UTF_8
)) {
    ps.println("Appended line");
}
~~~

Here `Files.newOutputStream` is what controls `CREATE`/`APPEND`. The `PrintStream(OutputStream, boolean, Charset)` constructor merely wraps the already opened byte stream. Do not assume setting `autoFlush=true` enables appending: **autoFlush is not append**.

When overwriting a file through `Files` APIs, use appropriate `StandardOpenOption` values such as `CREATE`, `TRUNCATE_EXISTING`, and `WRITE` per contract. For important files, consider writing to a temporary file and replacing in a controlled manner so partial content is not left behind on failure.

### 5.3. Writing and Reading Must Use Matching Charsets

~~~java
// Illustrative snippet inside a method, Java 17+.
Path path = Path.of("example.txt");
String content = "Tiếng Việt";

try (PrintStream ps = new PrintStream(
        path.toFile(), StandardCharsets.UTF_8)) {
    ps.print(content);
}

String restored = Files.readString(path, StandardCharsets.UTF_8);
System.out.println(content.equals(restored)); // true
~~~

The snippet uses `example.txt` for illustration; real applications must consider paths and existing data. The complete program in Section 9 uses `Files.createTempFile` so learner files are never touched.

### 5.4. Do Not Close System-Provided System.out or System.err

~~~java
// Do not use try-with-resources to close System.out:
// try (PrintStream ps = System.out) {
//     ps.println("Hello");
// }
~~~

`System.out` and `System.err` are standard streams managed by the runtime environment. Closing them can break subsequent print statements in the application.

If you create **a new PrintStream wrapping System.out**, closing that wrapper may also close the underlying stream it owns. When you merely want to print Unicode to the terminal, consider the actual charset of the console/redirected stdout and appropriate configuration; do not assume forcing UTF-8 on a wrapper will make every terminal display properly.

## 6. What Does autoFlush Do?

The byte-stream constructor accepts `boolean autoFlush`:

~~~java
new PrintStream(out, true, StandardCharsets.UTF_8);
new PrintStream(out, false, StandardCharsets.UTF_8);
~~~

When `autoFlush=true`, PrintStream can flush the underlying stream automatically on events specified in the Javadoc: writing a byte array, invoking one of the `println` methods, or writing a newline character/byte `'\n'` per the API's rules.

**Avoid confusion:**

- `autoFlush=true` **does not** mean "every character is immediately persisted durably to disk".
- `flush()` pushes data through API buffers down to the underlying OutputStream, **without guaranteeing fsync or durability** on storage hardware.
- `autoFlush=false` does not guarantee data has not yet been written; depending on stream/buffering, bytes may already have passed downward. To complete writes, call `flush()`/`close()` per lifecycle.
- `autoFlush` only controls flushing—it **does not change the charset**, open files in append mode, or alter text formatting.

~~~java
// Common configuration example for an application-owned OutputStream:
try (PrintStream ps = new PrintStream(
        outputStream, true, StandardCharsets.UTF_8)) {
    ps.println("READY");
}
~~~

If `outputStream` is a network socket or specialized stream, flushing can affect latency and throughput. When writing many lines to large files, choose `autoFlush` based on latency/buffering needs rather than setting true unconditionally.

### println and Newline Characters

`println()` uses the line terminator of the Java runtime environment. Do not assume the final byte of every `println` is always a single `0A` byte on all platforms. If a protocol requires **exact `\r\n` (CRLF)** or **`\n` (LF)**, write the protocol's line separator explicitly instead of relying on the host's default line separator.

For platform-independent text testing, compare with `System.lineSeparator()` when using `println`, or use `print(...)` without a newline if the goal is verifying UTF-8 bytes.

## 7. I/O Errors: PrintStream Uses checkError, Not Throwing IOException on print

A notable difference from many other stream/writer APIs is that **PrintStream's write methods do not throw checked `IOException` on I/O errors**. Instead, `PrintStream` sets an **internal error flag**, inspectable via `checkError()`.

~~~java
// Illustrative snippet with a provided OutputStream:
try (PrintStream ps = new PrintStream(
        outputStream, true, StandardCharsets.UTF_8)) {
    ps.println("data");

    if (ps.checkError()) {
        throw new IllegalStateException("PrintStream output failed");
    }
}
~~~

`checkError()` also flushes an open stream before checking the status. If writing to the destination fails, the error flag becomes true and stays set until cleared via the class's protected mechanism. Never treat "`println` did not throw an exception" as proof the file was written successfully.

### Note on File Constructors

The `PrintStream(File, Charset)` and `PrintStream(String, Charset)` constructors declare `throws IOException` **when opening or creating the file**. This **differs** from how `print`/`println` report I/O errors through the error flag after the stream has been constructed.

Thus, I/O handling often requires both:

- `try/catch` or `throws IOException` for **opening/creating the file**.
- Checking `checkError()` when the application needs to know if a **write error** occurred.

Production code sensitive to data loss must also consider flush/device sync/temporary-file staging, depending on the underlying OutputStream's capabilities. `checkError()==false` only means PrintStream has not observed an error, not that data is durably persisted on disk.

### Comparison with Files.newBufferedWriter

~~~java
// When text I/O with checked IOException is desired:
try (BufferedWriter writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("Tiếng Việt");
    writer.newLine();
}
~~~

`BufferedWriter` and many `Writer` methods report `IOException` directly on write operations, making them suitable when write error-handling policy must be explicit via checked exceptions. `PrintStream` is convenient for `print`/`printf`, provided you remember its error-reporting model.

## 8. Unencodable Characters: PrintStream Replaces Without Reporting Encoding Errors

`PrintStream` is documented in the Javadoc to **replace malformed or unmappable character sequences with the charset's default replacement character/string**. It has no option on its `Charset` constructors to force unencodable characters to throw an exception.

Example:

~~~java
// The letter é does not exist in US-ASCII.
var bytes = new ByteArrayOutputStream();

try (PrintStream ps = new PrintStream(
        bytes, false, StandardCharsets.US_ASCII)) {
    ps.print("café");
}

String restored = new String(
        bytes.toByteArray(), StandardCharsets.US_ASCII);

System.out.println(restored.equals("café")); // false
~~~

Data is not preserved: `US_ASCII` cannot encode `é`. Do not confuse this with `checkError()`; character replacement under encoding policy is **not necessarily** an I/O error reflected by PrintStream's flag.

**If you need an error reported instead of replacement**, use a `CharsetEncoder` with `CodingErrorAction.REPORT` and an appropriate API such as `OutputStreamWriter`:

~~~java
// Illustrative snippet inside a method declaring throws IOException.
var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Writer writer = new OutputStreamWriter(
        outputStream, encoder)) {
    writer.write("café"); // May throw UnmappableCharacterException.
}
~~~

This is **illustrative code** for encoding error reporting; `outputStream` must be declared/provided by the application. Since `é` is outside US-ASCII, the encoder in `REPORT` mode causes the write operation to fail instead of silently substituting another character.

The exact policy is a business requirement: for critical data needing exact round-trips, do not rely on replacement. For general log text, UTF-8 usually fits well and represents most valid Unicode text; malformed input still warrants attention if absolute accuracy is required.

## 9. Complete Java 17+ Program Ready to Compile and Run

The program below tests:

1. Writing Vietnamese text to a **ByteArrayOutputStream** via `PrintStream(OutputStream, boolean, Charset)`.
2. Verifying exact **UTF-8 bytes** and round-trip decoding.
3. Writing to a **temporary file** using `PrintStream(File, Charset)`, then checking bytes and content.
4. Using `PrintStream(String, Charset)` to prove reopening a file by name **truncates** prior content.
5. Comparing ISO-8859-1 encoding and data loss when choosing US-ASCII.
6. Testing `autoFlush` with an OutputStream counting flush calls.
7. Simulating an OutputStream throwing IOException to verify `checkError()`.

File **`PrintStreamCharsetDemo.java`**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class PrintStreamCharsetDemo {

    static final class CountingOutputStream extends ByteArrayOutputStream {
        int flushCalls;

        @Override
        public void flush() throws IOException {
            super.flush();
            flushCalls++;
        }
    }

    public static void main(String[] args) throws IOException {
        String text = "Tiếng Việt: Hà Nội ☕";

        // 1) Write to an in-memory byte buffer with explicit UTF-8.
        var memory = new ByteArrayOutputStream();

        try (PrintStream ps = new PrintStream(
                memory, false, StandardCharsets.UTF_8)) {
            ps.print(text);
        }

        byte[] written = memory.toByteArray();

        System.out.println("memoryTextMatch="
                + text.equals(new String(
                        written, StandardCharsets.UTF_8)));
        System.out.println("memoryBytesMatch="
                + Arrays.equals(
                        written, text.getBytes(StandardCharsets.UTF_8)));

        // 2) Write to a temporary file using File + Charset.
        Path temp = Files.createTempFile(
                "printstream-charset-", ".txt");

        try {
            try (PrintStream ps = new PrintStream(
                    temp.toFile(), StandardCharsets.UTF_8)) {
                ps.print(text);
                if (ps.checkError()) {
                    throw new IOException("file output failed");
                }
            }

            System.out.println("fileTextMatch="
                    + text.equals(Files.readString(
                            temp, StandardCharsets.UTF_8)));
            System.out.println("fileBytesMatch="
                    + Arrays.equals(
                            Files.readAllBytes(temp),
                            text.getBytes(StandardCharsets.UTF_8)));

            // 3) Reopening by String fileName overwrites rather than appending.
            try (PrintStream ps = new PrintStream(
                    temp.toString(), StandardCharsets.UTF_8)) {
                ps.print("NEW");
            }
            System.out.println("fileTruncated="
                    + "NEW".equals(Files.readString(
                            temp, StandardCharsets.UTF_8)));
        } finally {
            Files.deleteIfExists(temp);
        }

        // 4) Same text, different bytes across Charsets.
        String cafe = "café";
        var latin1 = new ByteArrayOutputStream();

        try (PrintStream ps = new PrintStream(
                latin1, false, StandardCharsets.ISO_8859_1)) {
            ps.print(cafe);
        }

        System.out.println("latin1RoundTrip="
                + cafe.equals(new String(
                        latin1.toByteArray(),
                        StandardCharsets.ISO_8859_1)));
        System.out.println("latin1Bytes=" + latin1.size());

        var ascii = new ByteArrayOutputStream();
        try (PrintStream ps = new PrintStream(
                ascii, false, StandardCharsets.US_ASCII)) {
            ps.print(cafe);
        }

        System.out.println("asciiRoundTrip="
                + cafe.equals(new String(
                        ascii.toByteArray(),
                        StandardCharsets.US_ASCII)));

        // 5) autoFlush calls flush on the underlying stream upon println.
        var counting = new CountingOutputStream();

        try (PrintStream ps = new PrintStream(
                counting, true, StandardCharsets.UTF_8)) {
            ps.println("line");
            System.out.println("autoFlushTriggered="
                    + (counting.flushCalls > 0));
        }

        // 6) Write errors are reflected through checkError.
        OutputStream failing = new OutputStream() {
            @Override
            public void write(int value) throws IOException {
                throw new IOException("simulated write failure");
            }
        };

        try (PrintStream ps = new PrintStream(
                failing, true, StandardCharsets.UTF_8)) {
            ps.print("X");
            System.out.println("writeErrorDetected=" + ps.checkError());
        }
    }
}
~~~

**Compile:** save the source file as UTF-8, then run on JDK 17 or newer supporting `--release 17`:

~~~bash
javac -encoding UTF-8 --release 17 PrintStreamCharsetDemo.java
java PrintStreamCharsetDemo
~~~

**Exact stdout**, using only ASCII characters so it does not depend on the terminal's Unicode rendering capabilities:

~~~text
memoryTextMatch=true
memoryBytesMatch=true
fileTextMatch=true
fileBytesMatch=true
fileTruncated=true
latin1RoundTrip=true
latin1Bytes=4
asciiRoundTrip=false
autoFlushTriggered=true
writeErrorDetected=true
~~~

### Explanation of Each Output Group

**(1) memoryTextMatch / memoryBytesMatch:** `PrintStream` receives `StandardCharsets.UTF_8` and produces the string's exact UTF-8 bytes. Decoding with the same charset recovers the original string, and comparing byte arrays with `Arrays.equals` also returns `true`.

**(2) fileTextMatch / fileBytesMatch:** the `(File, Charset)` constructor wrote data to the temporary file. `Files.readString(..., UTF_8)` reads the exact content; the byte array matches `text.getBytes(UTF_8)`. The file is created with `Files.createTempFile` and deleted in `finally`, avoiding overwriting user data at a fixed path.

**(3) fileTruncated:** the `(String, Charset)` constructor reopens the same file, writes `NEW`, and truncates the prior text. Reading the file sees just `NEW`, not the old text appended to.

**(4) latin1RoundTrip / latin1Bytes:** `"café"` has four characters all representable in ISO-8859-1, 1 byte each. Because writing and reading use the same charset, the round-trip succeeds and `latin1.size() == 4`.

**(5) asciiRoundTrip:** `US_ASCII` cannot encode `é`, so `PrintStream` uses a replacement representation. Reading it back cannot yield `"café"`, hence `false`. The program does not assert a charset-specific replacement literal.

**(6) autoFlushTriggered:** `CountingOutputStream` counts `flush` calls. After `println` with `autoFlush=true`, at least one flush occurred on the underlying stream, so the condition is true. We avoid relying on an exact flush count since that is not a contract to depend on.

**(7) writeErrorDetected:** the simulated OutputStream always throws `IOException` on write. `PrintStream` records the error rather than throwing checked IOException from `print`, and `checkError()` returns `true`.

The program requires no frameworks, uses no fixed file paths, and avoids Vietnamese stdout lines dependent on console encoding. It checks **bytes** and **decoded content**, catching encoding bugs far more reliably than eyeballing terminal output.

## 10. Do Not Mistakenly Rely on the JVM Default Charset or System.out

### 10.1. Default Charset Has Changed in Modern Java

Before Java 18, `Charset.defaultCharset()` typically depended on the operating system and locale. Since **Java 18**, **JEP 400 — UTF-8 by Default** sets UTF-8 as the default charset for relevant Java APIs (with JDK-supported compatibility options).

This **does not make `Charset`-taking constructors redundant**:

- When a file exchange protocol requires UTF-8, writing `StandardCharsets.UTF_8` states the contract clearly and preserves compatibility when running on JDK 17.
- An application may require ISO-8859-1 or a third-party specified encoding; defaulting to UTF-8 does not satisfy that requirement.
- In testing and multi-environment deployments, explicit charset selection reduces configuration drift between reading and writing.

Never claim that **all** default print streams are "guaranteed to use UTF-8" merely because JDK 18+ defaults to UTF-8.

### 10.2. System.out and System.err Have Distinct Characteristics

`System.out` and `System.err` are tied to standard output/console. The charset they use may follow stdout/stderr configuration and the console environment, **not necessarily matching `Charset.defaultCharset()`** in modern JDKs. When redirecting to a file or running in a terminal with different decoding, Unicode rendering can depend on the environment.

Therefore, do not test encoding merely by calling `System.out.println("Tiếng Việt")` and concluding a file will contain UTF-8 bytes. For application-owned files or streams, choose the Charset directly and verify output bytes as in Section 9.

To print Unicode to a console properly, ensure the producer, consumer, and terminal capabilities match. Creating a UTF-8 wrapper around `System.out` does not magically make every console UTF-8 and can interfere with stdout's lifecycle.

## 11. How Does PrintStream Differ from PrintWriter and Files.newBufferedWriter?

| Need | Suitable API | Characteristics |
| --- | --- | --- |
| Conveniently printing various types to an OutputStream | `PrintStream(out, autoFlush, charset)` | Supports `print/println/printf`, explicit charset; check `checkError` for I/O errors |
| Printing to a file by name or `File` with Charset | `PrintStream(fileName, charset)` / `PrintStream(file, charset)` | Java 10 API; truncates existing files |
| Writing strings/text with checked IOException on writes | `Files.newBufferedWriter(path, charset)` | Returns `BufferedWriter`, throws `IOException` on I/O failures |
| Writing text to an OutputStream with charset and advanced encoding handling | `OutputStreamWriter(out, encoder)` | Allows configuring `CharsetEncoder` with `CodingErrorAction.REPORT` |
| Writing a string to a file without print/printf | `Files.writeString(path, content, charset)` | Java 11+ API, concise when content is already prepared |
| Writing to a file in append mode | `Files.newOutputStream(path, CREATE, APPEND)` wrapped in PrintStream | OutputStream itself determines the file open mode |

`PrintWriter` also has `print`/`println` methods and `Charset`-taking constructors in modern JDKs, yet it is a Writer for text rather than an OutputStream for byte output. Choose based on the interface you need to expose and error-handling model, not just because both contain `print`.

### An Alternative Example Using BufferedWriter

~~~java
// Snippet inside a method declaring throws IOException.
Path path = Path.of("notes.txt");

try (var writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("Tiếng Việt");
    writer.newLine();
}
~~~

`BufferedWriter` fits when you want to write text and receive `IOException` per contract; `PrintStream` is handy when printing formatted data via `print`, `println`, and `printf` to a byte stream.

## 12. Common Real-World Mistakes

| Mistake / Misconception | Why Is It Wrong? | How to Handle |
| --- | --- | --- |
| `new PrintStream(out, StandardCharsets.UTF_8)` on Java 17 | No two-parameter `OutputStream, Charset` constructor exists | Use `new PrintStream(out, false, UTF_8)` or `true` |
| Specifying Charset on PrintStream yet calling `write(byte[])` with bytes from another encoding | `write` sends raw bytes without transcoding | Send `String` via `print`, or explicitly decode/encode |
| Writing UTF-8 but reading as ISO-8859-1 | Bytes are decoded wrongly, causing garbled characters | Specify the matching charset on both sides per contract |
| Assuming file constructors append | They truncate existing files | Use `Files.newOutputStream(..., APPEND)` |
| Enabling `autoFlush` expecting data can never be lost | Flush is not fsync/durability | Manage lifecycle and durable storage mechanisms properly |
| Not checking `checkError` because `println` throws no IOException | PrintStream sets an internal flag on write errors | Check `checkError` when write confirmation is needed |
| Using US-ASCII to write Vietnamese expecting intact round-trip | Many characters cannot be encoded and get replaced | Use a sufficiently broad charset or a `REPORT` encoder |
| Assuming JDK 18+ makes all stdout UTF-8 | System.out/err have their own console configuration | Check stdout environment and receiver protocol |
| Closing `System.out` after printing | Later parts of the app may stop printing | Never close environment-managed standard streams |
| Passing `"UTF8"` String names throughout the project | Error-prone config, less explicit contract than standard constants | Prefer `StandardCharsets.UTF_8` when fixed |
| Using `println` to build a protocol file requiring LF bytes | Line separator can vary by platform | Write protocol-mandated line endings explicitly |
| Thinking Charset controls JSON/CSV/locale | Charset only governs character byte encoding | Format valid structure first, then encode |
| Not closing application-owned file streams | Can leak resources or miss final flush | Use `try-with-resources` |
| Assuming no exception during write proves data is durable | PrintStream reports errors via flag; flush does not mean fsync | Check errors + use an appropriate durability strategy |

## 13. Design and Testing Checklist

1. **Identify the destination:** application-owned OutputStream, file via `File`/`String`, network, or console?
2. **Choose Charset explicitly:** if the receiver expects UTF-8, use `StandardCharsets.UTF_8`; do not rely on defaults unconsciously.
3. **Pick the right constructor:** OutputStream needs all three `(out, autoFlush, charset)`; File/String use `(file, charset)` or `(fileName, charset)`.
4. **Pick the file mode:** create/overwrite or append? If appending, configure OutputStream with `StandardOpenOption.APPEND`, without confusing it with autoFlush.
5. **Manage lifecycle:** use `try-with-resources` for streams/files you own; avoid closing System.out and System.err.
6. **Pick the write method:** `print/println/printf` for text needing encoding; `write(byte[])` for pre-encoded bytes without expecting auto-transcoding.
7. **Pick the error policy:** file constructors can throw `IOException`, while PrintStream write errors require checking `checkError`.
8. **Handle unrepresentable characters:** PrintStream replaces by default; if business rules forbid character loss, use a `REPORT`-mode encoder with an appropriate Writer/API.
9. **Check bytes, not just screen output:** for Unicode data, compare `actualBytes` against `expectedString.getBytes(charset)` and round-trip with the same charset.
10. **Check newlines:** do not rely on `println`'s line ending when a protocol mandates a specific separator.
11. **Consider target JDK:** `Charset` constructors started in Java 10; `Files.readString/writeString` started in Java 11; the demo program targets Java 17.
12. **Do not rely on stdout default charset:** JDK 18+ has JEP 400, yet `System.out` and `System.err` have separate console settings.

### Self-Assessment

**Question 1.** To write to a `ByteArrayOutputStream` as UTF-8 using a Java 10 constructor, which syntax is valid?

**Answer:** `new PrintStream(out, false, StandardCharsets.UTF_8)` or replace `false` with `true` if autoFlush is needed.

**Question 2.** Does `new PrintStream("data.txt", StandardCharsets.UTF_8)` append if the file already exists?

**Answer:** No. The fileName constructor truncates existing file content; to append, use an OutputStream opened with the appropriate options.

**Question 3.** After `new PrintStream(out, false, UTF_8)`, does calling `ps.write(latin1Bytes)` convert Latin-1 bytes into UTF-8?

**Answer:** No. `write(byte[])` sends raw bytes; deliberate decoding/encoding is required.

**Question 4.** If `"café"` is printed through a `PrintStream` using `US_ASCII`, is the data always recoverable?

**Answer:** No. `é` is not in US-ASCII, and PrintStream can replace unrepresentable characters with the charset's replacement representation.

**Question 5.** Does setting `autoFlush=true` guarantee bytes have been durably written to disk?

**Answer:** No. Flush does not mean fsync; moreover, flushing behavior follows API rules.

**Question 6.** Why check `ps.checkError()` after writing?

**Answer:** PrintStream normally does not throw checked IOException from `print/println` when an I/O error occurs; it records an internal error status inspectable via `checkError()`.

**Question 7.** Can the `(File, Charset)` and `(String, Charset)` constructors throw a checked exception when opening a file?

**Answer:** Yes, they declare `throws IOException`, unlike error reporting via `checkError` during writes.

**Question 8.** Since Java 18, does default charset UTF-8 mean every System.out on every console definitely uses UTF-8?

**Answer:** No. Standard streams have separate console/stdout/stderr settings; inspect the environment and specify encoding explicitly for application-owned streams and files.

**Question 9.** Can `PrintStream` replace a JSON serializer simply by selecting UTF-8 Charset?

**Answer:** No. Charset governs encoding characters to bytes, not turning objects into valid JSON.

**Question 10.** When should you choose `Files.newBufferedWriter(path, UTF_8)` instead of PrintStream?

**Answer:** When the API needs to write text with directly reported checked IOException, or needs a Writer rather than the convenient print/printf methods.

## 14. Official Documentation Still Applicable

- [Oracle Java SE 26 — PrintStream](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/PrintStream.html): constructors with `Charset`, `autoFlush`, `checkError`, encoding rules, and replacement of unrepresentable characters.
- [Oracle Java SE 17 — PrintStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintStream.html): verify signatures compatible with Java 17, along with the `Since: 10` milestone of the three `Charset` constructors.
- [Oracle Java SE 17 — StandardCharsets](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html): built-in standard charsets including UTF-8, UTF-16, ISO-8859-1, and US-ASCII.
- [Oracle Java SE 17 — CharsetEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encoding mechanism and malformed/unmappable error configuration.
- [Oracle Java SE 17 — Files](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): opening an OutputStream with options, reading text files with a charset, and writing via a Writer.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change since JDK 18, scope, and exceptions for standard console output.
- [Oracle JDK 24 — Supported Encodings](https://docs.oracle.com/en/java/javase/24/intl/supported-encodings.html): notes that the charset of `System.out`/`System.err` can differ from `Charset.defaultCharset()`.
- [Dev.java — Reading and Writing Files](https://dev.java/learn/api/io/files/): modern I/O practices using `Files`, `Path`, and explicit charsets when reading/writing text.

**Key takeaway:** the three `Charset`-taking constructors of `PrintStream` added in **Java 10** precisely define how **text is encoded into bytes** when writing to an `OutputStream` or a file. Use `StandardCharsets.UTF_8` when the protocol needs UTF-8; remember that `write(byte[])` does not auto-transcode, opening files directly can overwrite existing contents, `autoFlush` is not a durability guarantee, and write I/O errors must be checked via `checkError()`.
