# Functional Interfaces: `throws` Contracts and Exceptions in Functions

## 1. Why does `throws` matter when using lambdas?

A **functional interface** has only one abstract method that needs to be implemented (SAM — single abstract method), such as `Runnable.run()`, `Callable.call()`, or `Function.apply()`. When assigning a lambda or method reference to a functional interface, the interface's type serves as the **contract** that the compiler uses to check parameters, return type, **and checked exceptions**.

For example, the two interfaces below both have a zero-parameter, void-returning operation, yet their exception rules differ:

~~~java
@FunctionalInterface
interface TaskWithoutCheckedException {
    void run();
}

@FunctionalInterface
interface TaskWithIoException {
    void run() throws java.io.IOException;
}
~~~

- With `TaskWithoutCheckedException`, the lambda body must not allow an `IOException` to escape without being caught/handled.
- With `TaskWithIoException`, the lambda body may throw `IOException` or a subtype of it; the **caller of `run()`** must catch it or declare `throws IOException`.
- `IllegalArgumentException`, `IllegalStateException`, and classes extending `RuntimeException` are **unchecked**; they may be thrown in either case, even when absent from `throws`.
- `@FunctionalInterface` asks the compiler to verify that the interface remains a functional interface; the annotation itself does not change checked exception rules.
- `default`/`static` methods do not become a second abstract method, so a functional interface may contain such methods.

This lesson focuses on rules that **still apply in modern Java**, with Java 8-compatible examples that run on actively maintained JDKs. We avoid "sneaky throw" exception tricks, silent error swallowing, and obsolete APIs.

## 2. Checked, unchecked, and compile-time error analysis

Java categorizes exceptions by compiler responsibility:

| Kind | Examples | Must catch or declare `throws`? | Meaning |
| --- | --- | --- | --- |
| Checked exception | `IOException`, `SQLException`, `InterruptedException` | Yes, wherever the compiler sees it can arise | Typically represents errors that can be handled according to business/system rules |
| Unchecked exception | `IllegalArgumentException`, `NumberFormatException`, `UncheckedIOException` | Not required at compile time | Typically invalid conditions, bad data, or a wrapper to carry a checked exception across an API that does not declare it |
| `Error` and subclasses | `OutOfMemoryError` | Not required | Typically severe failures; do not use a broad catch to pretend recovery |

**Important distinction:** `throws` is a **compile-time type commitment** regarding checked exceptions that may escape a method; it does not create an exception and does not substitute for `throw`.

~~~java
// Contract declaration:
void load() throws java.io.IOException;

// Raising a concrete exception inside a method/lambda body:
throw new java.io.IOException("Không đọc được dữ liệu");
~~~

These two lines are syntax examples from different contexts, **not a standalone Java program**. You also cannot add `throws IOException` directly onto lambda syntax the way you do in a method declaration. Instead, declare `throws` on the **abstract method of the functional interface**.

### Calling methods must still obey the contract

~~~java
@FunctionalInterface
interface CheckedAction {
    void run() throws java.io.IOException;
}

// This method simply forwards the contract:
static void invoke(CheckedAction action) throws java.io.IOException {
    action.run();
}
~~~

Even if the actual implementation throws no exception, the compiler sees that `CheckedAction.run()` **can** throw `IOException`. Consequently, callers of `invoke` must handle the checked exception per its signature unless the caller declares it as well.

## 3. Checked exceptions in lambdas and method references

### 3.1. The target type determines what can be thrown

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;

// These statements sit inside a method:
Callable<String> fromCallable = () -> {
    throw new IOException("Đọc thất bại");
}; // Valid: Callable.call() declares throws Exception.

// ERROR if uncommented: Runnable.run() declares no checked exceptions.
// Runnable fromRunnable = () -> {
//     throw new IOException("Đọc thất bại");
// };
~~~

`Callable<V>.call() throws Exception` is broader than `IOException`; `Runnable.run()` declares no checked exceptions. Therefore **you cannot fix the error merely by adding `throws` to the method enclosing the lambda expression** — the constraint of the **target functional interface** remains.

Other examples: `Function<T,R>.apply(T)`, `Consumer<T>.accept(T)`, `Predicate<T>.test(T)`, and `Supplier<T>.get()` **do not declare checked exceptions**. When a lambda calls a method that can throw `IOException`, you must handle it inside the lambda or select an interface with a suitable contract.

### 3.2. Method references must also be exception-compatible

Suppose you have an existing method:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

@FunctionalInterface
interface ByteLoader {
    byte[] load(Path file) throws IOException;
}

// Inside a method:
ByteLoader allowed = Files::readAllBytes;

// ERROR if uncommented: Function.apply does not declare IOException.
// Function<Path, byte[]> notAllowed = Files::readAllBytes;
~~~

These are **declaration/expression snippets that must be placed inside an appropriate class or method**, not a complete file. A method reference does not automatically handle checked exceptions thrown by the referenced method; the compiler matches the return type, parameters, and checked exception constraints against the target interface.

### 3.3. Replacing an anonymous class with a lambda does not change the contract

~~~java
// In a context where ByteLoader above is available:
ByteLoader anonymous = new ByteLoader() {
    @Override
    public byte[] load(Path file) throws IOException {
        return Files.readAllBytes(file);
    }
};
ByteLoader lambda = file -> Files.readAllBytes(file);
~~~

Both conform to `ByteLoader.load(Path) throws IOException`. A lambda is a more concise way of writing the implementation; **the interface** still decides which checked exceptions may escape. Additionally, switching to a lambda requires checking differences in `this` and scoping if the anonymous class had its own state.

## 4. Creating a functional interface with `throws` suited to business semantics

When an operation can fail due to I/O, configuration, external integration, or recoverable conditions, consider designing an interface that states so explicitly:

~~~java
import java.io.IOException;

@FunctionalInterface
interface CheckedParser {
    int parse(String input) throws IOException;
}
~~~

This interface allows:
- A lambda to return `int` and throw `IOException` when the input cannot be read or interpreted according to the contract.
- A caller to choose between `catch(IOException)` to handle it or propagating `throws IOException`.
- Unit tests to call the same logic without unchecked wrappers if the business API already permits checked exceptions.

Do not add an overly broad `throws Exception` just to avoid thinking about failure kinds. If you know the specific failure type, declare the specific type, such as `IOException`. If a failure represents an invalid input condition, `IllegalArgumentException` (unchecked) may make more sense; keep semantics consistent across the API. Not all parsing errors are checked: `Integer.parseInt` throws `NumberFormatException`, which extends `RuntimeException`.

### Generic interface when reuse is needed

~~~java
@FunctionalInterface
interface ThrowingFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}

// Inside a method with the required imports:
ThrowingFunction<String, Integer, java.io.IOException> parse =
    text -> {
        if (text.isEmpty()) {
            throw new java.io.IOException("Input rỗng");
        }
        return Integer.parseInt(text);
    };
~~~

This is an **application-defined** interface, not a built-in type in `java.util.function`. It is very useful inside business layers that need to preserve checked exception types. However, it cannot be passed directly into APIs expecting `Function<T,R>`: the two target types are distinct and their `throws` contracts differ.

## 5. Complete example: direct invocation and intentional checked-to-unchecked adaptation

Create the file **`ThrowsContractDemo.java`** with UTF-8 encoding. The example has no dependency on real files or networks, so stdout is deterministic; `IOException` is thrown intentionally to illustrate the contract. In a real system, this error could arise from file reading or a service call.

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Function;

public class ThrowsContractDemo {
    @FunctionalInterface
    interface CheckedParser {
        int parse(String text) throws IOException;
    }

    static int invoke(CheckedParser parser, String text)
            throws IOException {
        return parser.parse(text);
    }

    // Adapter used when an external library requires Function.
    static Function<String, Integer> unchecked(CheckedParser parser) {
        return text -> {
            try {
                return parser.parse(text);
            } catch (IOException error) {
                throw new UncheckedIOException("Parse failed", error);
            }
        };
    }

    public static void main(String[] args) {
        CheckedParser parser = value -> {
            String normalized = value.trim();
            if (normalized.isEmpty()) {
                throw new IOException("Input is blank");
            }
            return Integer.parseInt(normalized);
        };

        try {
            System.out.println("Checked: " + invoke(parser, " 42 "));
        } catch (IOException error) {
            System.out.println("Checked error: " + error.getMessage());
        }

        Function<String, Integer> standardFunction = unchecked(parser);
        System.out.println("Function: " + standardFunction.apply("7"));

        try {
            standardFunction.apply(" ");
        } catch (UncheckedIOException error) {
            System.out.println("Wrapped: " + error.getCause().getMessage());
        }

        try {
            invoke(parser, " ");
        } catch (IOException error) {
            System.out.println("Direct: " + error.getMessage());
        }
    }
}
~~~

Use a vendor-maintained JDK. If the compiler still supports targeting Java 8:

~~~text
javac --release 8 -encoding UTF-8 ThrowsContractDemo.java
java ThrowsContractDemo
~~~

In projects running solely on modern JDKs, you can run `javac -encoding UTF-8 ThrowsContractDemo.java` with your project toolchain; `--release 8` is only needed when you specifically require Java 8 compatibility.

**Exact four-line stdout:**

~~~text
Checked: 42
Function: 7
Wrapped: Input is blank
Direct: Input is blank
~~~

**Why do these four lines appear?**

1. `invoke(parser, " 42 ")` calls the SAM `parse`. `trim()` yields `"42"`, and `Integer.parseInt` yields `42`; because `invoke` declares `throws IOException`, `main` uses `try/catch` even though this branch raises no error.
2. `unchecked(parser)` returns a `Function<String,Integer>` matching the target type expected by frameworks/the Stream API. For `"7"`, the lambda encounters no exception and returns `7`.
3. Whitespace-only input causes `CheckedParser` to throw `IOException("Input is blank")`. The adapter catches `IOException` specifically and creates an `UncheckedIOException`. `getCause()` retains the original exception, so its message is printed.
4. Calling `invoke(parser, " ")` directly lets the same `IOException` propagate out, and the caller handles it immediately as a checked exception.

**Intentional limitation:** When passing `"abc"`, `Integer.parseInt` throws `NumberFormatException`, which is **not** caught by `catch(IOException)` inside the adapter. This is the right behavior by exception type, not a bug in `try/catch`. Define a separate policy for malformed-input errors before putting such an example into production.

## 6. Three ways to handle checked exceptions in functions

| Approach | When appropriate | Caller's responsibility | Things to watch |
| --- | --- | --- | --- |
| Declare `throws` on a custom SAM | Domain API wants to express recoverable errors explicitly | `catch` or `throws` per signature | Cannot plug directly into APIs requiring standard `Function` |
| Catch directly inside the lambda | A valid fallback result exists or local handling belongs at this layer | Does not receive that checked exception once fully handled | Avoid defaulting to `null` or empty strings that mask errors |
| Catch and wrap as unchecked | Must adapt to a standard API that declares no checked exceptions | May let exception propagate or catch the wrapper at a boundary | Preserve cause; do not wrap just to hide consequences |

Example of local handling when a **fallback is business-defined**:

~~~java
// Placed inside a method, with CheckedParser parser and Function imported:
Function<String, Integer> withFallback = text -> {
    try {
        return parser.parse(text);
    } catch (IOException error) {
        return -1;
    }
};
~~~

This is only an illustrative pattern. If `-1` is a valid score or hides a critical failure, this fallback is **inappropriate**; instead use an explicit result type, log at the proper layer, or let the error propagate to code capable of handling it.

### Use `UncheckedIOException` when the cause type matches

`UncheckedIOException` was added in Java 8 to represent an `IOException` converted to unchecked while **preserving its cause**. It is not meant for `SQLException` or arbitrary checked exceptions. For other kinds, consider a runtime exception from your domain with a constructor accepting a cause—such as `new DataAccessRuntimeException("...", cause)` if the domain defines that type. Do not create wrappers merely because you dislike seeing `throws` in an API.

### Avoid handling styles that lose information

~~~java
// PATTERNS TO AVOID:
// catch (IOException ignored) { return null; }
// catch (Exception error) { return ""; }
// throw new RuntimeException(error.getMessage()); // loses cause
~~~

Record or attach the cause, provide a message with sufficient context, yet **do not place sensitive data** in logs or exception messages. Once handled/logged at a boundary, avoid redundant re-logging across every intermediate layer.

## 7. `throws` contracts when overriding methods

Overriding rules explain why a lambda implementation cannot throw checked exceptions beyond the contract:

~~~java
import java.io.FileNotFoundException;
import java.io.IOException;

interface Operation {
    void execute() throws IOException;
}

class NoCheckedOperation implements Operation {
    @Override
    public void execute() {  // VALID: throws no checked exception.
    }
}

class NarrowOperation implements Operation {
    @Override
    public void execute() throws FileNotFoundException { // VALID: subtype.
    }
}

// THIS ILLUSTRATES AN ERROR, NOT COMPILABLE CODE:
// class WrongOperation implements Operation {
//     @Override
//     public void execute() throws java.sql.SQLException { }
// }
~~~

An implementation may declare fewer checked exceptions or an appropriate subtype of the permitted type. It **cannot widen** checked exceptions arbitrarily to an incompatible type (such as `SQLException` instead of `IOException`). Unchecked exceptions are not subject to the same compiler restriction.

The `throws` clause is also **not part of overload resolution**: you cannot have two methods with the same name and parameters differing only by `throws IOException`/`throws SQLException` as two valid overloads.

### Inheriting multiple matching abstract methods

In complex interfaces, if a functional interface inherits abstract methods with matching signatures but different checked-exception lists, the combined functional type can become **more restrictive** than each individual method. Do not guess from an arbitrary single parent interface; consult JLS §9.8/§9.9 and let the compiler check the target type. When an API needs a clear exception contract, keeping the SAM simple is the most maintainable option.

## 8. Streams, asynchronous tasks, and exceptions

Several widely used APIs rely on standard functional interfaces:

- `Stream.map(Function)` and `Stream.filter(Predicate)` do not declare checked exceptions on their callbacks. If a mapper reads a file or calls an API throwing `IOException`, you need local handling or an adapter; do not simply add `throws IOException` to the enclosing method hoping the lambda will compile.
- `Runnable.run()` does not allow checked exceptions to escape, whereas `Callable<V>.call() throws Exception` does. When submitting a `Callable` to `ExecutorService.submit`, task failures normally reach the caller via `Future.get()` wrapped in `ExecutionException`; do not confuse that with the direct signature of `call()`.
- `CompletableFuture.supplyAsync(Supplier)` requires `Supplier.get()` not to declare checked exceptions. If a runtime wrapper escapes the supplier, completion fails; `join()` typically raises `CompletionException`, and you should inspect the cause chain at the proper boundary.
- Converting a checked error into unchecked **does not** make the failure disappear, nor does it make an I/O operation safe to retry or parallelize.

As for `InterruptedException`, never treat it like an ordinary exception you can swallow. If forced to catch it at a boundary that cannot declare checked exceptions, consider restoring the interrupt flag via `Thread.currentThread().interrupt()` and propagating a cancellation/failure signal consistent with the contract. Do not perform infinite retries or drop cancellation requests.

## 9. Common errors and fixes

### Error: `unreported exception IOException; must be caught or declared to be thrown`

~~~java
import java.io.IOException;
import java.util.function.Function;

// Given method read(String) throws IOException:
// Function<String, String> wrong = input -> read(input);
~~~

**Cause:** `Function.apply` does not declare `throws IOException`. **Fix:** if you control the type, use a custom functional interface with `throws`; if a library mandates `Function`, handle the exception inside the lambda or wrap it properly while preserving the cause.

### Error: `throws` on the enclosing method is not enough

~~~java
// Suppose there is a static method load() throws IOException:
// static void setup() throws IOException {
//     Runnable r = () -> load(); // STILL AN ERROR: Runnable.run() has no throws.
// }
~~~

**Cause:** a checked exception can escape *the lambda body*, whereas the target `Runnable` forbids it. The `throws` clause on `setup` only governs direct calls inside `setup`, not the target type of the lambda.

### Error: catching too broadly

~~~java
// AVOID: catch (Exception e) { return null; }
~~~

**Problem:** also masks programming bugs surfaced via `RuntimeException`. Catch only the exception kinds the current layer actually knows how to handle; if broad catching is needed at a system boundary, state the policy clearly and preserve the cause.

### Error: passing a wrapper and forgetting to check errors at the consumer

If you convert `IOException` to `UncheckedIOException` inside `Stream.map`, the exception may appear when executing a **terminal operation** such as `collect` or `forEach`, because intermediate Stream operations are normally lazy. Place error observation/handling where execution actually occurs; do not assume exceptions are thrown when constructing the pipeline.

### Error: treating every exception as retryable

`NumberFormatException` may come from malformed input, whereas `IOException` may be transient or permanent. Only retry when an operation is idempotent or has deduplication, with known backoff policies and limits; checked vs. unchecked alone does not determine retryability.

## 10. Guidelines for maintainable API design

1. **Use `throws` to state the contract explicitly at appropriate boundaries.** If callers can handle failures along business branches, a custom interface with a specific checked exception communicates intent better.
2. **Respect target types when integrating with libraries.** `java.util.function` mostly omits checked exceptions; adapters belong at integration boundaries rather than scattered inconsistently across individual lambdas.
3. **Do not declare `throws Exception` indiscriminately.** Prefer specific types or meaningful domain types; do not force every caller into overly broad catches.
4. **Preserve stack traces and causes.** Use `new UncheckedIOException(context, cause)` for I/O; for other types, use a wrapper with a proper cause.
5. **Do not abuse exceptions for normal control flow.** A valid "not found" outcome may suit `Optional` or a domain result type, depending on the contract.
6. **Do not silently assign fallbacks** when no fallback value has been defined; "fake success" data is harder to diagnose than an explicit exception.
7. **Distinguish compile time from runtime.** Through `throws`, the compiler enforces checked exception constraints; at runtime, unchecked failures, real I/O errors, asynchronous contexts, and cancellation still occur.
8. **Test both paths.** Test successful outputs as well as exception types, messages, and causes on failure; when using an adapter, test that checked errors are wrapped rather than lost.

## 11. Self-check exercises

1. Create `@FunctionalInterface interface DataReader { String read() throws IOException; }`. Write a lambda returning `"ok"` and a lambda throwing `new IOException("failed")`. Prove that the caller must catch/declare `throws` when invoking `read()`, even with the `"ok"` lambda.
2. Try assigning `() -> { throw new IOException("failed"); }` to `Runnable`. Contrast the compiler error with the corresponding assignment to `Callable<String>`.
3. Use `Files::readAllBytes` with `ByteLoader` and with `Function<Path,byte[]>`. Explain why the first is valid and the second is a compile error.
4. Modify the `unchecked` function in the complete example into a fallback version. Use `-1` only if the exercise specification defines `-1` as an error indicator, then compare information loss/preservation with the `UncheckedIOException` approach.
5. Pass `"abc"` to the parser. Identify the exact exception type: `NumberFormatException`. Explain why `catch (IOException)` does not catch it, and define a clearer input-error contract.
6. Write implementations of `Operation.execute() throws IOException`: one class declaring no checked exceptions, one class throwing `FileNotFoundException`, and one class attempting to throw `SQLException`. Predict which classes compile and why.
7. Place a file-reading lambda inside `Stream.map`, describe where errors surface when the terminal operation runs, how the cause is propagated, and how to test both success and failure paths.

**Done when:** you can explain the relationship between a SAM's `throws`, the lambda body, and the caller; fix checked-exception errors in `Function`/`Runnable` without swallowing causes; choose an appropriate custom functional interface or adapter; and run `ThrowsContractDemo.java` with the exact stdout.

## Authoritative references

- Current Java Language Specification (JLS), §9.8 Functional Interfaces and §9.9 Function Types: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-9.html
- JLS, §11.2.3 Exception Checking: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-11.html#jls-11.2.3
- JLS, §15.27.3 Type of a Lambda Expression: https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.27.3
- Java 8 `UncheckedIOException`: https://docs.oracle.com/javase/8/docs/api/java/io/UncheckedIOException.html

These specifications describe rules that remain supported. For real deployments, pick an actively updated JDK distribution and maintained libraries.
