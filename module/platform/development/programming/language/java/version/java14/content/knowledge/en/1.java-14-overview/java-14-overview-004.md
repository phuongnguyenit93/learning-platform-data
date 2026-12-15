# Foundational Knowledge of Data Types, Exceptions, Strings, and Resource Management in Java

> Orientation lesson for Java 14 and modern Java releases. The content uses language features and APIs **that remain applicable today**, without relying on preview features or obsolete practices. Standalone examples are compiled and run with JDK 17+.

## Learning objectives

After this lesson, you should be able to distinguish primitive and reference types; avoid precision loss, integer overflow, and unboxing `null`; handle `String` properly with Unicode; distinguish checked and unchecked exceptions; preserve error causes; and close resources using `try-with-resources`. This forms a unified flow: **read data → represent with the right type → validate/convert → handle errors → release resources**.

## 1. Data types: primitive values and references

Java is a statically typed language: the type of an expression is determined and checked at compile time. There are **8 primitive types**:

| Type | Characteristics | Typical use case |
| --- | --- | --- |
| `byte` | 8-bit signed integer, −128..127 | Raw byte / protocol data |
| `short` | 16-bit signed integer | 16-bit data fields |
| `int` | 32-bit signed integer, −2³¹..2³¹−1 | General-purpose counters/integers |
| `long` | 64-bit signed integer | Large integer values; literals need an `L` suffix when exceeding `int` |
| `float` | 32-bit IEEE 754 floating-point number | Cases requiring 32-bit floats; literals use `f` |
| `double` | 64-bit IEEE 754 floating-point number | General approximate calculations |
| `char` | 16-bit **UTF-16 code unit** | Reading a code unit; not guaranteed to be a full Unicode character |
| `boolean` | `true` or `false` | Conditions/flags |

**Reference types** include classes (`String`, `BigDecimal`, ...), interfaces, arrays, enums, records, and so on. A reference variable can hold `null` or refer to an object. Two variables can refer to **the same object**. Do not assume that primitives are "always on the stack" and objects are "always on the heap": physical placement depends on the JVM implementation and optimizations; program semantics are what matter.

Local variables must be assigned before use. Fields and array elements receive default values (`0`, `0.0`, `false`, `null` depending on type), though explicit initialization is recommended when expressing business meaning clearly.

### Declarations, `var`, `final`, and parameter passing

~~~java
int quantity = 12;
long views = 3_000_000_000L;
double average = 2.5;
boolean available = true;
var label = "Java";       // compiler infers String, NOT dynamic typing
final int maxAttempts = 3;
~~~

`var` infers the type only for **local variables** with a valid initializer; it cannot be used for fields, return types, method parameters, or `var x = null`. Once inferred, `label` still has type `String` and cannot be assigned an `int`. `final` prevents **reassigning the variable**, not mutating the referenced object: `final List<String> names = new ArrayList<>();` still allows `names.add(...)`.

Java **always passes arguments by value**. Passing a primitive copies the value; passing an object reference copies **the reference**. Therefore, a method can mutate shared object state through the reference, whereas reassigning the parameter does not change the caller's variable.

### Type conversion, overflow, and precision

- Widening conversions (`int` to `long`) are usually automatic; narrowing (`long` to `int`) requires a cast and may lose data. Avoid casting merely to silence compiler errors.
- `7 / 2` equals `3` because both operands are integers; `(double) 7 / 2` equals `3.5`. Casting **after division** such as `(double) (7 / 2)` yields only `3.0`.
- Regular integer addition can **overflow without throwing an exception**. Use `Math.addExact`/`multiplyExact` when overflow detection is required; choose `long`/`BigInteger` when the actual value domain demands it.
- `float`/`double` are binary approximations and are unsuitable for guaranteeing exact decimal arithmetic such as money. Use `BigDecimal` constructed from a string (`new BigDecimal("0.1")`); division may require specifying a `RoundingMode`. `BigDecimal.equals` distinguishes scale (`1.0` differs from `1.00`), whereas `compareTo(...) == 0` compares numerical value.
- Wrappers: `int ↔ Integer`, `long ↔ Long`, `double ↔ Double`, `boolean ↔ Boolean`, and so on. Generic collections use `List<Integer>`, not `List<int>`. **Unboxing an `Integer` that is `null` causes a `NullPointerException`**. Design a clear representation for "missing value" rather than letting errors occur unexpectedly.

**Standalone example – `DataTypesDemo.java`:**

~~~java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

public class DataTypesDemo {
    static void update(int number, List<String> names) {
        number = 99;     // modifies only the parameter copy
        names.add("B");  // mutates the same List object
    }

    public static void main(String[] args) {
        System.out.println(7 / 2);
        System.out.println((double) 7 / 2);

        int number = 1;
        List<String> names = new ArrayList<>();
        names.add("A");
        update(number, names);
        System.out.println(number);
        System.out.println(names);

        BigDecimal result = new BigDecimal("0.1")
                .add(new BigDecimal("0.2"));
        System.out.println(result);

        try {
            Math.addExact(Integer.MAX_VALUE, 1);
        } catch (ArithmeticException ex) {
            System.out.println("Overflow");
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 DataTypesDemo.java
java DataTypesDemo
~~~

~~~text
3
3.5
1
[A, B]
0.3
Overflow
~~~

**Java 14 connection:** `switch expression` has been stable since Java 14 and yields a typed value. This is an **illustrative method** placed inside a Java class:

~~~java
static int priority(String level) {
    return switch (level) {
        case "HIGH" -> 3;
        case "MEDIUM" -> 2;
        default -> 1;
    };
}
~~~

If `level` can be `null`, decide how to handle it according to the method contract; do not assume `default` always covers `null`.

## 2. Strings: immutability, comparison, and Unicode

### `String` is immutable

A `String` object **cannot change after creation**. Operations like `strip()`, `replace(...)`, and `substring(...)` create/return a result without modifying the original string:

~~~java
String raw = "  Learn Java  ";
String cleaned = raw.strip();
// raw is still "  Learn Java  "
// cleaned is "Learn Java"
~~~

Do not use `==` to compare the **contents** of two strings: `==` checks reference identity; `a.equals(b)` checks content. When one or both variables can be `null`, use `Objects.equals(a, b)` or check for null first.

| Need | API / usage | Pitfall |
| --- | --- | --- |
| Content equality | `equals` / `Objects.equals` | `==` does not check content |
| Simple case-insensitive comparison | `equalsIgnoreCase` | Does not replace specialized language/locale handling |
| Empty string | `isEmpty()` | `"  "` is not empty |
| All whitespace | `isBlank()` | `"  "` is blank |
| Trim leading/trailing whitespace | `strip()` | Useful with Unicode whitespace |
| Extract slice | `substring(start, end)` | `start` inclusive, `end` exclusive; UTF-16 indices |
| Find position | `indexOf(...)` | Returns `-1` when not found |
| Plain text replacement | `replace(old, new)` | `replaceAll(regex, new)` uses regex |
| Split | `split(regex)` | A literal dot requires regex `"\\."` in Java source |

`String.length()` measures the **number of UTF-16 code units**, not the number of Unicode code points or user-perceived characters (grapheme clusters). The emoji 🚀 consists of two `char`s (a surrogate pair), so `"🚀".length()` equals 2 while `codePointCount(0, length())` equals 1; strings with combining marks or compound emojis are even more complex. Do not assume `charAt(i)` retrieves a complete visible character.

When converting text ↔ bytes, specify the charset explicitly:

~~~java
byte[] data = "Tiếng Việt".getBytes(java.nio.charset.StandardCharsets.UTF_8);
String text = new String(data, java.nio.charset.StandardCharsets.UTF_8);
~~~

Do not slice bytes arbitrarily and treat each byte as a character. When converting case or sorting according to a language, specify the `Locale` and appropriate collation tool.

Concatenating a few strings with `+` is easy to read. If concatenating **repeatedly inside a loop**, use `StringBuilder` to reduce intermediate objects. `StringBuilder` is mutable and not thread-safe for concurrent modifications; keep it locally scoped.

**Standalone example – `StringBasics.java`:**

~~~java
public class StringBasics {
    public static void main(String[] args) {
        String a = new String("Java"); // only to illustrate identity
        String b = "Java";
        System.out.println(a == b);
        System.out.println(a.equals(b));

        String raw = "  Learn Java  ";
        System.out.println(raw.strip());
        System.out.println("  ".isBlank());

        String rocket = "🚀";
        System.out.println(rocket.length());
        System.out.println(rocket.codePointCount(0, rocket.length()));

        StringBuilder builder = new StringBuilder("Java");
        builder.append(" modern");
        System.out.println(builder);
    }
}
~~~

~~~bash
javac -encoding UTF-8 StringBasics.java
java StringBasics
~~~

~~~text
false
true
Learn Java
true
2
1
Java modern
~~~

`new String("Java")` is used in the example solely to create a distinct object from the literal; in everyday code there is no need to construct strings this way.

## 3. Exceptions: checked, unchecked, and error causes

### Classification by inheritance hierarchy

~~~text
Throwable
├── Error                    serious environment/JVM errors
└── Exception
    ├── IOException          checked
    └── RuntimeException     unchecked
        ├── NumberFormatException
        ├── IllegalArgumentException
        ├── NullPointerException
        └── IllegalStateException
~~~

`NumberFormatException` **is a subclass of `IllegalArgumentException`**. The list above illustrates common exception groups, not an exhaustive level-by-level diagram of those two classes.

- **Checked exceptions** (e.g., `IOException`, `SQLException`): the compiler requires the method to **handle them with `catch` or declare `throws`**. Situations such as file read failures are suited for callers to decide whether to retry, notify, or abort.
- **Unchecked exceptions** (`RuntimeException` and its subclasses): not required to be caught or declared at compile time. Typically express invalid input, invalid state, or API contract violations.
- **`Error`:** should not be caught broadly as business errors. Avoid `catch (Throwable t)` that masks serious failures.

Checked vs. unchecked is a rule of the **type/API system**, not a guarantee that checked exceptions are always recoverable or that unchecked exceptions are always programming bugs.

### Throwing, catching, and propagating errors

`throw` throws an exception at runtime; `throws` on a method declares the possibility of raising a checked exception. `try` scopes the operation; `catch` handles only errors that the current layer understands and can act on sensibly; `finally` performs cleanup other than automatic resource closing. With multiple `catch` clauses, place more specific types before general ones; you can use multi-catch `catch (IOException | SQLException ex)` if the handling is identical.

If there is no way to recover, let the error propagate or wrap it in a more meaningful exception **with a `cause`**. Never catch and swallow silently, or return `0`/empty string when doing so conflates **an error** with **valid data**. Catching `Exception` in every method loses specificity and easily hides bugs; consider broad catches only at application boundaries with a clear handling policy.

**Standalone example – `ExceptionDemo.java`:**

~~~java
public class ExceptionDemo {
    static int parsePositive(String input) {
        final int value;
        try {
            value = Integer.parseInt(input);
        } catch (NumberFormatException cause) {
            throw new IllegalArgumentException("Must enter an integer", cause);
        }

        if (value <= 0) {
            throw new IllegalArgumentException("Must be greater than 0");
        }
        return value;
    }

    public static void main(String[] args) {
        System.out.println(parsePositive("12"));

        try {
            parsePositive("abc");
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
            System.out.println(ex.getCause() instanceof NumberFormatException);
        }

        try {
            parsePositive("0");
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ExceptionDemo.java
java ExceptionDemo
~~~

~~~text
12
Must enter an integer
true
Must be greater than 0
~~~

The code distinguishes a **number syntax error** (having `NumberFormatException` as its `cause`) from a **non-positive number** (business rule violation). Use constructors that accept a cause when wrapping exceptions, such as `new IllegalArgumentException("Message", cause)`. When logging, include just enough operational context without exposing passwords, tokens, or sensitive data; avoid logging the exact same error repeatedly at every layer.

### Some handling principles

1. Validate inputs at the appropriate boundary, e.g. `Objects.requireNonNull(value, "value")` when null is invalid.
2. Catch **specific** exception types and separate data errors from infrastructure errors.
3. Do not use exceptions in place of normal conditional branches (such as emptiness checks).
4. Do not `return` inside `finally`: it can mask the return value or an outgoing exception.
5. If an exception is fully handled, return a meaningful result; otherwise propagate or wrap the error with its cause so higher layers can decide.

## 4. Resource management: `AutoCloseable` and `try-with-resources`

Object memory is managed by the JVM, whereas **off-memory handles** (streams, readers/writers, files, sockets, JDBC connections, ...) must be closed according to their lifecycle. `AutoCloseable` defines `close()`; `Closeable` is a specialized subinterface. **GC does not guarantee that file descriptors or connections are closed promptly.**

For resources with `close()`, prefer:

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    // process data...
}
~~~

The snippet above is a **template to place inside a method**, requiring imports for `java.io.BufferedReader`, `java.nio.file.Files`, `java.nio.file.Path`, `java.nio.charset.StandardCharsets` and handling/declaring `IOException`. `reader.close()` is invoked automatically upon exiting the block, including when an exception or `return` occurs. Multiple resources declared in the same `try(...)` close in **reverse order**. Existing variables may also be used in `try(...)` if they are `final` or *effectively final* (Java 9+).

### Choosing how to read data

- `Files.readString(path, StandardCharsets.UTF_8)` is suitable for **small text files** where the entire content can fit in RAM.
- `Files.newBufferedReader(path, UTF_8)` reads line by line, suited for long files or line-by-line processing.
- `Files.lines(path, UTF_8)` returns a `Stream<String>` backed by a resource and requires `try-with-resources`; do not pass an open stream elsewhere without clearly defining who is responsible for closing it.
- For JDBC, close query/connection resources per the API contract. With connection pools, `close()` may return the connection to the pool; it still must be called.
- Utilities like `Files.readString` manage their internal reading resources themselves, so the resulting string has no `close()` operation.

### Exceptions raised during closing

If the `try` block body throws A, and then `close()` throws B, Java keeps **A as the primary exception** and attaches B to `A.getSuppressed()`. Thus, a closing error does not erase the trace of the original processing failure.

**Standalone example – `ResourceDemo.java`:**

~~~java
import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public class ResourceDemo {
    static final class FailingClose implements AutoCloseable {
        @Override
        public void close() {
            throw new IllegalStateException("close failed");
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] data = "Line 1\nLine 2".getBytes(StandardCharsets.UTF_8);

        try (BufferedReader reader = new BufferedReader(
                new InputStreamReader(
                        new ByteArrayInputStream(data),
                        StandardCharsets.UTF_8))) {
            System.out.println(reader.readLine());
            System.out.println(reader.readLine());
        }

        try (FailingClose resource = new FailingClose()) {
            throw new IllegalArgumentException("processing failed");
        } catch (IllegalArgumentException ex) {
            System.out.println("Primary error: " + ex.getMessage());
            System.out.println("Suppressed error: "
                    + ex.getSuppressed()[0].getMessage());
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 ResourceDemo.java
java ResourceDemo
~~~

~~~text
Line 1
Line 2
Primary error: processing failed
Suppressed error: close failed
~~~

In the example, `getSuppressed()[0]` definitely exists because we intentionally triggered exactly one error during closing. General exception-handling code should check the array length before accessing it.

### Common resource mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Closing the reader only when the operation succeeds | Handle leak when an exception is thrown | Wrap the entire usage span in `try-with-resources` |
| Reading large files with `readString` without checking size | Excessive memory consumption | Read with `BufferedReader`/streaming |
| Not closing the `Stream` returned by `Files.lines` | File handle stays open | Manage the `Stream` inside `try-with-resources` |
| Catching `IOException` and returning an empty string | Confuses I/O error with a valid empty file | Propagate the error or return a result type representing failure clearly |
| Wrapping an exception without keeping `cause` | Loses the root cause stack trace | Pass the cause into the new exception |
| Allowing multiple threads to mutate the same `StringBuilder` | Inconsistent results | Use local variables or synchronize when needed |

## 5. Putting it together: reading a positive integer quantity from a file

Suppose the input is a single UTF-8 line. We need to separate concerns: **reading the file may throw `IOException`**, while **parsing and validating the value** may throw `IllegalArgumentException`. The reader must close in both cases.

The snippet below is a **method placed inside a class**, with imports `java.io.*`, `java.nio.file.*`, and `java.nio.charset.StandardCharsets`:

~~~java
static int loadPositiveQuantity(Path path) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line = reader.readLine();
        if (line == null || line.isBlank()) {
            throw new IllegalArgumentException("File is missing quantity");
        }

        final int quantity;
        try {
            quantity = Integer.parseInt(line.strip());
        } catch (NumberFormatException cause) {
            throw new IllegalArgumentException(
                    "Quantity is not a valid integer", cause);
        }

        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return quantity;
    }
}
~~~

`readLine()` returns `null` at end of stream. This example **reads only the first line**; multi-line processing requirements need a separate rule. `parseInt` also rejects numbers outside the `int` range, so choose a wider type if the actual quantity domain is larger. The caller decides whether to retry or display a message; do not turn every error into `0`.

## 6. Self-check and practice

1. Given `int a = 5, b = 2;`, explain why `(double) (a / b)` is `2.0` whereas `(double) a / b` is `2.5`. Adjust the calculation if a decimal result is required.
2. Given `Integer count = null;`, predict what happens when running `int n = count;`. Propose a safer way to represent an "unknown" value.
3. Create two strings with different references but equal content; compare the results of `==` and `equals`. Then test with `null` and `Objects.equals`.
4. Measure `length()` and `codePointCount()` on a string containing 🚀; explain why `charAt(0)` is not always a complete displayed character.
5. Write a function that parses a positive number from a `String`, distinguishing malformed input from `0`; when wrapping an error, preserve `cause`.
6. Read multiple lines of a UTF-8 file using `Files.lines` inside `try-with-resources`. Try throwing an error mid-processing and verify the resource still closes.
7. Write an `AutoCloseable` whose `close()` throws an exception, throw another exception inside the `try` body, and inspect `getSuppressed()`.

**Checklist before applying:** types fit the value domain; calculations preserve required precision; `String` is compared by content considering null/Unicode/UTF-8; exceptions are caught at the right layer with causes preserved; every resource has a clear owner responsible for closing it. These principles remain the foundation of modern Java.