# Java 11 Capabilities Still Used in Modern Java

**Topic:** Java 11 · **Track:** Orientation  
**Focus:** Select knowledge, APIs, and tools that remain valuable in modern Java projects; understand their proper usage and limitations.

Java 11 is an important milestone in the Java ecosystem. Many capabilities present on JDK 11 remain foundational when developing, testing, and operating applications on newer JDKs. This lesson **does not require choosing Java 11 as the deployment version for a new project**: the actual runtime version must follow your project's support policy, security requirements, and library requirements. When referring to “Java 11 capabilities”, it is necessary to distinguish between **features introduced in Java 11** and **features from Java 9/10 that are already present in Java 11 and still in use**.

## 1. What Should You Be Able to Do After This Lesson?

1. Write clear Java code using local variable type inference, lambdas, Streams, `Optional`, and structurally unmodifiable collections.
2. Process UTF-8 text and files using the modern standard JDK APIs.
3. Make HTTP/HTTPS calls with `java.net.http.HttpClient`, understanding requests, responses, timeouts, status codes, and asynchronous execution.
4. Use `javac --release`, run `.java` files directly for small programs, and distinguish the classpath from the module path.
5. Know when to use Java Flight Recorder (JFR), modern TLS, and container-aware JVM features; avoid guesswork when tuning performance.
6. Evaluate whether code written on JDK 11 remains suitable for newer Java versions based on API behavior, testing, and real-world requirements.

## 2. Map of Capabilities That Remain Valuable

| Capability | Available Since | Current Use Case | Key Things to Remember |
|---|---|---|---|
| `var` for local variables; `var` in lambda parameters | Java 10; Java 11 | Shorten verbose types when the inferred type is obvious | Java remains statically typed; `var` is not `dynamic` |
| `String.isBlank`, `strip`, `lines`, `repeat` | Java 11 | Normalize user input, text, logs, imports | Whitespace semantics and `null` input must be considered |
| `Path.of`, `Files.readString`, `Files.writeString` | Java 11 | Read/write configuration files, small text data, scripts | Choose the appropriate charset and data scale |
| `HttpClient` in `java.net.http` | Java 11 (standard API) | REST, service integration, HTTP/2 requests when supported | Timeouts, HTTP status checks, and error handling are mandatory |
| `Predicate.not`, `Optional.isEmpty`, `Collection.toArray(IntFunction)` | Java 11 | Stream pipelines and clearer conditional expressions | Do not overuse `Optional` or Streams |
| `List.of` / `Set.of` / `Map.of`; `copyOf` | Java 9; Java 10 | Configuration data and list snapshots | Structurally unmodifiable; not deeply immutable |
| JPMS / `module-info.java` | Java 9 | Modular packaging when required by architecture | Do not force modularization on every project |
| Source-file launcher `java Demo.java` | Java 11 | Small examples, internal tools, quick experiments | Larger projects still require full builds and testing |
| Java Flight Recorder and JDK tools | Available on JDK 11 and newer versions | Investigate CPU, allocation, GC, latency | Gather evidence before optimizing |

The “Available Since” column is crucial: `List.of` is not a feature **introduced** in Java 11, yet it remains a useful capability that developers use when working with Java 11 and newer JDKs.

## 3. Writing Readable Java with `var` and Lambdas

`var` lets the compiler infer a local variable's type from its initializer expression. The type is decided **at compile time** and cannot change across subsequent assignments. Since Java 11, `var` can also be used for lambda parameters when you want consistent parameter declarations or need to apply annotations to parameters.

**Standalone runnable example — `TypeInferenceDemo.java`:**

```java
import java.util.List;
import java.util.function.BiFunction;

public class TypeInferenceDemo {
    public static void main(String[] args) {
        var labels = List.of("Java", "HTTP"); // infers List<String>
        BiFunction<String, String, String> join =
                (var first, var second) -> first + " / " + second;

        System.out.println(labels.get(0));
        System.out.println(join.apply("read", "write"));
    }
}
```

Run with JDK 11 or later:

```bash
javac --release 11 TypeInferenceDemo.java
java TypeInferenceDemo
```

Output:

```text
Java
read / write
```

**Guidelines for use:**

- Prefer `var` when the right-hand side makes the data type obvious, such as `var client = HttpClient.newHttpClient();`. Use explicit types when they help readers understand the data contract better.
- Do not use `var` for fields, regular method parameters, or return types; `var x = null;` does not provide enough information for type inference.
- In lambdas, if one parameter uses `var`, all lambda parameters must declare `var` consistently; do not mix `var` with implicit inference or explicit types.
- `var` does not automatically make code more concise in meaning. For example, `var result = process(input);` can be hard to understand if the method name and return type are ambiguous.

## 4. String Processing: User Input, Text Lines, and Whitespace

The `String` methods added in Java 11 reduce boilerplate code when cleaning input:

- `isBlank()`: checks whether the string is empty or contains only whitespace according to `Character.isWhitespace`.
- `strip()`, `stripLeading()`, `stripTrailing()`: remove whitespace from both ends, the beginning, or the end using that same definition.
- `lines()`: creates a `Stream<String>` of lines; supports `\n`, `\r`, and `\r\n` without preserving line terminators.
- `repeat(n)`: repeats the string content `n` times; negative `n` is invalid.

**Standalone runnable example — `StringDemo.java`:**

```java
public class StringDemo {
    public static void main(String[] args) {
        System.out.println("[" + "  Java 11 \n".strip() + "]");
        System.out.println("\t \n".isBlank());
        System.out.println("A\n\nB".lines().count());
        System.out.println("Go".repeat(2));
    }
}
```

```bash
javac --release 11 StringDemo.java
java StringDemo
```

```text
[Java 11]
true
3
GoGo
```

`strip()` is generally more appropriate than `trim()` when handling Unicode whitespace: `trim()` uses a legacy rule based on code points up to U+0020, whereas `strip()` relies on `Character.isWhitespace`. However, `strip()` **does not mean removing every Unicode character that looks like whitespace**; define an explicit sanitization policy if data contains special characters. A `null` string cannot call `isBlank()` or `strip()` directly. Nor does `isBlank()` replace business validation, such as email format checks.

`lines()` is well-suited when the content is already in memory. It does not read files on its own and does not emit an extra empty line simply because a string ends with a newline character.

## 5. Reading and Writing Files with `Path` and `Files`

`Path.of(...)` constructs filesystem paths; `Files.readString(...)` and `Files.writeString(...)` simplify working with small text files without manually setting up readers or writers. The single-argument overloads use UTF-8; in code dealing with external data, explicitly passing `StandardCharsets.UTF_8` makes the contract clear.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileTextDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("java11-text-", ".txt");
        try {
            Files.writeString(file, "Một dòng\nHai dòng\n",
                    StandardCharsets.UTF_8);
            String text = Files.readString(file, StandardCharsets.UTF_8);
            System.out.println(text.lines().count());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

```bash
javac --release 11 FileTextDemo.java
java FileTextDemo
```

```text
2
```

The example creates a temporary file, reads it, and cleans it up in `finally`. In real applications, I/O errors must be handled in context, and cleanup errors should not mask the primary failure cause.

**Choosing the right processing path:**

- Small text files: `Files.readString(path, charset)` / `Files.writeString(path, text, charset)`.
- Large files: read line-by-line or stream to avoid loading the entire content into RAM. `Files.lines(...)` returns a stream backed by an I/O resource and requires `try-with-resources`.
- User-supplied paths: restrict paths to allowed directories, enforce permissions, and validate file names; `Path.normalize()` alone does not protect against all path traversal or symlink issues.
- Without options, `Files.writeString` creates a new file or overwrites an existing file's content. To append, intentionally pass `StandardOpenOption.APPEND`.

Example for large files, assuming `path` is already a valid `Path`:

```java
try (var rows = Files.lines(path, StandardCharsets.UTF_8)) {
    long nonBlank = rows.map(String::strip)
            .filter(Predicate.not(String::isBlank))
            .count();
    System.out.println(nonBlank);
}
```

The snippet above is a **method-body excerpt** requiring imports for `Files`, `StandardCharsets`, `Predicate`, and a declared `path`; it is not a standalone program.

## 6. HTTP/HTTPS with `java.net.http.HttpClient`

`HttpClient` was standardized in Java 11 and remains useful for calling HTTP services without third-party HTTP client dependencies for basic requests. It supports synchronous calls via `send(...)` and asynchronous calls via `sendAsync(...)`, returning a `CompletableFuture`. A client should be **reused** to leverage connection management; each request separately describes the URL, method, headers, body, and timeout.

**Standalone runnable example when HTTPS connectivity is available — `HttpExample.java`:**

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class HttpExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        URI.create("https://example.com/"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "text/html")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Response chars: " + response.body().length());
    }
}
```

```bash
javac --release 11 HttpExample.java
java HttpExample
```

Output depends on the network, certificates, server, and execution time; **do not assume a fixed status code or character count**. In real services, interpret status codes (`2xx`, `4xx`, `5xx`) according to business semantics and avoid inadvertently logging sensitive data.

**Synchronous vs. asynchronous:** `send` blocks the calling thread until a response arrives or an error occurs. `sendAsync` immediately returns a `CompletableFuture` to compose subsequent steps. The snippet below is an **excerpt** reusing `client` and `request` from the program above:

```java
var result = client.sendAsync(
        request, HttpResponse.BodyHandlers.discarding());

result.thenApply(HttpResponse::statusCode)
        .thenAccept(code -> System.out.println("Status: " + code))
        .join(); // only to make the demo program wait for completion
```

In server applications, compose futures along the business flow rather than calling `join()` immediately after every request. Choose `BodyHandlers.ofFile(...)` or stream processing for large responses; `ofString` keeps the entire body in memory as a string.

**Usage principles that still hold:**

1. Prefer HTTPS and keep certificate and hostname verification enabled by default; never disable TLS checks to “fix” connection errors.
2. `connectTimeout` governs connection establishment; `HttpRequest.Builder.timeout` bounds request duration. Set values according to SLAs, apply retry/backoff where appropriate, and remember that retrying write operations requires idempotency considerations.
3. Do not confuse “request completed” with “request succeeded”: an HTTP 404/500 response is still an `HttpResponse` carrying a status code.
4. The JDK supports HTTP/2, but the actual protocol depends on negotiation with the server/proxy; do not assume every call uses HTTP/2.
5. Handle `IOException`, `InterruptedException`, and asynchronous future failures. If catching `InterruptedException` in the application layer, typically restore the interrupt flag or propagate it per contract.

## 7. Collections and Clear Data Pipelines

`List.of`, `Set.of`, and `Map.of` arrived in Java 9; `List.copyOf`, `Set.copyOf`, and `Map.copyOf` arrived in Java 10. They are available on JDK 11 and remain solid choices for fixed value sets, configuration, or data snapshots passed across application layers.

```java
import java.util.ArrayList;
import java.util.List;

public class CollectionDemo {
    public static void main(String[] args) {
        var mutable = new ArrayList<>(List.of("Java", "HTTP"));
        List<String> snapshot = List.copyOf(mutable);
        mutable.add("Files");

        System.out.println(snapshot);
        System.out.println(mutable);
    }
}
```

```bash
javac --release 11 CollectionDemo.java
java CollectionDemo
```

```text
[Java, HTTP]
[Java, HTTP, Files]
```

`copyOf` creates a structurally unmodifiable list; modifying `mutable` afterward does not alter the elements in `snapshot`. However, if elements are **mutable objects**, their internal state can still change. This is **shallow immutability**, not a deep copy. These factory/copy methods reject `null` elements; `Set.of` rejects duplicate elements and `Map.of` rejects duplicate keys.

**Small Java 11 improvements worth using:**

- `Predicate.not(String::isBlank)` reads naturally inside `filter(...)` when filtering out blank lines.
- `Optional.isEmpty()` clearly expresses the “no result” branch. `Optional` is best suited as a return type representing a potentially absent result; never let an `Optional` reference itself be `null`.
- `collection.toArray(String[]::new)` creates a properly typed array from a collection (the `IntFunction` overload added in Java 11).

**Standalone runnable example — `FunctionalDemo.java`:**

```java
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class FunctionalDemo {
    public static void main(String[] args) {
        List<String> cleaned = List.of("  ", " Java ", "\t", "HTTP")
                .stream()
                .map(String::strip)
                .filter(Predicate.not(String::isBlank))
                .collect(Collectors.toList());

        Optional<String> first = cleaned.stream().findFirst();
        String[] array = cleaned.toArray(String[]::new);

        System.out.println(cleaned);
        System.out.println("Empty? " + first.isEmpty());
        System.out.println("Length: " + array.length);
    }
}
```

```bash
javac --release 11 FunctionalDemo.java
java FunctionalDemo
```

```text
[Java, HTTP]
Empty? false
Length: 2
```

Do not call `Optional.get()` without handling the empty case; use `orElse(...)`, `orElseGet(...)`, `orElseThrow(...)`, or `ifPresent(...)` according to business requirements. `Collectors.toList()` in Java 11 **makes no guarantees** about the concrete type or mutability of the returned list; when immutability is required, use `List.copyOf(...)` or an appropriate collector. Do not build overly long Stream pipelines when standard loops are easier to read, debug, and optimize.

## 8. Build, Execution, and Observability Tools That Remain Useful

### 8.1 Running Single Source Files and Quick Experiments

Java 11 allows running a simple program directly from a single source file:

```bash
java StringDemo.java
```

This command uses source-file mode: the JVM launcher compiles in memory and then executes the program. It is convenient for demos, but does not replace builds, testing, and dependency management in larger projects. `jshell` (available since Java 9) remains useful for quickly testing expressions and APIs in a REPL.

### 8.2 Compatibility with `--release`

When building with a newer JDK while targeting Java 11 at runtime, use:

```bash
javac --release 11 Java11Everyday.java
java Java11Everyday
```

`--release 11` enforces syntax, bytecode, and public APIs matching Java 11. Setting only `-source`/`-target` can allow compiled code to accidentally reference APIs introduced after the target runtime. With Maven/Gradle, configure the toolchain and compiler release consistently and **run tests on the actual Java runtime** supported by your system. `--release` does not verify external dependencies, deployment configuration, or runtime behavior of every library.

### 8.3 JPMS: Use When Solving an Architectural Problem

The Java Platform Module System (introduced in Java 9) lets you declare modules, dependencies, and exported package boundaries when an application needs clear encapsulation. Example declaration:

```java
module app.example {
    requires java.net.http;
}
```

This is the content of `src/app.example/module-info.java`; a class `com.example.Main` in the same module can use `HttpClient`. You can compile and run the module using the appropriate source layout:

```bash
javac -d mods --module-source-path src -m app.example
java --module-path mods -m app.example/com.example.Main
```

These commands assume `src/app.example/com/example/Main.java` already exists with `public static void main(String[] args)`. This is a **module structure guide**, not a complete runnable set of files. Systems with many libraries or frameworks can still use the classpath; introduce JPMS only when the benefits of encapsulation, API exposure control, or modular distribution are clear.

### 8.4 Java Flight Recorder and Evidence-Based Diagnostics

Java Flight Recorder (JFR) records events related to CPU, allocation, GC, locks, threads, I/O, and more, typically with low overhead; use it to find causes of slowness or memory growth instead of tuning the JVM by intuition.

For a running Java process, you can start a recording via `jcmd` (replace `<PID>` with the actual PID):

```bash
jcmd <PID> JFR.start name=diagnosis settings=profile duration=60s filename=app.jfr
jfr summary app.jfr
```

You need process access permissions and must wait for the recording to finish before inspecting the file. JFR files can contain sensitive operational data, so store and share them according to system policies. Open `.jfr` files with a JFR analyzer or JDK Mission Control when inspecting detailed events.

### 8.5 TLS, Containers, and JVM Tuning

- TLS 1.3 support in JDK 11 remains a solid foundation; use JSSE and the secure defaults of an updated JDK, verifying compatibility with servers and certificate authorities rather than pinning protocols unnecessarily.
- Modern JVMs are aware of container CPU/memory limits. Monitor heap, non-heap memory, GC pauses, and container limits together; do not treat `-Xmx` as the entire process memory footprint.
- Garbage Collectors and default policies evolve across JDK releases. Measure under realistic load and analyze JFR/metrics before choosing a collector or tuning flags. Avoid copying old JVM flag sets verbatim onto a newer JDK without verifying each flag's support and effect.

## 9. End-to-End Practice Exercise Runnable on Java 11+

This small program reads multiline data, trims whitespace, removes blank lines and duplicate names, preserves an unmodifiable snapshot, and reports results. It combines `Files`, `String.lines`, `strip`, `Predicate.not`, `List.copyOf`, `Optional.isEmpty`, and `var`. The temporary file is deleted after execution.

Save as **`Java11Everyday.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.Optional;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public class Java11Everyday {
    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempFile("java11-people-", ".txt");
        try {
            Files.writeString(temp, "  An  \n\n Binh \nAn\n",
                    StandardCharsets.UTF_8);

            var names = Files.readString(temp, StandardCharsets.UTF_8)
                    .lines()
                    .map(String::strip)
                    .filter(Predicate.not(String::isBlank))
                    .distinct()
                    .collect(Collectors.toList());

            List<String> immutableNames = List.copyOf(names);
            Optional<String> first = immutableNames.stream().findFirst();

            System.out.println("Danh sach: " + immutableNames);
            System.out.println("Rong? " + first.isEmpty());
            System.out.println("So nguoi: " + immutableNames.size());
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

Compile and run:

```bash
javac --release 11 Java11Everyday.java
java Java11Everyday
```

Exact output:

```text
Danh sach: [An, Binh]
Rong? false
So nguoi: 2
```

**Why this example is worth studying:** input and output have an explicit charset; processing uses readable functional steps; temporary file resources are not leaked; `List.copyOf` prevents other layers from structurally modifying the result list; `Optional` explicitly models the case where no valid lines exist. In real applications, input may come from user-supplied files and requires error handling, size checks, path validation, and domain-specific deduplication rules.

## 10. Common Pitfalls When Carrying Java 11 Knowledge into Modern Applications

| Pitfall | Consequence | Correct Approach |
|---|---|---|
| Thinking `var` removes type checking | Misinterpreting compiler errors, ambiguous APIs | Use `var` for local variables with clear inferred types; keep explicit types at API boundaries |
| Using `trim()` for all Unicode input | May fail to strip whitespace per desired policy | Define data rules; use `strip()` when `Character.isWhitespace` is desired |
| Reading very large files with `readString` | High RAM usage, or even out-of-memory errors | Use streams/buffers and close resources |
| Treating `List.copyOf` as a deep copy | Element objects can still mutate | Use immutable domain objects or deep-copy when needed |
| Passing `null` into `List.of`/`copyOf` | `NullPointerException` | Clarify non-null contracts, filter/validate intentionally |
| Assuming HTTP 404/500 throws an exception automatically in `HttpClient` | Incorrect API response handling | Check `response.statusCode()` and the response contract |
| Omitting timeouts or retrying blindly | Hanging requests or duplicate writes | Set SLA-based timeouts; retry based on error type and idempotency |
| Calling `join()` immediately after every `sendAsync` | Loses asynchronous coordination benefits | Compose futures and wait only at boundaries where needed |
| Using only `-source`/`-target` when Java 11 is required | May accidentally use APIs newer than the target version | Use `--release 11` and test on the target runtime |
| Copying GC/JVM flags from legacy systems | Flags may be obsolete or hurt performance | Measure metrics/JFR on the deployed JDK and tune actual bottlenecks |

## 11. Self-Check Criteria

You have a solid grasp of practical usage if you can answer:

1. **When should you use `var`?** When a local variable's inferred type is obvious; it remains statically typed and does not alter public API types.
2. **How does `strip()` differ from `trim()`?** They differ in whitespace detection rules; neither replaces business validation or Unicode normalization.
3. **When do you use `readString` vs. `Files.lines`?** `readString` fits files small enough to hold in memory; `Files.lines` is for streaming and must be closed.
4. **Why doesn't HTTP status 500 necessarily cause `send` to throw an exception?** It is a valid response at the HTTP layer; the status code must be evaluated by the application.
5. **What does `List.copyOf` protect?** It prevents structural modification of the list, not mutation of the objects inside it.
6. **Is `--release 11` alone enough to guarantee running in every Java 11 environment?** No; dependencies, OS, runtime, and integration tests also matter.
7. **When an application is slow, what is the first step?** Collect metrics/traces/JFR to identify whether CPU, allocation, GC, locks, or I/O is the bottleneck before changing JVM flags.

## 12. Official Documentation for Further Reference

- [Java SE 11 — String](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/String.html): `strip`, `isBlank`, `lines`, `repeat`.
- [Java SE 11 — Files](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Files.html) and [Path](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/nio/file/Path.html): path and file operations.
- [Java SE 11 — HttpClient](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): synchronous and asynchronous requests.
- [Java SE 11 — Optional](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/Optional.html) and [Predicate](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/util/function/Predicate.html): functional-style APIs.
- [Java 11 — java launcher](https://docs.oracle.com/en/java/javase/11/tools/java.html): source-file mode and execution options.

**Long-term practice principle:** Study the underlying APIs and mechanisms that produce readable, testable, safe, and observable code; consult the documentation of the **deployed JDK** before applying runtime options or drawing performance conclusions.