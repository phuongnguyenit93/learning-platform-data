# `Scanner` with `InputStream` and `Charset` (Java 10+)

## 1. The Problem: Reading Bytes into Text with the Right Encoding

`InputStream` supplies **bytes**, not Unicode characters yet. When reading text from files, network connections, memory, or standard input, an application must know the **charset** that the data producer used to encode characters into bytes.

Since **Java 10**, `java.util.Scanner` has a constructor that accepts `java.nio.charset.Charset` directly:

```java
Scanner scanner = new Scanner(inputStream, StandardCharsets.UTF_8);
```

This is an illustrative snippet inside a method; `inputStream` is an `InputStream` already created and open. Imports for `java.util.Scanner` and `java.nio.charset.StandardCharsets` are needed.

By passing `StandardCharsets.UTF_8`, we state explicitly how bytes are decoded. `Scanner` can then **read line by line**, **split tokens by delimiter**, or **parse tokens into numbers**.

**Key principle:** Charset controls **bytes → characters**, whereas delimiters, locale, and methods like `nextInt()` control **characters → tokens/values**. These are distinct steps and must be configured appropriately per the data contract.

This API remains current Java; there is no need to use a string charset name when a `Charset` object is available.

## 2. The Constructor Added in Java 10 and Related Forms

Signature published by Java SE:

```java
public Scanner(InputStream source, Charset charset)
```

This is a **JDK constructor signature**, not a custom method to write. It is marked `Since: 10` in the Javadoc.

Common ways to construct a Scanner:

| Construction Form | Source | How Charset Is Determined |
| --- | --- | --- |
| `new Scanner(in)` | `InputStream` | Uses the default used by the API/runtime; does not explicitly express the source protocol |
| `new Scanner(in, "UTF-8")` | `InputStream` | By charset **name** as a String |
| `new Scanner(in, StandardCharsets.UTF_8)` | `InputStream` | By a specific **`Charset` object**; constructor since Java 10 |
| `new Scanner(path, StandardCharsets.UTF_8)` | `Path` | Opens the file at `Path` and decodes using Charset; constructor also since Java 10 |
| `new Scanner(reader)` | `Readable` such as `Reader` | Data has already been decoded into characters at the Reader layer |

Strengths of the `Charset` overload:

- Allows type-safe constants such as `StandardCharsets.UTF_8`, `ISO_8859_1`, and `UTF_16`.
- Avoids repeating encoding names as strings and prevents spelling errors when the charset is known upfront.
- If the charset is dynamically chosen in a configuration step, a validated `Charset` object can be passed and reused consistently.
- Works directly with existing streams: `Files.newInputStream(path)`, `ByteArrayInputStream`, or an InputStream returned from an API.

Do not confuse it with `new Scanner(String source)`: that overload receives **the text content itself** to scan, **not a file path**. `new Scanner("data.txt")` scans the characters inside the string `"data.txt"`.

## 3. Processing Flow: Encoding and Decoding Must Match

You can picture the flow as:

```text
Source text: "Tiếng Việt"
   |
   |  encode, e.g., UTF-8
   v
Byte sequence in InputStream
   |
   |  Scanner(InputStream, Charset UTF-8)
   v
Java characters (Unicode)
   |
   +--> nextLine()  : line of text
   +--> next()      : token
   +--> nextInt()   : integer from token, also depends on locale/radix
```

If bytes were encoded in UTF-8 but decoded with ISO-8859-1, accented Vietnamese characters **may be corrupted**. Selecting `StandardCharsets.UTF_8` in code cannot magically turn an ISO-8859-1 source into UTF-8; the charset is an **agreement with the data producer**.

Minimal example with UTF-8 data in memory:

```java
String message = "Xin chào Việt Nam";
byte[] bytes = message.getBytes(StandardCharsets.UTF_8);

try (Scanner scanner = new Scanner(
        new ByteArrayInputStream(bytes),
        StandardCharsets.UTF_8)) {
    String decoded = scanner.nextLine();
    System.out.println(message.equals(decoded)); // true
}
```

The snippet requires `java.io.ByteArrayInputStream`, `java.nio.charset.StandardCharsets`, and `java.util.Scanner`. `getBytes(UTF_8)` on the write side and `Scanner(..., UTF_8)` on the read side **use the same standard**; thus the Unicode content is accurately restored.

Avoid parameterless `new String(bytes)` or `text.getBytes()` in examples requiring portability, as they do not express the data protocol's charset. On modern JDKs, the default may be UTF-8, yet specifying the charset **at the I/O boundary** is still recommended whenever the data format requires it.

## 4. Using `StandardCharsets` Instead of String Names When Known Ahead of Time

`StandardCharsets` provides standard charset constants always supported by Java:

```java
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;

Charset utf8 = StandardCharsets.UTF_8;
Charset latin1 = StandardCharsets.ISO_8859_1;
Charset ascii = StandardCharsets.US_ASCII;
Charset utf16 = StandardCharsets.UTF_16;
```

These are illustrative declarations inside a method. These constants avoid runtime name lookups. If another charset determined by data is needed, use:

```java
Charset selected = Charset.forName(configuredName);
Scanner scanner = new Scanner(inputStream, selected);
```

This assumes `configuredName` is a charset name from configuration and `inputStream` is open. `Charset.forName` can throw exceptions when the name is invalid or the charset is unsupported; applications should handle **configuration** errors at the boundary rather than silently guessing another charset.

**Distinguish these errors:**

- Non-existent charset name: a **configuration choice** error, which may occur at `Charset.forName(...)` or the `String`-name overload.
- Bytes decoded with the wrong charset: data may suffer **mojibake** (incorrectly displayed characters) without necessarily throwing an exception.
- Data containing bytes invalid for the charset: depending on the decoder mechanism, characters may be replaced or error handling may be needed under a strict policy.

If you need to **precisely detect malformed bytes and reject the file**, design a controlled decoding step using `CharsetDecoder` with `CodingErrorAction.REPORT` at the appropriate read layer, rather than assuming `Scanner` is a strict encoding validator.

## 5. Example: Reading Line by Line with `hasNextLine()` and `nextLine()`

For multi-line text data, `nextLine()` is usually clearest:

```java
String text = "Tên: An\nĐịa điểm: Hà Nội\n";
byte[] data = text.getBytes(StandardCharsets.UTF_8);

try (var scanner = new Scanner(
        new ByteArrayInputStream(data),
        StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        System.out.println(line);
    }
}
```

Requires importing `java.util.Scanner`, `ByteArrayInputStream`, and `StandardCharsets`. Both lines print with Vietnamese diacritics properly if the console **output** environment also supports those characters; **console output encoding** is separate from the source InputStream's charset.

Keep in mind:

- `hasNextLine()` checks whether another line is available; it may **block waiting for data** if the source is an open stream that has not yet received enough data.
- `nextLine()` reads the remainder of the current line and skips past the line separator; the returned string **does not include** the line terminator.
- If called when no line remains, `nextLine()` can throw `NoSuchElementException`.
- Not every multi-word string should be read with `next()`: `next()` only grabs a token up to a delimiter; the default delimiter matches whitespace characters.

For a name containing spaces like `"Nguyễn Văn An"`, `nextLine()` is appropriate to read **the whole name**. Default `next()` would split that name into multiple tokens.

## 6. Example: Reading Tokens and Parsing Numbers

`Scanner` is often used for "one line with several simple fields" data, such as:

```text
coffee 3 12.50
```

Read as follows:

```java
byte[] data = "coffee 3 12.50".getBytes(StandardCharsets.UTF_8);

try (var scanner = new Scanner(
        new ByteArrayInputStream(data),
        StandardCharsets.UTF_8)) {
    scanner.useLocale(Locale.ROOT);

    String item = scanner.next();
    int count = scanner.nextInt();
    double price = scanner.nextDouble();

    System.out.printf(Locale.ROOT,
            "item=%s,count=%d,price=%.2f%n", item, count, price);
}
```

The snippet needs imports for `java.util.Locale`, `Scanner`, `ByteArrayInputStream`, and `StandardCharsets`.

Output:

```text
item=coffee,count=3,price=12.50
```

`Scanner` defaults to a **whitespace**-based delimiter when splitting tokens. `next()` fetches the token `coffee`; `nextInt()` reads `3`; `nextDouble()` reads `12.50`.

Why call `useLocale(Locale.ROOT)`? Number syntax parsed by `Scanner` **depends on locale**. In some locales, a comma is the decimal separator and a dot may serve another role. For data exchange formats specifying `.` as the decimal point, configuring `Locale.ROOT` keeps the example deterministic.

**Charset does not replace Locale**. Charset interprets bytes into characters; Locale affects how `nextDouble()`, `nextInt()`, and related methods recognize numeric representations.

The `double` example only illustrates parsing. For monetary amounts requiring exact calculation, consider `BigDecimal` or a business-appropriate numeric type rather than defaulting to binary floating point.

## 7. Delimiters Are Regular Expressions

To split simple comma-separated data:

```java
byte[] data = "A, B, C".getBytes(StandardCharsets.UTF_8);

try (var scanner = new Scanner(
        new ByteArrayInputStream(data),
        StandardCharsets.UTF_8)) {
    scanner.useDelimiter("\\s*,\\s*");

    while (scanner.hasNext()) {
        System.out.println("token=" + scanner.next());
    }
}
```

Output:

```text
token=A
token=B
token=C
```

In a Java String, `"\\s*,\\s*"` is a regex matching a comma with optional whitespace on either side. `useDelimiter(...)` **does not change the charset** and **does not alter source bytes**; it only adjusts how Scanner splits the decoded characters.

**Do not use `useDelimiter(",")` as a full CSV parser** if data has commas inside quotes, quote escaping, or complex multi-field lines. For real CSV, use a CSV parser supporting the full format.

Each call to `useDelimiter` sets a new delimiter for the scanner. Operations like `findInLine` have their own rules; not every Scanner search method is affected by the delimiter.

## 8. Pitfall When Using `nextInt()` Followed by `nextLine()`

`nextInt()` consumes the **numeric token**, but typically does not consume the trailing line terminator. Thus, right after `nextInt()`, a call to `nextLine()` may return an empty string / the rest of **that same line**.

Example source:

```text
42
Full Name
```

Proper way to read when the number sits alone on its line:

```java
byte[] data = "42\nFull Name\n"
        .getBytes(StandardCharsets.UTF_8);

try (var scanner = new Scanner(
        new ByteArrayInputStream(data), StandardCharsets.UTF_8)) {
    int id = scanner.nextInt();
    scanner.nextLine(); // consume the remainder of the line containing id
    String name = scanner.nextLine();
    System.out.println("id=" + id + ";name=" + name);
}
```

Output:

```text
id=42;name=Full Name
```

**Do not blindly insert an "extra" `nextLine()`** if the data layout differs from the example. For instance, if a line has both an id and a name after it, `nextLine()` right after `nextInt()` would contain that name; skipping it would lose data.

Another easy-to-control strategy is to **read a line first and then parse** the line's contents with `Integer.parseInt` or a separate Scanner. Decide based on the input format, not by rote trickery.

## 9. Lifecycle Management: Closing Scanner Also Closes Its Source

`Scanner` implements `Closeable`, so use **try-with-resources** when the application owns the source resource:

```java
try (Scanner scanner = new Scanner(
        Files.newInputStream(path),
        StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        // Process line.
    }
}
```

This illustrates code inside a method declaring or handling `IOException` when opening the file; import `java.nio.file.Files`, `Path`, `java.util.Scanner`, and `StandardCharsets`.

According to Javadoc, when `Scanner.close()` runs, it **closes its underlying readable source if that source implements `Closeable`**. `InputStream` implements `Closeable`, so closing Scanner normally closes the stream it wraps too.

Advantages of try-with-resources:

- Closes the resource even if code inside the block throws an exception.
- Clearly scopes ownership and usage of the Scanner.
- Eliminates manual `scanner.close()` calls on every exit path of a method.

**Warning regarding `System.in`:** if you create a `Scanner` wrapping `System.in` and close the Scanner, the process's standard input is also closed. If `System.in` is still needed by other components, clarify **who owns and has the right to close** this source. Do not apply try-with-resources to a borrowed stream without checking the ownership contract.

Furthermore, after a Scanner is closed, calling further scan operations can throw `IllegalStateException`.

## 10. Example: Opening a UTF-8 File via InputStream and Checking I/O Errors

Given a `Path`, you can explicitly open an `InputStream` and pass it to Scanner:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Scanner;

static List<String> readUtf8Lines(Path path) throws IOException {
    try (Scanner scanner = new Scanner(
            Files.newInputStream(path), StandardCharsets.UTF_8)) {

        var lines = new ArrayList<String>();
        while (scanner.hasNextLine()) {
            lines.add(scanner.nextLine());
        }

        IOException error = scanner.ioException();
        if (error != null) {
            throw error;
        }
        return List.copyOf(lines);
    }
}
```

This is an **illustrative method** meant to live inside a class. `Files.newInputStream(path)` can throw `IOException` when opening the file. Scanner handles decoding the file contents as UTF-8.

**Important point:** if the underlying `Readable` throws `IOException` while scanning, the Javadoc states that Scanner **assumes it has reached the end of input**; the most recent exception can be retrieved via `scanner.ioException()`. If the application must distinguish **normal end-of-file** from a **read failure**, check `ioException()` after the loop.

The method above creates an unmodifiable result List with `List.copyOf` on success. Because `nextLine()` returns non-null strings, this satisfies null constraints. Do not assume `ioException() == null` means all input content obeys the **business format**: that requires a dedicated validator/parser.

Note: `Scanner` is not the optimal default solution for **every** text file. When only reading lines and high throughput is needed, `Files.newBufferedReader(path, charset)` or `BufferedReader` may be simpler or more effective. `Scanner` shines when you also need **tokenization, regex delimiters, and number parsing**.

## 11. `System.in`: Keyboard/Terminal Charset May Differ from Default

`System.in` is an `InputStream`. Syntactically, you can write:

```java
Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);
```

However, this is **semantically accurate only** if the bytes sent to `System.in` by the terminal or input producer are genuinely encoded in UTF-8. Some environments use a separate charset mechanism for standard input, which may be reflected via `stdin.encoding` and differ from Java's default charset.

Determine the charset from the **actual input contract**, rather than forcing UTF-8 just because modern programs commonly use UTF-8. For command-line tools, you may need to consult the execution environment's console/stdin settings.

Regarding resource management: do not close a Scanner wrapping `System.in` if the program or another module still needs to read standard input later. You can manage a single shared Scanner at the application's lifecycle owner. `Scanner` **is not thread-safe for concurrent sharing** without proper synchronization, so avoid letting multiple components independently construct Scanners competing to read from `System.in`.

## 12. Exceptions to Distinguish in InputStream Processing

| Scenario | Observed Behavior | How to Handle |
| --- | --- | --- |
| Passing `null` as `source` or `charset` | `NullPointerException` | Validate required parameters right at the boundary |
| No next token and calling `next()` | `NoSuchElementException` | Use `hasNext()` when format allows end of data |
| No next line and calling `nextLine()` | `NoSuchElementException` | Use `hasNextLine()` |
| Invalid token for `nextInt()`/`nextDouble()` | `InputMismatchException` | Check `hasNextInt()`/`hasNextDouble()` or handle parse errors |
| Calling scan methods after closing | `IllegalStateException` | Do not reuse a closed Scanner |
| `IOException` in the underlying read source | Scanner may treat as end of data; stores error accessible via `ioException()` | Check `scanner.ioException()` |
| Source encoding mismatches reading charset | Decoded data is wrong without necessarily throwing | Specify input charset; validate data at the boundary |
| Ignoring locale for numeric data | `nextDouble()`/`nextInt()` may fail to recognize numbers properly | Call `useLocale` matching the source format |
| Closing Scanner on `System.in` while elsewhere still uses it | Closes standard input altogether | Define clear stream ownership |

**Do not confuse three error layers:** (1) opening/reading bytes, (2) charset decoding, and (3) token/format parsing. They have distinct causes and handling mechanisms.

## 13. Complete Java 17+ Program with Verifiable Output

Create file `ScannerCharsetDemo.java`. To keep the demonstration output consistent even across terminals with different output encodings, the program verifies Unicode content via **boolean comparisons**, rather than requiring the console to print accented Vietnamese characters. Strings use valid Java `\u` escapes so the demo source does not depend on the source file's encoding.

```java
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Scanner;

public class ScannerCharsetDemo {

    static Scanner utf8Scanner(String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        return new Scanner(
                new ByteArrayInputStream(bytes),
                StandardCharsets.UTF_8);
    }

    public static void main(String[] args) {
        // "Tiếng Việt: cà phê" represented with Unicode escapes
        String expected = "Ti\u1EBFng Vi\u1EC7t: c\u00E0 ph\u00EA";
        byte[] bytes = (expected + "\n").getBytes(StandardCharsets.UTF_8);

        try (var scanner = new Scanner(
                new ByteArrayInputStream(bytes),
                StandardCharsets.UTF_8)) {

            System.out.println("utf8RoundTrip="
                    + scanner.nextLine().equals(expected));
            System.out.println("ioExceptionIsNull="
                    + (scanner.ioException() == null));
        }

        // Same UTF-8 bytes intentionally decoded with ISO-8859-1
        try (var scanner = new Scanner(
                new ByteArrayInputStream(bytes),
                StandardCharsets.ISO_8859_1)) {

            System.out.println("wrongCharsetMatches="
                    + scanner.nextLine().equals(expected));
        }

        // Reading tokens and numbers under a specific locale
        try (var scanner = utf8Scanner("coffee 3 12.50")) {
            scanner.useLocale(Locale.ROOT);

            String item = scanner.next();
            int count = scanner.nextInt();
            double price = scanner.nextDouble();

            System.out.printf(Locale.ROOT,
                    "item=%s,count=%d,price=%.2f%n",
                    item, count, price);
        }

        // ISO-8859-1 data must be read properly with ISO-8859-1
        byte[] latin1 = "Caf\u00E9".getBytes(
                StandardCharsets.ISO_8859_1);

        try (var scanner = new Scanner(
                new ByteArrayInputStream(latin1),
                StandardCharsets.ISO_8859_1)) {

            System.out.println("latin1RoundTrip="
                    + scanner.nextLine().equals("Caf\u00E9"));
        }

        // Custom delimiter for simple values
        try (var scanner = utf8Scanner("A, B, C")) {
            scanner.useDelimiter("\\s*,\\s*");

            while (scanner.hasNext()) {
                System.out.println("token=" + scanner.next());
            }
        }

        // Mixing nextInt() and nextLine(): must consume end of line
        try (var scanner = utf8Scanner("42\nFull Name\n")) {
            int id = scanner.nextInt();
            scanner.nextLine();

            String name = scanner.nextLine();
            System.out.println("id=" + id + ";name=" + name);
        }
    }
}
```

Compile and run:

```bash
javac ScannerCharsetDemo.java
java ScannerCharsetDemo
```

Output:

```text
utf8RoundTrip=true
ioExceptionIsNull=true
wrongCharsetMatches=false
item=coffee,count=3,price=12.50
latin1RoundTrip=true
token=A
token=B
token=C
id=42;name=Full Name
```

**Checking each result:**

1. `utf8RoundTrip=true`: bytes were encoded in UTF-8 and Scanner decoded UTF-8, so the Unicode string matches.
2. `ioExceptionIsNull=true`: in the normal `ByteArrayInputStream` read example, no I/O error is reported via Scanner.
3. `wrongCharsetMatches=false`: intentionally decoding UTF-8 bytes as ISO-8859-1 produces different content, illustrating the harm of a charset mismatch.
4. `item=coffee,count=3,price=12.50`: default delimiter and `Locale.ROOT` parse the tokens and numbers successfully.
5. `latin1RoundTrip=true`: the same ISO-8859-1 charset on both encode and decode sides restores the accented character accurately.
6. Three lines `token=A`, `token=B`, `token=C`: comma delimiter works properly for simple data.
7. `id=42;name=Full Name`: consumes the end of line after `nextInt()` so the next name line is read cleanly.

The program needs no input files, network environment, or external libraries. `ByteArrayInputStream` isolates **charset and parsing** deterministically.

## 14. How to Write Unit Tests for Charset and Scanner

When testing code that receives an external `InputStream`, build bytes using an **explicit charset** right inside the test:

```java
static String readFirstLine(
        byte[] bytes, java.nio.charset.Charset charset) {

    try (var scanner = new Scanner(
            new ByteArrayInputStream(bytes), charset)) {
        return scanner.nextLine();
    }
}
```

This is an illustrative method placed in a class and requires importing `java.util.Scanner` and `java.io.ByteArrayInputStream`.

Positive test:

```java
String expected = "Ti\u1EBFng Vi\u1EC7t";
byte[] utf8 = expected.getBytes(StandardCharsets.UTF_8);

if (!expected.equals(readFirstLine(utf8, StandardCharsets.UTF_8))) {
    throw new AssertionError("UTF-8 round trip failed");
}
```

Negative test for wrong charset:

```java
if (expected.equals(
        readFirstLine(utf8, StandardCharsets.ISO_8859_1))) {
    throw new AssertionError("Wrong charset unexpectedly matched");
}
```

These checks demonstrate differing results for **this specific sample string**, which does not mean every ASCII string will differ between UTF-8 and ISO-8859-1: **pure ASCII** can be identical in both encodings. To catch misconfiguration, use inputs containing charset-distinguishing characters such as the accented Vietnamese string in the example.

Also test:

- Empty stream: `hasNextLine()` may return `false`; calling `nextLine()` directly will find no line.
- Multiple lines and blank lines; verify `nextLine()` preserves line content properly.
- Valid and invalid numeric tokens; verify `hasNextInt()` or `InputMismatchException`.
- Input with custom delimiters; verify exact token counts without treating a simple format as full CSV.
- Streams encountering I/O errors; if the app needs to distinguish EOF from read errors, verify `ioException()` logic.
- Stream ownership: code must close resources it owns, without closing shared sources when the contract forbids it.

## 15. Performance and Thread-Safety Notes

`Scanner` provides a convenient parser based on regular expressions, locale, and tokens. That overhead is usually fine for CLI tools, simply structured input, small files, and tests. However, if you only need to read millions of lines of text without Scanner-style token parsing, `BufferedReader`/`Files.newBufferedReader` or line-reading APIs may be easier to optimize depending on workload.

**Scanner is not safe for multiple threads to operate on concurrently without external synchronization.** Do not let two threads call `next()`/`nextLine()` on the same Scanner expecting each thread to cleanly receive an orderly slice of data.

With network sources, `hasNext()` or `hasNextLine()` can block waiting for data and must not be treated as non-blocking checks. Design timeouts and resource bounds at the appropriate stream/network layer; `Scanner(InputStream, Charset)` does not provide I/O timeouts by itself.

## 16. Common Pitfalls

| Misconception or Practice | Risk | How to Fix |
| --- | --- | --- |
| `new Scanner(in)` when file format requires UTF-8 | Depends on default/environment charset | Specify `StandardCharsets.UTF_8` if data is truly UTF-8 |
| `new Scanner(in, "utf8-typo")` | Misspelled or unsupported charset name | Use `StandardCharsets.UTF_8` or `Charset.forName` with validation |
| Encoded as UTF-8 but read as ISO-8859-1 | Decoded Unicode string differs from original data | Ensure both ends match the source standard |
| Using `next()` to read a multi-word name | Loses text after whitespace | Use `nextLine()` when the entire line is needed |
| Calling `nextLine()` right after `nextInt()` and thinking an empty result is an encoding bug | Trailing end-of-line remains after the numeric token | Design token/line boundaries, consuming end-of-line appropriately |
| Calling `nextDouble()` without setting locale for the format | Numeric parsing inconsistent across environments | `useLocale(Locale.ROOT)` or contract locale |
| Calling `nextInt()` when token is non-numeric | `InputMismatchException` | Check `hasNextInt()` or handle exception |
| Thinking `Scanner.close()` only closes the wrapper | May also close the InputStream | Manage ownership and try-with-resources properly |
| Closing Scanner on `System.in` and then trying to read again | Standard input has been closed | Do not close a shared source while still needed |
| Thinking `hasNextLine()` never blocks | Network/interactive InputStream may wait for data | Enforce timeout policies at the source layer |
| Thinking `Scanner` always throws source `IOException` immediately | Scanner may treat it as EOF | Check `ioException()` when read errors must be reported |
| Using comma delimiter for CSV with quotes and escapes | Splits fields incorrectly | Use a proper CSV parser |
| Using Scanner from multiple threads | Not thread-safe | Assign one consumer or synchronize properly |
| Seeing garbled Unicode and only changing locale | Locale does not fix byte decoding errors | Check source bytes' charset, not locale |
| Assuming all invalid bytes automatically throw exceptions | Decoder may replace invalid data | Use `CharsetDecoder` with error-reporting policy if strict validation is needed |

## 17. Self-Check Exercises

### Question 1: Which constructor expresses encoding explicitly?

```java
Scanner a = new Scanner(input);
Scanner b = new Scanner(input, StandardCharsets.UTF_8);
```

**Answer:** `b` specifies UTF-8 explicitly via a `Charset` object, using the overload introduced in Java 10. `a` does not state the source's encoding. In practice, never use **two Scanners racing to read from the same InputStream** at once; the snippet only illustrates signatures.

### Question 2: Why does an ASCII string fail to catch a wrong charset?

```java
byte[] bytes = "ABC".getBytes(StandardCharsets.UTF_8);
```

If ISO-8859-1 is used to read it, will it necessarily differ from `"ABC"`?

**Answer:** No. The bytes representing `"ABC"` are identical across the mentioned charsets, so a test using only ASCII might **miss** choosing the wrong charset. Include non-ASCII characters in tests, such as accented Vietnamese text.

### Question 3: `nextInt` followed by `nextLine`

Source:

```text
5
Nguyen Van A
```

After `int n = scanner.nextInt();`, what does one call to `scanner.nextLine()` return?

**Answer:** It reads the remainder of **the line containing `5`**, which in this example is an empty string. You must read another line for the name if the format places the number and name on two separate lines.

### Question 4: Who closes the stream?

```java
try (var scanner = new Scanner(
        Files.newInputStream(path), StandardCharsets.UTF_8)) {
    // ...
}
```

**Answer:** `Scanner` is closed automatically when exiting the try block. It also closes its InputStream source because the source implements `Closeable`. With borrowed streams like `System.in`, evaluate ownership rather than blindly applying this pattern.

### Question 5: Distinguishing read errors from end of file

A Scanner is reading an InputStream, and `hasNextLine()` returns false. Can we conclude the file ended normally?

**Answer:** Not necessarily. Javadoc notes that when the underlying source throws `IOException`, Scanner can treat it as end of input; check `scanner.ioException()` if the app needs to know whether a read error occurred.

### Question 6: Two configuration layers

The input data is UTF-8 and floating-point numbers use a comma, e.g., `"3,14"`. Will switching the charset to ISO-8859-1 fix `nextDouble()` failing to parse the number?

**Answer:** No. Charset decodes bytes; **locale or number-parsing rules** govern the decimal separator. Keep UTF-8 for UTF-8 input while choosing a locale matching the number format or parsing with a custom format rule.

## 18. Checklist for Applying at I/O Boundaries

1. Confirm **who produces the data** and the charset of input bytes.
2. Use `new Scanner(inputStream, charset)` from Java 10 to state the decoding contract clearly.
3. Prefer `StandardCharsets.UTF_8` when the format is genuinely UTF-8; do not pick it out of habit if the source uses another charset.
4. Decide whether data should be read by **line** or by **token**; do not confuse `nextLine()` with `next()`.
5. If reading numbers, specify **locale** and **radix** matching the source format.
6. If using a custom delimiter, remember it is a **regex** and does not handle complex quoting rules on its own.
7. Check data availability with `hasNext...()` if the source can end early; handle `InputMismatchException` on bad data.
8. Establish a stream ownership policy: close Scanner when you own the source; do not close `System.in` while other modules still use it.
9. Check `ioException()` when distinguishing normal EOF from `IOException` errors is required.
10. Test using bytes containing **non-ASCII Unicode**, required locales, and invalid inputs, not just an easy-to-pass ASCII string.
11. When strict detection of corrupt bytes is needed, use a decoder with an explicit error policy.
12. Do not share a Scanner across threads without synchronization, and remember read operations can block.

## Conclusion

`Scanner(InputStream, Charset)`, available since **Java 10**, helps state the **encoding contract** explicitly when turning a byte stream into scannable text. Using `Charset`/`StandardCharsets` keeps code readable and avoids default-charset dependence once the source format is known.

To read accurately and safely, you must also distinguish **charset** from **locale/delimiters**, choose appropriately between `nextLine` and `next`, manage InputStream ownership, check `ioException` when needed, and test real Unicode using explicitly encoded bytes. All of these remain current practices in modern Java, relying on neither obsolete nor legacy features.

## Official Documentation

- [Java SE 26 — `Scanner`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Scanner.html): constructor `Scanner(InputStream, Charset)` marked `Since: 10`, token/line semantics, locale, delimiter, closing sources, and `ioException`.
- [Java SE 26 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/StandardCharsets.html): standard encoding constants such as `UTF_8` and `ISO_8859_1`.
- [Java SE 26 — `Charset`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/Charset.html): byte–character mapping model and charset lookup.
- [Java SE 26 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): controlling policy for invalid byte sequences.
- [Java SE 26 — `InputStreamReader`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html): decoding an InputStream into a Reader when operating at the character layer.
- [Java SE 26 — `Files.newInputStream`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#newInputStream(java.nio.file.Path,java.nio.file.OpenOption...)): opening byte data from a Path.
- [Oracle Java SE 26 — Internationalization Guide](https://docs.oracle.com/en/java/javase/26/intl/internationalization-guide.pdf): default charset and encoding differences for stdin/stdout/stderr.
