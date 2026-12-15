# Formatter Accepting Charset with Locale in Java 10: Text Formatting and Output Encoding

*Context: Java 10 — Charsets in I/O. This lesson focuses on `java.util.Formatter` constructors accepting both `Charset` and `Locale`, still supported in Java 17+ and modern JDKs. The examples run on Java 17 and above.*

## 1. Core Concept

When writing data to a file or an `OutputStream`, there are **two distinct decisions**:

1. **Regional/linguistic content formatting — `Locale`:** should the number `1234.5` display as `1,234.50` under `Locale.US` or `1.234,50` under `Locale.GERMANY`? Thousands grouping separators, decimal points, certain digit shapes, month/day names, and case conversions in certain format specifiers depend on locale.
2. **Encoding the formatted string into bytes — `Charset`:** which bytes represent the character `é`? `UTF-8`, `UTF-16LE`, and other encodings produce different byte representations.

Java 10 adds **three `Formatter` constructors** allowing both decisions to be specified directly:

~~~java
new Formatter(String fileName, Charset charset, Locale locale)
new Formatter(File file, Charset charset, Locale locale)
new Formatter(OutputStream stream, Charset charset, Locale locale)
~~~

Short example (placed inside a method with resource handling):

~~~java
try (var formatter = new Formatter(
        outputStream,
        StandardCharsets.UTF_8,
        Locale.GERMANY)) {
    formatter.format("Betrag: %,.2f", 1234.5);
}
~~~

The resulting text is `Betrag: 1.234,50`, which is then encoded as **UTF-8** and written to `outputStream`. `.` and `,` are chosen by `Locale.GERMANY`; the bytes are chosen by `StandardCharsets.UTF_8`. These are two independent functional layers.

**Key takeaway:** `Locale` is **not** a charset, and `Charset` is **not** a locale. Changing `Locale` can change **the characters produced**; changing `Charset` can change **the bytes representing the same character string**.

## 2. What Is `Formatter`, and What Is New in Java 10?

`java.util.Formatter` is a formatting utility using `printf`-style syntax in Java. It supports format specifiers such as:

- `%s`: formats a value as a string.
- `%d`: decimal integer.
- `%f`: decimal floating-point number.
- `%,.2f`: number with locale-specific grouping separators and two decimal digits.
- `%1$s`, `%2$,.2f`: argument references by index.
- `%n`: platform-dependent line separator; not a fixed `"\n"` string across all operating systems.

Example of formatted content:

~~~java
formatter.format("%s | total=%,.2f | qty=%d",
                 "Café", 1234.5, 7);
~~~

What is **new in Java 10** is not `Formatter` itself: this class already existed beforehand. The addition is the constructors taking a **`java.nio.charset.Charset`** parameter directly alongside **`Locale`** when targeting a file name, `File`, or `OutputStream`.

Previously, constructors taking a **`String` charset name** (e.g., `"UTF-8"`) already existed. Those constructors remain, yet passing `StandardCharsets.UTF_8` lets the compiler check types and avoids misspelled charset strings:

~~~java
// Compatible with legacy usage; csn is a String charset name:
new Formatter(outputStream, "UTF-8", Locale.US);

// Java 10+ form, explicitly passing a Charset object:
new Formatter(outputStream, StandardCharsets.UTF_8, Locale.US);
~~~

This example is an illustrative constructor expression; in practice, close `Formatter` properly within the resource-ownership scope rather than discarding the reference.

## 3. Three Overloads Accepting Both `Charset` and `Locale`

| Constructor | Output Destination | Key Notes |
| --- | --- | --- |
| `Formatter(String fileName, Charset charset, Locale locale)` | File by `String` path | Can create a new file; **an existing file is truncated** upon opening; constructor declares `throws IOException` |
| `Formatter(File file, Charset charset, Locale locale)` | A `java.io.File` object | Same; can create/reopen the file and overwrite old content; declares `throws IOException` |
| `Formatter(OutputStream os, Charset charset, Locale locale)` | Existing byte stream | Converts characters to bytes using the passed charset; does not declare checked IOException on the constructor |
| `Formatter(Appendable a, Locale locale)` | Target receiving **characters** (e.g., `StringBuilder` or `Writer`) | **No Charset parameter** on this constructor; encoding applies only if the `Appendable` leads to bytes |
| `Formatter(Locale locale)` | Internal character buffer | Specifies locale; writes no bytes to a file/stream |

**There is no `Formatter(Writer, Charset, Locale)` constructor** to specify a charset a second time for a `Writer`. A `Writer` is already a character destination; if it is an `OutputStreamWriter`, the charset was already chosen when constructing the writer. With `StringBuilder` or `StringWriter`, results stay as characters in memory, with no byte conversion step yet.

Current Java documentation marks the `(String,Charset,Locale)`, `(File,Charset,Locale)`, and `(OutputStream,Charset,Locale)` overloads with `Since: 10`.

### 3.1. How to Pass `Locale`?

~~~java
Locale.US
Locale.GERMANY
Locale.FRANCE
Locale.forLanguageTag("vi-VN")
~~~

For instance, `Locale.forLanguageTag("vi-VN")` constructs a BCP 47 locale for Vietnamese in Vietnam. When using custom locales, exact details of certain formatting operations depend on locale rules/data supported by the runtime. For output that must be bit-for-bit identical across environments, avoid relying on the default locale or formatting tables that can vary across locale data releases.

If `locale` is `null` in the corresponding constructors, `Formatter`'s contract permits **applying no localization** instead of always throwing `NullPointerException`. By contrast, `Charset` in the three Java 10 overloads **must not be null**; the associated file/stream targets must not be null either.

### 3.2. `Locale` Does Not Translate Text

~~~java
try (var f = new Formatter(outputStream,
                           StandardCharsets.UTF_8,
                           Locale.GERMANY)) {
    f.format("Total: %,.2f", 1234.5);
}
~~~

Locale can produce `Total: 1.234,50`, yet it **does not translate** the word `Total` into German. Literal text such as labels, headings, or descriptions must be localized separately using resource bundles or appropriate translation data.

Thus, **i18n** typically involves several tasks: translating labels, number/date display rules, timezones, currencies, sentence order, and encoding. These constructors only solve **locale formatting and charset encoding at output**.

## 4. Internal Processing Chain — From Values to Bytes

A helpful mental model:

~~~text
Java values:
    amount = 1234.5, label = "Café"
           |
           v
Formatter.format(...) + Locale.US
           |
           v
Characters: "Café | amount=1,234.50"
           |
           v
Encoder using Charset UTF-8
           |
           v
Bytes written to OutputStream
~~~

Switch to `Locale.GERMANY` with the same `Charset.UTF_8` (actual constant is `StandardCharsets.UTF_8`):

~~~text
Java values:
    amount = 1234.5, label = "Café"
           |
           v
Formatter.format(...) + Locale.GERMANY
           |
           v
Characters: "Café | amount=1.234,50"
           |
           v
Encoder using Charset UTF-8
           |
           v
Bytes written to OutputStream
~~~

The numeric characters differ **before** encoding. If `Locale.US` is kept while `UTF-8` is changed to `UTF-16LE`, the text after **decoding with the right charset** is still `Café | amount=1,234.50`, yet **the bytes differ**.

The right mental model is **values → formatted characters → encoded bytes**. Do not invert the two stages, and do not expect charset to pick the decimal mark or locale to pick UTF-8 bytes.

## 5. Example: Same UTF-8, Two Locales

### 5.1. US Output

~~~java
var bytes = new ByteArrayOutputStream();
try (var formatter = new Formatter(
        bytes, StandardCharsets.UTF_8, Locale.US)) {
    formatter.format("Café | amount=%,.2f | count=%d", 1234.5, 7);
}

var text = new String(bytes.toByteArray(), StandardCharsets.UTF_8);
// text is "Café | amount=1,234.50 | count=7"
~~~

### 5.2. German Output

~~~java
var bytes = new ByteArrayOutputStream();
try (var formatter = new Formatter(
        bytes, StandardCharsets.UTF_8, Locale.GERMANY)) {
    formatter.format("Café | amount=%,.2f | count=%d", 1234.5, 7);
}

var text = new String(bytes.toByteArray(), StandardCharsets.UTF_8);
// text is "Café | amount=1.234,50 | count=7"
~~~

Both snippets go inside a method, requiring imports for `ByteArrayOutputStream`, `Formatter`, `StandardCharsets`, and `Locale`. Here `ByteArrayOutputStream` is simply an in-memory output stream. If replaced with a file stream, manage closing according to resource ownership.

What stays unchanged:

- `Charset` is `UTF-8` in both.
- `label` contains `é` in both outputs.
- `amount` remains the same Java numeric value `1234.5`.
- `count` remains `7`.

What changes:

- Thousands and decimal separators: `1,234.50` vs. `1.234,50`.
- Byte sequences at positions corresponding to numeric punctuation change because **the output characters** changed, not because the charset changed.

**Do not use `String.equals` between two strings to compare numeric values:** two differently formatted strings can represent the same number. For machine-to-machine data exchange, generally use a fixed convention like JSON numbers or a strictly specified protocol, rather than arbitrarily locale-formatted numbers.

## 6. Example: Same Locale, Two Charsets

Keep `Locale.US`, change how output is encoded:

~~~java
byte[] utf8 = formatBytes(StandardCharsets.UTF_8, Locale.US);
byte[] utf16le = formatBytes(StandardCharsets.UTF_16LE, Locale.US);
~~~

Assume `formatBytes` is the method defined in the full program in Section 9.

When decoded with the right charsets:

~~~java
var fromUtf8 = new String(utf8, StandardCharsets.UTF_8);
var fromUtf16le = new String(utf16le, StandardCharsets.UTF_16LE);

System.out.println(fromUtf8.equals(fromUtf16le)); // true
~~~

Even though both text strings match, the byte arrays do not. In the complete example:

- UTF-8: **33 bytes**.
- UTF-16LE: **64 bytes**.

Do not generalize that `UTF-16LE` always has twice as many bytes as `UTF-8`. Byte counts depend on content and encoding: ASCII characters normally take 1 byte in UTF-8 vs. 2 bytes in UTF-16LE, while other characters have different ratios. The test string includes `é` and punctuation, so total byte sizes are specific to the formatted string.

**Format note:** `UTF-16LE` is little-endian UTF-16. Do not automatically assume every UTF-16 output has a BOM; BOM rules depend on the specific charset (`UTF-16` differs from `UTF-16LE`) and the file format contract. When comparing two byte streams, use the exact charset used to decode.

## 7. Creation-Time `Locale` vs. Per-Call `format(Locale, ...)`

`Formatter` also supports the overload:

~~~java
formatter.format(Locale locale, String format, Object... args)
~~~

This lets a single Formatter format once using another locale **without mutating the locale stored in the instance**.

~~~java
var sb = new StringBuilder();
try (var formatter = new Formatter(sb, Locale.US)) {
    formatter.format(Locale.GERMANY, "%,.2f", 1234.5);

    System.out.println(sb); // 1.234,50
    System.out.println(formatter.locale().equals(Locale.US)); // true
}
~~~

Here `StringBuilder` holds **characters in memory**, so `Formatter(sb, Locale.US)` needs no charset. The locale on a single `format` call overrides Formatter's default locale **for that formatting call**, while `formatter.locale()` still returns `Locale.US` as set at construction.

If a Formatter was created with an `OutputStream` and `Charset.UTF_8` (actual Java constant `StandardCharsets.UTF_8`), calling `formatter.format(Locale.FRANCE, ...)` can change the formatting locale for that call; **the byte-writing charset remains the one chosen when constructing Formatter**. There is no Charset parameter on `format(Locale,...)`.

### A Distinction to Keep Clear

- `Formatter.locale()`: the locale configured when creating the object.
- `Formatter.format(Locale,...)`: the locale applied for one specific format call.
- `Charset`: selected when creating byte output; cannot be changed by `format(Locale,...)`.
- `String.format(Locale, ...)`: produces a formatted `String`, **without directly writing bytes**. If writing to a file is needed, encoding happens afterwards.

Example of separating the two layers when only a string is needed first:

~~~java
String line = String.format(Locale.GERMANY, "Total: %,.2f", 1234.5);
Files.writeString(path, line, StandardCharsets.UTF_8);
~~~

This snippet illustrates code inside a method with `path` and appropriate I/O handling. It formats into a `String` first, then encodes when calling `Files.writeString`. From a design standpoint, separating them like this is sometimes easier to test than letting Formatter own the output stream directly.

## 8. When to Use `Formatter`, `String.format`, or `NumberFormat`?

### 8.1. `Formatter` for Multi-Component Content

When generating formatted log lines, reports, or text files:

~~~java
try (var f = new Formatter(out, StandardCharsets.UTF_8, Locale.US)) {
    f.format("Customer=%s; amount=%,.2f%n", customerId, amount);
}
~~~

Using `Formatter(OutputStream,Charset,Locale)` lets you explicitly specify both output byte encoding and numeric locale.

### 8.2. `String.format` When a String Result Is Needed

~~~java
String formatted = String.format(
        Locale.GERMANY, "Total: %,.2f", 1234.5);
~~~

This returns a `String`. You can test or transform the string before sending it elsewhere. No charset appears in this call; a charset only enters when encoding to bytes.

### 8.3. `NumberFormat`/`DecimalFormat` When Specialized Number Policies Are Needed

If you need complex number display rules, currencies, grouping, digit counts, and deliberate rounding rules, `java.text.NumberFormat` and `DecimalFormat` may be more suitable. Example:

~~~java
var numberFormatter = NumberFormat.getNumberInstance(Locale.GERMANY);
String result = numberFormatter.format(1234.5);
~~~

This is an illustrative snippet importing `NumberFormat` and `Locale`. It produces no bytes; encoding is selected at the file/response writing step.

**For currency and monetary amounts**, do not assume `%,.2f` solves all precision and currency-unit concerns. `double` has binary floating-point limitations; financial calculations usually need `BigDecimal`, rounding modes, and proper currency codes/presentation. `Locale` governs display, **not replacing accurate numeric types**.

## 9. Complete Java 17+ Program with Verified Stdout

This program exercises **all three Java 10 constructors taking `Charset` and `Locale`** (OutputStream, File, String fileName), the difference between locale and charset, and overriding locale for a single call.

It uses a string containing `é` to test UTF-8 while printing only ASCII numbers and booleans, avoiding dependence on the terminal's Unicode rendering. It creates a temporary file safely with `Files.createTempFile` and deletes it in `finally`; no permanent user files are modified.

~~~java
// File: FormatterCharsetLocaleDemo.java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Formatter;
import java.util.Locale;

public class FormatterCharsetLocaleDemo {
    static byte[] formatBytes(java.nio.charset.Charset charset, Locale locale) {
        var bytes = new ByteArrayOutputStream();
        try (var formatter = new Formatter(bytes, charset, locale)) {
            formatter.format("Caf\u00e9 | amount=%,.2f | count=%d", 1234.5, 7);
            if (formatter.ioException() != null) {
                throw new IllegalStateException(
                        "I/O formatting failed", formatter.ioException());
            }
        }
        return bytes.toByteArray();
    }

    public static void main(String[] args) throws IOException {
        var usBytes = formatBytes(StandardCharsets.UTF_8, Locale.US);
        var deBytes = formatBytes(StandardCharsets.UTF_8, Locale.GERMANY);
        var usText = new String(usBytes, StandardCharsets.UTF_8);
        var deText = new String(deBytes, StandardCharsets.UTF_8);

        System.out.println("US amount = "
                + usText.split("amount=")[1].split(" \\|")[0]);
        System.out.println("DE amount = "
                + deText.split("amount=")[1].split(" \\|")[0]);
        System.out.println("US UTF-8 round-trip = "
                + usText.startsWith("Caf\u00e9 | amount="));
        System.out.println("DE UTF-8 round-trip = "
                + deText.startsWith("Caf\u00e9 | amount="));

        var utf16 = formatBytes(StandardCharsets.UTF_16LE, Locale.US);
        var restored = new String(utf16, StandardCharsets.UTF_16LE);
        System.out.println("Same locale, decoded UTF-16LE text = "
                + usText.equals(restored));
        System.out.println("US UTF-8 bytes = " + usBytes.length);
        System.out.println("US UTF-16LE bytes = " + utf16.length);

        var sb = new StringBuilder();
        try (var formatter = new Formatter(sb, Locale.US)) {
            formatter.format(Locale.GERMANY, "%,.2f", 1234.5);
            System.out.println("Per-call DE = " + sb);
            System.out.println("Stored locale US = "
                    + formatter.locale().equals(Locale.US));
        }

        Path file = Files.createTempFile("formatter-locale-", ".txt");
        try {
            try (var formatter = new Formatter(
                    file.toFile(), StandardCharsets.UTF_8, Locale.GERMANY)) {
                formatter.format("Preis %,.2f", 1234.5);
            }
            System.out.println("File constructor = "
                    + Files.readString(file, StandardCharsets.UTF_8)
                            .equals("Preis 1.234,50"));

            try (var formatter = new Formatter(
                    file.toString(), StandardCharsets.UTF_8, Locale.US)) {
                formatter.format("Price %,.2f", 1234.5);
            }
            System.out.println("Filename constructor = "
                    + Files.readString(file, StandardCharsets.UTF_8)
                            .equals("Price 1,234.50"));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Save to `FormatterCharsetLocaleDemo.java`, compile/run:

~~~bash
javac --release 17 FormatterCharsetLocaleDemo.java
java FormatterCharsetLocaleDemo
~~~

**Exact stdout**:

~~~text
US amount = 1,234.50
DE amount = 1.234,50
US UTF-8 round-trip = true
DE UTF-8 round-trip = true
Same locale, decoded UTF-16LE text = true
US UTF-8 bytes = 33
US UTF-16LE bytes = 64
Per-call DE = 1.234,50
Stored locale US = true
File constructor = true
Filename constructor = true
~~~

### 9.1. Result Analysis

1. `US amount` is `1,234.50`; `DE amount` is `1.234,50`. Only the locale differs because both use `UTF-8`.
2. The `startsWith("Café ...")` checks confirm accented strings pass cleanly through UTF-8 encoding/decoding for valid text.
3. `UTF-16LE` produces 64 bytes versus 33 bytes for UTF-8 for **the exact same US-formatted string**. Once decoded with the matching charset, the Java `String` content is identical.
4. `Formatter.format(Locale.GERMANY,...)` formats one call in German style while `formatter.locale()` remains `Locale.US`.
5. `new Formatter(file.toFile(), StandardCharsets.UTF_8, Locale.GERMANY)` writes the file using the `File` constructor.
6. `new Formatter(file.toString(), StandardCharsets.UTF_8, Locale.US)` uses the `String fileName` constructor. The existing file is **truncated upon reopening** and overwritten with the new content, so the second file check also passes.
7. `try-with-resources` closes Formatter after each write; reading with `Files.readString(..., UTF_8)` after closing ensures buffered bytes were flushed to the file per writer close responsibility.
8. `Files.deleteIfExists(file)` in `finally` cleans up the temporary file even if formatting or reading fails.

**Note:** `formatBytes` checks `ioException()` after calling `format()`, before exiting the try-with-resources block. This illustrates checking write errors at format time; for real destinations that can fail during `flush`/`close`, design error checking/propagation per the I/O destination's contract rather than treating a single check as a transactional guarantee.

## 10. File Handling: Overwrite Risk, Truncation, and Paths

Both overloads taking `String fileName`/`File` open the target file for writing; **if the file already exists, it is truncated to size 0 upon opening successfully**.

~~~java
Path path = Path.of("report.txt");
try (var formatter = new Formatter(
        path.toFile(),
        StandardCharsets.UTF_8,
        Locale.US)) {
    formatter.format("Total: %,.2f", 1234.5);
}
~~~

This is an illustrative snippet inside a method declaring `throws IOException` or handling the exception; import `Path`, `Formatter`, `StandardCharsets`, and `Locale`. Never run this against files containing data that must be preserved unless overwriting is intended.

### 10.1. If You Need to Append

`Formatter(File,Charset,Locale)` **is not an append constructor**. To append to the end of a file, explicitly open an `OutputStream` in append mode and pass that stream into the constructor:

~~~java
Path target = Path.of("report.txt");
try (var out = Files.newOutputStream(
            target,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND);
     var formatter = new Formatter(
            out, StandardCharsets.UTF_8, Locale.US)) {
    formatter.format("Amount: %,.2f%n", 1234.5);
}
~~~

This snippet requires importing `Files`, `Path`, `StandardOpenOption`, and the classes above; it suits text file formats where appending is allowed. Pay attention to **line endings and encoding** so different encodings are not mixed in the same file.

With multiple writers appending to a file, do not assume calling `Formatter.format` on two independent streams yields atomic lines. For ordered logs/reports, use proper synchronization or a dedicated logging/batching system.

### 10.2. Writing Files with Integrity

If a report file is critical and must never be left half-written, you can:

1. Create a temporary file in an appropriate location.
2. Write completely and close/flush.
3. Check `ioException()` and any system-reported errors during create/close.
4. Move/rename the temporary file to the target file once complete, using appropriate filesystem options.

Do not claim every filesystem supports atomic renames or that `close` guarantees data is durable on disk. Atomicity/durability requirements must be designed and verified for the specific storage system.

## 11. Managing `OutputStream` and `Formatter` Lifecycle

`Formatter` implements `Closeable`/`Flushable` and therefore works with try-with-resources:

~~~java
try (var formatter = new Formatter(
        out, StandardCharsets.UTF_8, Locale.US)) {
    formatter.format("Score = %,.2f", 1234.5);
}
~~~

When `formatter.close()` is called, formatter closes its `Closeable` destination that it owns/is attached to, which can close the underlying `OutputStream`. If `out` is a framework-managed stream that must remain usable, closing Formatter can close the stream **prematurely by mistake**.

Therefore:

- Determine **who owns** the stream and who is responsible for closing it.
- If a method creates/opens the `OutputStream`, usually that method or scope owns closing it.
- If a method is merely passed a stream still used elsewhere, be careful when wrapping/closing it with an owning wrapper.
- `Formatter.flush()` requests pushing buffered content to the destination if applicable; it does not guarantee bytes are durably persisted to disk.
- After `close()`, calling `format` or certain other methods on Formatter throws `FormatterClosedException`. Never reuse a closed Formatter.

If you prefer formatting to a `StringBuilder` and writing to another stream with its own lifecycle, use `new Formatter(builder, locale)`, then encode/write the `String` at an explicit step. The trade-off is memory for the intermediate string/buffer.

## 12. I/O Errors and `Formatter.ioException()`

This is a classic `Formatter` pitfall: per the API documentation, **an I/O exception thrown while Formatter writes data is not necessarily thrown directly to the caller of `format`**. Error details may be retained and queried via:

~~~java
IOException lastError = formatter.ioException();
~~~

Returns `null` if no I/O error has been recorded; if an error occurred, returns the most recently recorded exception per contract. Hence, for critical output streams/files, check the status after formatting and flushing rather than assuming "no exception thrown means write succeeded".

Example:

~~~java
try (var formatter = new Formatter(out, StandardCharsets.UTF_8, Locale.US)) {
    formatter.format("Order %s: %,.2f%n", orderId, total);
    formatter.flush();

    var error = formatter.ioException();
    if (error != null) {
        throw new IllegalStateException("Failed to write formatted output", error);
    }
}
~~~

This illustrates code inside a method with appropriate `out`, `orderId`, and `total`. If an exception happens while **opening a file** via Java 10's file constructors, the constructor can throw `IOException` directly. Separate file-opening errors from errors occurring **during writing**.

**Do not confuse formatting errors with I/O errors:**

- `IllegalFormatException` and its subtypes (such as `IllegalFormatConversionException`, `MissingFormatArgumentException`) are format-string syntax/type errors; they are runtime formatting errors, not something only `ioException()` catches.
- `IOException` relates to the I/O destination. Formatter has its own error-reporting policy when writing formatted output.
- `FormatterClosedException` occurs when using a closed Formatter.
- If a charset cannot represent a character, the encoder's policy decides whether to replace or report; do not treat every character-loss scenario as an `IllegalFormatException`.

Checking write failures and validating formatted data are distinct responsibilities.

## 13. `Charset`: Explicit Selection and Avoiding Default-Encoding Misconceptions

For text files or protocols specifying an encoding:

~~~java
StandardCharsets.UTF_8
StandardCharsets.UTF_16LE
StandardCharsets.ISO_8859_1
StandardCharsets.US_ASCII
~~~

These constants represent standard `Charset` instances. There is no need to pass `"utf8"`/`"UTF_8"` string names into the new constructors; using `StandardCharsets.UTF_8` prevents typos.

### 13.1. If Only ASCII Characters Are Written, Charset Differences Stay Hidden

The string `"Total=100"` encodes to familiar ASCII bytes under UTF-8. Testing with ASCII-only data makes charset mistakes hard to spot. Include accented values like `"Café"` or Vietnamese, CJK, and emojis whenever the format requires supporting them.

### 13.2. When a Charset Cannot Represent a Character

For instance, `US_ASCII` cannot directly represent `é`. If the underlying writer uses a replacement encoder policy, output can silently lose characters without throwing the error you expect. For outputs requiring character preservation:

- Prefer UTF-8 whenever the format permits.
- If a restricted charset is mandatory, pre-validate that strings are encodable or configure an encoder to **REPORT** errors.
- Do not assume merely calling `Formatter` with a `Charset` guarantees lossless output across all encodings.

When a very specific encoding policy is needed, construct a `CharsetEncoder` configured with `CodingErrorAction.REPORT`, pass it to an appropriate `OutputStreamWriter`, and pass that writer to `Formatter(Appendable,Locale)`. In that case, charset/encoder policy is controlled by the **writer**, not an extra Formatter Charset parameter.

### 13.3. Default Charset and Default Locale

When using constructors omitting charset/locale:

~~~java
new Formatter(outputStream);
~~~

output depends on defaults applied by the JDK and environment. Since Java 18, JEP 400 sets UTF-8 as the default charset in most standard situations; still, systems can be configured differently. The default FORMAT locale can also vary by machine/JVM configuration.

**Data meant for interchange, long-term storage, or reproducible output should explicitly pass both `Charset` and `Locale`.** That way CI environments, developer laptops, and servers will not silently pick different decimal marks or encodings via defaults.

## 14. `Locale`: Reader-Facing Formatting, Not Numeric Storage Rules

Clarify these decisions:

| Requirement | Choice |
| --- | --- |
| Internal reports using US number conventions | `Locale.US` |
| Content for German users | `Locale.GERMANY` when appropriate for the product |
| Vietnamese content | Locale per `vi-VN` and the product's actual display rules |
| Machine-readable text file expecting a decimal dot | Choose a fixed-convention format, not an arbitrary user locale |
| Exact monetary numbers | Use an appropriate numeric type/rounding policy, usually `BigDecimal`; locale is only for presentation |
| Displaying timestamps in a specific timezone | Determine the zone separately; `Locale` does not set a timestamp's timezone |

A common mistake is using Formatter with `Locale.getDefault()` to write a CSV/config file where another program always expects a `.` decimal separator. When run on a machine whose locale uses `,`, the file can fail to parse.

For CSV, you also need to design **quoting**, field delimiters, line breaks, and escaping. `Formatter` can build strings, yet **is not a complete CSV library**. Never emit `%,.2f` inside a comma-delimited CSV field without an appropriate quoting strategy.

Similarly, when sending JSON, use a proper JSON serializer and let it enforce JSON numeric grammar. Never emit a locale-formatted display number as a JSON number.

## 15. Format Strings, Data Types, and Output Validity

### 15.1. Choose the Right Conversion

~~~java
formatter.format("%s | %d | %,.2f", "A", 7, 1234.5);
~~~

`%d` expects an integral numeric type; `%f` accepts suitable floating/decimal types such as `double`/`BigDecimal`. Passing a `String` to `%d` does not auto-parse it into an integer and can throw `IllegalFormatConversionException`.

Do not build arbitrary format strings from untrusted input and feed sensitive arguments into them. The format string controls **how** arguments are interpreted and ordered; validate patterns and constrain data before writing.

### 15.2. Decimal Places

~~~java
formatter.format(Locale.US, "%.2f", 1.2345); // Formatted display rounded to two decimal places
~~~

`%.2f` requests formatting with two fractional digits. This is **display formatting** and does not modify the original numeric value in the variable. When business logic needs exact monetary math, manage types, rounding, and currency units independently of formatting.

### 15.3. Line Separator `%n`

~~~java
formatter.format("Line one%nLine two%n");
~~~

`%n` emits the platform-defined line separator. If a protocol mandates `\n` or `\r\n` specifically, emit that exact sequence in the format string or handle output per protocol. Do not infer "German locale → German line ending"; line separators are not governed by `Locale`.

### 15.4. Per-Call Formatting Can Differ from Formatter's Locale

~~~java
var f = new Formatter(new StringBuilder(), Locale.US);
f.format(Locale.GERMANY, "%,.2f", 1234.5);
// This call uses German number formatting.
// f.locale() remains Locale.US.
f.close();
~~~

This is useful when a formatter has a default locale for a report while one section intentionally uses another locale. However, switching locales per call can leave a file with inconsistent numeric conventions; avoid this when files require a fixed convention.

## 16. Comparison with `PrintWriter`, `PrintStream`, and `Files.writeString`

Not every scenario calls for invoking Formatter constructors directly:

| Need | Suitable Choice | What to Remember |
| --- | --- | --- |
| Format multiple values and write bytes with specific locale + charset | `new Formatter(OutputStream, Charset, Locale)` | Three parameters clearly separate responsibilities |
| Produce a `String` with locale-formatted numbers | `String.format(Locale,...)` | Does not encode bytes yet |
| Write an already prepared UTF-8 string to a file | `Files.writeString(path, text, UTF_8)` | No need for Formatter once formatting is done |
| Write text lines via an owned writer | `BufferedWriter`/`PrintWriter` with preselected encoding | Close/flush responsibility belongs to owner |
| Write non-text binary data | `OutputStream`/`Files.copy` | Never pass arbitrary bytes through Formatter/Writer |

### `PrintStream` and Charset

`new Formatter(PrintStream)` can format into an existing `PrintStream`, yet the encoding **is determined by that PrintStream itself**—there is no `Formatter(PrintStream, Charset, Locale)` constructor to override that stream's charset. To make both choices explicit in one constructor, use `Formatter(OutputStream,Charset,Locale)` or construct the `PrintStream` with the desired encoding upfront.

### `Formatter(Appendable,Locale)` with `Writer`

`Writer` accepts characters. If it is an `OutputStreamWriter`, the charset is selected in the `OutputStreamWriter` constructor:

~~~java
var writer = new OutputStreamWriter(out, StandardCharsets.UTF_8);
var formatter = new Formatter(writer, Locale.GERMANY);
~~~

This illustrates code inside a method with `out`. Do not try passing a charset to `Formatter(writer, charset, locale)`: that overload **does not exist**.

## 17. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "`Charset` and `Locale` are the same kind of setting." | Charset governs encoding; Locale governs regional formatting rules. |
| "`Formatter` has only existed since Java 10." | The class existed earlier; the three `Charset + Locale` constructors were added in Java 10. |
| "`new Formatter(file, UTF_8, Locale.GERMANY)` uses US decimal dots because of UTF-8." | False; number formatting follows Locale.GERMANY. |
| "Switching `UTF-8` to `UTF-16LE` changes dots to commas." | False; changing charset changes bytes, not punctuation choices. |
| "`Locale.GERMANY` translates the word 'Total' in the format string." | False; locale does not translate literal text. |
| "`Formatter(Writer, Charset, Locale)` is a Java 10 overload." | False; the three new overloads accept String filename, File, or OutputStream. |
| "`format(Locale,...)` changes Formatter's charset too." | False; it only overrides locale for that call. |
| "`format(Locale,...)` mutates `formatter.locale()`." | False; the creation-time locale property stays unchanged. |
| "`Formatter(File,Charset,Locale)` appends if the file exists." | False; the file is truncated upon opening successfully. |
| "No IOException from `format` proves output succeeded." | Check `ioException()` and handle write/flush/close properly. |
| "Closing Formatter does not affect the underlying OutputStream." | It may close the underlying destination/stream; manage ownership. |
| "`String.format` already determines byte charset." | It returns a String; charset only applies when encoding/writing bytes. |
| "`%,.2f` is always suitable for saving JSON/CSV data." | That is locale display formatting, not a standard data-format serializer. |
| "Changing Locale is enough to set a timezone." | Locale does not replace choosing a timezone/offset. |
| "Default Charset is identical across all JDKs and deployments." | Specify charset explicitly for protocols and files; defaults depend on context. |
| "Using UTF-8 guarantees every source charset's characters decode cleanly." | Readers must use **the exact charset of input bytes**; forcing UTF-8 arbitrarily misreads other encodings. |
| "Formatter guarantees thread safety." | Javadoc states thread safety is not guaranteed; confine each formatter to a controlled scope. |

## 18. Practical Usage Scenarios

### 18.1. Exporting Numeric Reports for Readers in Different Markets

You have the same sales figures, yet export separate text report files for US and German teams:

~~~java
try (var us = new Formatter(usOutput, StandardCharsets.UTF_8, Locale.US)) {
    us.format("Revenue: %,.2f%n", revenue);
}

try (var de = new Formatter(deOutput, StandardCharsets.UTF_8, Locale.GERMANY)) {
    de.format("Revenue: %,.2f%n", revenue);
}
~~~

`revenue`, `usOutput`, and `deOutput` are provided by the enclosing method/class. Numeric values are identical; displayed characters differ, yet both files use UTF-8. If reports include localized labels, translate those labels separately.

### 18.2. Generating Legacy Text Files with a Specified Charset

A system may require text files in a specific charset. If that charset is supported and truly fits the characters to write, specify it explicitly:

~~~java
try (var f = new Formatter(
        output, StandardCharsets.ISO_8859_1, Locale.US)) {
    f.format("Amount: %,.2f", 1234.5);
}
~~~

This is a technical example of the constructor, **not advice to choose Latin-1 for a new project**. For modern output without external constraints, UTF-8 is usually the convenient interoperable choice. When given a restricted charset, verify character representability and the encoder's error policy.

### 18.3. Generating Machine-Consumed Files

If a batch job needs a file with `.` decimal numbers and no grouping, choose a specified format and locale, such as:

~~~java
try (var f = new Formatter(output, StandardCharsets.UTF_8, Locale.US)) {
    f.format("%.2f%n", 1234.5);
}
~~~

However, when the format is formal CSV/JSON/XML, using a spec-compliant serializer is more reliable. An API-facing file must never change numeric conventions just because a server's default locale changes.

### 18.4. When the Caller Wants to Keep the Stream Open

If the caller must continue using `OutputStream`, do not casually close a `Formatter` wrapping that stream. You can design the function to format into a `StringBuilder` with `Locale`, letting the caller write the string with a charset and manage closing under its own contract. That is a structural choice, not a workaround for a missing overload.

## 19. Self-Check Exercises with Answers

### Exercise 1 — Distinguishing Both Parameters

~~~java
new Formatter(output, StandardCharsets.UTF_8, Locale.GERMANY);
~~~

**Question:** Which parameter determines `1.234,50`, and which determines the bytes of the character `é`?

**Answer:** `Locale.GERMANY` determines grouping and decimal separators when formatting matching numbers; `StandardCharsets.UTF_8` determines how `é` is encoded into bytes.

### Exercise 2 — Overloads Actually Added in Java 10

**Question:** What are the three destination types with overloads accepting both `Charset` and `Locale`?

**Answer:** `String fileName`, `File file`, and `OutputStream os`. There is no corresponding overload accepting `Writer` together with `Charset` and `Locale`.

### Exercise 3 — Different Locales, Same Charset

Two Formatters use UTF-8—one uses `Locale.US` and one uses `Locale.GERMANY`. Both call `format("%,.2f", 1234.5)`.

**Answer:** Displayed values are `1,234.50` and `1.234,50`, respectively. Having the same charset does not force the text to be identical.

### Exercise 4 — Same Locale, Different Charsets

Two Formatters both use `Locale.US` and format the same string containing `Café`. One writes UTF-8 and one writes UTF-16LE.

**Answer:** The byte streams differ; decoding each with its matching charset yields the exact same content string. In the sample program, byte counts are 33 and 64, respectively.

### Exercise 5 — Per-Call Locale Override

~~~java
var builder = new StringBuilder();
var f = new Formatter(builder, Locale.US);
f.format(Locale.GERMANY, "%,.2f", 1234.5);
~~~

**Question:** What does `f.locale()` return?

**Answer:** Still `Locale.US`. Only that specific format call used `Locale.GERMANY`. This code should close the formatter in an appropriate scope.

### Exercise 6 — Existing File

A file already contains the line `OLD`. Code calls `new Formatter(file, UTF_8, Locale.US)`, formats the line `NEW`, and closes.

**Answer:** The constructor opens the file for writing and **truncates** existing content per contract; it does not append after `OLD`. `UTF_8` here must be `StandardCharsets.UTF_8` (or a matching Charset variable).

### Exercise 7 — Closing Responsibility

A framework passes in a response `OutputStream` that must remain usable afterwards. Code creates a Formatter on that stream and closes the Formatter.

**Answer:** Review ownership; closing Formatter may close the underlying stream too. Do not apply try-with-resources mechanically if the caller/framework must continue using the stream.

### Exercise 8 — Non-Immediate I/O Errors

`formatter.format(...)` throws no exception, yet data never arrives at the destination.

**Answer:** Check `formatter.ioException()`, flush/close, destination health, and stream ownership rules. Do not rely solely on `format` returning normally.

### Exercise 9 — Unrepresentable Encoding

You need to output `é`, yet the output charset is US-ASCII.

**Answer:** US-ASCII cannot represent `é` directly; switch to UTF-8 if permitted, or pick an encoder with a deliberate error-reporting/replacement policy. Locale cannot make that charset represent new characters.

### Exercise 10 — Does `String.format` Write Bytes?

~~~java
var text = String.format(Locale.GERMANY, "%,.2f", 1234.5);
~~~

**Answer:** Not yet. The result is a `String`; to write bytes, call `getBytes(charset)` or an I/O API taking an explicit `Charset`.

### Exercise 11 — Does `%n` Belong to Charset?

**Answer:** `%n` represents the platform line separator at the character level. Charset then encodes those characters into bytes. Locale does not choose `\r\n` vs. `\n` for a protocol.

### Exercise 12 — Formatting for Machines vs. Human Readers?

An endpoint outputs numeric data where parsers always expect a `.` decimal point. Should `Locale.getDefault()` be used?

**Answer:** No, if the protocol requires a dot. Choose a specified number format, such as a fixed locale and pattern, or use a formal serializer for that format. User locale fits **display**, not automatically **protocol** syntax.

## 20. Checklist When Reviewing a `Formatter(...,Charset,Locale)` Call

- [ ] Is the target genuinely `File`/`String fileName`/`OutputStream` rather than just `Appendable`?
- [ ] If wanting the Java 10+ overload, is the type `Charset` rather than `String` csn or `Writer`?
- [ ] Is Charset determined per format/protocol? Is `StandardCharsets.UTF_8` specified explicitly where appropriate?
- [ ] Is Locale determined per reader or file rule? Are you accidentally using the default locale?
- [ ] Are **number formatting** and **byte encoding** separated in both reasoning and tests?
- [ ] Are non-ASCII characters tested, such as Vietnamese, `é`, or emojis?
- [ ] Are both `Locale.US` and `Locale.GERMANY` tested when formatting includes grouping/decimal marks?
- [ ] Could output contain characters unrepresentable in the target charset? What is the error/replacement policy?
- [ ] Is the format string controlled and do conversions match argument types?
- [ ] If targeting a file, are you aware the constructor truncates existing files? If appending is needed, was the stream opened separately in append mode?
- [ ] Who owns the stream and who closes it? Does closing Formatter close a stream still needed elsewhere?
- [ ] Are `ioException()` and open/flush/close errors checked according to data criticality?
- [ ] If file integrity is required, is there a policy for partially written files?
- [ ] If using `format(Locale,...)`, is it clear it changes neither charset nor `Formatter.locale()`?
- [ ] If using `%n`, does it match the protocol's line-ending rules?
- [ ] If output is CSV/JSON, is a proper serializer used instead of stitching format strings?
- [ ] If formatting currency, are input precision and rounding controlled properly?
- [ ] Are you avoiding sharing a single Formatter across multiple threads without proper coordination?

## 21. Official Documentation Still Applicable

- [Java SE API — `java.util.Formatter`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): constructors taking `String`/`File`/`OutputStream` with `Charset`/`Locale` marked `Since: 10`, format rules, `format(Locale,...)`, `locale()`, `ioException()`, `flush`/`close`.
- [Java SE 10 API — `Formatter`](https://docs.oracle.com/javase/10/docs/api/java/util/Formatter.html): verify the three `Charset`/`Locale` overloads existing since Java 10.
- [Java SE API — `java.nio.charset.Charset`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/Charset.html): mapping Unicode characters and bytes along with charset encoders/decoders.
- [Java SE API — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): common charset constants.
- [Java SE API — `java.util.Locale`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): language/region and format locale selection.
- [Java SE API — `String.format`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): creates a formatted string; does not itself write bytes.
- [Java SE API — `NumberFormat`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): locale-aware and customized number formatting.
- [Java SE API — `Files.writeString` and `Files.readString`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): reading/writing strings with an explicit charset.
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400): Java 18+ default charset context, not replacing explicit charset declarations for file/protocol formats.

**Conclusion:** When creating a `Formatter` to write **bytes**, `Charset` decides **how text is encoded** while `Locale` decides **how certain data is presented**. The three overloads added in Java 10 for `String fileName`, `File`, and `OutputStream` remain supported. Use explicit charset and locale when predictable results are needed; control file truncation, stream lifecycles, I/O errors, and consumer data conventions.
