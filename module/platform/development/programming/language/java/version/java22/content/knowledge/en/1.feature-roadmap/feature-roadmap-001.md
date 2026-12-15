# Learning Scope: Java 22 Features Still Useful in Modern Java

Java 22 is a Java feature release. Some items were finalized right in Java 22, while many others were only at the preview or incubator stage and continued to evolve in later releases. Therefore, when learning Java 22 today, it is important to distinguish between **the version in which a feature appeared in Java 22** and **the version in which the feature became stable**.

This lesson uses JDK 27, the latest GA release at the time of writing, as the status benchmark. The content focuses on Java 22 features that remain valuable in modern Java; features that have been withdrawn from the roadmap are excluded from the learning scope.

## 1. Map of Still-Useful Features

| Feature in Java 22 | JEP in Java 22 | Stable or Latest Status through JDK 27 | Scope of Use |
| --- | --- | --- | --- |
| Unnamed Variables & Patterns | JEP 456 | Final since Java 22 | Write cleaner pattern matching and handle unused variables |
| Foreign Function & Memory API | JEP 454 | Final since Java 22 | Call native libraries and manage off-heap memory |
| Launch Multi-File Source-Code Programs | JEP 458 | Final since Java 22 | Run multi-file Java source programs directly with the launcher |
| G1 Region Pinning | JEP 423 | Final since Java 22 | Improve GC behavior while JNI holds critical memory regions |
| Class-File API | JEP 457 | Preview in Java 22, final in Java 24 via JEP 484 | Read, generate, and transform bytecode/class files |
| Stream Gatherers | JEP 461 | Preview in Java 22, final in Java 24 via JEP 485 | Create custom intermediate transformations for Stream |
| Scoped Values | JEP 464 | Second preview in Java 22, final in Java 25 via JEP 506 | Pass immutable context data across call chains and threads |
| Flexible Constructor Bodies | JEP 447 | Preview in Java 22, final in Java 25 via JEP 513 | Validate or normalize arguments before calling the superclass constructor |
| Compact Source Files & Instance Main Methods | JEP 463 | Second preview in Java 22, final in Java 25 via JEP 512 | Write small programs without an explicit class declaration |
| Structured Concurrency | JEP 462 | Second preview in Java 22; still preview in JDK 27 via JEP 533 | Manage a group of concurrent tasks within a single lifecycle scope |
| Vector API | JEP 460 | Seventh incubator in Java 22; still incubator in JDK 27 via JEP 537 | SIMD computation for performance-critical workloads |

The statuses have different meanings:

- **Final**: The API or syntax is stabilized in the stated version; it can be used without enabling preview.
- **Preview**: A feature being tested at the language or API level. Using it requires enabling `--enable-preview` at compile time and running on the matching JDK version; its design may still change.
- **Incubator**: An experimental API released in a separate module. The API may change significantly or be removed; it should not be treated as a stable foundation for production applications.

## 2. Stabilized Features

### 2.1. Unnamed Variables & Patterns — JEP 456

Java 22 allows using the underscore `_` to denote a variable or pattern component that is intentionally unused. Previously, developers often had to declare a placeholder name such as `ignored`, `unused`, or `unusedValue`, even though that value played no part in the logic.

Example with a record pattern:

```java
record Point(int x, int y) {}

static void printX(Object value) {
    if (value instanceof Point(int x, _)) {
        System.out.println(x);
    }
}
```

The program only needs the `x` coordinate, so the `y` component is represented by `_`. Unnamed variables can also be used in other appropriate contexts, such as a `catch` variable or a resource in `try-with-resources` that the program does not need to reference.

The practical value of this feature is clarifying intent: a value is intentionally ignored rather than being a variable declared and forgotten. The feature is final as of Java 22, so preview does not need to be enabled.

### 2.2. Foreign Function & Memory API — JEP 454

The Foreign Function & Memory API (FFM) provides a standard API in the `java.lang.foreign` package for Java to interoperate with native code and memory outside the JVM-managed heap. This API supports two main needs:

- Calling functions in native libraries through a linker and method handles.
- Accessing native memory through `MemorySegment`, layouts, and arenas with well-defined lifecycle scopes.

Example allocating and accessing a native memory region holding an integer:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class OffHeapExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment cell = arena.allocate(ValueLayout.JAVA_INT);
            cell.set(ValueLayout.JAVA_INT, 0, 42);

            int value = cell.get(ValueLayout.JAVA_INT, 0);
            System.out.println(value);
        }
    }
}
```

When `arena` is closed, the memory managed by that arena becomes invalid. This structure helps bound native memory usage lifetime and reduces the risk of accessing freed memory. To call a C function, a program uses `Linker`, `SymbolLookup`, and `MethodHandle` to describe the call in accordance with the platform ABI.

FFM is useful when integrating native libraries, leveraging system libraries, working with devices, or processing off-heap data. This is not a reason to move every application to native code: use it only when there are specific integration or performance requirements, with precise control over layout, access permissions, and memory lifecycle. Native calls may require configuring native access permissions depending on the JDK and running module.

FFM is final as of Java 22. It is one of the most worthwhile foundational APIs from this release to learn if your work involves native interop.

### 2.3. Launch Multi-File Source-Code Programs — JEP 458

The Java launcher already supported running a single source file directly in earlier versions. Java 22 extends that capability so that a program can consist of multiple source files. As a result, a small program can be split into a main class and helper classes while still being run directly with the launcher.

For example, `Main.java` uses the `Helper` class declared in `Helper.java`:

```java
// Main.java
public class Main {
    public static void main(String[] args) {
        System.out.println(Helper.message());
    }
}
```

```java
// Helper.java
class Helper {
    static String message() {
        return "Hello from another source file";
    }
}
```

You can launch source-file mode with the command:

```bash
java Main.java
```

The launcher can automatically locate, compile, and load additional source files referenced by the program. For classes in packages, source file locations must match the package structure; packaged libraries still need to be placed on the appropriate class path. This feature is convenient for learning examples, internal scripts, experiments, and small utilities. For applications with dependencies, modules, complex build workflows, or packaging, build tools like Maven or Gradle should still be used.

### 2.4. Stream Gatherers — JEP 461, final in Java 24

Stream Gatherers extend the Stream API with custom intermediate operations. Familiar intermediate operations such as `map`, `filter`, and `flatMap` cover many scenarios, but they are inconvenient for transformations that operate on groups or maintain state across elements.

Java 22 introduced Gatherers as a preview feature; the API was refined and finalized in Java 24 via JEP 485. Example using a built-in gatherer to group elements into fixed-size windows:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

public class GathererExample {
    public static void main(String[] args) {
        List<List<Integer>> windows = IntStream.rangeClosed(1, 7)
                .boxed()
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(windows);
        // [[1, 2, 3], [4, 5, 6], [7]]
    }
}
```

Built-in gatherers also support operations such as sliding windows, accumulation, and concurrency-limited mapping. When custom rules are needed, you can create a custom `Gatherer` to encapsulate state and result emission into a reusable intermediate step.

Gatherers fit data stream processing, window-based grouping, cumulative calculations, or stateful sequential transformations. On JDK 24 and later, this is a stable API; code targeting JDK 22 must account for that release's preview status.

### 2.5. Class-File API — JEP 457, final in Java 24

The Class-File API provides a standard API in the `java.lang.classfile` package for reading, generating, and transforming `.class` files in the JVM format. Java 22 introduced this API in preview; JEP 484 finalized it in Java 24.

Example starting to parse the byte array of a class file:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;

ClassModel model = ClassFile.of().parse(classBytes);
```

`ClassModel` represents the parsed class structure. From this model, tools can traverse metadata, methods, fields, and attributes; the API also provides capabilities for building new class files or transforming existing ones.

This is specialized knowledge for developers building compilers, bytecode transformers, agents, analysis tools, instrumentation, or frameworks. Ordinary business applications rarely need to manipulate bytecode directly. When needed, the standard JDK API reduces reliance on internal APIs with no stability guarantees.

### 2.6. Scoped Values — JEP 464, final in Java 25

Scoped Values allow sharing immutable context data within an execution scope. They are especially useful when a request passes through multiple call layers and those layers need access to the same information, such as a request ID, user info, or per-request configuration.

Java 22 put Scoped Values into a second preview; the feature became a stable API in Java 25 via JEP 506.

```java
public class RequestContext {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(
                RequestContext::process
        );
    }

    static void process() {
        System.out.println("requestId=" + REQUEST_ID.get());
    }
}
```

The value is bound for the scope of `run`; once processing finishes, that binding is no longer in effect outside the scope. Scoped Values suit read-only context data with a clear lifetime. If you need a value that mutates independently per thread, `ThreadLocal` still has its own use cases; do not mechanically replace every `ThreadLocal` with Scoped Values.

Scoped Values are also significant in applications using virtual threads and Structured Concurrency, because context data can be propagated according to task scope rules instead of manually managing multiple thread-local copies.

### 2.7. Flexible Constructor Bodies — JEP 447, final in Java 25

Before this feature, an explicit `super(...)` or `this(...)` call had to appear first in a constructor. That made it difficult when a subclass needed to validate or normalize arguments before passing them to the superclass constructor.

Flexible Constructor Bodies allow placing a subset of safe statements before the constructor invocation. This section can use parameters, local variables, and static methods, but must not access the object under construction via `this` or `super`.

```java
import java.util.Objects;

class User {
    User(String email) {}
}

class PremiumUser extends User {
    PremiumUser(String email) {
        String normalized = Objects.requireNonNull(email).trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("email must not be blank");
        }

        super(normalized);
    }
}
```

Validation occurs before the superclass constructor runs. This is useful when data invariants must be enforced from the very beginning of initialization, especially when the superclass constructor might invoke an overridden method in the subclass.

The feature was first previewed in Java 22 and finalized in Java 25 via JEP 513. When reading Java 22 documentation, recognize that it was a preview there; when writing stable code today, follow the final rules of Java 25 and later.

### 2.8. Compact Source Files & Instance Main Methods — JEP 463, final in Java 25

Java 22 continued previewing the ability to write programs without an enclosing class declaration and without requiring the `main` method to be `static`. This feature was finalized in Java 25 as Compact Source Files and Instance Main Methods, under JEP 512.

Example of a minimal source file:

```java
void main() {
    System.out.println("Hello, modern Java");
}
```

The file can be run with the source-file launcher:

```bash
java Hello.java
```

The main goal is to reduce initial boilerplate syntax so learners can focus on variables, conditionals, loops, methods, and problem-solving. As a program grows, it can transition to regular class and package structures. This feature complements teaching and writing small utilities; it does not make Java's class model disappear.

## 3. Features Still Under Experimentation

The two APIs below continue to evolve in newer Java releases. They are worth studying conceptually and testing in a controlled manner, but their current status should be kept in mind when deciding whether to adopt them in production.

### 3.1. Structured Concurrency — JEP 462, preview in Java 27

Structured Concurrency organizes a group of concurrent tasks into a single unit with a clear lifecycle. Instead of spawning multiple independent tasks and manually coordinating waiting, cancellation, and error handling in scattered places, the program creates a task scope; that scope coordinates completion and handles subtasks.

A practical example is a request that needs to fetch product details, inventory, and shipping fees concurrently. If one task fails or the request is canceled, the structured concurrency model makes canceling and reclaiming remaining tasks more disciplined, reducing the risk of tasks continuing to run after the request has finished.

In Java 22, the feature was in its second preview. By JDK 27, JEP 533 continues in its seventh preview; therefore, the API can still change and requires `--enable-preview` when compiling and running. You should learn the principles of lifecycle structure, task cancellation, and error propagation first; only experiment with the API on the exact target JDK version and avoid depending on it in libraries or production applications requiring long-term compatibility.

### 3.2. Vector API — JEP 460, incubator in Java 27

The Vector API expresses computations across multiple elements simultaneously. The JVM can map vector operations to suitable CPU SIMD instructions, increasing throughput for certain workloads compared to processing elements one by one with scalar operations.

This API can be useful in image processing, audio, numerical data, scientific simulations, data analytics, or certain inference workloads. Effectiveness depends on data, CPU, loop structure, and vectorization capability; you cannot assume that replacing a loop with the Vector API will always be faster.

Java 22 included the seventh incubator. By Java 27, the Vector API remains in its twelfth incubator via JEP 537 and resides in the `jdk.incubator.vector` module. When experimenting, you must add the module, for example:

```bash
javac --add-modules jdk.incubator.vector VectorExample.java
java --add-modules jdk.incubator.vector VectorExample
```

Invest in this API only after measuring performance and confirming the workload benefits from SIMD. Because the API is still incubating, do not treat its current signatures as a long-term compatibility commitment.

## 4. Runtime Improvement: G1 Region Pinning — JEP 423

G1 Region Pinning is an improvement to the G1 garbage collector in Java 22. Previously, when JNI held a memory region inside a critical section, the JVM might have had to restrict or pause certain collection activities to avoid moving memory currently in use by native code. Region pinning lets G1 pin the affected region and continue collecting other regions, thereby reducing latency in JNI critical scenarios.

This is an internal JVM improvement, not an API for developers to call directly. Applications automatically benefit when running on a JDK with G1 Region Pinning support and executing relevant JNI paths. When developing new native integrations, evaluate FFM first; Region Pinning remains useful knowledge for understanding GC behavior in applications that still use JNI.

## 5. Content Excluded from the Roadmap

**String Templates — JEP 459** appeared in Java 22 as a second preview. Following feedback during the preview process, this design was withdrawn before JDK 23 and did not continue in that form. Therefore, do not learn it as an accepted modern Java feature or write code depending on that preview syntax.

Excluding String Templates helps distinguish an experimental idea that was tried from a feature that is actively maintained. If string interpolation is needed in current code, use the stable APIs and syntax available in your project's JDK version.

## 6. Recommended Learning Order

| Priority | Topic | Reason |
| --- | --- | --- |
| 1 | Unnamed Variables & Patterns | Easy to apply in everyday Java code; syntax is final since Java 22 |
| 2 | Stream Gatherers | Expands Stream processing; API is final since Java 24 |
| 3 | Scoped Values | Useful for context data, especially in apps using virtual threads; final since Java 25 |
| 4 | Flexible Constructor Bodies | Makes constructors clearer when data validation is needed; final since Java 25 |
| 5 | Compact Source Files & Instance Main Methods and source-file launcher | Useful for learning, examples, and small utilities; compact source is final since Java 25 |
| 6 | Foreign Function & Memory API | Learn when native integration or off-heap memory management is required |
| 7 | Class-File API | Learn when building compilers, frameworks, bytecode tools, or instrumentation |
| 8 | G1 Region Pinning | Understand when analyzing GC and applications using JNI |
| 9 | Structured Concurrency and Vector API | Specialized study; track preview/incubator status and benchmark before adopting |

## 7. Choosing a JDK by Feature Status

Not every example in this article runs as a stable feature on Java 22. If a project needs to use the finalized features, choose the corresponding minimum JDK version:

| Version Milestone | Features and Status |
| --- | --- |
| Java 22 | Unnamed Variables & Patterns, FFM API, Multi-File Source-Code Launcher, G1 Region Pinning |
| Java 24 | Stream Gatherers, Class-File API |
| Java 25 | Scoped Values, Flexible Constructor Bodies, Compact Source Files & Instance Main Methods |
| Java 27 | Structured Concurrency still preview; Vector API still incubator, not a final API |

When a feature is still in preview, enable preview at both compile time and runtime, and use the exact matching JDK version:

```bash
javac --enable-preview --release 27 Main.java
java --enable-preview Main
```

For an incubator module such as the Vector API, use `--add-modules` as specified by the module instead of treating it as a preview language feature. Do not mix these two mechanisms.

## 8. References

- [Java 22 Language Changes](https://docs.oracle.com/en/java/javase/22/language/java-language-changes.html)
- [Significant Changes in JDK 22](https://docs.oracle.com/en/java/javase/22/migrate/significant-changes-jdk-release.html)
- [Foreign Function and Memory API in Java 22](https://docs.oracle.com/en/java/javase/22/core/foreign-function-and-memory-api.html)
- [Java Language Changes by Release — Java 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html)
- [Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html)
- [JEP 423 — Region Pinning for G1](https://openjdk.org/jeps/423)
- [JEP 447 — Statements before super(...)](https://openjdk.org/jeps/447)
- [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454)
- [JEP 456 — Unnamed Variables & Patterns](https://openjdk.org/jeps/456)
- [JEP 457 — Class-File API (Preview in Java 22)](https://openjdk.org/jeps/457)
- [JEP 458 — Launch Multi-File Source-Code Programs](https://openjdk.org/jeps/458)
- [JEP 459 — String Templates (Withdrawn)](https://openjdk.org/jeps/459)
- [JEP 460 — Vector API (Seventh Incubator)](https://openjdk.org/jeps/460)
- [JEP 461 — Stream Gatherers (Preview in Java 22)](https://openjdk.org/jeps/461)
- [JEP 462 — Structured Concurrency (Second Preview)](https://openjdk.org/jeps/462)
- [JEP 463 — Implicitly Declared Classes and Instance Main Methods (Second Preview)](https://openjdk.org/jeps/463)
- [JEP 464 — Scoped Values (Second Preview)](https://openjdk.org/jeps/464)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506)
- [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512)
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 537 — Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537)
