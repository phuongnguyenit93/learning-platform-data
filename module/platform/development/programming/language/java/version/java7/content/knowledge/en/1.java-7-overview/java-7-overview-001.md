# Foundations from Java 7 Still Used in Modern Java

> **Direction:** View Java 7 as a milestone that shaped many ways of writing modern Java: safe resource management, `Path`-based file operations, clear exception handling, generic type inference, and several utility/concurrency APIs. This lesson focuses **only on the foundations that remain valuable in today's Java code**, with examples running on **JDK 17+**. Syntax or APIs added after Java 7 will be clearly noted to avoid misattributing their origin.

## 1. What Did Java 7 Leave Behind for Modern Java?

| Foundation from Java 7 | Why does it still matter? | Usage in modern projects |
| --- | --- | --- |
| `try-with-resources` and `AutoCloseable` | Closes resources automatically, even when errors occur | Files, streams, JDBC connections, self-managed resources |
| NIO.2: `Path`, `Files`, `FileSystem` | Expressive path/file manipulation API supporting multiple filesystems | Reading/writing/copying/moving files, traversing directories, handling temporary files |
| Multi-catch, precise rethrow | Avoids duplicating handling logic and preserves exact exception types | Handling errors that share the same recovery strategy |
| Diamond operator `<>` | Reduces repetitive generic type declarations | Collections, repositories, DTO mappings |
| `switch` with `String` | Branching directly on strings | Choosing file formats, states, commands; using modern `switch` syntax when appropriate |
| Binary literals and `_` in numbers | Expresses bitmasks and constants in a readable way | Bit permissions, binary protocols, large numbers |
| `Objects`, `StandardCharsets` | Intentional null checks, explicit character encoding | API boundaries, text data, UTF-8 |
| `ForkJoinPool`, `RecursiveTask`, `ThreadLocalRandom` | Tools for splitting CPU work and generating per-thread random numbers | Suitable parallel computation, algorithms, and testing |
| `MethodHandle` and `invokedynamic` | Foundation for dynamic call linkage on the JVM | Understanding JVM/framework internals; most applications do not need to call them directly |

**Key takeaway:** "Available since Java 7" does not mean "having to write code in 2011 style." We retain the models, syntax, and APIs that remain useful while leveraging improvements from newer JDKs.

## 2. Resource Management with try-with-resources

### 2.1. Mechanism to Understand

`try-with-resources` automatically calls `close()` on resources implementing `AutoCloseable` upon exiting the `try` block, whether it completes normally, returns via `return`, or throws an exception. If multiple resources are declared, they are initialized from left to right and closed in **reverse order**. There is no need to write a `finally` block just to close each stream.

`AutoCloseable.close()` may throw `Exception`; `java.io.Closeable` is a specialized case using `IOException`. Not every resource can be reused after closing. Only place objects whose lifecycle needs to be terminated in the resource declaration.

Since **Java 9**, an already-declared external resource variable that is `final` or *effectively final* can also be placed directly inside `try (...)`. When writing modern code, this is valid, though it is not part of the original Java 7 syntax.

### 2.2. Primary Error and Suppressed Exceptions

If the processing body throws an exception and `close()` also fails, the exception **in the processing body remains the primary error**; the error during closing is recorded via `getSuppressed()`. This prevents losing the root cause.

Save as `ResourceDemo.java`:

```java
import java.io.IOException;

public class ResourceDemo {
    static final class FaultyResource implements AutoCloseable {
        @Override
        public void close() throws IOException {
            throw new IOException("close failed");
        }
    }

    public static void main(String[] args) {
        try (FaultyResource resource = new FaultyResource()) {
            throw new IllegalStateException("operation failed");
        } catch (Exception error) {
            System.out.println("Primary error: " + error.getMessage());
            for (Throwable suppressed : error.getSuppressed()) {
                System.out.println("Error on close: " + suppressed.getMessage());
            }
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 ResourceDemo.java
java ResourceDemo
```

Output:

```text
Primary error: operation failed
Error on close: close failed
```

**In practice:** use `try-with-resources` with `InputStream`, `Reader`, `Writer`, `java.sql.Connection`, `PreparedStatement`, `ResultSet`, or any resource you actually own. For a `Stream` returned from `Files.list` / `Files.walk`, you must close the stream after traversal because it holds underlying directory resources.

**Common mistakes:** ignoring close errors or only inspecting `getCause()` while forgetting `getSuppressed()` when investigating I/O failures; creating a stream inside a method and returning it without clearly defining which side is responsible for closing it.

## 3. NIO.2: Path and Files Remain the Foundation of File Handling

### 3.1. Distinguishing Paths from I/O Operations

- `Path` represents a location in a filesystem, supporting `resolve`, `getFileName`, `normalize`, `startsWith`, and more; creating a `Path` does not mean the file already exists.
- `Files` performs I/O such as `copy`, `move`, `deleteIfExists`, `createDirectories`, `newBufferedReader`, and `readAttributes`. These operations can throw `IOException` and must be properly handled.
- `FileSystem` / `FileSystems` allow working with filesystems beyond the default disk (such as a ZIP filesystem when an appropriate provider is present).
- `WatchService` observes directory events when needed; events may be coalesced or lost during queue overflow, and behavior differs across operating systems. Do not treat it as a guarantee of receiving every single change.

Java 7 introduced `Path` / `Files` and `Paths.get(...)`. **Java 11** added `Path.of(...)`, `Files.readString(...)`, and `Files.writeString(...)`; using these conveniences on JDK 17+ is appropriate, but do not mistakenly attribute them as Java 7 features.

### 3.2. Example of Temporary Files, Copying, and Closing Directory Streams

Save as `FilesDemo.java`:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

public class FilesDemo {
    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("java7-foundations-");
        Path source = directory.resolve("data.txt");
        Path copy = directory.resolve("copy.txt");

        try {
            Files.writeString(source, "Hello Java\n", StandardCharsets.UTF_8);
            Files.copy(source, copy);

            System.out.println(Files.readString(copy, StandardCharsets.UTF_8).trim());

            try (Stream<Path> entries = Files.list(directory)) {
                System.out.println(
                    entries.map(path -> path.getFileName().toString())
                           .sorted()
                           .toList()
                );
            }
        } finally {
            Files.deleteIfExists(copy);
            Files.deleteIfExists(source);
            Files.deleteIfExists(directory);
        }
    }
}
```

Run:

```bash
javac -encoding UTF-8 FilesDemo.java
java FilesDemo
```

Output:

```text
Hello Java
[copy.txt, data.txt]
```

In this example, **`Path` and `Files` are foundations from Java 7**; `Files.list` belongs to Java 8, `readString`/`writeString` belong to Java 11, and `Stream.toList` belongs to Java 16. The `finally` block is still needed to **delete** the temporary files after operations complete; `try-with-resources` is used to **close** the directory traversal stream.

### 3.3. Safety and Correctness Rules

1. **Do not guess separators:** use `resolve` and `Path` instead of concatenating strings with `"/"` or `"\\"` for path segments.
2. **Do not treat `exists` + a subsequent operation as an atomic transaction:** the file may change between checking and using (TOCTOU). Perform the actual operation and handle `IOException`.
3. **Do not assume every move is atomic:** `Files.move(..., StandardCopyOption.ATOMIC_MOVE)` may not be supported across filesystems; handle `AtomicMoveNotSupportedException` when needed.
4. **Do not assume `normalize()` prevents path traversal:** it is syntactic normalization; symbolic links and race conditions can still escape the intended directory. For untrusted input, control the actual access scope, symlinks, and file permissions; consider `toRealPath`/`SecureDirectoryStream` depending on context.
5. **Reading large files should use appropriate streams/buffers:** `readString` and `readAllBytes` load data into memory. When size is unbounded, prefer `newBufferedReader`, `newInputStream`, or an appropriate channel and close its lifecycle properly.
6. **File I/O is not uniform across machines:** access permissions, case sensitivity, symlinks, filename encoding, and metadata support depend on the filesystem/provider. Do not impose Windows-only or Linux-only assumptions everywhere.

## 4. Exception Handling with Multi-Catch and Precise Rethrow

Java 7 added the `catch (A | B e)` syntax to group exceptions **that have no parent–child relationship** when they require the same handling policy. The variable `e` in a multi-catch cannot be reassigned. If errors require different retry logic, logging, or translation into domain errors, split them into separate `catch` blocks for clarity.

Java 17+ example of a method handling both file reading errors and invalid numeric data:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class ParseConfig {
    static int loadPort(Path file) {
        try {
            return Integer.parseInt(
                Files.readString(file, StandardCharsets.UTF_8).trim()
            );
        } catch (IOException | NumberFormatException error) {
            System.err.println("Failed to read port: " + error.getClass().getSimpleName());
            return -1;
        }
    }
}
```

This is an **illustrative method with no `main`**. `Files.readString` was added in Java 11, whereas multi-catch is a Java 7 feature. In real applications, returning `-1` is only valid if explicitly defined as a sentinel; many systems should throw a dedicated exception or return a result representing failure so the root cause is not hidden.

**Precise rethrow:** when catching a general exception and rethrowing that same caught variable without reassigning it, the compiler can infer the specific set of checked exceptions from the `try` block instead of forcing the caller to declare a broad `throws Exception`. This is a compile-time type-checking mechanism and does not alter the exception object at runtime.

**Avoid:** broad `catch (Exception e)` blocks that swallow errors; multi-catch grouping errors that require different handling; declaring `IOException | FileNotFoundException` (invalid because `FileNotFoundException` extends `IOException`).

## 5. Diamond Operator, Generics, and Readable Numeric Syntax

### 5.1. Diamond Operator

`<>` lets the compiler infer generic type arguments in an instantiation expression from context, making code less repetitive while retaining compile-time type checking.

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class CollectionsDemo {
    public static void main(String[] args) {
        Map<String, List<Integer>> scores = new HashMap<>();
        scores.computeIfAbsent("java", key -> new ArrayList<>()).add(7);

        System.out.println(scores.get("java"));
    }
}
```

```bash
javac -encoding UTF-8 CollectionsDemo.java
java CollectionsDemo
```

```text
[7]
```

**Origin:** diamond `new HashMap<>()` / `new ArrayList<>()` is from Java 7; `computeIfAbsent` and the lambda `key -> ...` are from Java 8. Generics **do not automatically make collections type-safe at runtime**; type erasure still exists, and using raw types or bad casts can still cause errors.

### 5.2. Binary Literals and Underscores

`0b`/`0B` represents binary integer literals; `_` can separate digits for readability. Both are Java 7 syntax and remain well suited for bitmasks, protocols, and constants:

```java
int permissionMask = 0b1100_0000;  // 192
long maxRecords = 1_000_000L;
boolean highestBitSet = (permissionMask & 0b1000_0000) != 0;
```

Underscores `_` are **invalid** at the beginning/end of a literal, adjacent to a decimal point, or immediately after a `0b`/`0x` prefix. Do not use bitmasks when a data model is clearer with an enum or domain type.

## 6. `switch` with `String` and Modern `switch` Style

Java 7 allowed `switch` on `String` (comparing by string content). This feature remains valid, while **switch expressions** and `case ... ->` labels are improvements from later releases; switch expressions were standardized in **Java 14**.

Example running on Java 17+:

```java
public class StringSwitchDemo {
    static String category(String extension) {
        return switch (extension) {
            case "json", "yaml" -> "Configuration";
            case "csv" -> "Tabular data";
            case "txt" -> "Text";
            default -> "Other";
        };
    }

    public static void main(String[] args) {
        System.out.println(category("json"));
        System.out.println(category("txt"));
        System.out.println(category("exe"));
    }
}
```

```bash
javac -encoding UTF-8 StringSwitchDemo.java
java StringSwitchDemo
```

```text
Configuration
Text
Other
```

**Note:** `String` branches are case-sensitive; `null` values must be handled intentionally according to the Java version and switch syntax in use. Do not assume every `switch` accepts `null`. The arrow syntax `->` prevents accidental fall-through bugs of classic switch statements.

## 7. `Objects` and `StandardCharsets`: Small Foundations, Big Impact

### 7.1. Explicit Null Checks

`java.util.Objects` has existed since Java 7, providing utilities such as `requireNonNull`, `equals`, `hash`, and `toString`. Example:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

public class EncodingUtil {
    public static byte[] utf8(String text) {
        return Objects.requireNonNull(text, "text")
                      .getBytes(StandardCharsets.UTF_8);
    }
}
```

This is a **library class** with no `main`. `requireNonNull` helps fail fast at API boundaries when null is invalid; it does not replace validation for format, length, permissions, or business rules. `Objects.equals(a, b)` is useful when either reference may be null.

### 7.2. Consistent Character Encoding

`StandardCharsets.UTF_8`, `US_ASCII`, `ISO_8859_1`, `UTF_16`, etc. are standard `Charset` constants introduced in Java 7. Specify the charset explicitly in files, protocols, serialization, and integrations so results are predictable across runtime environments. UTF-8 is a common choice for modern text, but **do not change the encoding of data/protocols that already have a different contract**.

Java 18 standardized UTF-8 as the default across many JDK APIs, yet code handling data with an encoding contract should still state the charset explicitly whenever possible. When working with binary data, use byte streams instead of forcing conversion to strings.

## 8. Concurrency: Fork/Join and `ThreadLocalRandom` Remain Useful

### 8.1. `ForkJoinPool` for Divisible CPU Workloads

`ForkJoinPool`, `RecursiveTask` / `RecursiveAction` appeared in Java 7. The *fork/join* model splits a problem into smaller parts, lets workers process them in parallel, and then combines the results. Work-stealing allows idle workers to pick up work from other workers.

Save as `ForkJoinDemo.java`:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class ForkJoinDemo {
    static final class SumTask extends RecursiveTask<Long> {
        private final long fromInclusive;
        private final long toExclusive;

        SumTask(long fromInclusive, long toExclusive) {
            this.fromInclusive = fromInclusive;
            this.toExclusive = toExclusive;
        }

        @Override
        protected Long compute() {
            if (toExclusive - fromInclusive <= 1_000) {
                long total = 0;
                for (long n = fromInclusive; n < toExclusive; n++) {
                    total += n;
                }
                return total;
            }

            long middle = fromInclusive + (toExclusive - fromInclusive) / 2;
            SumTask left = new SumTask(fromInclusive, middle);
            left.fork();
            long rightResult = new SumTask(middle, toExclusive).compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool();
        try {
            System.out.println(pool.invoke(new SumTask(1, 101)));
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ForkJoinDemo.java
java ForkJoinDemo
```

```text
5050
```

`RecursiveTask<Long>` returns a value; `RecursiveAction` is used when no result is needed. This example is very small and therefore **has no performance advantage** over a sequential loop: only parallelize work when problem size, overhead, and result combination justify it. Monitor contention and choose a sensible split threshold.

**Limitations:** Fork/Join is best suited for divisible CPU computation; do not make it the default for every network/database waiting request. Modern options like `ExecutorService`, `CompletableFuture` (Java 8), or virtual threads (Java 21) serve different workloads; choose based on task characteristics rather than "newest."

### 8.2. `ThreadLocalRandom`

`ThreadLocalRandom` (Java 7) generates random numbers conveniently in multithreaded environments, reducing contention on a shared random generator:

```java
import java.util.concurrent.ThreadLocalRandom;

int dice = ThreadLocalRandom.current().nextInt(1, 7); // 1..6
```

This is an **illustrative snippet placed inside a method**; the output differs on each run. Do not use `ThreadLocalRandom` to generate tokens, passwords, OTP codes, or secret keys: security-sensitive purposes must use an appropriate cryptographic random source, such as `SecureRandom`.

### 8.3. `MethodHandle` and `invokedynamic`: Know Them to Read JVM Documentation

Java 7 introduced `java.lang.invoke.MethodHandle` and the `invokedynamic` bytecode, paving the way for flexible dynamic call linkage on the JVM. Starting in Java 8, many lambda expressions are implemented via the `invokedynamic` infrastructure. This is **background knowledge for understanding the JVM, libraries, and frameworks**, not a requirement to manually write `MethodHandle` instead of normal method calls.

## 9. Distinguishing Java 7 Parts from Later Utility Additions

| Component / Idiom | Since version | Meaning when reading source code today |
| --- | --- | --- |
| `try (Resource r = ...)`, `AutoCloseable` | 7 | Core resource management mechanism |
| `Path` / `Files` / `StandardCharsets` / `Objects` | 7 | Foundational APIs still in use |
| `new HashMap<>()`, `catch (A \| B e)`, `switch` on String | 7 | Syntax remains valid |
| `ForkJoinPool`, `ThreadLocalRandom` | 7 | Situation-appropriate concurrency tools |
| Lambdas, Streams, `Map.computeIfAbsent`, `Files.list` | 8 | Can be combined on top of the Java 7 foundation |
| Using effectively final variables directly in `try (resource)` | 9 | Extended TWR syntax |
| `Path.of`, `Files.readString` / `writeString` | 11 | Convenience APIs built on NIO.2 |
| Switch expression `return switch (...)` | 14 | Clearer style for switches returning a value |
| `Stream.toList` | 16 | Collects a stream into an unmodifiable list |
| Virtual threads | 21 | Another solution for many I/O-waiting tasks |

The version column only states **when the feature/API was introduced**; choosing an API requires considering the project's JDK version, data contracts, performance, and maintainability. Do not copy a JDK 17 example verbatim and expect it to run on `--release 7`.

## 10. Practical Scenarios and Solution Selection Principles

**Scenario A — importing configuration files:** Represent the location with `Path`, read with `Files` and an explicit UTF-8 charset, use `try-with-resources` if opening a reader/stream, and handle `IOException` separately from syntax errors. For large files, process sequentially instead of loading everything into RAM.

**Scenario B — exporting temporary reports:** Create a temporary file with `Files.createTempFile`, use the stream/writer inside `try-with-resources`, and clean up the temporary file responsibly in `finally`. If replacing a target file, consider writing to a temporary file and moving it, while accounting for the possibility that the move is not atomic.

**Scenario C — grouping data:** Keep concrete types like `Map<String, List<Item>>` and instantiate with diamond syntax. Use `computeIfAbsent` when supported by the JDK; avoid raw types and unchecked casts whenever full generics can be preserved.

**Scenario D — heavy computation:** Profile first; only apply `ForkJoinPool` when the algorithm actually decomposes effectively. Do not pick a thread pool for file/network I/O simply because "parallel processing" sounds fast.

## 11. Misconceptions to Avoid

- **"Java 7 = obsolete APIs":** false. Many APIs from Java 7 remain the backbone of modern Java applications; what matters is choosing models that still fit.
- **"`try-with-resources` catches all errors":** false. It manages resource closing; read/write errors still need to be handled or propagated, and closing errors may appear in `getSuppressed()`.
- **"`Path` always points to an existing file":** false. A `Path` can simply represent a path that does not exist yet.
- **"`Files.exists` before writing is safe":** false due to race conditions.
- **"Diamond turns generics into runtime type checks":** false; Java generics still undergo type erasure.
- **"All `String` switches are null-safe":** false; exact semantics must be determined by the language rules and JDK in use.
- **"Every API in the examples has been around since Java 7":** false. Modern examples frequently combine Java 7 foundations with APIs from Java 8, 11, 14, 16, and beyond.
- **"`ForkJoinPool` fits every asynchronous task":** false; it is primarily useful for splitting computational workloads.

## 12. Self-Check and Practice

1. An error occurs inside the `try` body, and another error occurs in `close()`: which error is primary, and which method retrieves the other? **Answer:** the error in the `try` body is primary; the close error is in `getSuppressed()`.
2. Does `Path.of("logs", "app.log")` create a file? **Answer:** no; it only creates a path object. `Path.of` is an API from Java 11.
3. Did `new HashMap<>()` and `map.computeIfAbsent(...)` appear in the same version? **Answer:** no; diamond is from Java 7, and `computeIfAbsent` is from Java 8.
4. When should you use `ThreadLocalRandom`, and when should you use `SecureRandom`? **Answer:** `ThreadLocalRandom` for general random values in multithreaded code; `SecureRandom` for cryptographic randomness requirements.
5. Why should `Files.list(directory)` be placed inside `try-with-resources`? **Answer:** the resulting stream holds underlying directory resources that must be closed.
6. **Practice exercise:** Write a program that accepts a filename from command-line arguments, uses `Path` and UTF-8 to count the number of lines, prints a clear message when the file is missing or unreadable, and uses stream/file reader APIs with proper resource lifecycles.
7. **Practice exercise:** Write a program that classifies `"json"` / `"yaml"` / `"txt"` extensions using a switch expression; test uppercase inputs and `null`, then design deliberate normalization/validation rules.

**Remember:** The lasting value of Java 7 lies in the principles of **closing resources with proper lifecycles, operating on filesystems via `Path`/`Files`, handling exceptions meaningfully, keeping generics clear, and choosing the right concurrency tool for the problem**. When using a modern JDK, continue carrying forward those principles with newer syntax/APIs whose versions are clearly understood.
