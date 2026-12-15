# Java 10: Language, API, and JVM Operational Changes

> Scope: Features introduced in JDK 10 (2018) that **remain useful and supported in modern Java**. The examples use Java 17+ and also apply to newer JDKs. For JVM options, check the documentation for your exact distribution and running version because they belong to HotSpot, not Java language syntax.

## 1. The Big Picture

Java 10 did more than add the `var` syntax. This release also made it easier to create unmodifiable collections via public APIs, clarified `Optional` and I/O operations, added locale handling options, and improved garbage collection, JVM startup, and container resource awareness.

| Category | Change from Java 10 | Lasting value |
| --- | --- | --- |
| Language | Local-variable type inference with `var` (JEP 286) | Reduces type repetition in declarations while keeping static type checking |
| Collections | `List.copyOf`, `Set.copyOf`, `Map.copyOf`; `Collectors.toUnmodifiable...` | Creates structural collection snapshots, preventing unintended mutation |
| Common APIs | `Optional.orElseThrow()`, `Reader.transferTo(Writer)`, `ByteArrayOutputStream.toString(Charset)` | Shorter, clearer intent and avoids charset bugs |
| Internationalization | Unicode locale extensions `cu`, `fw`, `rg`, `tz` (JEP 314) | Specifies currency, first day of week, region, and time zone per locale |
| HotSpot | G1 parallel Full GC, GC interface, thread-local handshakes (JEP 307/304/312) | Foundation for better performance and JVM pause management |
| Deployment | Application CDS (JEP 310), container awareness, heap sizing | Improves startup and resource allocation for services |
| Ecosystem | Root CA certificates (JEP 319), time-based release versioning (JEP 322) | Systematic TLS operation and version inspection |

## 2. Language: Local-Variable Type Inference with `var` (JEP 286)

### 2.1. Mechanism

`var` lets the compiler infer the **static type** of a local variable from its initializer expression:

~~~java
var count = 3;                           // int
var title = "Java";                      // String
var names = java.util.List.of("An", "Binh"); // List<String>
~~~

Once inferred, the type is fixed at **compile time**. `var` is not a default `Object` type, not a dynamic variable, and does not turn Java into a dynamically typed language. For example, `var count = 3; count = "three";` is a compile error because `count` has type `int`.

`var` can be used in local variable declarations with an initializer, `for` loop index variables, `for-each` loop variables, and resource variables in `try-with-resources`:

~~~java
for (var i = 0; i < 3; i++) {
    System.out.println(i);
}
for (var name : java.util.List.of("An", "Binh")) {
    System.out.println(name);
}
try (var reader = new java.io.StringReader("abc")) {
    System.out.println(reader.read());
}
~~~

### 2.2. Limits to Remember

- Do not use `var` for class fields, method return types, or regular method parameters.
- An initializer expression from which a type can be inferred is required: both `var value;` and `var value = null;` are invalid.
- Standalone lambdas or method references require a target type, so `var operation = x -> x + 1;` does not compile. You can declare `IntUnaryOperator operation = x -> x + 1;`.
- `var array = {1, 2, 3};` is invalid; use `var array = new int[] {1, 2, 3};`.
- Do not declare multiple variables in a single statement like `var a = 1, b = 2;`.
- Avoid `var list = new ArrayList<>();` when the element type is unclear: Java may infer `ArrayList<Object>`. Prefer `var list = new ArrayList<String>();` or `List<String> list = new ArrayList<>();`.

### 2.3. Best Practices

Use `var` when the type is immediately visible from the right-hand side, especially for direct instantiations or short loops. Use explicit types when the type carries essential meaning, needs to express an abstraction (such as `List` instead of `ArrayList`), or when the initializer expression is long enough that readers would have to trace definitions to understand the variable. `var` reduces syntactic boilerplate; it does not replace clear variable names.

## 3. Unmodifiable Collection APIs

### 3.1. `copyOf` and the Difference Between Snapshot and View

Java 10 added `List.copyOf(Collection)`, `Set.copyOf(Collection)`, and `Map.copyOf(Map)`. Given a mutable source, the result is a collection that **does not allow adding, removing, or replacing elements through the collection API**, and subsequent changes to the source collection are not reflected in the copy.

~~~java
var original = new java.util.ArrayList<>(java.util.List.of("A", "B"));
var snapshot = java.util.List.copyOf(original);
original.add("C");

System.out.println(original); // [A, B, C]
System.out.println(snapshot); // [A, B]
~~~

This differs from `Collections.unmodifiableList(original)`: that produces a **view that cannot be modified directly**, yet if `original` changes, the contents observed through the view change too. `List.copyOf(original)` is suitable for freezing configuration lists, processing results, or input data at a point in time.

Important constraints:

- `copyOf` does not accept a `null` source; `null` elements in a List/Set, or `null` keys/values in a Map, are all rejected with `NullPointerException`.
- `List.copyOf` preserves order and allows duplicate elements. `Set.copyOf` deduplicates; if the source contains duplicates, it does not throw an error solely because of duplicates. Do not rely on the iteration order of this kind of Set/Map.
- If the source is already a suitable unmodifiable collection, `copyOf` may reuse the same instance; do not assume it always allocates a new instance.
- This is **immutability at the collection-structure level**, not deep immutability. If an element is a mutable object, modifying that object can still change the observed data.
- `List.of`, `Set.of`, and `Map.of` are factories that existed since Java 9; Java 10's specific additions are the `copyOf` methods and the new collectors.

### 3.2. The `toUnmodifiable...` Collectors

Java 10 added these terminal collectors:

- `Collectors.toUnmodifiableList()`: preserves the encounter order of an ordered stream and forbids modifying the result.
- `Collectors.toUnmodifiableSet()`: removes duplicate elements; iteration order is not guaranteed.
- `Collectors.toUnmodifiableMap(keyMapper, valueMapper)`: maps keys/values; if multiple elements produce the same key, throws `IllegalStateException`.
- `Collectors.toUnmodifiableMap(keyMapper, valueMapper, mergeFunction)`: provides a merge rule when keys collide.

~~~java
var words = java.util.List.of("java", "jvm", "api");
var upper = words.stream()
        .map(String::toUpperCase)
        .collect(java.util.stream.Collectors.toUnmodifiableList());
System.out.println(upper); // [JAVA, JVM, API]
~~~

These collectors reject `null` values. For `Map`, design unique keys or an explicit merge function; do not depend on the arbitrary display order of a Map with no ordering guarantee. `Collectors.toList()` makes no API contract guarantee on whether the result is mutable or unmodifiable; pick the collector that matches your desired contract.

## 4. Other Still-Useful Java 10 APIs

### 4.1. Argumentless `Optional.orElseThrow()`

`Optional.orElseThrow()` returns the value if present; if empty, it throws `NoSuchElementException`. It communicates intent more clearly than `Optional.get()` when a value is strictly required.

~~~java
String value = java.util.Optional.of("ready").orElseThrow();
System.out.println(value); // ready
~~~

When you need a business error message, use the overload accepting an exception supplier, such as `optional.orElseThrow(() -> new IllegalArgumentException("missing id"))`. Avoid calling `orElseThrow()` indiscriminately for values that can legitimately be absent in normal execution flow; in those cases `map`, `ifPresent`, or `orElse` may fit better.

### 4.2. `Reader.transferTo(Writer)`

`Reader.transferTo` transfers all remaining **characters** from a `Reader` to a `Writer`, returning the number of characters transferred (`long`). The method does not automatically close either stream; use `try-with-resources` when you own the resources. Unlike `InputStream.transferTo(OutputStream)`, which works on bytes.

~~~java
try (var reader = new java.io.StringReader("Hello");
     var writer = new java.io.StringWriter()) {
    long count = reader.transferTo(writer);
    System.out.println(count + ":" + writer); // 5:Hello
}
~~~

Use it when copying text between two streams without manually managing a buffer loop. For very large inputs, consider blocking I/O and error handling; the operation may have partially copied data before throwing `IOException`.

### 4.3. `ByteArrayOutputStream.toString(Charset)`

Java 10 added an overload taking a `Charset`, allowing you to specify how **bytes are decoded into text** rather than relying on the environment's default charset.

~~~java
var bytes = new java.io.ByteArrayOutputStream();
bytes.write("Xin chao".getBytes(java.nio.charset.StandardCharsets.UTF_8));
String decoded = bytes.toString(java.nio.charset.StandardCharsets.UTF_8);
System.out.println(decoded); // Xin chao
~~~

Use `StandardCharsets.UTF_8` when data is UTF-8 encoded. Do not use text-decoding methods to process raw binary data; byte sequences invalid for the charset may be replaced according to decoder rules.

### 4.4. Locale and Unicode Language-Tag Extensions (JEP 314)

Java 10 expanded how internationalization APIs handle Unicode extensions in BCP 47:

| Key | Meaning | Typical API |
| --- | --- | --- |
| `cu` | Currency | `Currency.getInstance(locale)` |
| `fw` | First day of week | `WeekFields.of(locale)` |
| `rg` | Region override for locale data | `NumberFormat`, `DateFormat`, and related APIs |
| `tz` | Time zone preference | Certain locale-based date/time formatting APIs |

~~~java
var locale = java.util.Locale.forLanguageTag("en-US-u-cu-jpy");
System.out.println(java.util.Currency.getInstance(locale).getCurrencyCode()); // JPY
~~~

Distinguish `Locale` from the `ZoneId` of a specific event. In business logic with explicit time zones (storing appointments, timestamps), use `ZoneId`/`ZonedDateTime` explicitly; do not infer business time zones solely from the UI language. Locale data and providers can vary across JDKs, so test formatting with actual locales.

## 5. Complete Example: Combining Language and API Features

Save the following code in `Java10Everyday.java`. The program uses features introduced in Java 10 and runs on Java 17+.

~~~java
import java.io.ByteArrayOutputStream;
import java.io.StringReader;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Currency;
import java.util.List;
import java.util.Locale;
import java.util.Optional;
import java.util.stream.Collectors;

public class Java10Everyday {
    public static void main(String[] args) throws Exception {
        var source = new ArrayList<>(List.of("Java", "API"));
        var snapshot = List.copyOf(source);
        source.add("GC");
        System.out.println("snapshot=" + snapshot);

        var transformed = source.stream()
                .map(String::toLowerCase)
                .collect(Collectors.toUnmodifiableList());
        System.out.println("transformed=" + transformed);

        System.out.println("optional=" + Optional.of("ready").orElseThrow());

        try (var reader = new StringReader("abc")) {
            var writer = new StringWriter();
            long copied = reader.transferTo(writer);
            System.out.println("reader=" + copied + ":" + writer);
        }

        var output = new ByteArrayOutputStream();
        output.write("UTF-8".getBytes(StandardCharsets.UTF_8));
        System.out.println("bytes=" + output.toString(StandardCharsets.UTF_8));

        var locale = Locale.forLanguageTag("en-US-u-cu-jpy");
        System.out.println("currency=" + Currency.getInstance(locale).getCurrencyCode());
    }
}
~~~

Compile and run from the directory containing the file:

~~~bash
javac --release 17 Java10Everyday.java
java Java10Everyday
~~~

Exact output:

~~~text
snapshot=[Java, API]
transformed=[java, api, gc]
optional=ready
reader=3:abc
bytes=UTF-8
currency=JPY
~~~

Explanation: `snapshot` keeps the two elements at snapshot time; `transformed` processes the source after adding `GC` while prohibiting edits to the result list; `Optional` returns the present value; `Reader.transferTo` transfers three characters; UTF-8 decoding restores the string; and the locale extension `cu-jpy` selects JPY currency. The example does not depend on Set/Map iteration order.

## 6. HotSpot/JVM: What Java 10 Changed and How to Understand It Today

### 6.1. G1 Parallel Full GC (JEP 307)

G1 divides the heap into regions and strives to meet pause-time goals, yet situations still arise that require a **Full GC**. Starting in Java 10, G1's Full GC phase uses multiple parallel worker threads instead of the previous single-threaded design. The effect is reduced duration of a Full GC event under suitable conditions.

Do not conclude that Full GC has become concurrent or pause-free: Full GC can still be **stop-the-world** and cause significant latency. `-XX:MaxGCPauseMillis` is a tuning goal, not a hard guarantee. On modern HotSpot, G1 is typically the default collector, though you should verify your runtime's actual configuration.

Observe rather than guess:

~~~bash
java -XX:+UseG1GC -Xlog:gc*=info -version
~~~

When operating a real application, collect GC logs over time, pause percentiles, heap usage, allocation rate, and impact on latency/load. If Full GCs happen frequently, investigate memory pressure, leaks, heap sizing, container limits, and workload before tweaking flags.

### 6.2. Garbage-Collector Interface (JEP 304)

JDK 10 reorganized the internal boundary between the HotSpot VM and GC implementations. This makes it cleaner for HotSpot to maintain and evolve multiple collectors. It is **not a public Java API** for applications to plug in custom GC algorithms; applications still use standard mechanisms to allocate objects, monitor memory, and select runtime-supported collectors.

### 6.3. Thread-Local Handshakes (JEP 312)

Some JVM tasks must coordinate with Java threads. Thread-local handshakes allow **certain** operations to be performed on individual threads rather than always requiring all threads to reach a global safepoint. This is an internal VM capability that helps reduce coordination overhead where applicable.

Do not equate it with locks, `synchronized`, `wait/notify`, or virtual threads in application code; nor should you infer that all global safepoints were eliminated. When analyzing latency, cross-reference GC logs and safepoint logs on your running runtime.

### 6.4. Application Class-Data Sharing – AppCDS (JEP 310)

CDS stores part of class metadata in a preprocessed format so the JVM can load classes faster and share suitable memory pages across processes. Java 10 extended this idea to **application classes** (AppCDS), beyond core platform classes. This mechanism remains in modern JDKs, with archive creation and usage continuing to improve across releases.

Useful scenarios: applications started repeatedly, multiple processes sharing the same classpath configuration, and short-lived services needing reduced startup time. CDS does not store business data, does not replace application caches, and does not guarantee faster execution for every application.

To observe CDS on HotSpot supporting unified logging:

~~~bash
java -Xlog:cds=info -version
~~~

Before using application archives in production, read the CDS documentation for your exact JDK: archive validity depends on runtime, classpath, class loaders, and certain JVM options. Benchmark cold start, startup memory, and archive creation overhead against real workloads.

### 6.5. Container Awareness and Resource Limits

Java 10 improved HotSpot on **Linux containers** to detect CPU and memory limits enforced by the container instead of always reading total host resources. This mechanism is an important foundation for modern containerized services; cgroup support and reporting details depend on the JDK version and distribution.

Options that remain useful:

| Option | Role |
| --- | --- |
| `-XX:+UseContainerSupport` | Enables container resource detection (typically enabled by default in supporting HotSpot builds) |
| `-XX:MaxRAMPercentage=p` | Scales maximum **Java heap** limit as a percentage of memory visible to the JVM |
| `-XX:InitialRAMPercentage=p` | Adjusts initial heap size as a percentage of memory |
| `-XX:ActiveProcessorCount=n` | Overrides the number of CPUs the JVM treats as active for sizing thread pools and certain heuristics |

Example checking flag syntax without needing a separate application:

~~~bash
java -XX:MaxRAMPercentage=60.0 -XX:ActiveProcessorCount=2 -version
~~~

When running on Linux/containers, you can run `java -XshowSettings:system -version` to view the system environment detected by the JVM (level of detail depends on JDK). **Heap is not the entire process memory**: metaspace, thread stacks, direct buffers, JIT code, and native allocations also consume memory. Therefore, do not arbitrarily set `MaxRAMPercentage` near 100%; leave headroom and measure actual RSS/working set. `ActiveProcessorCount` should likewise only be overridden for clear operational reasons.

### 6.6. Specialized Memory: `-XX:AllocateHeapAt` (JEP 316)

HotSpot also supports an option to allocate the object heap on an alternative memory device exposed by the OS through a memory-mappable filesystem. This is a specialized feature for compatible infrastructure; areas such as metaspace and thread stacks can remain in DRAM. Apply it only after verifying hardware, OS, JDK support, and performance characteristics; typical Java applications do not need this setting.

### 6.7. Root CA Certificates in the JDK (JEP 319)

Including a set of trusted root CAs in OpenJDK establishes a baseline so many TLS connections can verify certificates using the default truststore configuration. The exact CA bundle depends on the distribution and security updates, so **do not** assume all runtimes share an identical CA list.

In real applications, to connect over TLS to services using internal CAs, manage your application's truststore according to security procedures and provision the proper trusted CAs. Do not disable certificate/hostname verification to mask truststore configuration issues. You can run `keytool -list -cacerts` to inspect the default truststore on JDKs supporting this command.

### 6.8. Time-Based Release Versioning (JEP 322)

Starting in Java 10, the version scheme is described as `FEATURE.INTERIM.UPDATE.PATCH` and aligns with the periodic release model. In operations, distinguish **feature version** from **security updates** and vendor support policies. Do not assume two runtimes are strictly identical simply because they share the same feature version while differing in patch/update levels.

~~~java
int feature = Runtime.version().feature();
System.out.println("Running Java feature " + feature);
~~~

This snippet prints the feature number **of the running JDK**, not a fixed `10`. When building for compatibility with a target platform, prefer the appropriate `javac --release N` flag and run tests on the actual target runtime, rather than manually inspecting version strings and assuming every API is present.

## 7. Choosing How to Apply These in Projects

| Need | Recommended choice | Pitfall to avoid |
| --- | --- | --- |
| Declare local variable with clear type from initializer | `var` | `var` does not change type at runtime |
| Freeze a list that might be modified externally | `List.copyOf(source)` | An `unmodifiableList` view still reflects changes to `source` |
| Collect stream results into an unmodifiable collection | `toUnmodifiableList/Set/Map` | Handle nulls, duplicate keys, and ordering upfront |
| Optional where a value is required | `orElseThrow()` | An empty Optional throws an exception |
| Copy character streams | `Reader.transferTo(Writer)` | Resources are not closed automatically |
| Bytes to String with explicit encoding | `toString(StandardCharsets.UTF_8)` | Do not rely blindly on the default charset |
| Services running in containers | Observe memory/CPU limits, then tune JVM as needed | Heap is only part of total memory |
| Optimize startup | Measure CDS/AppCDS on real workloads | Archives are not data caches |
| Analyze GC pauses | Inspect GC and safepoint logs | Parallel Full GC does not eliminate STW pauses |

## 8. Common Errors and Self-Check Exercises

**Error 1 – Confusing unmodifiable copies with deeply immutable data.** A `List.copyOf` holding mutable objects still exposes internal mutations on those objects. Use immutable data types or element-level defensive copies when deep immutability is required.

**Error 2 – Using `var` where it obscures type meaning.** When the right-hand expression is a complex factory or generic API, an explicit type declaration protects the variable's contract and improves code review clarity.

**Error 3 – Assuming Java 10 collections accept null.** `copyOf` and `toUnmodifiable...` reject null; validate or sanitize input data beforehand.

**Error 4 – Misunderstanding GC and container memory.** Parallel Full GC still pauses; `MaxRAMPercentage` only limits Java heap sizing and does not control total native memory.

**Error 5 – Environment assumptions.** Set/Map order, default charset, locale providers, CDS archives, and container metrics can depend on configuration; test these assumptions explicitly.

Self-check:

1. An `ArrayList<String>` with two elements is passed to `List.copyOf`, and then a third element is added to the source. Does the snapshot gain the new element? **No**; the new element appears only in the source.
2. Does `var x = 10; x = "ten";` compile and run? **No**, `x` is inferred as `int` at compile time.
3. What happens when a Stream produces two entries with the same key using `Collectors.toUnmodifiableMap(key, value)`? **It throws `IllegalStateException`**; unique keys must be guaranteed or the overload accepting a merge function must be used.
4. Does setting `-XX:MaxRAMPercentage=80` in a 512 MiB container guarantee RSS stays under 512 MiB? **No**; the heap is only one portion of the JVM process's memory.
5. Does AppCDS save application login session state for reuse on the next startup? **No**; CDS shares class metadata as a VM mechanism.

## 9. Official Reference Documentation

- [JEP 286 – Local-Variable Type Inference](https://openjdk.org/jeps/286)
- [JDK 10 consolidated release notes – Oracle](https://www.oracle.com/java/technologies/javase/10all-relnotes.html)
- [Creating Unmodifiable Lists, Sets, and Maps – Oracle Java 25](https://docs.oracle.com/en/java/javase/25/core/creating-immutable-lists-sets-and-maps.html)
- [JEP 314 – Additional Unicode Language-Tag Extensions](https://openjdk.org/jeps/314)
- [Class Data Sharing – Oracle Java 25](https://docs.oracle.com/en/java/javase/25/vm/class-data-sharing.html)
- [The java Command – Oracle Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [JEP 322 – Time-Based Release Versioning](https://openjdk.org/jeps/322)

When practicing on a newer JDK, cross-check Java SE APIs (syntax, types, and exceptions) against documentation for the exact feature version; for GC, CDS, containers, and JVM flags, also check the HotSpot/distribution documentation in use.