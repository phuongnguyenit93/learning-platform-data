# Java 10 — The `Charset` Object in Additional I/O APIs

## 1. Lesson Objectives

When a Java application writes or reads **text** through files, byte streams, or formatting utilities, it must convert between Unicode characters and sequences of bytes. That conversion rule is represented by `java.nio.charset.Charset`. If the writer and reader do not agree on the encoding, text with Vietnamese diacritics can be corrupted even though all read/write calls execute without throwing an exception.

Java 10 expanded several I/O APIs so programmers can **pass a `Charset` object directly**, instead of only passing an encoding name as a `String` or relying on the default charset. Notable additions are in `PrintStream`, `PrintWriter`, `Scanner`, `Formatter`, and `ByteArrayOutputStream.toString(Charset)`. All of these remain standard APIs used in modern Java versions.

This lesson helps you:

1. Understand what `Charset` is, its role at the byte ↔ text boundary, and how to use `StandardCharsets.UTF_8`.
2. Identify **the exact overloads added in Java 10**, without confusing them with APIs that already existed beforehand or only appeared in later versions.
3. Choose `Charset`-taking constructors for `PrintWriter`, `PrintStream`, `Scanner`, `Formatter`, and the decoding method `ByteArrayOutputStream.toString(Charset)`.
4. Distinguish a charset for **encoding/decoding** from a `Locale` for **formatting**, from the charset of Java source files, and from the JVM default charset.
5. Use `try-with-resources`, `flush`, and error-checking mechanisms properly.
6. Handle charset mismatches, malformed UTF-8 data, unmappable bytes/characters, and requirements to reject invalid data.
7. Run hands-on programs with `javac --release 10` or on a modern JDK, and accurately predict stdout.

**Knowledge scope:** Only mechanisms that still apply today are covered. APIs introduced after Java 10 have their versions explicitly noted; deprecated overloads or tricks that depend on the machine's encoding are not used.

## 2. What is a Charset? Why Does Text I/O Need It?

`Charset` defines the mapping between sequences of Unicode characters and bytes according to a supported character encoding, such as `UTF-8` or `ISO-8859-1`.

```text
Java String / char
      |
      | encode using Charset
      v
  byte[] / OutputStream
      |
      | save to file, transmit over network, write to buffer
      v
  byte[] / InputStream
      |
      | decode using the matching Charset
      v
Java String / char
```

- `OutputStream` writes **bytes**, carrying no concept of characters until an encoder is applied.
- `InputStream` reads **bytes**, without inherently knowing whether those bytes are UTF-8, ISO-8859-1, or a binary format.
- `PrintWriter` and `PrintStream` provide constructors/logic to convert characters to bytes; `Scanner` can read bytes and split them into tokens after decoding.
- `ByteArrayOutputStream` holds bytes in memory; `toString(Charset)` decodes them into a `String`.
- The same character sequence can produce **different bytes** when using different charsets.

For example, the text `"Café"` has the non-ASCII character `é`. Under UTF-8 encoding, `é` uses more than one byte. If the UTF-8 bytes are decoded with ISO-8859-1, the resulting string will not match the original string; this corruption is commonly called *mojibake*. Converting bytes into a `String` using an encoding **does not automatically detect the file's true encoding**.

### 2.1. A Charset is a Configuration Object, Not Text Data

A `Charset` such as `StandardCharsets.UTF_8` describes how to convert. It **does not** contain text, open files, or determine line order. It is passed into APIs at the **conversion boundary**.

Recommended usage:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

Charset utf8 = StandardCharsets.UTF_8;
Charset latin1 = StandardCharsets.ISO_8859_1;
```

These are example lines placed inside a method. `StandardCharsets` provides standard charset objects guaranteed to be supported by Java, such as UTF-8, UTF-16, US-ASCII, and ISO-8859-1. There is no need to look up a string name on every read/write.

`Charset.forName("UTF-8")` can be used when the encoding name comes from configuration, though in that case you must handle invalid names or unsupported charsets. For a fixed protocol using UTF-8, `StandardCharsets.UTF_8` makes the intent clearer and avoids typos in names.

### 2.2. The Encode–Decode Pair Must Match

```java
var bytes = "Café".getBytes(StandardCharsets.UTF_8);
var correct = new String(bytes, StandardCharsets.UTF_8);
var incorrect = new String(bytes, StandardCharsets.ISO_8859_1);
```

This is a **code snippet inside a method**, requiring `StandardCharsets` to be imported. `correct.equals("Café")` is `true`; `incorrect.equals("Café")` is `false`. Both decoding operations are valid Java calls, yet only one matches how the bytes were produced.

The most common charset is not always the right one: if a file is genuinely encoded in another charset per its source contract, you must read it using its actual encoding or perform a controlled conversion. **Choosing UTF-8 for new data** is a sensible convention, but it does not replace understanding the input format.

## 3. What Exactly Did Java 10 Add?

The overloads taking **`Charset`** directly below are marked `Since: 10` in the Java SE 10 Javadoc:

| API | Java 10 Added Overload | Role |
|---|---|---|
| `PrintStream` | `PrintStream(OutputStream, boolean, Charset)` | Prints/formats characters to an output stream with the specified charset |
| `PrintStream` | `PrintStream(File, Charset)` | Creates a print stream writing text to a file with a charset |
| `PrintStream` | `PrintStream(String fileName, Charset)` | Similar, but accepts a file path as a String |
| `PrintWriter` | `PrintWriter(OutputStream, boolean, Charset)` | Writes characters onto a byte stream, with an auto-flush flag |
| `PrintWriter` | `PrintWriter(File, Charset)` | Writes characters to a file using the specified charset |
| `PrintWriter` | `PrintWriter(String fileName, Charset)` | Writes characters to a file by file name and charset |
| `Scanner` | `Scanner(InputStream, Charset)` | Decodes bytes from an input stream before tokenizing |
| `Scanner` | `Scanner(File, Charset)` | Scans text from a file using a charset |
| `Scanner` | `Scanner(Path, Charset)` | Scans text from an NIO path using a charset |
| `Scanner` | `Scanner(ReadableByteChannel, Charset)` | Decodes bytes from a channel according to a charset |
| `Formatter` | `Formatter(OutputStream, Charset, Locale)` | Formats data and writes bytes using a charset |
| `Formatter` | `Formatter(File, Charset, Locale)` | Formats to a file with a charset and locale |
| `Formatter` | `Formatter(String fileName, Charset, Locale)` | Formats to a file by file name, charset, and locale |
| `ByteArrayOutputStream` | `toString(Charset)` | Decodes accumulated bytes into a string |

This **does not mean** Java 10 was the first release to allow passing a Charset to I/O APIs. For example:

- `InputStreamReader(InputStream, Charset)` has existed since **Java 1.4**.
- `OutputStreamWriter(OutputStream, Charset)` has also existed for a long time.
- `String.getBytes(Charset)` and `new String(byte[], Charset)` appeared before Java 10.
- `Files.newBufferedReader(Path, Charset)` and `Files.newBufferedWriter(Path, Charset, ...)` are also NIO APIs from before Java 10.
- `Files.readString(Path, Charset)` and `Files.writeString(Path, ..., Charset)` appeared in **Java 11**; do not use them in examples claiming to target Java 10.

The value of Java 10 here is **adding convenient overloads** that accept a `Charset` object directly for several print streams, scanning tools, and formatters that previously took an encoding name or relied on the environment's default.

## 4. Why Use `Charset` Instead of a `String` Encoding Name?

Compare:

```java
// API taking an encoding name:
new PrintStream(output, true, "UTF-8");

// Java 10 API taking a Charset object:
new PrintStream(output, true, StandardCharsets.UTF_8);
```

This snippet assumes `output` is an `OutputStream` and requires importing `PrintStream`/`StandardCharsets`. Both approaches can achieve the same goal, but the second has advantages:

1. **Clear intent at compile time:** the parameter is `Charset`, not an arbitrary String.
2. **No manual typing of names** for standard charsets, reducing typos.
3. **Composable APIs:** a single `Charset` object is used consistently for write/read/decode within the same processing flow.
4. **Avoids handling invalid charset name exceptions** when using constants from `StandardCharsets`; of course, real I/O errors can still occur.
5. **Independent of the JVM default charset** when external data specifies an explicit encoding.

If the encoding name comes from runtime configuration, `Charset.forName(configuredName)` remains useful. Validate configuration at the system boundary; a bad name can throw `IllegalCharsetNameException` or `UnsupportedCharsetException`, which are not always checked I/O exceptions.

**Note on errors:** constructors taking `File` or `String fileName` can still throw `IOException` due to permissions, paths, storage devices, or inability to create the file. Switching from a String charset name to a `Charset` object does not eliminate file system failures.

## 5. `PrintWriter` with `Charset`

`PrintWriter` is a text-writing utility with `print`, `println`, `printf`, and `format` methods. When given an `OutputStream` together with a `Charset`, it must encode characters before writing bytes.

Java 10 constructor:

```java
new PrintWriter(outputStream, autoFlush, charset)
```

Example:

```java
var bytes = new ByteArrayOutputStream();
try (var writer = new PrintWriter(bytes, true, StandardCharsets.UTF_8)) {
    writer.println("Xin chào Việt Nam");
}
String text = bytes.toString(StandardCharsets.UTF_8);
```

This is a **code snippet inside a method** and requires importing `ByteArrayOutputStream`, `PrintWriter`, and `StandardCharsets`. `text` contains the written line content and the environment's line separator; do not compare newline bytes against `"\n"` unless the line separator has been fixed.

### 5.1. Do Auto-Flush and Flush Differ?

With `PrintWriter`, `autoFlush=true` triggers automatic flushing when calling `println`, `printf`, or `format`, **not on every `print` call**. If you write with `print` and need data pushed to the output stream before finishing, call `flush()` or close the writer properly.

```java
try (var writer = new PrintWriter(out, true, StandardCharsets.UTF_8)) {
    writer.print("Café");
    writer.flush();
}
```

The snippet assumes `out` is an `OutputStream`. `try-with-resources` closes the writer upon leaving the block; closing a wrapper may also close the underlying output stream, so **stream ownership** must be clear.

### 5.2. How PrintWriter Checks Errors

`PrintWriter` does not throw `IOException` directly from print methods during normal operation; you can call `checkError()` to check the error state. This behavior is not new in Java 10, but it is critical when using the new constructors.

```java
writer.flush();
if (writer.checkError()) {
    throw new IllegalStateException("Writing text failed");
}
```

This snippet assumes `writer` is open. Never conclude that a write succeeded merely because `println` did not throw an exception. For applications needing more precise I/O error reporting, consider `BufferedWriter`/`OutputStreamWriter` or an appropriate `Files` API, which have an `IOException`-throwing contract.

**Do not confuse encoding errors with write errors:** `PrintWriter` may replace unencodable characters according to the default encoder policy; `checkError()` is not a strict Unicode integrity check. If you must reject unencodable data, use a `CharsetEncoder` configured with `CodingErrorAction.REPORT`.

## 6. `PrintStream` with `Charset`

`PrintStream` supports `print`, `println`, and `printf`, and can write bytes directly because it extends `FilterOutputStream`. Java 10 adds the constructor:

```java
new PrintStream(outputStream, autoFlush, charset)
```

Example:

```java
var buffer = new ByteArrayOutputStream();
try (var stream = new PrintStream(buffer, true, StandardCharsets.UTF_8)) {
    stream.print("Café | €");
}
String result = buffer.toString(StandardCharsets.UTF_8);
```

Snippet inside a method, requiring `PrintStream`, `ByteArrayOutputStream`, and `StandardCharsets` imports. The `Charset` object specifies how **character-writing calls** are converted to bytes. If you use `stream.write(byte[])` to write raw bytes, that is a byte operation and **is not automatically re-encoded** according to `Charset` like `print(String)`.

### 6.1. How Do PrintStream and PrintWriter Differ in This Context?

| Criterion | `PrintStream` | `PrintWriter` |
|---|---|---|
| API focus | Prints content to a byte stream; also has byte operations | Prints characters, extends `Writer` |
| Java 10 `Charset` support | Constructors with `OutputStream`, `File`, file name | Corresponding constructors |
| `print/println/printf` | Yes | Yes |
| I/O error reporting | `checkError()` | `checkError()` |
| `autoFlush` | Follows `PrintStream` rules, including cases involving newline/byte writes | Automatic mainly on `println`, `printf`, `format` |
| When appropriate | Console-like output or a byte stream that needs to print text | Focused on writing characters/formatted text |

Do not choose between them solely because the two class names look similar. When strict byte and encoding control is required, designing around an `OutputStream` with an explicit encoder or an appropriate `Writer` may be clearer.

## 7. `Scanner` with `Charset`

`Scanner` parses **text** into tokens using a delimiter and supports reading types such as `int` and `double`. When the input is an `InputStream`, `File`, `Path`, or `ReadableByteChannel`, a charset is needed to decode bytes into characters **before the tokenizer runs**.

Java 10 enables:

```java
new Scanner(inputStream, StandardCharsets.UTF_8)
new Scanner(file, StandardCharsets.UTF_8)
new Scanner(path, StandardCharsets.UTF_8)
new Scanner(channel, StandardCharsets.UTF_8)
```

These are illustrative constructor forms, not four complete statements without appropriate variables and imports. Choose the right overload for the source type.

### 7.1. Example: Reading Tokens with Vietnamese Diacritics

```java
byte[] data = "mã-01;hợp lệ".getBytes(StandardCharsets.UTF_8);

try (var scanner = new Scanner(
        new ByteArrayInputStream(data), StandardCharsets.UTF_8)) {
    scanner.useDelimiter(";");
    String code = scanner.next();
    String status = scanner.next();
}
```

The snippet requires importing `ByteArrayInputStream`, `Scanner`, and `StandardCharsets`. The results are `"mã-01"` and `"hợp lệ"`, respectively. Here `;` is a regex delimiter specified by the application; **the charset does not decide how tokens are split**.

### 7.2. Do Not Confuse Charset with Locale in Scanner

- **Charset**: which bytes represent the letters `é`, `ế`, `đ`?
- **Delimiter**: which space, `;`, or regex pattern separates tokens?
- **Locale**: the rules for interpreting localized formats, such as the decimal separator or thousands grouping, when calling `nextDouble()`.

For example: a UTF-8 file containing the token `"12,5"` can be parsed as a number under an appropriate locale, but setting `StandardCharsets.UTF_8` **does not automatically set the locale**. Conversely, `scanner.useLocale(Locale.US)` does not fix decoding errors when the actual bytes do not match the charset the scanner is using.

`Scanner` acts as a tokenizer/parser; if you want to read whole lines with less parsing overhead, you can use `BufferedReader` combined with a charset. `InputStreamReader(InputStream, Charset)` is an API **older than Java 10**, yet it remains completely appropriate today.

### 7.3. Scanner Lifecycle and Errors

Place `Scanner` in a `try-with-resources` block to close the resource it owns. If a scanner is created from an input stream and subsequently closed, it may also close the underlying source. For shared `System.in`, avoid closing the scanner prematurely if other components still need to read from stdin.

`Scanner` has an `ioException()` method to retrieve the last `IOException` from the underlying source if one occurred; not every read error is always thrown directly at `next()`. When processing files requiring high reliability, also check the error contract and resource closing behavior.

## 8. `Formatter` Combining `Charset` and `Locale`

`Formatter` combines **data formatting** with **writing text** to an `OutputStream` or file. Java 10 adds the constructors:

```java
new Formatter(outputStream, charset, locale)
new Formatter(file, charset, locale)
new Formatter(fileName, charset, locale)
```

These are call patterns for API recognition; source variables must have appropriate types and imports.

The key point is that **Charset and Locale are two independent axes**:

| Configuration | Answers the Question |
|---|---|
| `Charset` | How is the final text encoded into bytes? |
| `Locale` | How are numbers, dates, or letters represented according to regional/language formatting? |
| Format string like `"%.2f"` | How many decimal places, width, and presentation rules apply? |

Example:

```java
var output = new ByteArrayOutputStream();
try (var formatter = new Formatter(
        output, StandardCharsets.UTF_8, Locale.US)) {
    formatter.format("Giá=%1$.2f", 12.5);
}
String formatted = output.toString(StandardCharsets.UTF_8);
```

The snippet requires importing `Formatter`, `ByteArrayOutputStream`, `Locale`, and `StandardCharsets`. `formatted` equals `"Giá=12.50"`. `Locale.US` makes the decimal separator a dot in the example; UTF-8 encodes the character `"á"` into bytes. **Do not assume that UTF-8 itself causes numbers to use a decimal dot.**

### 8.1. When to Use Formatter Instead of PrintWriter?

`PrintWriter.printf(...)` can also format text. `Formatter` is useful when you want a dedicated formatter object with an explicit charset and locale, or when working directly with the `Formatter` API. Choose based on application design; there is no requirement that every text file use `Formatter` just because Java 10 added new overloads.

## 9. `ByteArrayOutputStream.toString(Charset)` — A Particularly Useful Java 10 API

`ByteArrayOutputStream` accumulates bytes in memory. When you want to turn them into text, they must be decoded with the corresponding charset.

Java 10 adds:

```java
String text = output.toString(StandardCharsets.UTF_8);
```

This is a code snippet where `output` is a `ByteArrayOutputStream` and requires importing `StandardCharsets`. `toString(Charset)` **is not** `Object.toString()` printing a class name; it creates a `String` by **decoding the bytes** in the buffer.

Compare:

```java
var buffer = new ByteArrayOutputStream();
byte[] bytes = "Việt Nam".getBytes(StandardCharsets.UTF_8);
buffer.write(bytes, 0, bytes.length);

String text = buffer.toString(StandardCharsets.UTF_8);
```

Snippet inside a method, requiring `ByteArrayOutputStream` and `StandardCharsets`. `text.equals("Việt Nam")` is `true`.

One benefit of the `Charset` overload is avoiding `buffer.toString("UTF-8")` with a String encoding name, while also avoiding environment-dependent default decoding. This API has existed since Java 10 and remains handy for testing byte output produced by `PrintWriter` or `PrintStream`.

### 9.1. What If the Buffer Contains Malformed UTF-8 Bytes?

According to its Javadoc, `ByteArrayOutputStream.toString(Charset)` **replaces malformed/unmappable byte sequences** with the default replacement string when decoding, instead of automatically throwing an exception to enforce data quality.

Therefore, **returning a `String` does not prove the input bytes are completely valid**. When strict detection of invalid UTF-8 is required, use a `CharsetDecoder` configured with `CodingErrorAction.REPORT`. A runnable example is in Section 12.

## 10. Complete Program 1 — In-Memory I/O with Four APIs

Create the file **`CharsetRoundTripDemo.java`**. This program uses the Java 10 `Charset`-taking overloads in `PrintWriter`, `PrintStream`, `Scanner`, `Formatter`, and uses `ByteArrayOutputStream.toString(Charset)`. The `InputStreamReader` part is a pre-existing API, yet it remains the standard way to illustrate the decoding side.

```java
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Formatter;
import java.util.Locale;
import java.util.Scanner;

public class CharsetRoundTripDemo {
    public static void main(String[] args) throws Exception {
        var utf8 = StandardCharsets.UTF_8;
        String original = "Tiếng Việt: Hà Nội, Huế";

        var bytes = new ByteArrayOutputStream();
        try (var writer = new PrintWriter(bytes, true, utf8)) {
            writer.print(original);
            writer.flush();
            System.out.println("printWriterError=" + writer.checkError());
        }
        System.out.println("writerRoundTrip="
                + original.equals(bytes.toString(utf8)));

        var printed = new ByteArrayOutputStream();
        try (var printStream = new PrintStream(printed, true, utf8)) {
            printStream.print("Café | €");
        }
        System.out.println("printStreamRoundTrip="
                + "Café | €".equals(printed.toString(utf8)));

        var input = new ByteArrayInputStream(
                "mã-01;hợp lệ".getBytes(utf8));
        try (var scanner = new Scanner(input, utf8)) {
            scanner.useDelimiter(";");
            String code = scanner.next();
            String status = scanner.next();
            System.out.println("scannerTokens="
                    + ("mã-01".equals(code)
                            && "hợp lệ".equals(status)));
        }

        var formatted = new ByteArrayOutputStream();
        try (var formatter = new Formatter(
                formatted, utf8, Locale.US)) {
            formatter.format("Giá=%1$.2f", 12.5);
        }
        System.out.println("formatterRoundTrip="
                + "Giá=12.50".equals(formatted.toString(utf8)));

        var readerInput = new ByteArrayInputStream(
                original.getBytes(utf8));
        try (var reader = new BufferedReader(
                new InputStreamReader(readerInput, utf8))) {
            System.out.println("readerRoundTrip="
                    + original.equals(reader.readLine()));
        }
    }
}
```

**Compile and run using a JDK supporting target Java 10:**

```bash
javac --release 10 -encoding UTF-8 CharsetRoundTripDemo.java
java CharsetRoundTripDemo
```

**Exact stdout:**

```text
printWriterError=false
writerRoundTrip=true
printStreamRoundTrip=true
scannerTokens=true
formatterRoundTrip=true
readerRoundTrip=true
```

### 10.1. Step-by-Step Explanation

1. `utf8` is the single `Charset` object passed consistently across all character/byte conversion steps.
2. `PrintWriter(bytes, true, utf8)` encodes `original`; `flush()` ensures data is pushed into `ByteArrayOutputStream` before decoding. `checkError()` returns `false` on a normal run.
3. `bytes.toString(utf8)` decodes the bytes using **the exact same charset** used for writing. Comparing with `String.equals` confirms the accented string is restored.
4. `PrintStream(printed, true, utf8)` does the same for a string containing `é` and the `€` symbol.
5. `Scanner(input, utf8)` reads UTF-8 data and splits two tokens by `;`; delimiter correctness is separate from the charset.
6. `Formatter(formatted, utf8, Locale.US)` handles two concerns at once: formatting the number `12.5` as `12.50` per the selected locale and encoding Vietnamese characters into UTF-8.
7. `InputStreamReader(..., utf8)` decodes in the reverse direction and `BufferedReader.readLine()` reads the line; this pre-Java 10 reading technique is kept because it remains valid and straightforward.

**Meaning of `-encoding UTF-8`:** that flag specifies the encoding of the **`.java` source file** when `javac` reads accented characters. It is **different** from `StandardCharsets.UTF_8`, which specifies the encoding of data when the program **runs**. In real projects, both should be configured consistently, without mistaking them for the same setting.

## 11. Complete Program 2 — Writing and Reading Files with Charset

Create the file **`CharsetFileDemo.java`**. The example creates a temporary file and sequentially tests three Java 10 text-writing APIs: `PrintWriter(File, Charset)`, `PrintStream(File, Charset)`, and `Formatter(File, Charset, Locale)`. After each write, `Scanner(Path, Charset)` reads the file back.

```java
import java.io.PrintStream;
import java.io.PrintWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Formatter;
import java.util.Locale;
import java.util.Scanner;

public class CharsetFileDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("j10-charset-", ".txt");
        try {
            try (var writer = new PrintWriter(
                    file.toFile(), StandardCharsets.UTF_8)) {
                writer.print("Café");
            }
            try (var scanner = new Scanner(
                    file, StandardCharsets.UTF_8)) {
                System.out.println("filePrintWriter="
                        + "Café".equals(scanner.next()));
            }

            try (var out = new PrintStream(
                    file.toFile(), StandardCharsets.UTF_8)) {
                out.print("Hà_Nội");
            }
            try (var scanner = new Scanner(
                    file, StandardCharsets.UTF_8)) {
                System.out.println("filePrintStream="
                        + "Hà_Nội".equals(scanner.next()));
            }

            try (var formatter = new Formatter(
                    file.toFile(), StandardCharsets.UTF_8, Locale.US)) {
                formatter.format("%.2f", 12.5);
            }
            try (var scanner = new Scanner(
                    file, StandardCharsets.UTF_8)) {
                System.out.println("fileFormatter="
                        + "12.50".equals(scanner.next()));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Commands:

```bash
javac --release 10 -encoding UTF-8 CharsetFileDemo.java
java CharsetFileDemo
```

**Stdout:**

```text
filePrintWriter=true
filePrintStream=true
fileFormatter=true
```

### 11.1. Points to Note

- The file is created in the **operating system's temporary directory**, avoiding a machine-dependent absolute path.
- `try-with-resources` ensures the writer/print stream/formatter/scanner is closed, avoiding reads while data still sits in the writer's buffer.
- The file is **overwritten** on each creation of a writer/print stream/formatter. This is an example testing constructors on the same temporary file; it is **not** a file-append demo. If appending is needed, choose an API with the appropriate open mode.
- `Scanner(Path, Charset)` is a Java 10 overload; in the example it reads simple tokens without assuming a default encoding.
- `finally` deletes the temporary file even if an exception occurs during testing; a file deletion failure is still a real I/O error that may be propagated to the caller.
- `PrintWriter(File, Charset)` and other file overloads can throw `IOException` when a file cannot be opened/created. Therefore `main` in the demo allows `throws Exception` to keep the learning code brief, whereas real applications should catch/propagate exceptions according to API design.

If a file must be updated safely with controlled atomic replacement or multi-process handling, specifying the charset alone is **not enough**. Design file lifecycle, transactions, and write modes separately.

## 12. Complete Program 3 — Strict Decoding Instead of Silent Replacement

A buffer may contain bytes that are invalid according to UTF-8. `ByteArrayOutputStream.toString(Charset)` uses replacement rules for erroneous characters. If the requirement is to **reject invalid data**, you need `CharsetDecoder` and `CodingErrorAction.REPORT`.

File **`CharsetFailureDemo.java`**:

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

public class CharsetFailureDemo {
    public static void main(String[] args) {
        byte[] malformed = {(byte) 0xC3, (byte) 0x28};
        var buffer = new ByteArrayOutputStream();
        buffer.write(malformed, 0, malformed.length);

        String decoded = buffer.toString(StandardCharsets.UTF_8);
        System.out.println("replacementUsed="
                + decoded.contains("\uFFFD"));

        boolean strictRejected = false;
        try {
            StandardCharsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
                .decode(ByteBuffer.wrap(malformed));
        } catch (CharacterCodingException expected) {
            strictRejected = true;
        }
        System.out.println("strictRejected=" + strictRejected);

        byte[] correctBytes = "Café".getBytes(StandardCharsets.UTF_8);
        String wrong = new String(
                correctBytes, StandardCharsets.ISO_8859_1);
        System.out.println("wrongCharsetMatches="
                + "Café".equals(wrong));
    }
}
```

Compile and run:

```bash
javac --release 10 -encoding UTF-8 CharsetFailureDemo.java
java CharsetFailureDemo
```

**Stdout:**

```text
replacementUsed=true
strictRejected=true
wrongCharsetMatches=false
```

Explanation:

1. The byte pair `0xC3, 0x28` **is not a valid UTF-8 sequence**. `ByteArrayOutputStream.toString(StandardCharsets.UTF_8)` replaces the invalid part with the replacement character U+FFFD (`\uFFFD`), so `replacementUsed=true`.
2. `StandardCharsets.UTF_8.newDecoder()` creates a configurable decoder. The two calls `onMalformedInput(REPORT)` and `onUnmappableCharacter(REPORT)` request error reporting instead of silent replacement. `decode(...)` therefore throws an exception of type `CharacterCodingException`.
3. The bytes of `"Café"` were properly produced in UTF-8, yet decoding with ISO-8859-1 yields a different string, resulting in `wrongCharsetMatches=false`. This is an **encoding mismatch**, not necessarily malformed input under the wrong charset.
4. `CharsetDecoder` is an API predating Java 10; it is used here because it remains the standard tool when stricter data-quality control is required than the convenience overload `toString(Charset)`.

### 12.1. Do Not Confuse "Decoder Did Not Throw" with "File Has the Right Encoding"

A byte sequence can be acceptable in one charset without carrying its original meaning. Hence, **an exception-free result is insufficient to determine the source's charset**. Obtain the charset from the file/protocol contract (headers, metadata, format standard) or a purpose-built reliable detection step.

If JSON data or a protocol has a standardized encoding, follow **that format's specification**. Do not substitute encodings based on the running machine's `Charset.defaultCharset()`.

## 13. Default Charset in Modern JDK Versions

Since **JDK 18**, JEP 400 establishes **UTF-8 as the default charset** for standard Java SE APIs, with specific compatibility options and environment exceptions. On JDK 17 and earlier, the default charset can depend on the operating system or machine configuration. Therefore:

- `new PrintWriter(output)` and `new Scanner(input)` may rely on the default charset if no charset is passed.
- `new PrintWriter(output, true, StandardCharsets.UTF_8)` and `new Scanner(input, StandardCharsets.UTF_8)` state the intended format explicitly, independent of default configuration.
- Even though many modern JDKs default to UTF-8, **explicitly declaring the charset remains good practice** when reading/writing data exchanged between systems, stored long-term, or governed by a specific protocol.
- The charset used for `System.out` and console streams may depend on separate console/launch configuration; do not infer that changing the default charset will automatically fix all terminal display glitches.

Nor should legacy files be assumed to be UTF-8 just because newer JDKs default to UTF-8. Choose the charset based on the **data source**, not solely on the JDK version.

### 13.1. Source Compiler Flag Differs from Runtime Charset

`javac -encoding UTF-8` specifies **how javac reads `.java` files**. `StandardCharsets.UTF_8` specifies **how the program converts bytes and characters at runtime**. Environment variables and console configuration are yet another separate concern.

For example, in a Maven/Gradle project, source code saved in UTF-8 while I/O APIs use the environment default can still fail if external data has a different encoding. Conversely, I/O using UTF-8 while source code is read with the wrong encoding can corrupt accented string literals right at compile time.

## 14. Error Handling and Resource Lifecycle

Constructors taking a `Charset` object make code clearer, but they do not eliminate I/O risks.

| Scenario | Cause/Exception or Symptom | How to Handle |
|---|---|---|
| Charset object is `null` | Many constructors or methods throw `NullPointerException` | Never pass null; use `StandardCharsets` or validate config |
| User-supplied charset name is invalid | `Charset.forName(...)` may throw `IllegalCharsetNameException` or `UnsupportedCharsetException` | Validate config, provide a clear error message |
| File does not exist / cannot be created | Constructors taking `File`/`Path` may throw an I/O exception | Check permissions, paths, and propagate errors properly |
| PrintWriter write encounters an I/O error | `print` methods may not throw directly | Call `checkError()` at confirmation points |
| PrintStream write encounters an I/O error | Has the `checkError()` error-status mechanism | Inspect and react to write failures |
| Scanner reads a failing source | `Scanner.ioException()` can supply the last I/O error | Check it if I/O reliability matters |
| Malformed UTF-8 data | Convenience overloads may replace bad characters | Use `CharsetDecoder` with `REPORT` if rejection is required |
| Reader/writer not closed | Data remains in buffer or resource leak | `try-with-resources`/`flush` at the right time |
| Closing a wrapper while the underlying stream is still needed | Many wrappers close the underlying source too | Clearly define stream ownership and lifecycle |
| Reading a file with a different charset than used when writing | Mojibake or corrupted content | Pass the contract charset on both sides |

### 14.1. Choosing an API Based on Error-Reporting Requirements

`PrintWriter`/`PrintStream` are convenient for formatted text output, yet when correctness depends on **every write error being detected and explicitly handled**, many applications choose `BufferedWriter`/`Files.newBufferedWriter` (with Charset), since their write methods report `IOException` directly.

**Do not treat these as obsolete APIs:** `PrintWriter` and `PrintStream` are still completely viable. What matters is the application's **error contract and ownership**.

### 14.2. Unicode BOM and Newlines Are Not Fully Decided by Charset Alone

- UTF-8 does not require a byte-order mark (BOM). Do not assume every UTF-8 writer emits a BOM.
- Some external files may include a BOM; how the application detects/strips a BOM must be defined according to the format.
- `println` may emit an environment-dependent line separator. If a protocol requires exact `\n` bytes, write the protocol-specified newline rather than relying on the device's default newline.
- Charset only solves **character encoding**; it does not automatically handle Unicode normalization, CSV escaping, delimiters, or file line endings.

## 15. When to Use Java 10 APIs vs. Other Modern APIs?

| Need | Suggested Choice | Version Milestone |
|---|---|---|
| Print text with a charset to an `OutputStream` | `PrintWriter(out, autoFlush, charset)` | Java 10 |
| Print text and interact with PrintStream API | `PrintStream(out, autoFlush, charset)` | Java 10 |
| Tokenize text from a file/stream by charset | `Scanner(fileOrStream, charset)` | Java 10 |
| Format according to Locale and encode text together | `Formatter(out, charset, locale)` | Java 10 |
| Decode a byte buffer into a String | `ByteArrayOutputStream.toString(charset)` | Java 10 |
| Read lines of text with an explicit decoder | `InputStreamReader(in, charset)` + `BufferedReader` | Existed before Java 10 |
| Read/write text files with NIO reader/writer | `Files.newBufferedReader/path..., charset` | Existed before Java 10 |
| Read an entire text file into a String | `Files.readString(path, charset)` | Java 11 |
| Write an entire String into a file | `Files.writeString(path, text, charset, ...)` | Java 11 |
| Need to detect corrupt UTF-8 bytes without allowing replacement | `CharsetDecoder` configured with `CodingErrorAction.REPORT` | Existed before Java 10 |

The lesson is about **passing a Charset object**, not forcing use of the newest class. Choose the API according to how the application genuinely reads/writes: lines or tokens, small files or large streams, formatted or unformatted, and what error control or lifecycle is needed.

## 16. Testing Properly and Avoiding Machine Dependence

### 16.1. Round-Trip Testing

A good round-trip test needs:

1. Text containing at least one non-ASCII character, e.g., `"Hà Nội, Huế"`.
2. Encoding with `StandardCharsets.UTF_8`, without using the default charset.
3. Decoding with **the same Charset object**.
4. Comparing with `String.equals` (or an equivalent test assertion).
5. Testing both actual writers and readers if the production path goes through multiple wrapper layers.

Using only letters like `"ABC"` is not a sufficient test to catch choosing UTF-8 vs. ISO-8859-1 incorrectly because ASCII bytes are identical across many charsets.

### 16.2. Mismatch Testing

Intentionally use a mismatched charset and prove `equals` returns false, **without** printing the corrupted characters and asserting a specific mojibake string if doing so makes the test depend on the display environment.

`CharsetFailureDemo` above demonstrates a stable pattern: a boolean test `wrongCharsetMatches=false`, independent of fonts/terminals.

### 16.3. Testing Corrupted Data

Use a malformed UTF-8 byte sequence and verify:
- Convenience decode overloads may apply replacement;
- `CharsetDecoder` with `REPORT` throws `CharacterCodingException`.

Test the **error type or behavior**, rather than relying on the exception's default message string.

### 16.4. Temporary File Testing and Cleanup

- Create files with `Files.createTempFile`, without hardcoding a path that might not exist.
- Close the writer before the reader opens the file to avoid issues with data still sitting in buffers.
- Delete the file in `finally`.
- Do not share a single file across multiple tests running in parallel without coordination.

### 16.5. Testing Locale Formatting Independently of Charset

Set `Locale.US` in the Formatter example so `12.50` output is stable. Use UTF-8 for both encode/decode. If an application uses a different `Locale`, the test must assert the exact formatting for the specified locale, rather than concluding a decimal separator difference is a charset bug.

## 17. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Charset is a data type that stores text." | `Charset` defines how to encode/decode between characters and bytes. |
| "Reading bytes always knows the encoding automatically." | No. You must pick the right charset per the data contract. |
| "Java 10 introduced `InputStreamReader(in, Charset)`." | No. That constructor has existed since Java 1.4. |
| "Java 10 introduced `Files.readString`." | No. `Files.readString` is Java 11. |
| "Java 10 PrintWriter has Charset, so flush/close aren't needed." | False. Buffers and resource lifecycles still need management. |
| "PrintWriter.print will always auto-flush if autoFlush=true." | No; `PrintWriter` auto-flushes on `println`, `printf`, or `format`. |
| "Both Charset and Locale format numbers." | False. Charset encodes/decodes bytes; Locale affects regional/linguistic presentation. |
| "`ByteArrayOutputStream.toString(Charset)` always rejects bad bytes." | No. It uses replacement on malformed/unmappable input; use a `REPORT` decoder if rejection is needed. |
| "No exception means the encoding is right." | No. Decoding with the wrong charset can still return text, just with wrong content. |
| "Modern JDKs default to UTF-8 so Charset can be omitted everywhere." | Not recommended; exchanged data or legacy files must use the right explicit encoding. |
| "`javac -encoding UTF-8` also controls the charset of files the app writes." | False. This flag only controls how `javac` reads **source code**. |
| "PrintStream.write(byte[]) will automatically re-encode to UTF-8." | No. That writes raw bytes; the charset applies to character-output operations. |
| "Closing Scanner doesn't affect the underlying InputStream." | It may close the underlying source; ownership must be managed. |
| "UTF-8 is always exactly `String.length()` bytes long." | False. Non-ASCII characters can take multiple bytes; Java Strings use UTF-16 code units. |
| "`Charset.forName` accepts any name." | No. Invalid or unsupported names can throw exceptions. |

## 18. Review Questions with Answers

**Question 1.** What is the main `Charset` addition in Java 10 I/O?

**Answer:** Several constructors and a method newly accept a `Charset` directly, notably in `PrintWriter`, `PrintStream`, `Scanner`, `Formatter`, and `ByteArrayOutputStream.toString(Charset)`. That does not mean `Charset` or all charset-aware I/O started in Java 10.

**Question 2.** Should you use `"UTF-8"` or `StandardCharsets.UTF_8` when the charset is specified as UTF-8?

**Answer:** `StandardCharsets.UTF_8` is generally clearer because it is a standard charset object guaranteed to be supported by Java, without relying on typing an encoding name string.

**Question 3.** Why might `new PrintWriter(stream, true, StandardCharsets.UTF_8)` still need `flush()` after `print(...)`?

**Answer:** `autoFlush=true` on `PrintWriter` does not auto-flush every `print` call. Call `flush` or close the writer properly when data needs to be pushed out to the underlying output.

**Question 4.** Does `Scanner(input, utf8)` automatically use `Locale.US`?

**Answer:** No. Charset determines byte decoding; locale affects formatting/parsing of certain tokens. To use a specific locale, call `useLocale(...)`.

**Question 5.** In `Formatter(out, UTF8, Locale.US)`, what is the charset for, and what is the locale for?

**Answer:** Charset encodes text into bytes; locale controls representation of numbers, dates, and regional rules when formatting.

**Question 6.** Does `ByteArrayOutputStream.toString(StandardCharsets.UTF_8)` throw `CharacterCodingException` on invalid UTF-8 data?

**Answer:** Not under this convenience overload's contract: malformed/unmappable sequences are replaced with the replacement string. To reject them, use `CharsetDecoder` with `CodingErrorAction.REPORT`.

**Question 7.** Why can decoding UTF-8 bytes with ISO-8859-1 produce no error yet still be wrong?

**Answer:** Bytes are interpreted according to a different character table, producing characters that do not match the original text. No exception does not mean the encoding matches.

**Question 8.** Is `Files.readString(Path, Charset)` available when targeting Java 10?

**Answer:** No, it was introduced in Java 11. When targeting Java 10, you can use `Scanner(Path, Charset)` or an appropriate Reader.

**Question 9.** When do you need `CharsetDecoder` instead of just `new String(bytes, utf8)`?

**Answer:** When corrupted data must be detected/rejected, or the application needs a specific policy for malformed/unmappable input.

**Question 10.** Why did the demos use `-encoding UTF-8` when compiling?

**Answer:** So `javac` accurately reads accented literals in the `.java` source file. That is source encoding, distinct from the program's runtime I/O encoding.

**Question 11.** On JDK 18+, should you assume by default that every external file is UTF-8?

**Answer:** No. The JDK's default charset policy is more modern, but external files/protocols must be decoded according to their actual format.

**Question 12.** What is `PrintWriter.checkError()` for?

**Answer:** It reports the I/O error status of PrintWriter because print methods normally do not throw `IOException` directly. It does not replace a strict decoder/encoder for checking all character-level issues.

## 19. Official Documentation

- [Oracle Java SE 10 — Uses of Charset](https://docs.oracle.com/javase/10/docs/api/java/nio/charset/class-use/Charset.html): lists constructors and methods taking `Charset` in `java.io` and `java.util`.
- [Oracle Java SE 10 — PrintWriter](https://docs.oracle.com/javase/10/docs/api/java/io/PrintWriter.html): `Charset`-taking constructors, `Since: 10`, and `checkError()`.
- [Oracle Java SE 10 — PrintStream](https://docs.oracle.com/javase/10/docs/api/java/io/PrintStream.html): new `Charset`-taking constructors and character-printing policy.
- [Oracle Java SE 10 — Scanner](https://docs.oracle.com/javase/10/docs/api/java/util/Scanner.html): overloads taking `Charset` when reading bytes from File, InputStream, Path, Channel.
- [Oracle Java SE 10 — Formatter](https://docs.oracle.com/javase/10/docs/api/java/util/Formatter.html): constructors taking `Charset` together with `Locale`.
- [Oracle Java SE 10 — ByteArrayOutputStream](https://docs.oracle.com/javase/10/docs/api/java/io/ByteArrayOutputStream.html): `toString(Charset)` (Since: 10) and replacement for invalid data.
- [Oracle Java SE 21 — Charset](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/Charset.html): encoding/decoding mechanisms still applicable in modern Java.
- [Oracle Java SE 21 — StandardCharsets](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard charsets guaranteed to be supported.
- [Oracle Java SE 21 — CharsetDecoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/charset/CharsetDecoder.html): handling malformed/unmappable input with `CodingErrorAction.REPORT`.
- [OpenJDK JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): milestone changing the default charset in JDK 18; does not replace explicit charset specification when external data has its own contract.

**Takeaway:** `Charset` is the **character ↔ byte conversion rule**. Java 10 lets you pass `Charset` directly into many constructors of `PrintWriter`, `PrintStream`, `Scanner`, `Formatter`, and into `ByteArrayOutputStream.toString(Charset)`. Use `StandardCharsets.UTF_8` when it matches the data format, write and read with the same charset, manage flush/close/I/O errors, and use `CharsetDecoder` with `REPORT` when you need to reject improperly encoded text.
