# Improvements from Java 14 Still Used in Modern Java

Java 14 (released in March 2020) was an important milestone in the modernization of Java. Some features became permanent right in Java 14; others were still in the *preview* or *incubator* stage and were finalized in later releases. This article presents only **usages and APIs that remain valuable in modern Java**, without covering old experimental APIs, removed components, or obsolete JVM flags.

**Practice environment:** Use JDK 17 or later for the language, diagnostics, JFR, and `jpackage` examples; use JDK 22 or later specifically for the Foreign Function & Memory (FFM) example. Verify with `java -version` and `javac -version`. Stable syntax is used directly, without needing `--enable-preview`.

## 1. Map of improvements that remain useful

| Improvement | Milestone in Java 14 | Modern status / usage | Practical value |
| --- | --- | --- | --- |
| Switch expressions — JEP 361 | Became a permanent feature (previewed in 12/13) | Used directly since Java 14 | Return values from `switch`, fewer `fall-through` bugs |
| Records — JEP 359 → 395 | First preview in Java 14 | Permanent since Java 16 | Concise data types for DTOs, results, and value objects |
| Pattern matching for `instanceof` — JEP 305 → 394 | First preview in Java 14 | Permanent since Java 16 | Type checking and variable binding in a single expression |
| Text blocks — JEP 368 → 378 | Second preview in Java 14 (introduced in 13) | Permanent since Java 15 | Readable multi-line SQL, JSON, and text |
| Helpful NullPointerExceptions — JEP 358 | Added `null` diagnostics in Java 14 | Enabled by default in standard modern JDK configurations | Pinpoints which exact reference was `null` |
| JFR Event Streaming — JEP 349 | Streaming JFR event consumption API introduced in Java 14 | `jdk.jfr.consumer.RecordingStream` remains supported | Monitor running JVMs, analyze performance |
| `jpackage` — JEP 343 → 392 | Incubator tool in Java 14 | Standard tool since Java 16 | Create application images/installers with a bundled Java runtime |
| G1 NUMA awareness — JEP 345 | Improved memory allocation on NUMA machines | JVM optimization still useful in suitable environments | Can improve locality; requires benchmarking |
| ZGC on macOS/Windows — JEP 364/365 | Expanded platform support for ZGC | ZGC continues to evolve and is supported on applicable platforms | GC choice when low latency is a priority |
| NVM mapped byte buffers — JEP 352 | Added memory-mapping modes for non-volatile memory | `jdk.nio.mapmode.ExtendedMapMode` remains in modern JDKs | Specialized cases with NVM hardware/memory |
| Foreign-Memory Access — JEP 370 → 454 | Started as an incubator API in Java 14 | Redesigned and finalized as the FFM API in Java 22 | Work with off-heap memory and native code |

Key point to remember: **"present in Java 14" does not mean "permanent in Java 14"**. For example, the `record` and `instanceof` pattern code in this article runs using the permanent syntax of Java 16+, while text blocks use the permanent syntax of Java 15+.

## 2. Switch expressions: writing branching logic that produces a result

Previously, developers often had to declare a variable, assign it in each `case` branch, and remember to write `break`. Since Java 14, `switch` can be an **expression that returns a value**. The `case ... ->` form does not automatically fall through to the next branch; a branch with multiple statements uses a `{ ... }` block and `yield` to return a result.

**File `SwitchDemo.java` (Java 17+):**

```java
public class SwitchDemo {
    static String delivery(int days) {
        return switch (days) {
            case 0 -> "Express";
            case 1, 2 -> "Fast";
            default -> {
                if (days < 0) {
                    yield "Invalid";
                }
                yield "Standard";
            }
        };
    }

    public static void main(String[] args) {
        System.out.println(delivery(2));
        System.out.println(delivery(4));
        System.out.println(delivery(-1));
    }
}
```

Run:

```bash
javac -encoding UTF-8 SwitchDemo.java
java SwitchDemo
```

Output:

```text
Fast
Standard
Invalid
```

**Mechanics and rules:**

- `return switch (...) { ... };` receives the value of the selected branch; `yield` terminates the expression branch and returns a value, whereas `return` exits the enclosing method.
- Arrow-form branches have no `fall-through`. The traditional `case X:` form still exists but requires careful `break` handling; do not mix the two label forms in the same `switch` block.
- A `switch` **expression** must cover all possible values, usually with `default`. For enums, once all constants are listed, `default` may not be needed.
- Java 14 did not introduce pattern matching in `switch`. Capabilities such as `case null` or type patterns in `switch` belong to newer versions; do not conflate them with the history of JEP 361.

**When to use:** mapping states to labels, selecting rules, or converting type codes to values. For overly long processing or logic with many side effects, extracting the logic into a separate method improves readability.

## 3. Records: declaring value-carrying data types

`record` was first previewed in Java 14 and became a standard feature in **Java 16**. It generates a class with data components (*record components*), a canonical constructor, accessors, `equals`, `hashCode`, and `toString` suited for representing data. Accessors take the component's name, such as `sku()`, rather than `getSku()` by default.

**File `RecordDemo.java` (Java 17+):**

```java
record Product(String sku, int quantity) {
    Product {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU must not be blank");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("Quantity must be nonnegative");
        }
    }
}

public class RecordDemo {
    public static void main(String[] args) {
        Product p = new Product("P-01", 3);
        System.out.println(p.sku());
        System.out.println(p.quantity());
        System.out.println(p);
        System.out.println(p.equals(new Product("P-01", 3)));
    }
}
```

Run:

```bash
javac -encoding UTF-8 RecordDemo.java
java RecordDemo
```

Output:

```text
P-01
3
Product[sku=P-01, quantity=3]
true
```

In the *compact canonical constructor* `Product { ... }`, we validate the input data; the compiler handles assigning the components after the constructor body. A record can have methods and implement interfaces; the record type itself is `final` and cannot extend an arbitrary class.

**Important limitation: "shallowly immutable", not deeply immutable.** Component fields are `private final`, but if a component points to a mutable `List` or array, the referenced object can still be modified. If deep immutability is needed, make defensive copies—for example `List.copyOf(items)`—and consider the inner elements as well. Records fit DTOs, return data, and keys with value semantics; they do not automatically replace every entity with a lifecycle and mutable state.

## 4. Pattern matching for instanceof: safe type checking and variable usage

Java 14 introduced `instanceof` with a *type pattern* in preview; since **Java 16** it can be used permanently. It combines the type check and the cast, avoiding boilerplate such as `if (o instanceof String) { String s = (String) o; ... }`.

**File `PatternDemo.java` (Java 17+):**

```java
public class PatternDemo {
    static String readable(Object value) {
        if (value instanceof String text && !text.isBlank()) {
            return text.trim();
        }
        return "invalid";
    }

    public static void main(String[] args) {
        System.out.println(readable("  Java  "));
        System.out.println(readable(123));
        System.out.println(readable(null));
    }
}
```

Run:

```bash
javac -encoding UTF-8 PatternDemo.java
java PatternDemo
```

Output:

```text
Java
invalid
invalid
```

The variable `text` is only in scope where the compiler has proven that the type check succeeded (*flow scoping*). Using `&&` as above is valid because the right-hand operand is evaluated only when the left-hand expression is true. You cannot arbitrarily replace `&&` with `||` and reference `text` on the right-hand side. `null instanceof String` is always `false`, so the example does not throw `NullPointerException`.

**When to use:** inspecting data from generic APIs, classifying objects, or handling simple polymorphism. For complex type hierarchies, consider designing interfaces/sealed classes and the pattern matching features of newer Java versions instead of stacking hard-to-maintain `if` statements.

## 5. Text blocks: multi-line strings that stay readable

Text blocks appeared in preview in Java 13, were refined in a second preview in Java 14, and became permanent in **Java 15**. Three double quotes `"""` create a multi-line literal; content begins on the line following the opening delimiter. The compiler strips common indentation so source code can stay neatly indented while producing the intended string.

**File `TextBlockDemo.java` (Java 17+):**

```java
public class TextBlockDemo {
    public static void main(String[] args) {
        String sql = """
                SELECT id, name
                FROM users
                WHERE active = true
                """;
        System.out.print(sql);
    }
}
```

Run:

```bash
javac -encoding UTF-8 TextBlockDemo.java
java TextBlockDemo
```

Output (with a trailing newline after the last line):

```text
SELECT id, name
FROM users
WHERE active = true
```

Text blocks are useful for static SQL queries, JSON templates, HTML, and multi-line messages. They do **not** automatically escape input data or prevent SQL injection: for user-supplied parameters, still use `PreparedStatement` and `?` placeholders. Pay attention to leading/trailing whitespace and the trailing newline; if comparing strings or signing data, verify the exact resulting value. From the permanent release onward, escapes such as `\s` can be used to represent a space explicitly when genuinely needed.

## 6. Helpful NullPointerExceptions: diagnosing the exact null link

Since Java 14, JEP 358 adds bytecode analysis when the JVM itself throws a `NullPointerException`, in order to clearly describe the failing operation and which reference was `null`. The `-XX:+ShowCodeDetailsInExceptionMessages` option is enabled by default in standard modern JDKs (it was not enabled by default when Java 14 first shipped).

**File `NullDemo.java` (Java 17+):**

```java
public class NullDemo {
    static class Address {
        String city;
    }

    static class Customer {
        Address address;
    }

    public static void main(String[] args) {
        Customer customer = new Customer();
        System.out.println(customer.address.city.length());
    }
}
```

```bash
javac -g -encoding UTF-8 NullDemo.java
java NullDemo
```

The program intentionally terminates with a `NullPointerException` because `customer.address` was not assigned. A modern JVM message typically indicates that `city` cannot be accessed because `address` is `null`. **Do not treat the exact stack trace text as fixed output**: displayed variable names and line positions depend on bytecode, debug information, and the JDK build.

Notes:

- It only explains cases where the JVM has enough information to analyze; a `new NullPointerException("...")` explicitly constructed by the application is not rewritten by the JVM into a dereference-chain description.
- This feature helps locate the cause; it **does not replace** input validation, `Objects.requireNonNull`, clear API design, or proper error handling.
- When logging, consider whether error messages and stack traces contain internal details that should not appear in responses sent to end users.

## 7. JFR Event Streaming: monitoring a running application

JDK Flight Recorder (JFR) existed before Java 14, but **JEP 349 in Java 14** added streaming event consumption via `jdk.jfr.consumer`. `RecordingStream` can enable desired event types, register callbacks, and run asynchronously; this data is useful for observing GC, CPU, memory allocation, and real-world JVM behavior.

**File `JfrStreamDemo.java` (Java 17+):**

```java
import java.time.Duration;
import jdk.jfr.consumer.RecordingStream;

public class JfrStreamDemo {
    public static void main(String[] args) throws InterruptedException {
        try (RecordingStream stream = new RecordingStream()) {
            stream.enable("jdk.CPULoad")
                  .withPeriod(Duration.ofSeconds(1));
            stream.onEvent("jdk.CPULoad", event -> {
                double userCpu = event.getFloat("jvmUser") * 100.0;
                System.out.printf("JVM user CPU: %.1f%%%n", userCpu);
            });

            stream.startAsync();
            Thread.sleep(3_500);
        }
    }
}
```

```bash
javac JfrStreamDemo.java
java JfrStreamDemo
```

One or more lines like `JVM user CPU: 0.5%` may appear, but **the number of events and CPU percentages are not fixed**; they depend on the runtime environment. `try`-with-resources closes the stream upon completion. In a real application, define the event types, frequency, thresholds, collection overhead, and how the stream is stopped; avoid enabling all events with overly heavy configurations in production.

**Distinction:** JFR records/streams performance events; it is not a business logging system or a complete replacement for metrics/tracing tools. A `RecordingStream` can supplement diagnostics alongside existing monitoring systems.

## 8. jpackage: packaging Java applications for distribution

`jpackage` first appeared in JDK 14 as an incubator tool and became a standard tool in **JDK 16**. It creates an **application image** bundled with the required Java runtime; on suitable platforms, it can produce installers such as `msi`/`exe`, `dmg`/`pkg`, or `deb`/`rpm`.

Small app example; **file `HelloApp.java`**:

```java
public class HelloApp {
    public static void main(String[] args) {
        System.out.println("Hello from jpackage!");
    }
}
```

Using JDK 17+ with `jpackage`:

```bash
javac HelloApp.java
mkdir app-input
jar --create --file app-input/hello.jar --main-class HelloApp HelloApp.class
java -jar app-input/hello.jar
jpackage --type app-image --name HelloApp --input app-input --main-jar hello.jar --main-class HelloApp --dest dist
```

The `java -jar` command prints exactly:

```text
Hello from jpackage!
```

The `jpackage` command creates an application image directory inside `dist`; the launcher's location and name depend on the operating system. Run the launcher inside the image to verify the packaged application. You can run `jpackage --help` to see the package types supported on the current machine.

**Deployment limitations:** packages must be built on the target operating system (there is no arbitrary cross-build mechanism across Windows/macOS/Linux); installers typically require native tools and an appropriate code-signing workflow. Because the image includes a runtime, its size differs from a plain JAR. This is a good fit for desktop/CLI apps needing standalone distribution, not mandatory for every backend service.

## 9. JVM and memory enhancements for specialized scenarios

### 9.1. NUMA-aware G1 GC (JEP 345)

On machines with multiple **Non-Uniform Memory Access (NUMA)** nodes, memory access cost depends on CPU location and RAM region. Starting in Java 14, G1 improved object distribution/allocation to increase *memory locality*. The `-XX:+UseNUMA` option enables the related heuristic on supported JDK builds and operating systems.

Practical application: multi-socket/NUMA servers running sufficiently large workloads with throughput or latency benchmarks. Do not enable the flag just because an article mentions it: on laptops, small containers, or non-NUMA systems, the benefit may be negligible. Compare under the same load, observing GC logs, throughput, and percentile latency.

### 9.2. ZGC expanded to more platforms (JEP 364/365)

Java 14 brought ZGC to macOS and Windows, in an experimental state at the time. In modern JDKs, ZGC continues to be a garbage collection choice aimed at low latency. The lasting value is **the ability to consider ZGC across multiple operating systems**, though its features, defaults, and configuration flags have evolved over multiple releases. Check the documentation for the exact **JDK version in use**, real workloads, and vendor support; do not reuse Java 14-era "experimental" flags verbatim.

### 9.3. Non-volatile memory mapping via NVM (JEP 352)

JDK 14 added `jdk.nio.mapmode.ExtendedMapMode.READ_ONLY_SYNC` and `READ_WRITE_SYNC` so `FileChannel.map` can work with *non-volatile* memory regions on supported systems. This API still appears in modern JDK documentation, but it **depends on hardware, filesystem, and operating system**. The following example is only an **integration snippet**, assuming a suitable `FileChannel channel` and a sufficiently large mapped file:

```java
import java.nio.MappedByteBuffer;
import jdk.nio.mapmode.ExtendedMapMode;

// Inside a method where channel is opened with read/write permissions:
MappedByteBuffer buffer =
        channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, length);
buffer.putInt(0, 42);
buffer.force();
```

Do not apply this snippet as a general-purpose speedup trick. `READ_WRITE_SYNC` can throw `UnsupportedOperationException` when the environment does not support it; ensuring data durability still requires understanding hardware constraints and write protocols. For regular I/O, prefer `Files`, `FileChannel`, or storage technologies suited to your needs.

### 9.4. From the Foreign-Memory Access incubator to the permanent FFM API

Java 14 had JEP 370, an experimental incubator API for accessing memory outside the Java heap. **The Java 14-era API is no longer the approach to learn**: the series of incubations was subsequently redesigned and culminated in the **Foreign Function & Memory (FFM) API — JEP 454, permanent since Java 22**, in the `java.lang.foreign` package.

**File `MemoryDemo.java` (requires JDK 22+):**

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class MemoryDemo {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment memory = arena.allocate(ValueLayout.JAVA_INT);
            memory.set(ValueLayout.JAVA_INT, 0, 2026);
            System.out.println(memory.get(ValueLayout.JAVA_INT, 0));
        }
    }
}
```

```bash
javac MemoryDemo.java
java MemoryDemo
```

Output:

```text
2026
```

`Arena` manages the lifetime of the memory region and `MemorySegment` provides checked access. This is useful when interacting with native libraries, working with off-heap memory, or processing binary data at high performance. The code above only allocates and reads/writes a native memory segment; it **does not call any C function** and does not require additional native-access permissions just to run this example. When integrating a real native linker, apply the security rules and configuration of the current JDK.

## 10. Choosing the right feature in a project

| Need | Preferred choice |
| --- | --- |
| Function mapping a state/enum to a single value | `switch` expression |
| DTO, search result, simple command/query object | `record` with validation and defensive handling of mutable data |
| Handling an object of unknown type | `instanceof` pattern + validity check |
| Multi-line SQL/JSON/HTML template strings | Text block; SQL with external data remains parameterized |
| Identifying the source of a `NullPointerException` | JVM diagnostics + stack trace; fix invariants/validation |
| Investigating CPU, GC, latency in the JVM | JFR streaming and appropriate observability tools |
| Distributing desktop/CLI apps to users without a JDK | `jpackage` |
| Optimizing on NUMA machines or specific GC latency requirements | Benchmark G1/NUMA, consider ZGC |
| NVM hardware or high-performance off-heap/native access | `ExtendedMapMode` or FFM according to actual needs and platform |

### Common mistakes to avoid

1. **Confusing preview with permanent features:** records and `instanceof` patterns only became stable in Java 16; text blocks in Java 15. Compile with the corresponding JDK rather than relying on Java 14 preview syntax.
2. **Writing an incomplete `switch`:** a `switch` expression must cover all valid values; multi-statement blocks use `yield`, not `break value` from the older preview syntax.
3. **Assuming records are deeply immutable:** a record does not freeze objects/lists stored in its components. Create copies when data must be immutable.
4. **Assuming text blocks automatically make SQL safe:** multi-line text is still just a string; statements with inputs must be parameterized.
5. **Depending on exact output from JVM diagnostics/JFR:** NPE details and runtime events depend on bytecode, JDK, and load; assert only on truly stable parts.
6. **Bringing old incubator APIs into new code:** do not use `jdk.incubator.foreign` or Java 14 incubator-style `jpackage` setups in modern projects; choose `java.lang.foreign` (Java 22+) and standard `jpackage`.
7. **Enabling GC/memory tuning without evidence:** NUMA, ZGC, and NVM require specific environmental conditions and measurements. Do not turn specialized optimizations into project-wide defaults.
8. **Running Java 14 as a long-term runtime:** Java 14 was a short-term release whose standard support lifecycle has ended; use a JDK that still receives security updates and a validated configuration for your application.

## 11. Self-check exercises

1. Write a `switch` expression that converts `enum OrderStatus { NEW, PAID, SHIPPED }` to a message without using `break`. Try adding an enum constant to observe the impact on branch exhaustiveness.
2. Create `record Coordinate(int x, int y)` and verify equality between two instances. Then try a record containing a `List<String>` to see the difference between shallow immutability and deep immutability.
3. Create a method accepting an `Object`; call `length()` only if it is a non-empty `String`, using pattern `instanceof` and `&&`.
4. Convert a multi-line SQL string concatenated with `+` into a text block, and use `PreparedStatement` to pass a username parameter.
5. Run `JfrStreamDemo` on two different machines/loads and explain why the number of lines and CPU percentages differ.
6. Use `jpackage --type app-image` to package `HelloApp` and verify the launcher runs without invoking the `java` command separately. (Advanced, JDK 22+: change the value written to `MemorySegment` and try accessing it after `Arena` closes to understand memory lifetime.)

## 12. Official reference documentation

- Oracle, **Java Language Changes by Release** — standardization history of `switch`, records, `instanceof`, and text blocks: https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html
- Oracle, **Significant Changes in JDK 14** — JFR streaming, Helpful NPE, G1 NUMA, NVM, preview/incubator: https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-14.html
- Oracle, **Significant Changes in JDK 16** — permanent records, pattern `instanceof`, and `jpackage`: https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-16.html
- Oracle, **The java Command** — `ShowCodeDetailsInExceptionMessages` option on modern JDKs: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- Oracle, **RecordingStream API** — JFR event streaming: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html
- Oracle, **The jpackage Command** — modern packaging tool: https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html
- Oracle, **ExtendedMapMode API** — NVM mapping modes available since Java 14: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- OpenJDK JEPs: `361` (switch), `358` (Helpful NPE), `349` (JFR streaming), `359/395` (records), `305/394` (instanceof), `368/378` (text blocks), `343/392` (jpackage), `345` (G1 NUMA), `352` (NVM), `370/454` (FFM). Index: https://openjdk.org/jeps/0

**Rule of thumb:** learn features according to their **current permanent release**, use them when solving a concrete problem, and verify compatibility with the compiler, tests, and documentation of the JDK actually deployed.