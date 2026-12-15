# Distinguishing Character Encoding from `Locale` Rules When Reading and Formatting Numbers (Java 10+)

## 1. Two Processing Layers That Must Stay Separate

When a Java system reads a number from a file, HTTP request, or other input source, there are typically **two independent problems**:

1. **`Charset` — character encoding/decoding:** converting between external **bytes** and Java character strings (`String`/`char`).
2. **`Locale` — cultural conventions when parsing/formatting numbers:** determining symbols such as the decimal separator, thousands grouping separator, and certain numeric display forms inside **character strings**.

Right path when reading:

```text
File / network bytes
       |
       | Decode using Charset, e.g., UTF-8
       v
String "1.234,56"
       |
       | Parse using Locale.GERMANY
       v
BigDecimal 1234.56
```

Right path when writing:

```text
BigDecimal 1234.56
       |
       | Format according to Locale.US
       v
String "1,234.56"
       |
       | Encode using Charset UTF-8
       v
File / network bytes
```

**Core rule:** Charset does not turn a comma into a decimal point. Locale does not turn UTF-8 bytes into Unicode characters. A UTF-8 file can hold numbers formatted for German, US, or a completely Locale-independent machine-to-machine format.

Example with the same number:

```java
var amount = new java.math.BigDecimal("1234.56");

System.out.println(
        String.format(java.util.Locale.US, "%,.2f", amount));
// 1,234.56

System.out.println(
        String.format(java.util.Locale.GERMANY, "%,.2f", amount));
// 1.234,56
```

The two strings differ in **display conventions**, while the underlying `BigDecimal` value stays unchanged.

This lesson belongs to Java 10's **Charsets in I/O** topic and only uses concepts and APIs still applied in modern Java. The standalone example uses JDK 17 or later.

## 2. Learning Objectives

After this lesson, you will be able to:

- Distinguish Charset and Locale without confusing their roles.
- Read UTF-8 text from bytes or files and then parse numbers using the right Locale.
- Display the same number in US and German formats.
- Use `NumberFormat`, `DecimalFormat`, `DecimalFormatSymbols`, and `Scanner.useLocale`.
- Understand why `Double.parseDouble` and `BigDecimal(String)` do not accept Locale-specific number syntax.
- Use `BigDecimal` for decimal numbers requiring exactness.
- Verify an entire numeric string was parsed without ignoring trailing invalid suffixes.
- Distinguish number syntax for user interfaces from machine-to-machine protocols.
- Prevent charset bugs, default-locale reliance, CSV comma conflicts, lenient parsers, and mutable formatters in multi-threaded environments.
- Write tests with explicit charset and locale so results do not vary across host machines.

## 3. What Is `Charset`?

`java.nio.charset.Charset` describes the relationship between byte sequences and Java character units. When `InputStreamReader` reads a byte stream, it uses a charset to **decode** into characters; when `OutputStreamWriter` writes characters to a byte stream, it **encodes** according to a charset.

Common charsets:

| Charset | Purpose |
| --- | --- |
| `StandardCharsets.UTF_8` | UTF-8 Unicode representation, widely used for modern files and protocols |
| `StandardCharsets.UTF_16` | Unicode representation using UTF-16 encoding |
| `StandardCharsets.ISO_8859_1` | Single-byte charset, unable to represent all Unicode characters |
| `StandardCharsets.US_ASCII` | Covers only the ASCII character subset |

Example:

```java
String text = "Số tiền: 1.234,56 €";

byte[] bytes = text.getBytes(
        java.nio.charset.StandardCharsets.UTF_8);

String restored = new String(
        bytes, java.nio.charset.StandardCharsets.UTF_8);

System.out.println(restored.equals(text)); // true
```

If **the same UTF-8 bytes** are decoded with a mismatched charset:

```java
String wrong = new String(
        bytes, java.nio.charset.StandardCharsets.ISO_8859_1);

System.out.println(wrong.equals(text)); // false
```

Accented letters or the `€` symbol can turn into garbled characters (*mojibake*). Switching to `Locale.GERMANY` or `Locale.US` afterwards **does not repair the text**, because the corruption occurred at the byte-decoding layer.

### Why Can ASCII-Only Number Examples Mislead?

Characters `0–9`, `,`, and `.` are all ASCII, so `"1.234,56"` can look intact even under different charsets. That **does not prove two charsets are equivalent**. Test with accented letters, emojis, or currency symbols to catch wrong charsets.

### `char` Differs from Byte

A Java `char` is a UTF-16 code unit, not synonymous with one UTF-8 byte. For example, emoji `🙂` takes two UTF-16 units yet four UTF-8 bytes. Charset handles byte representation, not decimal marks or numeric grouping separators.

## 4. What Is `Locale` in Number Handling?

`java.util.Locale` represents linguistic/regional characteristics used by *locale-sensitive* APIs. For numbers, rules typically involve:

- **Decimal separator:** US typically uses `.`, Germany typically uses `,`.
- **Thousands grouping separator:** US typically uses `,`, Germany typically uses `.`.
- **Currency and percentage presentation**, negative signs, or locale-specific numeral systems.
- How parsers recognize user-entered numeric strings.

Example table:

| Mathematical Value | `Locale.US` | `Locale.GERMANY` |
| --- | --- | --- |
| One thousand two hundred thirty-four point five six | `1,234.56` | `1.234,56` |
| Decimal separator | Dot `.` | Comma `,` |
| Thousands grouping separator | Comma `,` | Dot `.` |

These are **presentation/parsing rules**, not byte formats. Both strings can be stored inside a UTF-8 file.

**Never infer charset from country name.** A system in Germany can perfectly well use UTF-8; a system in the US also uses UTF-8, while still differing in number display conventions.

## 5. Direct Comparison: Charset vs. Locale

| Question | Charset | Locale |
| --- | --- | --- |
| What does it solve? | Bytes ↔ characters | Numbers ↔ regionally formatted numeric strings |
| Main types | `Charset`, `StandardCharsets` | `Locale`, `NumberFormat`, `DecimalFormat` |
| Decides what `1.234,56` means numerically? | **No** | **Yes**, per numeric rules |
| Decides how to read UTF-8 bytes? | **Yes** | **No** |
| Where is it typically configured? | `InputStreamReader`, `OutputStreamWriter`, `Files.newBufferedReader` | `NumberFormat`, `DecimalFormat`, `Scanner.useLocale` |
| When is it used? | Reading/writing files, networks, byte streams | Accepting user-entered numbers and displaying regionally |
| Alters stored numeric values? | Not directly, though mis-decoding corrupts text | Only how numbers parse/format; must choose right to avoid misreading |
| Should it be declared explicitly? | Yes, at byte/text boundaries | Yes, at regionally formatted numeric boundaries |

There is no "Charset for German commas" or "Locale for decoding UTF-8". Each configuration answers its own question.

## 6. Number-Reading Flow: From Bytes to `BigDecimal`

Suppose the source specifies:

- Bytes are encoded in UTF-8.
- Numeric fields follow German conventions.
- Data is `1.234,56`, meaning decimal value `1234.56`.

Step 1: decode:

```java
byte[] bytes = "1.234,56".getBytes(StandardCharsets.UTF_8);
String text = new String(bytes, StandardCharsets.UTF_8);
```

Step 2: parse:

```java
NumberFormat parser = NumberFormat.getNumberInstance(Locale.GERMANY);
Number number = parser.parse(text);
```

Both snippets are **illustrative code** inside a method importing `StandardCharsets`, `Locale`, `NumberFormat`, and handling `ParseException`.

What can go wrong:

- Wrong Charset → text is already corrupted upfront.
- Wrong Locale → the numeric value can be misinterpreted, fail to parse, or **partially** parse.
- Parsing succeeds yet `double` is used for exact decimal data → introduces binary rounding error risk.
- Checking only that `parse(...)` returned a `Number` without verifying remaining input → can accept invalid trailing data.

For decimal numbers needing exactness, use `DecimalFormat` with `setParseBigDecimal(true)` and full-string validation.

## 7. Formatting Numbers with `NumberFormat`

`NumberFormat` provides Locale-based factories:

```java
var amount = new java.math.BigDecimal("1234.56");

var us = java.text.NumberFormat.getNumberInstance(
        java.util.Locale.US);
var de = java.text.NumberFormat.getNumberInstance(
        java.util.Locale.GERMANY);

us.setMinimumFractionDigits(2);
us.setMaximumFractionDigits(2);
de.setMinimumFractionDigits(2);
de.setMaximumFractionDigits(2);

System.out.println(us.format(amount)); // 1,234.56
System.out.println(de.format(amount)); // 1.234,56
```

Same `BigDecimal`, different display strings.

### Other Factories

```java
NumberFormat currency =
        NumberFormat.getCurrencyInstance(Locale.GERMANY);
NumberFormat percent =
        NumberFormat.getPercentInstance(Locale.US);
```

This snippet assumes imports for `NumberFormat`/`Locale`. Currency and percentage formatters have their own rules; **never** build currency formats merely by concatenating a symbol onto a numeric string when proper internationalization is needed.

Note that currency symbols, special spaces, and locale patterns can depend on locale data/providers shipped with the JDK. In tests, hardcode literal output strings only when the environment and influencing factors are fully controlled.

## 8. `DecimalFormat` + `DecimalFormatSymbols` to Control Number Patterns

When two fractional digits and thousands grouping are needed:

```java
static DecimalFormat decimalFormat(Locale locale) {
    var symbols = DecimalFormatSymbols.getInstance(locale);
    var format = new DecimalFormat("#,##0.00", symbols);
    format.setParseBigDecimal(true);
    return format;
}
```

This is an **illustrative method** inside a class importing `DecimalFormat`, `DecimalFormatSymbols`, and `Locale`; the complete version is in Section 16.

Explanation:

- `#,##0.00` is a **technical pattern**, whose grouping/decimal syntax characters are interpreted by `DecimalFormat` per standard pattern rules.
- `DecimalFormatSymbols.getInstance(locale)` supplies display symbols for the specific locale.
- `format.setParseBigDecimal(true)` allows parsing directly into `BigDecimal`, fitting exact decimal data.
- A `DecimalFormat` is a **mutable** object and is not inherently safe if accessed concurrently by multiple threads.

```java
var amount = new BigDecimal("1234.56");

System.out.println(decimalFormat(Locale.US).format(amount));
// 1,234.56

System.out.println(decimalFormat(Locale.GERMANY).format(amount));
// 1.234,56
```

### Formatting Does Not Mutate the Original Value

The `#,##0.00` pattern may round **the output string** to two decimal places. Do not treat formatting as modifying the input `BigDecimal` itself. When business rules specify currency scale and rounding, define scale and rounding policies separately.

## 9. Parsing Numeric Strings by Locale

For German text:

```java
var parser = decimalFormat(Locale.GERMANY);
var value = (BigDecimal) parser.parse("1.234,56");

System.out.println(value.toPlainString()); // 1234.56
```

This snippet requires `throws ParseException` or an appropriate catch block. Because `decimalFormat` called `setParseBigDecimal(true)`, the parsed value has type `BigDecimal`.

### Do Not Try Random Locales Until Parsing Succeeds

A number parser can default to **lenient** input handling and consume **only a prefix**. For example, if US rules are used to parse `"1.234,56"`, do not assume an error is guaranteed rather than getting a wrong value or partial parse. Choose the Locale from **the data contract**—vendor metadata, input region, export configuration, or input field's language.

For financial data, a silently wrong value is even more dangerous than a clear exception.

## 10. Parsing the Entire String: `ParsePosition` and Validation

`NumberFormat.parse(String)` can parse a valid prefix **without checking trailing characters**. To reject fields with extra text, use `ParsePosition`.

```java
static BigDecimal parseFully(String text, Locale locale) {
    var parser = decimalFormat(locale);
    var position = new ParsePosition(0);
    Number value = parser.parse(text, position);

    if (value == null || position.getIndex() != text.length()) {
        throw new IllegalArgumentException("Invalid numeric input");
    }
    return (BigDecimal) value;
}
```

This is an illustrative method importing `BigDecimal`, `Locale`, and `ParsePosition`, included in the standalone program in Section 16.

Example:

```java
var format = NumberFormat.getNumberInstance(Locale.US);
var position = new ParsePosition(0);
Number n = format.parse("1,234.56 extra", position);

System.out.println(n.doubleValue());  // 1234.56
System.out.println(position.getIndex()); // 8
System.out.println(position.getIndex()
        == "1,234.56 extra".length()); // false
```

The parser reads the number from the front and stops before `" extra"`. If this is an API field allowed to contain only a number, the trailing suffix must be rejected.

**Limitation:** consuming the entire string **is not necessarily enough** for strict syntax validation. `DecimalFormat` can accept some non-canonical digit groupings in lenient mode; if business rules strictly constrain grouping marks, fractional digits, negative signs, spaces, currency symbols, and value ranges, add explicit validation checks. `NumberFormat` on newer Java releases offers strict parsing in certain cases, yet the Java 17+ example uses `ParsePosition` for portability and without confusing "parsed to end" with "satisfies all business syntax rules".

## 11. `Scanner.useLocale`: Parsing Numeric Tokens Separately from Character Decoding

`Scanner` lets you configure the Locale for parsing numbers:

```java
try (var scanner = new Scanner(
        new StringReader("1.234,56"))) {

    scanner.useLocale(Locale.GERMANY);
    BigDecimal amount = scanner.nextBigDecimal();

    System.out.println(amount.toPlainString()); // 1234.56
}
```

This illustrative snippet imports `Scanner`, `StringReader`, `Locale`, and `BigDecimal`.

If Scanner's source comes from **bytes**, decode properly **before** handing characters to the number parser:

```java
byte[] encoded = "1.234,56".getBytes(StandardCharsets.UTF_8);

try (var reader = new InputStreamReader(
            new ByteArrayInputStream(encoded),
            StandardCharsets.UTF_8);
     var scanner = new Scanner(reader)) {

    scanner.useLocale(Locale.GERMANY);
    System.out.println(scanner.nextBigDecimal()); // 1234.56
}
```

This snippet sits inside a method declaring `throws IOException` because closing `InputStreamReader` in `try-with-resources` can throw an exception. Relevant imports are `InputStreamReader`, `ByteArrayInputStream`, `StandardCharsets`, `Scanner`, and `Locale`.

**Two key lines:**

- `new InputStreamReader(..., UTF_8)`: bytes → characters.
- `scanner.useLocale(Locale.GERMANY)`: numeric characters → value.

Using `Scanner.useLocale` while forgetting charset **does not** fix byte decoding; using charset while forgetting Locale **does not** fix decimal separators.

### Resource Lifecycle

When Scanner closes, it may close the underlying Reader. Agree on who owns the input; if input is `System.in` or a framework-provided Reader, do not close it if the contract forbids it. The standalone example uses an internal `ByteArrayInputStream`, so closing resources there is appropriate.

## 12. `Double.parseDouble` and `BigDecimal(String)` Do Not Apply Locale

Certain number-parsing APIs use **Locale-independent** syntax:

```java
System.out.println(Double.parseDouble("1234.56")); // 1234.56
System.out.println(new BigDecimal("1234.56"));      // 1234.56

// Double.parseDouble("1.234,56"); // NumberFormatException
// new BigDecimal("1.234,56");      // NumberFormatException
```

This snippet imports `BigDecimal`. Calling `Locale.setDefault(Locale.GERMANY)` will never make the `BigDecimal(String)` constructor understand decimal commas.

Selection table:

| Goal | API to Use |
| --- | --- |
| Machine-to-machine data in fixed decimal syntax like `1234.56` | `BigDecimal(String)` or `Double.parseDouble` when appropriate |
| Numeric input following regional rules | `NumberFormat`, `DecimalFormat`, `Scanner.useLocale` |
| Numeric strings formatted for regional display | `NumberFormat.format` or `String.format(Locale, ...)` |
| File bytes needing conversion to characters | `InputStreamReader(..., Charset)`, `Files.newBufferedReader` |
| Characters needing encoding to a file | `OutputStreamWriter(..., Charset)`, `Files.newBufferedWriter` |

### Regarding JSON and Protocols

Protocols such as JSON have **their own number grammar**, never automatically adopting UI Locale separators. For instance, JSON numbers take forms like `1234.56`, never an unquoted `1.234,56`. Pick parsers and serializers matching the protocol specification rather than UI formatters.

## 13. Why Use `BigDecimal` When Decimal Exactness Is Needed?

`double` represents binary floating-point numbers and cannot accurately represent every decimal fraction such as `0.1`. When business logic adds money or needs exact decimal arithmetic under deterministic policies, `BigDecimal` fits better:

```java
BigDecimal first = new BigDecimal("0.10");
BigDecimal second = new BigDecimal("0.20");

System.out.println(first.add(second).toPlainString()); // 0.30
```

**Note:** `new BigDecimal(0.1)` can capture the binary representation imprecision of `double`. If you want an exact user-entered decimal value, parse from **text** with the right Locale, or construct from canonical strings when the protocol is standardized.

Robust pipeline:

- **Input:** decode with right charset → parse into `BigDecimal`.
- **Inside the system:** store/calculate with numbers, without keeping thousands separators as part of the value.
- **Output:** format per recipient Locale → encode per target charset.

Never compare `"1.234,56"` strings lexicographically for magnitude or add via string concatenation.

## 14. Environment Defaults Are Not a Data Contract

Some APIs have overloads that omit `Charset` or `Locale`:

```java
NumberFormat implicit = NumberFormat.getNumberInstance();
NumberFormat explicit = NumberFormat.getNumberInstance(Locale.GERMANY);
```

`implicit` depends on the applicable default Locale, which can differ across developer machines, CI, and servers; `explicit` states the numeric convention clearly.

Regarding charset: modern Java (JDK 18+ under JEP 400) uses UTF-8 as the default charset for many APIs, though standard I/O streams can have separate encoding settings. Even so, when handling specific files/protocols, **passing `StandardCharsets.UTF_8` per contract** keeps code explicit and environment-independent.

**Do not mutate global defaults to handle individual requests:**

```java
// Avoid in multi-threaded server apps just to parse one request:
// Locale.setDefault(Locale.GERMANY);
```

Mutating the default Locale affects many other places in the application. Instead, pass `Locale.GERMANY` to the parser/formatter for that request.

Likewise, never alter system default encoding just to "fix" a file with a specified charset. Fix it at the file's **decode/encode boundary**.

## 15. Writing Files, CSV, and Decimal-Convention Data

### Writing UTF-8 Text with German-Formatted Numbers

```java
BigDecimal amount = new BigDecimal("1234.56");
String localized = decimalFormat(Locale.GERMANY).format(amount);

Path path = Path.of("report.txt");

try (Writer writer = Files.newBufferedWriter(
        path, StandardCharsets.UTF_8)) {
    writer.write("Betrag: ");
    writer.write(localized);
}
```

This illustrates code inside a method with imports and `IOException` handling. Reading back as UTF-8 yields `Betrag: 1.234,56`. The file Writer encodes **already formatted** text; it does not alter decimal marks itself.

### Splitting CSV Must Follow Quoting Rules

If CSV uses commas as delimiters while German-Locale numeric fields also contain commas:

```text
id,amount
A,"1.234,56"
```

Then `String.split(",")` is insufficient to parse CSV with quotes and escapes. Use a CSV parser that understands the file structure, extract the `amount` field cleanly, and then parse that field using the protocol-specified Locale. **Charset does not resolve conflicts between field delimiters and decimal commas.**

### Differences Between Machine-Consumed File Reports and UI Display

- Files exchanged with other systems should have a **schema** and fixed number conventions.
- Reports meant for human readers may need locale-sensitive formatting.
- Both can use UTF-8.
- Never generate JSON numeric fields with `NumberFormat(Locale.GERMANY)` when the schema mandates standard JSON number syntax.

## 16. Standalone Java 17+ Program Ready to Compile and Run

Create **`CharsetLocaleNumberDemo.java`**:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStreamWriter;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;
import java.util.Scanner;

public class CharsetLocaleNumberDemo {
    static DecimalFormat decimalFormat(Locale locale) {
        var symbols = DecimalFormatSymbols.getInstance(locale);
        var format = new DecimalFormat("#,##0.00", symbols);
        format.setParseBigDecimal(true);
        return format;
    }

    static BigDecimal parseFully(String text, Locale locale) {
        var parser = decimalFormat(locale);
        var position = new ParsePosition(0);
        Number value = parser.parse(text, position);

        if (value == null || position.getIndex() != text.length()) {
            throw new IllegalArgumentException(
                    "Invalid numeric input for locale: " + locale);
        }
        return (BigDecimal) value;
    }

    static BigDecimal scannerFromUtf8(String numericText, Locale locale)
            throws IOException {
        byte[] encoded = numericText.getBytes(StandardCharsets.UTF_8);
        try (var reader = new InputStreamReader(
                    new ByteArrayInputStream(encoded),
                    StandardCharsets.UTF_8);
             var scanner = new Scanner(reader)) {

            scanner.useLocale(locale);
            return scanner.nextBigDecimal();
        }
    }

    public static void main(String[] args) throws Exception {
        var amount = new BigDecimal("1234.56");
        var usText = decimalFormat(Locale.US).format(amount);
        var deText = decimalFormat(Locale.GERMANY).format(amount);

        System.out.println("usText=" + usText);
        System.out.println("deText=" + deText);
        System.out.println("usParsed="
                + parseFully(usText, Locale.US).toPlainString());
        System.out.println("deParsed="
                + parseFully(deText, Locale.GERMANY).toPlainString());
        System.out.println("sameNumber="
                + (parseFully(usText, Locale.US).compareTo(
                        parseFully(deText, Locale.GERMANY)) == 0));

        String note = "Số tiền: " + deText + " €";
        byte[] utf8 = note.getBytes(StandardCharsets.UTF_8);
        String correctlyDecoded = new String(
                utf8, StandardCharsets.UTF_8);
        String wronglyDecoded = new String(
                utf8, StandardCharsets.ISO_8859_1);

        System.out.println("utf8RoundTrip="
                + note.equals(correctlyDecoded));
        System.out.println("wrongCharsetChanged="
                + !note.equals(wronglyDecoded));
        System.out.println("sameDecimalText="
                + correctlyDecoded.contains("1.234,56"));

        System.out.println("scannerGermany="
                + scannerFromUtf8("1.234,56",
                        Locale.GERMANY).toPlainString());
        System.out.println("scannerUS="
                + scannerFromUtf8("1,234.56",
                        Locale.US).toPlainString());

        System.out.println("doubleCanonical="
                + Double.parseDouble("1234.56"));
        try {
            Double.parseDouble("1.234,56");
        } catch (NumberFormatException expected) {
            System.out.println("doubleRejectsGermanSyntax=true");
        }

        var usParser = NumberFormat.getNumberInstance(Locale.US);
        var position = new ParsePosition(0);
        var partial = usParser.parse("1,234.56 extra", position);

        System.out.println("partialValue="
                + partial.doubleValue());
        System.out.println("partialConsumed="
                + position.getIndex());
        System.out.println("partialAtEnd="
                + (position.getIndex()
                        == "1,234.56 extra".length()));
        try {
            parseFully("1,234.56 extra", Locale.US);
        } catch (IllegalArgumentException expected) {
            System.out.println("fullParseRejectsSuffix=true");
        }

        System.out.println("stringFormatUS="
                + String.format(Locale.US, "%,.2f", amount));
        System.out.println("stringFormatDE="
                + String.format(Locale.GERMANY, "%,.2f", amount));

        var decimalSum = new BigDecimal("0.10")
                .add(new BigDecimal("0.20"));
        System.out.println("decimalSum="
                + decimalSum.toPlainString());

        var outputBytes = new ByteArrayOutputStream();
        try (var writer = new OutputStreamWriter(
                outputBytes, StandardCharsets.UTF_8)) {
            writer.write("Giá: " + deText);
        }
        String outputText = new String(
                outputBytes.toByteArray(), StandardCharsets.UTF_8);
        System.out.println("writerRoundTrip="
                + outputText.equals("Giá: 1.234,56"));
    }
}
```

Compile with JDK 17 or later:

```bash
javac --release 17 -encoding UTF-8 CharsetLocaleNumberDemo.java
java CharsetLocaleNumberDemo
```

**Exact stdout:**

```text
usText=1,234.56
deText=1.234,56
usParsed=1234.56
deParsed=1234.56
sameNumber=true
utf8RoundTrip=true
wrongCharsetChanged=true
sameDecimalText=true
scannerGermany=1234.56
scannerUS=1234.56
doubleCanonical=1234.56
doubleRejectsGermanSyntax=true
partialValue=1234.56
partialConsumed=8
partialAtEnd=false
fullParseRejectsSuffix=true
stringFormatUS=1,234.56
stringFormatDE=1.234,56
decimalSum=0.30
writerRoundTrip=true
```

### Result Analysis

1. `usText` and `deText` share the value `1234.56` yet differ in decimal and grouping separators.
2. `parseFully` uses the respective Locale to turn both strings into equal `BigDecimal` values.
3. `utf8RoundTrip=true` verifies matching encode/decode; `wrongCharsetChanged=true` shows the impact of a wrong charset.
4. `scannerGermany` and `scannerUS` both parse numbers accurately after using a UTF-8 Reader and matching Locale.
5. `Double.parseDouble` only accepts the API-specified canonical syntax, not German decimal commas.
6. The `NumberFormat` parser consumes `8` characters of `"1,234.56 extra"`, leaving the suffix. `parseFully` rejects the suffix.
7. `String.format` produces locale-formatted numeric strings, while `BigDecimal` computes `0.10 + 0.20 = 0.30` with exact decimal precision.
8. `writerRoundTrip=true` confirms you can format a number in German style, encode the text to UTF-8, and read it back intact.

The example avoids the default charset, never mutates global Locale, does not print currency output dependent on CLDR/providers, and requires no external files.

## 17. Common Mistakes and Fixes

### Mistake A: "Switching to UTF-8 will turn `1,234.56` into `1.234,56`"

No. UTF-8 is a character encoding, not a number formatter.

**Fix:** use `NumberFormat`/`DecimalFormat` with the desired Locale, and then encode with UTF-8.

### Mistake B: "Locale will fix a string decoded with the wrong charset"

If UTF-8 bytes were mis-decoded, Vietnamese letters are already corrupted. Locale does not re-decode bytes.

**Fix:** use the exact Charset when creating the Reader or decoding bytes.

### Mistake C: Calling `Double.parseDouble("1.234,56")`

This API does not accept localized decimal comma syntax.

**Fix:** use a locale-aware parser for localized input, or use standardized machine-to-machine `.` numbers.

### Mistake D: Choosing the wrong Locale while the parser still returns a Number

A lenient parser can parse a leading prefix and discard the rest, or misread grouping separators.

**Fix:** confirm the source Locale, check full consumption with `ParsePosition`, and apply domain validation.

### Mistake E: Mixing numeric values with display strings

Never use `"1.234,56"` as a calculation object. **Fix:** parse into `BigDecimal`, store numbers, format to strings at display time.

### Mistake F: Using `new BigDecimal(0.1)` for monetary prices

`double` can hold binary representation inaccuracies. **Fix:** use `new BigDecimal("0.1")` or parse `BigDecimal` from text.

### Mistake G: Using `Locale.getDefault()` in APIs with international input

Servers, CI, and developer machines can have differing locales; requests from different countries differ too.

**Fix:** pass Locale from the request contract or use a fixed locale-independent protocol format.

### Mistake H: Splitting CSV manually on commas

Commas can appear inside quoted fields, including German numbers. **Fix:** use a CSV parser and then parse each field according to numeric conventions.

### Mistake I: Sharing a mutable `DecimalFormat` across threads

`NumberFormat` and `DecimalFormat` are generally not synchronized. **Fix:** give each task its own formatter instance or synchronize access if sharing is truly needed.

### Mistake J: Thinking a two-decimal formatter rounds the original `BigDecimal`

A format pattern can round **the output string**, without mutating the source object. **Fix:** separate calculation policy from presentation policy.

### Mistake K: Testing currency symbols/spacing without accounting for locale data differences

Locale providers and JDK versions can vary spacing/symbol details. **Fix:** assert according to the chosen contract without assuming every JDK emits identical symbols.

### Mistake L: Calling `Locale.setDefault(...)` when handling concurrent requests

That is application-wide mutable state, causing unpredictable behavior in multi-threaded systems.

**Fix:** pass the per-request Locale directly to parsers/formatters.

## 18. Implementation Checklist

Before reading or writing localized numbers:

1. **What is the byte source?** File, network, console, or an already decoded String?
2. **Where is Charset declared?** UTF-8 or a partner-provided encoding?
3. **Is the text already accurate?** Check accented/non-ASCII characters to catch mojibake.
4. **What are the numeric rules?** US, German, or fixed protocol number syntax?
5. **Are there currency symbols, percentages, units, or grouping marks?**
6. **Is exact decimal precision required?** If so, prefer `BigDecimal`.
7. **Is the whole string checked during parsing?** `ParsePosition` catches trailing suffixes.
8. **Are strict/domain syntax checks in place?** Whitespace, negative signs, grouping, scale, value bounds.
9. **Is UI formatting separated from storage/API data?**
10. **Are both Charset and Locale configured explicitly?** Avoid relying on defaults.
11. **If using Scanner over a byte stream, did the Reader decode properly?**
12. **Are parsers/formatters ever shared across threads?**
13. **If exporting CSV, are quoted fields parsed properly?**
14. **If CI runs under a different locale, do tests still pass?**
15. **When formatting numbers and writing to a file, does Writer's charset match the file contract?**

## 19. Exercises and Answers

**Question 1.** Does UTF-8 decide the decimal separator of a numeric string?

**Question 2.** Does `Locale.GERMANY` automatically read UTF-8 bytes from a file properly?

**Question 3.** How is `1234.56` typically formatted differently in the US vs. Germany?

**Question 4.** If a UTF-8 file was read with the wrong charset, will changing Locale restore accented characters?

**Question 5.** Does `Double.parseDouble("1.234,56")` accept German syntax?

**Question 6.** When should `Scanner.useLocale(Locale.GERMANY)` be paired with `InputStreamReader(..., UTF_8)`?

**Question 7.** Why is `NumberFormat.parse(...)` returning a Number not enough to prove the entire input is valid?

**Question 8.** Does `ParsePosition` reaching the end of the string guarantee grouping/scale satisfy every business rule?

**Question 9.** Should you store `"1.234,56"` or `BigDecimal("1234.56")` for calculations?

**Question 10.** What risk can `new BigDecimal(0.1)` introduce?

**Question 11.** Why shouldn't a CSV file containing `"1.234,56"` be split with `String.split(",")`?

**Question 12.** Can you write a UTF-8 file containing numbers formatted for both US and Germany?

**Question 13.** Why pass Locale explicitly to `NumberFormat` on a multi-language server?

**Question 14.** Should a mutable `DecimalFormat` be reused across multiple threads?

**Answers:**

1. No; charset only governs byte/character representation.
2. No; the matching Charset must be chosen when decoding.
3. US: `1,234.56`; Germany: `1.234,56`.
4. No; bytes must be decoded again properly from the original bytes.
5. No; `Double.parseDouble` does not use Locale comma rules.
6. When the source data is UTF-8 bytes while numeric syntax is German; the two settings have separate jobs.
7. Because the parser may consume only a valid prefix and stop before a suffix.
8. Not yet; add strict validation if the domain requires it.
9. Store `BigDecimal`; format strings at display boundaries.
10. It can inherit binary floating-point inaccuracy from `double`.
11. Because commas can sit inside CSV quoted fields.
12. Yes; Charset and Locale are two independent layers.
13. Avoids depending on server locale or mutating global defaults.
14. Not without synchronization; prefer per-call instances or appropriate concurrency design.

## 20. Summary and Still-Applicable Sources

- **Charset:** bytes ↔ characters. **Locale:** regional rules for numbers ↔ strings.
- Correct reading: **decode with explicit charset → parse with matching Locale**.
- Correct writing: **format with Locale → encode with destination charset**.
- `NumberFormat`/`DecimalFormat`/`Scanner.useLocale` handle localized numeric strings.
- `Double.parseDouble` and `BigDecimal(String)` do not apply regional decimal marks.
- Use `BigDecimal` for decimal precision and validation to avoid partial parses.
- Never rely on default locale/charset, never share mutable formatters across threads, and never manually split CSV containing quotes.
- All these techniques remain applicable in modern Java; use Java 17+ for the sample programs.

Official documentation:

1. [Java SE 27 — Charset](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/Charset.html): relationship between bytes and Java characters.
2. [Java SE 27 — Locale](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html): locale-sensitive APIs, including number representation.
3. [Java SE 26 — NumberFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/NumberFormat.html): Locale-based number formatting/parsing, ParsePosition, and synchronization.
4. [Java SE 26 — DecimalFormat](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/text/DecimalFormat.html): number patterns, DecimalFormatSymbols, and BigDecimal parsing.
5. [Java SE 26 — Scanner.useLocale](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Scanner.html#useLocale(java.util.Locale)): locale when parsing numbers with Scanner.
6. [Java SE 27 — StandardCharsets](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 and standard charsets.
7. [OpenJDK — JEP 400](https://openjdk.org/jeps/400): default UTF-8 in modern Java and why Charset should still be specified explicitly.
