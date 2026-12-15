# Stable Java 16 Features That Remain Useful in Modern Java

> **Chapter:** Java 16 Overview  
> **Scope:** Improvements introduced or finalized in Java 16 that remain valuable when writing applications on modern JDKs. This lesson prioritizes stable APIs and usage patterns; features that were only experimental in Java 16 are clearly distinguished.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why `record` and pattern matching for `instanceof` make Java code clearer.
2. Choose appropriately among `Stream.toList()`, collectors, and `Stream.mapMulti()` based on output requirements.
3. Understand the role of `jpackage` in application distribution and how it relates to `jlink`.
4. Recognize the impact of strong encapsulation of JDK internals, along with several notable JVM improvements.
5. Distinguish features that became stable in Java 16 from features that were only *preview* or *incubator* at that time.

## 1. Java 16's Place in the Modern Java Ecosystem

Java 16 was released in March 2021 and is **not a Long-Term Support (LTS) release**. When starting a new project, you should choose a JDK still supported by a vendor under your organization's policy, such as Java 21 or Java 25, and take advantage of the stable features that have been available since Java 16. You do not need to run your application on Java 16 just to use the features covered in this lesson.

The most useful changes can be grouped into three areas (spanning six entries in the summary table below):

| Group | Improvement | Practical Significance |
| --- | --- | --- |
| Data modeling | **Records** — JEP 395 | Concisely declare data-carrier objects with value semantics |
| Type-checking syntax | **Pattern Matching for `instanceof`** — JEP 394 | Combine a type check with the declaration of a cast variable |
| Data processing | **`Stream.toList()` and `Stream.mapMulti()`** | Collect results and transform streams more clearly |
| Software distribution | **`jpackage`** — JEP 392 | Create distributable application packages for each operating system |
| System integration | **Unix-Domain Socket Channels** — JEP 380 | Communicate between processes on the same machine via local sockets, where supported by the platform |
| JDK/JVM platform | **Strong encapsulation of JDK internals** — JEP 396; **Elastic Metaspace** — JEP 387; **ZGC** improvements — JEP 376 | Improve dependency resilience, memory management, and GC pauses under certain workloads |

The features above vary in how broadly they apply. For typical business applications, learn `record`, `instanceof`, `Stream`, and the principle of avoiding JDK internal APIs first.

## 2. `record`: Modeling Data with Less Code

### 2.1. The Problem `record` Solves

A class whose sole purpose is to carry data typically needs a constructor, `private final` fields, accessors, `equals()`, `hashCode()`, and `toString()`. Writing all of that boilerplate by hand is both tedious and error-prone—it is easy to miss a component when updating the model.

Java 16 finalized **records** (JEP 395). With the declaration:

```java
record CustomerId(String value) {}
```

the compiler automatically generates a canonical constructor, fields corresponding to the declared components, a `value()` accessor, `equals()`, `hashCode()`, and `toString()`. Two records of the same type with equal components are equal according to `equals()`.

> `record` is well suited for **structured data with value semantics**: DTOs, query results, commands, events, and objects passed between layers. It is not automatically suitable for every entity that has a lifecycle, mutable identity, or framework proxy requirements.

### 2.2. Compact Constructors, Validation, and Derived Methods

The following example is a complete program that can be saved as `Demo.java` and run on JDK 16 or later:

```java
import java.math.BigDecimal;
import java.util.Objects;

public class Demo {
    record OrderLine(String sku, int quantity, BigDecimal unitPrice) {
        OrderLine {
            sku = Objects.requireNonNull(sku, "sku").strip();
            unitPrice = Objects.requireNonNull(unitPrice, "unitPrice");

            if (sku.isEmpty() || quantity <= 0 || unitPrice.signum() < 0) {
                throw new IllegalArgumentException("Invalid order line");
            }
        }

        BigDecimal subtotal() {
            return unitPrice.multiply(BigDecimal.valueOf(quantity));
        }
    }

    public static void main(String[] args) {
        OrderLine line = new OrderLine("  BOOK-01  ", 2, new BigDecimal("19.50"));
        System.out.println(line.sku());       // BOOK-01
        System.out.println(line.quantity());  // 2
        System.out.println(line.subtotal());  // 39.00
    }
}
```

Key points to understand:

- `OrderLine { ... }` is a **compact canonical constructor**: the right place to validate or normalize parameters; the compiler assigns the component parameters to the fields after the constructor body runs.
- Record accessors follow the form `line.sku()`, **not** `line.getSku()`.
- You can declare business methods, static methods, implement interfaces, and add validation. A record cannot extend an arbitrary class or declare additional instance fields beyond its record components.
- Component fields are `final`, but **a record is only shallowly immutable**. If a component references a `List` or a mutable object, the underlying data can still be modified.

When you need to protect a collection component, make a defensive copy:

```java
import java.util.List;
import java.util.Objects;

record Invoice(String id, List<String> items) {
    Invoice {
        Objects.requireNonNull(id, "id");
        items = List.copyOf(Objects.requireNonNull(items, "items"));
    }
}
```

`List.copyOf()` creates a list that cannot be modified through the list API; if the elements themselves are mutable objects, you still need to consider element-level immutability. Do not treat `record` as an automatic guarantee of thread safety.

### 2.3. When Should You Use—or Avoid—a Record?

| Good Fit | Consider a Regular Class Instead |
| --- | --- |
| REST API DTOs, report data, immutable configuration | Objects that need to mutate state across multiple steps |
| The result of an operation: `Result(code, message)` | ORM entities requiring a no-arg constructor, proxies, or custom lifecycle management |
| Composite keys, events, data transferred between layers | Types that must extend a specific superclass |

## 3. Pattern Matching for `instanceof`: Safe Type Checking and Variable Binding

Previously, after checking a type with `instanceof`, developers usually had to cast explicitly:

```java
if (value instanceof String) {
    String text = (String) value;
    System.out.println(text.length());
}
```

Starting in Java 16, **pattern matching for `instanceof`** is a finalized feature (JEP 394):

```java
if (value instanceof String text) {
    System.out.println(text.length());
}
```

The variable `text` exists only within the scope where the compiler determines the type check has succeeded (*flow scoping*). This reduces repetitive casts and prevents using the variable when its type has not been established.

### 3.1. Combining with Conditions and Early Returns

```java
public class PatternDemo {
    static void showCode(Object value) {
        if (!(value instanceof String code)) {
            System.out.println("Expected a string");
            return;
        }

        // code is guaranteed to be a String here.
        if (!code.isBlank()) {
            System.out.println(code.strip());
        }
    }

    static boolean isValidName(Object value) {
        return value instanceof String name && !name.isBlank();
    }
}
```

Notes:

- When `value == null`, `instanceof String name` evaluates to `false`.
- With the `&&` operator, the right-hand condition is evaluated only when the type check has succeeded, so the pattern variable can be used there.
- Do not assume a pattern variable is in scope in every branch, especially when combining with `||` or when control flow does not guarantee the check succeeded.
- The feature discussed here is pattern matching for **`instanceof`**. Pattern matching for `switch` followed its own standardization path in later Java releases; do not describe it as a stable Java 16 feature.

### 3.2. Suitable Use Cases

Choose `instanceof` pattern matching when handling input from `Object`-typed APIs, plugin systems, heterogeneous data, or branching over a few explicit types. If you find yourself chaining many long type checks in sequence, revisit the design: sometimes polymorphism via an interface or a categorized data model is cleaner.

## 4. Two Practical Additions to the Stream API

### 4.1. `Stream.toList()`: Producing Readable Result Lists

Java 16 added the terminal operation `Stream.toList()`:

```java
import java.util.List;
import java.util.ArrayList;

public class StreamToListDemo {
    public static void main(String[] args) {
        List<String> names = List.of("an", "binh", "chi")
                .stream()
                .map(String::toUpperCase)
                .toList();

        System.out.println(names); // [AN, BINH, CHI]

        // names.add("DUNG"); // UnsupportedOperationException
        List<String> editable = new ArrayList<>(names);
        editable.add("DUNG");
    }
}
```

**Important rule:** the list returned by `Stream.toList()` is **unmodifiable with respect to add, remove, and replace operations**. Do not write code that relies on a specific `List` implementation class or assumes the returned list is mutable.

| Ways to Create a List | Mutability Guarantee | Notes |
| --- | --- | --- |
| `stream.toList()` (Java 16+) | **Unmodifiable** | Concise when you only need a read-only result |
| `stream.collect(Collectors.toList())` | **No guarantee** on mutability or concrete type | Do not rely on the implementation commonly returning an `ArrayList` |
| `stream.collect(Collectors.toUnmodifiableList())` | **Unmodifiable** | Rejects `null` elements |
| `new ArrayList<>(stream.toList())` | **Mutable** | Clearly expresses intent to create a copy for updates |

Do not confuse `toList()` with `List.of(...)` or `List.copyOf(...)`: each API has its own contract regarding `null` handling and data copying. When designing a stream pipeline, it is best to be explicit about whether the input can contain `null`.

### 4.2. `Stream.mapMulti()`: Mapping Each Element to 0, 1, or Many Elements

`mapMulti()` has also been available since Java 16. It is useful when you want to emit a variable number of output elements for each input without creating an intermediate `Stream` per input element.

```java
import java.util.List;

public class MapMultiDemo {
    record Order(String code, List<Integer> itemIds) {}

    public static void main(String[] args) {
        List<Order> orders = List.of(
                new Order("A", List.of(10, -1, 20)),
                new Order("B", List.of(30))
        );

        List<Integer> validIds = orders.stream()
                .<Integer>mapMulti((order, downstream) -> {
                    for (int id : order.itemIds()) {
                        if (id > 0) {
                            downstream.accept(id);
                        }
                    }
                })
                .toList();

        System.out.println(validIds); // [10, 20, 30]
    }
}
```

Here, each `Order` can produce multiple valid IDs; `downstream.accept(...)` emits each ID into the resulting stream. The `<Integer>mapMulti` type witness helps the compiler infer the output type explicitly when needed.

How to choose:

- Use `map(...)` when **one** input always produces **one** output.
- Use `filter(...)` when you only want to keep or discard individual elements.
- Use `flatMap(...)` when you already have or naturally express the output for each input as a `Stream`.
- Use `mapMulti(...)` when the logic emits **zero to many** elements via a callback; it can avoid allocating many small streams, though you should not assume it is always faster than `flatMap` in every case.

## 5. `jpackage`: Packaging Desktop Applications for Distribution

`jpackage` was standardized in Java 16 (JEP 392). This tool packages a Java application into an **application image** or an OS-specific installer package, bundled with the required runtime so end users do not need to configure a separate JDK themselves.

Suppose you have built `dist/salesdesk.jar` containing the main class `com.example.Main`. From a machine with a JDK that supports `jpackage`, run:

```bash
jpackage --type app-image --name SalesDesk --input dist --main-jar salesdesk.jar --main-class com.example.Main --dest build
```

This command creates an application directory for the **operating system currently running the command**. When you need an installer, choose a format supported by the platform and the packaging tools available on the build machine, such as `msi` on Windows, `dmg`/`pkg` on macOS, or `deb`/`rpm` on Linux. Some formats require OS-level tools, code-signing setup, or additional build components.

**Do not treat `jpackage` as a cross-platform build tool from a single machine.** To distribute for Windows, macOS, and Linux, you typically need build and test pipelines on each target platform.

### How Does `jlink` Support `jpackage`?

`jlink` has been available **since Java 9**—it is not a new Java 16 feature. It creates a custom runtime image from JDK modules. `jpackage` can package an application together with a runtime; when you need to build the runtime explicitly, you can combine both tools:

```bash
jlink --add-modules java.base,java.logging --output build/runtime --strip-debug --no-header-files --no-man-pages
```

The module list above is **only an example** and is not automatically sufficient for every application. Analyze dependencies with `jdeps`, check reflection usage, service providers, and native libraries, and test the application using the custom runtime. A missing module may only surface as an error when a rarely used feature runs.

**Suitable use cases:** internal GUI tools, installers for staff, and desktop software that needs a consistent installation experience. For services running in containers or on servers, `jpackage` is usually not the primary packaging step; container image builds and runtime management are a better fit.

## 6. The JDK Increasingly Encapsulates Internal APIs

JEP 396 changed Java 16's default to **strongly encapsulate internal JDK components**, restricting libraries and applications from accessing classes and members outside the public API. Java 17 tightened this further under JEP 403.

A common error when upgrading JDKs is an older library attempting to use reflection to open non-public members in `java.base`; the program can fail with `InaccessibleObjectException`. This is usually a sign of **depending on internal mechanisms**, not a syntax error in `record` or `Stream`.

Sustainable remediation:

1. Upgrade libraries to versions compatible with the target JDK; prefer standard Java APIs.
2. Scan static dependencies with `jdeps --jdk-internals <jar-file>` to detect references to JDK internal APIs.
3. Run integration tests because static analysis cannot detect all reflection-based access.
4. Only during a temporary transition should you consider narrowly scoped package-opening flags such as `--add-opens`, paired with a plan to remove that dependency.

Do not rely on `--illegal-access` as a long-term fix: it was a transitional mechanism and is no longer an effective solution on modern JDKs.

## 7. Other Notable Platform Improvements

### 7.1. Elastic Metaspace (JEP 387)

Metaspace stores metadata for classes loaded by the JVM. Starting in Java 16, Metaspace memory allocation and reclamation were improved to **return committed memory more effectively when appropriate**, which is helpful for services that frequently load and unload classes, applications using many class loaders, or memory-constrained environments.

This is a **JVM-level** improvement: applications usually do not need code changes to benefit from it. Actual memory savings depend on class-loading workload, configuration, and whether class loaders can be reclaimed; do not promise a fixed memory reduction.

### 7.2. ZGC Concurrent Thread-Stack Processing (JEP 376)

Java 16 continued improving ZGC by moving more thread-stack processing work into concurrent phases, reducing the work done during certain application pauses. This is **one step in ZGC's evolution**; it does not mean every service should switch to ZGC or that every GC cycle has zero latency.

When choosing a collector on a modern JDK, measure pause times, throughput, and memory usage under realistic workloads. Do not blindly copy Java 16 tuning flags or performance assumptions to a newer JDK without re-verifying them.

### 7.3. Unix-Domain Sockets (JEP 380)

Java 16 provides a standard API for same-host socket channels via `StandardProtocolFamily.UNIX` and `UnixDomainSocketAddress`. It is suitable for local inter-process communication when the runtime environment supports this socket family.

```java
import java.net.StandardProtocolFamily;
import java.net.UnixDomainSocketAddress;
import java.nio.channels.SocketChannel;
import java.nio.file.Path;

public class LocalSocketClient {
    public static void main(String[] args) throws Exception {
        var address = UnixDomainSocketAddress.of(Path.of("/tmp/app.sock"));
        try (var channel = SocketChannel.open(StandardProtocolFamily.UNIX)) {
            channel.connect(address); // Requires a server listening at this address.
            // Read/write data through the channel.
        }
    }
}
```

Paths, permissions, and support levels depend on the operating system; for example, `/tmp/app.sock` fits Unix-like environments and succeeds only when a server is listening there. This API is not a default replacement for HTTP or TCP across different hosts.

## 8. Do Not Confuse Official Features with Experimental Features in Java 16

Java 16 also included several technologies that were **not yet stable APIs or syntax** at the time. They may have changed, been standardized in another version, or been replaced; therefore, do not learn Java 16 experimental syntax as current recommended practice.

| Topic Seen in Java 16 | Status in Java 16 | Practical Way to Learn |
| --- | --- | --- |
| `record` | **Final** | Learn and use immediately on modern JDKs |
| Pattern matching for `instanceof` | **Final** | Learn and use immediately |
| Sealed classes | **Second preview** | If needed, learn the **final syntax from Java 17** onward |
| Vector API | **Incubator** | Check the API and status in your **target JDK**; do not copy Java 16 incubator examples verbatim |
| Foreign-Memory Access / Foreign Linker API | **Incubator** | Learn the finalized Foreign Function & Memory API in **Java 22+** when native access is needed |

Another common point of confusion: **pattern matching for `switch` is not an official Java 16 feature**. If your problem calls for enhanced `switch`, learn the standardized version in newer JDKs matching your target compatibility level.

## 9. Combined Example: Receiving, Filtering, and Producing a Read-Only Result

The following snippet combines three key improvements in one task: accepting a list with mixed data types, keeping valid order lines, and producing a result list:

```java
import java.util.List;

public class ModernJava16Features {
    record Line(String sku, int quantity) {}

    static List<Line> validLines(List<?> rawValues) {
        return rawValues.stream()
                .<Line>mapMulti((value, downstream) -> {
                    if (value instanceof Line line && line.quantity() > 0) {
                        downstream.accept(line);
                    }
                })
                .toList();
    }

    public static void main(String[] args) {
        List<?> input = List.of(
                new Line("A", 2), "not a line",
                new Line("B", 0), new Line("C", 5)
        );

        List<Line> result = validLines(input);
        System.out.println(result);
        // [Line[sku=A, quantity=2], Line[sku=C, quantity=5]]
    }
}
```

**Analysis:** `Line` represents structured data; `instanceof Line line` checks the type and binds the variable; `mapMulti` emits only elements meeting the condition; and `toList()` returns an unmodifiable result list. In real applications, strongly typed input data is usually better than `List<?>`; here the mixed type is used only to illustrate pattern matching.

## 10. Rules for Choosing Tools in a Project

| Need | Tool to Consider | What to Remember |
| --- | --- | --- |
| Represent small, mostly immutable data records | `record` | Shallowly immutable; defensively copy mutable components |
| Check and use a value by its runtime type | `instanceof` pattern | Watch variable scope and `null` handling |
| Collect stream results for reading | `Stream.toList()` | Do not mutate the resulting list |
| Emit multiple outputs per input | `mapMulti()` or `flatMap()` | Prefer clear expression; benchmark when needed |
| Distribute a desktop application | `jpackage` | Build on each target OS and test the bundled runtime |
| Migrate an older app to a newer JDK | Standard APIs + library upgrades + `jdeps` | Gradually eliminate dependencies on internal APIs |
| Tune memory or GC | Monitor with measurement tools | Do not draw conclusions solely from JEP names or legacy flags |

### Self-Practice Exercises

1. **Record:** Create `record Product(String code, int stock)`. Use a compact constructor to reject blank `code` and `stock < 0`. Test comparing two instances with identical values using `equals()`.
2. **Pattern matching:** Write `describe(Object input)`: for non-blank `String`, return its length; for non-negative `Integer`, return its value; otherwise return an invalid-data message. Do not use manual casting.
3. **Stream:** From `List<List<Integer>>`, produce a list of positive integers using `mapMulti` and `toList()`. Try calling `add` on the result and explain the error; then create a mutable `ArrayList`.
4. **Operations:** Pick an older application, check whether its libraries reference JDK internal APIs, and outline a plan to upgrade the libraries or replace the APIs. If it is a desktop application, describe the `jpackage` command for the deployment OS.

### Self-Check Questions

- Why does a `record` have `final` fields yet still not guarantee deep immutability?
- Why is `stream.collect(Collectors.toList())` unreliable if code strictly requires a mutable list?
- In `value instanceof String s && !s.isBlank()`, what guarantees `s` can be used on the right-hand side?
- At which stage of application distribution do `jlink` and `jpackage` differ?
- When a library uses reflection on an internal JDK member and fails on a newer JDK, what is the long-term solution?

## Official References

- [JEP 395 — Records](https://openjdk.org/jeps/395)
- [JEP 394 — Pattern Matching for instanceof](https://openjdk.org/jeps/394)
- [Java SE 16 — Stream API](https://docs.oracle.com/en/java/javase/16/docs/api/java.base/java/util/stream/Stream.html) (`toList()` and `mapMulti()` methods)
- [JEP 392 — Packaging Tool](https://openjdk.org/jeps/392)
- [JEP 380 — Unix-Domain Socket Channels](https://openjdk.org/jeps/380)
- [JEP 396 — Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/396) and [JEP 403 — Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403)
- [JEP 387 — Elastic Metaspace](https://openjdk.org/jeps/387) and [JEP 376 — ZGC: Concurrent Thread-Stack Processing](https://openjdk.org/jeps/376)
- [JEP 409 — Sealed Classes](https://openjdk.org/jeps/409) and [JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454), to compare topics standardized after Java 16.

**Key takeaway:** Java 16's lasting value lies in data modeling with `record`, readable type checks, Stream utilities, application packaging tooling, and the shift toward public JDK APIs. Use them on a **modern supported JDK**, rather than relying on experimental features or deprecated internal-access workarounds.
