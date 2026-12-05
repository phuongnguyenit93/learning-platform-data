# Formattable and Custom Object Formatting

## 1. When is it necessary to customize how an object is formatted?

`toString()` usually provides a useful default representation for debugging, but a data type sometimes needs multiple display forms depending on context:

- A compact form for logs or console tables.
- A full form for inspection during operations.
- An uppercase form for headings or display codes.
- A fixed-width form for aligning columns.
- A truncated form to limit the length of a line.

Java provides `java.util.Formattable` so a class can decide its own representation when formatted using `Formatter`, `String.format()`, or `printf()`. This interface was introduced in Java 5 and remains a current standard API.

The key point is that `Formattable` customizes the behavior of the `%s` and `%S` conversions. It does not change the object's `toString()`, nor does it turn every conversion such as `%d` or `%f` into a custom conversion.

This lesson belongs to the **Formatter and printf** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations still used in modern Java, including `Formatter`, `printf`, `Formattable`, and related standard APIs. The content focuses on the `formatTo` contract, flags, width, precision, locale, and building value objects with clear representations.

## 2. How does Formattable connect with Formatter?

A class wanting to customize `%s` needs to implement `Formattable` and define the method:

```java
void formatTo(
        Formatter formatter,
        int flags,
        int width,
        int precision
);
```

When `Formatter` processes `%s` or `%S` with an object implementing `Formattable`, it calls `formatTo()` and passes formatting information so the object itself produces the content.

Meaning of the four parameters:

| Parameter | Meaning |
| --- | --- |
| `formatter` | The Formatter performing the operation; used to write results to the right destination and access locale |
| `flags` | Set of formatting flags such as left-justify, uppercase, and alternate form |
| `width` | Minimum width; a negative value indicates unspecified |
| `precision` | Maximum precision; a negative value indicates unspecified |

`formatTo()` is responsible for applying these parameters. In particular, `width` is a minimum width rather than a string truncation limit; `precision` is the content length limit per the formatting contract.

### 2.1. Conversions %s and %S

- `%s` requests a string representation.
- `%S` also requests a string representation but sets the uppercase flag.
- If the argument implements `Formattable`, Formatter calls `formatTo()`.
- If the argument does not implement `Formattable`, Formatter uses normal string conversion rules.

Example:

```java
System.out.printf("endpoint=%s%n", endpoint);
System.out.printf("endpoint=%S%n", endpoint);
```

In the second call, `FormattableFlags.UPPERCASE` is passed to `formatTo()`. The class decides how to apply this flag to its content.

### 2.2. toString() still serves its own purpose

Do not turn `toString()` into a complex duplicate of every formatting style. `toString()` is the object's default representation; `Formattable` provides representations based on the format string chosen by the caller.

For example, an endpoint can have:

- A short `toString()` for debugging.
- `%s` displaying host, port, and state.
- `%#s` displaying a full form with type name and field labels.
- `%S` displaying an uppercase form.
- `%-.24s` displaying at most 24 characters and left-aligned in a column.

As a result, a value object can support multiple contexts without creating a slew of methods like `toShortString()`, `toUpperString()`, or `toDebugString()`.

## 3. Three important FormattableFlags

`FormattableFlags` defines three standard flags. These are bitmask constants, so they must be checked using a bitwise AND operation.

| Flag | Corresponding format flag | Meaning |
| --- | --- | --- |
| `LEFT_JUSTIFY` | `-` | Left-align within width; if absent, right-align |
| `UPPERCASE` | `%S` | Request uppercase representation per locale |
| `ALTERNATE` | `#` | Request alternate representation defined by the class |

Checking properly:

```java
boolean left =
        (flags & FormattableFlags.LEFT_JUSTIFY) != 0;

boolean uppercase =
        (flags & FormattableFlags.UPPERCASE) != 0;

boolean alternate =
        (flags & FormattableFlags.ALTERNATE) != 0;
```

Do not compare the entire `flags` value against a single constant. Multiple flags can appear simultaneously, for example `%-#48.32S` combines left-justify, alternate form, width 48, precision 32, and uppercase.

### 3.1. LEFT_JUSTIFY

With format `%-20s`, content is left-aligned in a field at least 20 characters wide. If the string is shorter than width, the remainder is padded with spaces on the right.

Without `-`, padding sits on the left.

### 3.2. UPPERCASE

`%S` requests an uppercase representation. `Formattable` should use the locale from `formatter.locale()` when converting to uppercase. If no locale was specified, the default locale can be used to match Formatter's usual formatting behavior.

Do not call no-arg `toUpperCase()` if consistent behavior is needed, because that overload depends on the JVM's default locale. For output meant for protocols or machine-readable formats, callers should specify a fixed locale.

### 3.3. ALTERNATE

The `#` flag requests the class to provide an alternate representation. The exact meaning depends on the data type.

Example:

- Normal form: `api.example.test:8443 (READY)`.
- Alternate form: `ServiceEndpoint[host=api.example.test, port=8443, state=READY]`.

The alternate form is useful when debugging or when extra field labels are needed. Do not use `#` to alter data semantics or expose sensitive information.

## 4. Width and precision must be handled separately

These two parameters have different roles:

- **Width:** minimum width of the formatted result.
- **Precision:** maximum length of the content per `%s` rules.

Example with content `cache-node-01`:

| Format | Meaning |
| --- | --- |
| `%s` | Print in full |
| `%20s` | Minimum width 20, right-aligned |
| `%-20s` | Minimum width 20, left-aligned |
| `%.8s` | At most 8 characters |
| `%20.8s` | At most 8 characters, right-aligned in width 20 |
| `%-20.8s` | At most 8 characters, left-aligned in width 20 |

If content is longer than width, Formatter does not auto-truncate because width is only a minimum. If precision is specified, `Formattable` needs to limit content according to precision.

### 4.1. Common processing order

An easy-to-understand implementation can follow this sequence:

1. Choose normal or alternate form.
2. Apply uppercase if requested.
3. Truncate content according to precision if precision is non-negative.
4. Calculate padding based on width.
5. Pad on the left or right according to `LEFT_JUSTIFY`.
6. Write the resulting string to formatter.

Apply precision before padding so width describes the display region after content has been shortened.

### 4.2. Note on Unicode when truncating strings

`String.length()` counts UTF-16 (`char`) units, not the number of Unicode code points visible to readers. If truncated right in the middle of a surrogate pair, the result may contain half of a supplementary character.

For value objects that may contain characters outside the BMP, avoid cutting between a high surrogate and a low surrogate. The example below handles that case while remaining compatible with Java 5.

## 5. Complete example: ServiceEndpoint implementing Formattable

We create an immutable value object representing a service endpoint. Normal form displays compactly; alternate form displays full field labels.

Create file `ServiceEndpoint.java`:

```java
import java.util.Formattable;
import java.util.FormattableFlags;
import java.util.Formatter;
import java.util.Locale;

public final class ServiceEndpoint implements Formattable {

    private final String host;
    private final int port;
    private final String state;

    public ServiceEndpoint(String host, int port, String state) {
        if (host == null) {
            throw new NullPointerException("host");
        }
        if (state == null) {
            throw new NullPointerException("state");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }

        this.host = host;
        this.port = port;
        this.state = state;
    }

    public void formatTo(
            Formatter formatter,
            int flags,
            int width,
            int precision) {

        boolean leftJustify =
                (flags & FormattableFlags.LEFT_JUSTIFY) != 0;
        boolean uppercase =
                (flags & FormattableFlags.UPPERCASE) != 0;
        boolean alternate =
                (flags & FormattableFlags.ALTERNATE) != 0;

        String text;
        if (alternate) {
            text = "ServiceEndpoint[host=" + host
                    + ", port=" + port
                    + ", state=" + state + "]";
        } else {
            text = host + ":" + port + " (" + state + ")";
        }

        if (uppercase) {
            Locale locale = formatter.locale();
            if (locale == null) {
                locale = Locale.getDefault();
            }
            text = text.toUpperCase(locale);
        }

        if (precision >= 0 && text.length() > precision) {
            text = truncateWithoutSplittingSurrogate(text, precision);
        }

        int padding = width > text.length()
                ? width - text.length()
                : 0;

        StringBuilder output = new StringBuilder();

        if (!leftJustify) {
            appendSpaces(output, padding);
        }

        output.append(text);

        if (leftJustify) {
            appendSpaces(output, padding);
        }

        // Đối số là String, nên lời gọi này không gọi lại Formattable.
        formatter.format("%s", output.toString());
    }

    private static void appendSpaces(StringBuilder target, int count) {
        for (int i = 0; i < count; i++) {
            target.append(' ');
        }
    }

    private static String truncateWithoutSplittingSurrogate(
            String value,
            int precision) {

        int end = precision;

        if (end > 0
                && end < value.length()
                && Character.isHighSurrogate(value.charAt(end - 1))
                && Character.isLowSurrogate(value.charAt(end))) {
            end--;
        }

        return value.substring(0, end);
    }

    @Override
    public String toString() {
        return host + ":" + port;
    }
}
```

Notable points:

- The class keeps immutable state so formatting does not mutate the object.
- Flags are checked independently via bitmask.
- `ALTERNATE` selects a different representation structure.
- `UPPERCASE` uses the formatter's locale.
- Precision is applied before width.
- The truncation function avoids splitting a surrogate pair.
- `formatter.format("%s", output.toString())` writes a `String`, not calling the endpoint's `formatTo()` again.

### 5.1. Using with printf and String.format

Create file `FormattableDemo.java`:

```java
import java.util.Locale;

public class FormattableDemo {

    public static void main(String[] args) {
        ServiceEndpoint endpoint =
                new ServiceEndpoint(
                        "api.example.test",
                        8443,
                        "ready"
                );

        System.out.printf("default : %s%n", endpoint);
        System.out.printf("upper   : %S%n", endpoint);
        System.out.printf("alternate: %#s%n", endpoint);
        System.out.printf("column  : %-48.32s|%n", endpoint);
        System.out.printf("full    : %-#64.48S|%n", endpoint);

        String message = String.format(
                Locale.US,
                "endpoint=%s",
                endpoint
        );

        System.out.println(message);
    }
}
```

The example above illustrates the same object formatted according to multiple requirements. `printf` writes directly to output; `String.format` creates a string to pass along to a logger, response, or UI.

The exact representation depends on input data and requested width/precision. Width only adds spaces when content is shorter; precision is what limits content length.

## 6. Writing results to Formatter properly

`formatTo()` receives the `Formatter` performing the operation itself. A simple approach is to build the final string and write it with:

```java
formatter.format("%s", renderedText);
```

Because `renderedText` is a `String`, conversion `%s` uses normal string rules and does not re-invoke the original object's `Formattable`.

You can access `formatter.out()` to obtain the destination `Appendable`. However, `Appendable.append()` declares `IOException`, whereas `formatTo()` declares no checked exceptions. When using `out()` directly, the implementation must decide how to handle IOException and note Formatter's error-recording mechanism.

Do not call `formatter.close()` inside `formatTo()`. Formatter belongs to the caller; closing it may also close the output destination that the caller still needs to use.

### 6.1. Do not arbitrarily write an extra newline

`formatTo()` should only produce the object's representation. The caller decides newlines via `%n`:

```java
System.out.printf("endpoint=%s%n", endpoint);
```

If the implementation adds a newline itself, every place using `%s` could experience unwanted line breaks, even when formatting inside a table or a long string.

## 7. Locale in Formattable and printf

Locale affects formatting operations that depend on language, region, and display conventions. `Formatter` can be created with a specific locale or receive a locale at the `format` call.

Example:

```java
System.out.printf(
        Locale.US,
        "endpoint=%S%n",
        endpoint
);

String text = String.format(
        Locale.US,
        "endpoint=%s",
        endpoint
);
```

Inside `formatTo()`, you can read the locale via `formatter.locale()`. If the value is `null`, use `Locale.getDefault()` when wanting to match the JVM's default locale.

### 7.1. Locale for display and locale for machine-readable data

Distinguish two goals:

- **Display for humans:** use a locale matching the user's language and region.
- **Stable data for machines:** use a fixed locale and a clearly specified format; do not rely on the running machine's default locale.

For example, decimal numbers may use a comma or a dot depending on locale. If the string is sent over a protocol or used as exchange data, do not let the server's locale dictate data structure.

For language-neutral formatting on modern JDKs, `Locale.ROOT` can be used. When code needs to retain Java 5 compatibility, choose an agreed fixed locale, such as `Locale.US`, if the protocol convention requires US-style decimal points.

### 7.2. Uppercase can also depend on locale

Uppercase conversion is not always replacing individual ASCII characters. Some languages have their own capitalization rules. Therefore, implementations use `String.toUpperCase(Locale)` instead of no-arg `toUpperCase()` so callers can control the context.

If an identifier must preserve ASCII rules or a specific alphabet, define the conversion rule explicitly rather than relying on a display locale.

## 8. FormattableFlags is not a format string

The flags in `formatTo()` are a bitmask interpreted by Formatter from the format string. They are not a complete `%s` string, nor are they an arbitrary option set passed directly by the application.

Example:

| Format string | Information received |
| --- | --- |
| `%s` | No flags; width and precision unspecified |
| `%S` | `UPPERCASE` |
| `%-20s` | `LEFT_JUSTIFY`, width 20 |
| `%#s` | `ALTERNATE` |
| `%-#32.16S` | `LEFT_JUSTIFY`, `ALTERNATE`, `UPPERCASE`, width 32, precision 16 |

Do not assume flags only hold a single value. Always use bitwise AND to check each bit.

### 8.1. Do not apply width twice

When `formatTo()` has already padded according to width, do not subsequently call another format string with the same width on the resulting string. Doing so can create duplicate padding.

In the example, `formatTo()` computes padding and then calls `formatter.format("%s", output.toString())` without passing width or precision again.

## 9. Common formatting errors

Formatter has exceptions in the `IllegalFormatException` group, most of which are unchecked exceptions. Some common errors:

| Exception | Typical cause |
| --- | --- |
| `UnknownFormatConversionException` | Unsupported conversion |
| `FormatFlagsConversionMismatchException` | Invalid flag used with conversion or object |
| `MissingFormatArgumentException` | Format string needs an argument that was not passed |
| `IllegalFormatConversionException` | Argument type incompatible with conversion |
| `IllegalFormatWidthException` | Invalid width |
| `IllegalFormatPrecisionException` | Invalid precision |
| `DuplicateFormatFlagsException` | A flag is illegally repeated |
| `MissingFormatWidthException` | Flag requires width but width is missing |

For example, `#` is for the alternate form of `Formattable`. If an ordinary `String` is passed to `%#s`, Formatter can throw `FormatFlagsConversionMismatchException`, because `String` does not implement `Formattable`.

### 9.1. Validate format strings early

If format strings are configured from files or templates, validate them during startup or tests. A formatting error may only appear when a rare log branch or data type is executed.

For fixed format strings in code, the compiler does not fully check every conversion and argument type; tests remain useful for catching mismatches.

### 9.2. Distinguish formatting errors from output write errors

`Formatter` can also write to an `Appendable`, writer, or stream. If the output destination encounters an `IOException`, `Formatter` has a mechanism to store the most recent error via `ioException()`.

This is an I/O error group, distinct from `IllegalFormatException`. When formatting to files or writers, check for write errors according to the destination's contract and resource lifecycle.

## 10. Thread-safety and performance

`Formatter` is not designed for multiple threads calling concurrently on the same instance without synchronization. An instance holds state such as destination, locale, and the most recent I/O error.

Practical guidelines:

- Create a local Formatter per operation or protect a shared instance with appropriate synchronization.
- Do not share a mutable Formatter across multiple concurrent requests.
- Do not use `ThreadLocal<Formatter>` arbitrarily; destination, buffer, and thread pool lifecycle must be managed.
- `Formattable` should avoid side effects and must not mutate object state when formatted.
- Do not construct complex formatted strings on hot paths if the application does not need that result.

`String.format()` is convenient but allocates new strings and incurs format string parsing overhead. For high-frequency logging, prefer parameterized or structured logging to avoid formatting when the log level is disabled. When data serialization is needed, use a serializer matching the target format such as JSON rather than trying to build JSON with `printf`.

## 11. Safety when using format strings

A format string is a small formatting program. Do not use user data as the format string.

Wrong:

```java
System.out.printf(userInput);
```

If `userInput` contains `%s`, `%d`, or other conversions, Formatter may request non-existent arguments or produce unexpected output.

Right:

```java
System.out.printf("%s", userInput);
```

With `Formattable`, do not put secrets such as tokens, passwords, connection strings, or personal data into the alternate form just because it is called a debug representation. Logs and consoles are also places where data can be retained or widely accessed.

Explicitly define which fields are allowed to appear in `%#s`. The alternate form should add useful structure, not become a bypass around data masking policies.

## 12. Testing Formattable

An implementation should be tested separately for each flag and commonly used combinations.

| Case | What to verify |
| --- | --- |
| `%s` | Default form is correct |
| `%S` | Uppercase according to passed locale |
| `%#s` | Alternate form includes field labels |
| `%20s` | Right-aligned and minimum width |
| `%-20s` | Left-aligned and minimum width |
| `%.12s` | Precision limits content |
| `%-#32.16S` | Combination of flags, width, precision |
| Content containing surrogate pair | Precision does not cut between surrogate pair |
| Different locales | Uppercase behavior and locale-sensitive rendering |
| Content longer than width | Not truncated solely because of width |
| `toString()` | Still keeps an independent default representation |

Simple test example:

```java
ServiceEndpoint endpoint =
        new ServiceEndpoint("api.example.test", 8443, "ready");

String shortForm = String.format("%s", endpoint);
String upperForm = String.format("%S", endpoint);
String alternate = String.format("%#s", endpoint);
String padded = String.format("%-32.16s", endpoint);

if (!shortForm.contains("api.example.test")) {
    throw new AssertionError("short form is incorrect");
}
if (!upperForm.equals(upperForm.toUpperCase(Locale.getDefault()))) {
    throw new AssertionError("uppercase form is incorrect");
}
if (!alternate.startsWith("ServiceEndpoint[")) {
    throw new AssertionError("alternate form is incorrect");
}
if (padded.length() != 32) {
    throw new AssertionError("width is incorrect");
}
```

In uppercase tests, if data has locale-dependent characters, pass an explicit locale to both the format call and the comparison. Tests should verify output is correct per contract rather than merely comparing against a result generated by the same logic that might be buggy.

## 13. When should Formattable be used?

`Formattable` is useful when a data type genuinely has different display forms and callers need to control them via format strings.

Consider it when:

- The data type is printed in many tables or console reports.
- There are clear short and detailed forms.
- Width, precision, and uppercase are meaningful to users.
- You want call sites to share a common formatting contract.
- The object is a value object with stable state.

Do not implement it just to replace `toString()` if there is no need for flag-based formatting. A clear `toString()` is usually sufficient for basic debugging.

Do not use `Formattable` as a protocol serializer. Format strings suit display; serialization needs explicit schemas, escaping, compatibility, and encoding rules.

## 14. Self-check exercises

1. Under which conversions is `Formattable` invoked?
2. Which four parameters does `formatTo()` receive?
3. Which flag does `FormattableFlags.LEFT_JUSTIFY` correspond to?
4. What information does `%S` pass to `formatTo()`?
5. What does the `#` flag allow a class to define on its own?
6. How does width differ from precision?
7. Why does width not automatically truncate long strings?
8. Why is it necessary to check individual bits in `flags`?
9. Why can `formatter.locale()` return `null`?
10. Why should no-arg `toUpperCase()` not be used in the implementation?
11. Why should `formatter.close()` not be called inside `formatTo()`?
12. Why does `formatter.format("%s", renderedText)` not invoke the original `Formattable` again?
13. Why should a Formatter not be shared across multiple threads?
14. Under what circumstances can `FormatFlagsConversionMismatchException` appear?
15. Why should user input not be used as a format string?
16. When should a serializer be used instead of Formatter?

**Suggested answers:**

1. When the argument implements `Formattable` and is formatted with `%s` or `%S`.
2. `Formatter`, `flags`, `width`, `precision`.
3. The `-` flag, left-align.
4. The `UPPERCASE` flag.
5. An alternate representation form of the data type itself.
6. Width is the minimum width; precision is the maximum content length.
7. Because width only requests a minimum display region; precision is what limits content.
8. Because multiple flags can be combined in a single bitmask.
9. Because the caller may not have specified a separate locale for Formatter.
10. Because the result depends on the JVM's default locale.
11. Because Formatter and destination belong to the caller; closing could close the output prematurely.
12. Because the passed argument is a String, not the original Formattable object.
13. Because Formatter is mutable and not thread-safe.
14. When using a flag unsupported by the conversion or object, such as `%#s` with a regular String.
15. Because `%` characters in input can be interpreted as conversions.
16. When machine-readable data with schema, escaping, and compatibility such as JSON is needed.

## 15. References

- [Java SE API — Formattable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formattable.html): the `formatTo` contract.
- [Java SE API — FormattableFlags](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/FormattableFlags.html): left-justify, uppercase, and alternate flags.
- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): format strings, conversions, width, precision, locale, and exceptions.
- [Java SE API — PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): `printf` and `format`.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `format` and locale-aware uppercase conversion.

**Takeaway:** `Formattable` allows value objects to control how `%s` and `%S` display via `formatTo()`. Handle the `LEFT_JUSTIFY`, `UPPERCASE`, and `ALTERNATE` flags independently, apply precision before width, respect locale, and keep `Formatter` under the caller's management. Use this API for human-facing presentations; for machine-readable data, use an appropriate schema-backed format and serializer.
