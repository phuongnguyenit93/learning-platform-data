# Handling null Values and Mismatched Arguments

## 1. Distinguishing null and mismatched argument types

`Formatter` accepts arguments as `Object...`, then checks each argument against the conversion specifier in the format string. The compiler usually cannot confirm that `%d` receives an integer or `%f` receives a floating-point number. Many errors only surface at runtime.

Two cases must be distinguished:

- **Null argument:** there is no object to convert. Formatter has separate null-handling rules for each conversion group.
- **Non-null argument of the wrong type:** the object exists but is incompatible with the conversion, such as passing the string `"42"` to `%d`. This case typically causes `IllegalFormatConversionException`.

Null is not synonymous with wrong type. For most conversions, Formatter can print the string `null` when the argument is null. Only `%b` has a special rule: a null argument produces `false`.

This lesson belongs to the **Formatter and printf** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on how null is handled per conversion, nullable boxed primitives, null varargs arrays, missing/extra arguments, type mismatches, custom `Formattable`, data validation before formatting, and how to test format strings. This is knowledge of `java.util.Formatter` from Java 5 and still applies in modern Java.

## 2. Null rules by conversion group

For valid conversions, Formatter has predefined null rules:

| Conversion | When argument is null |
|---|---|
| `%s` and `%S` | Prints `null`; uppercase form may become `NULL` |
| `%h` and `%H` | Prints `null` |
| `%b` and `%B` | Prints `false` or `FALSE` |
| `%c` and `%C` | Prints `null` |
| `%d`, `%o`, `%x` | Prints `null` |
| `%e`, `%f`, `%g`, `%a` | Prints `null` |
| `%t` and `%T` group | Prints `null` |

Example:

~~~java
System.out.printf(
    "name=%s, enabled=%b, count=%d, ratio=%.2f%n",
    null,
    null,
    null,
    null
);
~~~

Sample output:

~~~text
name=null, enabled=false, count=null, ratio=null
~~~

This does not mean every null value is appropriate for business logic. A financial report with a null amount usually needs to display a placeholder or report a clear data error rather than letting readers mistake null for a valid value.

Distinguish two decisions: how Formatter can represent null and whether the application permits null data at that position.

## 3. Special rules of %b and %B

`%b` does not convert strings into booleans. It checks the type and null state of the argument:

- A null argument produces `false`.
- An argument of type `Boolean` produces the value of that Boolean.
- Any non-null argument of another type produces `true`.

Example:

~~~java
System.out.printf("%b%n", Boolean.TRUE);
System.out.printf("%b%n", Boolean.FALSE);
System.out.printf("%b%n", "false");
System.out.printf("%b%n", null);
~~~

Result:

~~~text
true
false
true
false
~~~

The third line is often surprising: the string `"false"` is a non-null object, not a Boolean, so `%b` prints `true`. Formatter does not call `Boolean.parseBoolean()`.

If input data is a string and needs to be interpreted as a boolean, parse or validate it beforehand:

~~~java
String raw = "false";
boolean enabled = Boolean.parseBoolean(raw);

String message = String.format("enabled=%b", enabled);
~~~

`%B` applies uppercase form to the result, such as `TRUE` or `FALSE`. Do not use `%b` to check whether a string's content is `"true"`.

## 4. Null with %s, %S, and Formattable

`%s` is a general conversion so it is often used to display objects. Rules:

- Null is represented as the string `null`.
- If the object implements `Formattable`, Formatter invokes the object's `formatTo` method.
- If the object does not implement `Formattable`, Formatter uses `toString()`.
- `%S` uppercases the result according to the locale in use.

Example:

~~~java
String displayName = null;

System.out.printf("name=%s%n", displayName);
System.out.printf("name=%S%n", displayName);
~~~

Result:

~~~text
name=null
name=NULL
~~~

Null has no `toString()` method to invoke. Formatter handles null directly so no NullPointerException is thrown merely from using `%s` with a null argument.

### Formattable does not change the rule for null

A class can implement `Formattable` to decide its own representation. When the argument is an instance of that class, `%s` can call `formatTo(Formatter, flags, width, precision)`. The custom class is responsible for handling flags, width, and precision per its contract.

If the passed argument itself is null, Formatter prints `null`; there is no instance on which to call `formatTo`. This differs from when an instance exists while a field inside the instance is null: in that case, the class's `formatTo` or `toString()` decides how to represent that field.

Do not assume every object formats itself the same way just because both use `%s`. For sensitive data, check how the class defines `toString()` or `Formattable` before putting the object into logs.

## 5. Null with numeric and character conversions

Numeric and character conversions also represent null as the string `null`:

~~~java
Integer quantity = null;
Double rate = null;
Character marker = null;

String line = String.format(
    "quantity=%d, rate=%f, marker=%c",
    quantity,
    rate,
    marker
);

System.out.println(line);
~~~

Output:

~~~text
quantity=null, rate=null, marker=null
~~~

This differs from some ordinary Java operations: passing a null wrapper as an argument to a varargs method does not force unboxing it. Formatter receives the null reference and applies the conversion's null rule.

If code unboxes before calling Formatter, NullPointerException can still occur:

~~~java
Integer quantity = null;

int primitive = quantity; // NullPointerException trước khi format
System.out.printf("%d%n", primitive);
~~~

Similarly, expressions like `quantity + 1` require unboxing and will fail if quantity is null. Formatter cannot handle an exception that already occurred before the format call started.

For business logic requiring a number, check for null before formatting. For optional data, decide on a placeholder, empty string, or missing-data label.

## 6. Null with date/time conversions

The `%t`/`%T` date/time conversion group also represents null arguments as `null`:

~~~java
java.util.Date createdAt = null;

String message = String.format(
    "createdAt=%tF %tT",
    createdAt,
    createdAt
);

System.out.println(message);
~~~

Result:

~~~text
createdAt=null null
~~~

When the argument is non-null, it still must belong to a date/time type supported by Formatter. For example, a string `"2026-12-05"` is not automatically parsed into a date just by being passed to `%tF`.

In modern code, if the application uses `java.time`, pass a time object supported by Formatter or format via `DateTimeFormatter` per domain rules. Do not use format specifiers as a parser.

## 7. Null format string differs from null argument

Null in the format string position is a completely different error from null in the argument position.

A call with a null argument:

~~~java
String value = String.format("%s", (Object) null);
~~~

The call above produces the string `null`.

Meanwhile:

~~~java
String value = String.format(null);
~~~

A null format string cannot describe how to format, so the call throws `NullPointerException`. Formatter cannot infer the format string from arguments.

If the format string comes from configuration, validate it immediately when loading configuration. If the format string is required:

~~~java
if (format == null) {
    throw new IllegalArgumentException("format không được null");
}

String result = String.format(format, arguments);
~~~

Use an exception type appropriate for the application's API contract. If null is an internal programming error, choose a consistent fail-fast approach; if it is configuration data, the message should clearly identify the missing configuration key.

## 8. A null argument vs. a null varargs array

Formatting methods accept arguments as varargs `Object...`. Distinguish:

1. An element in the argument list has a null value.
2. The `Object[]` array itself holding the argument list is null.

Passing a single null argument explicitly:

~~~java
String value = String.format(
    "value=%s",
    (Object) null
);
~~~

The result is `value=null`.

If passing a null varargs array variable directly:

~~~java
Object[] arguments = null;
String value = String.format("value=%s", arguments);
~~~

Formatter receives a null argument array instead of an array with one null element. Processing may throw NullPointerException when the library iterates the argument list.

To pass a single null element, cast to `Object` as in the first example. To represent no arguments, pass an empty array or call a format string needing no placeholders:

~~~java
String noArguments = String.format("Ready");
String emptyArguments = String.format("Ready", new Object[0]);
~~~

Avoid ambiguous calls with literal `null` in the varargs position. Explicitly writing the argument type helps both readers and the compiler understand the exact intent.

## 9. Missing arguments and extra arguments

Each conversion specifier consumes one argument, except specifiers needing no argument such as `%%` and `%n`.

If the format string needs more arguments than passed, Formatter throws `MissingFormatArgumentException`:

~~~java
String result = String.format(
    "name=%s, age=%d",
    "An"
);
~~~

Here `%d` has no corresponding argument.

If there are more arguments than specifiers consume, extra arguments are ignored:

~~~java
String result = String.format(
    "name=%s",
    "An",
    25,
    true
);
~~~

The result is `name=An`. The arguments `25` and `true` are not automatically appended to the end of the string.

Ignoring extra arguments can make call-site bugs hard to notice. If a business API requires an exact field count, validate the count before calling Formatter or use a strongly typed message-building class.

### Invalid argument index

Explicit argument indices start from 1:

~~~java
String result = String.format("%0$s", "An");
~~~

Index 0 is invalid and causes `IllegalFormatArgumentIndexException`.

If the index exceeds the available argument count, Formatter cannot find the corresponding argument and throws `MissingFormatArgumentException`.

## 10. Wrong argument type: IllegalFormatConversionException

Null is handled by its own rules. A non-null object that is incompatible with the conversion causes `IllegalFormatConversionException`.

Example:

~~~java
String result = String.format(
    "age=%d",
    "twenty"
);
~~~

`%d` requires a supported integer type; the string `"twenty"` is not parsed automatically.

Some type mismatch cases:

| Conversion | Mismatched argument | Why |
|---|---|---|
| `%d` | `"42"` | String is not a supported integer type |
| `%f` | `"3.14"` | String is not a supported floating-point type |
| `%c` | An arbitrary object | Not a character or supported numeric type |
| `%tF` | `"2026-12-05"` | String is not automatically parsed into a date |
| `%x` | An object that is not a supported integer type | Hexadecimal conversion requires an appropriate integer value |

Do not rely on a class extending `Number` to conclude every numeric conversion accepts it. Formatter has a list of supported types for each conversion. When needed, explicitly convert to an appropriate standard type before formatting.

## 11. Parse data before formatting

Formatter is a tool for converting values into text, not a parser. If input is a string, parse and handle errors beforehand:

~~~java
String rawAge = "42";

int age = Integer.parseInt(rawAge);

String message = String.format(
    "age=%d",
    age
);
~~~

If data can be invalid:

~~~java
String rawAge = "unknown";
String message;

try {
    int age = Integer.parseInt(rawAge);
    message = String.format("age=%d", age);
} catch (NumberFormatException e) {
    message = String.format("age=%s", "not available");
}
~~~

Do not pass numeric strings directly to `%d` or `%f` expecting Formatter to convert types automatically. Type conversion should happen at the parse step, where the application can determine whether data is valid.

For exact decimal numbers, consider `BigDecimal` and business rounding rules. For dates/times, parse using an appropriate date/time API before formatting.

## 12. Handling null according to business contract

There are three common ways to handle null, depending on its meaning:

**Null is allowed and needs to be shown clearly:** use the conversion directly if the string `null` suits readers.

~~~java
String display = String.format("nickname=%s", nickname);
~~~

**Null is allowed but needs a friendly placeholder:** normalize the value before formatting.

~~~java
String safeNickname = nickname == null
    ? "(chua cap nhat)"
    : nickname;

String display = String.format(
    "nickname=%s",
    safeNickname
);
~~~

**Null is invalid:** validate and report an error before formatting.

~~~java
if (accountId == null) {
    throw new IllegalArgumentException(
        "accountId là bắt buộc"
    );
}

String display = String.format(
    "account=%s",
    accountId
);
~~~

Do not pick a single blanket policy for all fields. An optional description might accept a placeholder, whereas a transaction ID or monetary amount might be mandatory.

Keep null rules at the domain layer or data boundary. If every Formatter call decides differently, messages can become inconsistent and data errors obscured.

## 13. Common exceptions when formatting

Formatting errors are usually unchecked exceptions in the `IllegalFormatException` group. The table below focuses on errors directly related to arguments:

| Exception | Cause | How to handle |
|---|---|---|
| `MissingFormatArgumentException` | Missing argument for specifier or referencing non-existent index | Match format string against arguments list |
| `IllegalFormatConversionException` | Argument type incompatible with conversion | Parse or convert to a supported type |
| `IllegalFormatArgumentIndexException` | Invalid argument index, e.g., 0 | Use indices starting from 1 |
| `UnknownFormatConversionException` | Unsupported conversion or malformed format string | Fix format string, do not use arbitrary input as format |
| `IllegalFormatPrecisionException` | Precision invalid for conversion | Choose precision per conversion type |
| `FormatFlagsConversionMismatchException` | Flag incompatible with conversion | Remove flag or change conversion |
| `NullPointerException` | Format string or varargs array is null in invalid call | Check format and how varargs are passed |

A single null argument does not necessarily cause an exception. For example, `%s`, `%d`, or `%f` can print `null`; `%b` prints `false`. Do not catch `NullPointerException` to handle a null argument that Formatter already supports.

Do not catch `IllegalFormatException` and return an empty string without recording the error. A malformed format string is usually a configuration error or programming bug that must be caught early.

## 14. Testing format strings before use

Fixed format strings in source code can be verified with tests. A test suite should cover:

- Normal data with correct types.
- Null for every conversion the application actually uses.
- Edge values such as negative numbers, very large numbers, empty strings, and long strings.
- Supported locales.
- Missing, extra, or mistyped arguments in helpers accepting dynamic formats.
- Format strings with argument indices and reuse flags.

Simple test example without a specific framework:

~~~java
String actual = String.format(
    "name=%s, active=%b, count=%d",
    "An",
    Boolean.TRUE,
    Integer.valueOf(3)
);

if (!"name=An, active=true, count=3".equals(actual)) {
    throw new AssertionError(actual);
}
~~~

With null:

~~~java
String actual = String.format(
    "name=%s, active=%b",
    (Object) null,
    (Object) null
);

if (!"name=null, active=false".equals(actual)) {
    throw new AssertionError(actual);
}
~~~

In real projects, use the project's test framework and place tests alongside formatting helpers. Tests should check both output content and expected error cases.

## 15. Do not use user data as format strings

The format string dictates how `%` signs are interpreted. If untrusted content is used directly as the format:

~~~java
String userInput = "Hello %s %s";
String result = String.format(userInput, "An");
~~~

The call above lacks an argument for the second specifier and causes `MissingFormatArgumentException`.

If user input contains other conversions, it can cause Formatter to interpret an argument unexpectedly or throw an error. Keep format strings controlled by the program and pass input as an argument:

~~~java
String userInput = "Hello %s %n";
String result = String.format(
    "Message: %s",
    userInput
);
~~~

Here `%s` inside the input data is just normal characters. Formatter does not recursively parse argument content as a new format string.

If the result is placed into HTML, SQL, shell, or URLs, escaping or parameterization appropriate for that destination is still needed. Formatter is not an injection prevention mechanism for those contexts.

## 16. Formatting objects and toString can be surprising

`%s` calls `Formattable.formatTo` or `toString()` depending on the object. Therefore, the output depends on how the class defines its representation:

- One object might print only a short name.
- Another object might print all fields.
- Another object might accidentally put tokens or internal info into logs.
- Another object might return a very long string or unstable representation.

Do not use `%s` on sensitive objects without reviewing `toString()`. Create a DTO or dedicated display method containing only permitted fields:

~~~java
String safeUser = user.getDisplayName();

String logLine = String.format(
    "user=%s",
    safeUser
);
~~~

For arrays, `%s` normally calls `toString()` of the array object itself and does not automatically list elements. If you want to display array contents, use `Arrays.toString` or `Arrays.deepToString` for nested arrays, then pass the result into `%s`.

## 17. Decision table for handling null and mismatches

| Situation | Formatter behavior | How the application should decide |
|---|---|---|
| Null with `%s` | Prints `null` | Keep as-is or substitute placeholder |
| Null with `%b` | Prints `false` | Determine whether null truly equals false in the domain |
| Null with `%d`/`%f` | Prints `null` | Validate if the number is required |
| Null with `%t` | Prints `null` | Display missing-time label if appropriate |
| String `"42"` with `%d` | Type mismatch | Parse into number beforehand |
| String `"false"` with `%b` | Prints `true` because string is non-null | Parse into Boolean beforehand |
| Missing argument | `MissingFormatArgumentException` | Check argument counts and indices |
| Extra arguments | Extra arguments are ignored | Review call sites if extra args are unintended |
| Null format string | `NullPointerException` | Validate format before calling |
| Null varargs array | Can throw `NullPointerException` | Pass empty array or explicitly cast a single null element |

This table is a policy selection guide and does not replace each conversion's contract. When using special flags, width, or precision, additionally verify validity of the format combination.

## 18. Common mistakes

| Mistake | Consequence | How to handle |
|---|---|---|
| Thinking every null causes `NullPointerException` | Overlooking null rules supported by Formatter | Distinguish null arguments from null format strings |
| Thinking `%b` parses string `"false"` | String `"false"` displays as `true` | Parse boolean before formatting |
| Thinking `%d` auto-parses numeric strings | `IllegalFormatConversionException` | Use `Integer.parseInt` or an appropriate numeric type |
| Thinking null wrappers always unbox when passed to varargs | Mispredicting behavior | Formatter receives null wrapper as a null object |
| Unboxing wrapper before formatting without checking | NullPointerException occurs before Formatter | Validate or use placeholders |
| Passing ambiguous `null` literal to varargs | May unintentionally pass a null array | Cast `(Object) null` when intending a single null argument |
| Missing arguments without tests | Errors only appear at runtime | Test format strings with representative datasets |
| Passing extra arguments thinking they auto-append | Data is ignored | Check argument count contracts |
| Using user input as format string | Specifier errors or unexpected interpretation | Use fixed formats and pass input as arguments |
| Trusting `%s` always creates a safe representation | Potential leaks via `toString()` | Use representations with filtered fields |
| Catching all runtime exceptions and returning empty string | Hides configuration and programming errors | Report errors clearly and fix format/arguments |

## 19. Practical example: formatting a profile with optional fields

The following example separates mandatory and optional data before formatting:

~~~java
public final class ProfileMessage {

    public static String format(
            String accountId,
            String displayName,
            Integer age,
            Boolean active) {

        if (accountId == null || accountId.length() == 0) {
            throw new IllegalArgumentException(
                "accountId là bắt buộc"
            );
        }

        String safeName = displayName == null
            ? "(chua cap nhat)"
            : displayName;

        String ageText = age == null
            ? "unknown"
            : String.format("%d", age);

        String activeText = active == null
            ? "not set"
            : String.format("%b", active);

        return String.format(
            "account=%s, name=%s, age=%s, active=%s",
            accountId,
            safeName,
            ageText,
            activeText
        );
    }

    public static void main(String[] args) {
        String message = format(
            "ACC-100",
            null,
            null,
            Boolean.FALSE
        );

        System.out.println(message);
    }
}
~~~

Output:

~~~text
account=ACC-100, name=(chua cap nhat), age=unknown, active=false
~~~

The example does not let Formatter decide the entire meaning of null. Each field is handled per contract:

- `accountId` is mandatory so it is rejected if null or empty.
- `displayName` is optional so a placeholder is used.
- Null `age` is displayed with the label `unknown`.
- Null `active` is distinguished from `false` using the label `not set`.

This approach avoids ambiguity between "no data" and a valid boolean false value.

## 20. Self-check exercises

### Exercise 1 — Null with %s

What result does `String.format("name=%s", (Object) null)` produce?

**Answer:** `name=null`. Formatter represents null as the string `null` for `%s`.

### Exercise 2 — Null with %b

What result does `String.format("%b", (Object) null)` produce?

**Answer:** `false`. `%b` has a special rule for null.

### Exercise 3 — String false

Does `String.format("%b", "false")` return `false` or `true`?

**Answer:** `true`, because the argument is a non-null object that is not a Boolean. Formatter does not parse strings.

### Exercise 4 — Null wrapper

Does `Integer count = null; String.format("%d", (Object) count)` necessarily throw NullPointerException?

**Answer:** No. A null wrapper is passed as a null argument; `%d` represents `null`. NPE occurs if code unboxes count before calling Formatter.

### Exercise 5 — Type mismatch

Does `String.format("%d", "42")` automatically convert the string to the number 42?

**Answer:** No. It throws `IllegalFormatConversionException`. Parse the string to a number beforehand.

### Exercise 6 — Missing argument

A format string has two specifiers that consume arguments, but only one argument is passed. Which exception usually appears?

**Answer:** `MissingFormatArgumentException`.

### Exercise 7 — Null varargs

To pass exactly one null argument to `String.format`, which syntax is clear?

**Answer:** `String.format("%s", (Object) null)`. Casting tells the compiler this is one null element, not a whole null varargs array.

### Exercise 8 — Untrusted format string

Why should user input not be used directly as a format string?

**Answer:** `%` signs in input can be interpreted as conversion specifiers, causing errors or altering how arguments are consumed. Keep format strings fixed and pass input in argument positions.

## 21. Takeaways for applying in modern Java

**Null arguments and mismatched argument types are two different situations.** Formatter typically prints `null` for null in conversions like `%s`, `%h`, `%c`, `%d`, `%f`, and `%t`; `%b` specifically returns `false`. A wrapper like `Integer` can be null when passed into varargs without unboxing, though operations or assignments to primitives before formatting can throw `NullPointerException`.

Non-null arguments of the wrong type cause `IllegalFormatConversionException`; missing arguments cause `MissingFormatArgumentException`. A null format string and a null varargs array are call-level errors, distinct from a single null element. If you want to pass one null argument, use the `(Object) null` cast to express intent clearly.

Parse data before formatting, define whether null is allowed or required per field, keep format strings controlled by the program, and test null, type mismatch, missing/extra argument, locale, and edge value cases. Formatter only creates text representations; it does not replace business validation or escaping mechanisms for HTML, SQL, shell, and protocols.
