# Java 9 Foundations Still Used in Modern Java

## 1. Scope and Current Perspective

Java 9 is an important milestone because it introduced the module system and many APIs and tools that are still present in modern JDKs. Java 9 itself has reached end-of-life, so you should not choose Java 9 as a new runtime for applications. What remains valuable today are the Java 9 features that have become stable APIs and continue to be maintained in supported JDK releases.

This article focuses on those foundations: the module system, collections and streams APIs, the Process API, I/O, concurrency, JDK tools, logging, and how to control compatibility levels during builds. APIs that were in the incubator state in Java 9 are mentioned only when needed to distinguish their lifecycle; do not use them as a foundation for new code.

## 2. Java Platform Module System (JPMS)

JPMS, often called Project Jigsaw, brings the module concept into the Java platform. A module has a name, declares dependencies, and specifies which packages are exposed to other modules. Declarations live in the `module-info.java` file.

Example of an application module:

~~~java
module com.acme.orders {
    requires java.logging;

    exports com.acme.orders.api;

    uses com.acme.orders.spi.PaymentProvider;

    provides com.acme.orders.spi.PaymentProvider
        with com.acme.orders.internal.DefaultPaymentProvider;
}
~~~

Common directives:

- requires declares a module dependency. The module must be found on the module path at compile time and runtime.
- exports exposes a package for other modules to access at the Java language access level.
- opens allows deep reflection access into a package. Only open necessary packages, which can be restricted to a specific module.
- uses declares that the module consumes a service.
- provides ... with ... declares the service implementation that the module provides.

### 2.1. Module Path and Classpath

The classpath is still supported and remains suitable for many applications. JPMS does not force every project to migrate to modules immediately.

When running a modular application, use the module path and specify the module along with the main class:

~~~bash
java --module-path mods:lib -m com.acme.orders/com.acme.orders.Main
~~~

On Windows, the separator for directories in the module path is a semicolon. Build tools such as Maven and Gradle can manage the module path for a project; let the build tool handle the classpath/module path instead of concatenating strings manually in scripts.

A JAR without `module-info.class` can be placed on the module path as an automatic module. This approach is useful when migrating legacy systems, but the module name automatically derived from the JAR filename can be unstable. Libraries that want to support JPMS should declare `Automatic-Module-Name` in the manifest or provide a proper module descriptor.

### 2.2. When to Use JPMS

JPMS is useful when an application needs clear dependency boundaries, wants to package a smaller runtime, or wants to control which packages are accessible by other modules. For applications running on the classpath, or where frameworks and libraries do not yet support modules well, you can continue using the classpath.

Do not add `module-info.java` just to look modern. Before modularizing, check all libraries, annotation processors, build plugins, and reflection frameworks. Frameworks that use reflection may require `opens` for specific packages; do not open the entire module if not needed.

## 3. Java 9 APIs Still Used Frequently

### 3.1. Factory Methods for Immutable Collections

Java 9 adds `List.of`, `Set.of`, `Map.of`, and `Map.ofEntries` to create collections concisely:

~~~java
List<String> roles = List.of("ADMIN", "EDITOR", "VIEWER");

Set<String> regions = Set.of("ap-southeast-1", "eu-west-1");

Map<String, Integer> statusCodes = Map.of(
    "OK", 200,
    "NOT_FOUND", 404
);

Map<String, Integer> extendedCodes = Map.ofEntries(
    Map.entry("OK", 200),
    Map.entry("NOT_FOUND", 404),
    Map.entry("CONFLICT", 409)
);
~~~

Collections created by these factory methods do not allow adding, removing, or replacing elements. They also do not accept `null`. `Set.of` and `Map.of` throw an error if there are duplicate elements or keys. `List.of` allows duplicate values.

These are unmodifiable collections, but that does not mean the objects inside them are also immutable. If an element is an object with setters, that object can still be modified.

When you need an editable list, create a mutable copy:

~~~java
List<String> editableRoles = new ArrayList<>(roles);
editableRoles.add("AUDITOR");
~~~

For `Map.of`, there are overloads for up to 10 key/value pairs; use `Map.ofEntries` when more pairs are needed.

### 3.2. Optional.stream and Stream API

Java 9 adds useful operations for processing data as streams:

- Optional.stream converts an Optional with a value into a single-element stream, and an empty Optional into an empty stream.
- Stream.ofNullable(value) creates an empty stream if value is null, or a single-element stream if it has a value.
- takeWhile takes the leading part of the stream based on a condition.
- dropWhile discards the leading contiguous elements matching a condition and returns the remainder.

Example of flattening a list of Optionals:

~~~java
List<Optional<String>> candidates = List.of(
    Optional.of("An"),
    Optional.empty(),
    Optional.of("Binh")
);

List<String> names = candidates.stream()
    .flatMap(Optional::stream)
    .collect(Collectors.toList());
~~~

Example of taking elements before the first value that no longer satisfies the condition:

~~~java
List<Integer> values = List.of(2, 4, 6, 7, 8, 10);

List<Integer> prefix = values.stream()
    .takeWhile(value -> value % 2 == 0)
    .collect(Collectors.toList());

System.out.println(prefix);
~~~

Output:

~~~text
[2, 4, 6]
~~~

For streams with an encounter order, `takeWhile` and `dropWhile` operate on the contiguous prefix of the stream. For unordered streams, you should not assume they will select a prefix the same way as an ordered list. If logic depends on order, keep the data source ordered.

### 3.3. Private Methods in Interfaces

Java 9 allows interfaces to have private instance methods and private static methods. They help default methods or static methods share internal logic without turning helpers into public API.

~~~java
interface NameFormatter {
    default String format(String input) {
        return "[" + normalize(input) + "]";
    }

    private String normalize(String input) {
        return input == null ? "" : input.trim();
    }
}
~~~

Implementing classes only call `format`. They cannot call `normalize` directly because it is a private method of the interface. This approach fits well when multiple default methods need to share a piece of processing logic.

### 3.4. Try-with-resources with Effectively Final Variables

Starting in Java 9, a previously declared resource variable can be used directly in try-with-resources if that variable is `final` or effectively final:

~~~java
BufferedReader reader = Files.newBufferedReader(path);

try (reader) {
    String firstLine = reader.readLine();
    System.out.println(firstLine);
}
~~~

The `reader` variable is not reassigned after initialization. When exiting the `try` block, Java closes the resource automatically, even if an exception occurs. If multiple resources need to be managed, they can be listed inside the same parentheses of try-with-resources.

This improvement makes code shorter when the resource has already been created in a prior preparation step.

### 3.5. InputStream.transferTo

`InputStream.transferTo(OutputStream)` copies data from the source stream to the destination stream until EOF and returns the number of bytes transferred:

~~~java
try (InputStream input = Files.newInputStream(sourcePath);
     OutputStream output = Files.newOutputStream(targetPath)) {
    long copiedBytes = input.transferTo(output);
    System.out.println("Copied bytes: " + copiedBytes);
}
~~~

This method does not automatically close `input` or `output`. Therefore, the application still needs to manage stream lifecycles with try-with-resources or an appropriate resource management mechanism.

Use `transferTo` when you need to transfer the entire contents between two streams. If you need to limit the number of bytes, transform content, or process record by record, use a read/write loop suited to your requirements.

## 4. Process API and Concurrency

### 4.1. ProcessHandle

`ProcessHandle` provides a standard API to retrieve information about and manage operating system processes. You can access the current process, PID, alive status, parent process, child processes, and descendant processes.

~~~java
ProcessHandle current = ProcessHandle.current();

System.out.println("alive=" + current.isAlive());
System.out.println("pid=" + current.pid());

current.info().command().ifPresent(
    command -> System.out.println("command=" + command)
);
~~~

The PID and command depend on the environment, so there is no fixed stdout. Fields in `ProcessHandle.Info` are returned as `Optional` because the operating system may not provide complete information.

When launching a child process with `ProcessBuilder`, you can obtain a `ProcessHandle` from `Process.handle()`, monitor the process, and register a callback with `onExit()`. You must handle the case where the process terminates before the application can read its information; process state can change between two checks.

### 4.2. CompletableFuture with Timeouts

Java 9 adds useful methods to `CompletableFuture`:

- orTimeout completes the future exceptionally with TimeoutException if the future has not completed before the deadline.
- completeOnTimeout completes the future with a fallback value if the deadline expires.
- delayedExecutor creates an Executor that delays task execution.

Example:

~~~java
CompletableFuture<String> response = new CompletableFuture<>();

String value = response
    .completeOnTimeout("fallback", 100, TimeUnit.MILLISECONDS)
    .join();

System.out.println(value);
~~~

Output:

~~~text
fallback
~~~

A timeout on `CompletableFuture` does not automatically guarantee that the underlying I/O operation or work has been cancelled. If you need to cancel an HTTP request, database query, or child process, you must wire the timeout to the cancellation mechanism of that operation itself.

### 4.3. Flow API and Backpressure

Java 9 brings `Flow` into the JDK with the `Publisher`, `Subscriber`, `Subscription`, and `Processor` interfaces. This is a set of contracts for asynchronous data streams with backpressure.

A `Subscriber` registers with a `Publisher`, receives a `Subscription`, and requests the number of items it can process via `request(n)`. The `Publisher` should emit data only within the requested demand limit. The `Subscriber` can cancel the subscription when it no longer needs data.

`Flow` is useful when building reactive components compatible with Reactive Streams. In real-world applications, many projects use libraries such as Reactor or RxJava for additional operators and ecosystem integration. When integrating, verify the exact versions and adapters; do not create two independent backpressure control systems on the same data stream.

## 5. Foundational APIs for Diagnostics and Libraries

### 5.1. StackWalker

`StackWalker` provides a lazy way to traverse the current call stack. It is useful when you need to identify the caller, collect a few frames, or filter reflection frames without generating a full stack trace.

~~~java
String caller = StackWalker.getInstance().walk(frames ->
    frames.skip(1)
        .findFirst()
        .map(StackWalker.StackFrame::getMethodName)
        .orElse("unknown")
);
~~~

Use it only when call stack information is genuinely needed for diagnostics or frameworks. Do not use stack inspection as a substitute for API design, explicit context passing, or tracing mechanisms.

### 5.2. VarHandle

`VarHandle` provides typed access to fields, array elements, or static variables with specified memory orderings and atomic operations. It is the foundation for several concurrency constructs in the JDK and high-performance libraries.

In regular business code, `AtomicInteger`, `AtomicReference`, `volatile`, `synchronized`, or `Lock` are usually easier to read and verify. Use `VarHandle` only when low-level memory semantics control is required and you understand the Java Memory Model.

### 5.3. System.Logger

`System.Logger` is the standard logging API in the JDK. It allows a library or application to emit logs without depending directly on a specific logging backend:

~~~java
private static final System.Logger LOG =
    System.getLogger(OrderService.class.getName());

void start() {
    LOG.log(System.Logger.Level.INFO, "Order service started");
}
~~~

The JDK has a default logger provider and can integrate an appropriate provider. For applications needing centralized configuration, structured logging, correlation IDs, or multiple appenders, still choose a logging framework suited to the project architecture.

## 6. JDK 9 Tools That Remain Useful

### 6.1. JShell

JShell is the REPL environment bundled with the JDK, allowing you to quickly test expressions, statements, and APIs without creating a full project:

~~~bash
jshell
~~~

Example in JShell:

~~~java
jshell> List<String> roles = List.of("ADMIN", "EDITOR");
jshell> roles.size()
$2 ==> 2
~~~

JShell is useful for quickly checking APIs, testing data processing, or explaining small examples. Stabilized code should still be moved into source files, built, and tested according to the project's workflow.

### 6.2. jdeps and jlink

`jdeps` analyzes dependencies at the class or module level. This tool helps discover the JDK modules an application needs, inspect dependencies, and prepare for creating a runtime image.

~~~bash
jdeps --print-module-deps --module-path lib app.jar
~~~

You must provide the full classpath or module path if the application depends on external libraries. If dependencies are missing, analysis results may be incomplete.

`jlink` creates a custom runtime image from selected modules:

~~~bash
jlink --module-path "$JAVA_HOME/jmods:mods" --add-modules com.acme.orders --strip-debug --no-header-files --no-man-pages --output build/runtime
~~~

This example assumes the application has been packaged as a named module `com.acme.orders` and all dependent modules are on the module path. On Windows, use a semicolon to separate paths.

`jlink` helps reduce runtime size and control which JDK modules are packaged. It does not automatically package every third-party library, configuration file, or application resource. Non-JDK dependencies must still be packaged and deployed appropriately.

### 6.3. Multi-Release JAR

Multi-Release JAR allows a library to distribute multiple implementation versions in the same JAR. The JVM selects classes from the highest version directory that does not exceed the running runtime version.

Example structure:

~~~text
example-library.jar
  META-INF/
    MANIFEST.MF
    versions/
      17/
        com/acme/Codec.class
  com/
    acme/
      Codec.class
~~~

The manifest must have the attribute:

~~~text
Multi-Release: true
~~~

Classes at the root of the JAR are the base implementation, compatible with the lowest Java release the library supports. Classes in `META-INF/versions/17` can use Java 17 APIs to optimize for newer runtimes. Older runtimes will use the base classes.

This feature suits library authors who need to support multiple runtimes in a single artifact. Verify bytecode, APIs, and tests on each runtime; do not let a higher-version implementation change the library's public contract.

## 7. JVM Logging and Garbage Collector

### 7.1. Unified JVM Logging

Java 9 introduced unified logging with the `-Xlog` option. This remains the standard interface for collecting logs from the JVM, including GC, class loading, modules, safepoints, and many other components.

Example enabling GC and safepoint logs to standard output:

~~~bash
java -Xlog:gc*,safepoint=info:stdout:time,uptime,level,tags -jar app.jar
~~~

You can choose tags, levels, output, and decorators based on operational needs. In production, control log volume, storage location, rotation, and access permissions. Do not enable all tags at high detail levels for extended periods without evaluating impact and disk usage.

### 7.2. G1 Garbage Collector

Java 9 made G1 the default collector for server-class configurations. G1 remains a popular choice in modern JDKs, though the actual collector depends on the JDK distribution, architecture, heap, and JVM configuration.

You can view GC initialization info with:

~~~bash
java -Xlog:gc+init=info -version
~~~

Do not copy GC flags from another server without measuring. Observe allocation rate, pause time, heap occupancy, throughput, and workload characteristics before changing the collector or tuning. Other modern GC options may better fit specific latency or throughput requirements.

## 8. Controlling Java Level During Builds

Another important foundation introduced with JDK 9 is the `javac --release` option. It simultaneously constrains language syntax, platform APIs, and bytecode format to the target release.

Example compiling with a newer JDK while keeping Java 17 compatibility:

~~~bash
javac --release 17 -d out src/main/java/com/acme/App.java
~~~

The `out` directory must exist before running the command. You can create it with `mkdir out` on a Unix shell or `New-Item -ItemType Directory out` on PowerShell.

If you only set `source` and `target`, the compiler may still see newer APIs from the running JDK. Source code could therefore compile successfully yet call APIs that do not exist on an older runtime. `--release` prevents most of these platform API compatibility errors.

### 8.1. Maven

With a Maven Compiler Plugin version that supports the `release` property, configure the Java level in `pom.xml`:

~~~xml
<properties>
    <maven.compiler.release>17</maven.compiler.release>
</properties>
~~~

Pin the Maven Compiler Plugin version and Maven Wrapper in the project so builds stay consistent between personal machines and CI. The target release should match the lowest version the product commits to supporting.

### 8.2. Gradle

With Gradle Kotlin DSL, you can declare the Java toolchain and release:

~~~kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}
~~~

This example uses JDK 21 to compile but allows only Java 17 syntax, platform APIs, and bytecode. The toolchain controls the JDK used by the task; `options.release` determines the compatibility level of the output bytecode.

The JDK running the Gradle Daemon is a separate concern. The Gradle Wrapper version must be compatible with the JDK running the build. Check with `./gradlew --version` and toolchain logs when there are differences between local machines and CI.

### 8.3. Building and Testing on Supported Runtimes

`--release` does not prove that every third-party library, native library, or framework will run on the target runtime. CI still needs to verify:

1. Compiling with the project-approved JDK/toolchain.
2. Running unit tests on the lowest runtime the product supports.
3. Running integration tests on the runtimes in the support matrix.
4. Checking the actual JAR/container image and the JDK inside the deployment environment.
5. Recording the JDK distribution, patch version, build tool, and verification date.

Use a committed Maven Wrapper or Gradle Wrapper, pin critical plugins and dependencies, and update JDK patches according to your organization's security policy.

## 9. Complete Runnable Example

Save the following program to `Java9FoundationsDemo.java`. The example combines Java 9 APIs that still work on modern JDKs: collection factories, private interface methods, `Stream.takeWhile`, `Optional.stream`, `InputStream.transferTo`, `CompletableFuture` timeouts, and `ProcessHandle`.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;
import java.util.stream.Stream;

interface Labeler {
    default String label(String value) {
        return "[" + normalize(value) + "]";
    }

    private String normalize(String value) {
        return value == null ? "" : value.trim();
    }
}

public class Java9FoundationsDemo implements Labeler {
    public static void main(String[] args) throws Exception {
        List<String> levels = List.of("HIGH", "NORMAL", "LOW");
        Map<String, Integer> statusCodes = Map.of(
            "OK", 200,
            "NOT_FOUND", 404
        );

        List<String> activeLevels = levels.stream()
            .takeWhile(level -> !level.equals("LOW"))
            .collect(Collectors.toList());

        List<String> names = Stream.of(
                Optional.of("An"),
                Optional.<String>empty(),
                Optional.of("Binh")
            )
            .flatMap(Optional::stream)
            .collect(Collectors.toList());

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (InputStream input = new ByteArrayInputStream(
                "Java 9".getBytes(StandardCharsets.UTF_8))) {
            input.transferTo(output);
        }

        String fallback = new CompletableFuture<String>()
            .completeOnTimeout("fallback", 10, TimeUnit.MILLISECONDS)
            .join();

        Java9FoundationsDemo demo = new Java9FoundationsDemo();

        System.out.println("levels=" + levels);
        System.out.println("statusOk=" + statusCodes.get("OK"));
        System.out.println("active=" + activeLevels);
        System.out.println("names=" + names);
        System.out.println("copied=" +
            new String(output.toByteArray(), StandardCharsets.UTF_8));
        System.out.println("label=" + demo.label(" Java "));
        System.out.println("timeout=" + fallback);
        System.out.println("processAlive=" + ProcessHandle.current().isAlive());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac --release 17 Java9FoundationsDemo.java
java Java9FoundationsDemo
~~~

Stdout:

~~~text
levels=[HIGH, NORMAL, LOW]
statusOk=200
active=[HIGH, NORMAL]
names=[An, Binh]
copied=Java 9
label=[Java]
timeout=fallback
processAlive=true
~~~

The program does not depend on the network or external processes. The timeout completes with the fallback value before `join` returns. The PID is not printed because PIDs vary across runs and environments.

## 10. Notes When Reading Legacy Java 9 Documentation

When looking up documentation or examples from the Java 9 era, determine the status of an API before applying it:

- Distinguish standardized APIs from APIs that were in incubator or preview state. Only use stable APIs present in the target JDK.
- HTTP Client appeared as an incubator in Java 9. The current standard API is `java.net.http`, standardized in Java 11; modern projects should use this standard API.
- Verify modules, classes, and JVM options against the exact JDK being deployed. Do not assume every Java 9 example still exists or behaves identically in all modern JDK releases.
- Do not copy JVM flags, dependencies, or plugins from an old article without checking their support status and impact.

The goal is to retain Java 9 APIs and tools that are still maintained, while using supported JDK, build tool, and library versions.

## 11. Adoption Checklist

- [ ] Identify the JDK distribution and runtimes the product supports.
- [ ] Choose classpath or JPMS based on actual application requirements.
- [ ] Use `List.of`, `Set.of`, `Map.of` when unmodifiable collections are needed.
- [ ] Use `Optional.stream` and Stream operations when they clarify data processing logic.
- [ ] Use `ProcessHandle` and `CompletableFuture` timeouts for process/asynchronous task management where appropriate.
- [ ] Manage streams and resources with try-with-resources.
- [ ] Use `jdeps`/`jlink` when module analysis or runtime image creation is needed.
- [ ] Use `-Xlog` for JVM and GC diagnostics.
- [ ] Declare `--release` in Maven or Gradle to lock the API/bytecode level.
- [ ] Run CI on runtimes in the support matrix and verify the actual artifacts.
- [ ] Remove examples based on incubator, preview, or removed APIs from the target JDK.

## References

- [Java Platform Module System — JEP 261](https://openjdk.org/jeps/261)
- [Collection Factory Methods — JEP 269](https://openjdk.org/jeps/269)
- [More Concurrency Updates — JEP 266](https://openjdk.org/jeps/266)
- [Process API Updates — JEP 102](https://openjdk.org/jeps/102)
- [Stack-Walking API — JEP 259](https://openjdk.org/jeps/259)
- [Unified JVM Logging — JEP 158](https://openjdk.org/jeps/158)
- [Multi-Release JAR Files — JEP 238](https://openjdk.org/jeps/238)
- [javac command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html)
- [jlink command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jlink.html)
- [jdeps command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jdeps.html)
- [Maven Compiler Plugin: Setting the --release option](https://maven.apache.org/plugins/maven-compiler-plugin/examples/set-compiler-release.html)
- [Gradle: Toolchains for JVM projects](https://docs.gradle.org/current/userguide/toolchains.html)
