# Scanner: Specifying Charset Where Bytes Enter and Separating Encoding Errors from Token or Locale Errors

## 1. What Does Scanner Do and Where Does Charset Sit?

`java.util.Scanner` parses input data into tokens or lines. It can read from a file, `Path`, `InputStream`, `ReadableByteChannel`, `Readable`, or an existing `String`. Scanner supports operations like `next()`, `nextLine()`, `nextInt()`, `nextDouble()`, lookahead via `hasNext...()`, and changing the delimiter, locale, or radix.

When the input source is **bytes** (e.g., `InputStream`, file, or channel), the program must decode bytes into characters before Scanner can parse tokens. Therefore, you must choose the charset in the constructor taking bytes or on the `Reader` passed into Scanner.

````text
File / socket / InputStream
          |
          | byte
          v
   Charset decoder
   (e.g., UTF-8)
          |
          | char
          v
       Scanner
          |
          +--> delimiter / token
          +--> nextInt / nextDouble
          +--> locale / radix
          |
          v
  Application logic
````

**Charset, delimiter, and locale solve three different problems:**

- Charset determines how bytes are interpreted into characters.
- Delimiter determines how a character sequence is split into tokens.
- Locale determines regional conventions when parsing values such as decimals, grouping separators, or dates if handled by the application.

A token that fails to parse as a number is not necessarily a charset error. Conversely, if bytes are decoded incorrectly, the token may already be wrong before Scanner checks its data type.

## 2. Choosing Constructors with a Charset When the Source Is Bytes

### 2.1. Common Constructor Forms

| Source | Constructor | Charset |
| --- | --- | --- |
| `InputStream` | `new Scanner(input)` | JVM default charset |
| `InputStream` | `new Scanner(input, charset)` | Specified charset |
| `File` | `new Scanner(file)` | JVM default charset |
| `File` | `new Scanner(file, charset)` | Specified charset |
| `Path` | `new Scanner(path)` | JVM default charset |
| `Path` | `new Scanner(path, charset)` | Specified charset |
| `ReadableByteChannel` | `new Scanner(channel)` | JVM default charset |
| `ReadableByteChannel` | `new Scanner(channel, charset)` | Specified charset |
| `Readable` | `new Scanner(readable)` | Charset not chosen in Scanner |
| `String` | `new Scanner(string)` | Charset not chosen in Scanner |

Overloads taking `Charset` were added in Java 10 and remain usable on modern JDKs. Prefer passing `StandardCharsets.UTF_8` or the data's true charset rather than relying on the default charset.

Example reading a UTF-8 file:

````java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Scanner;

Path path = Path.of("users.txt");

try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        String line = scanner.nextLine();
        process(line);
    }
    IOException sourceFailure = scanner.ioException();
    if (sourceFailure != null) {
        throw sourceFailure;
    }
} catch (IOException e) {
    // File-open error or read error recorded by Scanner.
    reportReadFailure(e);
}
````

Scanner reads and decodes data as UTF-8 before splitting tokens or lines. If the file was actually created in ISO-8859-1, pass `StandardCharsets.ISO_8859_1` instead of UTF-8.

### 2.2. When the Source Is Already Characters, Charset Was Decided at an Earlier Layer

`Scanner(Readable)` and `Scanner(String)` do not take a charset because the input is already Java characters. For example:

````java
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

var reader = new BufferedReader(
        new InputStreamReader(inputStream, StandardCharsets.UTF_8));

try (Scanner scanner = new Scanner(reader)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }
}
````

In this example, `InputStreamReader` is responsible for UTF-8 decoding; Scanner only reads characters from the `Reader`. To change the charset, change it at `InputStreamReader`—there is no point looking for a `Scanner(Reader, Charset)` constructor because no such constructor exists.

### 2.3. Charset Name as String vs. Charset

Scanner also has overloads taking a `String` charset name, such as `new Scanner(path, "UTF-8")`. However, when the charset is known, the `Charset` form is easier to check and safer:

````java
new Scanner(path, StandardCharsets.UTF_8);
````

Constants in `StandardCharsets` such as `UTF_8`, `ISO_8859_1`, and `US_ASCII` are guaranteed by the Java standard to be available. Constructors taking a charset name can throw `IllegalArgumentException` if the name is unsupported or illegal.

## 3. Java 18 and JEP 400: Default Charset Does Not Replace the Data Contract

JEP 400 set UTF-8 as the standard default charset of Java SE starting in Java 18. Therefore, Scanner constructors without a charset usually use UTF-8 in the default configuration of JDK 18+.

However, distinguish two cases:

1. `new Scanner(inputStream)` uses the JVM's default charset. Results can be affected by compatibility settings supported by the JDK, such as `-Dfile.encoding=COMPAT`.
2. `new Scanner(inputStream, StandardCharsets.UTF_8)` always states the charset explicitly per the data contract, independent of the default charset.

Do not treat Java 18 as a reason to drop the charset parameter in applications reading files or protocols with a defined encoding. If the sender declares UTF-8, specify UTF-8; if the sender declares another charset, use that charset.

You can check the default charset at runtime:

````java
import java.nio.charset.Charset;

System.out.println(Charset.defaultCharset());
````

This information is useful for diagnosing the environment. It does not by itself tell you what charset an arbitrary file or external terminal uses.

## 4. Reading Tokens vs. Reading Lines Are Different Parsing Modes

By default, Scanner splits tokens using whitespace characters. Common methods:

| Method | Result | Behavior |
| --- | --- | --- |
| `next()` | `String` | Gets the next token |
| `hasNext()` | `boolean` | Checks if there is a next token |
| `nextLine()` | `String` | Gets the remainder of the current line, stripping the line separator |
| `hasNextLine()` | `boolean` | Checks if another line exists |
| `nextInt()` | `int` | Parses the next token as an integer |
| `hasNextInt()` | `boolean` | Checks if the next token can be parsed as an integer |
| `nextDouble()` | `double` | Parses the next token as a floating-point number per locale |
| `hasNextDouble()` | `boolean` | Checks if the next token can be parsed as a floating-point number |

Example splitting tokens:

````java
import java.util.Scanner;

try (Scanner scanner = new Scanner("red green blue")) {
    while (scanner.hasNext()) {
        System.out.println(scanner.next());
    }
}
````

The output consists of three tokens: `red`, `green`, `blue`. Scanner has no inherent knowledge of business data structures; the default delimiter is simply whitespace.

### 4.1. Changing the Delimiter

A regular expression can specify the delimiter:

````java
import java.util.Scanner;

String record = "alice,42,active";

try (Scanner scanner = new Scanner(record)) {
    scanner.useDelimiter(",");

    String name = scanner.next();
    int age = scanner.nextInt();
    String status = scanner.next();

    System.out.println(name + " / " + age + " / " + status);
}
````

`useDelimiter` takes a regex, not necessarily a literal delimiter string in all cases. If the delimiter contains regex special characters like a dot or pipe, escape them or use `Pattern.quote`.

`nextLine()` has its own semantics: it returns the rest of the line, not splitting by the current token delimiter. This explains why mixing `nextInt()` and `nextLine()` can cause a program to read an unexpected empty line.

### 4.2. Avoiding Pitfalls When Mixing nextInt and nextLine

Example:

````java
try (Scanner scanner = new Scanner("25\nNguyen Van A\n")) {
    int age = scanner.nextInt();
    String name = scanner.nextLine(); // May only get the remainder after 25: ""
}
````

`nextInt()` consumes only the token `25`; the trailing newline character remains in the input. The subsequent `nextLine()` call consumes the rest of that line, usually an empty string.

You can discard the rest of the line before reading the next line:

````java
try (Scanner scanner = new Scanner("25\nNguyen Van A\n")) {
    int age = scanner.nextInt();
    scanner.nextLine(); // Discard the remainder of the line containing the number.
    String name = scanner.nextLine();
}
````

Another approach is to read everything line by line and parse fields per line; this is often easier to control for record-based input.

## 5. Distinguishing Token Errors from Charset Errors

### 5.1. InputMismatchException: Token Does Not Match Type or Range

`nextInt()` throws `InputMismatchException` if the next token does not match integer syntax or the value is out of `int` range. `InputMismatchException` is a subclass of `NoSuchElementException`, representing the case where a token exists but does not match the requested type.

````java
import java.util.InputMismatchException;
import java.util.Scanner;

try (Scanner scanner = new Scanner("abc 42")) {
    try {
        int value = scanner.nextInt();
    } catch (InputMismatchException e) {
        // Token "abc" is not a valid integer.
        String invalidToken = scanner.next();
        System.out.println("Invalid token: " + invalidToken);
    }

    int nextValue = scanner.nextInt();
    System.out.println(nextValue); // 42
}
````

When `nextInt()` throws `InputMismatchException`, the offending token is **not consumed**. If a loop simply calls `nextInt()` again without skipping or handling the token, the program can loop infinitely on the same token.

You can check ahead of time:

````java
while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        process(value);
    } else {
        String invalid = scanner.next();
        reportInvalidToken(invalid);
    }
}
````

`hasNextInt()` does not consume the token; `next()` in the error branch consumes and discards that token so the loop advances.

### 5.2. NoSuchElementException: No More Data

`next()`, `nextInt()`, or a corresponding `next...()` method can throw `NoSuchElementException` if no matching token remains. This indicates exhausted input, distinct from a token existing with the wrong format.

Use `hasNext...()` when checking before reading. With interactive sources like a keyboard or socket, lookahead operations may block waiting for new data; they do not always return immediately.

### 5.3. IllegalStateException: Scanner Is Closed

After calling `close()`, subsequent read operations on Scanner throw `IllegalStateException`. Do not reuse a Scanner after closing it.

### 5.4. IOException from the Input Source

Scanner treats an `IOException` from its `Readable` as end of input. The most recent I/O error can be retrieved with `scanner.ioException()`.

This differs from `InputMismatchException`: one is a source reading error, while the other is a token that was read successfully but could not be parsed into the requested type.

````java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Scanner;

try (Scanner scanner = new Scanner(
        Path.of("input.txt"), StandardCharsets.UTF_8)) {
    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    IOException sourceFailure = scanner.ioException();
    if (sourceFailure != null) {
        throw sourceFailure;
    }
} catch (IOException e) {
    reportReadFailure(e);
}
````

With a Scanner over a file, checking `ioException()` after consumption catches I/O errors held by Scanner rather than thrown directly from `next...()`.

## 6. Malformed Bytes: Scanner Might Not Report Them as Token Errors

The charset chosen in the Scanner constructor determines how bytes are decoded. However, Scanner constructors taking `InputStream`, `File`, or `Path` along with `Charset` do not offer a parameter to configure `CodingErrorAction` on the decoder.

For invalid byte sequences, the decoder in a typical `InputStreamReader` layer may substitute the replacement character rather than causing Scanner to throw `InputMismatchException`. As a result:

- A token may contain `�` (replacement character).
- The token fails to match expected syntax.
- Scanner might report a token error, even though the root cause was invalid bytes.
- If the corrupted data sits in a text field not parsed as a number, the error may not surface immediately.

Do not treat `InputMismatchException` as definitive proof that the charset is right. If the application requires strict byte validation, configure a decoder at the layer before Scanner.

### 6.1. Strict Decoding with CharsetDecoder

````java
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Scanner;

Path path = Path.of("incoming.txt");

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

try (var scanner = new Scanner(
        new InputStreamReader(Files.newInputStream(path), decoder))) {

    while (scanner.hasNextLine()) {
        process(scanner.nextLine());
    }

    // Scanner retains IOException from Reader and treats it as end of input.
    IOException decodeOrReadFailure = scanner.ioException();
    if (decodeOrReadFailure != null) {
        throw decodeOrReadFailure;
    }
}
````

`CodingErrorAction.REPORT` instructs the decoder to report errors on malformed or unmappable byte sequences. `InputStreamReader` raises an I/O exception when reaching the corrupted byte region. Scanner may store this error in `ioException()` and stop reading as if input ended; therefore, check `ioException()` after consuming the stream.

If you only use `new Scanner(path, StandardCharsets.UTF_8)`, Scanner has an explicit charset, but does not let the application select `REPORT` mode in the constructor. Choose a separate decoder pipeline when business requirements mandate rejecting bad bytes.

## 7. Locale and Radix: Value Interpretation Rules That Are Not Charset

Charset turns bytes into characters. Afterward, Scanner also parses numeric tokens according to locale and radix.

### 7.1. Locale Affects Number Parsing

`nextDouble()` and numeric parsing methods take locale into account. If `useLocale` is not called, Scanner takes the default `FORMAT` locale at the time Scanner is constructed. For instance, decimal points and grouping separators can differ across locales:

````java
import java.util.Locale;
import java.util.Scanner;

try (Scanner scanner = new Scanner("3.14")) {
    scanner.useLocale(Locale.US);
    double value = scanner.nextDouble();
    System.out.println(value);
}
````

If data uses a dot as the decimal separator, explicitly choose a matching locale such as `Locale.US` or `Locale.ROOT` depending on the format. Do not rely on the user's machine default locale for a file or protocol with a fixed format.

Locale does not replace charset. A valid UTF-8 file can still contain numeric tokens that do not match the current locale.

### 7.2. Radix Affects Integer Parsing

Radix is the numeric base, commonly 10, 16, or 8. It is completely distinct from charset and locale:

````java
import java.nio.charset.StandardCharsets;
import java.util.Scanner;

try (Scanner scanner = new Scanner("FF 100")) {
    scanner.useRadix(16);

    int first = scanner.nextInt();  // 255
    int second = scanner.nextInt(); // 256
}
````

If only a single field uses another radix, pass the radix directly to `nextInt(radix)` rather than mutating Scanner's state for the entire read.

| Concept | Example | Effect |
| --- | --- | --- |
| Charset | UTF-8, ISO-8859-1 | Bytes to characters |
| Delimiter | whitespace, comma | Splitting characters into tokens |
| Locale | `Locale.US`, `Locale.GERMANY` | How numbers with regional conventions are interpreted |
| Radix | 10, 16, 8 | Base of integers |

## 8. Reading Console Data and the Lifecycle of System.in

You can create a Scanner from `System.in`:

````java
import java.util.Scanner;

Scanner scanner = new Scanner(System.in);
````

However, this constructor uses the JVM's default charset. For terminal input, console encoding may follow separate rules. If the application knows the exact charset of stdin data, pass that charset:

````java
import java.nio.charset.StandardCharsets;

Scanner scanner = new Scanner(System.in, StandardCharsets.UTF_8);
````

If a program interacts directly with a console, modern JDKs provide `System.console()` when an associated console exists; `Console.charset()` reports the console's charset. Check for `null`, as `System.console()` may return `null` in IDEs, services, pipelines, or non-console environments.

An important resource point: `Scanner.close()` closes the underlying source if that source is closeable. Thus, closing a Scanner wrapping `System.in` also closes `System.in`. Do not create a new Scanner per method and close it if other parts of the application still need to read stdin. For small console programs, you can keep a shared Scanner for the lifetime of the program and close it only when reading is truly finished.

For private files or streams owned by a method, use try-with-resources to close Scanner and its underlying source promptly.

## 9. Complete Example: Reading a Simple CSV File Under a UTF-8 Contract

This example illustrates a UTF-8 file where each line has three comma-separated fields. This is a simple parsing example and does not replace a full CSV parser, because real CSV also has quotes, commas inside fields, and newlines inside quoted fields.

````java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.util.Scanner;

public class ScannerCsvDemo {
    public static void main(String[] args) {
        Path path = Path.of("users.csv");

        try (Scanner scanner = new Scanner(path, StandardCharsets.UTF_8)) {
            while (scanner.hasNextLine()) {
                String line = scanner.nextLine();

                try (Scanner fields = new Scanner(line)) {
                    fields.useDelimiter(",");
                    fields.useLocale(java.util.Locale.ROOT);

                    if (!fields.hasNext()) {
                        continue;
                    }

                    String name = fields.next();

                    if (!fields.hasNextInt()) {
                        System.err.println("Invalid age in line: " + line);
                        continue;
                    }

                    int age = fields.nextInt();

                    if (!fields.hasNext()) {
                        System.err.println("Missing status in line: " + line);
                        continue;
                    }

                    String status = fields.next();
                    System.out.printf("%s | %d | %s%n", name, age, status);
                }
            }

            IOException sourceFailure = scanner.ioException();
            if (sourceFailure != null) {
                throw new IOException("Error reading CSV file", sourceFailure);
            }
        } catch (IOException e) {
            System.err.println("Cannot process file: " + e.getMessage());
        }
    }
}
````

The outer Scanner reads bytes from the file in UTF-8 and splits lines. The inner Scanner receives an already-decoded `String`, so it needs no charset. The comma delimiter is applied to fields within each line. `hasNextInt()` validates the age before calling `nextInt()` to avoid token errors.

If the CSV file contains quoted fields or standard escape rules, use a dedicated CSV library instead of splitting each line with Scanner.

## 10. Testing by Error Category

A useful test suite isolates the classes of root causes:

| Test Case | Expectation |
| --- | --- |
| UTF-8 file with Vietnamese | Decodes properly when using `StandardCharsets.UTF_8` |
| ISO-8859-1 file | Must pass ISO-8859-1 |
| Token `"abc"` read with `nextInt()` | `InputMismatchException` |
| Calling `next()` after tokens are exhausted | `NoSuchElementException` |
| Calling `next()` on a closed Scanner | `IllegalStateException` |
| Number `"3,14"` with mismatched locale | Fails to parse under expected numeric rules |
| Radix 16 with token `"FF"` | Value 255 |
| Malformed bytes using `REPORT` decoder | Reader reports error; Scanner records via `ioException()` |

Example testing a bad token and recovering:

````java
import java.util.InputMismatchException;
import java.util.Scanner;

try (Scanner scanner = new Scanner("not-a-number 12")) {
    try {
        scanner.nextInt();
    } catch (InputMismatchException e) {
        String rejected = scanner.next();
        System.out.println("Rejected: " + rejected);
    }

    int valid = scanner.nextInt();
    System.out.println(valid); // 12
}
````

When testing charset, verify Unicode content or input bytes against the specified encoding. When testing locale, create numeric tokens with specific decimal/grouping separators and call `useLocale` explicitly. When testing token errors, keep the charset valid so the two causes are not mixed.

## 11. Common Misconceptions

- **"Java 18 uses UTF-8 by default, so `new Scanner(input)` is always a good choice."** Not necessarily. The API still depends on the default charset; passing the charset per the data contract is clearer.
- **"Scanner(String) needs a charset."** False. The string is already Java characters; a charset is only needed when converting bytes to characters.
- **"Locale determines how bytes are decoded."** False. Locale only affects parsing region-specific values after characters already exist.
- **"InputMismatchException means the file has the wrong charset."** No. It only indicates the current token does not match the type or range; the cause could be bad data, locale, or radix.
- **"hasNextInt() consumes the token."** False. The method peeks ahead; the token remains for `nextInt()` or `next()`.
- **"Scanner closes itself when calling count or reaching end of data."** Scanner is not a Stream; you must close Scanner according to source ownership.
- **"Scanner always throws IOException when the input source fails."** False. Scanner holds the latest error in `ioException()` and can treat that error as end of input.
- **"Passing Charset to Scanner means you can request a REPORT decoder."** False. To control malformed/unmappable behavior, configure a `CharsetDecoder` on an underlying Reader.
- **"nextLine() is like next() but grabs a longer token."** False. `nextLine()` reads the remainder of the line, independent of token delimiters.

## 12. Official References

- [Scanner — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Scanner.html): constructors taking `Charset`, tokens, locale, radix, `ioException()`, and lifecycle.
- [CharsetDecoder — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/charset/CharsetDecoder.html): `CodingErrorAction.REPORT` and handling malformed/unmappable bytes.
- [InputStreamReader — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/InputStreamReader.html): decoding bytes by charset or decoder.
- [Locale — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Locale.html): locales and formatting rules.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): default charset change from Java 18 and compatibility notes.
