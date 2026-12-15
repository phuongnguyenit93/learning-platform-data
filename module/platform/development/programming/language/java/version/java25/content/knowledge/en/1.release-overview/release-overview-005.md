# Map of Java 25 Language, API, JVM, Observability, and Performance Changes

**Java 25** is a long-term support (LTS) Java/JDK release shipped in September 2025. Java 25's value lies not in any single syntax addition, but in the simultaneous maturation of the language, APIs for modern applications, JVM optimization mechanisms, performance-recording tools, and build/deployment workflows. For instance, developers can write a concise source program, pass request context via `ScopedValue`, derive keys with the KDF API, warm up the application with an AOT cache, and observe execution flows with Java Flight Recorder (JFR).

This lesson belongs to the **Java 25 Overview** chapter of the **JAVA_VERSION_JAVA25** module. The content guides learners through capabilities that **remain useful in modern Java development**, covering compact source files, module imports, flexible constructor bodies, ScopedValue, the Key Derivation Function API, AOT cache, JFR, and JDK upgrade impact assessment.

**Content selection principle:** present only solutions that remain appropriate to use or evaluate today. Features in **preview, incubator, or experimental status in JDK 25** are clearly marked as controlled trial tracks, **not** presented as production-ready stable APIs. This lesson does not encourage relying on withdrawn preview mechanisms or continuing to use obsolete APIs simply because they existed in Java's history.

> **Version scope:** statuses such as "final", "preview", and "incubator" in these tables describe **JDK 25**, not a guarantee that the status remains unchanged across all future JDK versions. When deploying on a newer JDK, check the documentation for the exact version running. Commands that measure or generate caches are practical instructions, not benchmark results measured on the learner's machine.

## 1. Learning objectives and how to read the map

After completing this lesson, you will be able to:

1. Classify Java 25 changes into **language**, **API/library**, **JVM/runtime**, **observability/JFR**, **performance**, and **compatibility**.
2. Distinguish **final/permanent** features from **preview**, **incubator**, and **experimental** ones, and choose appropriate adoption levels.
3. Write Java 25 examples for compact source files, module imports, flexible constructor bodies, and scoped values.
4. Understand the purpose of `javax.crypto.KDF`, how to use HKDF in the right context, and why it is not a user-password hash.
5. Create and use an AOT cache from a representative training run, and compare startup/warm-up against a no-cache baseline.
6. Use JFR to investigate CPU, allocations, GC, and method timing, while recognizing the limits of sampling observability.
7. Build a verifiable and reversible Java 21 → Java 25 upgrade checklist.

### 1.1. Overall diagram

```mermaid
flowchart LR
    J["JDK 25"] --> L["Language<br/>JEP 511, 512, 513"]
    J --> A["APIs<br/>ScopedValue, KDF"]
    J --> R["Runtime/JVM<br/>AOT, object headers, GC"]
    J --> O["Observability<br/>JFR sampling, method trace"]
    J --> M["Compatibility<br/>toolchain, native, libraries"]
    L --> X["Modern Java applications"]
    A --> X
    R --> X
    O --> X
    M --> X
```

**Successful optimization does not mean merely switching JDKs:** verify with correctness tests, compatibility tests, startup/warm-up/throughput/latency benchmarks, and JFR evidence. Upgrading the JDK can improve runtime behavior without source changes; new syntax should only be adopted when it delivers clear value.

## 2. Classify feature status before using

| Status in JDK 25 | Practical meaning | Recommendation |
|---|---|---|
| **Final / Permanent** | Language/API has been standardized or delivered into the official release | Safe to adopt in production code after verifying compatibility and library policies |
| **Product / implementation feature** | Official JVM/JDK enhancement; may require a JVM flag to enable | Use with measurement and observation; do not assume enabled by default |
| **Preview** | Design under evaluation; requires explicit flag opt-in where applicable | Trial in labs/PoCs; avoid long-term dependency without an approved risk policy |
| **Incubator** | API located in an incubating module, subject to change across releases | Use only in controlled experiments; do not build stable public contracts on incubator APIs |
| **Experimental** | Tooling- or VM-level experimental capability | Use only under supported platform conditions, measuring overhead and verifying reliability |
| **Removal / migration change** | Legacy platform port or option has been removed | Audit dependencies before upgrading; do not try to restore the removed mechanism |

A preview feature **does not automatically become final just because it has previewed multiple times**. The Java compiler requires `--enable-preview` with `--release 25` or `-source 25` when compiling code that uses preview language features, and the corresponding runtime also requires `--enable-preview`. Do not use JDK 25 preview syntax under older build targets expecting it to work.

Example compiling/running a test **only when genuinely using a preview feature**:

```bash
javac --release 25 --enable-preview PreviewDemo.java
java --enable-preview PreviewDemo
```

By contrast, Java 25's **final** language features do not require those flags.

## 3. Map of key Java 25 JEPs

### 3.1. Language

| JEP | Change | JDK 25 Status | Meaning |
|---|---|---|---|
| **511** | Module Import Declarations | Final | One import declaration pulls in packages exported by a module |
| **512** | Compact Source Files and Instance Main Methods | Final | Write small programs without class boilerplate |
| **513** | Flexible Constructor Bodies | Final | Validate/prepare data before `super(…)` or `this(…)` within safety rules |
| **507** | Primitive Types in Patterns, `instanceof`, `switch` | **Third Preview** | Enables primitives in pattern matching; not final syntax in JDK 25 |

The three JEPs 511/512/513 are the language features to prioritize learning for long-term use. For JEP 507, note the direction and test with preview flags without requiring every project to turn them on.

### 3.2. APIs and libraries

| JEP | Change | JDK 25 Status | Selection guidance |
|---|---|---|---|
| **506** | Scoped Values | Final | Pass read-only context across a dynamic scope, especially in concurrent apps |
| **510** | Key Derivation Function API | Final | Derive keys with mechanisms like HKDF via a standard API |
| **505** | Structured Concurrency | **Fifth Preview** | Trial managing subtask groups with clear lifecycles; not final in JDK 25 |
| **502** | Stable Values | **Preview** | Trial deferred-yet-stable initialization; do not treat as a final contract |
| **470** | PEM Encodings of Cryptographic Objects | **Preview** | Trial encoding/decoding PEM keys and certificates via a new API |
| **508** | Vector API | **Tenth Incubator** | Research SIMD/hot loops; not yet a standard long-term API |

Invest first in **ScopedValue** and **the KDF API**, then expand to experimental features when specific needs arise.

### 3.3. JVM, performance, tooling, and platform

| JEP | Change | What to pay attention to |
|---|---|---|
| **514** | Ahead-of-Time Command-Line Ergonomics | Simplifies creating an AOT cache from a training run |
| **515** | Ahead-of-Time Method Profiling | Profile data from training helps JIT warm up earlier |
| **519** | Compact Object Headers | Official JVM option reducing header overhead; **not enabled by default** in JDK 25 |
| **521** | Generational Shenandoah | Generational optimization of the Shenandoah garbage collector |
| **509** | JFR CPU-Time Profiling | **Experimental**, focused on more accurate CPU-time profiling on Linux |
| **518** | JFR Cooperative Sampling | Improves stability and reduces bias in stack sampling |
| **520** | JFR Method Timing & Tracing | Adds JFR instrumentation tools to measure/trace methods |
| **503** | Remove the 32-bit x86 Port | Compatibility change: JDK 25 drops the 32-bit x86 port |

The AOT/JFR/compact object headers group does not require source changes. Effectiveness depends on workload, JVM configuration, OS, CPU architecture, and drivers/libraries. Never quote a single "default speedup percentage" across all applications.

## 4. Compact Source Files and instance `main` — JEP 512 (Final)

Small Java programs used to require a class declaration and `public static void main(String[] args)`. Since Java 25, you can write a **compact source file** with an instance `main`:

```java
// File: Hello.java
void main() {
    IO.println("Hello Java 25!");
}
```

Run directly:

```bash
java Hello.java
```

This is a **final capability in JDK 25**, needing no `--enable-preview`. `IO` resides in `java.lang` and offers convenient methods like `IO.println(…)` and `IO.readln(…)`. In Java 25, bare `println(…)` calls **are not automatically static-imported** as in some earlier previews; use `IO.println(…)` or add an explicit static import.

File-level members belong to an implicitly declared class:

```java
// File: Report.java
String summarize(int count) {
    return "Processed " + count + " records";
}

void main() {
    IO.println(summarize(5));
}
```

**When to use:** learning examples, small CLIs, data-inspection scripts, algorithm exercises, single-file programs, prototypes. **When not to overuse:** enterprise applications needing public APIs, module boundaries, multiple classes, dependency injection, and clear build conventions. Compact source files do not replace class-based design or the Java Platform Module System.

### 4.1. Compatibility with source level

A project can run on JDK 25 while still compiling with `--release 21` to remain runnable on Java 21. In that setup, code using new Java 25 syntax **will not** compile under release 21. Distinguish:

- **Runtime JDK:** the JVM executing the application.
- **Compiler JDK:** the JDK running the compiler.
- **Target release:** the set of language/API features the compiler permits.

Moving to JDK 25 does not mean switching the entire source level immediately. Teams can upgrade the runtime first and adopt new syntax only once build and deployment targets are ready.

## 5. Module Import Declarations — JEP 511 (Final)

`import module M;` imports public types from **the packages exported by module `M`**, without requiring the source file itself to be a module.

```java
// File: CollectionsDemo.java
import module java.base;

public class CollectionsDemo {
    public static void main(String[] args) {
        List<String> items = List.of("Java", "JFR", "AOT");
        Map<String, Integer> lengths =
                items.stream().collect(Collectors.toMap(
                        String::toString, String::length));
        System.out.println(lengths);
    }
}
```

`java.base` exports the packages containing `List`, `Map`, and `Collectors`. The Java compiler resolves names against that imported set. In compact source files, public types from `java.base` are already imported on demand in a similar way, so `import module java.base;` is typically unnecessary there.

**Important clarifications:**

1. Module import is a **source-level type-name import** mechanism; it does not automatically add `requires` to a named module's `module-info.java`.
2. Only **exported** packages are imported through a module; it never opens access to internal JDK or library classes.
3. If multiple packages define classes with the same simple name, explicit imports or fully qualified names may be needed to avoid ambiguity.
4. An application on the classpath does not become a modularized JPMS application simply by using `import module`.

**When to use:** lessons, short source files, utilities centered on a clear module's APIs. **When to keep traditional imports:** large libraries needing explicit dependency visibility, avoiding broad imports or same-name class collisions.

## 6. Flexible Constructor Bodies — JEP 513 (Final)

Previously, an explicit `super(…)` or `this(…)` call had to come first in a constructor body. Java 25 permits certain validation/computation statements **before** that call, provided they do not violate safety rules for partially initialized objects.

```java
class Account {
    Account(String accountCode) {
        if (accountCode.isBlank()) {
            throw new IllegalArgumentException("Blank code");
        }
    }
}

class PremiumAccount extends Account {
    private final int points;

    PremiumAccount(String code, int initialPoints) {
        if (initialPoints < 0) {
            throw new IllegalArgumentException("Points must be non-negative");
        }
        String normalized = code.trim();

        super(normalized);

        this.points = initialPoints;
    }

    int points() {
        return points;
    }
}
```

The example validates `initialPoints` and normalizes `code` before invoking the superclass constructor, avoiding constructing an object partway before rejecting invalid inputs. In specific cases, Java 25 also allows assigning certain instance fields before `super(…)` within language constraints.

**Critical restrictions:** the prologue before `super(…)` must not arbitrarily reference `this` or invoke instance methods on the uninitialized object. Do not treat this as license to leak the object under construction, start threads, or access incomplete state.

**When to use:** argument checks, data normalization, or safe pre-computation before constructor chaining. There is no need to rewrite existing sound constructors merely to adopt the new syntax.

## 7. Primitive patterns in `instanceof` and `switch` — JEP 507 (Third Preview)

JDK 25 continues experimenting with pattern matching for primitive types. This is the **third preview**, distinct from the three final language JEPs above.

The core goal is a more uniform Java when matching values and types, including primitive conversion checks, primitive type patterns, and expanded `instanceof`/`switch`. Because it remains preview in JDK 25, **do not choose it as default syntax for codebases requiring long-term binary/source compatibility**.

If a team wishes to evaluate it:

- Isolate experiments to a separate module/source set.
- Enable `--enable-preview` at both compile and run time for **the exact JDK 25**.
- Add boundary tests for narrowing conversions, out-of-range values, and `switch` behavior.
- Document the risk of API/syntax changes in subsequent JDKs.

Systems needing ordinary primitive handling can continue using existing `switch`/`if` and record patterns finalized in prior releases. Do not turn on preview merely because a change appears in release notes.

## 8. ScopedValue — JEP 506 (Final): context over a dynamic scope

`ScopedValue<T>` lets a method share a value with methods called deeper **within a controlled execution scope** without passing parameters through every layer.

```java
// File: ScopedContextDemo.java
public class ScopedContextDemo {

    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void doWork() {
        System.out.println("requestId=" + REQUEST_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-25").run(() -> {
            doWork();
        });

        // Outside run(), REQUEST_ID is no longer bound.
        System.out.println(REQUEST_ID.isBound()); // false
    }
}
```

**Differences from ThreadLocal:**

| Aspect | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Best-suited purpose | Scoped context, mostly read-only data | Mutable per-thread state |
| Lifecycle | Bound within `run(…)`/`call(…)` and ends automatically | Must manage set/remove carefully to avoid leaks |
| Rebinding | Can bind a new value in a nested scope and restore on exit | Usually must save and restore manually |
| Virtual-thread suitability | Yes, especially when paired with controlled task structure | Usable, though memory/lifecycle require attention |
| Propagation to other threads | **Not automatic across arbitrary executors** | Not automatic by default |

**Common pitfall:** ScopedValue bindings are per-thread. They can be shared with child threads when using a **supporting structured concurrency mechanism**, but are not automatically propagated to arbitrary `new Thread(…)` instances or thread pools. Do not substitute it for context propagation across messaging, custom executors, or tracing without tests.

Example rebinding in a nested scope:

```java
static final ScopedValue<String> LOCALE =
        ScopedValue.newInstance();

static void render() {
    System.out.println(LOCALE.get());
}

static void demo() {
    ScopedValue.where(LOCALE, "vi-VN").run(() -> {
        render(); // vi-VN

        ScopedValue.where(LOCALE, "en-US").run(
                () -> render()); // en-US

        render(); // vi-VN
    });
}
```

**When to use:** immutable request context, tenant identifiers, computation configuration, or read context spanning many method layers with clear bounds. **What to avoid:** stuffing mutable shared state into ScopedValue or using it as a global state store. ScopedValue is a *binding* sharing mechanism, not an automatic authorization or secret-management solution.

### 8.1. ScopedValue and Structured Concurrency: different stability levels

In JDK 25, **Scoped Values are final**, while **Structured Concurrency (JEP 505) is in Fifth Preview**. You can use ScopedValue in production with final semantics **without** enabling preview. If testing structured task scopes alongside it, review preview policies, build flags, and version maintainability.

Never write that "`--enable-preview` is required to use ScopedValue"—that is false for JDK 25.

## 9. KDF API — JEP 510 (Final): standard key derivation

JDK 25 adds `javax.crypto.KDF` and companion classes to express **Key Derivation Functions** directly through the Java Cryptography Architecture. A typical example is **HKDF-SHA256**, taking keying material, salt, and context info to derive a new key.

```java
// File: KeyDerivationDemo.java
import java.security.spec.AlgorithmParameterSpec;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class KeyDerivationDemo {

    static SecretKey deriveAesKey(
            byte[] inputKeyMaterial,
            byte[] salt,
            byte[] contextInfo) throws Exception {

        KDF hkdf = KDF.getInstance("HKDF-SHA256");

        AlgorithmParameterSpec params =
                HKDFParameterSpec.ofExtract()
                        .addIKM(inputKeyMaterial)
                        .addSalt(salt)
                        .thenExpand(contextInfo, 32);

        return hkdf.deriveKey("AES", params);
    }
}
```

This uses **Java 25's official API**, needing no third-party library solely to call HKDF when supported by the provider. The example assumes `inputKeyMaterial` is securely generated and managed keying material, not a user password string.

**Do not equate KDF with password hashing:**

- **HKDF** is typically used to derive related keys from keying material with sufficient entropy, alongside properly designed salt and context info.
- **Password hashing** requires an appropriate brute-force-resistant mechanism—such as Argon2id, scrypt, or PBKDF2—per security policy and vetted libraries. Never feed a raw password into HKDF and call the result "safely hashed passwords."
- **Encryption** is a separate step: deriving a `SecretKey` does not encrypt data. Using AES/GCM also requires nonces, authenticated encryption, key lifecycle management, and key rotation.

Never log sensitive salts, raw keying material, derived keys, or secret parameters. In production systems, coordinate with KMS/HSM, vaults, providers, and organizational crypto policies.

### 9.1. PEM encoding — JEP 470 remains Preview

Java 25 includes an API to encode/decode cryptographic objects to/from PEM, but **only in preview**. It is a helpful direction for key/certificate management, yet compatibility must be evaluated before building contracts on a preview API. Production software needing stability can continue using existing JDK crypto/certificate APIs and supported security libraries without prematurely migrating to PEM preview.

## 10. Stable Values and Vector API: know them, don't make them the core foundation yet

**Stable Values (JEP 502)** aims to support lazily initialized immutable data that the JVM can optimize similarly to `final` fields. In **JDK 25 this is a preview API**. Study it where lazy initialization is needed and gains are measured, not as a mandatory replacement for every `static final` field.

**Vector API (JEP 508)** is in **Tenth Incubator**. It expresses SIMD operations using vector species on supporting hardware. Only trial it after profiling pinpoints a compute-loop bottleneck and benchmarking confirms real gains. Vector-style code is not guaranteed to beat scalar code: outcomes depend on CPU, data, array sizes, operation suitability, and JIT compilation.

**Structured Concurrency (JEP 505)** is in **Fifth Preview**. It is conceptually valuable for managing concurrent task groups, cancellation, and error propagation, but **do not present Java 25's preview API as a final production public API**. The immediately applicable takeaway is the principle of task lifecycle management, avoiding orphaned child tasks, and handling errors/cancellation cleanly.

## 11. AOT cache: JEP 514 and 515 — optimizing startup/warm-up

A Java application typically goes through startup, class loading/linking, framework initialization, and JIT warm-up. HotSpot's **AOT cache** leverages a **training run** to record useful information for subsequent launches. Java 25 improves two parts:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** streamlines cache creation into a common workflow covering training and assembly.
- **JEP 515 — Ahead-of-Time Method Profiling:** uses method execution profiles from training runs to help JIT optimize earlier on subsequent startups.

```mermaid
flowchart LR
    A["Application artifact + JDK 25"] --> T["Training run<br/>Representative workload"]
    T --> C["AOT cache .aot<br/>+ method profiles"]
    C --> R["Production start<br/>-XX:AOTCache=..."]
    R --> B["Measure startup / warm-up<br/>vs. baseline"]
    B --> D{"Beneficial & compatible?"}
    D -- "Yes" --> E["Adopt cache in pipeline"]
    D -- "No" --> F["Use baseline without cache"]
```

Example for a Java application with a clear exit lifecycle:

```bash
# Training + cache creation:
java -XX:AOTCacheOutput=demo.aot -cp app.jar com.example.Main

# Use cache on the next run:
java -XX:AOTCache=demo.aot -cp app.jar com.example.Main
```

**Important:** the training run must be allowed to terminate so the process finishes building the cache. For a long-running server, establish a controlled startup-and-stop scenario rather than launching and waiting forever. In Spring Boot deployments, executable JAR structure also matters; do not assume every fat JAR behaves identically to `-cp app.jar` in plain Java apps.

For Spring Boot applications, AOT cache workflows typically **extract the executable JAR** and stop training on refresh. Follow the Spring Boot documentation matching your exact version rather than copying plain `-cp` commands verbatim.

### 11.1. Cache compatibility constraints

An AOT cache is bound to the **application artifact**, **JDK release**, **OS**, and **CPU architecture**. Changing any of these key factors requires regenerating the cache. Cache usability can also be affected by JVM options, agents, and instrumentation.

- Do not ship a cache built on one Java release or CPU architecture assuming it will work in a different environment.
- Training should avoid feeding user data or secrets if they risk being persisted into artifacts/heap state undesirably.
- Always compare **cached** and **uncached** runs with identical workloads, heap limits, CPU quotas, GC policies, and images.
- If a cache is incompatible, `auto` mode lets the app keep running without the cache, and `-Xlog:aot` verifies behavior; strict modes fail fast during debugging.

Cache diagnostics:

```bash
java -Xlog:aot -XX:AOTCache=demo.aot \
  -cp app.jar com.example.Main
```

AOT replaces neither JIT nor native images. The JVM still executes and optimizes the application at runtime; the AOT cache is a technique to cut startup/warm-up costs in suitable scenarios.

### 11.2. Measuring benefits properly

| Metric | Meaning |
|---|---|
| Cold startup | Time from process start until the application is ready |
| Time to first request | How soon the first request can be accepted and served |
| Warm-up throughput | Throughput during the initial minutes |
| Steady-state throughput | Capacity after the system warms up |
| P95/P99 latency | Impact on tail latency, especially during warm-up |
| RSS/heap/GC | Memory footprint and collector cost |
| AOT cache size | Artifact size and impact on build/deploy |
| Training time | Extra time added in CI/CD |

Do not declare a blanket "Java 25 is X% faster" across all applications. For long-lived services, startup gains may matter less than resources and training cost; for serverless/short-lived jobs, they can be significant.

## 12. Compact Object Headers — JEP 519: conditional memory efficiency

HotSpot objects contain headers describing metadata such as class identity and lock state. **Compact Object Headers** reduces header overhead on certain 64-bit HotSpot configurations. In Java 25, this is a **product feature**, though **not enabled by default**; it can be tested explicitly:

```bash
java -XX:+UseCompactObjectHeaders -jar app.jar
```

Comparative measurement:

```bash
# Baseline with identical heap limit
java -Xmx2g -Xlog:gc*:file=gc-baseline.log \
  -jar app.jar

# Trial with compact object headers
java -Xmx2g -XX:+UseCompactObjectHeaders \
  -Xlog:gc*:file=gc-compact.log \
  -jar app.jar
```

**Likely beneficial** when applications allocate and retain very large numbers of small objects (nodes, maps, records, model objects), where header overhead forms a large fraction. **Likely negligible** when memory is dominated by large arrays, off-heap buffers, or data with payloads far larger than object overhead.

Changing object layout requires checking native libraries, JNI/Unsafe, agents, and tools making assumptions about offsets/layout. Never read or write object headers directly using internal tricks; that is not a standard Java API contract. Before adopting in production, check P95/P99, RSS, live heap, GC pauses, and throughput under realistic load.

**Distinction from AOT:** compact headers target footprint/layout; AOT targets startup/warm-up. The two optimizations have distinct mechanisms and metrics—never extrapolate one benchmark result to the other.

## 13. Generational Shenandoah and GC selection — JEP 521

Java 25 continues advancing **Generational Shenandoah**. It is a collector option for workloads needing tighter control over pauses and collection behavior. However, no single GC is best for every application.

| Goal | What to measure |
|---|---|
| Prioritize pause times | Max/percentile GC pauses, tail latency |
| Prioritize throughput | RPS/operations per second, CPU |
| Large heap, many long-lived objects | Old generation occupancy, concurrent cycles, allocation |
| CPU/memory-constrained container | RSS, CPU throttling, GC frequency |
| Need stable rollout | Verified behavior across drivers, workload, and platform |

G1 is a common baseline across many HotSpot deployments; ZGC and Shenandoah each carry distinct trade-offs and costs. Never switch collectors solely because a new JEP exists. Confirm collector support on your JDK distribution, verify flags per build, and run A/B benchmarks.

JEP 503 removes the **32-bit x86** port in JDK 25: if any deployment binary or native plugin still relies on 32-bit x86, resolve platform compatibility first. Treat this not as advice to keep legacy runtimes around, but as an upgrade check.

## 14. JFR in Java 25: observing without guessing

**Java Flight Recorder (JFR)** captures operational and performance data from the JVM: CPU samples, thread states, allocations, GC pauses, class loading, I/O, and many other events depending on configuration.

JDK 25 brings three notable JFR changes:

- **JEP 518 — JFR Cooperative Sampling:** improves stack-sampling stability more safely, reducing safepoint bias.
- **JEP 520 — JFR Method Timing & Tracing:** supports observing method calls/timings via bytecode instrumentation, useful when dissecting specific methods.
- **JEP 509 — JFR CPU-Time Profiling (Experimental):** captures more accurate CPU-time samples on **Linux**, potentially including native code. This is experimental, not a cross-OS default mode.

### 14.1. Recording JFR with standard tools

From a running JVM you are authorized to inspect:

```bash
# Find the Java process PID
jcmd -l

# Record JFR for 60 seconds (replace PID)
jcmd 12345 JFR.start name=baseline settings=profile \
  duration=60s filename=baseline.jfr

# Inspect summary of the captured recording
jfr summary baseline.jfr
```

Or launch an application and start flight recording immediately:

```bash
java -XX:StartFlightRecording=filename=app.jfr,\
settings=profile,duration=60s -jar app.jar
```

Run commands only in authorized environments with the right PID/paths and matching JDK tools. Profiling carries overhead and can expose sensitive data in stacks, class/method names, or event payloads; govern access permissions, retention, and sharing of JFR files.

### 14.2. Inspecting methods with JEP 520

When a specific method is suspected of latency, JFR Method Timing & Tracing lets you select target methods to trace/time via event configuration. Enable it only for methods of interest rather than instrumenting an entire production application wholesale.

One way to test method tracing on a supporting JDK 25 environment:

```bash
java '-XX:StartFlightRecording=jdk.MethodTrace#filter=com.example.Worker::run,filename=method.jfr' \
  -cp app.jar com.example.Main

jfr view jdk.MethodTrace method.jfr
```

Filter/event configuration details may have limits or minor syntax differences across JDK builds and shells; verify exact syntax on your JDK 25 installation via `jfr`/JFR event metadata. The goal here is targeted measurement of a method, not automatic "distributed tracing" like OpenTelemetry.

**JFR method tracing** records events inside the JVM; **distributed tracing** tracks requests across multiple processes via HTTP/gRPC/message headers. The two serve different purposes and complement each other during latency investigations.

### 14.3. Experimental JEP 509 CPU-time profiling

On Linux and supporting JDK 25 builds, you can trial the `jdk.CPUTimeSample` event in a lab environment:

```bash
java '-XX:StartFlightRecording=jdk.CPUTimeSample#enabled=true,filename=cpu.jfr' \
  -jar app.jar

jfr view cpu-time-hot-methods cpu.jfr
```

This capability is **experimental**. Do not assume the event exists on Windows, macOS, or every JDK distribution; do not assume CPU-time samples replace all traditional CPU profilers. Cross-check results with overall CPU usage and independent measurements.

### 14.4. Diagnosing with the right types of evidence

| Symptom | What to inspect first |
|---|---|
| Slow startup | Class loading, init phases, AOT logs, readiness timing |
| Slow warm-up | JIT compilation, CPU, throughput, AOT training coverage |
| Rising P99 | Thread states, locks, GC, I/O, method timing |
| 100% CPU | JFR samples, hot methods, native CPU samples if available |
| Rising Heap/RSS | Allocation profiles, live objects, GC, native memory where applicable |
| Many virtual threads | Thread scheduling/blocking, structured lifecycle, task count |
| JFR shows data but APM dashboard is missing it | Check separate telemetry exporters/queries: JFR does not auto-export every event to APM |

**Do not estimate overhead by gut feel:** use identical sampling settings, duration, and load to compare JFR enabled vs. disabled. Detailed method-trace events can be heavier than ordinary sampling profiles.

## 15. Upgrading from Java 21 to Java 25: technical checklist

A safe upgrade workflow separates **runtime viability** from **adopting new features**.

### Phase A — inventory and baseline

1. Inventory JDK distributions/versions, OS/architecture, CPU/memory limits, container images, and native dependencies.
2. Check framework and library support for JDK 25 (Spring Boot, Hibernate, JDBC drivers, Gradle/Maven plugins, bytecode agents, APM, mocking/coverage).
3. Capture a baseline: startup time, readiness, throughput, P95/P99, heap/RSS, GC logs, and a representative JFR recording.
4. Audit JNI, `sun.misc.Unsafe`, reflection/internal JDK APIs, and native libraries. Review legacy JVM flags.

### Phase B — compile and test

JDK tools such as `jdeps` and `jdeprscan` help spot notable dependencies:

```bash
java -version
javac -version

# Check dependencies using JDK internal APIs
jdeps --jdk-internals app.jar

# Check usage of APIs deprecated as of the target release
jdeprscan --release 25 app.jar
```

Review actual warnings and dependency graphs; static tools cannot catch every reflective or dynamically loaded call. Continue with unit, integration, contract, Testcontainers, and smoke tests for critical business paths.

### Phase C — upgrade runtime first, language level later

You can run bytecode compiled for Java 21 on a Java 25 runtime thanks to Java SE compatibility, while still verifying libraries/agents/runtime behavior. Initially keep compiler target 21 if two environments must be supported. Only once all deployments run on 25 should you evaluate switching source to `--release 25` and using new APIs.

Never enable preview features in production builds just to "use everything in Java 25." Final features like module imports, compact source, flexible constructors, ScopedValue, and KDF already bring substantial improvements without preview flags.

### Phase D — A/B performance and rollout

```mermaid
flowchart TD
    A["Java 21 Baseline<br/>tests + metrics + JFR"] --> B["Java 25 without source/flag changes"]
    B --> C{"Correctness and compatibility PASS?"}
    C -- "No" --> D["Fix dependencies, flags,<br/>native/agent issues"]
    C -- "Yes" --> E["Measure startup, warm-up,<br/>throughput, p95/p99"]
    E --> F["Trial AOT, compact headers<br/>one change at a time"]
    F --> G["Canary / staged rollout"]
    G --> H{"SLOs stable?"}
    H -- "Yes" --> I["Roll out + retain baseline"]
    H -- "No" --> J["Roll back image/runtime<br/>per procedure"]
```

When trialing optimizations, change only **one independent variable** per pass: JDK version, AOT cache, compact headers, or GC. Changing everything at once makes it nearly impossible to attribute performance gains or regressions.

### Phase E — production protection rules

- Pin runtimes using immutable image digests/JDK builds rather than uncontrolled "latest" tags.
- Use canary/blue-green deployments with a tested rollback plan to the prior runtime or image.
- Monitor crashes, GC pauses, request errors, startup/warm-up latency, connection pools, and RSS.
- For AOT caches, rebuild automatically whenever app/JDK/OS/CPU changes; verify cache loading in logs.
- For compact object headers, verify JNI/Unsafe/agent compatibility and latency, not just heap reduction.
- For JFR, govern overhead, retention, sensitive data, and access permissions.
- Document preview/experimental decisions explicitly; avoid them by default without compelling rationale and maintenance tests.

## 16. "Use now – measure first – experiment only" matrix

| Java 25 topic | Recommendation | Why |
|---|---|---|
| Compact Source Files / instance main | Use now for short programs | Final, cuts boilerplate |
| Module Import Declarations | Use selectively | Final, helpful, though overly broad imports deserve caution |
| Flexible Constructor Bodies | Use when validation/normalization fits | Final, clarifies initialization flow |
| ScopedValue | Use for immutable scoped context | Final, must understand cross-thread limits |
| KDF/HKDF | Use when genuine key derivation is needed | Final, requires crypto policy review |
| JFR baseline/cooperative sampling | Use for performance investigations | Official tool, still monitor overhead |
| JFR Method Timing & Tracing | Measure first on target methods | Can raise instrumentation cost |
| AOT cache | Benchmark before rollout | Effectiveness depends on startup/warm-up and training |
| Compact Object Headers | Benchmark and test agents/native | Product flag, off by default in JDK 25 |
| Generational Shenandoah | Benchmark against GC SLOs | Workload-specific collector |
| Primitive patterns | PoC/preview only | Third Preview in JDK 25 |
| Structured Concurrency API | PoC/preview only | Fifth Preview |
| Stable Values, PEM API | PoC/preview only | API not final in this release |
| Vector API | Controlled lab/microbenchmarks only | Tenth Incubator |
| JFR CPU-Time Profiling | Trial on suitable Linux hosts only | Experimental |
| x86 32-bit port | Audit compatibility to drop dependency | Removed, no longer available in JDK 25 |

**Key takeaway:** not every JEP is a feature to "turn on right away." Good engineering choices start with business needs, stability status, and benchmarks.

## 17. Synthesis exercises

### Exercise 1 — Compact source file

Create `Hello.java` with only `void main()`, print three lines using `IO.println`, and run `java Hello.java` with JDK 25. Explain why `--enable-preview` is unnecessary and why bare `println` is not auto-statically imported.

### Exercise 2 — Module imports

Convert an existing example using individual imports for `List`, `Map`, and `Collectors` to `import module java.base;`. Verify the program still compiles, then answer whether `import module` adds `requires java.base` to `module-info.java`.

### Exercise 3 — Constructor validation

Write a subclass whose constructor validates a non-negative amount before `super(…)`. Identify which operations are safe before super and which are forbidden because they access an unconstructed instance.

### Exercise 4 — ScopedValue

Create `ScopedValue<String> REQUEST_ID`, bind it via `where().run()`, print it in a deeper called method, and check `isBound()` after the scope ends. Test with a separate executor and explain why you must not expect context to propagate automatically into thread pools.

### Exercise 5 — HKDF

Derive an AES key using `KDF.getInstance("HKDF-SHA256")` with securely generated lab input keying material, salt, and intentional context info. Do not print raw keys; explain how this differs from password hashing.

### Exercise 6 — AOT and warm-up

Pick a short-lived Java application, create an AOT cache, run 10 iterations with and without the cache (same machine and workload), and record median/p95 startup and variance. If no improvement appears, form hypotheses based on training workload or non-JVM startup costs.

### Exercise 7 — JFR and compact object headers

Capture a 60-second JFR recording on a workload allocating many small objects. Run baseline and `-XX:+UseCompactObjectHeaders`; compare GC/heap/RSS and tail latency. Never draw conclusions from a single measurement.

### Exercise 8 — Upgrade scenario

Write a risk table for a Java 21 → Java 25 project covering drivers, Gradle/Maven plugins, APM agents, JNI/Unsafe, flags, JVM images, and compatibility tests. Define rollback steps and canary signals to monitor.

## 18. Checklist and handoff criteria

- [ ] Have a Java 25 JEP list distinguishing final/preview/incubator/experimental.
- [ ] Do not recommend preview features as mandatory stable APIs for production.
- [ ] Successfully ran compact source with instance main on JDK 25.
- [ ] Understand that `import module` does not replace JPMS dependency declarations.
- [ ] Use flexible constructor bodies safely without referencing the object prematurely.
- [ ] Understand ScopedValue as a scope/thread-bound mechanism that does not auto-propagate across arbitrary executors.
- [ ] Distinguish KDF/HKDF from password hashing, encryption, and key management.
- [ ] Have a startup/warm-up baseline and an AOT cache experiment.
- [ ] Verify app/JDK/OS/CPU compatibility when creating and using an AOT cache.
- [ ] Measure compact object headers on vs. off while keeping workload and JVM settings consistent.
- [ ] Know how to capture JFR recordings and explain CPU sampling, cooperative sampling, and method timing.
- [ ] Do not rely on experimental JFR CPU-time profiling as a default cross-platform feature.
- [ ] Ran compatibility tests across dependencies, build tools, native/agents, and container images.
- [ ] Have a canary plan, monitoring, rollback, and reproducible benchmark records.

## Official references

To keep knowledge current, prioritize cross-checking **documentation for the actual JDK release** rather than un-updated posts about older previews:

- [JDK 25 Project / JEP Feature List](https://openjdk.org/projects/jdk/25) — release JEP list.
- [Java Language Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — final/preview language breakdown.
- [Compact Source Files and Instance Main Methods](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html) — current JEP 512 syntax.
- [ScopedValue API JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — binding, rebinding, inheritance, and limits.
- [KDF API JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html) — official key derivation API.
- [Java Cryptography Architecture Guide](https://docs.oracle.com/en/java/javase/25/security/java-cryptography-architecture-jca-reference-guide.html) — HKDF and provider examples.
- [Java 25 Launcher Options — AOT Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html) — `AOTCacheOutput`, `AOTCache`, modes, and compatibility limits.
- [Spring Boot AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html) — workflow example for Spring Boot.
- [JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — significant upgrade changes.
- [JFR / jcmd command reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) — creating and inspecting recordings.
- [JDK 25 Consolidated Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html) — language, library, JVM, and tool changes.

## Conclusion

**Java 25 is a pragmatic upgrade when you pick the stable parts and measure real impact.** Three final language changes (module imports, compact source files, flexible constructor bodies) make code cleaner and safer in the right contexts. ScopedValue and the KDF API broaden modern application patterns. AOT cache, compact object headers, Shenandoah, and JFR offer performance/observability tools that must be verified against real workloads. Preview, incubator, and experimental features are topics for bounded evaluation, not recommendations for default production code. When upgrading from an earlier JDK to 25, prioritize correctness, compatibility, observability, benchmarks, and rollback—then decide which new features to adopt.
