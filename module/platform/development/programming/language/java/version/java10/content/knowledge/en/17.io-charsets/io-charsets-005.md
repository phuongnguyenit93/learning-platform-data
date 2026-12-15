# `Scanner` with `ReadableByteChannel` and `Charset` (Java 10+)

## 1. Objective and Use Cases

When reading text data from a **byte channel** (`ReadableByteChannel`), a Java program must convert bytes into characters according to a **character encoding** (`Charset`) before splitting and interpreting the content. Since **Java 10**, `java.util.Scanner` provides a constructor accepting a `ReadableByteChannel` and a **`Charset` object** directly:

~~~java
Scanner scanner = new Scanner(channel, StandardCharsets.UTF_8);
~~~

Where:
- `channel` is an object implementing `java.nio.channels.ReadableByteChannel`, capable of reading bytes from a file, an adapted I/O stream, or another suitable byte source.
- `StandardCharsets.UTF_8` is a standard `Charset` defining **how bytes are decoded into characters**.
- `Scanner` performs **token splitting, line reading, and data type parsing** such as `next()`, `nextLine()`, `nextInt()`, and `hasNextInt()`.

**Core focus:** `Charset` decides how **bytes** are interpreted; `Scanner` decides how the **decoded text** is split and parsed. These are **two separate processing layers**.

This lesson helps you:
1. Use the `Scanner(ReadableByteChannel, Charset)` constructor properly and distinguish it from older overloads.
2. Read accented Vietnamese text using UTF-8 without depending on the default charset.
3. Understand how `next()`, `nextLine()`, delimiters, and locale operate after decoding.
4. Manage the lifecycle of the channel and scanner via `try-with-resources` in line with resource ownership.
5. Handle malformed tokens, insufficient data, and I/O errors through `Scanner.ioException()`.
6. Choose `Scanner` when parsing text data, avoiding mistaking it for a binary reader or a full CSV parser.

The standalone example in this lesson runs on **JDK 17+** without preview features. The `Scanner`, `Charset`, and `ReadableByteChannel` rules covered here still apply in modern Java.

## 2. API and Version Milestone

The constructor highlighted in Java 10 has the signature:

~~~java
public Scanner(ReadableByteChannel source, Charset charset)
~~~

This overload is marked **Since: 10** in the Java API documentation. Related overloads:

| Constructor | Description | Notes |
| --- | --- | --- |
| `new Scanner(channel)` | Reads bytes from a channel using the default charset | Avoid depending on the environment when the data format is known |
| `new Scanner(channel, "UTF-8")` | Reads using a charset specified by **string name** | Existed before Java 10; an invalid charset name can cause `IllegalArgumentException` |
| `new Scanner(channel, StandardCharsets.UTF_8)` | Reads using a **`Charset` object** | Overload added in **Java 10** |
| `new Scanner(inputStream, StandardCharsets.UTF_8)` | Reads from an `InputStream` and a specific charset | The `Charset` overload also appeared in Java 10 |
| `new Scanner(path, StandardCharsets.UTF_8)` | Reads a file at `Path` with a specific charset | Convenient when you already have a path and do not need direct channel management |
| `new Scanner(reader)` | Reads characters already supplied by a `Reader` | No charset chosen at this constructor, as the source is already at the character layer |
| `new Scanner(text)` | Scans **the contents of the string** `text` itself | Does not treat `text` as a file name |

Common imports:

~~~java
import java.nio.channels.ReadableByteChannel;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;
~~~

In application code, `StandardCharsets.UTF_8` is clearer than manually typing `"UTF-8"`, as it is a `Charset` constant provided by Java. Use `Charset.forName(name)` when the encoding is dynamically configured, while handling invalid configurations per the application contract.

**Do not confuse `Scanner(String)`:**

~~~java
Scanner scanner = new Scanner("data.txt");
~~~

This statement only scans **the character string `"data.txt"`**, not the contents of a file on disk. If you have a `Path path`, use the constructor taking `Path` or open a channel via `Files.newByteChannel(path)`.

## 3. Processing Flow: bytes → characters → tokens

Picture the pipeline:

~~~text
ReadableByteChannel
   │ reads bytes
   ▼
Charset / character decoder (e.g., UTF-8)
   │ produces character sequence
   ▼
Scanner
   │ recognizes delimiters, lines, numbers, regex patterns
   ▼
String / int / double / application values
~~~

**`Charset`** does not decide whether a comma is a delimiter or whether `3,5` means three point five. The charset step only decodes bytes—for example, from a UTF-8 file into `"Tiếng Việt"`.

**`Scanner`** processes text after decoding:
- By default, tokens are separated by **whitespace** per Java rules.
- `useDelimiter(regex)` replaces the token-splitting rule with a regular expression.
- `useLocale(locale)` affects how **numbers and localized data** are recognized.
- `useRadix(radix)` changes the default radix for integer-reading methods.
- `nextLine()` reads the remainder of the line and does not use the token delimiter like `next()`.

The same byte sequence decoded with a **different charset** can yield a different character string. Choosing the wrong charset can produce corrupted Vietnamese text (*mojibake*), failed regex matches, or failed parsing.

## 4. Creating a `ReadableByteChannel` from UTF-8 Text Data

An easy way to test without needing a file on disk is starting from a string and creating a channel from an `InputStream`:

~~~java
String content = "Hà Nội\nĐà Nẵng\n";
byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

ReadableByteChannel channel = Channels.newChannel(
        new ByteArrayInputStream(bytes));

try (Scanner scanner = new Scanner(channel, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
}
~~~

This is an illustrative snippet placed in a method, requiring additional imports for `java.io.ByteArrayInputStream`, `java.nio.channels.Channels`, `ReadableByteChannel`, `StandardCharsets`, and `Scanner`.

Output:

~~~text
Hà Nội
Đà Nẵng
~~~

Explanation:
1. `getBytes(UTF_8)` **encodes** characters into UTF-8 bytes.
2. `ByteArrayInputStream` provides bytes in memory.
3. `Channels.newChannel(inputStream)` creates a `ReadableByteChannel`.
4. `new Scanner(channel, UTF_8)` **decodes properly using UTF-8**.
5. `hasNextLine()` checks if another line remains; `nextLine()` returns the line's text excluding line terminators.
6. `try-with-resources` closes the scanner; the scanner closes its closeable source per its contract (see Section 8).

**Point to distinguish:** bytes that the program encoded as UTF-8 **must be decoded as UTF-8** to restore the exact content. Passing `StandardCharsets.ISO_8859_1` instead of `UTF_8` is not "picking a display style"—it **reads the bytes as different characters**.

## 5. Splitting Tokens and Reading Numbers with Deliberate Delimiters

Suppose simple data looks like:

~~~text
name,score
An,21
Bình,35
~~~

This is a **simple comma-separated format** with no empty fields, no commas inside values, and no quote pairs. We can read it using `Scanner` with a delimiter:

~~~java
scanner.useDelimiter("[,\\r\\n]+");
scanner.useLocale(Locale.ROOT);

String column1 = scanner.next(); // name
String column2 = scanner.next(); // score

while (scanner.hasNext()) {
    String name = scanner.next();
    int score = scanner.nextInt();

    System.out.println(name + ":" + score);
}
~~~

This illustrates code inside a method with an existing `Scanner scanner`, requiring `java.util.Locale` imported.

**Regex explanation:** `"[,\\r\\n]+"` in Java is a regular expression matching one or more consecutive commas or `CR`/`LF` newline characters as separators.

**Why call `useLocale(Locale.ROOT)`?** To establish a consistent number-parsing environment for the example rather than relying on the machine's default locale. `Charset` does not replace `Locale`; they are independent concepts.

**Do not treat this regex as a full CSV parser.** It does not handle:
- Fields containing commas inside quotes, such as `"Nguyễn, An"`.
- Empty fields between two commas; the `+` quantifier merges consecutive delimiters and drops empty columns.
- Escapes, newlines inside quoted fields, or RFC 4180 CSV structure.

For real CSV, use a dedicated CSV parser or one built to specification. `Scanner` is convenient when token data is simple and the format is controlled.

## 6. `next()`, `nextLine()`, and the "Skipped Line" Bug

Two commonly used groups of operations:

| Operation | Based On | Result |
| --- | --- | --- |
| `hasNext()` | Current token delimiter | Whether a next token exists |
| `next()` | Current token delimiter | Next token as a `String` |
| `hasNextInt()` | Delimiter + locale + radix | Whether the next token parses as an `int` |
| `nextInt()` | Delimiter + locale + radix | Reads token as `int`, may throw `InputMismatchException` |
| `hasNextLine()` | Line boundaries | Whether another line exists |
| `nextLine()` | Line boundaries | Reads the remainder of the current line, stripping the line terminator |

Code that easily surprises:

~~~java
try (Scanner scanner = new Scanner("42\nHello")) {
    int number = scanner.nextInt();
    String restOfLine = scanner.nextLine();

    System.out.println(number);            // 42
    System.out.println(restOfLine.isEmpty()); // true
    System.out.println(scanner.nextLine()); // Hello
}
~~~

`nextInt()` reads the number but **does not consume the trailing line terminator** the way `nextLine()` does, so the immediately following `nextLine()` reads the remainder of the number's line (empty in this example).

**Safe way when data is strictly line-oriented:**

~~~java
try (Scanner scanner = new Scanner("42\nHello")) {
    int number = Integer.parseInt(scanner.nextLine());
    String text = scanner.nextLine();
    System.out.println(number + ":" + text); // 42:Hello
}
~~~

This example uses `Scanner(String)` on text already in `String` form, needing no `Charset`. When reading from a channel, the same `nextInt`/`nextLine` rules apply **after bytes are decoded**.

**Advice:** If line-by-line processing is required, generally use `hasNextLine()`/`nextLine()` and parse each line individually; avoid mixing token and line reads without actively managing boundaries.

## 7. Complete Java 17+ Program

Create file **ScannerChannelCharsetDemo.java**:

~~~java
import java.io.ByteArrayInputStream;
import java.nio.channels.Channels;
import java.nio.channels.ReadableByteChannel;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Scanner;

public class ScannerChannelCharsetDemo {

    static ReadableByteChannel fromUtf8(String text) {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        return Channels.newChannel(new ByteArrayInputStream(bytes));
    }

    static void readRows() {
        ReadableByteChannel channel = fromUtf8(
                "name,score\nAn,21\nBình,35\n");

        try (Scanner scanner = new Scanner(channel, StandardCharsets.UTF_8)) {
            scanner.useDelimiter("[,\\r\\n]+");
            scanner.useLocale(Locale.ROOT);

            String firstHeader = scanner.next();
            String secondHeader = scanner.next();
            System.out.println("header = "
                    + firstHeader + ":" + secondHeader);

            int sum = 0;
            while (scanner.hasNext()) {
                String name = scanner.next();

                if (!scanner.hasNextInt()) {
                    throw new IllegalArgumentException(
                            "Invalid score for " + name);
                }

                int score = scanner.nextInt();
                sum += score;
                System.out.println("row = " + name + ":" + score);
            }
            System.out.println("sum = " + sum);
            System.out.println("io error = "
                    + (scanner.ioException() != null));
        }

        // Scanner.close() closes the adapted underlying input channel.
        System.out.println("channel open after close = " + channel.isOpen());
    }

    static void readLines() {
        try (Scanner scanner = new Scanner(
                fromUtf8("Hà Nội\nĐà Nẵng\n"),
                StandardCharsets.UTF_8)) {

            System.out.println("line 1 = " + scanner.nextLine());
            System.out.println("line 2 = " + scanner.nextLine());
            System.out.println("has another line = "
                    + scanner.hasNextLine());
        }
    }

    static void compareCharset() {
        // Original bytes are UTF-8, but mistakenly read as ISO-8859-1.
        try (Scanner scanner = new Scanner(
                fromUtf8("Cà phê"),
                StandardCharsets.ISO_8859_1)) {

            String decoded = scanner.nextLine();
            System.out.println("wrong charset matches = "
                    + decoded.equals("Cà phê"));
        }
    }

    static void parseLocalizedNumber() {
        try (Scanner scanner = new Scanner(
                fromUtf8("3,5;7,25"),
                StandardCharsets.UTF_8)) {

            scanner.useDelimiter(";");
            scanner.useLocale(Locale.GERMANY);

            double first = scanner.nextDouble();
            double second = scanner.nextDouble();
            System.out.println("localized numbers = "
                    + first + ":" + second);
        }
    }

    static void invalidNumber() {
        try (Scanner scanner = new Scanner(
                fromUtf8("12 abc"),
                StandardCharsets.UTF_8)) {

            scanner.useLocale(Locale.ROOT);
            System.out.println("first int = " + scanner.nextInt());
            System.out.println("has next int = " + scanner.hasNextInt());
            System.out.println("remaining token = " + scanner.next());
        }
    }

    public static void main(String[] args) {
        readRows();
        readLines();
        compareCharset();
        parseLocalizedNumber();
        invalidNumber();
    }
}
~~~

Compile and run with JDK 17 or later in the directory containing the file:

~~~bash
javac ScannerChannelCharsetDemo.java
java ScannerChannelCharsetDemo
~~~

**Standard output:**

~~~text
header = name:score
row = An:21
row = Bình:35
sum = 56
io error = false
channel open after close = false
line 1 = Hà Nội
line 2 = Đà Nẵng
has another line = false
wrong charset matches = false
localized numbers = 3.5:7.25
first int = 12
has next int = false
remaining token = abc
~~~

### Why Does the Program Produce These Results?

1. **`fromUtf8`:** encodes the string using `StandardCharsets.UTF_8`, creates a `ByteArrayInputStream`, and wraps it as a `ReadableByteChannel`. From here Scanner genuinely reads **bytes**, rather than scanning a `String` directly.
2. **`readRows`:** scanner decodes UTF-8 bytes and splits tokens by comma and newlines. Headers are `name`, `score`; the two records give scores `21` and `35`, summing to `56`.
3. **`ioException()`:** no I/O error occurs in the in-memory example, so it returns `null` and prints `io error = false`.
4. **`channel.isOpen()`:** when `Scanner` is closed by `try-with-resources`, the underlying channel is closed through the readable Scanner created to decode bytes; the result is `false`.
5. **`readLines`:** `nextLine()` returns two complete Vietnamese lines; after the last line, `hasNextLine()` returns `false`.
6. **`compareCharset`:** bytes were encoded in UTF-8 yet decoded as ISO-8859-1, so the text no longer equals the original string; the program prints `false` instead of relying on how corrupted characters display on the console.
7. **`parseLocalizedNumber`:** the charset is still UTF-8; **locale `Locale.GERMANY`** is what dictates that the comma in `3,5` and `7,25` is the decimal separator. The `double` values are concatenated via Java `Double.toString`, displaying `3.5:7.25`.
8. **`invalidNumber`:** after `12`, the token `abc` is not an integer; `hasNextInt()` returns `false` **without consuming the token**, so `next()` still reads `abc`.

**No random ordering, dates/times, or default locale settings** are used in the key checks; stdout is built from explicit byte sources and locales, making it verifiable.

## 8. Channel Ownership and Closing Scanner

`Scanner` implements `Closeable`. Per the Java API contract, when `Scanner.close()` is called, Scanner closes its underlying read source **if that readable source implements `Closeable`**.

With the constructor taking `ReadableByteChannel` and `Charset`, Scanner creates a byte-reading/decoding layer from the channel. When the scanner managing that source is closed, the underlying channel is also closed.

Thus, the common case:

~~~java
ReadableByteChannel channel = Channels.newChannel(inputStream);

try (Scanner scanner = new Scanner(channel, StandardCharsets.UTF_8)) {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
}
// Scanner closed the channel it managed.
~~~

This snippet needs an `inputStream` of type `InputStream` and appropriate imports. Determine **who owns `inputStream`**: `Channels.newChannel(inputStream)` is a wrapper that can propagate `close` down to the underlying stream. If `inputStream` is a resource the caller needs to keep open, avoid accidentally closing it by closing the scanner.

### Pattern When a Method Opens the Channel Itself: Scanner Is the Resource Owner

~~~java
static void readFile(Path path) throws IOException {
    try (Scanner scanner = new Scanner(
            Files.newByteChannel(path),
            StandardCharsets.UTF_8)) {

        while (scanner.hasNextLine()) {
            System.out.println(scanner.nextLine());
        }

        IOException scanError = scanner.ioException();
        if (scanError != null) {
            throw scanError;
        }
    }
}
~~~

This snippet **illustratively belongs inside a class**; import `java.nio.file.Path`, `Files`, `java.io.IOException`, `Scanner`, and `StandardCharsets`. `Files.newByteChannel(path)` opens for reading by default; the method opens the source itself, so `try-with-resources` makes ownership clear.

**Why not put the channel in a separate `try` resource in the example above?** The channel is created and immediately passed to the scanner, and the scanner manages closing the read source. This avoids two owners attempting to close the same channel. If **Scanner construction fails** after the channel is already open, consider cleanup per design, though with normal code and fixed non-null arguments this is a clean pattern.

### When a Caller Passes a Channel into a Helper

Example API:

~~~java
static void parseBorrowedChannel(ReadableByteChannel channel) {
    try (Scanner scanner = new Scanner(
            channel, StandardCharsets.UTF_8)) {

        // parse data
    }
}
~~~

This snippet is **inappropriate if the helper only borrows the channel and the caller wants to keep using it**, because `scanner.close()` will close the underlying source. This differs from many character helpers that borrow a `Reader` without closing it.

When a channel must be shared:
- Preferably establish **one clear owner** and document in the API which method closes the channel.
- If the helper must leave the caller's channel open, avoid creating and closing a Scanner wrapping that channel directly. Choose a design that does not close borrowed sources, such as a wrapper with a well-defined *non-closing* contract, or let the caller own the scanner's lifecycle after processing.
- Do not treat "skipping `scanner.close()` so the channel stays open" as a default solution, since that leaves resource lifecycles ambiguous.

### Avoid Closing Application Standard Streams

Be especially careful when wrapping `System.in` into a channel:

~~~java
var channel = Channels.newChannel(System.in);
// try (Scanner scanner = new Scanner(channel, StandardCharsets.UTF_8)) {
//     ...
// }
// When scanner closes, System.in may be closed via the channel wrapper.
~~~

Closing `System.in` can prevent other parts of the application from reading further input. For standard streams or framework-managed sources, **the ownership contract matters more than the convenience of `try-with-resources`**.

## 9. I/O Errors and `Scanner.ioException()`

`ReadableByteChannel.read(ByteBuffer)` can throw `IOException` when I/O fails. However, `Scanner` **does not necessarily throw `IOException` directly to callers during scan operations**.

According to the `Scanner` documentation, if the underlying `Readable` source throws `IOException`, Scanner **treats it as having reached the end of input**, and retains the most recent read exception for callers to inspect via:

~~~java
IOException error = scanner.ioException();
~~~

If no IOException was recorded, `ioException()` returns `null`.

This matters because a loop can terminate as if all data had been read:

~~~java
try (Scanner scanner = new Scanner(
        Files.newByteChannel(path), StandardCharsets.UTF_8)) {

    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    IOException error = scanner.ioException();
    if (error != null) {
        throw error; // Do not treat partial results as success.
    }
}
~~~

This is an illustrative snippet: `path` is a `Path`, `process(String)` is an application processing function; the enclosing method must declare `throws IOException` or catch the exception.

**Note on error reporting during close:** `try-with-resources` can also throw an exception during the resource-closing phase if the underlying resource fails. Do not assume a single `hasNextLine() == false` proves the entire file was read successfully.

### Parse Errors Are Not I/O Errors

Different exceptions require different handling:

| Scenario | Typical Behavior | How to Handle |
| --- | --- | --- |
| Token `"abc"` when calling `nextInt()` | `InputMismatchException` | Check with `hasNextInt()`, report bad data, or switch to line-by-line parsing |
| Calling `next()` when no tokens remain | `NoSuchElementException` | Use `hasNext()` or validate token count |
| Calling scan methods after `scanner.close()` | `IllegalStateException` | Manage lifecycle clearly; do not reuse a closed scanner |
| Channel read encounters an I/O error | Scanner may treat as EOF, saving error for `ioException()` | Check `ioException()` after scanning |
| Passing `null` for source or charset | `NullPointerException` | Ensure arguments are non-null |
| Wrong charset used, yet bytes still decode | May yield wrong character string with no exception | Tie charset to the data contract; validate data validity |

**Distinguish:** `InputMismatchException` indicates the token does not fit the requested type; `IOException` indicates the source/sink I/O operation failed. These two errors must be resolved at different layers.

## 10. Charset and Locale Are Two Independent Decisions

**Charset:** turns bytes into characters.

~~~java
new Scanner(channel, StandardCharsets.UTF_8);
~~~

**Locale:** affects how Scanner interprets values such as numbers.

~~~java
scanner.useLocale(Locale.GERMANY);
double price = scanner.nextDouble();
~~~

For instance, the string `"3,5"` under `Locale.GERMANY` can be read as `3.5` of type `double`, even when that string's bytes were decoded with UTF-8. With a different locale, number parsing may behave differently.

Therefore:
- **File data using UTF-8** does not mean decimal numbers always use a dot.
- **Locale `Locale.GERMANY`** does not mean the file must be encoded in a Germany-specific charset.
- To make programs reproducible across machines, state **both charset and locale** explicitly when the data format demands it.

For monetary amounts or data needing decimal precision, consider `BigDecimal` and explicit formatting rules rather than using `double` for financial arithmetic. That is a data-modeling decision, independent of the `Scanner` constructor.

## 11. When Reading Real Files: `Files.newByteChannel` or `Scanner(Path, Charset)`?

### When a Byte Channel Is Needed

~~~java
Path path = Path.of("data.txt");

try (Scanner scanner = new Scanner(
        Files.newByteChannel(path),
        StandardCharsets.UTF_8)) {

    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
}
~~~

This snippet needs `Path`, `Files`, `Scanner`, and `StandardCharsets` imports, and `IOException` handling when opening the file.

**Advantage:** the input is a `ReadableByteChannel`; the code can integrate with an I/O layer providing a channel and pass an explicit `Charset` constructor.

### When You Only Have a File Path and Need to Scan Text

~~~java
Path path = Path.of("data.txt");

try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        System.out.println(scanner.nextLine());
    }
}
~~~

Also an illustrative snippet for JDK 17+. If the app only needs to read a text file from a `Path`, the **`Scanner(Path, Charset)`** constructor can be simpler, avoiding manual channel opening.

### When You Only Need to Read Lines Without Splitting Tokens or Parsing Numbers

~~~java
try (var reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {

    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
~~~

If you only need sequential line processing, `BufferedReader` is usually a simpler choice. You do not have to use `Scanner` for every text-reading task; Scanner is useful when you need **tokenization and locale/pattern-driven type conversion**.

### When Data Is Binary

`Scanner` is not suitable for directly reading non-text bytes (images, archives, binary protocols). Use `ByteBuffer`, `ReadableByteChannel.read()`, `DataInputStream`, or a format-appropriate parser library. Charset only has meaning when the bytes genuinely represent **encoded text**.

## 12. Notes on Default Charset and Improperly Encoded Data

### 12.1. Avoid Relying on Defaults When the Format Is Known

~~~java
new Scanner(channel); // Default charset of the JDK/runtime environment
~~~

Even though newer JDKs standardize many default cases to UTF-8, **a data contract with a specific charset should still state the charset explicitly**. This matters when:
- Systems read data across heterogeneous environments.
- Input comes from a vendor specifying a charset.
- Data contains Vietnamese or non-ASCII characters.
- Tests must produce results independent of host system settings.

Recommended approach:

~~~java
new Scanner(channel, StandardCharsets.UTF_8);
~~~

### 12.2. Choosing the Wrong Charset Is a Logic Bug, Not Just a Display Glitch

Suppose source bytes were encoded in UTF-8, yet Scanner was created with `ISO_8859_1`. Bytes can still be decoded under that charset, but the resulting characters are no longer right. Tokenization or matching can misbehave without throwing an exception.

Do not expect `Scanner.ioException()` to catch **every wrong-charset bug**. It records I/O errors from the read source, not an independent verification that decoded text makes business sense.

If the application requires strict detection of malformed byte encodings, design an explicit decode/validation step using `CharsetDecoder` and `CodingErrorAction.REPORT` or a pipeline suited to the actual format, and only then parse text. `Scanner`'s default behavior does not substitute for an encoding validation policy.

### 12.3. Data with BOM and Specialized Formats

Some UTF-8 files start with a BOM. If a program must support both BOM and non-BOM files, define a BOM-handling rule at the data-ingestion boundary instead of assuming every first token looks identical across input variants.

Likewise, `Scanner` does not natively understand JSON, XML, or CSV with quoted fields. Charset handles character decoding; a **format parser** is responsible for domain syntax.

## 13. Performance, Concurrency, and Production Environments

- **Scanner uses regex and type parsing:** convenient for moderate data volumes or interactive input, though not always the fastest choice for huge files. When throughput matters, benchmark on real data and consider `BufferedReader` or specialized parsers.
- **`ReadableByteChannel` can block:** `hasNext()`, `next()`, and `hasNextLine()` may wait for more bytes. Do not assume checking `hasNext` is always instantaneous.
- **Scanner is not safe for concurrent access from multiple threads** without external synchronization. A scanner bound to a channel should normally have one owner and one processing thread.
- **A channel can be closed from elsewhere:** if multiple components hold references to a channel, one component closing its scanner can cause errors in another. Avoid sharing a channel without a lifecycle contract.
- **Missing or corrupted data:** validate each token against a schema; do not treat successfully parsing a few lines as proof the entire input is valid.
- **Unbounded token sizes:** untrusted input can contain very long tokens/lines, causing scanning and processing to consume excessive memory or CPU. Consider bounding input sizes and using an appropriate streaming parser.
- **Do not turn everything into String automatically:** if data is binary or decoded under a separate contract, use the right layer's API to prevent corruption.

## 14. Mistakes and Fixes

| Mistake | Problem | Fix |
| --- | --- | --- |
| `new Scanner(channel)` when the file mandates UTF-8 | Depends on default charset | `new Scanner(channel, StandardCharsets.UTF_8)` |
| `new Scanner("file.txt")` to read a file | String is treated as **text content**, not a path | `new Scanner(path, UTF_8)` or `new Scanner(Files.newByteChannel(path), UTF_8)` |
| Using `Charset` to handle decimal commas | Charset only decodes characters | `scanner.useLocale(...)` for number parsing |
| Using `next()` to keep a whole line containing spaces | `next()` only returns a single token | Use `nextLine()` when the full line is desired |
| Calling `nextLine()` right after `nextInt()` without considering the remainder | Can yield an empty string | Manage line boundaries or parse line by line |
| Using delimiter `[,\\r\\n]+` as a full CSV parser | Drops empty columns, breaks on quoted fields | Use a compliant CSV parser |
| Calling `nextInt()` without validating input | May throw `InputMismatchException` | `hasNextInt()`, parse line by line, or handle exceptions |
| Assuming `hasNextLine()==false` always means clean EOF | Scanner can record a read error and stop as if input ended | Check `scanner.ioException()` |
| Closing Scanner on a channel the caller needs open | Scanner closes the read source it owns | Define ownership; avoid closing borrowed sources |
| Closing both scanner and channel separately for no reason | Creates owner confusion and duplicate closes | Pick one clear owner, typically scanner in `try-with-resources` |
| Reading UTF-8 as ISO-8859-1 and thinking data merely "displays differently" | Bytes were decoded into wrong content | Pick the charset matching the source contract |
| Using Scanner on binary files | Token parser is unsuitable for arbitrary bytes | Use ByteBuffer/channel or a binary parser |

## 15. Knowledge Self-Check

**Question 1.** Which constructor directly combines `ReadableByteChannel` and a **`Charset` object** since Java 10?

**Answer:** `new Scanner(channel, StandardCharsets.UTF_8)`, where `channel` has type `ReadableByteChannel`.

**Question 2.** How do `new Scanner(channel, "UTF-8")` and `new Scanner(channel, StandardCharsets.UTF_8)` differ?

**Answer:** The first passes a **charset name** as a `String`, existing before Java 10. The second passes a **`Charset` object** directly, an overload added in Java 10. Both can use UTF-8 when properly configured.

**Question 3.** If input bytes were encoded in UTF-8, why must Scanner also decode with UTF-8?

**Answer:** Charset defines the byte → character mapping. Using another charset can produce wrong text, especially with accented letters and non-ASCII characters.

**Question 4.** Does Charset determine whether `"3,5"` parses as a `double`?

**Answer:** Not directly. Charset produces the characters `3,5`; **`Locale`** and Scanner's number-parsing rules determine whether that token is interpreted as a floating-point number.

**Question 5.** Why does `scanner.nextInt(); scanner.nextLine();` sometimes return an empty line?

**Answer:** `nextInt` consumes the numeric token, but can leave the current line's newline character behind; `nextLine` reads the remainder before that newline.

**Question 6.** When Scanner is constructed from a channel and placed in `try-with-resources`, who closes the channel?

**Answer:** `Scanner.close()` closes its `Closeable` read source; for the channel/charset constructor, closing propagates to the underlying channel. Therefore, ensure Scanner is permitted to own the channel per contract.

**Question 7.** If `hasNextLine()` returns `false`, how do you check whether an I/O error occurred while reading?

**Answer:** Call `scanner.ioException()`. If non-null, that is the latest `IOException` saved by Scanner from the read source.

**Question 8.** Should you use the regex `[,\\r\\n]+` to parse a CSV containing `"Nguyễn, An"` in quotes?

**Answer:** No. Simple regexes do not understand quotes and CSV escaping rules. Use an appropriate CSV parser.

**Question 9.** Does `Scanner(String)` automatically open a file using the path name in the string?

**Answer:** No. It scans **the string's contents**. To read a file, use `Path` or a channel opened from the file.

**Question 10.** When should you use `BufferedReader` instead of `Scanner`?

**Answer:** When you primarily need to read line by line or want different performance/I/O control, without needing Scanner's tokenization and locale-based number parsing.

**Question 11.** Does `Scanner.ioException()==null` prove the data was decoded with the right charset or conforms to business formatting?

**Answer:** No. It only indicates Scanner did not capture an IOException from the readable source; decoding with the wrong charset can still yield wrong text without an I/O error.

**Question 12.** Why shouldn't you automatically close a Scanner created from a shared channel?

**Answer:** Closing the Scanner can close the underlying channel as well, affecting other code. Resources must have clear ownership; a borrowing helper must not unilaterally terminate the caller's channel lifecycle.

## 16. Final Takeaways

1. **`Scanner(ReadableByteChannel, Charset)` has existed since Java 10**, allowing explicit charset specification when scanning text from a byte channel.
2. **Charset decodes bytes; Scanner splits tokens, reads lines, and parses values.** `Locale` governs localized data interpretation such as numbers, not replacing Charset.
3. **Specify `StandardCharsets.UTF_8` explicitly** when the source has a UTF-8 contract, especially for Vietnamese.
4. **`Scanner.close()` closes the underlying Closeable source**; for a channel managed by Scanner, closing propagates to the channel. Confirm ownership before using `try-with-resources`.
5. **Finishing all tokens does not always mean I/O succeeded.** After scanning, check `scanner.ioException()` when you need to distinguish EOF from read errors.
6. **`nextLine()` differs from `next()`**, and `nextInt()` can leave trailing line terminators; design loops around real data structure.
7. **Delimiter regexes are not full parsers**, especially for CSV/JSON and untrusted data.
8. Scanner fits when **tokenization and text parsing** are needed; use `BufferedReader` or direct byte channels when requirements differ.

**Official Documentation Still Applicable:**
- [Java SE 17 — `Scanner`, constructors and `ioException()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Scanner.html).
- [Java SE 10 — `Scanner(ReadableByteChannel, Charset)`](https://docs.oracle.com/javase/10/docs/api/java/util/Scanner.html).
- [Java SE 17 — `ReadableByteChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/ReadableByteChannel.html).
- [Java SE 17 — `Channels.newChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/Channels.html).
- [Java SE 17 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/StandardCharsets.html).
