# `Console.format`, `printf`, `readLine`, and `readPassword` with Explicit `Locale`

`java.io.Console` provides an API for interacting with the JVM console: displaying formatted output, reading a line, and reading a password without echoing characters to the terminal. Since **JDK 23**, four methods have overloads that accept an explicit `java.util.Locale`:

- `format(Locale, String, Object...)`
- `printf(Locale, String, Object...)`
- `readLine(Locale, String, Object...)`
- `readPassword(Locale, String, Object...)`

These overloads are stable APIs, not preview or incubator features. On JDK 27, they can be used directly. The purpose of `Locale` is to determine how numbers, dates/times, and prompt text are formatted according to the selected language/region conventions, independently of the host machine's default format locale.

Three separate layers must be distinguished: **`Locale` determines content formatting rules**, **the format string determines the string structure**, and **the console charset determines character encoding when reading from and writing to the terminal**. Choosing the right `Locale` does not automatically fix terminal encoding or font issues.

## 1. Why Is an Explicit `Locale` Needed?

If you call the overloads without a `Locale`, `Console` uses the JVM's *default format locale*. That value usually comes from environment configuration or process startup settings. Two machines running the same program may display numbers and dates differently.

For example, the decimal number `1234567.89` can be displayed according to different conventions:

| Locale | Illustrative Grouping and Decimal Separator |
|---|---|
| `Locale.US` | `1,234,567.89` |
| `Locale.FRANCE` | `1 234 567,89` |
| `Locale.GERMANY` | `1.234.567,89` |

The French grouping separator in the example is a narrow no-break space. Locale data and formatting rules can be updated across JDK versions, so formatted display strings should not be used as a storage format or interchange protocol.

Using an explicit `Locale` makes an operation produce predictable formatting results based on the application's choice:

~~~java
import java.io.Console;
import java.util.Locale;

Console console = System.console();

if (console == null) {
    throw new IllegalStateException("No interactive console available");
}

double amount = 1_234_567.89;

console.printf(Locale.US,
        "US: %1$,.2f%n", amount);

console.printf(Locale.FRANCE,
        "France: %1$,.2f%n", amount);

console.printf(Locale.forLanguageTag("vi-VN"),
        "Vietnam: %1$,.2f%n", amount);
~~~

`Locale.forLanguageTag("vi-VN")` creates a `Locale` from a BCP 47 language tag. You can also use built-in constants such as `Locale.US`, `Locale.FRANCE`, `Locale.GERMANY`, or `Locale.ROOT`.

### Default Format Locale vs. Method-Passed `Locale`

The overloads without `Locale` use the default format locale. You can read the current value with:

~~~java
Locale defaultFormatLocale =
        Locale.getDefault(Locale.Category.FORMAT);
~~~

The overloads with `Locale` use the specific `Locale` passed to them for that formatting call; they do not mutate the JVM's global default locale. As a result, the same program can display a report using `Locale.US` while displaying user prompts using `Locale.forLanguageTag("vi-VN")`.

If `null` is passed for the `Locale` parameter of these four new overloads, the API specifies that **no localization is applied**. Even though supported, application code should pass a deliberate `Locale` so readers can clearly see which formatting conventions are intended. `Locale.ROOT` is a language/region-neutral choice when neutral rules are needed; it does not replace a machine format that has its own specification.

## 2. The Four Overloads Accepting `Locale`

| Method | Return Value | Effect of `Locale` |
|---|---|---|
| `format(Locale, format, args...)` | `Console` | Formats content written to the console |
| `printf(Locale, format, args...)` | `Console` | Same as `format`, provided as a convenience method |
| `readLine(Locale, format, args...)` | `String` | Formats the prompt before reading a line |
| `readPassword(Locale, format, args...)` | `char[]` | Formats the prompt before reading a password without echo |

These `Locale` overloads were added in JDK 23. The older overloads without `Locale` still exist and continue to use the default format locale.

### `format` and `printf`

`printf(locale, format, args)` is equivalent to `format(locale, format, args)`. Both write the formatted string to the `Console` output and return the `Console` itself, allowing chained calls when needed.

~~~java
console.format(Locale.US, "Amount: %1$,.2f%n", amount)
       .printf(Locale.FRANCE, "Montant: %1$,.2f%n", amount);
~~~

### `readLine` and `readPassword`

These two methods use `Locale` only to format the prompt. They do not automatically parse or convert user-entered input according to the locale.

~~~java
String name = console.readLine(
        Locale.forLanguageTag("vi-VN"),
        "Hello %s. Enter customer ID: ",
        "friend"
);

char[] password = console.readPassword(
        Locale.forLanguageTag("vi-VN"),
        "Password for %s: ",
        name
);
~~~

If you need to parse a numeric string entered by the user, use an appropriate parser such as `NumberFormat` with the same chosen `Locale`. Do not assume `readLine(Locale, ...)` automatically converts localized decimal commas or digits into Java numeric types.

## 3. Format Strings and How `Locale` Affects Output

The `Console` methods use `java.util.Formatter` format syntax. General structure for an argument conversion:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

- `argument_index$`: selects an argument by position; the first argument is `1$`.
- `flags`: modifies display formatting, such as `,` for digit grouping or `+` to show the sign.
- `width`: minimum width.
- `.precision`: precision, typically the number of digits after the decimal point for `%f`.
- `conversion`: conversion type such as `s`, `d`, `f`, `t`.

Common conversions:

| Conversion | Meaning |
|---|---|
| `%s` | String |
| `%d` | Decimal integer |
| `%f` | Decimal floating-point number |
| `%,.2f` | Floating-point number with thousands grouping and two decimal digits |
| `%tF` | Date in year-month-day format |
| `%tB` | Month name according to `Locale` |
| `%tA` | Day-of-week name according to `Locale` |
| `%n` | Platform-specific line separator |
| `%%` | Literal percent character |

`Locale` clearly affects numeric and date/time conversions. Example:

~~~java
import java.io.Console;
import java.time.LocalDate;
import java.util.Locale;

Console console = System.console();
if (console == null) {
    throw new IllegalStateException("Console is not available");
}

double price = 1234567.89;
LocalDate today = LocalDate.of(2026, 11, 29);

console.printf(Locale.US,
        "Date: %1$tA, %1$tB %1$te %1$tY%n", today);
console.printf(Locale.US,
        "Price: %1$,.2f%n", price);

console.printf(Locale.FRANCE,
        "Date : %1$tA %1$te %1$tB %1$tY%n", today);
console.printf(Locale.FRANCE,
        "Prix : %1$,.2f%n", price);
~~~

Day-of-week names and month names are formatted according to the `Locale`. Grouping separators and decimal separators also change according to regional conventions.

### Currency Formatting

`%f` formats only numbers; it does not add a currency symbol or decide the currency type. When a locale-appropriate currency symbol is needed, use `NumberFormat.getCurrencyInstance(locale)`:

~~~java
import java.io.Console;
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

Console console = System.console();
if (console == null) {
    throw new IllegalStateException("Console is not available");
}

BigDecimal total = new BigDecimal("1234567.89");

Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale french = Locale.FRANCE;

NumberFormat vnCurrency =
        NumberFormat.getCurrencyInstance(vietnamese);
NumberFormat frCurrency =
        NumberFormat.getCurrencyInstance(french);

console.printf(vietnamese, "Total amount: %s%n",
        vnCurrency.format(total));
console.printf(french, "Total : %s%n",
        frCurrency.format(total));
~~~

`Locale` helps pick default regional currency formatting conventions, but it is **not the source of truth for the business currency**. If a transaction has a specific currency code such as VND, EUR, or USD, take the currency code from the domain or business input and configure `NumberFormat`/`Currency` accordingly. Do not infer the transaction currency solely from the user's language.

## 4. `readLine(Locale, ...)` Only Formats the Prompt, Not the Input

`readLine(Locale, format, args)` performs two steps:

1. Formats and displays the prompt using the chosen `Locale`.
2. Reads a line from the console, strips the line-termination characters, and returns the string.

Example:

~~~java
String raw = console.readLine(
        Locale.FRANCE,
        "Saisissez un montant (exemple %1$,.2f): ",
        1234.5
);

if (raw == null) {
    // The user closed the input stream.
    return;
}

if (raw.isBlank()) {
    console.printf(Locale.FRANCE, "Aucune valeur saisie.%n");
}
~~~

In this example, the France `Locale` affects only the sample number in the prompt. The `raw` variable remains the text typed by the user; `Console` does not automatically parse it into a `double` or `BigDecimal`.

To read a locale-formatted number, you can use `NumberFormat`:

~~~java
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

static Number parseLocalizedNumber(String text, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    ParsePosition position = new ParsePosition(0);

    Number value = format.parse(text, position);

    if (value == null || position.getIndex() != text.length()) {
        throw new IllegalArgumentException("Invalid numeric value");
    }

    return value;
}
~~~

This is a separate step after reading. If the data requires monetary precision, consider `DecimalFormat`/`BigDecimal` and control scale and rounding mode per business requirements; do not use `double` as an exact currency representation.

### Handling EOF and Format Errors

`readLine(...)` returns `null` when end-of-stream is reached, for example when the user presses Ctrl+D on Unix or Ctrl+Z on Windows. An empty line is the string `""`, which differs from EOF. The method may throw `IOError` if an I/O error occurs.

If the format string has invalid syntax, is incompatible with argument types, or is missing arguments, the formatting methods can throw `IllegalFormatException`. For instance, `%d` with a string is invalid. Therefore, format strings should be constants or controlled in code, avoiding arbitrary format strings from untrusted input.

## 5. `readPassword(Locale, ...)` and Handling Sensitive Data

`readPassword(Locale, format, args)` displays a prompt formatted with the selected `Locale`, then reads a password or passphrase with echoing disabled. The return value is `char[]`, not `String`.

Example:

~~~java
import java.io.Console;
import java.util.Arrays;
import java.util.Locale;

static boolean authenticate(String user, char[] password) {
    // Forward to an authentication component that accepts char[].
    return credentialService.verify(user, password);
}

static void login() {
    Console console = System.console();

    if (console == null) {
        throw new IllegalStateException(
                "An interactive terminal is required to enter a password");
    }

    String username = console.readLine(
            Locale.forLanguageTag("vi-VN"),
            "Username: "
    );

    if (username == null) {
        return;
    }

    char[] password = console.readPassword(
            Locale.forLanguageTag("vi-VN"),
            "Password for %s: ",
            username
    );

    if (password == null) {
        return;
    }

    try {
        if (authenticate(username, password)) {
            console.printf(Locale.forLanguageTag("vi-VN"),
                    "Login successful.%n");
        } else {
            console.printf(Locale.forLanguageTag("vi-VN"),
                    "Invalid credentials.%n");
        }
    } finally {
        Arrays.fill(password, '\0');
    }
}
~~~

Key principles:

- Use `readPassword`, not `readLine` or `Scanner`, to read secrets that must be hidden from the terminal screen.
- Handle a `null` result if EOF occurs.
- Keep data as `char[]` for as short a time as possible; avoid creating a `String` from the password because `String` is immutable and its contents cannot be actively cleared.
- After authentication completes, clear the character array in a `finally` block using `Arrays.fill`.
- `Locale` only formats the prompt; it does not transform, normalize, or alter the password typed by the user.
- If `System.console()` is `null`, `readPassword` cannot be called via `Console`. Do not substitute an echoed password prompt; use a secret-retrieval mechanism appropriate for the deployment environment.

Clearing `char[]` reduces how long sensitive data remains in application-managed memory. It does not guarantee that every temporary copy in the runtime, libraries, or authentication components has been erased.

## 6. `Locale` and Terminal Encoding Are Separate Concerns

A program may format correctly according to `Locale.forLanguageTag("vi-VN")` yet still display Vietnamese text incorrectly if the terminal uses an incompatible charset or font.

JDK 27 specifies that `Console` uses the charsets indicated by:

- `stdin.encoding` for reading operations.
- `stdout.encoding` for writing operations.

The `Console.charset()` method returns the charset used for **writing output** by `Console`. This charset may differ from `Charset.defaultCharset()`. Therefore, when investigating Vietnamese character display bugs, do not inspect only `Charset.defaultCharset()`.

~~~java
import java.io.Console;
import java.nio.charset.Charset;
import java.util.Locale;

Console console = System.console();

if (console != null) {
    Charset consoleOutputCharset = console.charset();

    System.out.println("Console output charset: "
            + consoleOutputCharset.name());

    console.printf(Locale.forLanguageTag("vi-VN"),
            "Vietnamese test: xin chào!%n");
}
~~~

There are three separate questions to check:

| Layer | What Does It Control? | Failure Example |
|---|---|---|
| `Locale` | Grouping separators, decimal separators, month/day names, currency symbols | Numbers show the wrong regional decimal separator |
| `Charset` | Converting characters to bytes on write and bytes to characters on read | Vietnamese characters turn into mojibake |
| Terminal/font | Rendering glyphs and how the terminal handles characters | Unicode characters appear as boxes or replacement characters |

`Locale` does not change `stdin.encoding` or `stdout.encoding`. Conversely, changing the charset does not turn `1,234.56` into French formatting. Displaying Vietnamese correctly requires compatible content, encoding, and terminal/font support.

### Console May Not Exist

`System.console()` may return `null` if standard input or standard output is redirected, or if the JVM is launched from a background job scheduler. Some execution modes in IDEs, build tools, services, or pipelines also do not provide an interactive console.

Always check before calling:

~~~java
Console console = System.console();

if (console == null) {
    // No Console API available for direct interaction.
    throw new IllegalStateException(
            "The application must be run in an interactive terminal");
}
~~~

If the application needs to support both terminal and batch modes, design two separate I/O paths. Batch mode should receive input via files, stdin, or appropriately protected configuration; do not assume `Console` always exists.

## 7. Synchronization and Blocking When Using `Console`

`Console` read/write operations are synchronized to complete atomically per operation. Consequently, `readLine`, `readPassword`, `format`, `printf`, and operations on `reader()`/`writer()` can block when multiple threads use them concurrently.

For interactive CLIs, dedicate one thread to coordinate prompts and output. Do not call `readLine` or `readPassword` from multiple worker threads concurrently, because prompt ordering and user input can become confusing.

`readLine` and `readPassword` block waiting for input; do not place them on server request-handling paths or threads requiring non-blocking responsiveness. `Console` is intended for direct interaction with an operator.

## 8. Comparing Overloads With and Without `Locale`

| Method | Without `Locale` | With `Locale` |
|---|---|---|
| `format` | Uses default format locale | Uses passed `Locale` |
| `printf` | Uses default format locale | Uses passed `Locale` |
| `readLine` with prompt | Formats prompt with default format locale | Formats prompt with passed `Locale` |
| `readPassword` with prompt | Formats prompt with default format locale | Formats prompt with passed `Locale` |

Methods without a prompt such as `readLine()` and `readPassword()` do not accept a `Locale` because they only read data and perform no string formatting. `Locale` plays no role in decoding entered characters; the console charset handles that part.

## 9. Choosing a `Locale` by Goal

| Goal | Suggested `Locale` | Notes |
|---|---|---|
| CLI displayed for Vietnamese users | `Locale.forLanguageTag("vi-VN")` | Verify terminal supports Unicode |
| Report using US conventions | `Locale.US` | Decimal separator and grouping per US conventions |
| Report using French conventions | `Locale.FRANCE` | Decimal separator and grouping per French conventions |
| Language-neutral strings | `Locale.ROOT` | Useful for neutral content; does not replace a wire format |
| Format per user's environment settings | Overload without `Locale` or `Locale.getDefault(Locale.Category.FORMAT)` | Output depends on process configuration |

For machine logs, interchange CSV files, JSON, protocols, or stored data, use a clearly specified format that does not depend on the terminal's `Locale`. An explicit `Locale` on `Console` is suited for interactive presentation; it should not become an internal data format.

## 10. Common Pitfalls

- **Assuming `Locale` changes encoding:** `Locale` only controls formatting rules; `Console` uses `stdin.encoding`/`stdout.encoding`.
- **Assuming `readLine(Locale, ...)` parses numbers by `Locale`:** the method only formats the prompt and returns a `String`.
- **Using the default locale for reproducible output:** the same program can produce different output across machines; pass an explicit `Locale`.
- **Using `%f` to print currency:** `%f` does not automatically add a currency symbol; use `NumberFormat.getCurrencyInstance(locale)` when currency representation is needed.
- **Inferring business currency from `Locale`:** `Locale` is a presentation choice, not the transaction's currency code.
- **Confusing an empty line with EOF:** `""` means the user entered an empty line; `null` indicates end-of-stream.
- **Reading passwords with `readLine`:** characters may be echoed; use `readPassword`.
- **Converting a password to `String`:** `String` cannot be actively erased; keep `char[]` and clear it after use.
- **Not checking `System.console()`:** the program may run in an environment without a `Console` and receive `null`.
- **Using multiple threads to display prompts simultaneously:** `Console` operations are synchronized and can block; coordinate interaction through a single thread.
- **Confusing `Locale` with format strings:** `Locale` chooses regional conventions; format specifiers determine conversion type and argument position.
- **Using formatted output strings as machine data:** grouping separators, decimal separators, and month names can vary by `Locale`/JDK.

## 11. Implementation Checklist

- [ ] Use JDK 23 or later if the four new `Locale` overloads are required.
- [ ] Choose an explicit `Locale` for output and prompts requiring consistent results.
- [ ] Distinguish `Locale.US`, `Locale.FRANCE`, `Locale.ROOT`, and the default format locale.
- [ ] Use `printf(Locale, ...)` or `format(Locale, ...)` for output.
- [ ] Use `readLine(Locale, ...)` to format prompts, then parse input with an appropriate API.
- [ ] Use `readPassword(Locale, ...)` for secrets; retain `char[]` and clear it after processing.
- [ ] Handle `System.console() == null`, EOF, and `IOError`.
- [ ] Check `stdin.encoding`, `stdout.encoding`, and `Console.charset()` when diagnosing Unicode issues.
- [ ] Do not confuse character encoding with number/date/currency formatting rules.
- [ ] Do not use formatted `Console` output as a wire format or persisted data.
- [ ] Coordinate `Console` operations through a single thread to avoid competing prompts.

## References

- [Console — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Console.html)
- [Formatter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Formatter.html)
- [Locale — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html)
- [NumberFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html)
- [System — Java SE 27 API (stdin.encoding, stdout.encoding)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html)
- [JDK 23 Release Notes — Console Methods With Explicit Locale](https://www.oracle.com/java/technologies/javase/23all-relnotes.html)
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)
