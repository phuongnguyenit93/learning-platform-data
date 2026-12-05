# Locale and Radix Settings for Number Parsing

## 1. Two Different Settings When Reading Numbers

`Scanner` can parse numbers according to regional conventions and according to number bases. These are two independent concepts:

- **Locale** determines how decimal separators, grouping separators, and certain regional numeric conventions are recognized.
- **Radix** determines how digits of integers are interpreted, such as base 2, 8, 10, or 16.

For example, a German-style decimal string may use dots for grouping and a comma as the decimal separator: `1.234,56`. A base-16 integer may be written as `7F`. Locale does not turn an integer into base 16; radix does not change a decimal comma into a dot.

`Scanner` belongs to package `java.util`, was introduced in Java 5, and remains useful for reading tokens from strings, character streams, or interactive input. This lesson focuses on the number-parsing APIs that remain usable in modern Java.

Short code snippets focus on the operation being illustrated. When assembling a complete Java class, add imports for the types used, typically `java.util.Scanner`, `java.util.Locale`, `java.math.BigDecimal`, and `java.math.BigInteger`.

## 2. Locale Affects How Numbers Are Recognized

Locale describes formatting conventions by language and region. For numbers, common differences are:

| Convention | Locale.US | Locale.GERMANY |
| --- | --- | --- |
| Decimal separator | ` . ` | ` , ` |
| Grouping separator | ` , ` | ` . ` |
| Number example | `1,234.56` | `1.234,56` |

For an input source using German conventions, Scanner must be configured with `useLocale(Locale.GERMANY)` before checking or reading numeric tokens.

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,56");
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
System.out.println(amount); // Giá trị thập phân 1234.56
~~~

If locale is omitted, the same string may not be recognized as intended by the data source. Do not manually replace commas and dots with string operations unless you know the exact input convention.

## 3. Configuring and Inspecting the Current Locale

Use `useLocale(Locale)` to set Scanner's locale. Use `locale()` to read the current setting.

~~~java
Scanner scanner = new Scanner("12.345,67");
scanner.useLocale(Locale.GERMANY);

Locale current = scanner.locale();
BigDecimal value = scanner.nextBigDecimal();
~~~

Scanner's initial locale is based on the JVM environment's default formatting locale at initialization time. This default can differ between development machines, servers, and production environments.

For data coming from a source with an explicit contract, set the locale explicitly instead of relying on the default locale. Do not change the JVM-wide default locale just to parse a single input; doing so can affect other parts of the application.

`useLocale` returns Scanner itself, so configuration can be chained with other operations. Locale only adjusts how numbers are parsed; it does not change the delimiter or how Scanner splits tokens.

## 4. Parsing Decimal Numbers by Locale

Methods such as `nextDouble()`, `nextFloat()`, and `nextBigDecimal()` use the current locale to recognize decimal and grouping separators.

~~~java
String input = "1.234,50 0,125";
Scanner scanner = new Scanner(input);
scanner.useLocale(Locale.GERMANY);

double first = scanner.nextDouble();
BigDecimal second = scanner.nextBigDecimal();
~~~

In the example:

- The first token is read as a double using German conventions.
- The second token is read as a BigDecimal with the corresponding decimal value.
- Scanner does not reset locale after each token; all subsequent numeric operations use the configured locale until changed again.

For money or data requiring exact decimals, prefer `nextBigDecimal()` over `nextDouble()`. Double uses binary floating-point representation, so many decimal fractions are not represented exactly.

## 5. Grouping and Decimal Separators Must Match the Data Source

Example representing the same value under different locales:

~~~java
Scanner us = new Scanner("1,234.56");
us.useLocale(Locale.US);
BigDecimal usValue = us.nextBigDecimal();

Scanner germany = new Scanner("1.234,56");
germany.useLocale(Locale.GERMANY);
BigDecimal germanValue = germany.nextBigDecimal();
~~~

Both values have the same numeric value after parsing, even though the source strings differ.

Do not apply a locale to data using different conventions. For example, the string `1,234.56` is written in US style; if read as German style, dots/commas have different meanings and the token may be invalid.

Agree on the locale between the system producing data and the system reading data. For user-entered files, locale should be chosen based on user context or a published file format.

## 6. Locale and Radix Are Two Independent Settings

Scanner provides `useLocale(Locale)` and `useRadix(int)`. Both can be configured on the same Scanner:

~~~java
Scanner scanner = new Scanner("1.234,56 7f");
scanner.useLocale(Locale.GERMANY);
scanner.useRadix(16);

BigDecimal decimal = scanner.nextBigDecimal();
int integer = scanner.nextInt();
~~~

The first token is read as a decimal number under the German locale. The second token is read as a base-16 integer under the current radix.

Radix only applies to integer-parsing methods that use the default radix, such as `nextInt()`, `nextLong()`, and `nextBigInteger()`. It does not turn `nextDouble()` or `nextBigDecimal()` into base-16 floating-point parsing.

Conversely, locale does not change the integer base. Configure both properly when the data source contains multiple kinds of numbers.

## 7. Default Radix and Valid Range

Radix is the base of an integer representation. By default, Scanner uses base 10. It can be changed with `useRadix(int)`.

Valid radices lie in the range from `Character.MIN_RADIX` to `Character.MAX_RADIX`, i.e., 2 through 36:

| Radix | System name | Typical digits |
| --- | --- | --- |
| 2 | Binary | 0–1 |
| 8 | Octal | 0–7 |
| 10 | Decimal | 0–9 |
| 16 | Hexadecimal | 0–9, A–F |
| 36 | Base 36 | 0–9, A–Z |

~~~java
Scanner scanner = new Scanner("1010 17 2A");
scanner.useRadix(16);

int first = scanner.nextInt();  // 0x1010
int second = scanner.nextInt(); // 0x17
int third = scanner.nextInt();  // 0x2A
~~~

If a radix less than 2 or greater than 36 is passed to `useRadix`, Scanner throws `IllegalArgumentException`. You can call `radix()` to inspect the current default radix.

## 8. useRadix and Overloads Accepting an Explicit Radix

There are two ways to specify the base:

- `useRadix(radix)`: sets the default radix for subsequent integer parsing calls.
- `nextInt(radix)`, `nextLong(radix)`, `nextBigInteger(radix)`: specifies the radix for one specific read.

~~~java
Scanner scanner = new Scanner("FF 100 101");

int hex = scanner.nextInt(16);
int decimal = scanner.nextInt(); // Dùng radix mặc định 10
int binary = scanner.nextInt(2);
~~~

The `nextInt(16)` overload does not alter Scanner's default radix. Therefore, the next token is still read under the default radix if parameterless `nextInt()` is called.

Use the explicit overload when each field has its own number base. Use `useRadix` when an entire stream of integer tokens follows the same base.

## 9. Checking the Current Radix and Next Token

`radix()` returns the current default radix. `hasNextInt()` and `hasNextLong()` check the next token against the current radix.

~~~java
Scanner scanner = new Scanner("7F 80");
scanner.useRadix(16);

System.out.println(scanner.radix());       // 16
System.out.println(scanner.hasNextInt());  // true
int value = scanner.nextInt();             // 127
~~~

You can pass a specific radix to check methods:

~~~java
Scanner scanner = new Scanner("1010");

boolean binary = scanner.hasNextInt(2);
int value = scanner.nextInt(2); // 10
~~~

`hasNext...` methods only check the next token without consuming it. If they return false, the token remains in the input. Use this to pick a processing branch or read the invalid token in a controlled manner.

## 10. Reading BigInteger by Number Base

For integers larger than the range of long, use `nextBigInteger()` or the overload accepting a radix:

~~~java
import java.math.BigInteger;
import java.util.Scanner;

Scanner scanner = new Scanner("FFFFFFFFFFFFFFFF");
BigInteger value = scanner.nextBigInteger(16);
~~~

`BigInteger` is not limited to 32 or 64 bits like int and long. This is an appropriate choice when reading large integers from files, protocols, or computational data.

If a default radix is needed for many tokens, call `useRadix(16)` and then use `nextBigInteger()`. If each token has a different radix, pass the radix directly to each read.

Do not confuse base-16 integers with strings carrying a `0x` prefix. If the source format has a prefix, define the token contract and strip/validate the prefix explicitly before calling the appropriate parsing method; do not assume every prefix format is accepted by Scanner.

## 11. Radix Does Not Apply to BigDecimal and Floating-Point Numbers

`BigDecimal` represents decimal numbers and has no radix parameter in the Scanner API. `nextBigDecimal()` uses decimal number rules under the current locale.

~~~java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Scanner;

Scanner scanner = new Scanner("1.234,50");
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
~~~

Even if Scanner currently has radix 16, `nextBigDecimal()` still parses decimal numbers. Do not interpret token `FF` as a base-16 BigDecimal by calling `nextBigDecimal()`.

If you need to convert a base-16 integer to BigDecimal, read it as a BigInteger in radix 16 first and then convert according to business requirements:

~~~java
BigInteger integer = new BigInteger("FF", 16);
BigDecimal decimal = new BigDecimal(integer);
~~~

These are two distinct steps: parse the integer by radix, then convert the numeric value to BigDecimal.

## 12. Combining Locale and Radix in One Input Stream

An input may contain fields following different rules. For example, a configuration file has a localized currency amount and a hexadecimal bitmask code.

~~~java
String input = "1.234,50 FF 1010";
Scanner scanner = new Scanner(input);
scanner.useLocale(Locale.GERMANY);

BigDecimal amount = scanner.nextBigDecimal();
int flags = scanner.nextInt(16);
int binaryValue = scanner.nextInt(2);
~~~

Here:

- `amount` uses a decimal comma under the German locale.
- `flags` is read in explicit radix 16.
- `binaryValue` is read in explicit radix 2.

There is no need to change locale when switching from decimal to integer radix. However, delimiters and field order must be clearly defined. If the input has complex structure, read line by line and parse each field per the schema rather than relying on a sequence of tokens without a contract.

## 13. Pre-Checking with hasNext and Handling Invalid Tokens

If `nextInt()` is called when the token cannot be parsed in the current radix, Scanner throws `InputMismatchException`. The invalid token remains at the front of the input; if `nextInt()` is repeated without consuming the token, the program can loop infinitely.

~~~java
Scanner scanner = new Scanner("10 xyz 20");

while (scanner.hasNext()) {
    if (scanner.hasNextInt()) {
        int value = scanner.nextInt();
        process(value);
    } else {
        String invalidToken = scanner.next();
        reportInvalid(invalidToken);
    }
}
~~~

With a specific radix:

~~~java
if (scanner.hasNextInt(16)) {
    int value = scanner.nextInt(16);
} else {
    String invalid = scanner.next();
}
~~~

Check with `hasNextInt(radix)` and read with `nextInt(radix)` using the same radix. Do not check in base 10 and then read in base 16 because the check result no longer matches the consuming operation.

## 14. Locale Mismatch and Parsing Errors

When a token does not follow the current locale, `hasNextDouble()` or `hasNextBigDecimal()` may return false; the corresponding `next...` method may throw `InputMismatchException`.

~~~java
Scanner scanner = new Scanner("1,234.56");
scanner.useLocale(Locale.GERMANY);

if (scanner.hasNextBigDecimal()) {
    BigDecimal value = scanner.nextBigDecimal();
} else {
    String invalid = scanner.next();
    System.out.println("Token không đúng locale: " + invalid);
}
~~~

Do not automatically try multiple locales one after another and accept the first one that parses if the data carries no metadata. One string can be valid under multiple conventions while representing different values.

The data source should declare its locale or schema. Without that information, ask the user to select the format or reject ambiguous tokens instead of guessing.

## 15. Delimiters and Token Boundaries

Locale and radix do not change how Scanner splits tokens. By default, Scanner uses whitespace as its delimiter; it can be changed with `useDelimiter(Pattern)` when the input format requires a different separator.

~~~java
Scanner scanner = new Scanner("10;20;30");
scanner.useDelimiter(";");

while (scanner.hasNextInt()) {
    int value = scanner.nextInt();
    process(value);
}
~~~

When reading numbers by locale, the delimiter must not accidentally conflict with grouping or decimal separators. For example, if a comma is the locale's decimal separator, do not use a comma both as delimiter and as part of numeric tokens.

A common mistake when combining `nextInt()` and `nextLine()` is that `nextInt()` only consumes the numeric token, while the rest of the line (including the newline) remains in input. The next `nextLine()` call may only read the empty remainder of that line. If you need to read whole lines, consume the remainder intentionally or read lines first and create a Scanner for each line.

## 16. Explicit Locale for Stable Data

For user input, locale should match the user's region or format choice. For files or machine-readable protocols, conventions should be stable and clearly documented.

Principles:

- Do not rely on the server's default locale for data exchanged between systems.
- Set an explicit locale when the source format uses a specific convention.
- Do not manually replace grouping/decimal separators without parsing per schema.
- Do not accept ambiguous tokens by trying arbitrary locales.
- For canonical decimal protocols, specify the decimal point, whether grouping is allowed, and how whitespace is handled.

If a protocol requires decimals with a dot and no grouping, you can read the token and validate canonical grammar before constructing BigDecimal from the string. Scanner is a convenient tokenization and parsing tool; it does not replace a validator for a strictly specified syntax protocol.

## 17. Charset and Input Source Lifecycle

Scanner can read from String, Readable, InputStream, File, or Path. When reading bytes from a file/network, specify the charset to decode text consistently. In newer code, you can create a Reader with an explicit charset and pass it into Scanner.

~~~java
import java.io.BufferedReader;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.Scanner;

Path path = Path.of("numbers.txt");

try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8);
     Scanner scanner = new Scanner(reader)) {
    scanner.useLocale(Locale.GERMANY);

    while (scanner.hasNextBigDecimal()) {
        BigDecimal value = scanner.nextBigDecimal();
        process(value);
    }
}
~~~

The example uses `Path.of`, which requires Java 11+. If a module must run on an older JDK, accept Path from the caller or use the Path-creation API of that version; the Scanner reading code stays the same. For byte data, avoid relying on the platform's default charset.

Closing Scanner closes the underlying source if that source is closeable. Use try-with-resources for files/readers owned by the method. For application-wide shared `System.in`, do not close Scanner prematurely if other parts still need to read the console.

## 18. Scanner Is Not Automatically Safe When Shared Across Threads

Scanner is not designed to be used concurrently by multiple threads without external synchronization. If two threads simultaneously call `nextInt()`, `next()`, or change locale/radix on the same instance, they can race to consume tokens or observe unexpected configurations.

Best practices:

- Use one Scanner for one input-reading thread.
- Do not share the same Scanner among multiple workers.
- If sharing is unavoidable, synchronize the entire sequence of reading and configuration changes under the same lock.
- Split input into independent data items and send them to workers via a queue if parallel processing is needed.

Locale and radix are mutable settings of Scanner. Do not change them between reads while another thread is using the same instance.

## 19. Common Mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Using default locale for fixed-format files | Same file parses differently across environments | Call useLocale with the specified locale |
| Confusing locale with radix | Misreading decimal separator or integer base | Configure locale and radix independently |
| Using radix 16 for nextBigDecimal | Misunderstanding API; BigDecimal is still decimal | Read BigInteger by radix then convert |
| Calling nextInt() on a token with wrong radix | InputMismatchException | Use proper hasNextInt(radix) or nextInt(radix) |
| Checking one radix then reading another | Check no longer matches the read operation | Use the same radix for hasNext and next |
| Not consuming bad token after hasNext false | Loop may get stuck on the same token | Read next() to report error or skip token |
| Manually replacing commas with dots | May alter grouping/decimal meaning | Parse according to source locale/schema |
| Thinking useRadix affects floating point | Floating-point parsing behaves unexpectedly | Radix only applies to integer parsing |
| Using double for money requiring exactness | Binary representation inaccuracy | Use nextBigDecimal |
| Sharing one Scanner across multiple threads | Competing token consumption, unexpected config changes | One Scanner per reader or external lock |
| Closing Scanner wrapping System.in too early | Closes shared console source | Manage source lifecycle at application level |
| Using a delimiter that conflicts with decimal/grouping | Tokens split wrongly | Choose delimiter matching schema |

## 20. Practice Exercises

**Exercise 1 — US and German Locales.** Create two Scanners reading `1,234.56` and `1.234,56`. Set Locale.US and Locale.GERMANY respectively, read with nextBigDecimal, and compare the numeric results.

**Exercise 2 — Locale Mismatch.** Read a token under a mismatched locale. Use hasNextBigDecimal to detect it, consume the bad token with next, and explain why random locales should not be tried.

**Exercise 3 — Default Radix.** Set useRadix(16), read multiple integer tokens, and check radix(). Then read one token with nextInt(2) to demonstrate the explicit overload does not change the default radix.

**Exercise 4 — Number Bases.** Read the string `1010` sequentially in radix 2, 8, 10, and 16. Record the numeric values and explain why the same token yields different results.

**Exercise 5 — BigInteger.** Read a very large base-16 integer with nextBigInteger(16), convert to BigDecimal, and verify no digits are lost.

**Exercise 6 — hasNext and Bad Tokens.** Write a loop processing input containing both valid numbers and text tokens. Ensure bad tokens are consumed so the loop does not spin infinitely.

**Exercise 7 — Canonical Decimal.** Define a grammar for decimals using a dot and no grouping. Read each token, validate the grammar, then construct BigDecimal from the string. Compare with relying on the default locale.

**Exercise 8 — Input Lifecycle.** Read a UTF-8 file using BufferedReader and Scanner inside try-with-resources. Explain why a shared Scanner wrapping System.in should not be closed in a utility method.

## 21. Key Takeaways

- Locale specifies decimal separators, grouping separators, and regional number recognition; radix specifies the number base for integers.
- Use `useLocale(Locale)` to set locale and `locale()` to inspect configuration; avoid relying on the default locale for fixed-contract data.
- Use `useRadix(int)` to set the default radix; valid range is 2 through 36 and the default is 10.
- `nextInt(radix)`, `nextLong(radix)`, and `nextBigInteger(radix)` let you choose a separate base per read.
- `hasNextInt(radix)` must use the same radix as the corresponding read operation; invalid tokens remain in input until consumed.
- Radix does not apply to `nextDouble()` or `nextBigDecimal()`; BigDecimal remains decimal under the locale.
- Use BigDecimal when exact decimal values must be preserved; separate parsing from business calculation and rounding rules.
- Locale and radix do not alter the delimiter; design token boundaries so they do not conflict with decimal/grouping characters.
- Scanner is not safe when shared across multiple threads without synchronization; prefer one Scanner per reading thread.
- Choose an explicit charset for byte sources and manage Scanner/Reader lifecycle according to ownership; do not close shared System.in prematurely.
