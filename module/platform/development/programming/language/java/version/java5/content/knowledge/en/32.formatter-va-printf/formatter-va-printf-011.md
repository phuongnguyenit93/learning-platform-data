# Subclasses of IllegalFormatException

The `String.format`, `PrintStream.printf`, and `Formatter` APIs use a format string to describe how to present arguments. If the format string has invalid syntax, uses an invalid flag, or requests a conversion incompatible with the data type, Java throws formatting exceptions at runtime. Most of these errors belong to the `IllegalFormatException` branch, an unchecked exception extending `IllegalArgumentException`.

To handle them properly, you need to identify **where the format string is wrong**: nonexistent conversion, duplicated or incompatible flags, invalid width/precision, missing arguments, or mismatched argument types. Catching the superclass can be useful at the boundary of external templates, but you should not swallow errors or rely on message strings to classify them.

This lesson belongs to the **Formatter and printf** chapter of the `JAVA_VERSION_JAVA5` module. The content focuses on exception groups that still apply in modern Java, how to reproduce errors, how to fix format strings, and how to test templates before putting them into operation.

## 1. Position of `IllegalFormatException`

`IllegalFormatException` is the superclass for errors caused by format specifiers. It extends `IllegalArgumentException`, so it is also an unchecked exception.

```text
IllegalArgumentException
├── IllegalFormatException
│   ├── DuplicateFormatFlagsException
│   ├── FormatFlagsConversionMismatchException
│   ├── IllegalFormatCodePointException
│   ├── IllegalFormatConversionException
│   ├── IllegalFormatFlagsException
│   ├── IllegalFormatPrecisionException
│   ├── IllegalFormatWidthException
│   ├── MissingFormatArgumentException
│   ├── MissingFormatWidthException
│   ├── UnknownFormatConversionException
│   └── UnknownFormatFlagsException
```

`IllegalFormatCodePointException` belongs to the `IllegalFormatException` branch itself. It occurs when a character conversion receives an invalid Unicode code point.

Not every exception occurring when calling `Formatter` belongs to this group. For instance, I/O errors of the destination are reported via `Formatter.ioException()`, while errors from an object's `toString()` may be exceptions thrown by the object itself.

## 2. Looking at errors by position in the format specifier

A format specifier has the general form:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Component | Common error group |
| --- | --- |
| Conversion | `UnknownFormatConversionException`, `IllegalFormatConversionException` |
| Flags | `UnknownFormatFlagsException`, `DuplicateFormatFlagsException`, `IllegalFormatFlagsException`, `FormatFlagsConversionMismatchException` |
| Width | `MissingFormatWidthException`, `IllegalFormatWidthException` |
| Precision | `IllegalFormatPrecisionException` |
| Argument | `MissingFormatArgumentException` |
| Character value `%c` | `IllegalFormatCodePointException` in the case of an invalid code point |

Distinguish two questions:

- **Is the format string valid?** Check the syntax of conversion, flags, width, and precision.
- **Are the arguments appropriate?** Check the argument count and data types required by conversions.

The two error groups have different fixes. Changing argument types cannot fix a nonexistent conversion; adding arguments also cannot fix incompatible flags.

## 3. `UnknownFormatConversionException`: unsupported conversion

This exception occurs when the format string contains a conversion not recognized by `Formatter`.

Example:

```java
String result = String.format("status=%q", "ready");
```

`%q` is not a standard conversion of `Formatter`, so the call throws `UnknownFormatConversionException`.

The fix is to choose a supported conversion, such as `%s` for a string:

```java
String result = String.format("status=%s", "ready");
```

Do not confuse a nonexistent conversion with a valid conversion given the wrong argument type. `%d` is a valid conversion; if a `String` is passed to `%d`, the error belongs to `IllegalFormatConversionException`.

## 4. `UnknownFormatFlagsException`: nonexistent flag

Flags are symbols controlling presentation, such as `-`, `+`, `0`, `,`, `(`, `#`, and `<`. `UnknownFormatFlagsException` describes the case where the formatter identifies a flag set containing an unsupported symbol.

An invalid character inside a format specifier may be classified as an unknown conversion or an unknown flag depending on where the parser detects it. Therefore, do not assume every strange character after `%` is a flag; inspect `getFlags()` when the specific exception is `UnknownFormatFlagsException`.

Diagnostic handling example:

```java
try {
    renderConfiguredTemplate();
} catch (UnknownFormatFlagsException e) {
    logInvalidFlags(e.getFlags());
    throw e;
}
```

Do not try to fix it by adding arguments. The error lies in the format string, before the formatter can process arguments.

## 5. `DuplicateFormatFlagsException`: duplicated flag

A flag may appear only according to the conversion's rules; repeating the same flag within one specifier is an error.

Example:

```java
String result = String.format("%--10s", "Java");
```

The `-` flag is duplicated. Fix by keeping only one flag:

```java
String result = String.format("%-10s", "Java");
```

The exception provides the duplicated flag information via `getFlags()`. You can use this information for diagnostics, but do not parse the display message to infer format content.

## 6. `IllegalFormatFlagsException`: invalid flag combination

This exception differs from nonexistent flags and duplicated flags. Individual flags may be valid, yet the combination used together is invalid.

Example:

```java
String result = String.format("%+ d", 7);
```

The specifier has conflicting plus and space flags; the formatter cannot apply them under a single valid rule. Determine the presentation goal and keep the needed combination, such as plus sign or space:

```java
String withSign = String.format("%+d", 7);
String withSpace = String.format("% d", 7);
```

`IllegalFormatFlagsException` provides the relevant flag set via `getFlags()`. When encountering an error, check the flag combination for the specific conversion rather than checking each flag in isolation.

## 7. `FormatFlagsConversionMismatchException`: flag incompatible with conversion

A flag may be valid in general but unsupported by the conversion being used.

Example:

```java
String result = String.format("%#s", "Java");
```

The `#` flag is only meaningful with certain conversions, such as alternate form for octal/hexadecimal numbers or certain special string forms. It does not apply to an ordinary `%s`, so the formatter throws `FormatFlagsConversionMismatchException`.

Fix by removing the incompatible flag:

```java
String result = String.format("%s", "Java");
```

The exception can provide `getFlags()` and `getConversion()` to pinpoint the offending flag/conversion pair.

## 8. `MissingFormatWidthException`: flag requires width but width is missing

Some flags only make sense when width is present. For example, the left-align flag `-` requires a field with width to align within:

```java
String result = String.format("%-s", "Java");
```

The specifier has `-` without specifying width, so the formatter throws `MissingFormatWidthException`.

Add width to express the intent:

```java
String result = String.format("%-10s", "Java");
```

Similarly, zero padding also requires width:

```java
String padded = String.format("%08d", 42);
```

Width is the minimum width of the result field; it does not limit or truncate input data.

## 9. `IllegalFormatWidthException`: width out of supported range

Width must be a positive integer within the supported range. `IllegalFormatWidthException` is thrown when width has an invalid or out-of-range value.

Example of creating a format string with width exceeding the `int` range:

```java
String result = String.format("%2147483648d", 7);
```

Do not construct width from external data without checking bounds. If width is a configuration parameter, validate it before interpolating into the template and set a maximum appropriate for the output size the application permits.

Do not confuse a width of 0 with this case. In a format string, the character `0` after `%` may be interpreted as the zero-padding flag; if that flag has no width, the error is usually `MissingFormatWidthException`.

## 10. `IllegalFormatPrecisionException`: invalid precision

Precision must be non-negative and applies only to conversions that support it. For example, precision does not apply to the integer conversion `%d`:

```java
String result = String.format("%.2d", 7);
```

The call throws `IllegalFormatPrecisionException` because this integer conversion does not accept precision. With `%f`, precision is meaningful and determines the number of digits after the decimal point:

```java
String result = String.format("%.2f", 7.125);
```

When building format strings dynamically, bound precision before use. An excessively large precision can make output very long, consuming memory and time; do not let users freely choose unbounded values.

## 11. `MissingFormatArgumentException`: missing argument

This exception occurs when the format string has a specifier needing an argument, but the argument list lacks a corresponding value.

Example:

```java
String result = String.format("user=%s score=%d", "Mai");
```

The format string requires two arguments but only receives one. Supply the missing argument:

```java
String result = String.format("user=%s score=%d", "Mai", 90);
```

The error also occurs when an explicit index references a non-existent position:

```java
String result = String.format("user=%2$s", "Mai");
```

`MissingFormatArgumentException` provides the offending format specifier via `getFormatSpecifier()`. When a template has multiple conversions or uses indices, match each specifier against its corresponding argument.

Extra arguments are not an error: if the format string uses fewer arguments than passed, unreferenced arguments are ignored.

## 12. `IllegalFormatConversionException`: incompatible argument type

A conversion may be valid yet not accept the data type of the corresponding argument.

Example:

```java
String result = String.format("count=%d", "42");
```

`%d` requires an appropriate integer argument, but `"42"` is a `String`. Formatter does not automatically parse strings into numbers; the call throws `IllegalFormatConversionException`.

If input data is a numeric string, parse and validate it beforehand:

```java
String raw = "42";
int count = Integer.parseInt(raw);
String result = String.format("count=%d", count);
```

The exception provides the conversion and the argument's class via `getConversion()` and `getArgumentClass()`. Use this information to diagnose the mapping between template and data, not to perform blind casting.

A custom object can be formatted with `%s` via `toString()`. For numeric conversions, do not assume an object whose `toString()` contains digits will be accepted as a numeric type.

## 13. `IllegalFormatCodePointException`: invalid character code point

Conversion `%c` accepts a character or an integer representing a Unicode code point. If the integer value is not a valid code point, the formatter throws `IllegalFormatCodePointException`.

Example:

```java
String result = String.format("%c", 0x110000);
```

The value `0x110000` exceeds the Unicode code point limit `U+10FFFF`. Check with `Character.isValidCodePoint(int)` before formatting numeric data as a character:

```java
int codePoint = 0x1F600;
if (!Character.isValidCodePoint(codePoint)) {
    throw new IllegalArgumentException("Invalid Unicode code point");
}

String symbol = String.format("%c", codePoint);
```

Do not confuse a code point with a UTF-16 `char`: a code point outside the Basic Multilingual Plane needs two `char`s to represent in UTF-16. When processing Unicode text, prefer the code point APIs of `String` and `Character` instead of assuming one character always equals one `char`.

## 14. Useful accessors for diagnostics

Many exceptions provide structured data fields. You can record them to locate template errors:

| Exception | Useful accessor |
| --- | --- |
| `UnknownFormatConversionException` | `getConversion()` |
| `UnknownFormatFlagsException` | `getFlags()` |
| `DuplicateFormatFlagsException` | `getFlags()` |
| `IllegalFormatFlagsException` | `getFlags()` |
| `FormatFlagsConversionMismatchException` | `getFlags()`, `getConversion()` |
| `IllegalFormatConversionException` | `getConversion()`, `getArgumentClass()` |
| `IllegalFormatPrecisionException` | `getPrecision()` |
| `IllegalFormatWidthException` | `getWidth()` |
| `MissingFormatArgumentException` | `getFormatSpecifier()` |
| `MissingFormatWidthException` | `getFormatSpecifier()` |
| `IllegalFormatCodePointException` | `getCodePoint()` |

Exception messages are helpful when humans read logs, but should not be used as an API to classify errors. Messages may vary across JDKs or locales; rely on the documented classes and accessors.

## 15. Where to catch exceptions?

Because `IllegalFormatException` is an unchecked exception, the compiler does not require callers to catch it. For fixed format strings in code, it is best to catch errors via review and tests. For templates loaded from configuration or localized resources, you can catch at the template-loading boundary to report invalid configuration:

```java
String render(String template, Object... arguments) {
    try {
        return String.format(Locale.ROOT, template, arguments);
    } catch (IllegalFormatException e) {
        throw new IllegalArgumentException(
            "Invalid message format template",
            e
        );
    }
}
```

The example translates the exception into an application configuration error and preserves the cause for diagnostics. In real systems, attach the template ID or resource name to logs, while avoiding logging sensitive data from arguments.

Do not:

- Catch `Exception` or `RuntimeException` too broadly and return an empty string.
- Catch `IllegalFormatException` and continue processing output as if formatting succeeded.
- Parse `getMessage()` with regex to decide the error type.
- Log raw arguments when arguments may contain tokens, passwords, or personal data.

`IllegalFormatCodePointException` is also in the `IllegalFormatException` hierarchy, so catching the superclass covers this code point error.

## 16. Testing format templates before release

Java does not provide a compilation step that compiles format strings into templates with compile-time argument type checking. Most errors only appear when calling `format` with real data. Therefore, both fixed templates in code and templates loaded from resources should be tested.

Testing checklist:

1. Call format with the expected argument count and types.
2. Test explicit argument indices and relative indices.
3. Verify all translations/resources share the same argument contract.
4. Test `null`, empty strings, and edge value cases.
5. Test explicit locales for stable output.
6. Test date/time conversions with actual data types.
7. Verify format strings are not accepted directly from users.

Example of a simple check when loading a template:

```java
static String validateAndRender(String template) {
    try {
        return String.format(
            Locale.ROOT,
            template,
            "sample-user",
            123
        );
    } catch (IllegalFormatException e) {
        throw new IllegalArgumentException(
            "Invalid template for user and count arguments",
            e
        );
    }
}
```

This only checks templates whose contract consists of one string and one integer. For templates with multiple argument types or different conversions, a corresponding test dataset is needed. No single dummy argument list can validate every general template.

## 17. Localized templates and argument indices

When the same message has multiple languages, sentence word order can change. Explicit argument indices allow translations to change order without changing the passed data:

```java
String english = "User %1$s has %2$d messages";
String localized = "Có %2$d tin nhắn dành cho người dùng %1$s";

String a = String.format(Locale.ROOT, english, "Lan", 5);
String b = String.format(Locale.ROOT, localized, "Lan", 5);
```

Every translation must keep the same argument contract: `%1$s` remains the username and `%2$d` remains the count. If a resource accidentally changes `%2$d` to `%2$s`, or drops a required argument, the bug may only appear when that language is selected.

Do not validate translations merely by counting `%` characters. Forms like `%%`, `%n`, explicit indices, and relative indices have their own rules. Format using a correctly typed sample argument set and verify the output.

## 18. Diagnosing errors in order

When encountering `IllegalFormatException`, you can check step by step:

| Step | Question | Example resolution |
| --- | --- | --- |
| 1 | Is the conversion supported? | Replace unknown conversion with appropriate `%s`, `%d`, `%f` |
| 2 | Do the flags exist and are they non-duplicated? | Remove unknown or duplicate flags |
| 3 | Is the flag combination mutually valid? | Do not use `+` and space together; do not combine `-` with `0` |
| 4 | Is the flag compatible with the conversion? | Remove `#` from ordinary `%s` |
| 5 | Does the flag require width? | Add width for `-` or `0` |
| 6 | Are width and precision in range, and does the conversion support precision? | Bound values; remove precision from integer conversions |
| 7 | Are there enough arguments? | Match each specifier and argument index |
| 8 | Are argument types compatible? | Parse and validate data before formatting |
| 9 | For `%c`, is the code point valid? | Use `Character.isValidCodePoint` |

This order separates template structural errors from input data errors. When templates are generated dynamically, log the template identifier and specifier position if possible, but do not log all sensitive arguments.

## 19. Practice exercises

### Exercise 1: Nonexistent conversion

```java
String value = String.format("state=%q", "ready");
```

**Question:** Which exception group fits?

**Answer:** `UnknownFormatConversionException`, because `%q` is not a supported conversion.

### Exercise 2: Conflicting flags

```java
String value = String.format("%+ d", 12);
```

**Question:** Why is this format invalid?

**Answer:** The `+` flag and space flag both request sign representation for non-negative numbers; the formatter throws `IllegalFormatFlagsException`. Choose one of the two flags.

### Exercise 3: Missing width

```java
String value = String.format("%-s", "Java");
```

**Answer:** `MissingFormatWidthException`, because the left-align flag requires width. Use `%-10s` if you want a field at least 10 characters wide.

### Exercise 4: Wrong argument type

```java
String value = String.format("total=%d", "120");
```

**Answer:** `IllegalFormatConversionException`. Parse the string into a number first before using `%d`.

### Exercise 5: Unsupported precision

```java
String value = String.format("%.2d", 120);
```

**Answer:** `IllegalFormatPrecisionException`, because the integer conversion `%d` does not support precision.

### Exercise 6: Code point outside Unicode

```java
String value = String.format("%c", 0x110000);
```

**Answer:** `IllegalFormatCodePointException`. Validate code points before converting to characters.

## 20. Rules for applying in modern Java

1. Treat `IllegalFormatException` as a format string or argument contract error, not a destination I/O error.
2. Distinguish unknown conversion, unknown flag, duplicate flag, conflicting flag combination, and flag incompatible with conversion.
3. Use `MissingFormatWidthException` when a flag requires width but width is absent; use `IllegalFormatWidthException` for out-of-range widths.
4. Use `IllegalFormatPrecisionException` when precision is invalid or the conversion does not support precision.
5. Check for sufficient arguments and right types; formatter does not auto-parse numeric strings for `%d`.
6. Check Unicode code points before using `%c` with numeric data.
7. Use classes and accessors such as `getConversion()`, `getFlags()`, `getFormatSpecifier()` for diagnostics; do not parse messages.
8. Test fixed format strings and all localized templates with correctly typed sample arguments.
9. Catch `IllegalFormatException` at the template-loading boundary or translate errors into configuration errors with cause; do not swallow errors and emit fake output.
10. Bound width/precision when format strings are generated from configuration and never let user data become the format string.

## API references

- [Formatter — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html)
- [IllegalFormatException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html)
- [UnknownFormatFlagsException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UnknownFormatFlagsException.html)
- [IllegalFormatCodePointException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatCodePointException.html)

Formatting exceptions indicate that a template has invalid syntax, uses incompatible flags/conversions, or mismatches its arguments. Classifying by specifier position, testing with correctly typed data, and preserving the cause when reporting configuration errors helps detect bugs early instead of letting broken messages appear in live execution flows.
