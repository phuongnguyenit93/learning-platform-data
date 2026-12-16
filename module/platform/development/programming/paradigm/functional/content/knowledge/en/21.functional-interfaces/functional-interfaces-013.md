# Exception Adapters and Policies for Preserving Failure Causes

A Java method that reads file contents may throw `IOException`. Yet when passing that method into `Stream.map`, the compiler expects a `Function<T,R>` that declares no checked exceptions. You can write `try/catch` inline inside the lambda, create a reusable **adapter**, or turn failures into **data** such as `Result`. Each choice affects the API contract, testability, and failure traceability differently.

The most important issue is not making code "compile," but **choosing the right error-conversion policy at the right boundary and preserving the root cause**. An `IOException` from a dropped network connection must not silently become an empty string; `InterruptedException` should not be disguised as an ordinary business error; and an error wrapped across multiple layers must not lose its `cause` chain so operators can still diagnose the underlying failure.

This lesson belongs to the **Java Functional Interfaces** chapter of the **FUNCTIONAL_PROGRAMMING** module. It builds on functional programming concepts at the language-model level: functional interfaces and SAMs, higher-order functions, composition, pure functions, immutable data, and isolating side effects. The goal is designing safe **exception adapters**, understanding their strengths and limits, and knowing when to return typed errors instead of throwing exceptions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why lambdas used with `Function`, `Consumer`, or `Supplier` cannot throw checked exceptions absent from the SAM's `throws` clause.
2. Distinguish checked exceptions, unchecked exceptions, `Error`, expected business failures, and interruption/cancellation signals.
3. Create an `IOFunction<T,R>` declaring `throws IOException` and an adapter converting it to `Function<T,R>` via `UncheckedIOException`.
4. Build adapters for `Consumer` and `Supplier`, identifying exact catch and conversion timing.
5. Wrap errors using constructors taking `cause`, preserving the original exception and adding helpful context without leaking sensitive details.
6. Distinguish **root cause** (`cause`), **suppressed exceptions**, and wrapper exceptions from `CompletionException`/`ExecutionException`.
7. Preserve interrupt status when handling `InterruptedException` and avoid swallowing `CancellationException` or unrelated runtime failures.
8. Choose among explicit `throws`, unchecked wrappers, `Result/Either` types, or boundary-level handling.
9. Test success paths, failure paths, `cause` preservation, interrupt policies, execution timing, and behavior with Stream/CompletableFuture.

## 2. Opening Problem: Checked Exceptions Inside Lambdas

Java provides `Function<T,R>` with one functional method:

```java
// In java.util.function.Function:
R apply(T value);
```

This method **does not** declare `throws IOException`. Therefore, the following fails to compile:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class CannotCompile {
    static void example() {
        // Invalid: Files.readString(Path) declares throws IOException.
        // Function<Path, String> reader = path -> Files.readString(path);
    }
}
```

`Files.readString` was introduced in **Java 11**. Its signature permits throwing `IOException`, whereas `Function.apply` does not let that checked exception escape directly.

Using a regular method with its own `throws IOException`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class DirectRead {
    static String read(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

is completely valid. The problem only arises when passing that behavior into **a functional interface lacking a matching `throws` declaration**.

### It Is Not That Lambdas "Don't Support Exceptions"

A lambda **can** throw checked exceptions if the target type's SAM permits them:

```java
import java.io.IOException;

@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T input) throws IOException;
}

class IOExample {
    static void example() {
        IOFunction<java.nio.file.Path, String> reader =
            path -> java.nio.file.Files.readString(path);
    }
}
```

That is because `IOFunction.apply` declares `throws IOException`. **Target typing** determines the lambda's exception contract; `->` syntax does not change Java's checked exception system.

## 3. Distinguishing Failure Categories Before Writing an Adapter

A system experiences multiple kinds of failures that should not all collapse into `"An error occurred"`.

| Situation | Example | Common handling direction |
| --- | --- | --- |
| Expected I/O checked exception | `IOException` reading a file | Declare `throws`, wrap with `cause`, or return typed error |
| Expected business failure | Order ID not found, negative amount | `Result` or published domain error type |
| Unchecked exception from abnormal condition | `IllegalStateException` | Usually propagate; do not turn into input validation error |
| Programming bug | `NullPointerException` from bug | Fix root bug; do not silently turn into fallback |
| JVM `Error` | `OutOfMemoryError`, `StackOverflowError` | Do not use normal adapters to swallow or turn into valid results |
| Thread interruption | `InterruptedException` | Preserve signal, stop or convert at policy boundary |
| Task cancellation | `CancellationException` | Keep cancellation meaning; do not treat as retryable failure |
| Failure inside a Future | `CompletionException` / `ExecutionException` | Inspect cause chain, classify at async boundary |

**Checked** and **unchecked** are language-contract classifications, not synonyms for "minor" and "major" errors. An `IllegalArgumentException` might indicate an invalid API call, whereas an unrecovered `IOException` can be a critical system outage.

Determine clearly: *is this failure a normal business outcome; which layer has enough context to decide retry, recovery, or response; and what information is safe for end users to see?*

## 4. What Is an Adapter in the Functional Interface Context?

An **adapter** is a function converting one call contract into another. For example:

\[
IOFunction<T,R> \longrightarrow Function<T,R>
\]

where `IOFunction.apply` declares `throws IOException`, while `Function.apply` does not.

```mermaid
flowchart LR
    A["Lambda throwing IOException"] --> B["IOFunction<T,R>"]
    B --> C["Adapter with error policy"]
    C --> D["Function<T,R>"]
    D --> E["Stream.map / callback API"]
    C -.->|on error| F["UncheckedIOException with cause"]
```

A proper adapter specifies **both the success path and failure path**:

- Success: return the source function's value unchanged in business meaning.
- Known exception: convert to a form the target API can propagate.
- Other failures: do not swallow or overwrite arbitrarily.
- Cause: keep the original throwable as `cause`.
- Context: add useful operational context without leaking secrets.
- Execution timing: if the adapter returns a callback, side effects normally occur only when the callback is invoked.

Merely adapting a function's type does not make it pure. A file-reading lambda still performs I/O when invoked, even inside a `Function`.

## 5. Specialized Adapter for `IOException`: A Clear Choice

Because `IOException` is a common checked error, Java provides `UncheckedIOException` to wrap an `IOException` as an unchecked exception **while preserving its cause**.

Create a clearly named adapter utility:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.function.Function;

@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T value) throws IOException;
}

final class IOAdapters {
    private IOAdapters() {}

    static <T, R> Function<T, R> uncheckedFunction(
            IOFunction<? super T, ? extends R> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                return action.apply(value);
            } catch (IOException cause) {
                throw new UncheckedIOException(
                    "I/O failed while " + operation,
                    cause
                );
            }
        };
    }
}
```

Explanation:

1. `IOFunction` is a functional interface with SAM `apply` permitting `IOException`.
2. `uncheckedFunction` accepts it and **returns a new `Function`**.
3. Calling `uncheckedFunction` **only constructs the callback**; it does not call `action.apply` yet.
4. When the callback is invoked, the adapter returns the result on success.
5. On `IOException`, the adapter throws `UncheckedIOException` whose `cause` is the exact original error object.

The generic type `IOFunction<? super T, ? extends R>` allows an action accepting a supertype of `T` or returning a subtype of `R` safely under generic variance rules.

### Using It in a Stream

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;

class ReadExample {
    static List<Integer> lengths(List<Path> paths) {
        return paths.stream()
            .map(IOAdapters.uncheckedFunction(
                (Path path) -> Files.readString(path),
                "reading document"
            ))
            .map(String::length)
            .collect(Collectors.toList());
    }
}
```

`lengths` returns a list of file content lengths if all reads succeed. If reading any file fails, the Stream terminal operation throws `UncheckedIOException`.

**Key point:** `Stream.map` is an intermediate operation typically evaluated **lazily**. Building the pipeline does not read files; reading happens when a terminal operation like `collect` actually traverses elements.

### Limits of `UncheckedIOException`

It is appropriate only when **the cause is `IOException`**. Do not use it as a generic wrapper for `SQLException`, `ParseException`, or arbitrary `Exception` types. Those require an appropriate conversion policy or typed error results.

## 6. Preserving Error Causes: Difference Between Two Ways of Wrapping

A way that loses the original error:

```java
import java.io.IOException;

// Wrong for root-cause traceability:
static RuntimeException badWrap(IOException error) {
    return new IllegalStateException("Could not read document");
}
```

The new error has no link to `error`, so `getCause()` returns `null`. Keeping only a message string loses **the original exception type, stack trace, and diagnostic data**.

The right way when wrapping is needed:

```java
import java.io.IOException;
import java.io.UncheckedIOException;

static RuntimeException goodWrap(IOException error) {
    return new UncheckedIOException(
        "Could not read document contents",
        error
    );
}
```

Then:

```java
IOException original = new IOException("disk offline");

UncheckedIOException wrapped =
    new UncheckedIOException("read failed", original);

System.out.println(wrapped.getCause() == original); // true
System.out.println(wrapped.getMessage().contains("read failed")); // true
```

**Preserving the cause** means keeping **the exact original `Throwable` object** in the cause chain, not merely copying `error.getMessage()` into a new string.

### Why Add Context Messages?

A message like `"disk offline"` may not tell you **which report was being read** or **which workflow stage failed**. Boundary wrappers can add context such as `"reading document"`, `"loading configuration"`, or a vetted operation identifier.

Never embed passwords, access tokens, card numbers, sensitive document payloads, or secret paths in exception messages just for debugging. Context aids diagnostics; it does not override log-redaction policies.

## 7. `UncheckedIOException` or a Domain-Specific Exception?

Not every file-read failure should reach the UI layer under the name `UncheckedIOException`.

For example, the storage layer knows the infrastructure cause is `IOException`; the business layer needs to report "cannot load configuration form." You can define a domain-meaningful exception:

```java
class ConfigurationLoadException extends RuntimeException {
    ConfigurationLoadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Convert with context at the boundary:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ConfigurationStore {
    static String load(Path file) {
        try {
            return Files.readString(file);
        } catch (IOException cause) {
            throw new ConfigurationLoadException(
                "Cannot load application configuration",
                cause
            );
        }
    }
}
```

For already-wrapped errors:

```java
import java.io.UncheckedIOException;

static ConfigurationLoadException toDomainError(
        UncheckedIOException failure) {
    return new ConfigurationLoadException(
        "Cannot load application configuration",
        failure
    );
}
```

The cause chain can now be:

```text
ConfigurationLoadException
    cause -> UncheckedIOException
        cause -> IOException
```

This chain is valid **when both boundaries genuinely add needed context**. Wrapping at every small helper without adding meaning creates long chains, noisy logs, and poor readability. Wrap **when crossing an error language, API contract, or responsibility boundary**, not after every method call.

### Convert Directly or Keep the Intermediate Wrapper?

If handling `IOException` directly at the domain boundary, construct `ConfigurationLoadException(..., cause)` immediately without an extra `UncheckedIOException`. If the failure already passed through a Stream and became `UncheckedIOException`, keep that wrapper in the cause chain so the execution path leading to the error is preserved.

## 8. Adapters for `Consumer` and `Supplier`

`Function<T,R>` is just one case. `Consumer<T>` has SAM `void accept(T)`, and `Supplier<T>` has SAM `T get()`. When callbacks perform I/O, define corresponding interfaces declaring `throws IOException`:

```java
import java.io.IOException;

@FunctionalInterface
interface IOConsumer<T> {
    void accept(T value) throws IOException;
}

@FunctionalInterface
interface IOSupplier<T> {
    T get() throws IOException;
}
```

Adapters:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Supplier;

final class MoreIOAdapters {
    private MoreIOAdapters() {}

    static <T> Consumer<T> uncheckedConsumer(
            IOConsumer<? super T> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                action.accept(value);
            } catch (IOException cause) {
                throw new UncheckedIOException(operation, cause);
            }
        };
    }

    static <T> Supplier<T> uncheckedSupplier(
            IOSupplier<? extends T> source,
            String operation) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(operation, "operation");

        return () -> {
            try {
                return source.get();
            } catch (IOException cause) {
                throw new UncheckedIOException(operation, cause);
            }
        };
    }
}
```

Using `Supplier` to defer reading:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

Path configuration = Path.of("config.txt"); // Java 11+.
Supplier<String> loadLater = MoreIOAdapters.uncheckedSupplier(
    () -> Files.readString(configuration),
    "reading configuration"
);

// File is read only here:
String content = loadLater.get();
```

Note that `Path.of` and `Files.readString` require Java 11+. On Java 8, use `Paths.get` and `Files.readAllBytes` if needed.

### Why Name Adapters Specifically?

Do not overload numerous `unchecked(...)` methods accepting similarly shaped SAM interfaces expecting the compiler to always guess right. A method invocation can match both a **value-returning** callback and a **`void`-returning** callback, causing ambiguous overloads.

Names like `uncheckedFunction`, `uncheckedConsumer`, and `uncheckedSupplier` clarify target APIs and reduce lambda casting. This also applies Java's **target typing** principle.

## 9. When a General Wrapper for Multiple Checked Exceptions Is Needed

`UncheckedIOException` only covers `IOException`. For an API that can throw multiple checked exceptions, a general interface can be defined:

```java
@FunctionalInterface
interface CheckedFunction<T, R> {
    R apply(T value) throws Exception;
}
```

However, an adapter that "catches `Exception` and wraps in `RuntimeException`" needs an explicit policy for **`InterruptedException`** and **existing runtime exceptions**.

A branching policy option:

```java
import java.util.Objects;
import java.util.function.Function;

class OperationFailure extends RuntimeException {
    OperationFailure(String operation, Throwable cause) {
        super("Operation failed: " + operation, cause);
    }
}

class OperationInterrupted extends RuntimeException {
    OperationInterrupted(String operation, InterruptedException cause) {
        super("Operation interrupted: " + operation, cause);
    }
}

final class CheckedAdapters {
    private CheckedAdapters() {}

    static <T, R> Function<T, R> unchecked(
            CheckedFunction<? super T, ? extends R> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                return action.apply(value);
            } catch (InterruptedException cause) {
                Thread.currentThread().interrupt();
                throw new OperationInterrupted(operation, cause);
            } catch (RuntimeException cause) {
                throw cause;
            } catch (Exception cause) {
                throw new OperationFailure(operation, cause);
            }
        };
    }
}
```

Intentional design points:

- `InterruptedException` is handled separately, **restoring the interrupt flag** and propagating with its cause.
- Existing `RuntimeException`s are rethrown directly rather than re-wrapped as `OperationFailure` as if they were checked errors.
- Remaining checked exceptions are wrapped with `cause`.
- `Error` is not caught, because the adapter only catches `Exception` and its subclasses.

This is only **one sample policy**, not a universal adapter for every application. In a background task, interruption might demand stopping all work and propagating cancellation; in other APIs, keeping `throws InterruptedException` explicit up to the thread-management layer is best.

### Why Avoid `catch (Throwable t)`?

`Throwable` includes `Error`. Ordinary callback adapters should not convert `OutOfMemoryError`, `ThreadDeath`, or other fatal JVM errors into fake success `Result`s or business `RuntimeException`s.

Only frameworks with very specific error-management contracts have reasons to catch `Throwable`, and even then they must publish explicit policies for propagating `Error`. In regular application adapters, catch **the narrowest exception type you actually know how to handle**.

## 10. Do Not Alter Semantics with "Sneaky Throws"

Some techniques use generics, bytecode tricks, or utility libraries to throw checked exceptions **without declaring `throws`** normally. These are often called *sneaky throws*.

They can make `Function`-based code look shorter, yet create a mismatch between the **compile-time contract** and **runtime exception types**. Callers reading signatures cannot tell `IOException` may escape; catching a specific checked exception higher up also fails to fit normal signatures cleanly.

In maintainable application code, prefer one of three transparent paths:

1. **Permit `throws`** via a matching functional interface.
2. **Wrap with `cause`** at boundaries that do not support checked exceptions.
3. **Return errors as data** (`Result`/`Either`) for expected business failures.

Avoid sneaky-throw tricks merely to save a few lines of error handling, especially where logging, retries, and explicit recovery policies matter.

## 11. Where Should Checked Exceptions Become Unchecked?

Not every checked exception must be converted to unchecked. Consider which layer **owns responsibility and capability to handle it**.

| Boundary | Typically suitable choice | Reason |
| --- | --- | --- |
| Internal I/O helper able to declare `throws IOException` | Keep checked exception | Direct contract and clear error type |
| Callback for `Stream.map` accepting only `Function` | `UncheckedIOException` adapter | Matches SAM while keeping `cause` |
| Business service translating infra failure to domain error | Domain exception with `cause` constructor | Adds domain meaning and preserves trace |
| Query "not found" as normal outcome | `Optional`/`Result` per contract | No exception needed for expected branch |
| Multi-field validation | Error-accumulating validation type | Returns all user-fixable errors together |
| HTTP/UI boundary building public response | Classify and map errors at edge | Controls details exposed to users |
| Background task supporting interrupt/cancel | Propagate interrupt/cancel per policy | Avoids continuing after stop request |

There is no absolute rule that "checked is always better than unchecked" or vice versa. What matters is that **the layer capable of making a sound decision** receives sufficient facts without losing the root cause.

### Example: Avoiding Unnecessary Wrapping

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadTemplate(Path path) throws IOException {
    return Files.readString(path);
}
```

If callers already declare `throws IOException` and know how to handle file-read errors, keeping `throws IOException` is cleaner than wrapping through three `RuntimeException` layers and forcing callers to unwrap causes.

## 12. Root Cause, Cause Chains, and Stack Traces

Java allows any `Throwable` to retain a **cause** accessible via `getCause()`.

```java
import java.io.IOException;
import java.io.UncheckedIOException;

IOException root = new IOException("connection closed");
UncheckedIOException first =
    new UncheckedIOException("read remote config", root);
ConfigurationLoadException second =
    new ConfigurationLoadException(
        "application startup failed",
        first
    );
```

Structure:

```text
ConfigurationLoadException: application startup failed
  Caused by: UncheckedIOException: read remote config
    Caused by: IOException: connection closed
```

The **root cause** is usually an exception deeper in the `cause` chain, yet the "deepest exception" alone is not always enough for business decisions. For example, `FileNotFoundException` carries different meaning depending on whether the file is mandatory config or an optional override.

### Traversing Cause Chains Defensively

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

static Throwable deepestCause(Throwable error) {
    if (error == null) {
        throw new IllegalArgumentException("error is null");
    }

    Set<Throwable> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());

    Throwable current = error;
    while (current.getCause() != null && seen.add(current)) {
        Throwable next = current.getCause();
        if (seen.contains(next)) break;
        current = next;
    }

    return current;
}
```

This example uses a set tracking **reference identity** to prevent infinite loops if a `Throwable` has a custom or cyclic cause chain. In typical code, let your logging framework render full stacks/causes; do not write this helper unless genuinely needed.

**Do not** hardcode `getCause().getCause()` assuming exactly two wrapper layers: layer depth varies as code evolves across boundaries.

### Stack Traces and Causes Differ

The wrapper carries the stack trace at **the error-conversion site**; the cause carries the stack trace at **where the original error was created/thrown**. Both complement each other. Logging only `ex.getMessage()` and discarding the `Throwable` loses critical diagnostic evidence.

## 13. Suppressed Exceptions: Failures During Resource Cleanup

Not all secondary failures live in `getCause()`. With `try-with-resources`, failures occurring while **closing resources** are attached as **suppressed exceptions** on the primary exception.

```java
import java.io.IOException;

class SuppressedExample {
    static void demo() {
        try (AutoCloseable resource = () -> {
                throw new IOException("close failed");
            }) {
            throw new IllegalStateException("work failed");
        } catch (Exception failure) {
            System.out.println(failure.getMessage()); // work failed

            for (Throwable suppressed : failure.getSuppressed()) {
                System.out.println(suppressed.getMessage());
                // close failed
            }
        }
    }
}
```

Here:

- Primary failure: `IllegalStateException("work failed")`.
- Close failure: `IOException("close failed")` inside `getSuppressed()`.
- The close failure **does not overwrite** the primary failure.

If an adapter wraps the primary failure:

```java
throw new OperationFailure("processing document", failure);
```

and keeps `failure` as `cause`, `failure`'s suppressed exceptions remain accessible through the cause chain. Creating a new error from `failure.getMessage()` alone risks losing both cause and suppressed exceptions.

### Do Not Use `addSuppressed` to Replace `cause`

`cause` expresses **"this error was caused by that error"**; `suppressed` typically expresses secondary errors occurring during cleanup or handling while a primary error was already active. Do not mix the two meanings without good reason.

In I/O code, prefer `try-with-resources` over complex `finally` cleanup blocks, because the language automatically preserves both primary and close failures.

## 14. `InterruptedException`: A Case Requiring Dedicated Policy

`InterruptedException` is a critical signal in Java concurrency. Blocking operations throw it when a thread is interrupted. In many blocking APIs, throwing `InterruptedException` also **clears the thread's interrupted flag**.

If the current layer **cannot propagate `throws InterruptedException`**, a common pattern is:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException cause) {
    Thread.currentThread().interrupt(); // Restore interrupt flag.
    throw new OperationInterrupted("sleeping before retry", cause);
}
```

**Two distinct actions:**

1. `Thread.currentThread().interrupt()` restores the interrupt signal for thread-management layers that inspect it.
2. The new exception preserves `cause` and forces control flow to stop or propagate to the responsible layer.

Do not write:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException ignored) {
    // Do nothing: interrupt signal lost, work may keep running.
}
```

If the method sits inside an API permitting `throws InterruptedException`, **propagating it directly** is usually even cleaner than wrapping.

### Distinct from `CancellationException`

`CancellationException` is an unchecked exception indicating **a task was cancelled** in many concurrency APIs. An I/O adapter must not turn it into `OperationFailure` and trigger retries as if it were a transient network glitch.

In systems supporting cancellation, cancellation may need to reach the orchestration layer directly. Rethrowing it or mapping it to a dedicated state is a contract decision, yet **cancellation intent must not be lost**.

### Do Not Automatically Retry After Interruption

If a thread received an interrupt signal, immediately retrying the entire I/O operation defeats the stop request. Retry policies should distinguish transient errors, cancellations, interruptions, and permanent failures.

## 15. Async: `CompletionException` and `ExecutionException`

When using `CompletableFuture` or `Future`, errors may get wrapped further at the async layer:

- `CompletableFuture.join()` typically throws `CompletionException` if the task completed exceptionally.
- `Future.get()` throws checked `ExecutionException` if the task failed, and may also throw `InterruptedException` if the waiting thread is interrupted.
- Cancelled tasks can produce `CancellationException`.

Example:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class AsyncExample {
    static void demo() {
        CompletableFuture<String> future =
            CompletableFuture.supplyAsync(() -> {
                IOException root = new IOException("service unavailable");
                throw new UncheckedIOException("load content", root);
            });

        try {
            future.join();
        } catch (CompletionException asyncFailure) {
            Throwable original = asyncFailure.getCause();

            if (original instanceof UncheckedIOException) {
                IOException io =
                    ((UncheckedIOException) original).getCause();

                System.out.println(io.getMessage());
                // service unavailable
            } else {
                throw asyncFailure;
            }
        }
    }
}
```

This snippet illustrates exception layers; real handlers need to know **which task failed**, **whether to retry**, and **whether enough context exists to translate the error**. Do not unwrap every `CompletionException` assuming it holds an `IOException`.

### `CompletionStage` Provides Dedicated Error-Handling Paths

`CompletableFuture.exceptionally`, `handle`, and `whenComplete` help observe and transform failures, with distinct semantics:

- `exceptionally`: runs only when the preceding stage failed and can supply a fallback value.
- `handle`: observes both success value and failure, able to transform either.
- `whenComplete`: typically for observation/logging, not the primary path to replace results.

Caution: if `exceptionally` returns a default value without business policy backing it, a service outage can turn into a fake "success."

### Handling Interrupts When Calling `get()`

`Future.get()` can throw `InterruptedException` on the waiting thread, even while the background task continues running. If caught without propagating, restore the interrupt flag and handle per policy; do not assume interrupting the wait automatically cancelled the background task.

## 16. Exceptions Are Not the Only Option: Errors as Data

In functional programming, **expected, business-meaningful failures** often compose more cleanly when represented as `Result<T,E>` or `Either<E,T>`.

For example:

- Record not found is an expected query outcome.
- Invalid coupon code is a business failure to return explicitly.
- Inability to read a mandatory config file may be an infrastructure failure halting startup.

If every error is thrown as an exception, the signature `User lookup(String id)` does not directly indicate "not found" or "invalid data" branches. You can define a result type:

```text
Result<User, LookupError>
    Success(User)
    Failure(LookupError)
```

In such a design:

\[
map(Result<A,E>, A\to B) \to Result<B,E>
\]

Pure callbacks transform only the success branch; the failure branch preserves `E` untouched until a responsible layer handles it.

### Minimal Dependency-Free `Outcome` Example

```java
import java.util.Objects;
import java.util.function.Function;

final class FailureInfo {
    final String code;
    final String message;

    FailureInfo(String code, String message) {
        this.code = Objects.requireNonNull(code);
        this.message = Objects.requireNonNull(message);
    }
}

final class Outcome<T> {
    private final T value;
    private final FailureInfo failure;

    private Outcome(T value, FailureInfo failure) {
        this.value = value;
        this.failure = failure;
    }

    static <T> Outcome<T> ok(T value) {
        return new Outcome<>(Objects.requireNonNull(value), null);
    }

    static <T> Outcome<T> err(FailureInfo error) {
        return new Outcome<>(null, Objects.requireNonNull(error));
    }

    boolean isOk() {
        return failure == null;
    }

    <R> Outcome<R> map(Function<? super T, ? extends R> fn) {
        Objects.requireNonNull(fn);
        return failure == null
            ? Outcome.ok(fn.apply(value))
            : Outcome.err(failure);
    }

    FailureInfo failure() {
        return failure;
    }

    T valueOrThrow() {
        if (failure != null) {
            throw new IllegalStateException(
                "Outcome is a failure: " + failure.code
            );
        }
        return value;
    }
}
```

Example:

```java
Outcome<Integer> amount = Outcome.ok(100_000);
Outcome<String> label =
    amount.map(n -> "Total: " + n + " VND");

System.out.println(label.valueOrThrow()); // Total: 100000 VND

Outcome<Integer> invalid = Outcome.err(
    new FailureInfo("INVALID_AMOUNT", "Invalid monetary amount")
);

Outcome<String> stillInvalid =
    invalid.map(n -> "Total: " + n + " VND");

System.out.println(stillInvalid.isOk()); // false
```

`Outcome` here is minimal; production usage often needs generic error types, value equality, `flatMap`, two-branch handlers, and explicit null policies. Key point: **error context is data**, so it flows through pure transformations without throwing and catching exceptions at every step.

### Do Not Blindly Expose `Throwable`s as User-Facing Errors

Internal error representations may retain an original `Throwable` or diagnostic correlation ID. However, never expose full stack traces or raw infrastructure messages on public APIs.

A solid separation:

- **Business core:** `Result<Success, DomainError>` with clearly categorized errors.
- **I/O boundary:** translate `IOException` into infrastructure error or appropriate exception.
- **API/UI boundary:** decide public status codes and safe messages.
- **Internal logs/monitoring:** record full cause info with appropriate access controls.

## 17. Why `Optional.empty()` Is Not a Universal Error Adapter

`Optional` expresses **presence or absence of a value**, carrying no failure cause:

```java
import java.util.Optional;

Optional<String> absent = Optional.empty();
```

If reading a file fails and code converts it to `Optional.empty()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> unsafeRead(Path file) {
    try {
        return Optional.of(Files.readString(file));
    } catch (IOException ignored) {
        return Optional.empty();
    }
}
```

callers cannot distinguish:

- An optional file legitimately absent under accepted policy.
- File exists without read permission.
- I/O hardware failure.
- Unreadable content due to infrastructure fault.

Return `Optional.empty()` only when **the business contract explicitly defines which specific cases count as normal absence**. Other failures must propagate or be modeled separately.

### Example of Narrowly Classified Errors

For an optional config file, if policy states "use defaults if file is absent," catch `NoSuchFileException` and return empty **only for that error**, letting other `IOException`s propagate.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> readOptionalFile(Path file)
        throws IOException {
    try {
        return Optional.of(Files.readString(file));
    } catch (NoSuchFileException notFound) {
        return Optional.empty();
    }
}
```

If the system also needs to distinguish a file deleted mid-operation from one that never existed, check timing and error paths carefully. This example solely illustrates **not converting every `IOException` into absence**.

## 18. Retries Must Not Lose or Duplicate Side Effects

Once converted from checked to unchecked, an exception remains a failure signal. Whether to retry must depend on **failure kind, idempotency, request state, and operational policy**, not merely whether the exception extends `RuntimeException`.

A callback may write external data:

```java
@FunctionalInterface
interface RemoteWrite {
    void save(String data) throws java.io.IOException;
}
```

If a `save` call succeeded on the remote service yet the response was lost, retrying can **write duplicates**. An `UncheckedIOException` adapter does not solve this.

### When Are Retries Relatively Safe?

- The operation has an idempotency contract or stable request ID.
- The receiving system deduplicates requests.
- The failure is identified as transient/recoverable.
- Backoff, max attempts, timeouts, and cancellation are accounted for.
- Re-running preserves pipeline ordering semantics.

In particular, `InterruptedException` and `CancellationException` should generally not trigger automatic retries. Nor does an `IOException` from permission denial get fixed by retrying repeatedly.

### Logging the Same Error Multiple Times Is Also a Side Effect

If every adapter calls `logger.error` before throwing a wrapper, a single failure emits duplicate stack traces across layers. Agree on **the boundary layer responsible for final error logging**; lower layers propagate causes and add context only where meaningful.

## 19. Error Messages, Security, and Observability Boundaries

An exception can appear in logs, telemetry, HTTP responses, or alert emails. Each destination has **different audiences and trust levels**.

A practical guideline:

- **Controlled internal logs:** exception class, operation message, cause chain, and correlation ID where appropriate.
- **User-facing messages:** safe error codes / business wording without leaking accounts, keys, or internal topology.
- **Telemetry/metrics:** normalized error category, operation name, request ID, retry count; avoid raw file paths or sensitive user data in high-cardinality labels.
- **Error-conversion boundaries:** append only validated context; never concatenate raw untrusted user input arbitrarily into messages.

Example:

```java
class UserFacingError {
    final String code;
    final String message;

    UserFacingError(String code, String message) {
        this.code = code;
        this.message = message;
    }
}

static UserFacingError publicError(ConfigurationLoadException cause) {
    return new UserFacingError(
        "CONFIGURATION_UNAVAILABLE",
        "Configuration is temporarily unavailable"
    );
}
```

This does **not embed `cause` in the public response**. Meanwhile, internal logging/monitoring still captures the original `Throwable` and correlation ID for incident investigation.

### Do Not Classify Errors by String-Matching Messages

`ex.getMessage().contains("not found")` is fragile. Messages change across libraries, locales, and contexts. Prefer **exception types, structured error codes, or contract-defined fields**.

## 20. Testing Adapters: Do Not Just Check That It Throws

A sound adapter needs verification across several properties:

1. Callback returns normal value on success.
2. **Creating the adapter** does not immediately execute I/O.
3. `IOException` converts to the published unchecked exception type.
4. `getCause()` points to the **exact original `Throwable`**.
5. Unrelated runtime exceptions are not re-wrapped under pass-through policy.
6. In general adapters, `InterruptedException` restores the interrupt flag and preserves `cause`.
7. Stream-wrapped tasks fail **when the pipeline is traversed**, not when merely built.
8. Does not swallow `CancellationException` or `Error`.
9. Errors are safely classified and formatted at public boundaries.

### JUnit 5 Test Example

Assuming `IOAdapters` from earlier is defined, test directly:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class IOAdaptersTest {
    @Test
    void preservesOriginalCause() {
        IOException original = new IOException("disk unavailable");

        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(
                text -> { throw original; },
                "reading input"
            );

        UncheckedIOException thrown = assertThrows(
            UncheckedIOException.class,
            () -> adapted.apply("sample")
        );

        assertSame(original, thrown.getCause());
        assertTrue(thrown.getMessage().contains("reading input"));
    }

    @Test
    void returnsSuccessfulValue() {
        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(String::length, "counting");

        assertEquals(4, adapted.apply("Java"));
    }

    @Test
    void runtimeExceptionIsNotReplaced() {
        IllegalArgumentException original =
            new IllegalArgumentException("invalid");

        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(
                text -> { throw original; },
                "counting"
            );

        IllegalArgumentException thrown = assertThrows(
            IllegalArgumentException.class,
            () -> adapted.apply("Java")
        );

        assertSame(original, thrown);
    }
}
```

In this example, JUnit 5 is a **test dependency**, not part of Java SE. If a project does not use JUnit, write equivalent checks with `try/catch` and assertions.

### Testing Deferral

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<String, Integer> adapted =
    IOAdapters.uncheckedFunction(text -> {
        calls.incrementAndGet();
        return text.length();
    }, "counting");

System.out.println(calls.get()); // 0
System.out.println(adapted.apply("abc")); // 3
System.out.println(calls.get()); // 1
```

`AtomicInteger` here is solely a **test counter to observe call count**, not something making the callback pure. In business code, separate I/O reads from pure value transformations whenever possible.

### Testing Interruption Without Polluting the Test Thread

When testing an adapter that restores the interrupt flag, **clear the flag in `finally`** so subsequent tests are unaffected:

```java
import java.util.function.Function;

static void verifyInterruptPolicy() {
    Function<String, String> operation =
        CheckedAdapters.unchecked(
            ignored -> { throw new InterruptedException("stop"); },
            "waiting"
        );

    try {
        operation.apply("ignored");
        throw new AssertionError("Expected interruption");
    } catch (OperationInterrupted failure) {
        if (!(failure.getCause() instanceof InterruptedException)) {
            throw new AssertionError("Cause lost");
        }

        if (!Thread.currentThread().isInterrupted()) {
            throw new AssertionError("Interrupt flag lost");
        }
    } finally {
        // Thread.interrupted() reads and clears the interrupt flag.
        Thread.interrupted();
    }
}
```

In real multithreaded testing, run interrupt tests on a **dedicated thread** if the test runner enforces strict thread-state checks; the example illustrates the basic contract.

## 21. Designing Cleaner Pipelines with Pure Core and I/O Shell

A workflow can be divided into three parts:

1. **Read data**: I/O that may fail.
2. **Transform data**: prefer pure functions.
3. **Present or persist output**: separate I/O with its own policy.

```mermaid
flowchart LR
    A["Data source"] --> B["Read via I/O adapter"]
    B --> C["Pure transformation"]
    C --> D["Produce result"]
    B -.->|IOException| E["UncheckedIOException + cause"]
    E --> F["Error-handling boundary"]
    D --> G["Output layer / destination I/O"]
```

Example:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.function.Function;

final class DocumentPipeline {
    static String normalize(String content) {
        return content.trim().toUpperCase(Locale.ROOT);
    }

    static Function<Path, String> loadAndNormalize() {
        Function<Path, String> read =
            IOAdapters.uncheckedFunction(
                Files::readString,
                "reading document"
            );

        return read.andThen(DocumentPipeline::normalize);
    }

    static String load(Path path) {
        return loadAndNormalize().apply(path);
    }
}
```

Note:

- `normalize` is a pure function with respect to string input and fixed locale.
- `Files.readString` is I/O, wrapped at the boundary that must match `Function`.
- `Function.andThen` chains behaviors; it **does not handle errors automatically**.
- If reading fails, `normalize` does not run, and the exception propagates with its cause.
- To treat errors as data, convert at a higher boundary into an appropriate `Result`.

`Files::readString` uses Java 11+ and has overloads; the target type and chosen parameters let the compiler pick the right overload. For complex APIs, writing `(Path p) -> Files.readString(p)` is often clearer.

### What If Input or Output Needs Business Validation?

Do not convert parsing or rule failures into `IOException` just to reuse an I/O adapter. For example:

- `IOException`: input data could not be read.
- `NumberFormatException`: string does not represent a valid number.
- `ValidationError`: parsed number violates domain constraints.
- `PersistenceFailure`: result could not be saved.

Each error belongs to a **semantic layer**. Good pipeline design preserves those boundaries rather than forcing every branch into a single unstructured `RuntimeException`.

## 22. Common Mistakes and Fixes

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| `catch (IOException e) { return ""; }` | Turns failure into fake valid data | Return typed error or propagate error |
| `new RuntimeException(e.getMessage())` | Loses `cause` and original stack | `new RuntimeException(context, e)` |
| Wrapping everything in `UncheckedIOException` | Inappropriate for non-`IOException` errors | Use error-specific wrapper |
| Catching `Exception` and turning all into business errors | Masks bugs and cancel/interrupt signals | Catch precisely, classify separately |
| Catching `Throwable` in normal adapters | Can swallow critical `Error`s | Avoid catching `Throwable` without special contract |
| Catching `InterruptedException` without handling flag | Loses stop signal | Propagate or `interrupt()` before wrapping |
| Retrying `CancellationException` automatically | Violates cancellation request | Preserve cancellation semantics |
| Logging only message, dropping `Throwable` | No cause chain for debugging | Log `Throwable` at internal boundary |
| Wrapping at every step without adding context | Deep cause chains and noisy logs | Wrap only at meaning-changing boundaries |
| Turning every `IOException` into `Optional.empty()` | Conflates absence with outage | Treat only defined absence errors as empty |
| Calling `exceptionally` returning unconditional default | Turns failures into fake success | Define explicit fallback policy |
| Hardcoding `getCause().getCause()` | Breaks if wrapper depth changes | Traverse cause chain safely |
| Ignoring suppressed exceptions | Loses resource-close failure info | Use try-with-resources and log full `Throwable` |
| Retrying non-idempotent write calls | Duplicates side effects | Stable request ID and server-side check |
| Creating adapter and forgetting terminal operation | Stream never runs, I/O never happens | Understand Stream evaluation semantics |
| Creating `Supplier` assuming caching | Multiple calls may repeat I/O | Caching/memoization is a separate policy |
| Using casts/sneaky throws instead of error policy | Runtime contract invisible in signatures | Choose `throws`, cause-preserving wrapper, or `Result` |

## 23. Process for Choosing an Adapter in a Real API

Before writing an exception adapter, answer:

**Step 1 — Identify the target SAM.** Does the API require `Function`, `Consumer`, `Supplier`, `Callable`, or a custom interface? Does the SAM declare `throws`?

**Step 2 — Identify the source failure type.** Is it `IOException`, `SQLException`, `InterruptedException`, `RuntimeException`, or an expected business failure?

**Step 3 — Evaluate keeping `throws`.** Can you update the API or use a callback interface with `throws`? If so, that is often simpler and more transparent.

**Step 4 — Pick the conversion boundary.** Should you use `UncheckedIOException`, a domain exception, or `Result`? Which layer has enough context to recover or report?

**Step 5 — Preserve the cause.** Any new exception must retain `cause`. If suppressed exceptions exist, do not drop them by saving only the message.

**Step 6 — Protect interrupts and cancellations.** If `InterruptedException` is possible, specify re-interrupt/propagation; keep `CancellationException` per contract.

**Step 7 — Check evaluation timing.** Does the adapter only create a callback or start execution? Does the Stream have a terminal operation? Has a `CompletableFuture` been started?

**Step 8 — Verify resources and retries.** Who closes streams/files/connections? Are retries allowed? Is the operation idempotent?

**Step 9 — Design messages and logging.** Add useful context, redact sensitive data, avoid duplicate logging at every layer.

**Step 10 — Test.** Test success, failure, `getCause()` identity, unaltered runtime exceptions, interrupt/cancellation, and execution timing.

The ultimate goal is not a "clever" universal adapter, but **an understandable error contract that preserves enough information to act on**.

## 24. Practice Exercises

### Exercise 1 — Why Doesn't the Lambda Compile?

Consider:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Function<Path, String> read = path -> Files.readString(path);
```

Why is the assignment invalid? Do you need to give up lambdas?

**Answer:** `Function.apply` does not declare `throws IOException`, whereas `Files.readString` can throw checked `IOException`. You do not have to abandon lambdas; use `IOFunction<Path,String>` with `throws IOException`, or use an adapter wrapping `IOException` into `UncheckedIOException` with `cause`.

### Exercise 2 — Preserving `cause`

Which snippet preserves the original root cause?

```java
IOException original = new IOException("connection closed");

// A:
RuntimeException a = new RuntimeException(original.getMessage());

// B:
RuntimeException b = new RuntimeException("Cannot load config", original);
```

**Answer:** B. `b.getCause() == original` is true. A copies text only, losing the original `Throwable` reference.

### Exercise 3 — Picking the Right Wrapper

A lambda can throw `SQLException`. Should you always wrap it with `new UncheckedIOException(...)`?

**Answer:** No. `UncheckedIOException` is for `IOException`. For `SQLException`, use a storage-layer or domain exception with `cause`, keep declaring `throws SQLException`, or convert to a typed error depending on contract.

### Exercise 4 — `Consumer` vs `Function`

A callback writes a file and returns no value. Should you build an adapter for `Function<T,R>` or `Consumer<T>`?

**Suggested answer:** `Consumer<T>` fits if the target API expects `void accept(T)`. Define `IOConsumer<T>` with `throws IOException` and adapt to `Consumer<T>` with an explicit error policy.

### Exercise 5 — Thread Interruption

An adapter catches `InterruptedException` and only throws `new RuntimeException("failed")`. What is wrong with that?

**Answer:** Yes, there are problems: it loses `cause` and may lose the thread's interrupt flag. If the checked exception cannot propagate, typically call `Thread.currentThread().interrupt()` and throw an exception carrying `cause`; or design the API to propagate `InterruptedException`.

### Exercise 6 — Futures and Cause Chains

`CompletableFuture.join()` throws `CompletionException`; its cause is `UncheckedIOException`; the next cause is `IOException`. Should you classify by `ex.getMessage()` alone?

**Answer:** No. Inspect error types along the cause chain and task context. Keep the full cause for logging and boundary conversion; do not assume every failed future is an I/O failure.

### Exercise 7 — Suppressed Exceptions

A document-processing operation fails and closing the stream also throws. With `try-with-resources`, where does the close error reside when the primary failure is kept as the main exception?

**Answer:** Inside `getSuppressed()` of the primary exception. When wrapping the primary exception as `cause`, preserve that `Throwable` so associated suppressed exceptions are not lost.

### Exercise 8 — `Optional` Is Not an Error Type

A config-reading method catches all `IOException`s and returns `Optional.empty()`. Why is this dangerous?

**Answer:** It conflates "legitimately absent" with permission denial, I/O faults, or system outages. Return empty only for contract-permitted absence cases, such as a specific `NoSuchFileException`; other failures must propagate or convert to appropriate error types.

### Exercise 9 — Retrying After Failure

A callback sending an invoice may have succeeded on the remote service while the client missed the response. The adapter turns the error into `UncheckedIOException` and the system automatically retries three times. Is this safe?

**Answer:** You cannot assume it is safe. It needs idempotency keys, status checks, retry limits, and orchestration policies. Converting the exception type does not make sending safe to repeat.

### Exercise 10 — Choosing a Design

There are three steps: read a file (can throw `IOException`), parse data into a domain structure (can be invalid), then compute a pure sum. Propose where errors should be handled.

**Suggested answer:** Keep file reading at the I/O boundary with `throws IOException` or a cause-preserving adapter; use typed domain errors or categorized exceptions for parsing; keep summing as a pure function accepting only valid data. Translate errors into UI/HTTP messages at the responsible outer layer rather than turning read failures into empty strings to feed parsing.

## 25. Key Takeaways

**Exception adapters let a lambda with checked exceptions work with APIs expecting functional interfaces without `throws`.** Yet a proper adapter does more than make code compile: it enforces an **explicit error-conversion policy**, preserves the root cause via `cause`, classifies failures properly, never swallows interrupts/cancellations, and never fabricates fake successes.

`UncheckedIOException` is a useful specialized option for `IOException`; domain exceptions with constructors taking `Throwable cause` fit transitions into business error language; `Result/Either` fits expected failure branches as data. Use `try-with-resources` to retain suppressed exceptions, be careful with `CompletionException` and `ExecutionException` in async flows, and retry only when I/O contracts permit it.

In functional design, keep **the data-transformation core as pure as possible**, isolate I/O at testable boundaries, name adapters to reflect intent, and wrap only where it genuinely adds meaning. **Root-cause error information is an essential part of the operational contract**, not a detail to discard merely to shorten a lambda chain.
