# Checked Exceptions in the Target Function Contract of Lambdas — Java

When writing a lambda in Java, **the target functional interface type** determines not only the parameter list and return type, but also **which checked exceptions are allowed to escape the lambda body**. This rule remains active in modern Java: if a lambda body can throw an unhandled checked exception, that exception type must be compatible with the `throws` clause of the target functional interface's abstract method.

For example, `java.util.function.Function<T,R>` declares no checked exceptions on `apply`, so a lambda used as a `Function` cannot directly throw an unhandled `IOException`. Conversely, `Callable<V>` declares `call() throws Exception`, so a lambda compatible with `Callable` can propagate an `IOException` to the caller of `call()`.

This lesson focuses on the **exception contract of the target functional interface**, how the compiler checks a lambda body, how to handle exceptions properly at API boundaries, and common mistakes when combining lambdas with Streams, callbacks, or I/O operations.

## 1. Review: Checked Exceptions vs. Unchecked Exceptions

Java distinguishes exceptions by inheritance hierarchy:

- **Checked exceptions:** subclasses of `Throwable` that are not `RuntimeException` or `Error`, such as `IOException`, `SQLException`, `ClassNotFoundException`, and `InterruptedException`. The compiler requires code to catch the exception or propagate it under a matching `throws` contract.
- **Unchecked exceptions:** `RuntimeException` and its subclasses (such as `IllegalArgumentException`, `UncheckedIOException`, `NullPointerException`), as well as `Error` and its subclasses. Java does not require declaring them in `throws`.
- **Do not equate "checked" with "possible at runtime":** checked exceptions are a **compile-time checking** rule based on types and method contracts; any call can still fail at runtime.

Example of a method that can throw a checked exception:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String load(Path path) throws IOException {
    return Files.readString(path);
}
```

This is an **illustrative snippet inside a class**, not a standalone Java program. `Files.readString` has been available since Java 11 and remains an active API in modern Java. For code requiring Java 8 source compatibility, you can use current APIs available since Java 8 such as `Files.readAllBytes(path)` decoded with `new String(bytes, StandardCharsets.UTF_8)`. Either way, the key point here is that **`load` declares `throws IOException`**.

A call to `load(path)` must undergo compiler exception checking in its context, even when the call appears inside a lambda body.

## 2. The Target Functional Interface Is the Contract for the Lambda

A functional interface has a single abstract method (*single abstract method* — SAM). For a lambda, the **target type** is this interface, and the SAM's `throws` clause specifies which checked exceptions the lambda body may throw outward.

Compare:

```java
@FunctionalInterface
interface TextReader {
    String read(String source) throws java.io.IOException;
}

@FunctionalInterface
interface TextMapper {
    String map(String source);
}
```

Both SAMs take a `String` and return a `String`. The decisive difference is:

- `TextReader.read` declares `throws IOException`.
- `TextMapper.map` declares no checked exceptions.

Suppose `static String readText(String input) throws IOException` already exists in the same class:

```java
TextReader allowed = input -> readText(input);

// DOES NOT COMPILE: checked IOException is not in
// TextMapper.map's throws clause.
// TextMapper denied = input -> readText(input);
```

The commented error line is an example intentionally failing to compile—**do not copy it into a runnable program**. Both lambda bodies have the same behavior, yet the compiler decides differently because the **target SAM differs**.

### 2.1. Checked Exception Checking Rule

For every checked exception that a lambda body **can throw outward** according to compiler analysis, that exception must be a type permitted by the `throws` clause of the target SAM. Specifically, the thrown checked exception must be compatible with at least one exception type declared in the target method's `throws` clause. Otherwise, Java reports a compilation error.

Examples:

| SAM Contract | Lambda Body Throws | Result |
| --- | --- | --- |
| `void run()` | Uncaught `IOException` | Invalid |
| `String read() throws IOException` | `FileNotFoundException` | Valid: `FileNotFoundException` is a subclass of `IOException` |
| `String read() throws IOException` | Uncaught `SQLException` | Invalid: not a subclass of `IOException` |
| `String call() throws Exception` | `IOException` | Valid: `IOException` is a subclass of `Exception` |
| `String get()` | `IllegalArgumentException` | Valid under checked-exception checking: this is an unchecked exception |
| `String get()` | `IOException` caught inside lambda | Valid if all remaining checked exceptions are handled properly |

Simply adding `throws IOException` to the method **enclosing the lambda expression** is not enough. Compatibility is determined by the **target SAM**, not taken from the `throws` clause of the method containing the lambda creation statement.

### 2.2. "Creating a Lambda" Differs from "Invoking a Lambda"

```java
TextReader reader = input -> readText(input);
```

The assignment only creates an object fulfilling the `TextReader` contract; it does not immediately invoke `readText`. When a caller invokes `reader.read("...")`, the checked exception can then propagate to the caller.

Because `reader.read` declares `throws IOException`, the caller must handle it:

```java
try {
    String result = reader.read("...");
    System.out.println(result);
} catch (java.io.IOException e) {
    System.err.println("Không đọc được: " + e.getMessage());
}
```

Snippets in this section illustrate syntax and assume `reader` and `readText` are declared appropriately. The complete standalone program is in Section 6.

## 3. Differences Among Standard Functional Interfaces

### 3.1. `Function`, `Supplier`, `Consumer`, `Predicate`, and `Runnable`

These common interfaces **declare no checked exceptions** on their primary abstract method:

```java
// Core signatures, simplified for illustration:
R Function<T, R>.apply(T value);
T Supplier<T>.get();
void Consumer<T>.accept(T value);
boolean Predicate<T>.test(T value);
void Runnable.run();
```

These are **descriptive signatures**, not standalone runnable Java declaration syntax.

Consequence:

```java
// Assume load(path) declares throws IOException.

// INVALID: Function.apply does not declare IOException.
// Function<Path, String> f = path -> load(path);

// INVALID: Supplier.get also does not declare IOException.
// Supplier<String> s = () -> load(Path.of("notes.txt"));
```

Even if the enclosing method has `throws IOException`, both lambdas above remain invalid because the **target method contract does not allow that checked exception to escape**.

### 3.2. `Callable<V>` Allows Checked Exceptions

`java.util.concurrent.Callable<V>` has the signature:

```java
V call() throws Exception;
```

Therefore:

```java
Callable<String> task = () -> load(Path.of("notes.txt"));
```

The lambda is valid if `load` can throw `IOException`. **The caller of `task.call()` must handle `Exception`** per `Callable.call`'s contract, even when a specific implementation only throws `IOException`.

Note: `Callable` is a meaningful choice when an API **actually accepts Callable**. You cannot arbitrarily pass `Callable` where the Stream API expects `Function`. The two interfaces have distinct signatures and contracts and are not interchangeable just because both accept lambdas.

### 3.3. Custom Interfaces with Specific `throws`

When you **control the API accepting the callback**, you can define a contract matching the real exception:

```java
@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T input) throws java.io.IOException;
}
```

`IOFunction` represents a transformation function that may fail with I/O errors. This makes error-handling responsibility clearer than throwing generic `Exception` everywhere:

```java
IOFunction<Path, String> readFile = path -> Files.readString(path);
```

Here `Files.readString` requires Java 11+. The purpose of the example is to demonstrate the `throws IOException` rule; for Java 8, substitute an appropriate file-reading API. If multiple independent checked exception types can genuinely occur, consider declaring each type or designing a proper error abstraction; avoid widening everything to `Exception` without need.

## 4. Four Ways to Handle Checked Exceptions at the Lambda Boundary

### Approach 1 — Catch and Handle Directly Inside the Lambda

Suitable when the lambda **can resolve the failure meaningfully**, such as logging and skipping a non-critical task, or turning the error into an explicitly designed outcome:

```java
Consumer<Path> reader = path -> {
    try {
        String text = Files.readString(path);
        System.out.println(text);
    } catch (IOException e) {
        System.err.println("Không đọc được " + path + ": " + e.getMessage());
    }
};
```

Here `Consumer.accept` declares no checked exceptions, yet the body catches `IOException`, so no checked exception escapes. This illustrative snippet requires corresponding imports and Java 11+ for `Files.readString`.

**Caution:** merely logging and continuing is a business decision. For critical operations such as loading configuration, processing transactions, or required data, swallowing errors can leave invalid state. When recovery is impossible, propagate the error to an appropriate call boundary.

### Approach 2 — Convert to an Unchecked Exception Preserving the Cause

When the API declares no checked exceptions and **there is no sensible recovery inside the lambda**, you can wrap the exception:

```java
Function<Path, String> readFile = path -> {
    try {
        return Files.readString(path);
    } catch (IOException e) {
        throw new UncheckedIOException("Không đọc được " + path, e);
    }
};
```

`UncheckedIOException` is a built-in type in `java.io` for wrapping `IOException`, preserving the original exception in `getCause()`. Callers must know this API can throw an unchecked exception so they handle it at the appropriate layer. This example uses Java 11+ for `Files.readString`.

For non-I/O checked exceptions, choose a runtime exception type meaningful in your application design and pass the original exception as `cause`. Do not wrap every error mechanically just to force the code to compile.

### Approach 3 — Design Callbacks with Explicit `throws` Declarations

If an API you design can perform I/O work, let the callback express checked exceptions:

```java
@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T input) throws IOException;
}

static <T, R> R execute(IOFunction<T, R> callback, T input)
        throws IOException {
    return callback.apply(input);
}
```

This is an illustrative declaration requiring `import java.io.IOException;`. Calls to `execute` must also obey `throws IOException`. Keep this contract consistent across layers when letting the caller handle checked exceptions is an intentional design choice.

For multiple exception types and when a general-purpose interface is needed, you can define:

```java
@FunctionalInterface
interface ThrowingFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}
```

However, this is a **custom-defined interface**, not a built-in type in `java.util.function`. It is also **not automatically compatible** with APIs expecting `Function<T,R>`.

### Approach 4 — Choose an API with a Matching Contract When Permitted

If the goal is a result-producing task executed via an API supporting `Callable`, choosing `Callable<V>` expresses `throws Exception`:

```java
Callable<String> task = () -> Files.readString(Path.of("notes.txt"));
```

Use this approach only when the caller or framework actually accepts `Callable` and has a strategy for handling results and errors. For instance, submitting a `Callable` to an executor reports errors through the executor's task result rather than throwing directly from `submit`; do not assume exceptions automatically appear on the thread calling the submission method.

## 5. Special Cases: Stream API and Method References

### 5.1. `Stream.map` Takes `Function`

`map` takes `Function<? super T, ? extends R>`. Because `Function.apply` declares no checked exceptions, a lambda like the one below does not compile if `readContent` declares `throws IOException`:

```java
// DOES NOT COMPILE if readContent(path) throws IOException:
// List<String> values = paths.stream()
//         .map(path -> readContent(path))
//         .toList();
```

How to handle it when the error needs to propagate out as an unchecked exception:

```java
List<String> values = paths.stream()
        .map(path -> {
            try {
                return readContent(path);
            } catch (IOException e) {
                throw new UncheckedIOException(e);
            }
        })
        .toList();
```

This illustrative snippet uses Java 16+ for `Stream.toList()`, and assumes `paths` is a `List<Path>` and `readContent(Path) throws IOException`; it is not a standalone program. For Java 8 compatibility, finish with `.collect(Collectors.toList())`. The checked-exception handling logic does not change with the collection step.

**Operational note:** Streams are *lazy* for intermediate operations like `map`. Exceptions occur when the pipeline is executed by a terminal operation, not necessarily when the `map(...)` expression is constructed.

### 5.2. Method References Obey the Same Contract

Both forms below are valid:

```java
IOFunction<Path, String> first = path -> Files.readString(path);
IOFunction<Path, String> second = Files::readString;
```

Correspondingly, when the target type is `Function<Path,String>`, both forms fail due to the unhandled checked `IOException`:

```java
// DOES NOT COMPILE:
// Function<Path, String> a = path -> Files.readString(path);
// Function<Path, String> b = Files::readString;
```

A method reference is a more concise syntax when signatures match; it does **not** bypass the checked-exception rules of the target SAM.

## 6. Complete Java Program: Three Contract Styles and Caller Handling

The program below uses APIs available since Java 8, compiles/runs on **JDK 17+**, and is also Java 8 compatible. `BufferedReader.readLine()` declares `throws IOException`; the `firstLine` method demonstrates a controlled path throwing a checked exception so stdout is always deterministic.

Create the file **`CheckedLambdaDemo.java`**:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.StringReader;
import java.io.UncheckedIOException;
import java.util.concurrent.Callable;
import java.util.function.Function;

public class CheckedLambdaDemo {

    @FunctionalInterface
    interface IOFunction<T, R> {
        R apply(T input) throws IOException;
    }

    private static String firstLine(String input) throws IOException {
        if ("FAIL".equals(input)) {
            throw new IOException("Lỗi minh họa");
        }

        try (BufferedReader reader =
                     new BufferedReader(new StringReader(input))) {
            return reader.readLine();
        }
    }

    public static void main(String[] args) {
        // Custom contract allowing IOException to escape.
        IOFunction<String, String> reader =
                CheckedLambdaDemo::firstLine;

        try {
            System.out.println("IOFunction: "
                    + reader.apply("Java\nLambda"));
        } catch (IOException e) {
            System.out.println("IOException: " + e.getMessage());
        }

        // Function declares no checked exceptions:
        // catch IOException inside and wrap as unchecked.
        Function<String, String> adapted = input -> {
            try {
                return firstLine(input);
            } catch (IOException e) {
                throw new UncheckedIOException("Không đọc được", e);
            }
        };

        System.out.println("Function: "
                + adapted.apply("Lambda\nJava"));

        try {
            adapted.apply("FAIL");
        } catch (UncheckedIOException e) {
            System.out.println("UncheckedIOException: "
                    + e.getCause().getMessage());
        }

        // Callable.call allows throws Exception.
        Callable<String> task = () -> firstLine("Callable\nOK");

        try {
            System.out.println("Callable: " + task.call());
        } catch (Exception e) {
            System.out.println("Callable thất bại: " + e.getMessage());
        }

        // Checked exception from IOFunction is handled at call time.
        try {
            reader.apply("FAIL");
        } catch (IOException e) {
            System.out.println("IOException: " + e.getMessage());
        }
    }
}
```

Compile and run:

```bash
javac CheckedLambdaDemo.java
java CheckedLambdaDemo
```

**Exact stdout** when the program runs normally:

```text
IOFunction: Java
Function: Lambda
UncheckedIOException: Lỗi minh họa
Callable: Callable
IOException: Lỗi minh họa
```

Step-by-step explanation:

1. `reader` has type `IOFunction` with `throws IOException`. The lambda/method reference can call `firstLine` without catching inside the body; `reader.apply("Java\nLambda")` returns `Java`.
2. `adapted` has type `Function`, so the body must handle `IOException` itself; on normal input it returns `Lambda`.
3. With input `"FAIL"`, `firstLine` throws `IOException`. The adapter wraps it in `UncheckedIOException`; the caller retrieves the original exception via `getCause()`.
4. `task` has type `Callable`; `call()` has contract `throws Exception`. The successful call returns `Callable`.
5. When calling `reader.apply("FAIL")`, the checked exception escapes through `IOFunction.apply`'s contract and is handled by `catch (IOException e)`.

The key point is that **the very same `firstLine` method** can be used in different lambdas, yet the exception-handling path changes depending on the **SAM contract assigned to the lambda**.

## 7. `InterruptedException` in Callbacks

`InterruptedException` is a checked exception commonly encountered when calling `Thread.sleep` or interruptible waiting operations. `Runnable.run()` does not declare it; therefore, the snippet below shows how to catch it and **restore the interrupt status** when a task has no `throws InterruptedException` contract:

```java
Runnable task = () -> {
    try {
        Thread.sleep(100);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        return;
    }
};
```

Do not use `catch (Exception e) { }` to ignore an interruption event. In applications with task cancellation policies, restoring the interrupt flag lets orchestration layers recognize the interrupt request. If you own the functional interface and need to allow `InterruptedException` to propagate, you can declare it directly on the SAM; however, APIs accepting `Runnable` still require implementations not to leak checked exceptions.

## 8. Common Mistakes and Fixes

| Mistake | Failure Mechanism | Resolution |
| --- | --- | --- |
| `Function<Path,String> f = p -> Files.readString(p)` | `Function.apply` does not declare `IOException` | Catch inside the lambda and handle/wrap properly, or change the callback-accepting API if you own it |
| Declaring `throws IOException` on the method creating `Function` | Does not alter `Function.apply`'s contract | Check `throws` on the **target SAM** |
| Switching to `Callable` when `Stream.map` requires `Function` | The two interfaces are not automatically compatible | Use `Function` with an explicit exception-handling strategy |
| Catching `IOException` and `return null` when `null` is not valid | Turns failures into fake data, hard to detect | Report error, return a meaningful result type, or redesign the API |
| `catch (Exception ignored) { }` | Swallows errors, loses root cause | Catch only exceptions you can handle; preserve `cause` when wrapping |
| Ignoring `InterruptedException` | Loses the interruption signal | Handle cancellation per policy and typically restore the interrupt flag |
| Thinking method references bypass checked exceptions | Method references are also checked against the SAM | Use an appropriate target type or adapter |
| Wrapping every checked exception in `RuntimeException` indiscriminately | Loses error semantics, hard to observe and handle | Pick meaningful wrappers, such as `UncheckedIOException` for I/O |
| Assuming creating a lambda executes its body immediately | Lambdas only execute when invoked via the SAM | Distinguish creation time, call time, and when the error actually occurs |

### Overload Issues

When multiple overloads accept functional interfaces with compatible parameters/results yet different checked-exception contracts, overload selection can be unintuitive or ambiguous. Do not assume the compiler will always pick the "right" overload based on `throws` alone. Declare the lambda variable with the intended interface type before passing it or supply an appropriate explicit cast when needed to disambiguate the target API.

## 9. Design Rules to Apply

- **Start from the SAM of the API receiving the lambda:** check the exact signature and `throws` clause instead of guessing from the lambda's contents.
- **Prefer specific exception contracts:** if a callback can genuinely fail with I/O and you own the API, `throws IOException` is clearer than `throws Exception`.
- **Choose the handling site that has enough context:** catch inside the lambda if recovery is possible; otherwise propagate through a suitable interface or wrap with a clear cause at the API boundary.
- **Preserve the cause when wrapping:** use `new UncheckedIOException(message, cause)` for `IOException` to maintain stack/cause traceability.
- **Do not fabricate fake results to "work around" checked errors:** this corrupts data and hides root causes.
- **Respect library contracts:** `Stream.map` needs `Function`; `Callable` is only used where an API accepts it; custom interfaces do not automatically substitute for `java.util.function`.
- **Pay attention to thread interruption:** for `InterruptedException`, respect how tasks respond to cancellation signals, typically by restoring the interrupt flag in callbacks that cannot declare checked exceptions.
- **Version compatibility:** lambda syntax, `Callable`, `UncheckedIOException`, and `java.util.function` used here work since Java 8; `Files.readString` is Java 11+ and `Stream.toList` is Java 16+. Pick APIs matching the Java level your project actually supports.

### Self-Check Questions

1. Why is `() -> load(path)` valid when assigned to `Callable<String>` yet invalid for `Supplier<String>`?
2. Does putting `throws IOException` on the method containing the lambda creation allow `Function.apply` to throw `IOException`? Why or why not?
3. Why is `FileNotFoundException` compatible with `throws IOException`, while `SQLException` is not?
4. In a `Stream.map` that needs to read files, how would you catch, convert, or propagate errors so callers do not misinterpret results?
5. Why should you consider restoring the interrupt status when catching `InterruptedException` inside a `Runnable`?

**Takeaway:** checked exceptions thrown by a lambda body must be **caught inside the body** or **permitted by the `throws` clause of the target functional interface's abstract method**. This is a compile-time rule tied to the target type, applying to both lambdas and method references, and remains foundational in modern Java.

## Authoritative References

- Java Language Specification, **§15.27 Lambda Expressions** and **§11.2 Compile-Time Checking of Exceptions**: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html
- Java SE API, **`java.util.concurrent.Callable`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html
- Java SE API, **`java.util.function.Function`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/function/Function.html
- Java SE API, **`java.io.UncheckedIOException`**: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/UncheckedIOException.html
