# Foundational Java Knowledge Needed Before Learning Java 24 Changes

> **Learning Scope:** `JAVA_VERSION_JAVA24` — preparing the background needed to understand Stream Gatherers, the Class-File API, virtual-thread changes, AOT, and post-quantum cryptography in JDK 24. The concepts and examples below prioritize standard APIs and remain relevant on newer JDKs; version-dependent mechanisms are noted explicitly.

Java 24 (JDK 24, released March 18, 2025) belongs to Java's six-month feature release cadence and is **not an LTS release**. Learning Java 24 should begin with the parts of Java already stabilized in earlier versions: language fundamentals, standard libraries, how the JVM executes bytecode, concurrency, security, and build tools. With this foundation, you can judge whether a change solves a real problem or simply adds an alternative syntax.

In today's environment, do not assume Java 24 is the default version for new deployments: selecting a JDK version must account for support policies, security patch schedules, framework compatibility, and operational requirements. Most of the core knowledge below also carries over when learning JDKs after Java 24.

## 1. Prerequisite Knowledge Map

| Foundation Area | Minimum to Understand and Practice | Applied When Learning in Java 24 |
| --- | --- | --- |
| Modern Java language | Classes, interfaces, generics, lambdas, `record`, `sealed`, `switch`, and exception handling | Reading new API examples, distinguishing finalized language features from preview features |
| Collections and Stream API | `List`/`Map`, `filter`, `map`, `flatMap`, `reduce`, `collect`, ordering, and statefulness | Understanding why **Stream Gatherers** (JEP 485) were introduced |
| JVM and bytecode | JDK/JVM, `.java` → `.class`, class loading/linking, class path/module path | Understanding the **Class-File API** (JEP 484) and the impact of AOT |
| Threads and synchronization | Platform threads, virtual threads, blocking I/O, `synchronized`, locks, shared state | Understanding **Synchronize Virtual Threads without Pinning** (JEP 491) |
| Java performance | JIT, startup, warmup, benchmarking, class data sharing | Understanding **Ahead-of-Time Class Loading & Linking** (JEP 483) |
| Applied cryptography | Public/private keys, digital signatures, key agreement, JCA/JCE, providers | Distinguishing **ML-KEM** (JEP 496) and **ML-DSA** (JEP 497) |
| Tooling and version lifecycle | `java`, `javac`, `--release`, Maven/Gradle toolchains, testing on the target JDK | Controlled upgrades and distinguishing standard/preview/incubator APIs |

**Expected outcome:** after this lesson, learners can read and understand Java 21–24 examples, explain the problems addressed by Java 24's five major change areas, and check feature status before adopting a feature in a real project.

## 2. Understanding the Path from Java Code to a Running Program

A typical Java program goes through these steps:

```text
.java source code
     │ javac (checks syntax, types, APIs)
     ▼
.class bytecode / .jar libraries
     │ class loading → verification → linking → initialization
     ▼
JVM execution (interpreter and JIT as appropriate)
     │
     ▼
Application running on the operating system
```

- **The JDK** includes the compiler, diagnostic tools, libraries, and runtime for developing and running Java. **The JVM** executes bytecode; applications can also be packaged into custom runtime images. You should not assume a standalone JRE installation is always present.
- **Compilation** turns source code into bytecode along with type metadata, methods, the constant pool, attributes, etc.; the JVM must load, verify, and link classes before using them. That is why `.class` metadata is valuable to compilers, frameworks, agents, and analysis tools.
- **The JIT** compiles hot code paths executed repeatedly into machine code during runtime. It differs from **AOT class loading/linking**, which prepares part of the class-loading and linking work before the application runs; an AOT cache does not mean producing a native executable.
- **Class path** is typically used for traditional applications/libraries; **module path** relates to the Java Platform Module System (JPMS), `module-info.java`, and module dependencies. Understanding both mechanisms and knowing which one your application uses is essential before working with bytecode.

Example `HelloJava.java` using APIs available prior to Java 24:

```java
import java.util.List;

public class HelloJava {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Binh");
        names.stream()
             .map(String::toUpperCase)
             .forEach(System.out::println);
    }
}
```

```bash
java --version
javac --version
javac --release 21 HelloJava.java
java HelloJava
javap -c HelloJava
```

`--release 21` instructs the compiler to enforce Java 21's language rules, class-file format, and public APIs. Compiling cleanly with `--release` **does not replace** running actual tests on the target JDK. `javap -c` lets you inspect bytecode without external analysis libraries; afterward, you are ready to learn how to read and transform class files using Java 24's standard API.

## 3. Mastering Modern Java Before Learning New APIs

### 3.1. OOP, Interfaces, and Generics

Distinguish *types* (`class`, `interface`, `record`) from *objects*, understand encapsulation and polymorphism, and be comfortable reading `List<Order>`, `Optional<Customer>`, or `Function<T, R>`. Generics provide compile-time type checking, though most generic type information is erased (*type erasure*) at runtime. This matters when reading signatures of `Stream`, `Gatherer`, and class-file processing libraries.

Master `equals`/`hashCode`, data immutability, `null` handling, checked/unchecked exceptions, `try`-with-resources, and resource lifecycles. `List.of(...)` creates a list that disallows adding or removing elements; `Stream.toList()` returns an unmodifiable list. However, an unmodifiable list does not automatically make the objects stored inside it immutable.

### 3.2. Records, Sealed Types, and Pattern Matching

`record` has been standard since Java 16; `sealed class`/`sealed interface` since Java 17; record patterns and pattern matching for `switch` have been standard since Java 21. These are foundational knowledge, **not new Java 24 features**.

```java
sealed interface PaymentResult permits Success, Failure {}

record Success(String transactionId) implements PaymentResult {}
record Failure(String reason) implements PaymentResult {}

public class PaymentExample {
    static String describe(PaymentResult result) {
        return switch (result) {
            case Success(var id) -> "Success: " + id;
            case Failure(var reason) -> "Failure: " + reason;
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(new Success("TX-001")));
    }
}
```

The example above illustrates a `record` holding data, a `sealed interface` restricting permitted implementations, and an exhaustive `switch`. A `record` provides *shallow immutability*: its fields cannot be reassigned after construction, though a field value can still reference a mutable object. When studying Java 24 proposals around patterns or constructors, check each proposal's exact status per version.

## 4. Collections, Stream API, and Data-Processing Mindset

### 4.1. How Does a Stream Work?

`Stream<T>` describes an element-processing pipeline: **source → intermediate operations → terminal operation**. Operations such as `filter`, `map`, `flatMap`, and `sorted` are intermediate; `toList`, `count`, `reduce`, `collect`, and `forEach` are terminal. Most intermediate operations are evaluated lazily: the pipeline does not execute until a terminal operation is invoked.

Example:

```java
import java.util.List;

public class StreamBasics {
    record Order(String id, long amount) {}

    public static void main(String[] args) {
        var orders = List.of(
            new Order("A", 90_000),
            new Order("B", 150_000),
            new Order("C", 200_000)
        );

        List<String> ids = orders.stream()
            .filter(order -> order.amount() >= 100_000)
            .map(Order::id)
            .toList();

        System.out.println(ids); // [B, C]
    }
}
```

Key principles to remember:

1. A stream can generally be consumed only once; to run it again, create a new stream from the source.
2. Avoid mutating the source collection or shared state inside lambdas; side-effecting operations make pipelines hard to test and parallelize.
3. Distinguish `map` (one element to one result), `flatMap` (one element to a stream of results), `reduce` (folding into a single value), and `collect` (accumulating into a result container).
4. `parallelStream()` does not guarantee a speedup: it depends on data size, per-element cost, ordering, shared state, and overhead. Nor is it a general solution for blocking I/O tasks.

### 4.2. Why Does Java 24 Introduce Stream Gatherers?

Built-in operations such as `map` and `filter` are convenient, yet cannot directly express every stateful transformation, such as **grouping elements into windows**, **computing running totals**, or **bounded concurrent mapping**. JEP 485 makes `Stream.gather(...)` and `java.util.stream.Gatherers` **standard APIs in Java 24**.

```java
import java.util.List;
import java.util.stream.Gatherers;

public class GathererExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = List.of(10, 20, 30, 40, 50)
            .stream()
            .gather(Gatherers.windowFixed(2))
            .toList();

        System.out.println(batches); // [[10, 20], [30, 40], [50]]
    }
}
```

The class name simply describes the illustration; **`Gatherers` is no longer preview when using JDK 24**. This example requires JDK 24 or higher because the API does not exist in Java 21. `windowFixed(2)` emits groups of up to two elements; the final group may be shorter. Before writing a custom `Gatherer`, confirm that the requirement cannot already be solved cleanly with a simple `map`, `flatMap`, `reduce`, or collector.

## 5. Bytecode and Reflection: Foundation for the Class-File API

Java provides tools serving different purposes:

| Tool | Question Answered | Notes |
| --- | --- | --- |
| **Reflection** (`java.lang.reflect`) | At runtime, which fields, methods, or annotations does this class have? | Interacts primarily with already-loaded class models; subject to access and module restrictions |
| **`javap`** | What do the bytecode and structure of a compiled class look like? | Useful for inspection and learning, not a programming API for generating classes |
| **Class-File API** (`java.lang.classfile`) | How to read, generate, or transform `.class` structures? | **Standard API since JDK 24** per JEP 484; suited for bytecode tools, instrumentation, compilers |

For example, `javac` may emit method calls, lambda expressions backed by `invokedynamic`, or attributes supporting records and patterns. `.class` structure does not map one-to-one to original source code. Consequently, analyzing or transforming bytecode requires understanding type descriptors, methods, the constant pool, class-file versions, and JVM verification rules.

**Practical scenario:** a library-auditing tool scans classes in a JAR to detect forbidden API references; a build tool needs to generate or transform classes. Reflection cannot replace reading `.class` files directly in these cases. JDK 24 provides a standard API for these tasks, though bytecode modification still needs testing with class loading, modules, and the target build system.

## 6. Concurrency: Platform Threads, Virtual Threads, and Locks

### 6.1. Concepts to Distinguish

- **Platform threads** map to OS threads; creating very large numbers of them consumes significant resources.
- **Virtual threads** (standard since Java 21, JEP 444) are scheduled by the JVM and can temporarily *unmount* from their underlying *carrier* thread on certain blocking operations, especially blocking I/O. This allows serving high concurrency using readable sequential code.
- **Concurrency** is managing multiple overlapping tasks; **parallelism** is executing multiple tasks simultaneously across compute units. Virtual threads help most when many tasks wait on I/O; they do not inherently speed up CPU-bound work.

Example using `Executors.newVirtualThreadPerTaskExecutor()` (available since Java 21):

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadBasics {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> task = executor.submit(() -> {
                Thread.sleep(100); // illustrates a waiting task
                return "Done";
            });
            System.out.println(task.get());
        }
    }
}
```

`Future.get()` waits for the result and can throw exceptions; the `try`-with-resources block closes the executor and manages task lifecycle. In production applications, design timeouts, cancellation, interruption handling, and external resource limits (connection pools, rate limits). Do not create a **pool of virtual threads** simply to cap concurrency; limit downstream systems using semaphores or backpressure where needed.

### 6.2. Shared State and Pinning

All threads risk race conditions when accessing shared mutable data without synchronization. `volatile` ensures reads and writes follow Java Memory Model visibility rules, yet `counter++` still does not become atomic; consider `AtomicInteger`, locks, or appropriate concurrent data structures.

Prior to JDK 24, a virtual thread could experience **pinning** when blocking inside `synchronized`, preventing its carrier from running other virtual threads in the meantime. **JEP 491 (JDK 24)** changed how virtual threads synchronize on monitors to eliminate most such pinning cases. Starting with JDK 24, do not repeat the outdated rule of thumb that every `synchronized` block must be rewritten to `ReentrantLock` to avoid pinning: measure and consult docs for the exact JDK. Some pinning can still occur, such as across native/foreign calls. `synchronized` must still be used properly for data safety; JEP 491 does not automatically fix race conditions, deadlocks, or holding locks for too long.

## 7. Performance: Startup, Warmup, and AOT

Three metrics are frequently confused:

| Metric | Meaning | Examples to Measure |
| --- | --- | --- |
| **Startup** | Time from process launch until ready to serve | Time until the application opens its port / passes readiness |
| **Warmup** | Phase of suboptimal performance due to class loading, JIT, caches, etc. | Latency of initial requests compared to steady-state execution |
| **Steady-state throughput/latency** | Processing capacity once stabilized | Requests/sec, p95/p99, CPU, and memory |

**JEP 483** in JDK 24 introduced **Ahead-of-Time Class Loading & Linking**: capturing information from a training run, creating an AOT cache, and reusing that cache on subsequent runs to reduce part of startup overhead. The workflow looks like this:

```text
Training run with representative workload
                 ↓
         Record AOT configuration
                 ↓
          Build AOT cache
                 ↓
      Run application with AOT cache
                 ↓
Re-measure startup, warmup, CPU, memory
```

The cache is tied to **the JDK version, OS/architecture, and application configuration**; you cannot assume one cache works across every deployment environment. Workflows and JVM flags evolved further in JDKs after Java 24, so before running them, check the `java` documentation for **the exact JDK version being run**. Do not mechanically apply JDK 24 AOT flags to newer JDKs. Also distinguish this from GraalVM Native Image, which uses a different compilation/packaging model and trade-offs.

**Proper evaluation method:** establish a baseline run without an AOT cache, run the cached version under the same workload and resource limits, repeat across multiple runs, and collect startup latency and resource consumption. For long-running services where startup is secondary, AOT benefits may be smaller than other targeted optimizations.

## 8. Cryptography Basics Before Learning Post-Quantum Features

In application security, distinguish roles carefully:

| Concept | Primary Purpose | Related Example |
| --- | --- | --- |
| **Symmetric encryption** | Encrypt/decrypt data using a shared secret key | AES-GCM |
| **Key exchange / encapsulation** | Establish shared secret key material over an untrusted channel | KEM; JDK 24 adds ML-KEM |
| **Digital signature** | Prove data was signed with the matching private key and detect tampering | Signature; JDK 24 adds ML-DSA |
| **Hash / KDF** | Produce digests or derive keys for a specific purpose | SHA-256; protocol-appropriate KDFs |

Java uses the **JCA/JCE** architecture with APIs such as `KeyPairGenerator`, `KeyFactory`, `Signature`, `Cipher`, and `javax.crypto.KEM`; algorithm implementations are supplied by **security providers**. APIs, algorithms, providers, and protocols (such as TLS) are distinct layers: JDK support for an algorithm does not automatically prove protocols, certificates, and the whole system have safely transitioned to post-quantum security.

Starting in **JDK 24**, JEP 496 adds standard **ML-KEM** (FIPS 203) support for encapsulating key material; JEP 497 adds **ML-DSA** (FIPS 204) for generating and verifying digital signatures. These two purposes **are not interchangeable**. In real systems, select parameters, key lifecycles, providers, interoperability targets, and cryptographic policies according to applicable security standards; never invent custom cryptographic protocols out of raw primitives.

This background remains essential as later JDKs add further post-quantum security mechanisms. In particular, **having ML-KEM/ML-DSA in a provider does not mean TLS connections automatically switch to PQC**; verify TLS policies and implementations for your actual JDK version.

## 9. Distinguishing Final, Preview, Incubator, and Experimental Features

Do not equate a JEP listed in release notes with an API usable long-term in the exact same way. **Status is tied to the JDK version** and can change in later releases.

| Status in **JDK 24** | Meaning When Deciding Adoption | Examples |
| --- | --- | --- |
| **Final / Standard** | Integrated as a standard feature/API of the release; still check API level and support policy | Stream Gatherers (485), Class-File API (484), virtual-thread improvements (491), AOT class loading/linking (483), ML-KEM (496), ML-DSA (497) |
| **Preview** | Offered for evaluation and feedback; interface or semantics may change in later releases | Scoped Values (487), Structured Concurrency (499), Key Derivation Function API (478) in JDK 24 |
| **Incubator** | Experimental API placed in an incubator module, requiring module configuration; not a stable API commitment | Vector API (489) in JDK 24 |
| **Experimental** | Experimental JVM mechanism, usually requiring explicit flags and operational risk assessment | Compact Object Headers (450) in JDK 24 |

**Example of enabling preview strictly on JDK 24** (only for code actually using Java 24 preview features):

```bash
javac --enable-preview --release 24 Feature24.java
java --enable-preview Feature24
```

In this example, both commands must run on **JDK 24**. When a feature becomes final in another JDK, syntax and preview-flag requirements can change. `--enable-preview` is not needed for `Gatherers` or `java.lang.classfile` on JDK 24. Incubator APIs generally require adding the corresponding module and consulting version-specific documentation; do not treat `--enable-preview` as a switch to enable incubator APIs.

## 10. Tools, Upgrades, and Verification Practices

### 10.1. Tools You Should Know

| Tool | When to Use |
| --- | --- |
| `java --version`, `javac --version` | Verify the runtime JDK and compiler JDK, especially in IDEs, CI, and containers |
| `javac --release <n>` | Target a specific API level and bytecode format when compiling with a JDK supporting `n` |
| `javap -c -p <ClassName>` | Inspect bytecode and methods of a compiled class |
| `jdeps` | Inspect package/module dependencies and detect reliance on internal JDK APIs |
| `jlink`, `jpackage` | Build custom runtime images or native application packages when appropriate for distribution |
| Java Flight Recorder (JFR), `jcmd`, JVM logs | Diagnose performance and runtime behavior using real measurements |

In Maven or Gradle, align **the JDK running the build tool**, **the `--release`/toolchain target used for compilation**, and **the JDK used in runtime/CI**. Check supported versions of frameworks, dependencies, test runners, and build plugins before upgrading. A library compiled for Java 24 will not run on older runtimes if class-file versions or APIs are incompatible.

### 10.2. Short Practice Exercises

1. **Core Java:** create `record Order` and a `filter` → `map` → `toList` pipeline; explain when the pipeline executes and whether the resulting list is modifiable.
2. **Stream Gatherers:** run `Gatherers.windowFixed(2)` with five elements on JDK 24 or newer and examine the final group; explain why a one-to-one `map` cannot directly express this grouping operation.
3. **Bytecode:** compile an example containing a `record` and run `javap -c -p`; describe differences between source code and `.class` output; explain when the Class-File API is needed instead of reflection.
4. **Virtual threads:** run `Thread.sleep` tasks on a virtual-thread executor; compare I/O-bound vs. CPU-bound workloads; explain why JDK 24's pinning change does not make locking unnecessary.
5. **AOT and security:** outline a methodology for measuring startup with and without an AOT cache; classify a "post-quantum key establishment" requirement vs. a "digital document signing" requirement to either ML-KEM or ML-DSA.

### 10.3. Self-Check Before Moving to the Next Lesson

Answer these questions without relying on JEP numbers:

- Which parts in the examples already existed in Java 21, and which APIs started in Java 24?
- What capability does `Stream.gather(...)` add compared to `map` and `filter`?
- How do Reflection and the Class-File API differ in target data and intended use?
- Why do virtual threads reduce I/O waiting overhead without automatically increasing CPU capacity? When can pinning still occur after JDK 24?
- How do AOT class loading/linking and JIT differ, and why is an AOT cache tied to the execution environment?
- What are ML-KEM and ML-DSA used for, and why does algorithm support not guarantee that TLS is already post-quantum safe?
- When encountering an older blog post stating "preview" or "avoid `synchronized`", which JDK version's documentation should you check before applying that advice?

## 11. Official References for Version Lookup and Verification

The sources below describe **status in JDK 24** and related APIs; when deploying on a newer JDK, also consult the API documentation, release notes, and migration guide for that exact JDK:

- [OpenJDK — JDK 24 project and JEP list](https://openjdk.org/projects/jdk/24/)
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
- [Oracle — Preview Features and how to enable them](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html)
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) and [JDK 24 `Gatherers` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444), [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 496 — ML-KEM](https://openjdk.org/jeps/496), [JEP 497 — ML-DSA](https://openjdk.org/jeps/497)

With these fundamentals in place, learners can approach Java 24's changes using three consistent questions: **what was the prior limitation, how does the new mechanism/API solve it, and which version constraints govern its adoption in the current system?**
