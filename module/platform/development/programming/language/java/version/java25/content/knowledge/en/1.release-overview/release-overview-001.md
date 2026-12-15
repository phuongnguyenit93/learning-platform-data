# Java 25 Scope and Changes That Remain Useful in Modern Java Development

**Java 25 (JDK 25)** was released on **2025-09-16** and is a Java release with long-term support (LTS) designation across many JDK vendors. The important thing for developers is not memorizing every JEP that appeared in Java 25, but knowing **which features are already stable, what they are used for, what needs to be verified when upgrading from an older JDK**, and which features were still in preview/incubator/experimental status when Java 25 shipped.

This lesson belongs to the **Java 25 Overview** chapter and focuses on changes that **remain valuable in modern Java**: compact source files, module imports, flexible constructor bodies, `ScopedValue`, the Key Derivation Function (KDF) API, the AOT cache, Java Flight Recorder (JFR), and JVM tuning. This is a perspective for choosing **currently usable** tools, not a guide to using obsolete APIs.

> **Version scope:** The Java examples below target **JDK 25** with features that have been finalized (final/permanent). In newer Java releases, consult the documentation for the **target JDK** because JVM options and defaults may change. In particular, an API in *preview status in Java 25* must not be treated as a stable Java 25 API merely because it continues to evolve in a later release.

## 1. Where does Java 25 sit in the evolution roadmap?

Java follows a regular feature-release cadence. JDK 25 builds on a modern foundation—such as records, sealed classes, and pattern matching finalized in earlier releases—while promoting several features that went through multiple preview rounds into **final** language/API features and expanding JVM operational options.

Three layers should be distinguished:

| Layer | Applied examples | Why it is useful |
| --- | --- | --- |
| **Language** | Compact source files, module imports, flexible constructor bodies | Reduces ceremony in small programs, imports APIs more concisely, validates arguments before `super(...)` |
| **Standard library** | `ScopedValue`, `javax.crypto.KDF` | Passes context within an explicit scope, derives keys using a standard API |
| **Runtime and tools** | AOT cache, JFR, compact object headers, generational Shenandoah | Optimizes startup/warm-up, investigates CPU/GC/latency, evaluates memory options suited to the workload |

**LTS does not mean immutable.** Security update policies, support durations, and distribution packages depend on the vendor (Oracle, Eclipse Temurin, Azul, Microsoft, etc.). Always verify the currently supported JDK 25 patch release for your operating system and deployment architecture; do not confuse the GA build `25.0.0` with a build that has received recent patches.

### Feature status: key milestones for decision-making

JDK 25 has **18 JEPs** in its release list. For foundational content serving long-lived products, prioritize the finalized JEPs:

| JEP | Capability | Status in Java 25 | Practical application |
| --- | --- | --- | --- |
| 511 | Module Import Declarations | Final | Concisely import APIs from exported modules |
| 512 | Compact Source Files and Instance Main Methods | Final | Small scripts, demos, CLI tools, lessons |
| 513 | Flexible Constructor Bodies | Final | Validate and prepare arguments before the superclass constructor |
| 506 | Scoped Values | Final | Pass immutable data with a well-defined scope |
| 510 | Key Derivation Function API | Final | HKDF and provider-supported KDFs |
| 514 | Ahead-of-Time Command-Line Ergonomics | JDK feature | More convenient workflow for creating and using an AOT cache |
| 515 | Ahead-of-Time Method Profiling | JVM feature | Improves warm-up based on profiles stored in the cache |
| 518 | JFR Cooperative Sampling | JFR/JVM feature | Improves efficiency and reliability of JFR sampling |
| 520 | JFR Method Timing & Tracing | JFR/JDK feature | Targeted observation of method timing/execution |
| 519 | Compact Object Headers | Final JVM feature, **opt-in in JDK 25** | Evaluate reducing object footprint after measuring |
| 521 | Generational Shenandoah | Final GC feature, selected via option | Evaluate a low-latency collector for suitable workloads |

The remaining Java 25 JEPs include **470 (PEM API preview), 502 (Stable Values preview), 505 (Structured Concurrency, 5th preview), 507 (primitive patterns/switch 3rd preview), 508 (Vector API 10th incubator), 509 (JFR CPU-Time Profiling experimental)**, and 503 (removal of the 32-bit x86 port). This information is **important to recognize when reading release notes or upgrading**, but this lesson **does not use preview/incubator APIs as a foundation for production code**, and does not advise reverting to the removed deployment port.

> Specifically, **virtual threads** have been final since Java 21, **records** since Java 16, and **sealed classes** since Java 17. They remain very useful when writing Java 25, but **they are not new Java 25 features**. Distinguishing the right milestone helps evaluate upgrade impact accurately.

## 2. Compact source files and instance main methods (JEP 512)

Previously, a short Java program typically required declaring a class and `public static void main(String[] args)`. In Java 25, a **compact source file** can place the `main()` method directly at the file top level:

```java
// Hello.java — JDK 25
void main() {
    IO.println("Hello from Java 25!");
}
```

Run:

```bash
java Hello.java
```

When run, Java generates an implicit class to hold the file's members; the program itself **is still Java**, not a separate scripting language or a preview syntax requiring a flag. `java.lang.IO` provides basic console operations such as `IO.println(...)`; this is an API in Java 25, distinct from `System.out.println(...)`, which remains usable as usual.

Compact source files **automatically import public types** from packages exported by the `java.base` module, so you can write:

```java
// Names.java
void main() {
    var names = List.of("An", "Bình", "Chi");
    names.stream()
         .map(String::toUpperCase)
         .forEach(IO::println);
}
```

Cases where you should use them:

- Short data-inspection utilities, Java API demos, documentation examples, and introductory exercises.
- A single utility file that needs to run quickly without setting up a multi-class structure beforehand.
- Programs using the standard library directly; if external libraries are needed, the classpath/module-path must still be managed properly.

Cases that **do not need to be replaced** with compact source files:

- Multi-package Spring Boot backends with public API layers and explicit module structure.
- Libraries requiring stable class names, public APIs, tests, and versioning.
- Applications that already have a build tool, tests, and reasonable class structure; cutting a few lines of boilerplate does not automatically improve architecture.

Compact source files provide a **lighter entry point into Java**; they do not replace all conventional forms of source code organization.

## 3. Module import declarations (JEP 511)

The Java Platform Module System (JPMS) introduced the module concept in Java 9. Java 25 adds the **`import module ...;`** syntax, allowing on-demand import of types from packages exported by a module instead of listing multiple packages:

```java
// FruitNames.java
import module java.base;

public class FruitNames {
    public static void main(String[] args) {
        Map<String, Integer> sizes = Map.of(
            "apple", 5,
            "banana", 6
        );
        sizes.entrySet().stream()
             .sorted(Map.Entry.comparingByKey())
             .forEach(IO::println);
    }
}
```

This is **final language syntax** in Java 25; it does not require the source file to be a JPMS module or to have a `module-info.java` to write `import module java.base;`.

Do not confuse them:

- `import module java.base;` makes **type names** accessible in short form at compile time.
- `requires some.module;` in `module-info.java` declares **module dependencies** at the JPMS level.
- `--module-path` or the classpath specifies where to load libraries at compile/run time.

**A module import does not automatically add a missing JAR dependency.** The external module must still be present and have valid access relationships.

### Beware of type name conflicts

Importing both `java.desktop` and `java.base` can cause `List` or `Label` to collide across packages. In that case, use an explicit import or a fully qualified name:

```java
import module java.desktop;
import module java.base;
import java.util.List; // Explicitly state which List takes precedence.

class Sample {
    List<String> items = List.of("one", "two");
}
```

In large codebases, explicit imports often make dependency review easier. Module imports are useful when code needs many APIs from a single module; they should not be used merely to reduce line count if doing so hurts code readability.

## 4. Flexible constructor bodies (JEP 513)

Java 25 allows placing **certain statements before `super(...)` or `this(...)`** to validate and prepare data. The crucial condition is that the **prologue** before the superclass constructor call **must not access the instance being constructed** in disallowed ways.

Example of validating an argument before passing it to the superclass:

```java
import java.util.Objects;

class NamedEntity {
    private final String name;

    NamedEntity(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }
}

class Account extends NamedEntity {
    Account(String rawName) {
        String normalized = Objects.requireNonNull(rawName).trim();
        if (normalized.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        super(normalized);
    }
}
```

Significance: instead of cramming all validation into argument expressions of `super(...)`, constructors are allowed to use more readable statements.

Limits to remember:

- Do not call `this.someMethod()`, and do not read uninitialized instance state in the prologue.
- Do not treat this as permission to run arbitrary side effects before calling the superclass constructor.
- The syntax also supports some cases of **assigning instance fields before `super()`** so the superclass does not observe unassigned fields when calling overridable methods; Java's *early construction context* rules must still be obeyed.
- Record constructors have their own rules; do not mechanically apply every regular class example to records.

This is a **safety and readability** improvement. It does not replace validation at the service layer, API boundaries, or invariants that must be upheld by the entire object model.

## 5. Scoped Values (JEP 506): context with an explicit scope

`ScopedValue<T>` in `java.lang` is a **final** API in Java 25. It allows a block of code to access a value without passing it as a parameter through every method layer; the binding is only valid within the **dynamic scope** of the call.

Example:

```java
public class RequestContextExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void process(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId)
                .run(RequestContextExample::handle);
    }

    private static void handle() {
        IO.println("requestId = " + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        process("req-123");
    }
}
```

`REQUEST_ID` is bound only while the lambda inside `run(...)` is executing; once that block finishes or throws an exception, the scope closes automatically. Methods within the call tree that have access to the `REQUEST_ID` key can read the value, but cannot arbitrarily mutate the current binding like a `ThreadLocal.set(...)`. It can be rebound in a nested scope and restores the outer scope upon exit.

### When to choose ScopedValue over ThreadLocal?

| Situation | Assessment |
| --- | --- |
| Read-only value tied to the call lifecycle, such as a normalized request/correlation ID | Well suited for `ScopedValue` |
| Value that needs to flow through multiple layers without polluting every signature | May be appropriate if the scope is well defined |
| Value that changes repeatedly and requires `set/remove` within the same scope | Revisit the design; `ScopedValue` is not a direct replacement for mutable `ThreadLocal` patterns |
| Task submitted to an unstructured executor that runs after the original scope ends | Does **not automatically** inherit the binding; propagation must be designed explicitly |
| Business workflow resuming after a restart or across a message broker | Pass IDs via durable event/message metadata; do not use `ScopedValue` to store state |

Bindings are associated with threads. Java supports **structured sharing** for certain child-task models; that **does not mean** every virtual thread, `ExecutorService`, or callback automatically receives the value. If an application uses OpenTelemetry/Micrometer, check the library's own context-propagation mechanism; do not assign a "system-wide automatic trace propagation" role to Scoped Values.

**Immutable data and security:** use immutable values or appropriately synchronized objects; avoid placing unverified tokens or access privileges into implicit context. Scoped values are a mechanism for passing scoped data, not an authentication system.

## 6. Key Derivation Function API (JEP 510)

Java 25 promotes `javax.crypto.KDF` into the standard API (following preview rounds in earlier releases), along with a standard-compliant **HKDF** implementation. A KDF takes **keying material** along with parameters such as salt/context to derive keys for specific purposes.

Example function deriving a 256-bit AES key from existing keying material:

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.spec.AlgorithmParameterSpec;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class SessionKeyDerivation {
    static SecretKey deriveAesKey(byte[] sharedSecret, byte[] salt)
            throws GeneralSecurityException {

        byte[] context = "shop-session-v1"
                .getBytes(StandardCharsets.UTF_8);

        AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                .addIKM(sharedSecret)
                .addSalt(salt)
                .thenExpand(context, 32); // 32 bytes = 256 bits

        KDF hkdf = KDF.getInstance("HKDF-SHA256");
        return hkdf.deriveKey("AES", spec);
    }
}
```

Explanation:

- `sharedSecret` is the input keying material; its source must guarantee secrecy and sufficient entropy for the security model.
- `salt` and `context/info` separate derivation contexts according to the protocol design. Choosing/exchanging the salt value must follow the protocol and threat model.
- `deriveKey("AES", ...)` returns a `SecretKey`. That **does not encrypt data by itself**, nor does it solve key storage or key exchange.
- The API supports multiple security providers; when an algorithm/provider is unavailable, the application must handle the error explicitly.

**Do not use HKDF as a password hash in place of a password hashing algorithm with appropriate computational/memory cost.** HKDF is suited for deriving keys from already high-quality keying material; handling user passwords is a different problem. Do not hardcode secrets or write key bytes into logs/test artifacts. Decisions regarding algorithm, output length, salt, key rotation, and compliance must undergo security review.

This is an example of a **standard API that remains useful** when migrating away from custom KDF mechanisms that are hard to audit.

## 7. AOT cache: optimizing startup and warm-up with training data

Java 25 continues the AOT work from previous releases, especially **JEP 514 (Ahead-of-Time Command-Line Ergonomics)** and **JEP 515 (Ahead-of-Time Method Profiling)**. The idea is to run the application with a representative workload so the JVM collects information for subsequent launches and stores it in an **AOT cache** tailored to the application and environment.

```mermaid
flowchart LR
    A["Build artifact + JDK 25"] --> B["Training run: representative workload"]
    B --> C["Create AOT cache"]
    C --> D["Deploy app + compatible cache"]
    D --> E["Measure startup/warm-up and SLOs"]
```

A short workflow with Java 25:

```bash
# 1. Training: run a representative workload, then stop the application cleanly.
# When the application exits, the JVM can run the cache-creation step.
java -XX:AOTCacheOutput=shop.aot -jar shop.jar

# 2. Run a compatible build with the newly created cache.
java -XX:AOTCache=shop.aot -jar shop.jar
```

The example is only a **command skeleton**: `shop.jar` must exist, and the training run must actually exercise the critical code paths and then **exit normally**. For long-running server applications, there must be a controlled way to shut down after warm-up; do not wait indefinitely or measure a cache before it has been created.

Important conditions:

- The cache is tied to the **application/classpath**, **JDK release**, **OS, and CPU architecture**; whenever any of these factors changes, it must be regenerated.
- Do not assume a Java 25 cache can be reused on Java 26/27 or a deployment with a different set of JARs.
- The cache is an **optimization**, not a functional requirement. When a cache is incompatible, the application can run without the cache in an appropriate default mode.
- Measure **startup time**, **time-to-first-request**, **warm-up throughput**, **p95 latency**, and CPU/memory cost under the same workload; do not assume a cache always makes every system faster.
- Techniques that modify bytecode/class loading or use special JVM options must be tested for compatibility with the AOT cache.

In production, use caches generated from **controlled builds and runtime images**, verifying artifact integrity and rollback capability. Never train with requests containing secrets and assume the cache is data-harmless; review what the build/training environment records.

## 8. JFR: observing instead of guessing about performance

**Java Flight Recorder (JFR)** is a widely used JVM observability tool. Java 25 includes improvements such as **JEP 518 (JFR Cooperative Sampling)** and **JEP 520 (JFR Method Timing & Tracing)**, improving sampling reliability and targeted method investigation when needed.

### Creating a recording for comparison

Suppose a Java 25 application is running and you know its PID:

```bash
# Replace <pid> with the JVM PID; run in an authorized environment.
jcmd <pid> JFR.start name=upgrade-check settings=profile \
    duration=60s filename=upgrade-check.jfr

# After the recording finishes:
jfr summary upgrade-check.jfr
jfr print --events jdk.CPULoad,jdk.GarbageCollection upgrade-check.jfr
```

In real systems, commands and permissions may differ across operating systems/containers. `settings=profile` collects more information than the default; you must control duration, file size, access permissions, and overhead. Do not use production paths/recordings as exercises without authorization.

### What should be observed?

| Question | Relevant JFR data or measurements | Caution in drawing conclusions |
| --- | --- | --- |
| Why is startup slow? | Class loading, compilation, allocation, CPU profile | Whether AOT actually helps on the real workload |
| Why did p99 latency increase? | GC pauses, blocked/waiting threads, allocation hotspots | End-to-end request latency may include I/O outside the JVM |
| Is a method taking too long? | Targeted method timing/tracing configuration | Wall-clock duration is not the same as CPU time |
| Did the upgrade increase CPU? | CPU sampling, CPU load, complementary native/system metrics | Concurrency and input data must be held constant |
| Is memory increasing? | Allocation, GC, live set, heap/GC logs | Do not treat peak heap alone as proof of a memory leak |

**JFR Method Timing & Tracing** enables targeted tracking of methods of interest; enable it selectively, because tracing every method in detail can add substantial overhead. **JFR CPU-Time Profiling** from JEP 509 is *experimental* in Java 25, so if your policy permits only stable components, do not rely on it as a mandatory observability tool. Standard JFR events for CPU/GC/threads and the already-stable sampling mechanisms remain sufficient to begin investigations.

JFR and application metrics complement each other. JFR reveals what happens **inside the JVM**; logs/traces/Micrometer or APM show **business requests**, dependencies, network activity, and outcomes. Do not conclude a service-boundary defect from a single JVM stack trace alone.

## 9. Optimizing object footprint and garbage collectors

Java 25 promotes **Compact Object Headers (JEP 519)** to a formal product option, though it remains **disabled by default in JDK 25**. It can reduce object header size, increase data density, and lower heap pressure, particularly in applications that allocate many small objects.

Example **for benchmarking only** on a supporting HotSpot/JDK 25 build:

```bash
java -XX:+UseCompactObjectHeaders -jar shop.jar
```

Actual gains depend on object sizes, heap, allocation rate, and the application. Compare **heap footprint, allocation, GC pause, throughput, and CPU** with the flag enabled vs. disabled under the same load. When using agents, Unsafe, or libraries sensitive to object layout, test compatibility carefully.

Java 25 also finalizes **Generational Shenandoah GC (JEP 521)**. This is a collector option suited for pause-reduction goals, not a guarantee of being "the fastest":

```bash
java -XX:+UseShenandoahGC \
     -XX:ShenandoahGCMode=generational \
     -jar shop.jar
```

Things to avoid:

- Do not switch GCs for every service merely because a new JDK offers another collector; benchmark **throughput**, **CPU**, **heap**, and **tail latency**.
- Do not overlook support from your JDK distribution, OS/CPU, and container configuration.
- Do not blindly carry over deprecated JVM flags in startup scripts. Check warning logs and release notes for the **exact JDK you are running**.
- Do not assume Java 25's defaults will remain the defaults in newer JDKs; runtime policies continue to evolve.

## 10. Preview, incubator, and experimental: know them to avoid wrong dependencies

Java allows testing new ideas across different maturity stages. When selecting only knowledge that **remains stable for practical adoption**, mark them separately:

| Category in JDK 25 | Examples | Modern approach |
| --- | --- | --- |
| **Final/permanent** | JEP 511, 512, 513, 506, 510 | Can be considered for Java 25 production code where appropriate |
| **Delivered JVM/JDK features** | AOT, JFR 518/520, object headers, Shenandoah | Evaluate according to workload and actual options |
| **Preview** | JEP 470, 502, 505, 507 | Can be studied for future direction, but do not turn into a stable Java 25 contract |
| **Incubator** | JEP 508 Vector API | Not present by default in `java.base` as a final API |
| **Experimental** | JEP 509 JFR CPU-Time Profiling | Use only in controlled experiments if the environment allows |
| **Removed** | 32-bit x86 port per JEP 503 | Do not design new systems on a removed platform |

Some APIs may **change status or usage in JDK 26/27 and later releases**. If you must use them, consult the JEP/documentation of the target JDK at deployment time; do not copy preview code written for `--release 25` and expect it to compile indefinitely.

Note also: **preview language features** require `--enable-preview` at the appropriate compile/run steps; incubator modules have their own opt-in mechanism. Because this lesson prioritizes stable knowledge, **the core hands-on examples do not require `--enable-preview`**.

## 11. Choose features by need, not by novelty

| Need | What to choose first? | When to skip? |
| --- | --- | --- |
| Writing a test snippet/CLI of a few dozen lines | Compact source file | Multi-module apps needing clear classes/APIs |
| Importing many types from the same JPMS module | `import module ...;` | Prone to name conflicts or requiring explicit dependency review |
| Constructor validation before `super(...)` | Flexible constructor bodies | Invariants that belong in a service/factory rather than a constructor |
| Read-only context within a call chain | `ScopedValue` | Tasks running outside scope or retries after restart |
| Deriving keys from keying material | `KDF`/HKDF with security review | Hashing user passwords or when key management is not yet designed |
| Slow startup/warm-up | AOT cache + benchmark | Unstable build/runtime, unrepresentative training workload |
| Unclear CPU/GC/latency bottleneck | JFR + metrics/traces | Unbounded tracing of all methods |
| Heap with many small objects | Evaluate compact object headers | No evidence of memory pressure |
| Sensitive to GC pauses | Compare generational Shenandoah against current collector | No measurable SLOs or workload yet |

**The value of upgrading** is not using every JEP. An organization can adopt JDK 25 solely for newer runtime support, better performance on measured workloads, and security patches, and then selectively adopt language/library APIs where appropriate.

## 12. Verifiable JDK upgrade workflow

Upgrading Java affects many layers: source, bytecode, libraries, reflection, TLS, GC, JVM options, containers, and observability tools. Perform it on a test branch:

### Step 1 — Inventory and freeze the baseline

Record the current JDK version, JDK vendor/build, operating system, architecture, dependency versions, Gradle/Maven plugins, flags, container base image, test results, and application SLOs.

```bash
java -version
javac -version
java --list-modules
java -XshowSettings:properties -version
```

Save the **exact build**, not just "Java 25"; differences between GA and security updates can be critical for security and compatibility.

### Step 2 — Upgrade the toolchain and inspect code

If you want to compile targeting Java 25, use a JDK 25 toolchain and `--release 25` or the corresponding build-tool configuration. Maven example:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
```

**Runtime JDK 25 and Java 25 bytecode target do not have to be the same.** If your library must still run on Java 21, compile with `--release 21` using an appropriate toolchain and use only APIs available in Java 21. New Java 25 APIs like `ScopedValue` and `KDF` cannot be placed into a Java 21 library while preserving the same compatibility.

Check whether existing libraries/frameworks support Java 25—especially bytecode enhancement, reflection, annotation processors, JNI/native libraries, test runners, and monitoring agents. Use `jdeps` or build-tool reports to find dependencies on JDK internals rather than relying on the program "still running" on one machine.

### Step 3 — Run semantically meaningful tests

- Unit tests, integration tests, contract tests, and data serialization/deserialization tests.
- TLS/certificate tests, crypto providers, timezone/locale checks, and error-handling paths where relevant.
- Startup, shutdown, scheduled jobs, virtual threads/thread pools, and context-propagation tests.
- Tests **without preview flags** if the product intends to rely solely on final APIs.
- Tests on the same image/container/architecture as production, not just on a laptop.

### Step 4 — Compare with metrics

Measure under the same workload:

| Metric | Old JDK baseline | JDK 25 candidate | Conclusion |
| --- | --- | --- | --- |
| Startup to health-ready | Not measured | Not measured | Not evaluated |
| Time-to-first-useful-request | Not measured | Not measured | Not evaluated |
| Throughput at target load | Not measured | Not measured | Not evaluated |
| p50/p95/p99 latency | Not measured | Not measured | Not evaluated |
| CPU, allocation, heap, GC pauses | Not measured | Not measured | Not evaluated |
| TLS/security compatibility | Not checked | Not checked | Not evaluated |
| Error rate, timeout, recovery | Not measured | Not measured | Not evaluated |
| JFR/observability health | Not checked | Not checked | Not evaluated |

Do not fill in fabricated numbers. A startup improvement from AOT does not prove throughput increased; a GC with lower p99 may trade off higher CPU. Read the whole system and decide against SLOs.

### Step 5 — Release with a rollback path

Build the image and AOT cache (if used) from the **current build**, and verify rollout/canary, alerting metrics, and rollback capability. When rolling back to another JDK version, **do not reuse an incompatible AOT cache**. Keep release notes, test evidence, and configuration changes with the deployment commit.

## 13. Three hands-on exercises you can do right now

### Exercise A — Run a compact source file and expand it into a class

1. Create `Hello.java` with `void main()` and `IO.println()`.
2. Run `java Hello.java` with JDK 25; do not enable preview.
3. Use `List` and `Stream` inside the compact source file to observe `java.base` auto-import.
4. Convert it into `public class Hello` and use `import module java.base;`; compare semantics, testing, and code organization.

**Explain:** the difference between reducing declaration ceremony and managing packages/modules in real projects.

### Exercise B — Scoped context propagation and key derivation

1. Write a `ScopedValue<String>` holding a request ID and bind it with `where(...).run(...)`.
2. Read the ID in a method called several layers deep; after the scope, check `isBound()` to confirm the binding is gone.
3. Try rebinding in a nested scope and verify restoration of the outer value.
4. Write an HKDF function as in Section 6 using **non-sensitive dummy** keying material/salt; verify the 32-byte output length and deterministic repeatability for the same inputs (given a provider with the same algorithm).
5. Write down why `ScopedValue` does not automatically propagate across queues/restarts and why HKDF is not a password hash.

**Explain:** the validity scope of data and the security boundaries of cryptographic APIs.

### Exercise C — Compare JDK 25 with/without AOT and inspect JFR

1. Pick an application with a stable startup path and a reproducible training workload.
2. Measure startup/warm-up **without AOT** under the same JDK 25 build and JVM configuration.
3. Generate a cache with `-XX:AOTCacheOutput`, execute a representative workload, and shut down cleanly.
4. Run the same build with `-XX:AOTCache`, measure startup/warm-up again, and confirm in JVM logs that the cache was actually used.
5. Capture a short JFR recording with `jcmd`, and use `jfr summary` or JFR tools to inspect class loading/GC/CPU.
6. Report the comparison across multiple runs rather than a single measurement. If AOT does not improve results, formulate hypotheses regarding training, classpath, or workload.

**Explain:** an AOT cache is not a universal bytecode file shared across all JDKs; JFR provides evidence for verification, not a substitute for fair benchmarking.

## 14. Misconceptions to avoid

**"Java 25 is an LTS release, so every JEP in Java 25 is stable."** False. The release simultaneously contains final, preview, incubator, and experimental features. Choose based on the status of **the specific JEP/API itself**.

**"Compact source files replace classes and build tools."** False. They are useful for small programs; large applications still need proper module architecture, dependencies, tests, and packaging.

**"import module automatically adds JARs or declares requires."** False. The import syntax does not replace the module path, classpath, or dependency graph.

**"ScopedValue is the new ThreadLocal, so any async thread sees the value."** False. Bindings are scoped and inheritance has limits; unstructured tasks, other processes, or restarts do not automatically receive the context.

**"Calling KDF once gives you a secure encryption system."** False. Key derivation is only one step in cryptographic design alongside material source validation, protocol design, key storage, algorithm choice, and rotation.

**"An AOT cache always improves performance."** False. Gains must be measured, and the cache must be compatible with the build/JDK/platform.

**"The more JFR Method Tracing, the better."** False. Enable it only for specific questions and constrain overhead, duration, and recorded data.

**"JDK 25 uses compact object headers by default."** Incorrect for **JDK 25**: the feature is a product option that must be enabled explicitly; in newer JDK releases defaults may change.

## 15. Version-specific references

Sources to consult directly when writing code or making upgrade decisions:

- [JDK 25 Release Notes — Oracle](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): JEP list and compatibility, removal/deprecation changes.
- [Java 25 Language Changes](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): final/preview language features.
- [Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html): compact source programs, `IO`, and auto-import.
- [Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html): import-on-demand and handling ambiguous types.
- [Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): prologue/early construction rules.
- [ScopedValue API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): scope, binding, and structured sharing.
- [KDF API — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): `KDF`, `deriveKey`, and provider handling.
- [Java 25 Launcher Options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): AOT cache and JVM flags.
- [jcmd — Java 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): creating JFR recordings.
- [Java 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): upgrade risks and differences.

**Conclusion:** Java 25 is worth learning because it combines **already-stable** improvements for everyday programming (compact source files, module imports, flexible constructors, ScopedValue, KDF) with **operationally measurable** tools (AOT cache, JFR, JVM memory/GC options). Applying modern Java well does not mean chasing every preview; it means choosing sufficiently mature features, testing compatibility, and measuring outcomes on real workloads before deployment.
