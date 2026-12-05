# Argument Indices and Reusing Arguments

## 1. Why are argument indices needed?

Java's formatting APIs such as `String.format`, `Formatter.format`, and `PrintStream.printf` use format specifiers to select data, convert types, and control how values are displayed. When a message has multiple values, we often want to change display order, reuse the same value in multiple places, or avoid passing duplicate data.

Java Formatter supports three ways to reference arguments:

- **Implicit indexing:** uses the next argument sequentially in the list.
- **Explicit indexing:** specifies position with `n$`, starting from 1.
- **Relative indexing:** uses the `<` flag to reuse the argument of the immediately preceding format specifier that takes an argument.

These three approaches allow a single template to re-present data without creating a new argument list. They are also useful when formatting multilingual messages, logs, reports, or strings where the same value appears multiple times.

## 2. Format specifier structure

General form of a format specifier:

```text
%[argument_index$][flags][width][.precision][tT]conversion
```

Components:

| Component | Meaning | Example |
|---|---|---|
| `%` | Starts the format specifier | `%s` |
| `argument_index$` | Selects argument by position, starting from 1 | `%2$s` |
| `flags` | Controls sign, alignment, padding, or reuse | `%-10s`, `%<s` |
| `width` | Minimum width | `%8d` |
| `precision` | Precision or maximum characters depending on conversion | `%.2f`, `%.5s` |
| `tT` | Prefix for date/time conversions | `%1$tF` |
| `conversion` | Conversion type | `s`, `d`, `f`, `x` |

The argument index and reuse flag determine **which value to take**. Flags, width, precision, and conversion determine **how to display that value**.

Example:

```java
String message = String.format(
        "User=%2$s, attempts=%1$04d",
        7,
        "linh"
);
System.out.println(message);
// User=linh, attempts=0007
```

The first argument is the attempt count; the second argument is the username. The format string swaps the display order using explicit indices.

## 3. Implicit indexing: taking the next argument

If a format specifier has no index and no `<` flag, Formatter uses implicit indexing. Arguments are taken sequentially starting from the first position.

```java
String message = String.format(
        "Name=%s, age=%d, active=%b",
        "An",
        28,
        true
);

System.out.println(message);
// Name=An, age=28, active=true
```

Conversions that take arguments consume the next implicit position:

1. `%s` takes the first argument.
2. `%d` takes the second argument.
3. `%b` takes the third argument.

If the format string has more specifiers than arguments, Formatter throws `MissingFormatArgumentException`.

Implicit indexing is concise and suitable when a template uses each argument exactly once in its natural order.

## 4. Explicit indexing: selecting arguments with n$

Explicit index has the form `%n$`, where `n` is a position starting from 1:

```java
String message = String.format(
        "%2$s (%1$d years)",
        5,
        "Java"
);

System.out.println(message);
// Java (5 years)
```

In the example:

- `%2$s` takes the second argument.
- `%1$d` takes the first argument.
- Arguments can be referenced in any order.
- An argument can be used multiple times.

Explicit indexing is useful when:

- The same value appears in multiple positions.
- The template needs to change word order across languages.
- A message has a complex structure.
- You want to avoid depending on the implicit consumption order of specifiers.

Indexing is one-based: the first argument is `1$`, not `0$`.

## 5. Reusing an argument with the < flag

The `<` flag tells the current format specifier to reuse the argument of the immediately preceding format specifier that takes an argument. This flag does not write a new index.

```java
String message = String.format(
        "Name=%s, uppercase=%<S, quoted=[%<s]",
        "Linh"
);

System.out.println(message);
// Name=Linh, uppercase=LINH, quoted=[Linh]
```

Interpretation:

- `%s` uses the first argument.
- `%<S` reuses the exact argument just used, but conversion `S` converts the result to uppercase.
- `%<s` continues to reuse that same argument.

There is no need to pass the string `"Linh"` three times. One argument is referenced multiple times.

The `<` flag is especially useful when a value needs multiple consecutive representations, such as lowercase/uppercase names, decimal/hex numbers, or dates in multiple formats.

## 6. Explicit index combined with relative indexing

The `<` flag can also reuse an argument selected by an explicit index:

```java
String message = String.format(
        java.util.Locale.US,
        "Amount=%1$,.2f; rounded=%<.0f",
        1234567.89
);

System.out.println(message);
// Amount=1,234,567.89; rounded=1234568
```

Here:

- `%1$,.2f` selects the first argument, formats two decimal places, and uses the grouping separator.
- `%<.0f` reuses the argument from the previous specifier, rounding to zero decimal places.

Once an argument is selected by `n$`, `<` can be used in the next specifier to keep the same argument while changing flags, width, precision, or a compatible conversion.

In each specifier, choose either explicit index or the `<` flag; do not write both selection methods in the same specifier.

## 7. Relative indexing uses the argument of the previous specifier, not the previous argument in the array

The `<` flag does not mean stepping back one position in the argument list. It reuses **the argument referenced by the most recent preceding format specifier that takes an argument**.

```java
String message = String.format(
        "%3$s | %<S | %1$d",
        12,
        "unused",
        "ready"
);

System.out.println(message);
// ready | READY | 12
```

- `%3$s` selects the third argument.
- `%<S` reuses the third argument, not the second argument.
- `%1$d` then selects the first argument.

Thus, relative indexing follows the most recent reference, not based on the arithmetic position of the argument.

For readability, place specifiers using `<` immediately after the specifier that selected the argument it needs to reuse.

## 8. The three indexing modes can be mixed, with caution

Formatter allows implicit indexing, explicit indexing, and relative indexing to appear together in a single format string. However, the implicit index has its own counter: explicit index and relative index do not advance the next implicit position.

```java
String message = String.format(
        "explicit=%2$s, implicit=%s, repeat=%<s, first=%1$s",
        "A",
        "B"
);

System.out.println(message);
// explicit=B, implicit=A, repeat=A, first=A
```

Interpretation:

1. `%2$s` selects the second argument via explicit index.
2. `%s` still takes the first implicit argument.
3. `%<s` reuses the argument of the immediately preceding specifier, which is the first implicit argument.
4. `%1$s` selects explicit index one.

Although valid, mixing multiple modes makes templates hard to inspect. For format strings with many arguments, prefer using explicit indices consistently so readers clearly see where each value comes from.

## 9. Implicit index is not incremented by specifiers that take no arguments

Two common format specifiers do not take arguments:

- `%%`: prints a percent character.
- `%n`: prints a platform-appropriate newline character.

They do not consume an implicit position:

```java
String message = String.format(
        "Progress: %s%% %nNext: %s",
        "75",
        "complete"
);

System.out.print(message);
```

Here:

- The first `%s` takes the first argument.
- `%%` prints a percent sign and takes no argument.
- `%n` inserts a newline and takes no argument.
- The last `%s` takes the second argument.

Do not confuse the number of `%` signs appearing in a format string with the number of arguments to pass. Only conversions that take arguments consume arguments.

## 10. Reusing the same argument with different conversions

An argument can be formatted with multiple conversions compatible with its type:

```java
int number = 255;

String message = String.format(
        "decimal=%1$d, hex=%<x, octal=%<o",
        number
);

System.out.println(message);
// decimal=255, hex=ff, octal=377
```

All three specifiers use the same argument:

- `%1$d`: decimal integer.
- `%<x`: hexadecimal integer.
- `%<o`: octal integer.

Another example with date/time:

```java
import java.util.Date;

Date now = new Date();

String message = String.format(
        "date=%1$tF, time=%<tT",
        now
);
```

`%1$tF` and `%<tT` share the same date/time object, but produce two different representations.

Not every conversion is compatible with every data type. If the same argument is reused with an invalid conversion, Formatter throws an exception instead of arbitrarily casting types.

## 11. Reusing does not create a copy of the argument

Relative indexing only re-references the same value in the argument list. It does not clone the object and does not take a snapshot of object state.

```java
StringBuilder text = new StringBuilder("start");

String message = String.format(
        "first=%1$s, again=%<s",
        text
);
```

Both specifiers reference the same `StringBuilder` object. Formatting invokes converting the object to a string per conversion `s`; it does not turn the object into two independent copies.

If a mutable object is modified concurrently by another thread during formatting, the displayed content depends on object state and how `toString()` is implemented. Formatter does not automatically synchronize passed objects.

When logging consistent state is needed, create an immutable snapshot or fetch data under appropriate synchronization before formatting.

## 12. Unselected arguments do not have to be used

Explicit indexing allows skipping some arguments:

```java
String message = String.format(
        "id=%1$d, owner=%3$s",
        42,
        "not displayed",
        "Mai"
);

System.out.println(message);
// id=42, owner=Mai
```

The second argument is not referenced in the format string. Formatter does not require every argument to be used.

The reverse is not true: if a specifier references a non-existent position, a missing argument error will occur. For example, `%4$s` requires at least four arguments.

Skipping arguments can be useful when sharing a single data list across multiple templates, but avoid passing many unrelated values that make the call hard to read.

## 13. Missing arguments and conversion type mismatches

Formatter checks argument counts and data types at runtime.

```java
String.format("%2$s", "only-one");
// MissingFormatArgumentException

String.format("%d", "not-a-number");
// IllegalFormatConversionException
```

Common errors:

| Exception | Common cause |
|---|---|
| `MissingFormatArgumentException` | Specifier requires an argument but there is no corresponding argument or no previous argument to reuse |
| `IllegalFormatConversionException` | Argument type is incompatible with conversion |
| `IllegalFormatFlagsException` | Invalid combination of flags for the format specifier |
| `UnknownFormatConversionException` | Unsupported conversion |
| `DuplicateFormatFlagsException` | A flag is repeated in an invalid way |

Do not catch `IllegalFormatException` and ignore it to hide template errors. Format strings are usually constants or configurations; test templates with unit tests and handle configuration errors at appropriate boundaries.

## 14. The < flag requires a previous argument to reuse

The `<` flag is only valid when there is a preceding format specifier that takes an argument to serve as the reuse source.

```java
String.format("%<s", "value");
// MissingFormatArgumentException
```

There is no previous argument to reference, so Formatter cannot fulfill the request.

Another example:

```java
String.format("%% %<s", "value");
```

`%%` only prints a percent sign and does not select an argument. Therefore, it does not establish an argument for `%<s` to reuse; the relative specifier has no valid source.

Easy rule to remember: place `<` after a specifier that actually selected an argument. Do not use it after `%%` or `%n` expecting to reuse an argument.

## 15. Choose either explicit index or the < flag for each specifier

Explicit index selects an argument by position; the `<` flag re-selects the argument of the previous specifier that took an argument. To keep templates readable and avoid confusing reference structures, choose one way for each specifier.

Two valid ways of writing:

```java
String byIndex = String.format("%1$s", "value");
String byReuse = String.format("%s %<s", "value");
```

The first selects an explicit index. The second selects the first implicit argument and reuses it with `<`.

## 16. Argument index is part of the template, not a Java array index

Arguments are numbered by their position in the varargs list received by the Formatter call. Indices in a format string start from 1; Java array indices start from 0.

```java
Object[] arguments = {
        "Mai",
        31,
        true
};

String message = String.format(
        "name=%1$s age=%2$d active=%3$b",
        arguments
);
```

Mapping:

| Format index | Java array index | Value |
|---:|---:|---|
| `1$` | `0` | `"Mai"` |
| `2$` | `1` | `31` |
| `3$` | `2` | `true` |

This is an easy point of confusion when format strings are generated from metadata or field lists. If converting an index from code to a format template, remember to convert from zero-based to one-based.

## 17. Varargs and passing an array as a single argument

APIs like `String.format(String, Object...)` accept arguments as varargs. If an `Object[]` array is passed, the compiler may use that array itself as the varargs list, meaning the array elements become separate arguments.

```java
Object[] values = { "A", "B" };

String message = String.format("%1$s-%2$s", values);
// A-B
```

If you want to pass the array itself as **a single object**, cast the array to `Object`:

```java
Object[] values = { "A", "B" };

String message = String.format("%1$s", (Object) values);
```

The `%s` conversion will invoke the array object's string representation, and will not automatically print elements nicely like a list. If you want readable content, use `Arrays.toString(values)` or build a string before calling Formatter.

When writing wrapper APIs accepting `Object... args`, keep the intent clear: whether the caller is passing an argument list or an array as a single value.

## 18. String.format, Formatter.format, and printf use the same rules

Common formatting APIs use the same argument index and relative reuse syntax:

```java
String text = String.format(
        "value=%1$d, hex=%<x",
        255
);

java.util.Formatter formatter = new java.util.Formatter();
try {
    formatter.format("value=%1$d, hex=%<x", 255);
    String buffered = formatter.toString();
} finally {
    formatter.close();
}

System.out.printf(
        "value=%1$d, hex=%<x%n",
        255
);
```

The main difference lies in the output destination:

- `String.format`: returns a String.
- `Formatter.format`: writes to the Appendable/destination managed by Formatter.
- `PrintStream.printf`: writes directly to a PrintStream such as `System.out`.

You do not need to relearn argument index syntax for each API. However, you must manage the Formatter's lifecycle if it holds resources like streams or writers; do not close a Formatter wrapping output that other code still needs to use.

## 19. Using explicit indices for multilingual messages

When a template is translated, word order in the sentence may change. Explicit indexing allows keeping data mapping stable while changing display positions.

```java
Object[] args = { "Lan", 3, "reports" };

String english = String.format(
        "%1$s has %2$d new %3$s",
        args
);

String alternateOrder = String.format(
        "%3$s: %2$d new items for %1$s",
        args
);
```

Both templates reference the same three arguments, but the sentence order is different.

For real-world internationalized applications, consider using `ResourceBundle` to manage templates per locale and `String.format(Locale, ...)` when you need to control conversion locale. Explicit indexing makes translated templates flexible, but does not replace the translation and per-locale testing process.

## 20. Locale does not change how arguments are selected

Locale affects how certain values are represented, such as decimal separators, grouping separators, or month names. It does not change argument index rules.

```java
import java.util.Locale;

double amount = 12345.67;

String us = String.format(
        Locale.US,
        "amount=%1$,.2f, again=%<.2f",
        amount
);

String germany = String.format(
        Locale.GERMANY,
        "amount=%1$,.2f, again=%<.2f",
        amount
);
```

Both format strings select the same first argument and reuse it in the second specifier. Grouping and decimal separators may differ by locale.

If the result is used for machine-to-machine protocols, fixed-format files, or data requiring stable parsing, choose an explicit locale instead of relying on the environment's default locale.

## 21. Reusing an argument is not synonymous with reusing the formatted result

Each format specifier still performs its own conversion. The `<` flag reuses the **input argument**; it does not cache the previous conversion result to copy verbatim.

```java
String message = String.format(
        "raw=%1$s, upper=%<S, clipped=%<.3s",
        "Java"
);

System.out.println(message);
// raw=Java, upper=JAVA, clipped=Jav
```

The three conversions read the same argument but produce three different representations. Each specifier's width, precision, flags, and conversion are applied independently.

This allows reusing data while creating multiple display forms. If a business transformation should only be computed once, compute the result in code and pass the computed value into Formatter.

## 22. Designing maintainable format strings

Some rules to keep templates clear:

- Use implicit indexing for short, simple strings where each argument is used once in order.
- Use explicit indexing for templates with reordered fields, arguments used multiple times, or translation support.
- Use `<` when the immediately following specifier needs to reuse the just-referenced argument.
- Avoid mixing all three modes in long templates without reason.
- Choose conversions compatible with actual types.
- Make format strings constants or tested templates, rather than arbitrarily concatenating user data.
- Test cases of missing arguments, wrong types, and supported locales.
- When templates are stored outside code, validate them before using them in critical flows.

A template can be syntactically valid yet semantically wrong, such as accidentally using `%2$s` for the name field and `%1$s` for the status field. Unit tests should check expected output, not just the absence of exceptions.

## 23. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `0$` for the first argument | Invalid index | Use `1$` |
| Thinking `<` steps back one position in the array | Reuses the wrong value | It reuses the argument of the preceding specifier that took an argument |
| Using `<` at the start of a format string | No previous argument to reference | Select an argument first via implicit or explicit index |
| Using `<` after `%%` or `%n` | Preceding specifier did not select an argument | Place the relative specifier after a specifier that takes an argument |
| Using explicit index and `<` in the same specifier | Confusing reference structure, easy to deviate from intent | Choose one referencing method |
| Thinking explicit index advances the implicit cursor | Implicit specifiers grab wrong positions | Remember implicit indexing has its own counter |
| Forgetting `%%` takes no argument | Misaligned argument mapping | Only conversions that take arguments consume arguments |
| Confusing format index with array index | Grabs wrong element | Format indices start from 1, array indices from 0 |
| Passing `Object[]` intending it as a single argument | Array is unpacked into varargs list | Cast `(Object) array` |
| Reusing an argument with an incompatible conversion | IllegalFormatConversionException | Choose a type-appropriate conversion |
| Thinking `<` reuses the old result string | Misunderstands semantics | Each specifier runs its own conversion on the same argument |
| Using default locale for fixed output | Output differs across environments | Pass an explicit Locale |
| Letting user data control format string | Exceptions or unintended formatting | Keep templates controlled and validated |

## 24. Practice exercises

**Context:** A system generates report messages, logs, and user notifications using the same data list. It needs to reorder fields and reuse values without duplicating the argument list.

### Exercise A — Implicit and explicit index

1. Create a template using `%s`, `%d`, `%b`.
2. Convert the template to explicit indices.
3. Change display order while keeping the argument list unchanged.
4. Omit an argument that does not need to be displayed.
5. Explain why indices start from 1.

### Exercise B — Relative reuse

1. Format a string using `%s`.
2. Use `%<S` to display it again in uppercase.
3. Use `%<.3s` to truncate the same argument.
4. Reuse an integer in decimal/hex/octal.
5. Try placing `%<s` at the beginning of the template and explain the exception.

### Exercise C — Mixing the three indexing modes

1. Create a template containing explicit index, implicit index, and relative index.
2. Predict which argument each specifier uses.
3. Run the format and compare the results.
4. Change specifier order and re-predict the implicit cursor.
5. Rewrite the template using consistent explicit indices for maintainability.

### Exercise D — Array arguments and varargs

1. Create an `Object[]` containing name, age, and status.
2. Pass the array directly to `String.format`.
3. Use `%1$s`, `%2$d`, `%3$b` to access each element.
4. Cast the array to `Object` to pass the whole array as a single argument.
5. Compare the two call styles and explain varargs.

### Exercise E — Multilingual templates

1. Create an argument array for a user notification.
2. Write two format strings with different field orders using explicit indices.
3. Use Locale.US and Locale.GERMANY for a numeric value.
4. Test exact output in each locale.
5. Create tests for MissingFormatArgumentException and IllegalFormatConversionException.

**Completion criteria:** correctly explain the three indexing modes, accurately predict selected arguments, use `<` in the right positions, understand interaction with varargs/arrays, and build testable templates.

## 25. Key takeaways

- Format specifiers have the form `%[argument_index$][flags][width][.precision][tT]conversion`.
- Explicit indices use `n$`, starting from 1; the first argument is `1$`.
- Implicit indexing takes the next argument; the separate implicit counter is not incremented by explicit or relative indices.
- The `<` flag reuses the argument of the immediately preceding specifier that took an argument; it does not step back one position in the array.
- An argument can be referenced multiple times with different conversions, widths, or precisions.
- `%%` and `%n` do not consume arguments.
- Choose either explicit index or `<` for each specifier; `<` requires a preceding specifier that took an argument.
- Formatter matches argument positions against the varargs list; one-based format indices differ from zero-based array indices.
- When passing `Object[]` to varargs, the array is normally used as the argument list; cast `(Object) array` if you want to pass the array itself as a single value.
- Relative reuse does not clone objects and does not save previous conversion results; each specifier re-formats the same argument.
- Use explicit indices consistently for complex or multilingual templates; use implicit indexing for simple cases.
- Choose an explicit Locale when output needs to be stable across environments and test templates to catch runtime errors.

### Standard references

- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html)
- [Java SE API — String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...))
- [Java SE API — PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...))
- [Java SE API — IllegalFormatException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html)
- [Java SE API — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html)