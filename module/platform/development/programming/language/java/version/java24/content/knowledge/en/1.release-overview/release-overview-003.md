# Map of JDK 24's 24 JEPs Across Language, Libraries, and JVM

> **Chapter:** Java 24 Overview  
> **Scope:** The 24 JEPs of the JDK 24 release, cross-referenced with usage status as of **November 2026**.  
> **Principle:** Distinguish the status **at JDK 24 release time** from the status **in newer JDKs** so you do not reuse outdated preview, incubator, or JVM-flag guidance.

## 1. Why Map All 24 JEPs?

JDK 24 was released on **March 18, 2025** with **24 JDK Enhancement Proposals (JEPs)**. These JEPs span multiple layers: Java syntax, standard APIs, experimental APIs, memory management, JVM startup, cryptography, and compatibility changes. Consequently, saying "JDK 24 has 24 new features" does **not** mean every feature is a stable API, requires a command-line flag, or speeds up every application.

This map helps answer four questions when developing on a modern JDK:

1. **Where does the feature live?** Language syntax, library, JVM/GC, security, or tooling?
2. **What was its status in JDK 24?** Final/standard, preview, incubator, or experimental?
3. **How does it apply today?** Features that were preview in JDK 24 may have become final APIs/language features in JDK 25; others are still evolving in JDK 27.
4. **What needs testing?** Compatibility, version-dependent code, measured performance, security, or packaging and deployment workflows?

### 1.1. Distribution by Area

| Area | JEP Count | Focus |
|---|---:|---|
| Java language | **4** | `instanceof`/`switch`, constructors, module imports, simple source programs |
| Libraries and concurrency | **5** | Class-File API, Stream Gatherers, Scoped Values, Vector API, Structured Concurrency |
| Security and cryptography libraries | **3** | KDF, ML-KEM, ML-DSA |
| JVM, GC, and performance | **6** | Shenandoah, object headers, G1, AOT, ZGC, virtual threads |
| Tooling, compatibility, and removal roadmap | **6** | JNI, 32-bit x86 architecture, Security Manager, `jlink`, `Unsafe` |
| **Total** | **24** | |

### 1.2. Understanding Status Labels Accurately

| Label in JDK 24 | JEP Count | Meaning for Developers |
|---|---:|---|
| **Preview** | **7** | Requires `--enable-preview` when compiling/running code using the preview feature; syntax and APIs may change across JDK releases. |
| **Incubator** | **1** | API resides in an incubator module, usually requiring `--add-modules`; not a finalized Java SE API. |
| **Experimental** | **2** | Experimental JVM/GC mechanism requiring JVM flags and real-world testing; **not equivalent** to a Java language preview. |
| **Remaining JEPs** | **14** | Changes integrated into JDK 24, including standard APIs, JVM optimizations, tooling, warnings, and removals. Some remain **configuration-dependent** or distribution-dependent mechanisms. |

The iteration count in a JEP title indicates **the number of experimental rounds for that specific feature**, not how many JDK versions remain to wait. Even a "final" JEP does not automatically guarantee compatibility with every library, monitoring agent, or JDK distribution.

## 2. Complete Map of the 24 JEPs

The tables below describe **the exact status in JDK 24**; the "Practical application and current notes" column focuses on decisions that remain relevant when selecting a JDK today.

### 2.1. Java Language Group — 4 JEPs

| JEP | Status in JDK 24 | Key Change | Practical Application and Current Notes |
|---|---|---|---|
| [488 — Primitive Types in Patterns, `instanceof`, and `switch`](https://openjdk.org/jeps/488) | **Second Preview** | Extends pattern matching and `switch` to primitive types, along with safe conversion-checking rules. | Useful when handling numeric data via patterns. **Remains Fifth Preview in JDK 27** (JEP 532); keep confined to experimental code or evaluate version compatibility explicitly. |
| [492 — Flexible Constructor Bodies](https://openjdk.org/jeps/492) | **Third Preview** | Allows certain statements to appear before `super(...)`/`this(...)`, with constraints on accessing the object under construction. | Helpful for validating arguments or initializing fields before calling the superclass constructor. **Became a standard feature in JDK 25** (JEP 513). |
| [494 — Module Import Declarations](https://openjdk.org/jeps/494) | **Second Preview** | Allows `import module ...` to import packages exported by a module. | Reduces import boilerplate in examples and code heavily using a module's APIs; still requires understanding JPMS and name conflicts. **Standard since JDK 25** (JEP 511). |
| [495 — Simple Source Files and Instance Main Methods](https://openjdk.org/jeps/495) | **Fourth Preview** | Simplifies program entry points and small-source declarations for learning and utilities. | **Standard since JDK 25**, renamed **Compact Source Files and Instance `main` Methods** (JEP 512). Usage of the `IO` class changed in JDK 25; do not copy JDK 24 preview `println(...)` examples verbatim to newer JDKs without updating. |

**Key takeaway:** In JDK 24, **all 4 language JEPs were previews**; no new language syntax in this group was finalized in JDK 24 itself. For long-lived applications, the three features standardized in JDK 25+ can be used without preview flags, while primitive patterns still require version-dependency management.

### 2.2. Libraries and Concurrency Group — 5 JEPs

| JEP | Status in JDK 24 | Key Change | Practical Application and Current Notes |
|---|---|---|---|
| [484 — Class-File API](https://openjdk.org/jeps/484) | **Final** | `java.lang.classfile` API to read, generate, and transform `.class` files, keeping pace with Java class-file evolution. | Building bytecode analysis tools, instrumentation, and build tools. Check class-file version support requirements and migration cost from ASM or existing libraries. |
| [485 — Stream Gatherers](https://openjdk.org/jeps/485) | **Final** | Adds custom intermediate transformations via `Stream.gather(...)` and `Gatherer`. | Windowing elements, prefix accumulations, bounded concurrent mapping. Usable immediately on JDK 24+; still evaluate memory usage and ordering. |
| [487 — Scoped Values](https://openjdk.org/jeps/487) | **Fourth Preview** | Shares immutable context within an execution scope, including child tasks in supported models. | Passing trace IDs and tenant/request context down deep call stacks without parameter threading. **Finalized in JDK 25** (JEP 506); prefer the standard API on JDK 25+. |
| [489 — Vector API](https://openjdk.org/jeps/489) | **Ninth Incubator** | API for vectorizing computations on SIMD-capable CPUs, in module `jdk.incubator.vector`. | Numerical computing, signal processing, and large arrays after benchmarking. **Still Twelfth Incubator in JDK 27** (JEP 537): not yet a stable Java SE API. |
| [499 — Structured Concurrency](https://openjdk.org/jeps/499) | **Fourth Preview** | Manages related concurrent subtasks as a single unit of work, improving result waiting, error handling, and cancellation. | Services calling multiple downstream sources concurrently. **Still Seventh Preview in JDK 27** (JEP 533); the API changed across preview rounds, so match documentation to the target version. |

In this group, **Class-File API** and **Stream Gatherers** are the two APIs available as final directly in JDK 24. **Scoped Values** is suited for call-scoped context; it does not directly replace every `ThreadLocal` use case, especially mutable state. **Structured Concurrency** provides task-management structure, whereas **virtual threads** provide the execution mechanism for those tasks: they solve two different problems.

### 2.3. Security and Cryptography Libraries Group — 3 JEPs

| JEP | Status in JDK 24 | Key Change | Practical Application and Current Notes |
|---|---|---|---|
| [478 — Key Derivation Function API](https://openjdk.org/jeps/478) | **Preview** | Standardized API for accessing Key Derivation Functions (KDFs), supporting algorithms like HKDF. | Deriving keys for application protocols. **Standard since JDK 25** (JEP 510); choose proper algorithm parameters, entropy sources, and protocols—do not treat KDFs as drop-in password-hashing functions out of habit. |
| [496 — ML-KEM](https://openjdk.org/jeps/496) | **Final** | Adds **Module-Lattice-Based Key Encapsulation Mechanism**, per NIST **FIPS 203**. | Supports post-quantum key encapsulation in compatible systems/protocols. Does not mean all TLS connections automatically switch to ML-KEM in JDK 24. |
| [497 — ML-DSA](https://openjdk.org/jeps/497) | **Final** | Adds **Module-Lattice-Based Digital Signature Algorithm**, per NIST **FIPS 204**. | Post-quantum digital signatures where authenticity and integrity are required; evaluate key/signature sizes, interoperability standards, and certificate lifecycles. |

**Do not equate cryptographic primitives with protocols.** ML-KEM is for establishing/transporting shared secrets, while ML-DSA is for signing/verifying. Having algorithms in the JDK is a prerequisite; achieving post-quantum connections or certificates in production also requires protocol support, peer configuration, algorithm selection, interoperability testing, and a migration roadmap. For instance, **post-quantum hybrid key exchange for TLS 1.3** was added in JDK 27 (JEP 527), which is distinct from JDK 24's JEP 496.

### 2.4. JVM, GC, and Performance Group — 6 JEPs

| JEP | Status in JDK 24 | Key Change | Practical Application and Current Notes |
|---|---|---|---|
| [404 — Generational Shenandoah](https://openjdk.org/jeps/404) | **Experimental** | Experimental generational mode for Shenandoah GC to improve throughput and memory usage on suitable workloads. | Only usable when the JDK/distribution includes Shenandoah, after GC benchmarking. **Became a product feature in JDK 25** (JEP 521); do not assume it is the enabled GC by default. |
| [450 — Compact Object Headers](https://openjdk.org/jeps/450) | **Experimental** | Shrinks 64-bit HotSpot object headers to 64 bits under supported conditions. | Can reduce heap usage for applications with many small objects. **Product feature in JDK 25** (JEP 519); **enabled by default in JDK 27** (JEP 534), so test libraries/agents and memory metrics when upgrading. |
| [475 — Late Barrier Expansion for G1](https://openjdk.org/jeps/475) | **Integrated** | Defers G1 barrier expansion to a later stage in the C2 JIT pipeline. | Internal G1 optimization; no new application API. Verify with benchmarks/JFR under real load rather than assuming a fixed speedup. |
| [483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) | **Integrated, enabled via AOT configuration** | Stores loaded/linked class state for reuse, reducing part of JVM startup and warmup work. | Useful for frequently restarted services or cold starts. JDK 25 further simplified AOT cache creation (JEP 514), so use version-matched CLI docs and measure both cache-creation time and deployment compatibility. |
| [490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) | **Integrated** | Removes non-generational ZGC mode, retaining generational ZGC. | Audit and remove unsupported legacy flags; benchmark pause times, throughput, and heap sizing after upgrading. |
| [491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) | **Integrated** | Allows virtual threads blocking inside `synchronized` to unmount from their carrier/platform thread in supported cases. | I/O-heavy services using virtual threads scale better when `synchronized` is present. Does not eliminate lock contention; native/foreign calls and other cases still warrant monitoring. |

JVM-layer improvements often bring value **without changing application code**, yet actual gains depend on workload, VM flags, and the specific JDK build. For heap or AOT optimizations, conclusions should rest solely on controlled measurements; for GC, examine tail latency and throughput rather than looking only at averages.

### 2.5. Tooling, Compatibility, and Removal Roadmap Group — 6 JEPs

| JEP | Status in JDK 24 | Key Change | Practical Application and Current Notes |
|---|---|---|---|
| [472 — Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) | **Integrated, emits warnings** | Warns on ungranted Java Native Interface usage, aligning warnings with the Foreign Function & Memory API in preparation for native-access restrictions. | Inventory JNI/JNA, native libraries, and agents; grant only required native access per current JDK docs and monitor warnings in CI. |
| [479 — Remove the Windows 32-bit x86 Port](https://openjdk.org/jeps/479) | **Removed** | Removes the Windows 32-bit x86 JDK port. | For legacy systems, plan migration to a supported 64-bit JVM/OS; do not design new deployment paths around the removed port. |
| [486 — Permanently Disable the Security Manager](https://openjdk.org/jeps/486) | **Permanently disabled** | There is no longer a way to re-enable the Java Security Manager as a sandbox mechanism in JDK 24. | Replace with OS/container isolation, service-level authorization, and input validation; remove dependencies on legacy policies/Security Manager. |
| [493 — Linking Run-Time Images without JMODs](https://openjdk.org/jeps/493) | **Integrated, depends on JDK build configuration** | Allows `jlink` to create runtime images from a JDK built to support linking without standalone JMOD files. | Reduces JDK distribution footprint in certain packaging models. **Not every JDK 24 build enables this by default**; verify distribution support and build workflows. |
| [498 — Warn upon Use of Memory-Access Methods in `sun.misc.Unsafe`](https://openjdk.org/jeps/498) | **Integrated, emits warnings** | Warns on `sun.misc.Unsafe` memory-access methods targeted for removal. | Prefer supported APIs such as `VarHandle` or the Foreign Function & Memory API depending on the use case; audit dependencies/agents still relying on `Unsafe`. |
| [501 — Deprecate the 32-bit x86 Port for Removal](https://openjdk.org/jeps/501) | **Deprecated for removal** | Marks the remaining 32-bit x86 ports for removal. | This was a historical transitional step: **JDK 25 removed the remaining 32-bit x86 ports** (JEP 503). New deployments must target supported 64-bit platforms. |

JEPs 472 and 498 primarily help **surface technical debt prior to upgrading**. Warnings about JNI and `Unsafe` do not mean every native library stopped working in JDK 24; permission flags and restriction policies must be checked against the runtime currently deployed. The two 32-bit x86 JEPs record a deprecation/removal path; running legacy ports should no longer be treated as valid deployment guidance.

## 3. Which Features Should You Learn and Adopt First?

Choices can be grouped into three tracks based on stability and practical payoff.

| Goal | Priority | Why | Checks Before Production Use |
|---|---|---|---|
| Data processing in Java Streams | **JEP 485 — Stream Gatherers** | Standard API since JDK 24 for creating stateful intermediate transformations. | Window correctness, memory bounds, ordering, efficiency vs. existing pipelines. |
| Bytecode tools, agents, builds | **JEP 484 — Class-File API** | Standard API that avoids writing custom `.class` parsers. | Class-file versions, performance, testing bytecode transformation tools. |
| High-concurrency services | **JEP 491**, paired with virtual threads (standard since JDK 21) | Reduces cases where carrier threads remain held while blocking in `synchronized`. | Throughput, lock contention, native libraries, thread dumps/JFR. |
| Immutable call-scoped context | **Scoped Values**, prefer **JDK 25+** | Standardized API, useful for trace IDs and per-request data. | Context lifecycle, no cross-request leakage, propagation to child tasks. |
| Faster startup and smaller footprint | **JEP 483, 450** and subsequent improvements | AOT cache and compact headers can bring direct workload-specific benefits. | Cold start, RSS/heap, object counts, agent compatibility, cache-creation workflow. |
| Post-quantum cryptography | **JEP 496, 497**, and standard KDF in JDK 25+ | Provides algorithms aligned with current NIST standards. | Actual protocols used, providers, payload sizes, security policies, cross-system interoperability. |
| Evaluating non-final APIs | **JEP 488, 489, 499** | Valuable for research and benchmarking, though still preview/incubator in JDK 27. | Availability by JDK, API changes, stable fallback options. |

### 3.1. Ready-to-Use Example: Batching Stream Elements

The following example runs on **JDK 24 or later**, requiring neither `--enable-preview` nor incubator modules:

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = Stream.of(1, 2, 3, 4, 5, 6, 7, 8)
                .gather(Gatherers.windowFixed(3))
                .toList();

        System.out.println(batches);
        // [[1, 2, 3], [4, 5, 6], [7, 8]]
    }
}
```

```bash
javac GatherExample.java
java GatherExample
```

`windowFixed(3)` may emit a final batch with **fewer than 3 elements**. If batch processing involves side effects such as database writes, you still must design retries, idempotency, and transaction boundaries separately; a `Gatherer` only transforms the data stream.

### 3.2. Ready-to-Use Example: Inspecting Methods in a Class File

This example uses the **standard Class-File API** from JDK 24 to read metadata without external bytecode libraries:

```java
import java.lang.classfile.ClassFile;
import java.nio.file.Files;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws Exception {
        byte[] bytes = Files.readAllBytes(Path.of(args[0]));
        var model = ClassFile.of().parse(bytes);
        model.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

```bash
javac InspectClass.java
java InspectClass GatherExample.class
```

In real tools, handle file/malformed class-file exceptions and enforce input size limits. When transforming bytecode, re-test JVM verification/linking and related attributes; being able to parse a `.class` file does not guarantee that a transformed output is valid.

### 3.3. Current-API Example: Scoped Values on JDK 25+

In JDK 24, Scoped Values was a preview feature; since **JDK 25**, this API is standard. The example below uses the final API form and is **not meant to be copied verbatim back to JDK 24**:

```java
public class RequestContextExample {
    private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

    static void process() {
        System.out.println("trace=" + TRACE_ID.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TRACE_ID, "req-42").run(RequestContextExample::process);
    }
}
```

The bound value exists **only for the dynamic scope of `run(...)`**. Do not store mutable per-request data in shared static fields; if propagating context across parallel subtasks, verify the context-inheritance rules of the concurrency API you use.

## 4. Working with Preview, Incubator, and JVM Options

### 4.1. Preview Commands Must Match the Version

If you are **experimenting with a preview feature on JDK 24 itself**, compile and run on JDK 24 with preview explicitly enabled:

```bash
# Example for a file using preview syntax in JDK 24
javac --enable-preview --release 24 PreviewExample.java
java --enable-preview PreviewExample
```

The filename illustrates the workflow, rather than the standard-API examples in section 3. **Do not treat `.class` files compiled with JDK 24 preview features as artifacts that run freely on JDK 25/26/27.** Preview bytecode is tied to its class-file version; you must recompile, re-test, and adjust syntax/APIs when moving to a newer JDK. When upgrading to JDK 25+ to use Flexible Constructor Bodies, Module Import Declarations, or Compact Source Files, you can drop the preview flag **for those finalized features**.

### 4.2. Vector API Uses an Incubator Module, Not the Preview Flag

For an example **using the Vector API on JDK 24**, the `jdk.incubator.vector` module is required:

```bash
javac --add-modules jdk.incubator.vector VectorExample.java
java --add-modules jdk.incubator.vector VectorExample
```

`--add-modules` for an incubator module solves a **different** mechanism from `--enable-preview` for preview language/API features. Because the Vector API remains incubating in JDK 27, isolate code using it behind an internal interface, validate numerical results, and benchmark across CPUs/architectures before adopting it in production.

### 4.3. JVM Experiments Do Not Automatically Yield Gains

- For **Generational Shenandoah** and **Compact Object Headers**, experimental enabling flags in JDK 24 differ from configuration in JDK 25+; consult the `java`/GC documentation for **the exact JDK version and distribution running**. Compact Object Headers is already on by default in JDK 27, so old experimental-flag instructions should not be repeated.
- For **AOT Class Loading & Linking**, the cache must reflect the class set and execution paths exercised during the training run. Mismatches in JVM flags, class path/module path, or instrumentation between training and production runs can prevent cache reuse; JDK 25+ also improved cache-creation workflows.
- For **virtual threads**, JDK 24's pinning improvement does not eliminate monitor contention; if many tasks contend on the same lock, the critical section still serializes. Inspect JFR/thread dumps alongside request throughput and carrier-thread utilization.

## 5. Reading JDK 24 from a JDK 27 Perspective (November 2026)

JDK 24 was a **release milestone**, not the final state of every JEP. To focus on knowledge that remains applicable, classify how those features evolved:

| Feature Appearing in JDK 24 | Confirmed Status in Newer JDKs | Present-Day Decision |
|---|---|---|
| Flexible Constructor Bodies (492), Module Import Declarations (494), Simple Source Files (495) | **Standard in JDK 25**: JEPs 513, 511, 512. The last was renamed **Compact Source Files and Instance `main` Methods**. | Prefer JDK 25+ syntax and documentation when writing new code; note `IO` changes. |
| Scoped Values (487), Key Derivation Function API (478) | **Standard APIs in JDK 25**: JEPs 506, 510. | Use standard JDK 25+ API documentation and test integrations against the target version. |
| Compact Object Headers (450), Generational Shenandoah (404) | **Product features since JDK 25** (JEPs 519, 521); Compact Object Headers **default in JDK 27** (JEP 534). | Do not apply JDK 24 experimental flags universally across versions; compare performance and runtime support. |
| Primitive patterns (488) | **Fifth Preview in JDK 27** (JEP 532). | Do not treat as stable Java SE syntax yet; constrain version coupling. |
| Structured Concurrency (499) | **Seventh Preview in JDK 27** (JEP 533). | Do not use JDK 24 API guides as the default template for JDK 27. |
| Vector API (489) | **Twelfth Incubator in JDK 27** (JEP 537). | Continue treating it as an incubating API and keep a fallback plan ready. |
| AOT Class Loading & Linking (483) | Subsequent AOT enhancements starting in **JDK 25** (JEPs 514/515). | Optimize using the deployed JDK's AOT workflow, measuring actual cold start and warmup. |
| 32-bit x86 ports (479, 501) | Remaining ports **removed in JDK 25** (JEP 503). | Do not rely on historical 32-bit x86 configuration guides. |
| ML-KEM/ML-DSA (496/497) | Remain foundational post-quantum algorithms; **JDK 27** added **TLS 1.3 hybrid key exchange** support (JEP 527). | Distinguish algorithm APIs from what the protocol actually negotiates. |

### 5.1. Verification Checklist When Upgrading Applications

1. **Lock the target runtime**: confirm Java version, vendor, CPU/OS architecture, and long-term support requirements. Do not assume the newest release suits every operational policy.
2. **Inventory dependencies by JEP**: tag standard APIs, preview features, incubators, HotSpot flags, and internal APIs (`Unsafe`, JNI). Search source code, third-party dependencies, and JVM startup flags.
3. **Compile and run tests on the target JDK**: cover unit, integration, serialization, bytecode instrumentation, native calls, and realistic startup/container cases. For previews, update code and recompile for the target version.
4. **Benchmark under identical workloads**: compare p50/p95/p99 latency, CPU, RSS/heap, GC pauses, throughput, startup time, and warmup. Keep workload data, resource limits, and measurement conditions constant when comparing.
5. **Verify compatibility and security**: monitor JNI/`Unsafe` warnings, confirm cryptographic providers and protocols, and eliminate assumptions about the Security Manager or removed 32-bit x86 ports.
6. **Make upgrades reversible**: record JVM configurations, benchmark outputs, and test suites; check library/framework support status before promoting to production.

### 5.2. Scenario-Based Solution Decisions

**Scenario A — Processing an event stream in batches of 500 elements:** Using `Gatherers.windowFixed(500)` is a sound choice when data is already a `Stream` and each batch is processed downstream. If you need durable state or transactional guarantees on failure, design those in the processing/queue/database layer; Gatherers do not provide automatic transactions.

**Scenario B — A virtual-thread API gateway has low throughput:** On JDK 24+, do not automatically blame every issue on `synchronized` pinning. Measure contended locks, I/O wait times, connection-pool limits, and native calls; JEP 491 addresses one specific carrier-thread pinning cause.

**Scenario C — A microservice has slow startup:** Evaluate AOT caching per JEP 483 and the improved AOT workflow in your target JDK, then measure cold starts. If the service is long-lived and rarely restarted, AOT gains may matter less than steady-state throughput optimizations.

**Scenario D — A system needs post-quantum signatures:** Look at ML-DSA (JEP 497) alongside certificate/signature formats and cross-party interoperability; if the goal is key establishment, evaluate ML-KEM (JEP 496) and supporting protocols—do not confuse signatures with KEMs.

## 6. Practical Conclusion

JDK 24 stands out for **standardizing Stream Gatherers and the Class-File API**, **improving virtual threads and garbage collectors**, **expanding AOT capabilities**, and **bringing ML-KEM/ML-DSA into the cryptographic libraries**. Other JEPs signaled future shifts in Java: preview syntax and APIs, JNI/`Unsafe` warnings, Security Manager changes, and platform removals.

When choosing a solution today, prioritize **the feature's status in the JDK you actually deploy**: use finalized APIs; manage preview/incubator features by version; evaluate JVM experiments through measurements; and avoid relying on removed options, APIs, or platform ports. This 24-JEP map is an upgrade navigation tool, not a checklist of flags to turn on all at once.

## 7. Official References

The sources below verify both **the JDK 24 catalog** and **subsequent status updates**:

1. [OpenJDK — JDK 24, 24-JEP list and release schedule](https://openjdk.org/projects/jdk/24/).
2. [Oracle — Significant Changes in JDK 24 Release](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).
3. [Oracle — Significant Changes in JDK 25 Release](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html).
4. [Oracle — Significant Changes in JDK 27 Release](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).
5. [Oracle — Java Language Changes Summary, Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).
6. [Java SE 24 API — `Gatherers`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html).
7. [Java SE 24 API — `java.lang.classfile`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/classfile/package-summary.html).
8. [Java SE 27 — `java` Command Reference](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html).

> **Content verification date:** November 29, 2026. "Preview", "Incubator", and "Experimental" designations attached to JDK 24 reflect the **historical status of that release**; current deployment recommendations have been cross-checked against JDK 25–27 documentation.
