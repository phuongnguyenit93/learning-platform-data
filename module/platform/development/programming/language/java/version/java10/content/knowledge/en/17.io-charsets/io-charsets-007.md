# `PrintWriter` Accepting `Charset` When Writing to Streams or Files in Java

## Lesson Objectives

Since **Java 10**, `java.io.PrintWriter` provides additional constructors that accept a `java.nio.charset.Charset` object directly when writing to an `OutputStream`, a `File`, or a file name as a `String`. These APIs remain supported in modern Java. They let you **specify the character encoding explicitly**, rather than letting the output data format depend on the environment's default charset.

This lesson focuses on how `PrintWriter` converts Java **characters** into **bytes** when the target is a stream or file, the Java 10 constructors, and essential behaviors for writing Vietnamese text safely.

After this lesson, you will be able to:

- Read the three `Charset`-taking constructors of `PrintWriter` accurately and select based on destination type.
- Use `StandardCharsets.UTF_8` instead of relying on the default charset when file/protocol formats require UTF-8.
- Understand the relationship between `print`, `println`, `printf`, `autoFlush`, `flush`, `close`, and the actual bytes sent.
- Distinguish file-opening errors that can throw `IOException` from print-time I/O errors typically recorded via `checkError()`.
- Recognize that `PrintWriter` **replaces unrepresentable characters** in the chosen charset rather than reporting errors by default.
- Write a Java 17+ program verifying UTF-8 bytes, read-back safety, file truncation, and flush behavior.

## 1. What Is Charset When Writing with `PrintWriter`?

In Java, `String` stores character data (at the string API level, using UTF-16 units). Meanwhile, `OutputStream` and binary files actually accept **bytes**. When writing text through a `PrintWriter` created from an `OutputStream` or file, characters must be **encoded into bytes** according to a specific `Charset`.

Example:

~~~java
String text = "Xin chào";
Charset charset = StandardCharsets.UTF_8;
~~~

If UTF-8 is selected, a Vietnamese character like `à` can be encoded into multiple bytes. This implies:

- The number of `char` units in the string **does not necessarily equal** the byte length after encoding.
- Reading back with a **different** charset can corrupt letters (*mojibake*).
- Content intended for a format or protocol must be written/read consistently using the charset specified by that format/protocol.

Java provides the constants `StandardCharsets.UTF_8`, `StandardCharsets.US_ASCII`, `StandardCharsets.ISO_8859_1`, `StandardCharsets.UTF_16`, and UTF-16 variants. Using standardized constants keeps code readable and avoids looking up encoding names by string.

**Why still specify UTF-8 explicitly?** In JDK 17 and earlier, the default charset often depended on the environment. Since **JDK 18, JEP 400** makes UTF-8 the default for standard APIs, aside from documented compatibility settings/exceptions. Nevertheless, the charset **of the data format** should still be stated explicitly whenever it is part of a file or inter-system contract. Never rely on "my machine defaults to UTF-8" as a substitute for a data specification.

## 2. Three `PrintWriter` Constructors Taking `Charset` Since Java 10

The table below accurately describes the constructors added in Java 10:

| Write Target | Constructor | `autoFlush` | Notable Exceptions |
| --- | --- | --- | --- |
| An already open `OutputStream` | `PrintWriter(OutputStream out, boolean autoFlush, Charset charset)` | You specify `true` or `false` | Does not declare checked `IOException` when created from a stream; check write errors via `checkError()` |
| File object | `PrintWriter(File file, Charset charset)` | Defaults to **`false`** | Declares `throws IOException` when opening or creating the file |
| File path as a string | `PrintWriter(String fileName, Charset charset)` | Defaults to **`false`** | Declares `throws IOException` when opening or creating the file |

Examples of the three call forms:

~~~java
import java.io.*;
import java.nio.charset.StandardCharsets;

var stream = new ByteArrayOutputStream();

// OutputStream: must pass both the autoFlush flag and Charset.
try (var out = new PrintWriter(stream, true, StandardCharsets.UTF_8)) {
    out.println("Xin chào");
}

// File: can specify Charset directly.
try (var out = new PrintWriter(new File("report.txt"),
                               StandardCharsets.UTF_8)) {
    out.println("Xin chào");
}

// String fileName: similar, but accepts a path string.
try (var out = new PrintWriter("report.txt", StandardCharsets.UTF_8)) {
    out.println("Xin chào");
}
~~~

The writes to `report.txt` above are **separate illustrative usage patterns**. If run back to back as shown, the second file constructor overwrites the same file created by the previous one. **Constructors taking `File` or `String fileName` create the file if absent and truncate an existing file to length 0 upon opening successfully**. They do not open in append mode by default.

For `OutputStream`, Java 10 has **no** two-parameter constructor `PrintWriter(OutputStream, Charset)`. Always pass all three parameters:

~~~java
var out = new PrintWriter(outputStream, false, StandardCharsets.UTF_8);
~~~

If you already have a `Writer` configured with a charset, use `PrintWriter(Writer)` or `PrintWriter(Writer, boolean)`; the charset is the underlying `Writer`'s responsibility:

~~~java
Writer encoded = new OutputStreamWriter(outputStream, StandardCharsets.UTF_8);
PrintWriter out = new PrintWriter(encoded, true);
~~~

This is not a `PrintWriter(Writer, Charset)` constructor: such a constructor **does not exist** in the standard API. Avoid confusing `OutputStream` (bytes) with `Writer` (characters).

## 3. Writing to `OutputStream` with UTF-8

`ByteArrayOutputStream` is a good tool for inspecting bytes without writing real files:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;

var bytes = new ByteArrayOutputStream();

try (var writer = new PrintWriter(
        bytes, false, StandardCharsets.UTF_8)) {
    writer.print("Xin chào");
    writer.flush();
    if (writer.checkError()) {
        throw new IllegalStateException("Failed to write content");
    }
}

String decoded = bytes.toString(StandardCharsets.UTF_8);
System.out.println(decoded); // Xin chào
~~~

`PrintWriter` converts characters to UTF-8 before writing down to `bytes`. `ByteArrayOutputStream.toString(Charset)` decodes those bytes back, so output matches the original data when writing and decoding both succeed.

**Points worth remembering:**

- `print` writes a text representation; it is not a raw byte write method.
- `Charset` is applied when PrintWriter creates an `OutputStreamWriter` layer to encode text onto the byte stream.
- Use the same charset on both reader and writer when the format calls for it.
- Closing `PrintWriter` via try-with-resources can **also close the underlying `OutputStream`**. Only create a stream-owning wrapper if the application accepts that lifecycle. In particular, never casually wrap `System.out` and close it while standard output is still used elsewhere.

When a protocol or format requires keeping the stream open after writing, design resource ownership explicitly and decide when to `flush` instead of closing the wrapper mid-session.

## 4. Writing Files Using `File` or File Name

When using:

~~~java
try (var writer = new PrintWriter(
        new File("data.txt"), StandardCharsets.UTF_8)) {
    writer.println("Xin chào");
}
~~~

the constructor opens or creates the file, sets the specified encoding, and leaves `autoFlush` disabled. `try-with-resources` calls `close()` at the end of the block, flushing buffered data to the destination and releasing resources.

With a string file name:

~~~java
try (var writer = new PrintWriter(
        "data.txt", StandardCharsets.UTF_8)) {
    writer.println("Xin chào");
}
~~~

Both forms use the same charset policy and **both can truncate existing file content** upon opening. Exercise particular caution when the file holds important data.

If you need to **append** instead of overwriting, you can explicitly open a `FileOutputStream` with `append=true` and pass it into Java 10's `OutputStream` constructor:

~~~java
try (var raw = new FileOutputStream("data.txt", true);
     var writer = new PrintWriter(
             raw, false, StandardCharsets.UTF_8)) {
    writer.println("A new line");
    if (writer.checkError()) {
        throw new IOException("Failed to write file");
    }
}
~~~

This example illustrates how append is chosen. There is no `append` parameter in either `PrintWriter(File, Charset)` or `PrintWriter(String, Charset)`.

Another current alternative is `Files.newBufferedWriter(path, charset, openOptions...)` when I/O errors must be handled as checked exceptions or finer control over file open modes is required. You do not have to force every text-writing problem through `PrintWriter`.

## 5. Auto-Flush: `println` Differs from `print("\n")`

With `PrintWriter(OutputStream, boolean autoFlush, Charset)`, the `autoFlush` flag is set at construction:

~~~java
var bytes = new ByteArrayOutputStream();

try (var writer = new PrintWriter(
        bytes, true, StandardCharsets.UTF_8)) {
    writer.print("A\n"); // Only prints characters; does not trigger autoFlush.
    // At this point, content may still remain in the buffer.

    writer.println("B"); // Triggers autoFlush.
}
~~~

Per `PrintWriter`'s contract, when `autoFlush=true`, automatic flushing is triggered by **`println`**, **`printf`**, or **`format`** calls—not merely because the string contains a `\n` character.

| Call | Triggers autoFlush When Enabled? | Notes |
| --- | --- | --- |
| `print("A")` | No | Adds no line ending |
| `print("A\n")` | No | Newline is inside the string, not a `println` call |
| `write('\\n')` | No | Writes one character, does not auto-trigger autoFlush |
| `println("A")` | Yes | Appends platform-dependent line terminator |
| `printf(...)` | Yes | Formats text, auto-flushes when enabled |
| `format(...)` | Yes | Same as `printf` |
| `flush()` | Yes, explicitly requested | Independent of `autoFlush` flag |

Note that `println` uses the **platform** line terminator; thus, the number of bytes written for a line ending can differ between Windows and Linux/macOS. When a format requires an exact newline such as `\n`, write the protocol's separator explicitly and call `flush()` when data must be pushed downstream immediately.

**`autoFlush=false` does not mean PrintWriter never writes:** it simply does not auto-flush on those three methods. Content is still sent when buffers fill, on `flush()`, or on close. In a specific test with a small `ByteArrayOutputStream`, `print` did not flush immediately; do not generalize that into a guarantee that every `print` always keeps all bytes in the buffer.

## 6. `checkError()`: I/O Errors Are Not Thrown Directly from `print`

This is an important and error-prone characteristic of `PrintWriter`:

- **File-writing constructors** like `new PrintWriter(file, charset)` or `new PrintWriter(fileName, charset)` can throw `IOException` when opening/creating the file.
- Once constructed successfully, `PrintWriter`'s print, write, flush, and close methods **do not throw `IOException` directly** the way ordinary `Writer` implementations do. I/O errors are recorded in internal error state.
- You can call **`checkError()`** to check it. If the stream is still open, this method also attempts to flush before inspecting the error state.

~~~java
writer.println("Content");
if (writer.checkError()) {
    throw new IOException("Data write failed");
}
~~~

Never assume a `println` call that throws no exception means data was written successfully. Especially for critical file writes, decide how errors are checked and when completion is confirmed.

**Distinguish error types:** `PrintWriter` mainly absorbs **I/O errors**; other programming errors such as invalid formatter arguments can still throw non-`IOException` exceptions. Nor is `checkError` a mechanism confirming bytes were durably synced to storage hardware; a Java-layer flush is not equivalent to an `fsync` guarantee or durable write transaction.

If your requirements demand handling each `IOException` via checked exceptions with tight error control, consider using `BufferedWriter` or `OutputStreamWriter` directly.

## 7. Unrepresentable Characters in a Charset: `PrintWriter` Replaces Them

Choosing a charset selects the encoding used to convert characters to bytes. Not every charset can represent every Unicode character.

For example, `US_ASCII` only represents basic ASCII characters. The string `"AéB"` contains `é`, which is outside ASCII:

~~~java
var bytes = new ByteArrayOutputStream();

try (var writer = new PrintWriter(
        bytes, false, StandardCharsets.US_ASCII)) {
    writer.print("AéB");
    writer.flush();
}

String decoded = bytes.toString(StandardCharsets.US_ASCII);
// Under PrintWriter's replacement policy: "A?B".
~~~

Per `PrintWriter`'s contract, invalid or unencodable character sequences **are replaced with the charset's default replacement string**. For `US_ASCII`, that is typically `?`, as in the example. **`checkError()==false` does not prove all original characters were preserved**, because replacement under encoding policy is not necessarily treated as an I/O error.

If an application must **reject unencodable data** instead of silently substituting, use a `CharsetEncoder` with `CodingErrorAction.REPORT` together with an appropriate `Writer` and manage `IOException`/`CharacterCodingException` per contract. Do not rely on `PrintWriter` as a lossless encoding validator.

Example strict encoder configuration (illustrative):

~~~java
var encoder = StandardCharsets.US_ASCII.newEncoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (Writer out = new OutputStreamWriter(outputStream, encoder)) {
    out.write("AéB"); // Cannot encode é: may throw
                        // UnmappableCharacterException on flush/close.
}
~~~

In this snippet, `outputStream` is an `OutputStream` supplied by the program. Using a `Writer` directly prevents encoding failures from being masked by `PrintWriter`'s error-recording behavior.

## 8. Complete and Verified Java 17+ Program

To avoid depending on the terminal's Unicode display capabilities and to inspect **actual bytes**, the program below uses Java strings with `\uXXXX` escapes for certain Vietnamese characters. At runtime, those escapes represent the exact Unicode characters.

Save the following code to **PrintWriterCharsetDemo.java**:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class PrintWriterCharsetDemo {
    static final class FailingOutputStream extends OutputStream {
        @Override
        public void write(int value) throws IOException {
            throw new IOException("simulated");
        }
    }

    public static void main(String[] args) throws Exception {
        String message = "Ti\u1EBFng Vi\u1EC7t: c\u00E0 ph\u00EA";
        System.out.println("chars: " + message.length());

        var utf8Bytes = new ByteArrayOutputStream();

        // (1) Specify UTF-8 for an OutputStream.
        try (var writer = new PrintWriter(
                utf8Bytes, false, StandardCharsets.UTF_8)) {
            writer.print(message);
            writer.flush();

            System.out.println("utf8 bytes: " + utf8Bytes.size());
            System.out.println("utf8 roundtrip: "
                    + message.equals(utf8Bytes.toString(StandardCharsets.UTF_8)));
            System.out.println("utf8 error: " + writer.checkError());
        }

        // (2) A narrower charset replaces unrepresentable characters.
        var asciiBytes = new ByteArrayOutputStream();
        try (var writer = new PrintWriter(
                asciiBytes, false, StandardCharsets.US_ASCII)) {
            writer.print("A\u00E9B");
            writer.flush();
        }
        System.out.println("ascii replaced: "
                + asciiBytes.toString(StandardCharsets.US_ASCII).equals("A?B"));

        // (3) autoFlush: print with a newline character is not println.
        var sink = new ByteArrayOutputStream();
        try (var writer = new PrintWriter(
                sink, true, StandardCharsets.UTF_8)) {
            writer.print("A\n");
            System.out.println("print flushes automatically: " + (sink.size() > 0));

            writer.println("B");
            System.out.println("println flushes automatically: "
                    + sink.toString(StandardCharsets.UTF_8).contains("B"));
        }

        // (4) Both Charset constructors for File and String fileName.
        Path file = Files.createTempFile("printwriter-charset-", ".txt");
        try {
            try (var writer = new PrintWriter(
                    file.toFile(), StandardCharsets.UTF_8)) {
                writer.print(message);
                if (writer.checkError()) {
                    throw new IOException("file write error");
                }
            }
            System.out.println("File overload roundtrip: "
                    + Files.readString(file, StandardCharsets.UTF_8).equals(message));

            try (var writer = new PrintWriter(
                    file.toString(), StandardCharsets.UTF_8)) {
                writer.print("updated");
                if (writer.checkError()) {
                    throw new IOException("file write error");
                }
            }
            System.out.println("String overload truncates: "
                    + Files.readString(file, StandardCharsets.UTF_8).equals("updated"));
        } finally {
            Files.deleteIfExists(file);
        }

        // (5) PrintWriter records I/O errors via error state.
        try (var writer = new PrintWriter(
                new FailingOutputStream(), true, StandardCharsets.UTF_8)) {
            writer.println("test");
            System.out.println("simulated error: " + writer.checkError());
        }
    }
}
~~~

Compile and run on JDK 17 or later:

~~~bash
javac PrintWriterCharsetDemo.java
java PrintWriterCharsetDemo
~~~

**Exact output:**

~~~text
chars: 18
utf8 bytes: 24
utf8 roundtrip: true
utf8 error: false
ascii replaced: true
print flushes automatically: false
println flushes automatically: true
File overload roundtrip: true
String overload truncates: true
simulated error: true
~~~

### Line-by-Line Result Analysis

1. `message.length() == 18` because the string has 18 `char` units in Java.
2. When encoded in UTF-8, this string takes **24 bytes**, more than the `char` count because accented letters require multiple bytes.
3. Reading the bytes back as UTF-8 returns the exact original string, so `utf8 roundtrip: true`. `checkError()` returns `false` on a healthy in-memory stream.
4. `US_ASCII` cannot represent `é`, so the written and decoded version does not preserve that character. The example confirms the replacement outcome `A?B`.
5. With a small buffered sink, `print("A\n")` did not auto-flush, whereas `println("B")` triggered autoFlush when enabled. Booleans are checked instead of comparing newline strings because line terminators are platform-dependent.
6. Both file-writing `Charset` constructors write valid UTF-8; opening the same file a second time with `String fileName` **overwrote** the initial contents. The temporary file is deleted in `finally`.
7. `FailingOutputStream` intentionally throws `IOException` when written to. `PrintWriter.println` does not throw a checked `IOException` to the caller; afterwards `checkError()` reflects the error as `true`.

The example does not depend on pre-existing files, fixed directory names, or the machine's default charset. The program only prints ASCII in its status lines and uses byte/string comparisons as proof, so output is stable across compliant systems.

## 9. Distinguishing from `Files.newBufferedWriter` and `OutputStreamWriter`

All these text-writing approaches remain valid, yet their contracts differ:

| Need | API to Consider | Characteristics |
| --- | --- | --- |
| Printing formatted text with `print`, `println`, `printf` directly to an `OutputStream` with a Charset | `new PrintWriter(stream, autoFlush, charset)` | Convenient for formatted text; check `checkError()` |
| Writing to a `File` or file name with a fixed charset | `new PrintWriter(file, charset)` / `new PrintWriter(fileName, charset)` | Creates/truncates file; `autoFlush` defaults to false |
| Writing text with `Writer`-style I/O exceptions | `Files.newBufferedWriter(path, charset, options...)` | Supports open-mode options, including append |
| Already having an `OutputStream` and needing a `Writer` with encoding control | `new OutputStreamWriter(stream, charset)` | Converts characters to bytes; encoder can be configured |
| Writing a string to a file with a concise API | `Files.writeString(path, text, charset)` | Useful when `print`/`printf` methods are unnecessary |

Example when wanting to append to a file and handle standard `IOException`:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path path = Path.of("app.log");
try (var writer = Files.newBufferedWriter(
        path,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.APPEND)) {
    writer.write("A new log entry");
    writer.newLine();
}
~~~

This snippet illustrates code inside a method declaring `throws IOException` or catching appropriately. Avoid putting `PrintWriter` everywhere just because it has `println`; when precise error management is needed, a direct `BufferedWriter` can be clearer.

### `printf` Also Involves `Locale`

Charset controls **encoding characters into bytes**; `Locale` affects **how values are formatted** by `printf` and `format` (such as the decimal separator in certain locales).

~~~java
writer.printf(java.util.Locale.ROOT, "%.2f", 12.5);
~~~

When emitting machine-readable data in a fixed format, specify **both Charset and Locale** if the output specification requires stability. Charset alone does not determine date, number, or language formatting of content.

## 10. Common Mistakes

| Mistake | Why It Is Incorrect | How to Fix |
| --- | --- | --- |
| `new PrintWriter(stream, StandardCharsets.UTF_8)` | No two-parameter overload taking just `OutputStream` and `Charset` | Pass `autoFlush`: `new PrintWriter(stream, false, UTF_8)` |
| `new PrintWriter(writer, UTF_8)` | `Writer` already represents a character stream; no such constructor exists | Create `OutputStreamWriter(stream, UTF_8)` first, then wrap it |
| Assuming Java 10 always uses UTF-8 automatically | JDK 17 and earlier defaults can depend on the environment; JDK 18+ changed the default | Choose Charset explicitly per the data contract |
| Assuming `String.length()` equals file byte length | UTF-8 has multi-byte characters | Inspect actual bytes or read back with the right charset |
| Using `US_ASCII` to write Vietnamese expecting it intact | Many characters cannot be represented and get replaced | Use UTF-8 or a strict encoder |
| Thinking `print("A\n")` auto-flushes when flag is true | Only `println`, `printf`, `format` trigger autoFlush | Call `flush()` when needed |
| Thinking `println` always writes byte `0A` | Line separator is platform-dependent | Write the protocol-mandated separator explicitly |
| Thinking silent `println` means writing succeeded | PrintWriter records I/O errors internally | Call `checkError()` and handle errors |
| Thinking file constructors append | File constructors create/truncate by default | Open `FileOutputStream(file,true)` or `Files.newBufferedWriter` with APPEND |
| Thinking closing the wrapper leaves the underlying stream untouched | `close` can close the OutputStream too | Design ownership; avoid closing `System.out` unintentionally |
| Thinking `checkError()` proves data is durable on disk | It checks I/O error state, not fsync guarantees | Apply separate durability mechanisms if required |
| Using charset when writing but forgetting it when reading | Bytes can be decoded improperly | Keep the same spec-mandated charset on both ends |

## 11. Self-Check Exercises

### Exercise 1 — Choosing the Constructor

Suppose you have `OutputStream socketOutput`, want to write UTF-8 text, and want automatic flushing when calling `println()`. Which constructor is right?

~~~java
// A. new PrintWriter(socketOutput, StandardCharsets.UTF_8)
// B. new PrintWriter(socketOutput, true, StandardCharsets.UTF_8)
// C. new PrintWriter(socketOutput, false, StandardCharsets.UTF_8)
~~~

**Answer:** B. A has no matching overload; C uses UTF-8 but does not auto-flush on `println` because `autoFlush` is false.

### Exercise 2 — Byte Data and `Charset`

~~~java
var raw = new ByteArrayOutputStream();
try (var out = new PrintWriter(raw, false, StandardCharsets.UTF_8)) {
    out.print("A\u00E9B");
    out.flush();
}

// What is raw.size()?
// Does decoding with UTF-8 return AéB accurately?
~~~

**Answer:** `raw.size() == 4`. `A` and `B` each take one byte, and `é` in UTF-8 takes two bytes. Decoding with `StandardCharsets.UTF_8` returns `"AéB"` accurately; do not guess the size from `String.length() == 3`.

### Exercise 3 — When Is `checkError` Needed?

~~~java
var raw = new ByteArrayOutputStream();
try (var out = new PrintWriter(raw, false, StandardCharsets.UTF_8)) {
    out.println("hello");
    // How can you check whether writing succeeded?
}
~~~

**Answer:** Call `out.checkError()` to check PrintWriter's error state (which also flushes if still open). For a normal in-memory stream, expect `false`. For a real file/network stream, you also need an error-handling strategy and destination resource control. `checkError` does not confirm data was received by a remote host or durably persisted.

### Exercise 4 — `File` and File Name

~~~java
try (var a = new PrintWriter(new File("result.txt"), UTF_8)) {
    a.print("A");
}
try (var b = new PrintWriter("result.txt", UTF_8)) {
    b.print("B");
}
~~~

**Answer:** If both opens/writes succeed with no external interference, the final file only contains `B`, not `AB`. Both constructors open the file in overwrite mode. Only with `FileOutputStream("result.txt", true)` and the `PrintWriter(OutputStream, boolean, Charset)` constructor do you request append mode.

### Exercise 5 — Comparing with Modern JDKs

Since JDK 18, Java's default is usually UTF-8. Do we still need to specify `StandardCharsets.UTF_8` where a file/protocol requires UTF-8?

**Answer:** Yes, you should still specify it. Charset is part of **the data contract**, whereas the default charset is an environment/runtime property that can be configured and may differ across environments/JDKs the application must support.

## 12. Key Takeaways and Official Documentation

- Java 10 added three constructors: **`PrintWriter(OutputStream, boolean, Charset)`**, **`PrintWriter(File, Charset)`**, and **`PrintWriter(String, Charset)`**.
- Choose **`StandardCharsets.UTF_8`** when the format requires UTF-8. Read back with the same charset to avoid garbled characters.
- Constructors taking `File` or a file name **can overwrite existing files** and can throw `IOException` during open.
- `PrintWriter` is convenient for `print/println/printf`, yet **does not throw checked `IOException` from ordinary print operations**; use `checkError()`.
- `autoFlush` is triggered only by `println`, `printf`, or `format`, not by any `\n` inside a string.
- Characters unrepresentable in the chosen charset can be replaced. If data loss is unacceptable, use a strict `CharsetEncoder` and an appropriate error-managing `Writer`.
- `Charset` controls encoding into bytes; `Locale` partly controls formatting. They are distinct concepts.
- The Java 10 constructors **remain supported**; there is no need to replace them with other APIs merely because `Files` exists.

Official references:

- [Java SE 17 — `PrintWriter` and `Charset` constructors](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/PrintWriter.html)
- [Java SE 10 — `PrintWriter`, constructors added in Java 10](https://docs.oracle.com/javase/10/docs/api/java/io/PrintWriter.html)
- [Java SE 17 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html)
- [Java SE 17 — `CharsetEncoder` and `CodingErrorAction`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetEncoder.html)
- [Java SE 17 — `Files.newBufferedWriter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [JEP 400 — UTF-8 by Default, JDK 18](https://openjdk.org/jeps/400)

**Conclusion:** When printing text from Java to a byte stream or file, choose the **charset per the data format**, not by environment coincidence. The three `PrintWriter` constructors added in Java 10 make that explicit; still pay attention to **file truncation, flushing, stream lifecycles, I/O errors, and character replacement policies**.
