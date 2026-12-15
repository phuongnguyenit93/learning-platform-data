# Testing `String.formatted()`: Type Mismatches, Missing Arguments, and `Locale` Differences

## 1. Lesson Objectives

In Java 15, `String.formatted(Object... args)` lets you use a string itself as a format template:

```java
String result = "Code=%d; name=%s".formatted(15, "Java");
System.out.println(result); // Code=15; name=Java
```

This method remains supported in modern Java releases. What needs testing: **code can compile successfully yet formatting can still fail at runtime** if a placeholder does not match the argument type, an argument is missing, or the format string has invalid syntax. Furthermore, the same format string for numbers can return different strings depending on `Locale`.

After this lesson, you will be able to:

1. Write tests for valid cases and **type mismatches** (for example, `%d` receiving a `String`).
2. Write tests for **missing arguments**, out-of-range argument indices, and recognize that **extra arguments are normally ignored**.
3. Test output that depends on `Locale.Category.FORMAT` of `String.formatted`.
4. Choose `String.format(Locale, ...)` when output must remain stable for a specific `Locale`.
5. Separate errors caused by the format string, input data, and environment configuration to avoid flaky tests.

The context is **Testing** in the **Java 15** module, because `String.formatted` was added in Java 15. The `Formatter` rules and testing techniques below still apply today; they do not rely on deprecated behavior.

## 2. How Does `formatted` Actually Work?

Per the Java API, the call:

```java
String actual = "Number: %d".formatted(15);
```

is behaviorally equivalent to:

```java
String actual = String.format("Number: %d", 15);
```

It uses `java.util.Formatter` formatting syntax and returns a new `String`; it does not mutate the original template. Common format specifiers:

| Specifier | Typical compatible data | Example with `Locale.US` |
|---|---|---|
| `%s` | Many object types; uses string representation | `"Name: %s".formatted("Lan")` → `Name: Lan` |
| `%d` | Integral types supported by `Formatter`, such as `int`/`long`/`BigInteger` | `"%d".formatted(15)` → `15` |
| `%f` | Floating-point types supported, such as `double`/`float`/`BigDecimal` | `"%.2f".formatted(3.5)` → `3.50` |
| `%,.2f` | Floating-point number with grouping separator and 2 decimal digits | `1,234.50` for `1234.5` |
| `%%` | Literal percent sign, **consumes no argument** | `"100%%".formatted()` → `100%` |
| `%n` | OS-specific line separator, **consumes no argument** | Do not assume it is always `\n` |

**`%s` is relatively permissive**: an integer like `15` can also be formatted into `"15"`. Therefore, "wrong type" tests should prefer strict specifiers like `%d` or `%f`, avoiding the false conclusion that passing a number to `%s` always throws an exception.

**Distinguishing failure timing:** Java checks method call syntax and Java argument count at the `Object...` level, but it does not check compatibility between each placeholder and passed value at compile time. Most formatting errors surface **when `formatted(...)` runs**.

## 3. Test Group 1 — Passing the Wrong Data Type

### 3.1. `%d` Receives a `String`

```java
String output = "Code: %d".formatted("15");
```

Although `"15"` looks like a number, the passed object is still a `String`. `%d` does not automatically parse this string into a number. At runtime, `Formatter` throws:

```text
java.util.IllegalFormatConversionException
```

This is the **exception class name**, not a fixed full stack trace. A proper test should assert the **exact exception class**; do not depend on the exact wording of the error message.

### 3.2. `%f` Receives an Integer

```java
String output = "Score: %.1f".formatted(15);
```

`%.1f` requires a compatible floating-point type, while `15` is an `Integer` after boxing. This also produces `IllegalFormatConversionException`. Change the argument to `15.0`, `15.0f`, or a suitable `BigDecimal` instead of changing the format string just to make the test "pass" and hide a data contract mismatch.

### 3.3. Testing Specific Exceptions

With JUnit Jupiter, the core assertion is:

```java
assertThrows(
    IllegalFormatConversionException.class,
    () -> "Code: %d".formatted("15")
);
```

In a complete test source file you must import `assertThrows` and `IllegalFormatConversionException` (see Section 8). `IllegalFormatConversionException` is a subclass of `IllegalFormatException`; asserting the specific subclass usually gives better diagnostics than asserting only the parent class.

Other cases to distinguish:

- `"%s".formatted(15)` **succeeds**, returning `15`; it is not a type-mismatch case.
- `"%.2f".formatted(15.0)` **succeeds**, producing `15.00` under `Locale.US`.
- `"%d".formatted(15.0)` does **not** coerce `double` to `int`; it throws `IllegalFormatConversionException`.
- If the format string comes from external input, errors involving conversion characters or flags may also occur; that is a **template-error category** and should be tested separately.

## 4. Test Group 2 — Missing Arguments, Indices, and Extra Arguments

### 4.1. Missing Argument

```java
String output = "%s - %d".formatted("Java");
```

The template requires two values but receives only one. `Formatter` throws `MissingFormatArgumentException`. In this example, the exception's `getFormatSpecifier()` can confirm that the missing position is `%d`:

```java
MissingFormatArgumentException ex = assertThrows(
    MissingFormatArgumentException.class,
    () -> "%s - %d".formatted("Java")
);
assertEquals("%d", ex.getFormatSpecifier());
```

This is a strong test because it verifies both the **error type** and the offending specifier.

### 4.2. Out-of-Range Argument Index

```java
String output = "%2$s".formatted("Java");
```

`2$` means fetch the **second argument** (1-based indexing), yet only one argument is provided. Result: `MissingFormatArgumentException`. Checking `getFormatSpecifier()` can help pinpoint the invalid specifier.

### 4.3. Passing Extra Arguments

```java
String output = "%s".formatted("Java", "extra");
System.out.println(output); // Java
```

No exception is thrown: `Formatter` **ignores surplus arguments**. If the application requires every input argument to be consumed, exception-only tests **will not catch** this bug. Assert the output string and validate how templates and argument lists are constructed.

### 4.4. Distinguishing Placeholders from Literal Percent Signs

```java
String output = "Progress 100%%: %s".formatted("done");
System.out.println(output); // Progress 100%: done
```

`%%` consumes no argument, so only an argument for `%s` is needed. Writing stray `%` signs or invalid conversions like `%q` can trigger `UnknownFormatConversionException`. Testing invalid format templates differs from testing missing arguments. On the other hand, `%n` consumes no argument but depends on the environment's line separator; in cross-platform tests, use `System.lineSeparator()` or avoid comparing literal `\n` against `%n`.

## 5. Test Group 3 — `Locale` Changes the Output

### 5.1. Which `Locale` Does `String.formatted` Use?

`String.formatted(args)` is equivalent to `String.format(format, args)`. The `String.format` overload **without a `Locale` parameter** uses the default locale for **`Locale.Category.FORMAT`**, namely:

```java
Locale current = Locale.getDefault(Locale.Category.FORMAT);
```

Consequently, two machines or two test runs executing `"%,.2f".formatted(1234.5)` can produce different results if their locale configurations differ. `String.formatted` **has no overload taking a `Locale`**. Do not write `pattern.formatted(Locale.US, value)` expecting the first argument to select the locale: it will simply be treated as a format argument and may cause an error or wrong output.

Example for numeric value `1234.5` with the same `%,.2f` template:

| Locale | Expected result | Explanation |
|---|---|---|
| `Locale.US` | `1,234.50` | Comma for thousands separator; dot for decimal point |
| `Locale.GERMANY` | `1.234,50` | Dot for thousands separator; comma for decimal point |

The two results differ, yet **both are valid behavior**. Number formatting should be tested according to each locale's display requirements rather than applying a single snapshot to every region.

### 5.2. Explicitly Selecting a Locale: `String.format(Locale, ...)`

```java
String us = String.format(Locale.US, "%,.2f", 1234.5);
String de = String.format(Locale.GERMANY, "%,.2f", 1234.5);

System.out.println(us); // 1,234.50
System.out.println(de); // 1.234,50
```

When an application generates reports or wire strings that must be standardized, passing an explicit `Locale` makes tests predictable and independent of the runner machine's default locale.

### 5.3. Testing the Default Behavior of `formatted` Itself

To verify that `formatted` itself adapts to the locale, you can temporarily change the default `FORMAT` locale and then restore it:

```java
Locale before = Locale.getDefault(Locale.Category.FORMAT);
try {
    Locale.setDefault(Locale.Category.FORMAT, Locale.US);
    String us = "%,.2f".formatted(1234.5);

    Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
    String de = "%,.2f".formatted(1234.5);

    // Assert: us is "1,234.50", de is "1.234,50".
} finally {
    Locale.setDefault(Locale.Category.FORMAT, before);
}
```

**Important testing warning:** `Locale.setDefault(...)` mutates **JVM-wide shared state**. If multiple tests or threads run in parallel, they can interfere with one another. Always restore in a `finally` block; tests that mutate the default locale should run sequentially, use a shared resource lock, or run in an isolated JVM process. When you only need to verify formatting for two regions, prefer **`String.format(Locale, ...)`** without mutating global state.

## 6. Essential Test Case Matrix

| Case | Call / input | What to assert |
|---|---|---|
| Valid integer | `"ID=%d".formatted(15)` | `ID=15` |
| Type mismatch `%d` | `"ID=%d".formatted("15")` | `IllegalFormatConversionException` |
| Type mismatch `%f` | `"%.1f".formatted(15)` | `IllegalFormatConversionException` |
| Missing argument | `"%s-%d".formatted("A")` | `MissingFormatArgumentException` |
| Out-of-range index | `"%2$s".formatted("A")` | `MissingFormatArgumentException` |
| Extra argument | `"%s".formatted("A", "B")` | `A`; argument `B` is ignored |
| Literal percent sign | `"%% %s".formatted("A")` | `% A` |
| Explicit US | `String.format(Locale.US, "%,.2f", 1234.5)` | `1,234.50` |
| Explicit Germany | `String.format(Locale.GERMANY, "%,.2f", 1234.5)` | `1.234,50` |
| Default FORMAT = US | `"%,.2f".formatted(1234.5)` | `1,234.50` |
| Default FORMAT = Germany | `"%,.2f".formatted(1234.5)` | `1.234,50` |
| Invalid specifier | `"%q".formatted(15)` | `UnknownFormatConversionException` |

You do not need to put every case into a single test method. Separate **happy path**, **exception tests**, and **locale tests** so failures quickly pinpoint the cause.

## 7. Standalone Example Compilable and Runnable with Java 15+

Create the file **`FormattedChecks.java`** (filename matching the public class name). The code below **requires no JUnit or external libraries**; it uses a simple check helper so any learner with JDK 15+ can try it.

```java
import java.util.IllegalFormatConversionException;
import java.util.Locale;
import java.util.MissingFormatArgumentException;

public class FormattedChecks {
    private static int checks = 0;

    public static void main(String[] args) {
        // 1. Valid case.
        equal("ID=15", "ID=%d".formatted(15));

        // 2-3. Type mismatches against conversion.
        expect(IllegalFormatConversionException.class,
                () -> "ID=%d".formatted("15"));
        expect(IllegalFormatConversionException.class,
                () -> "%.1f".formatted(15));

        // 4-5. Missing positional and indexed arguments.
        expect(MissingFormatArgumentException.class,
                () -> "%s-%d".formatted("A"));
        expect(MissingFormatArgumentException.class,
                () -> "%2$s".formatted("A"));

        // 6-7. Extra arguments ignored; %% consumes no argument.
        equal("A", "%s".formatted("A", "B"));
        equal("% A", "%% %s".formatted("A"));

        // 8-9. Explicit Locale: stable output.
        equal("1,234.50",
                String.format(Locale.US, "%,.2f", 1234.5));
        equal("1.234,50",
                String.format(Locale.GERMANY, "%,.2f", 1234.5));

        // 10-11. formatted() uses default FORMAT locale.
        Locale saved = Locale.getDefault(Locale.Category.FORMAT);
        try {
            Locale.setDefault(Locale.Category.FORMAT, Locale.US);
            equal("1,234.50", "%,.2f".formatted(1234.5));

            Locale.setDefault(Locale.Category.FORMAT, Locale.GERMANY);
            equal("1.234,50", "%,.2f".formatted(1234.5));
        } finally {
            Locale.setDefault(Locale.Category.FORMAT, saved);
        }

        System.out.println("PASS: " + checks + " checks");
    }

    private static void equal(String expected, String actual) {
        if (!expected.equals(actual)) {
            throw new AssertionError(
                    "Expected [" + expected + "], actual [" + actual + "]");
        }
        checks++;
    }

    private static void expect(
            Class<? extends RuntimeException> expectedType,
            Runnable action) {
        try {
            action.run();
        } catch (RuntimeException ex) {
            if (expectedType.isInstance(ex)) {
                checks++;
                return;
            }
            throw new AssertionError(
                    "Expected " + expectedType.getSimpleName()
                    + ", got " + ex.getClass().getSimpleName(), ex);
        }
        throw new AssertionError(
                "Expected " + expectedType.getSimpleName()
                + ", but no exception was thrown");
    }
}
```

Run in a terminal in the directory containing the file, with JDK 15 or newer:

```bash
javac -encoding UTF-8 FormattedChecks.java
java FormattedChecks
```

Exact stdout if all checks pass:

```text
PASS: 11 checks
```

If any check fails, `AssertionError` terminates the program with a failure; that is the test failure signal. Because this test mutates and restores the default locale, run it in a sequential or isolated test JVM to avoid interacting with other tasks. For CI workflows, the JUnit test code below is more convenient for filtering and reporting individual cases.

## 8. JUnit Jupiter Example: Separating Tests by Behavior

This is **complete test code** for **`FormattedTest.java`**, assuming the project already has JUnit Jupiter and a compatible JDK/runtime configured. It requires the JUnit library on the classpath; it will **not** compile with plain `javac` from a bare JDK.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.IllegalFormatConversionException;
import java.util.Locale;
import java.util.MissingFormatArgumentException;

import org.junit.jupiter.api.Test;

class FormattedTest {

    @Test
    void validIntegerFormat() {
        assertEquals("ID=15", "ID=%d".formatted(15));
    }

    @Test
    void incompatibleTypeThrows() {
        IllegalFormatConversionException ex = assertThrows(
                IllegalFormatConversionException.class,
                () -> "ID=%d".formatted("15"));
        assertEquals('d', ex.getConversion());
    }

    @Test
    void missingArgumentThrows() {
        MissingFormatArgumentException ex = assertThrows(
                MissingFormatArgumentException.class,
                () -> "%s - %d".formatted("Java"));
        assertEquals("%d", ex.getFormatSpecifier());
    }

    @Test
    void extraArgumentIsIgnored() {
        assertEquals("Java", "%s".formatted("Java", "unused"));
    }

    @Test
    void explicitLocaleProducesExpectedSeparators() {
        assertEquals("1,234.50",
                String.format(Locale.US, "%,.2f", 1234.5));
        assertEquals("1.234,50",
                String.format(Locale.GERMANY, "%,.2f", 1234.5));
    }
}
```

These tests do not mutate the JVM default locale, so they are safer under parallel execution. If you want JUnit to test `String.formatted` itself under multiple default locales, add a test with `try/finally` as in Section 5.3 and configure it **not to run concurrently** with any test that also changes the default locale (or run it in a separate JVM). `assertThrows` does not require knowing the exact exception message text, which may vary.

When using parameterized tests across multiple data types, clearly specify case names, input types, and expected exceptions—for example, `String` into `%d`, `Integer` into `%f`, and missing argument for `%2$s`. Do not treat **valid values** as exception cases merely because the screen output differs by locale.

## 9. Good Test Design: Testing Data vs. Testing Environment

### 9.1. Choosing the Right Oracle for Each Case

- **Happy path:** compare **exact** strings once the locale is fixed. For input `15` and `%d`, expect `15`.
- **Type mismatch / missing argument:** use `assertThrows` with the specific exception class; when helpful, assert `getConversion()` or `getFormatSpecifier()`, avoiding full stack-trace snapshots.
- **Locale:** test each locale with fixed inputs, or under a controlled default `FORMAT` locale. Expecting `1,234.50` and `1.234,50` are two distinct oracles.
- **Extra arguments:** assert the output string, because `Formatter` itself raises no error for unused arguments.
- **Custom format strings:** test both valid inputs and malformed format strings, treating the format string itself as **controlled input**.

### 9.2. Avoiding Environment-Dependent Tests

`String.formatted` takes its locale from the JVM default. Running the same test on a laptop in Vietnam, a container configured for `en_US`, and CI configured for `de_DE` can yield different digits or separators. If product logic requires formatting for **one specific locale**, call `String.format(locale, ...)`. If the product requires formatting **according to the user's locale**, pass the user's locale into the formatting function and test each locale explicitly.

Besides locale, date/time conversions in `Formatter` are also affected by **time zone**. Avoid snapshotting entire formatted date/time outputs unless both the data and time zone are fixed. Month names, space characters, or currency symbols may also depend on JDK locale data; for locales beyond US/Germany, verify product requirements before pinning every single character in a test.

### 9.3. Processing Input Before Formatting

Do not use `formatted` as an automatic converter from numeric strings to numbers:

```java
String raw = "15";
int id = Integer.parseInt(raw); // parse/validate per requirements
String result = "ID=%d".formatted(id);
```

If `raw` comes from user input, also test non-numeric strings and handle `NumberFormatException` at the **parsing step**, separate from `IllegalFormatConversionException` at the **formatting step**. Keeping input types accurate makes tests easier to reason about and ensures errors surface in meaningful places.

## 10. Common Testing Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Expecting `"%s".formatted(15)` to throw a type error | Test fails because `%s` formats numbers as strings | Use `%d` with `String` or `%f` with an integer |
| Expecting the compiler to catch `"%d".formatted("15")` | Build succeeds, exception only occurs at runtime | Write runtime tests with `assertThrows` |
| Testing only "argument count mismatch" | Misses the case where **extra** arguments are silently ignored | Assert the output and validate format data |
| Comparing `"%,.2f".formatted(...)` to a US string on every machine | Test breaks when default locale differs | Use explicit `Locale.US` or control the `FORMAT` locale |
| Calling `Locale.setDefault` without restoring | Other tests are polluted, especially in parallel runs | `try/finally`, shared resource lock, or isolated JVM |
| Passing `Locale.GERMANY` into `formatted` as a "config" argument | Locale is treated as an ordinary format argument | Use `String.format(Locale.GERMANY, format, args)` |
| Asserting full exception message or stack trace | Test is brittle across JDK versions | Assert exception class and meaningful properties |
| Using `%n` and assuming output always contains `\n` | Different platforms use different line separators | Use `System.lineSeparator()` or isolate the test |
| Testing only `String.format(Locale.US, ...)` and assuming `formatted` default locale is tested | Misses global `FORMAT` locale dependency | If needed, test `formatted` with a controlled default FORMAT locale |

## 11. Practice Exercises and Self-Check Answers

**Exercise 1 — Where is the bug?**

```java
String x = "Order: %d".formatted("25");
```

Conclusion: **compiles** under Java 15+, but throws `IllegalFormatConversionException` at runtime because `%d` does not accept a `String`. Parse the string into an integer (when valid) or adjust the template design to match the field's semantics.

**Exercise 2 — How many arguments are enough?**

```java
String x = "%2$s / %1$d".formatted(7);
```

Conclusion: `MissingFormatArgumentException` because `%2$s` references the second argument while only one is passed. Passing an additional argument like `.formatted(7, "Java")` yields `Java / 7`.

**Exercise 3 — Why do two environments give two results?**

```java
String x = "%,.2f".formatted(1234.5);
```

If the two environments have default `Locale.Category.FORMAT` set to `Locale.US` and `Locale.GERMANY` respectively, the results are `1,234.50` and `1.234,50`. That is localization behavior, not a random bug. Switch to `String.format(locale, ...)` when fixed output is desired.

**Exercise 4 — How do you write a reliable test for missing arguments?**

Use `assertThrows(MissingFormatArgumentException.class, ...)`; optionally also assert `getFormatSpecifier()` equals `%d`. Do not assert verbatim stack traces.

**Exercise 5 — Is `"%% %s".formatted("x")` missing an argument?**

No. `%%` is a literal percent sign; only `%s` consumes one argument. The result is `% x`.

## 12. Key Takeaways and Reference Documentation

**Three core testing questions:**

1. **Does the data type match the conversion?** If not, expect `IllegalFormatConversionException`.
2. **Does every specifier needing data find an argument?** If not, expect `MissingFormatArgumentException`; remember `%%` and `%n` consume no arguments and extra arguments may be ignored.
3. **Is the Locale chosen explicitly?** `String.formatted` uses the default `Locale.Category.FORMAT`; when a fixed locale is required, use `String.format(Locale, ...)`.

Combining **output string assertions**, **exception class assertions**, and **environment control** ensures accurate tests for both Java 15 features and modern Java releases.

**Official, still-applicable documentation:**

- [Java SE 25 — `String.formatted` and `String.format`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Java SE 25 — `Formatter`: conversions, flags, argument indices, localization](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html)
- [Java SE 25 — `Locale` and `Locale.Category.FORMAT`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html)
- [Java SE 25 — `IllegalFormatConversionException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatConversionException.html)
- [Java SE 25 — `MissingFormatArgumentException`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/MissingFormatArgumentException.html)
