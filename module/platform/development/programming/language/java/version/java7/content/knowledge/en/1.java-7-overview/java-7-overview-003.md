# Essential Knowledge on Generics, Exceptions, I/O, and Multithreading

**Context:** Java 7 and foundations that are still used in modern Java. The examples below run on **JDK 17+**; features associated with Java 7 are explicitly noted. The focus is on understanding data types accurately, controlling errors, managing resources, and coordinating tasks safely, rather than learning obsolete idioms.

## 1. How Do These Four Knowledge Areas Relate?

In a real application, a function might receive a **list of file paths** using generics, read data from files using I/O, handle exceptions when a file does not exist or lacks permissions, and then use an executor to process multiple files concurrently. Each knowledge area solves a distinct problem:

| Area | Core question | Expected outcome |
| --- | --- | --- |
| **Generics** | When does the program know and check data types? | Reduces casting and runtime type errors. |
| **Exceptions** | When an operation fails, who is responsible for handling it? | Errors are described, propagated, or recovered at the right place. |
| **I/O** | Where does the program read/write bytes and characters, and with what encoding? | Accurate data, closed resources, and managed I/O errors. |
| **Multithreading** | Can concurrent tasks observe and modify shared data safely? | Correct results regardless of execution order, with clear cancellation and resource release policies. |

**Java 7 milestones to recognize:** the diamond operator `<>` infers type arguments during instantiation; **multi-catch** catches multiple unrelated exception types in a single `catch`; **try-with-resources** closes resources automatically; **NIO.2** provides `Path`, `Files`, and filesystem APIs. `ExecutorService`, `Future`, and synchronization classes in `java.util.concurrent` predated Java 7 but remain core knowledge. Lambdas in the multithreading example are Java 8 syntax, widely used with current JDKs.

## 2. Generics: Compile-Time Type Safety

### 2.1. Declaration and Why They Are Used

Generics allow classes, interfaces, and methods to express **types as parameters**. For instance, `List<String>` only accepts `String` elements under normal compile-time checks; the compiler catches an error if you try to add an `Integer`. When retrieving elements, no manual cast is needed. The syntax `new ArrayList<>()` uses the diamond operator, letting the compiler infer the type from the left-hand side.

- **Parameterized types:** `List<String>`, `Map<String, Integer>`, `Optional<User>`.
- **Generic classes:** `class Box<T> { private T value; }`, where `T` is a type parameter.
- **Generic methods:** `static <T> T first(List<T> items)`; `<T>` appears before the return type and is scoped to that method.
- **Type bounds:** `<T extends Number>` accepts only `Number` or its subclasses, allowing calls to `Number` methods.
- **Raw types:** omitting the type argument of a generic class forfeits most type checking, so always declare full type arguments.

### 2.2. Invariance and Wildcards

`List<Integer>` is **not** a `List<Number>` even though `Integer extends Number`. If direct assignment were allowed, a program could add a `Double` to a list meant to hold only `Integer` values. This property is called **invariance**.

Wildcards describe data access roles:

- `? extends Number`: **read** values as `Number`; you cannot arbitrarily add an `Integer` or `Double` because the concrete element type could differ. This is the *producer* role.
- `? super Integer`: you can **add** `Integer`; when reading elements out, they are only guaranteed to be `Object`. This is the *consumer* role.
- `<?>`: accepts a list with an unknown element type, useful when you only need to count, check emptiness, or iterate as `Object`.

The rule of thumb is **PECS**: *Producer Extends, Consumer Super*. Use `List<T>` when you need both to read and write a specific exact type.

### 2.3. Runnable Example

Save as `GenericsDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;

public class GenericsDemo {
    static double sum(List<? extends Number> values) {
        double total = 0;
        for (Number value : values) {
            total += value.doubleValue();
        }
        return total;
    }

    static void addSamples(List<? super Integer> target) {
        target.add(10);
        target.add(20);
    }

    public static void main(String[] args) {
        List<Integer> integers = new ArrayList<>();
        addSamples(integers);

        System.out.println(integers);
        System.out.println(sum(integers));

        List<Number> numbers = new ArrayList<>();
        addSamples(numbers);
        System.out.println(numbers);
    }
}
```

Run:

```bash
javac GenericsDemo.java
java GenericsDemo
```

Exact output:

```text
[10, 20]
30.0
[10, 20]
```

`sum` accepts both `List<Integer>` and `List<Double>` because the list acts as a source producing `Number` values. `addSamples` accepts `List<Integer>` or `List<Number>` because the list acts as a target receiving `Integer` values.

### 2.4. Important Limitations of Generics

Java uses **type erasure**: most type parameters are not represented as concrete types at runtime. Therefore, you cannot check `instanceof List<String>`, directly call `new T()`, or create an array `new List<String>[10]`. You can use `instanceof List<?>` to test an unknown generic shape; when dynamic object creation is needed, pass a constructor/factory or `Class<T>` explicitly.

Type erasure does not make generics useless: the primary benefit is **compile-time** verification. When reading JSON, data via reflection, or untyped APIs, you must still validate types and structure at external boundaries. Avoid unchecked casts and avoid returning `Object` when the API contract can be expressed with generics.

## 3. Exceptions: Describing and Handling Failures Intentionally

### 3.1. Checked, Unchecked, and Error

- **Checked exceptions:** exceptions extending `Exception` but not `RuntimeException`, such as `IOException`. A method must catch them or declare `throws`; this signals to callers that a failure condition must be considered.
- **Unchecked exceptions:** `RuntimeException` and its subclasses, such as `IllegalArgumentException`, `NumberFormatException`, and `IllegalStateException`. They typically indicate contract-violating input or invalid state; the compiler does not require declaring them.
- **`Error`:** severe JVM or environment failures; ordinary application code should not `catch (Error)` and carry on as if nothing happened.

**Do not classify solely by "recoverable or not":** checked versus unchecked is part of API design, whereas recoverability depends on context. For example, an `IOException` might be surfaced to the UI, retried under suitable conditions, or abort an operation; not every I/O error should be retried.

### 3.2. `try`, `catch`, `finally`, `throws`, and try-with-resources

- `throw new IllegalArgumentException("...")` actively throws an exception; `throws IOException` declares a checked exception that may propagate to the caller.
- `catch` should handle an error **that the current layer clearly understands**: report useful information, apply a safe fallback, or propagate with added context. Do not catch broad `Exception` just to log it and return a fake successful result.
- `finally` handles cleanup actions required when leaving a `try` block. For resources implementing `AutoCloseable`, prefer **try-with-resources** because it invokes `close()` automatically even when exceptions occur.
- When both the `try` body and closing the resource throw exceptions, the close exception is typically preserved in `getSuppressed()` of the primary exception. This prevents losing the original cause.
- **Multi-catch:** `catch (IOException | SecurityException ex)` is appropriate when handling is identical. Do not combine two exceptions that have a parent–child relationship in the same multi-catch.

Example of a method reading the first line and delegating checked exception handling to the caller:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FirstLineReader {
    static String firstLine(Path path) throws IOException {
        try (BufferedReader reader =
                     Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
            return reader.readLine();
        }
    }
}
```

This is an **API illustration class**, without a `main` method to run standalone. If the file is empty, `readLine()` returns `null`; the caller must define the corresponding behavior. If opening/reading fails, `IOException` propagates while the reader is closed automatically.

### 3.3. Complete Example of Input Contract Validation

Save `ExceptionDemo.java`:

```java
public class ExceptionDemo {
    static int parsePositive(String text) {
        int value = Integer.parseInt(text);
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        return value;
    }

    public static void main(String[] args) {
        try {
            System.out.println(parsePositive("-5"));
        } catch (IllegalArgumentException ex) {
            System.out.println(ex.getMessage());
        }
    }
}
```

```bash
javac ExceptionDemo.java
java ExceptionDemo
```

```text
value must be positive
```

`NumberFormatException` is also an `IllegalArgumentException`, so the `catch` here covers non-numeric strings as well. In real programs, distinguish "not a number" and "not positive" messages if the UI needs specific feedback. When wrapping an exception to add context, pass the cause into the constructor—such as `new IllegalStateException("Cannot load config", cause)`—to preserve the original stack trace.

**Special note for multithreading:** when catching `InterruptedException` without rethrowing it, you usually must call `Thread.currentThread().interrupt()` and then exit or return control to the caller; swallowing the interrupt signal can break task cancellation.

## 4. I/O: Reading/Writing Data and Closing Resources

### 4.1. Bytes, Characters, and Encoding

- **Byte streams** such as `InputStream`/`OutputStream` suit binary data (images, ZIPs, byte protocols). Do not interpret bytes as characters without knowing the encoding.
- **Character streams** such as `Reader`/`Writer` are for text. A single character may span multiple bytes; choose an explicit encoding, preferring `StandardCharsets.UTF_8` for data exchange.
- **Buffered I/O** batches small operations to reduce OS calls. `BufferedReader` also offers `readLine()`; line-by-line reading fits large text files.
- **`Path`** represents a path; **`Files`** provides operations to create, read, write, copy, move, delete, and inspect metadata. These NIO.2 APIs from Java 7 remain useful today.

Do not confuse `String.length()` with UTF-8 byte count. When communicating with external systems, encoding is part of the contract. With untrusted input, check permitted paths, data sizes, and the possibility of missing permissions or files disappearing between checking and use.

### 4.2. Choosing a Reading Approach Based on Data Size

| Case | Suitable API | Notes |
| --- | --- | --- |
| Small text file that fits in RAM | `Files.readString(path, UTF_8)` (Java 11+) | Simple, but loads the entire content into memory. |
| Large text file or line-by-line processing | `Files.newBufferedReader(path, UTF_8)` | Reads incrementally; close the reader with try-with-resources. |
| Combining Stream operations on each line | `Files.lines(path, UTF_8)` (Java 8+) | This Stream holds an I/O resource; place it inside try-with-resources. |
| Binary file | `Files.newInputStream(path)`, `Files.newOutputStream(path)` | Processes bytes; use an appropriate buffer and close the stream. |
| Copy/move | `Files.copy`, `Files.move` with appropriate `StandardCopyOption` | Specify overwrite policy and handling when the target exists. |

`Files.exists(path)` only reports the state at the moment of inspection; another process can modify or delete the file immediately afterward. Handle exceptions from the **actual operation** rather than treating pre-checks as an absolute guarantee.

### 4.3. I/O Example with Creation, Reading, and Temp File Cleanup

Save `IoDemo.java`:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

public class IoDemo {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("io-demo-");
        Path file = directory.resolve("data.txt");

        try {
            Files.write(
                file,
                Arrays.asList("alpha", "beta"),
                StandardCharsets.UTF_8
            );

            try (BufferedReader reader =
                         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    System.out.println(line);
                }
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

```bash
javac IoDemo.java
java IoDemo
```

```text
alpha
beta
```

The code uses `Path`/`Files`, specifies UTF-8, closes the reader automatically, and deletes temporary data in `finally`. If cleanup also fails, the cleanup exception may mask an earlier exception in this minimal example; real systems need clear cleanup policies and error logging. For large data, avoid unbounded `readAllBytes`/`readString`; process via streams and bound input sizes.

## 5. Multithreading: Coordinating Work and Protecting Shared State

### 5.1. Threads, Executors, and `Future`

**Concurrency** is structuring multiple tasks whose lifetimes overlap; **parallelism** is executing truly simultaneously across multiple cores. Completion order is not guaranteed to match submission order. **CPU-bound** tasks are limited by CPU cores; **I/O-bound** tasks frequently wait on network/disk and have different scheduling characteristics.

There is no need to manually create a `Thread` per job. `ExecutorService` accepts `Runnable`/`Callable<T>` tasks and manages workers. `submit(Callable<T>)` returns a `Future<T>`; `get()` waits for the result and can throw `InterruptedException` or `ExecutionException` (the task's underlying cause is in `getCause()`). When deadlines apply, use `get(timeout, unit)` and an appropriate `cancel(true)` policy.

**An executor must have a clear lifecycle:** stop accepting new tasks with `shutdown()`, wait up to a bound if needed with `awaitTermination`, and consider `shutdownNow()` on timeout. `shutdownNow()` only requests interruption of running tasks; it cannot force a task to abort if the task does not cooperate with interruption.

### 5.2. Race Conditions, Visibility, and Synchronization Tools

Suppose two threads simultaneously run `counter++`. Incrementing involves multiple read–modify–write steps, so updates can be lost (**race condition**). A "correct" result across a few runs does not prove the program is safe.

- `synchronized` protects a **critical section** and establishes a *happens-before* relationship when unlocking/locking the same monitor. Use it when a group of operations must remain consistent together.
- `volatile` makes changes to a single variable visible across threads under Java Memory Model semantics; it does **not** make `counter++` an atomic increment.
- `AtomicInteger` and `AtomicLong` support individual atomic operations such as `incrementAndGet()`; for invariants spanning multiple variables, locks or immutable designs may still be needed.
- `ConcurrentHashMap` and structures in `java.util.concurrent` support concurrent access according to each structure's contract. A "check-then-update" sequence still needs atomic APIs like `compute` or proper synchronization.
- **Immutability** and minimizing shared mutable state are highly effective ways to reduce multithreading bugs. Do not rely on `Thread.sleep` to "wait" for events or order updates.

Failure modes to recognize: **race condition** (results depend on scheduling), **deadlock** (threads waiting on one another), **starvation** (a task never gets a chance to run), thread/executor leaks, and unbounded blocking without timeouts. When acquiring multiple locks, enforce a consistent lock-acquisition order to reduce deadlock risk.

### 5.3. Runnable Example: A Safe Counter Across 100 Tasks

Save `ConcurrentDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicInteger;

public class ConcurrentDemo {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        ExecutorService pool = Executors.newFixedThreadPool(4);
        AtomicInteger counter = new AtomicInteger();

        try {
            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < 100; i++) {
                jobs.add(pool.submit(() -> {
                    counter.incrementAndGet();
                }));
            }

            for (Future<?> job : jobs) {
                job.get();
            }
            System.out.println(counter.get());
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac ConcurrentDemo.java
java ConcurrentDemo
```

```text
100
```

The output is **100** even when task execution order varies: `AtomicInteger` prevents lost updates and the `Future.get()` loop waits for every task to finish before printing. `shutdown()` ensures the executor accepts no new tasks. The example lets `main` propagate exceptions to keep the demonstration focused; application code must handle interruption, task failure causes, timeouts, and shutdown according to service requirements.

**Modern Java update:** Java 21+ provides **virtual threads**, useful for large numbers of blocking I/O tasks when libraries are compatible. They do not automatically speed up CPU-bound computation, do not eliminate race conditions, and do not replace resource management. When studying Java 7 specifically, understanding `ExecutorService`, `Future`, and basic synchronization first is sufficient to progress.

## 6. Combining All Four Topics in One Problem

Consider a requirement: receive a `List<Path>`, count the number of lines in each file, and return the results to the caller.

1. **Generics:** the input type `List<Path>` ensures the list represents paths; you can return `Map<Path, Long>` when mapping paths to line counts.
2. **I/O:** open each file as `Files.lines(path, UTF_8)` inside try-with-resources, then call `count()`; always close the resource-holding Stream.
3. **Exceptions:** each file's `IOException` needs an explicit policy: fail the whole batch, report errors per file, or perform bounded retries. Do not silently return a line count of 0, as that turns an error into seemingly valid data.
4. **Multithreading:** if there are many independent files, create `Callable<Long>` tasks and submit them to an executor with an appropriate worker count. Each task owns its own I/O resource and delivers its result via `Future<Long>`; the caller handles `ExecutionException`, interruption, and timeouts before aggregating results.

This separation of responsibilities simplifies testing: verify types and input contracts, verify resources are closed, simulate file read failures, and run repeatedly to surface synchronization issues. Parallel processing should only be applied once the sequential version is correct; optimal worker counts depend on disk type, system load, and data characteristics rather than assuming more threads always means faster execution.

## 7. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `List<Integer>` can be assigned to `List<Number>`. | Generics are invariant; use wildcards when flexible read/write relationships are needed. |
| Generics guarantee `T` is always known at runtime. | Java primarily uses type erasure; dynamic type checks and instantiation have limitations. |
| Catching every `Exception` is safest. | Only catch errors the current layer can handle; propagate unhandleable errors with context. |
| `finally` is always enough to close streams properly. | Try-with-resources expresses resource ownership directly and handles suppressed exceptions better. |
| Text data is always "one character equals one byte." | Encoding determines bytes; specify UTF-8 explicitly at data boundaries. |
| `Files.exists` guarantees the next read will succeed. | The filesystem can change; still catch/propagate `IOException` from the read operation. |
| `volatile int count` makes `count++` safe. | Visibility differs from atomicity; use `AtomicInteger` or locks for increments. |
| Calling `submit` means the task is already finished. | You must retrieve/await the `Future` or use another coordination mechanism. |
| `shutdown()` immediately cancels running tasks. | It stops accepting new tasks; already-submitted tasks may continue until done. |
| Running correctly once proves code is thread-safe. | Concurrency bugs depend on scheduling; proper design and targeted stress testing are required. |

## 8. Competency Verification Exercises

**Exercise 1 — Generics:** write `sum(List<? extends Number>)` accepting both `Integer` and `Double` lists. Explain why you cannot arbitrarily add an `Integer` to this wildcard parameter, then write `addDefaults(List<? super Integer>)` to see the difference between producer and consumer.

**Exercise 2 — Exceptions and I/O:** read a UTF-8 file line by line using `BufferedReader` and try-with-resources. Test three cases: a file with data, an empty file, and a nonexistent path. For each case, specify the return value, the exception types that may occur, and which layer decides how to display messages.

**Exercise 3 — Multithreading:** submit 1,000 counter-increment tasks through an `ExecutorService`. Use `AtomicInteger`, wait for all `Future`s to complete, and verify the result is 1,000. Explain why replacing it with an `int` using `++` can yield incorrect results and why merely adding `volatile` does not fix the bug.

**Exercise 4 — Integration:** accept a list of paths via `List<Path>`, count lines per file, and aggregate them into a `Map<Path, Long>`. Start with sequential processing, then use `Callable<Long>`/`Future<Long>` to run concurrently. Keep the same error-reporting policy across both versions, close all resources, verify results using small files with known line counts, and bound wait times when needed.

After this section, learners should be able to **explain an API's type contract**, distinguish **checked/unchecked exceptions**, pick reading/writing strategies suited to file size, manage resources with try-with-resources, and know when to use **synchronization or immutable data** so results do not depend on scheduling. These foundations remain valuable in modern Java while connecting directly to the useful features finalized in Java 7.