# Checked Exceptions and Constraints from Functional Interface Signatures

In Java, lambdas let you pass behavior as a value: instead of writing an anonymous class, you can pass a function into `map`, `filter`, `forEach`, or an API of your own design. However, when a lambda calls a method that can throw a **checked exception**, many developers hit a compile error even though similar code runs fine in an ordinary Java method.

For example, `Files.readString(path)` declares `throws IOException`. A lambda assigned to `Function<Path, String>` will not be allowed to let `IOException` escape directly, because **`Function.apply` declares no checked exceptions**. Meanwhile, if the lambda's target is a functional interface whose abstract method declares `throws IOException`, the very same expression compiles cleanly.

This lesson belongs to the **Lambdas in Java** chapter of the **FUNCTIONAL_PROGRAMMING** module. We will explore this checking mechanism from the language model, then connect it to pure functions, higher-order functions, composition, modeling errors as data, and side-effect boundaries. It is essential to distinguish **whether an exception is permitted by a signature** from **whether a function is truly pure**.

**Learning Objectives:** After this lesson, you can explain the `throws` constraints of a SAM method, predict which lambdas/method references compile, choose among `try/catch`, a `ThrowingFunction` interface, unchecked-exception adapters, and a `Result` type, and avoid swallowing errors or losing the root cause.

Illustrative examples use Java 17 or later syntax when `record` and `sealed interface` appear; examples using only lambdas, `Function`, `Callable`, or `IOException` apply more broadly. Code snippets can be understood standalone or placed inside a demonstration class alongside previously introduced declarations.

## 1. A File-Reading Lambda: Why Does the Target Type Decide Compilation?

First, consider a regular Java method:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readText(Path path) throws IOException {
    return Files.readString(path);
}
~~~

This is an explicit contract: callers must handle or declare `IOException` when using `readText` in a checked-exception context.

Now try passing the file read into `Function<Path, String>`:

~~~java
import java.util.function.Function;

// DOES NOT COMPILE:
// Function<Path, String> reader = path -> Files.readString(path);
~~~

The error is not in lambda syntax or return type. `Files.readString(path)` can throw an uncaught `IOException`; the abstract method the lambda must implement is:

~~~java
@FunctionalInterface
interface Function<T, R> {
    R apply(T value);
    // The real interface in java.util.function also has
    // default methods; apply has no "throws IOException".
}
~~~

This is merely an **outline of the core abstract signature**, not a complete copy of `java.util.function.Function`.

At compile time, Java checks the lambda body against the **target type** and its single abstract method. Because `apply` does not permit `IOException` to escape as a checked exception, the compiler rejects the lambda above.

### Try Again with a Functional Interface Declaring `throws`

~~~java
import java.io.IOException;
import java.nio.file.Path;
import java.nio.file.Files;

@FunctionalInterface
interface FileReader {
    String read(Path path) throws IOException;
}

FileReader reader = path -> Files.readString(path);
// VALID: FileReader.read permits IOException.
~~~

The two lambdas have the exact same body, yet **different target signatures**, resulting in different check outcomes.

> Quick rule of thumb: **A checked exception can escape a lambda body only if it is permitted by the `throws` clause of the corresponding SAM method, or else handled inside the lambda.** *Unchecked* exceptions are not constrained by declarations in that way.

## 2. SAM, Functional Interfaces, and Target Typing

**SAM** (*Single Abstract Method*) is the single functional abstract method of a *functional interface*. A lambda does not carry a "standalone function type" as in some functional languages; it is converted according to a **target type that is a functional interface**.

Example:

~~~java
@FunctionalInterface
interface StringTask {
    String run() throws java.io.IOException;
}
~~~

This interface is a functional interface because it has one abstract method to implement. `@FunctionalInterface` asks the compiler to verify that condition; the annotation is helpful yet **not mandatory** to use an interface as a lambda target.

A lambda expression:

~~~java
StringTask task = () -> "Hello";
~~~

is interpreted as implementing `run()`. If the lambda body throws `IOException`, that also satisfies `throws IOException` on `run`.

### 2.1. Distinguishing the Lambda Body Type from the SAM Method Type

Consider the same exception-throwing expression:

~~~java
import java.io.IOException;

@FunctionalInterface
interface ThrowingAction {
    void run() throws IOException;
}

ThrowingAction a = () -> {
    throw new IOException("Could not read file");
};

// DOES NOT COMPILE:
// Runnable b = () -> {
//     throw new IOException("Could not read file");
// };
~~~

`ThrowingAction.run()` allows `IOException`, whereas `Runnable.run()` declares no checked exceptions.

The SAM signature also constrains **parameter count, parameter types, and result type**. For instance, a zero-argument lambda cannot be assigned directly to `Function<Path, String>`, because `Function.apply` requires one argument. Exception checking is **one part** of lambda compatibility checking, not the entire process.

### 2.2. Target Type Is Determined by Context

~~~java
import java.util.concurrent.Callable;

Callable<String> job = () -> "Done";
Runnable action = () -> System.out.println("Executed");
~~~

In an assignment expression, the variable on the left supplies the target type. The target type can also come from a **method parameter**, a cast to a functional interface, or other contexts permitted by Java.

Therefore, you cannot look solely at the text `() -> ...` and conclude which checked exceptions that lambda may throw. You must check **what functional interface is required at the usage site**.

### 2.3. `throws` Is Permission, Not a Guarantee That an Error Will Be Thrown

A lambda that throws no checked exceptions can still be assigned to a SAM interface with `throws IOException`:

~~~java
FileReader constantReader = path -> "Default content";
~~~

`throws IOException` means that kind of error **is allowed to escape**, not that every invocation throws it. Conversely, declaring no `throws` does not mean the function can never fail: unchecked exceptions can still occur.

## 3. `Runnable` and `Callable`: Two Signatures, Two Error Contracts

Two standard interfaces look similar yet differ significantly:

~~~java
@FunctionalInterface
interface RunnableLike {
    void run();
}

@FunctionalInterface
interface CallableLike<V> {
    V call() throws Exception;
}
~~~

These are interfaces **modeling the key SAM signatures**, not redefinitions of `java.lang.Runnable` and `java.util.concurrent.Callable`.

| Standard interface | SAM | Result | Checked exceptions allowed to escape? |
| --- | --- | --- | --- |
| `Runnable` | `void run()` | Returns no value | No, per `run` signature |
| `Callable<V>` | `V call() throws Exception` | Returns `V` | Yes, within `Exception` |
| `Supplier<V>` | `V get()` | Returns `V` | No, per `get` signature |

Example with a file:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

Path path = Path.of("config.txt");

Callable<String> loadCallable =
        () -> Files.readString(path);  // Valid.

// DOES NOT COMPILE:
// Supplier<String> loadSupplier =
//         () -> Files.readString(path);
~~~

`Callable.call` declares `throws Exception`, so `IOException`, being a subtype of `Exception`, is permitted to escape. However, **`Callable`'s contract is broader than `throws IOException`**: when calling `loadCallable.call()` directly, Java sees `Exception` in general, not just `IOException`.

If an API needs to specifically distinguish file-reading errors, a custom interface with `throws IOException` can be more precise. If you need a task running on an `ExecutorService`, `Callable` fits, provided you understand how `Future.get()` wraps errors in `ExecutionException` and executor-managed cancellation/interruption.

## 4. Common Interfaces in `java.util.function`

Standard interfaces such as `Function`, `Predicate`, `Consumer`, `Supplier`, `BiFunction`, and `UnaryOperator` declare no checked exceptions on their main SAM.

| Interface | Core abstract signature | Usage example |
| --- | --- | --- |
| `Function<T,R>` | `R apply(T value)` | `Stream.map`, `Optional.map` |
| `Predicate<T>` | `boolean test(T value)` | `Stream.filter` |
| `Consumer<T>` | `void accept(T value)` | `forEach` |
| `Supplier<T>` | `T get()` | Supplying values on demand |
| `BiFunction<T,U,R>` | `R apply(T left, U right)` | `thenCombine`, `Map.compute` |
| `UnaryOperator<T>` | Inherits `T apply(T)` | Same-type transformation |

Consequently, the following calls **do not compile if uncommented**, when reading can throw `IOException`:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<Path> paths = List.of(Path.of("a.txt"), Path.of("b.txt"));

// DOES NOT COMPILE:
// List<String> texts = paths.stream()
//         .map(path -> Files.readString(path))
//         .toList();

// DOES NOT COMPILE:
// paths.forEach(path -> System.out.println(Files.readString(path)));
~~~

`Stream.map` accepts `Function` and `forEach` accepts `Consumer`; neither SAM has `throws IOException`. This **does not mean Streams forbid I/O** or guarantee callbacks are pure: it merely means checked `IOException` cannot escape through those signatures.

### Unchecked Exceptions Can Still Escape

~~~java
import java.util.function.Function;

Function<Integer, Integer> unsafeInverse = n -> {
    if (n == 0) {
        throw new IllegalArgumentException("0 is not accepted");
    }
    return 100 / n;
};
~~~

`IllegalArgumentException` is a `RuntimeException`, needing no declaration on `Function.apply`. A `Function` can also write logs, read the clock, or mutate shared variables. Thus, **a signature declaring no checked exceptions is no certificate of a pure function, no errors, or no side effects**.

## 5. Method References Are Also Subject to Checked Exception Constraints

Lambdas and *method references* like `Files::readString` are two ways of passing behavior into a functional interface context. The referenced method can throw checked exceptions; Java checks whether the target permits that exception type.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

@FunctionalInterface
interface PathReader {
    String read(Path path) throws IOException;
}

PathReader good = Files::readString; // Valid.

// DOES NOT COMPILE:
// Function<Path, String> bad = Files::readString;
~~~

Merely changing syntax from a lambda to a method reference **cannot bypass `throws`**.

### Not Every Method Reference Throws Checked Exceptions

~~~java
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> nameOnly =
        path -> path.getFileName().toString();
~~~

This snippet calls no API declaring checked exceptions, so it fits `Function<Path,String>` (setting aside unchecked errors like `NullPointerException` or inputs lacking a filename). Do not identify I/O merely from an input having type `Path`; check **which APIs the computation actually invokes**.

## 6. Approach 1: Catching the Exception Inside the Lambda

If the target API is fixed to `Function<T,R>`, you can catch the checked exception inside the lambda body:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

Function<Path, String> readUnchecked = path -> {
    try {
        return Files.readString(path);
    } catch (IOException e) {
        throw new UncheckedIOException(
                "Failed to read file: " + path, e);
    }
};
~~~

Now the lambda only lets an unchecked exception (`UncheckedIOException`) escape, which `Function.apply` permits. The original `IOException` is preserved as `cause`, allowing higher error-handling layers to inspect the root reason.

What changed is the **error representation channel in the API**:

~~~text
Path -> String throws IOException
          |
          | Catch IOException, wrap in UncheckedIOException
          v
Function<Path,String>
  apply(Path) -> String or throws UncheckedIOException
~~~

What **did not** change: the file read still performs I/O and can fail; wrapping the error does not turn it into a pure computation.

### Mistakes to Avoid

~~~java
// Semantically wrong: swallows the error and turns "read failure" into empty content.
//
// Function<Path, String> wrong = path -> {
//     try {
//         return Files.readString(path);
//     } catch (IOException e) {
//         return "";
//     }
// };
~~~

If an empty file is a valid value, this approach fails to distinguish "empty file" from "unreadable file." Choosing a fallback requires an **explicit business contract**, not just making the code compile.

Also avoid `throw new RuntimeException(e.getMessage())`, which loses the error type and original stack trace. When wrapping, preserve `e` as `cause`, use `UncheckedIOException` for `IOException` where appropriate, or switch to an error-bearing result type.

## 7. Approach 2: Defining `ThrowingFunction<T,R,E>`

When you want to **keep the checked exception in the signature**, you can define a custom functional interface:

~~~java
@FunctionalInterface
interface ThrowingFunction<T, R, E extends Exception> {
    R apply(T input) throws E;
}
~~~

`E extends Exception` lets you represent a specific checked exception type, such as `IOException`.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingFunction<Path, String, IOException> reader =
        Files::readString;

// Caller must catch or declare IOException.
// String content = reader.apply(Path.of("config.txt"));
~~~

Inside a method declaring `throws IOException`, you can use it:

~~~java
static String readWithThrowingFunction(
        Path path
) throws IOException {
    ThrowingFunction<Path, String, IOException> read =
            Files::readString;
    return read.apply(path);
}
~~~

Unlike `Function<Path,String>`, the error type `IOException` is clearly visible in `ThrowingFunction<Path,String,IOException>`.

### 7.1. The Exception Type Is Part of the Abstract Signature

In normal usage, declaring

~~~java
ThrowingFunction<Path, String, IOException> reader;
~~~

signals that calling `reader.apply(path)` may throw an `IOException`, even if a concrete implementation throws nothing. Declaring only `ThrowingFunction<Path,String,Exception>` forces callers to handle the broader `Exception`, reducing precision.

Still, the type parameter `E` is a **static checking contract**, not a mechanism forbidding other side effects in the callback. Inside the lambda, code can still log, mutate shared data, or throw `RuntimeException` unimpeded by `E`.

### 7.2. Composing Operations with the Same Error Type

You can write a higher-order function to chain two `ThrowingFunction`s:

~~~java
static <A, B, C, E extends Exception>
ThrowingFunction<A, C, E> andThenChecked(
        ThrowingFunction<A, B, E> first,
        ThrowingFunction<B, C, E> second
) {
    return input -> second.apply(first.apply(input));
}
~~~

Example:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

ThrowingFunction<Path, String, IOException> read =
        Files::readString;

ThrowingFunction<String, String, IOException> trim =
        String::trim;

ThrowingFunction<Path, String, IOException> readThenTrim =
        andThenChecked(read, trim);
~~~

`trim` does not actually declare `IOException`; it can still be used in a functional interface permitting `IOException` because `throws` describes **what is allowed**, not a requirement that an error actually occur.

The `andThenChecked` pattern preserves ordering: read the file first, then trim whitespace. It preserves a shared error type `E`, yet **does not directly handle** two steps with two different checked exceptions, such as `IOException` and `SQLException`. In that case, you must choose a broader contract, represent multiple error kinds via a sum type, or design suitable combinators; Java has no arbitrary generic union type combining two checked exceptions.

## 8. Approach 3: Adapting `ThrowingFunction` to `Function`

Many standard library methods lack overloads taking `ThrowingFunction`. You can create an **adapter** for I/O errors, keeping the repetitive `try/catch` in one place:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Function;

static <T, R> Function<T, R> uncheckedIO(
        ThrowingFunction<T, R, IOException> operation
) {
    return input -> {
        try {
            return operation.apply(input);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    };
}
~~~

Using the adapter with Stream:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

List<Path> paths = List.of(
        Path.of("a.txt"),
        Path.of("b.txt")
);

List<String> contents = paths.stream()
        .map(uncheckedIO(Files::readString))
        .toList();
~~~

The **success result** is the list of file contents; if reading fails, the terminal operation like `toList()` can terminate with `UncheckedIOException`. The adapter only converts a checked exception into an unchecked one to satisfy `Function`; it **does not guarantee all files can be read**.

### An Adapter Is Not the Final Error-Handling Strategy

When building an API, some layer must take appropriate responsibility for handling errors: surfacing errors to the UI, retrying when valid, halting a batch, or logging operational events. Wrapping exceptions merely to fit a calling interface can make higher functions **less aware of which errors might occur**, so clear documentation and rules are essential.

A generic adapter catching `Exception` and throwing `RuntimeException` might look convenient, yet easily obscures error origins, lumps unrelated failures together, and mishandles `InterruptedException`. Never wrap `InterruptedException` and discard the interrupted status: establish a cancellation policy and restore the interrupt flag (`Thread.currentThread().interrupt()`) when appropriate.

## 9. Approach 4: Turning Exceptions into Typed Data

In functional-style design, another direction is **returning a result distinguishing success and failure**, instead of letting exceptions escape calls. You can define a custom `Result<T,E>` type.

Java 17 and later example:

~~~java
sealed interface Result<T, E> permits Ok, Err {}

record Ok<T, E>(T value) implements Result<T, E> {}

record Err<T, E>(E error) implements Result<T, E> {}
~~~

Now the file-reading function **handles `IOException` internally**, representing the error as data:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static Result<String, IOException> readTextResult(Path path) {
    try {
        return new Ok<>(Files.readString(path));
    } catch (IOException e) {
        return new Err<>(e);
    }
}
~~~

Callers immediately see both possibilities in the type `Result<String,IOException>`. Instead of "having to remember to catch errors when calling," readers must **handle both `Ok` and `Err` branches** to process the outcome properly.

A usage pattern that preserves the original error:

~~~java
Result<String, IOException> outcome =
        readTextResult(Path.of("config.txt"));

if (outcome instanceof Ok<?, ?> ok) {
    System.out.println("Read succeeded: " + ok.value());
} else if (outcome instanceof Err<?, ?> err) {
    System.err.println("Read failed: " + err.error());
}
~~~

Here `instanceof Ok<?,?>` uses wildcards due to Java generic *type erasure* at runtime. In a full library design, you can define `map`, `flatMap`, and `fold` methods on `Result` to reduce direct branching.

### 9.1. Does `Result` Guarantee a Function Never Throws?

No. `readTextResult` only catches the **explicitly handled `IOException`**. It can still encounter `NullPointerException` if passed `null`, other unchecked exceptions, or fatal runtime errors. `Result<T,E>` states a contract for **modeled expected failures**, and cannot automatically eliminate every JVM failure.

### 9.2. Combining Steps That Can Fail

If reading content returns `Result<String,IOException>` and parsing config can return `Result<Config, ParseError>`, the system needs a common error design capable of representing both possibilities; you can use a sum type such as `ConfigError` with two variants. That is clearer than arbitrarily turning every error into `null` or an empty string.

For independent validations, an Applicative `Validation` can **accumulate multiple errors**; for chains where later steps depend on earlier results, `flatMap` on `Result` fits to short-circuit errors and continue on success. These functional abstractions express control flow cleanly, yet do not make file reading itself pure.

## 10. Checked Exceptions, Lambdas, and Errors in Streams

With Streams, a pipeline is typically **declared first** and runs only when a terminal operation is invoked. Consider:

~~~java
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

List<Path> inputs = List.of(Path.of("a.txt"));
Stream<String> pipeline =
        inputs.stream().map(uncheckedIO(java.nio.file.Files::readString));

// Reading is triggered when consuming the pipeline.
List<String> result = pipeline.toList();
~~~

`map` is a lazy *intermediate operation*; constructing the pipeline does not yet trigger reading all files. `UncheckedIOException` can arise at **consumption time**, not immediately when building the `map` expression.

This has two consequences:

1. Putting `try/catch` only around **Stream construction** without covering consumption misses when errors actually happen.
2. When processing multiple files, whether one failure aborts the whole pipeline or stays isolated per element must be decided by your **result contract and combinators**.

Example turning **each file's** failure into a `Result`:

~~~java
List<Result<String, IOException>> outcomes =
        inputs.stream()
              .map(path -> readTextResult(path))
              .toList();
~~~

Each file is attempted and produces `Ok` or `Err` for `IOException`. This is a different policy from an adapter throwing `UncheckedIOException`, which can terminate the entire collection step abruptly on the first error.

### Do Not Confuse Laziness with Purity

Stream pipelines can be lazily evaluated; yet lambdas inside can still perform I/O, log, or mutate shared variables. **Lazy evaluation only governs when computation happens, not whether it has side effects.** This matters even more if switching to `parallelStream()`, because execution order and safety of accessing shared state can change.

## 11. `CompletableFuture`: Checked Exceptions in Asynchronous Callbacks

`CompletableFuture` callbacks commonly use standard interfaces such as `Supplier` or `Function`, so the same checked-exception constraints apply.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;

// DOES NOT COMPILE:
// CompletableFuture<String> future =
//         CompletableFuture.supplyAsync(
//                 () -> Files.readString(Path.of("config.txt")));
~~~

One way to handle it is wrapping the error in `CompletionException`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

Path path = Path.of("config.txt");

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> {
            try {
                return Files.readString(path);
            } catch (IOException e) {
                throw new CompletionException(e);
            }
        });
~~~

`CompletionException` is an unchecked exception that can hold `IOException` as its cause. If the future completes exceptionally, `future.join()` can throw `CompletionException`; callers should inspect the cause chain rather than assuming `join()` declares `IOException`.

### Differences Between Error Signatures and Execution Scheduling

- `supplyAsync` typically schedules work immediately when called; `CompletableFuture` **is not a lazy task description** that only starts when `join` is called.
- `thenApply` takes `Function`, declaring no checked exceptions; `thenCompose` uses `Function<T,CompletionStage<U>>` to chain dependent steps, also disallowing checked exceptions from escaping directly.
- A callback throwing an unchecked exception can cause the future and dependent stages to complete exceptionally; `CompletableFuture<T>` **does not encode all failure types in its type**.
- Canceling a future does not guarantee canceling all underlying I/O requests. Tasks and libraries need dedicated cancellation/timeout policies.

Thus, switching from synchronous to asynchronous lambdas does not remove checked-exception constraints; instead, **handling context and how errors are observed change**.

## 12. Resources: `throws` and `try-with-resources` Solve Two Different Problems

`throws IOException` signals potential read failures, whereas managing resource lifecycles is a separate problem. For example, with `Files.lines`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlankLines(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
~~~

The `try-with-resources` block guarantees calling `close()` on the Stream upon exiting the block, even if consumption fails. With `Files.lines`, **opening** the stream can throw checked `IOException`; an I/O error occurring **while lazily consuming the stream** can be reported as `UncheckedIOException`.

These are two distinct concerns to separate:

- **Which error kinds may escape** per function signatures and exception mechanisms.
- **Resource lifecycle**: when it opens, where it is used, when it closes, and how close failures are handled.

Returning a Stream backed by an external resource outside the scope where the resource is closed can cause consumption to fail. Wrapping it in `Supplier<Stream<String>>` does not create automatic closing either. The API must specify who owns the resource and the valid consumption scope.

## 13. Checked Exceptions and API Design at Side-Effect Boundaries

From a functional programming perspective, a durable design typically separates two layers:

~~~text
                    I/O Layer
          Path -> read file / call API
             |     IOException
             v
       Result<RawData, ReadError>
             |
             | Validated data
             v
                  PURE CORE
        parse -> validate -> transform
             |
             v
      Result<DomainValue, Error>
             |
             v
      Adapter: write/display/HTTP response
~~~

Keeping pure computation in small functions lets you test without I/O:

~~~java
static String normalizeConfigText(String raw) {
    return raw.strip();
}
~~~

An effectful adapter performs the read:

~~~java
static Result<String, IOException> loadNormalized(Path path) {
    Result<String, IOException> loaded = readTextResult(path);

    if (loaded instanceof Ok<?, ?> ok) {
        String raw = (String) ok.value();
        return new Ok<>(normalizeConfigText(raw));
    }

    // Only Err remains after ruling out Ok.
    return loaded;
}
~~~

In this Java 17 example, the cast appears because `instanceof` uses wildcards for erased generic types. A complete `Result` library can provide a `map` method to express pure transformations without casting at every site.

**Key limitation:** `loadNormalized` still **performs I/O**, even though its signature returns `Result` and declares no `throws IOException`. Turning exceptions into data does not automatically make a file-reading function pure.

## 14. Comparing Four Ways to Represent Errors in Lambdas

| Approach | Type / example | Pros | Trade-offs |
| --- | --- | --- | --- |
| Catch inline | `Function<Path,String>` with `try/catch` | Simple, fits standard APIs | Easy to duplicate code or accidentally hide errors |
| Custom `throws` interface | `ThrowingFunction<Path,String,IOException>` | Keeps error type in signature | Standard `Stream.map` does not accept it directly |
| Convert to unchecked | `uncheckedIO(Files::readString)` | Easy to chain with `Function`/Streams | Error type is no longer checked at call sites |
| Convert to data | `Result<String,IOException>` | Explicit success/failure branches, composable | Needs result type and combinators; does not prevent unchecked exceptions |

Not every project should write a general-purpose `ThrowingFunction` or `Result` library. For a single simple read, `try/catch` with explicit error handling may be best. When pipelines reuse operations, a well-named adapter reduces boilerplate. When errors are domain outcomes to display or record, `Result` is often clearer.

### When Two Steps Have Two Different Checked Exceptions

Suppose reading a file can throw `IOException`, and saving to a database can throw `SQLException`. Java allows a method to declare:

~~~java
static void importData(Path source)
        throws java.io.IOException, java.sql.SQLException {
    // read -> parse -> database write
}
~~~

However, a single `ThrowingFunction<T,R,E>` with `E extends Exception` cannot automatically hold both error types as an **arbitrary union type** in `E`. You could choose `E = Exception` at the cost of precision, or define an `ImportError` (sum type) with variants for read, parse, and write failures. That is a **domain error modeling** decision, not a lambda syntax limitation to patch over with indiscriminate `try/catch`.

## 15. Common Misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "Lambdas cannot throw checked exceptions." | They can, if the target SAM permits that checked exception type or it is handled inside. |
| "Any lambda with `throws IOException` works with `Function`." | No; `Function.apply` does not declare checked `IOException`. |
| "Changing `path -> Files.readString(path)` to `Files::readString` will compile." | No, if the target type still disallows `IOException`. |
| "`Callable` and `Runnable` differ only in return value." | They also differ in `throws Exception` on `Callable.call`. |
| "Using `UncheckedIOException` finishes handling the error." | It is a way to **propagate the error** via an unchecked exception; an appropriate layer still needs a handling policy. |
| "No `throws` means no I/O." | A function can do I/O and catch/wrap errors, or have non-exception side effects. |
| "`Result` makes file reading pure." | No; it merely represents expected errors as return values. |
| "`Stream.map` always executes callbacks immediately." | `map` is a lazy intermediate operation; callbacks generally run when the Stream is consumed. |
| "`CompletableFuture` completely hides errors because it runs asynchronously." | Errors can be captured as exceptional completion and surfaced via `join/get`. |
| "Catching `Exception` and returning `null` is enough." | Loses error causes and conflates errors with valid absent values. |
| "`ThrowingFunction` guarantees a pure callback." | Checked-exception signatures do not describe all side effects or hidden state. |

## 16. Workflow for Handling Checked Exceptions in Lambda Design

When facing a compile error involving `IOException`, `SQLException`, or another checked exception inside a lambda, proceed in order:

1. **Identify the target functional interface.** Does the API expect `Function`, `Supplier`, `Consumer`, `Callable`, or a custom interface? Check exactly what `throws` the SAM method declares.
2. **Distinguish expected failures from programming bugs.** Do not automatically collapse every `Exception` into one generic message. I/O failures, invalid data, and programming errors usually need different policies.
3. **Determine who should handle the error.** If the current layer has enough context to recover or report, use `try/catch` here. Otherwise, consider propagating the error via a `throws`-capable interface signature.
4. **If a standard API is required**, pick an explicit adapter translating checked exceptions to unchecked ones or a result type; document failure behavior.
5. **Do not lose the root cause.** When wrapping exceptions, preserve `cause`; when converting to `Result`, retain useful error types/details for handling.
6. **Check when effects occur.** Streams may be lazy; `CompletableFuture` may schedule eagerly; callbacks may execute repeatedly, especially under retries or contention.
7. **Determine resource lifetimes.** When opening files, Streams, sockets, or connections, exception handling does not replace closing and release rules.
8. **Separate pure logic from I/O.** Boundary layers call libraries and manage errors; the core uses obtained data to transform, validate, or compute.

## 17. Testing Error Behavior Rather Than Just Compilation

For an adapter like `uncheckedIO` or `readTextResult`, test at least:

- **Existing readable file:** is data returned accurately?
- **Non-existent file:** does failure preserve the `IOException` type or root cause?
- **Valid empty file:** is it distinguished from a read failure?
- **Stream pipeline:** are consumption-time errors handled properly by the terminal caller?
- **Asynchronous execution:** does `CompletionException` preserve the cause? Does the callback run once per application contract or can it retry?
- **Resources:** are files/Streams closed on both success and error paths?

Simple framework-free example:

~~~java
import java.io.IOException;
import java.nio.file.Path;

Result<String, IOException> outcome =
        readTextResult(Path.of("a-file-that-does-not-exist.txt"));

boolean failedAsExpected = outcome instanceof Err<?, ?>;
System.out.println(failedAsExpected); // true if the file truly does not exist.
~~~

Do not rely on an assumed hardcoded path for reliable cross-machine tests; in real automated tests, create temporary files with proper APIs and explicitly manage cleanup or failure conditions. A few happy-path examples do not prove all failure branches are handled; test edge cases and review error policies.

## 18. Practice Exercises

**Exercise 1 — Predict Compile Errors.** Given `Path path = Path.of("config.txt")`, which expressions compile: (a) `Supplier<String> s = () -> Files.readString(path)`; (b) `Callable<String> c = () -> Files.readString(path)`; (c) `FileReader r = Files::readString`; (d) `Function<Path,String> f = Files::readString`? Explain based on each SAM's `throws`.

**Exercise 2 — Catching Exceptions Properly.** Write a `Function<Path, String>` reading a file via `Files.readString` and converting `IOException` into `UncheckedIOException`, preserving `cause`. Why can returning `""` on failure hide bugs?

**Exercise 3 — Error-Typed Functional Interface.** Define `ThrowingFunction<T,R,E extends Exception>`. Assign a file-reading method reference to `ThrowingFunction<Path,String,IOException>` and explain how callers must handle errors.

**Exercise 4 — Composition.** Use `andThenChecked` to chain `Files::readString` and `String::trim`. Why can a trimming function that does not throw `IOException` still fit `ThrowingFunction<String,String,IOException>`?

**Exercise 5 — Lazy Streams.** Build a Stream from a list of `Path`s using `map(uncheckedIO(Files::readString))`. Do I/O errors typically occur when constructing the Stream or when a terminal operation consumes it? Where should error handling be placed?

**Exercise 6 — Turning Errors into Data.** Design `readTextResult(Path): Result<String, IOException>`. Compare with throwing `UncheckedIOException`: what difference appears in the return type, and do both still perform I/O?

**Exercise 7 — `CompletableFuture`.** Why does `supplyAsync(() -> Files.readString(path))` fail to compile? Wrap the error in `CompletionException` and explain what can be thrown on `join()`.

**Exercise 8 — Resources.** Write a function counting non-blank lines from `Files.lines(path)` using `try-with-resources`. Why does `throws IOException` not tell the entire story of errors that can arise while consuming the Stream?

**Exercise 9 — Two Checked Exception Types.** A pipeline reads a file (`IOException`) and writes to a database (`SQLException`). Choose among these designs: declare multiple errors, use a shared error type, or convert to `Result` with error variants. State the trade-off of simply using `throws Exception`.

**Exercise 10 — Purity.** Given `Function<Integer,Integer> f = n -> { System.out.println(n); return n * 2; };`, why does `f` compile despite having a side effect? How can pure function composition laws be affected if callbacks log or mutate shared state?

**Reference Hints:** Exercise 1: (b), (c) valid; (a), (d) invalid without catching `IOException`. Exercise 2: use `try/catch(IOException e)` then `throw new UncheckedIOException(e)`, do not swallow errors. Exercise 3: SAM declares `throws E`; caller catches or declares `IOException`. Exercise 4: `throws` permits errors rather than requiring them. Exercise 5: `map` usually defers until consumption; handle at the execution boundary. Exercise 6: `Result` surfaces the error branch in the type; both still perform I/O. Exercise 7: `Supplier.get` declares no checked exceptions; `join` may throw `CompletionException`. Exercise 8: lazy stream and resource closing; read-time failures can become `UncheckedIOException`. Exercise 9: `throws Exception` is simple yet loses precision. Exercise 10: `Function` does not verify purity; side effects can make value-equivalent rewrites differ in observable behavior.

---

**Key takeaway:** In Java, **lambdas are checked for checked exceptions against the target functional interface's single abstract method**, not solely by looking at the lambda body. `Function`, `Supplier`, and `Consumer` normally forbid checked exceptions from escaping directly, whereas `Callable` or a `ThrowingFunction` interface can permit them. When integrating with standard APIs, decide explicitly how to catch, wrap, or translate errors into `Result`, preserving root causes and handling them at the right boundary. **Encoding exceptions in types does not automatically guarantee purity**: I/O, state, evaluation timing, and resource lifetimes remain separate design decisions.
