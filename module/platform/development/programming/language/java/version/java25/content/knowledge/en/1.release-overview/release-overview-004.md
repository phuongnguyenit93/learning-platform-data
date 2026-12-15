# Choosing What to Apply Across Applications, Libraries, Services, and CLI Tools

> **Chapter:** Java 25 Overview
>
> **Objective:** Select the right Java 25 capabilities that remain valuable in modern Java development, rather than trying to force every new feature into every type of project. Distinguish final features from preview/incubator/experimental ones, backward compatibility with older Java releases, and measurable operational benefits.

## 1. Why does "using Java 25" not mean "using every JEP"?

Java 25 was released on **2025-09-16** and is a release with long-term support policies from respective JDK vendors. At the time of writing (November 2026), Java 25 is not the newest Java release; choosing a JDK must be based on the support policy, ecosystem, security requirements, and compatibility of the **vendor** in use, rather than assuming all builds share the same maintenance schedule.

A team might upgrade a **service's runtime** to Java 25 while still publishing a **library** targeting Java 21; an internal admin tool might leverage a **compact source file**, while a large application should keep explicit classes/modules; a latency-sensitive system might evaluate **Compact Object Headers** or an **AOT cache**, but must measure on a representative workload before enabling them.

Therefore, the key question is not "What features does Java 25 have?", but rather:

1. **What are we building?** A standalone application, a shared library, a long-lived service, or a CLI tool?
2. **Who controls the runtime?** Does our team control the entire JDK, or do library consumers pick their own Java version?
3. **What status is the feature in JDK 25?** Final, preview, incubator, or experimental?
4. **Is there a clear benefit?** Less boilerplate, standard security APIs, safer context propagation, faster startup, or better profiling?
5. **What is the cost?** Minimum JDK version, required JVM flags, compatibility testing, operational overhead, or API churn risk?

### Lesson outcomes

You will learn how to build a Java 25 feature selection matrix across four product types; use several final APIs properly (module imports, compact source, flexible constructors, ScopedValue, KDF); design an AOT/JFR evaluation workflow; assemble a JDK upgrade checklist; and avoid turning preview APIs or unsuitable legacy technologies into default foundations.

## 2. First filter: feature status and scope

Java 25 brings changes across the language, libraries, and JVM. The table below **focuses only on choices that make sense today**; preview items are noted to prevent misuse, not to encourage broad adoption.

| Capability | JEP | Status **in Java 25** | Why consider it |
| --- | --- | --- | --- |
| Scoped Values | **506** | Final | Carries read-only contextual data within a dynamic scope, suited to many requests/tasks. |
| Key Derivation Function API | **510** | Final | Uses standard `javax.crypto.KDF` and HKDF instead of hand-rolling key derivation algorithms. |
| Module Import Declarations | **511** | Final | Simplifies imports for sources using multiple packages exported by one module. |
| Compact Source Files and instance `main` | **512** | Final | Writes single-file programs/utilities without class boilerplate. |
| Flexible Constructor Bodies | **513** | Final | Validates data and prepares arguments before a valid `super(...)`/`this(...)` call. |
| AOT Command-Line Ergonomics | **514** | JDK feature | Simplifies creating and using an AOT cache. |
| AOT Method Profiling | **515** | JDK feature | Improves warm-up from profiles gathered during an AOT training run. |
| JFR Cooperative Sampling | **518** | JDK feature | Improves how JFR collects stack samples. |
| Compact Object Headers | **519** | JDK feature, **opt-in in JDK 25** | May reduce heap footprint under suitable conditions. |
| JFR Method Timing & Tracing | **520** | JDK feature | Supports method timing/call analysis via JFR instrumentation. |
| Generational Shenandoah | **521** | JDK feature, **explicit GC/mode opt-in** | Evaluates a GC configuration suited to a service's pause/throughput goals. |

In **Java 25**, several capabilities remain non-final: PEM Encodings (JEP 470, preview), Stable Values (502, preview), Structured Concurrency (505, fifth preview), primitive patterns in `instanceof`/`switch` (507, third preview), Vector API (508, tenth incubator), and JFR CPU-Time Profiling (509, experimental). Do not place these APIs into a library's **stable public contract** or default production deployments without an explicit risk decision. Status in JDK releases **after 25** must be re-checked against those specific releases; do not treat Java 25's preview status as a permanent conclusion.

### The "final first, preview with guardrails" rule

- **Final Java SE language/API:** suitable for new code if the Java 25 runtime/toolchain requirement is acceptable. Does not mean older Java versions can run it.
- **JVM/tooling features:** benefits depend on workload, OS, architecture, build, and flags; benchmark rather than assuming "newer is faster."
- **Preview:** may require `--enable-preview` at compile and run time, tied to the exact release; API/syntax lacks final stability guarantees.
- **Incubator/experimental:** still carries risks of package moves, API changes, or removal; suitable for time-boxed research, not a blanket foundation for all products.

Specifically, Java 25 removed the **32-bit x86** port (JEP 503). This is an environment check **when upgrading**, not an application feature to "adopt." Do not advise maintaining dependencies on the removed port.

## 3. Quick decision matrix by project type

| Capability group | **Standalone application** | **Shared library** | **Long-lived service/API** | **CLI tool / script** |
| --- | --- | --- | --- | --- |
| Compact source / instance `main` | Useful for companion utilities | Do not use for published API types | Do not replace large application structure | **Highly suitable** for small single files |
| Module import | Good when code uses many JDK packages | Use selectively; prefer explicit imports in public APIs | Convenient for code spanning many APIs | Good, reduces boilerplate |
| Flexible constructor bodies | Useful for subclasses with invariants | Useful when designing public classes | Useful for domain/entity adapters needing validation | Rarely needed |
| ScopedValue | When controlling Java 25 runtime | Avoid requiring if older Java must be supported | **Worth considering** for read-only request context | Useful if there are deep call chains |
| KDF / HKDF API | When the app genuinely needs key derivation | Only in security libraries with min JDK 25 | **Suitable** for key hierarchies/protocols with sound cryptographic design | Only when CLI handles keys; never hand-roll HKDF |
| AOT cache, method profiling | When startup/warm-up matters | **Do not bundle caches** as a library API | Worth benchmarking for serverless/scale-to-zero or frequent deploys | Useful for frequently invoked CLIs |
| Compact Object Headers / GC | Benchmark against heap behavior | Do not decide for library consumers | Trial on staging with load, GC/JFR, and rollback | Usually low priority |
| JFR sampling/method timing | Useful during profiling | Use to profile library benchmarks | **Highly suitable** for controlled production performance diagnostics | Selective for long-running CLIs |

**Reading the matrix vertically:** libraries optimize primarily for **consumer compatibility**; services prioritize **stability, context, startup, heap, and observability**; CLIs prioritize **fast startup and simple deployment**; standalone applications have more flexibility because they usually control the JDK.

## 4. Standalone applications: applying final APIs intentionally

Suppose a desktop/internal application is packaged and distributed together with Java 25. The team controls both the JDK and installation, so final APIs can simplify code, though there is no need to rewrite all already-stable code.

### 4.1. Module imports for code spanning many packages

Starting in Java 25, `import module java.base;` imports on demand the public top-level types from packages exported by `java.base`. Example:

~~~java
// File: DateReport.java
import module java.base;

public class DateReport {

    public static void main(String[] args) {
        var days = List.of(LocalDate.now(), LocalDate.now().plusDays(1));
        days.stream()
                .map(LocalDate::toString)
                .forEach(System.out::println);
    }
}
~~~

`List` is in `java.util` and `LocalDate` is in `java.time`, both exported by `java.base`. A module import does not replace `module-info.java`: in a **named module**, you still need to declare appropriate `requires` dependencies and `exports` APIs.

**When not to use it?** Code using multiple modules can encounter name collisions—for example, `java.awt.List` and `java.util.List` when importing both `java.desktop` and `java.base`. In public code or complex libraries, an explicit `import java.util.List;` is sometimes easier to review. JEP 511 is an import-shortening tool, not a mechanism to bypass encapsulation.

### 4.2. Flexible constructor bodies for pre-super validation

In Java 25 (JEP 513 final), you can execute statements that do not touch the instance under construction **before** `super(...)` or `this(...)`:

~~~java
// File: CheckedPort.java
class Port {
    Port(int number) {
        System.out.println("Port " + number);
    }
}

final class CheckedPort extends Port {
    CheckedPort(int number) {
        if (number < 1 || number > 65535) {
            throw new IllegalArgumentException("Invalid port");
        }
        super(number);
    }
}
~~~

This feature is useful for preserving superclass invariants or preparing complex arguments. **Do not read `this`, call instance methods, or access uninitialized instance fields in an early construction context.** Do not force-rewrite concise constructors by splitting them into pointless steps.

### 4.3. When to choose final APIs over "tricks"

- When passing **read-only** context, consider `ScopedValue`; when sharing mutable state, do not force `ScopedValue` to replace state-managing objects/services.
- When a protocol requires HKDF, use the JDK's `KDF` rather than copying unaudited blog implementations.
- If an application has performance-sensitive paths, collect metrics before changing GC or JVM flags.

## 5. Libraries: put minimum Java version and API contract first

Java libraries have a defining constraint: **consumers choose the runtime**, not the library author. For example, a `payment-utils` library serving both Java 21 and Java 25 applications cannot use Java 25's `ScopedValue` in bytecode published for Java 21 and still call itself "Java 21 compatible."

### 5.1. Two valid strategies

**Strategy A — preserve compatibility with an older JDK:** build with JDK 25 targeting `--release 21`. The Java compiler restricts APIs and class files to Java 21, ensuring Java 25-only APIs cannot slip into code compiled for that target.

~~~bash
javac --release 21 -d out src/com/example/api/*.java
~~~

Gradle Groovy DSL configuration example:

~~~groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(25)
    }
}

tasks.withType(JavaCompile).configureEach {
    options.release = 21
}
~~~

This is how you **use JDK 25 to build** without claiming the library requires Java 25. If the project runs tests on runtime 25, you must also test on an actual Java 21 runtime to check reflection, dependencies, and runtime-only behavior.

**Strategy B — raise minimum Java to 25:** apply only after confirming most consumers have a compatible runtime and there is a clear technical reason (e.g., public APIs needing `KDF`/`ScopedValue`). Announce the change as a breaking compatibility bump, and update Gradle/Maven metadata, release notes, and the CI matrix.

### 5.2. What not to do in a library

- Expose Java 25 preview APIs in **public method signatures**; consumers could be forced to enable preview and get locked into a single release.
- Publish Java 25 bytecode (**class file major version 69**) while documenting "supports Java 21" (Java 21 class files are version 65).
- Bundle an experimental app's AOT cache inside a library JAR and assume every consumer can use it. Caches are tied to **app, JDK, and platform**.
- Force consumers to change GC/heap flags just to run a helper library; libraries may publish benchmark findings and recommendations, but JVM choices belong to the application.
- Use module imports as a way to hide a dependency that `module-info.java` ought to declare via `requires`.

A **multi-release JAR** is an advanced option when a Java 25 implementation is needed alongside a base API on an older JDK. The trade-off is testing and maintaining multiple code paths, so it is not the default choice for small libraries.

## 6. Services: prioritize ScopedValue, operations, and observability

Long-running Spring Boot, Jakarta EE, or other framework services typically manage request/job contexts, concurrency, and observability. Java 25 brings capabilities worth evaluating, though they do not automatically replace how frameworks manage security context, transactions, or tracing.

### 6.1. ScopedValue: immutable data over a dynamic scope

`ScopedValue` became a final API in Java 25 (JEP 506). It is useful when nested calls need access to **an immutable contextual value** without passing the same parameter down every layer.

~~~java
// File: RequestScopeDemo.java
public class RequestScopeDemo {

    record RequestContext(String correlationId) {}

    private static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        var context = new RequestContext("demo-42");

        ScopedValue.where(CURRENT, context)
                .run(RequestScopeDemo::handle);

        System.out.println(CURRENT.isBound()); // false: out of scope
    }

    private static void handle() {
        audit();
    }

    private static void audit() {
        System.out.println(CURRENT.get().correlationId());
    }
}
~~~

Meaning:

- The value is bound for the duration of `run(...)`; upon leaving the scope, the binding is removed, even if an exception is thrown.
- No manual `remove()` is needed as in older `ThreadLocal` patterns; `ScopedValue` is not a mutable global variable.
- Each thread holds its own binding. **It does not automatically propagate to arbitrary executors, thread pools, or other HTTP requests.** For child tasks spawned via appropriate structured concurrency mechanisms, the JVM can inherit scoped values under that model, though Structured Concurrency in **Java 25 remains preview**.
- Do not store tokens, passwords, or sensitive data in context without a clear reason, access policy, and retention policy.

**Good fit:** non-sensitive correlation IDs, locales, or immutable request metadata read across many layers. **Poor fit:** replacing all of Spring `SecurityContext`, MDC, transaction context, or tracing propagation without verified framework integration.

### 6.2. Startup and warm-up: AOT cache only when measured effective

Java 25 improves AOT caches via **JEP 514** (command-line ergonomics) and **JEP 515** (method profiling from training runs). Illustrative workflow:

~~~bash
# Training: run the app with a representative workload, then exit cleanly.
java -XX:AOTCacheOutput=shop.aot -jar shop.jar

# Re-run with a compatible cache.
java -XX:AOTCache=shop.aot -jar shop.jar
~~~

For services, the training run must send **representative requests** and then stop the process cleanly to finalize cache creation. `-XX:AOTCacheOutput` supports the streamlined JDK 25 workflow, combining configuration recording and cache assembly on exit. Do not treat the cache as a universally shareable binary:

- The cache depends on the application/classpath, **JDK release**, OS, and CPU architecture; changing any of them requires regenerating the cache.
- Non-representative training workloads may yield negligible gains on critical paths.
- Production and training configurations must be compatible; use `-Xlog:aot` to verify whether the cache actually loads.
- In default automatic mode, if a cache cannot be used, the JVM can continue **without using the cache**. If fail-fast verification is needed, consult `-XX:AOTMode` in the `java` documentation for your exact JDK before applying.
- Compare **cold start, time to ready, warm-up, p95/p99 latency, CPU, and RSS** between baseline and cached runs—do not rely solely on a single "AOT loaded" log line.

**Small-scale services / serverless / fast autoscaling** may benefit; services running for months under steady load may see less value from startup gains. Never trade correctness and reliability for startup optimization.

### 6.3. Heap and GC: evaluate rather than flipping every flag

**Compact Object Headers** (JEP 519) is a final feature in JDK 25, though **disabled by default in JDK 25 itself**. It can be tested on staging:

~~~bash
java -XX:+UseCompactObjectHeaders -jar shop.jar
~~~

If an application allocates many small objects, live heap set may shrink; however, examine interactions with GC, CPU, and actual object layout. In later JDK releases defaults may change, so always record `java -version` and active JVM flags rather than relying on assumptions from Java 25 docs.

**Generational Shenandoah** (JEP 521) enables a generational mode when using Shenandoah. Example test on a supporting distribution:

~~~bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -jar shop.jar
~~~

Do not claim Shenandoah is best for every service. Compare against the current GC on pause percentiles, allocation rate, throughput, peak RSS, and CPU; check support on your specific JDK vendor, OS, and architecture. Never switch GCs in production without a baseline and rollback path.

## 7. Command-line tools: applying compact source and module imports

Small CLIs are invoked often and benefit from readability, easy deployment, and fast startup. This is where **JEP 512** and **JEP 511** provide the clearest value.

### 7.1. A single Java 25 file run directly

Save the following to `HelloTool.java`:

~~~java
// File: HelloTool.java
void main(String[] args) {
    if (args.length == 0) {
        IO.println("Usage: java HelloTool.java <name>");
        return;
    }
    IO.println("Hello, " + args[0]);
}
~~~

Run:

~~~bash
java HelloTool.java Alice
~~~

This is a **compact source file**: no `class` declaration needed, instance `main`, and `java.lang.IO.println(...)`. In **Java 25**, `IO` lives in `java.lang` and its static `println` method is **not** auto-static-imported; bare `println("Hi")` is not equivalent to `IO.println("Hi")` without `import static java.lang.IO.println;`.

Compact source files automatically import public types exported by `java.base`, much like `import module java.base;`. Date/time code also needs no conventional imports:

~~~java
// File: Today.java
void main() {
    IO.println(LocalDate.now());
    IO.println(List.of("build", "test", "deploy"));
}
~~~

**Boundary:** a compact source file defines an **implicitly declared class** in the unnamed package, not designed for other modules to import as a public API. For CLIs that grow into multi-file products with plugin architectures or module descriptors, switch to explicit classes/packages and a standard build system. The new feature **lowers initial friction**; it does not eliminate architectural concepts as programs grow.

### 7.2. Module imports in CLIs with explicit classes

If the CLI already has a `class`:

~~~java
// File: InspectFile.java
import module java.base;

public class InspectFile {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException("Expected one path");
        }
        Path file = Path.of(args[0]);
        System.out.println(file.getFileName());
        System.out.println(Files.size(file));
    }
}
~~~

`Path` and `Files` both come from `java.nio.file`. In code importing multiple modules, avoid `import module java.se;` merely for convenience if it pulls in unnecessary types or causes name collisions; consider single-type imports for critical code.

### 7.3. AOT cache for CLIs: worthwhile only when run repeatedly

A CLI running for a few dozen milliseconds and invoked thousands of times can benefit from startup optimization; a CLI run once and waiting minutes on I/O generally does not need AOT. Compare wall-clock start-to-finish times over multiple runs with the same input/dataset and JDK build. Train the cache on typical CLI workflows rather than a `--help` command if the heavy work is data processing.

## 8. Security: KDF API is right when genuine key derivation is needed

`javax.crypto.KDF` (JEP 510, final) provides a standard entry point for Key Derivation Functions such as **HKDF-SHA256**. It is a valuable option for **services/applications** with a key hierarchy or cryptographic protocol needing to derive keys from input keying material with sufficient entropy.

~~~java
// File: HkdfDemo.java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.security.spec.AlgorithmParameterSpec;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

public class HkdfDemo {
    public static void main(String[] args) throws Exception {
        byte[] ikm = new byte[32];
        byte[] salt = new byte[32];
        new SecureRandom().nextBytes(ikm);
        new SecureRandom().nextBytes(salt);

        byte[] info = "example session-key".getBytes(StandardCharsets.UTF_8);
        AlgorithmParameterSpec spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        KDF hkdf = KDF.getInstance("HKDF-SHA256");
        SecretKey aesKey = hkdf.deriveKey("AES", spec);
        System.out.println("Derived AES key algorithm: " + aesKey.getAlgorithm());
        // Do not print raw key bytes; real apps enforce strict key lifecycle management.
    }
}
~~~

**Security notes:**

- The demo generates random input keying material to avoid hardcoding secrets in source; production systems must obtain material from protected key sources (HSM/KMS or protocol-specified mechanisms).
- HKDF is not a password hash for password storage. Do not substitute it for dedicated password-hashing/KDF algorithms with appropriate cost factors.
- `salt`, `info`, key length, and algorithm must adhere to the designed protocol rather than arbitrary choices on existing data.
- Never write key bytes, tokens, or keying material to logs, exceptions, traces, or test reports. Consider zeroing secret arrays where possible, though do not assume the JVM guarantees wiping every copy in memory.
- A standard API reduces the risk of rolling your own HKDF, **it does not replace** threat-model review, key-lifecycle management, or access controls.

**Shared security libraries** should expose `KDF` in public APIs only after raising minimum Java to 25. If older runtimes remain supported, split implementations by version or keep compatible APIs rather than forcing upgrades on all consumers.

## 9. JFR: measure first, fix second

JDK Flight Recorder (JFR) remains valuable for observing CPU, allocations, lock contention, and JVM events. Java 25 adds **JFR Cooperative Sampling** (JEP 518) and **JFR Method Timing & Tracing** (JEP 520), enhancing program analysis. Running `java -jar` alone does not turn on all method-tracing events; appropriate profiles/configurations are required.

Example recording a time-bounded profile:

~~~bash
# Launch the new app with a bounded recording.
java -XX:StartFlightRecording=filename=baseline.jfr,duration=60s,settings=profile -jar shop.jar

# Summarize the recorded file using JDK 25 tools.
jfr summary baseline.jfr
~~~

Or against an already-running process:

~~~bash
jcmd <pid> JFR.start name=upgrade settings=profile duration=60s filename=upgrade.jfr
~~~

Use `.jfr` files to compare **before/after upgrade**: stack sampling, allocations, GC pauses, lock contention, thread states, and relevant events. When deep JFR method tracing is needed, configure targeted events/instrumentation points under JEP 520; enabling it broadly can raise overhead and expose sensitive data in recordings.

**Do not confuse JEP 509:** JFR CPU-Time Profiling in **JDK 25 is still experimental**, even though JEP 518's sampling improvements are final. For production systems, prefer stably supported JFR events and restrict access to recordings because stacks, class/method names, or URLs can reveal operational details.

## 10. Preview / incubator in Java 25: know them to avoid locking in your product

The capabilities below are worth studying, but are not part of the **final feature set to use as a default foundation**:

| JEP | Status in 25 | Practical decision |
| --- | --- | --- |
| **470** PEM Encodings of Cryptographic Objects | Preview | Evaluate PEM API design; production code wanting stability should use solutions supported on the minimum JDK and security-audited. |
| **502** Stable Values | Preview | Experiment if stable initialization is needed; do not default into public libraries. |
| **505** Structured Concurrency | Fifth Preview | Trial in PoCs for cancellation/task ownership; do not assume signatures remain stable across JDK releases. |
| **507** Primitive Types in Patterns/`instanceof`/`switch` | Third Preview | Do not write preview syntax on production branches just to save a few lines. |
| **508** Vector API | Tenth Incubator | Benchmark vectorizable workloads; carries risk of future API/module changes. |
| **509** JFR CPU-Time Profiling | Experimental | Enable only for controlled diagnostics on supported platforms; do not equate with final JFR improvements. |

If a team must test a preview feature:

~~~bash
# Illustrates flags only when researching Java 25 *preview* features.
javac --enable-preview --release 25 PreviewSample.java
java --enable-preview PreviewSample
~~~

Compile only when the source genuinely uses preview APIs/syntax compatible with Java 25; this is not a recipe for incubator or experimental features. Incubator modules may need `--add-modules` and the module name; do not mix flags copied from other JDK examples.

**Module guideline note:** when creating long-lived exercises or sample code, **prioritize final features**; introduce preview features to understand status and decide how to avoid or isolate risk, not to teach outdated tricks/options as today's recommended implementation.

## 11. JDK upgrades: two compatibility axes to test separately

There are two distinct cases:

- **Runtime upgrade:** running existing artifacts on JDK 25. Check dependencies, agents, JNI/native libs, module encapsulation, TLS and cryptographic algorithms, GC flags, container images, and monitoring.
- **Language/API target upgrade:** compiling source with `--release 25` to use new final features. This raises the minimum runtime required for published artifacts.

Do not bundle both steps into one giant PR merely because the new toolchain is available.

### 11.1. Recommended CI/CD matrix

| Check | Build JDK | `--release` target | Run JDK | Goal |
| --- | --- | --- | --- | --- |
| Runtime upgrade | 25 (or current toolchain) | 21 | 25 | Verify existing app runs properly on the new JDK. |
| Library backward compatibility | 25 | 21 | **21 and 25** | Avoid leaking 25 APIs and class file 69. |
| Java 25-only application | 25 | 25 | 25 | Enables ScopedValue/KDF/flexible constructors. |
| CLI Java 25 source launcher | 25 | Source file path | 25 | Run `java Tool.java`, no class API publishing needed. |
| Performance A/B | 25 | Per actual artifact | 25 | Compare startup/warm-up/GC/JFR on identical workload. |

Targeting `--release 21` is an **example** for products that must support Java 21. If a project must support Java 17, target 17 and test on a 17 runtime rather than extrapolating from a passing JDK 25 run.

### 11.2. Checks that must not be skipped

1. **Framework/library compatibility:** verify Spring, ORMs, build plugins, test engines, agents/instrumentation, and bytecode manipulation support Java 25 class files.
2. **OS and architecture:** JDK 25 drops the 32-bit x86 port; inspect base images and native dependencies.
3. **Removed/changed flags:** read the JDK 25 release notes; do not carry over legacy Java 8/11 JVM options blindly without testing.
4. **Security:** run tests for TLS, certificates, cryptographic providers, policies, serialization, and key management; do not delay security patch updates.
5. **JFR/JVM baseline:** measure p50/p95/p99 latency, startup, throughput, peak RSS, GC pauses, and CPU under identical hardware/config/workload.
6. **Rollback:** retain the ability to revert to the previous JDK/artifact during rollout; AOT caches must be rebuilt for the exact JDK build.
7. **Maintenance schedule:** pick a vendor/distro with regular patches and define a `25.x` update process; "LTS" does not exempt CVE tracking.

### 11.3. Maven and Gradle: choose targets deliberately

If you want Java 25 as the minimum runtime:

~~~xml
<!-- pom.xml fragment: with Maven Compiler Plugin properly configured. -->
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

If you want to continue supporting Java 21, set `maven.compiler.release=21` instead of 25; do not merely swap `JAVA_HOME` and expect the minimum runtime to stay unchanged.

## 12. A decision framework usable in real projects

A Java 25 feature should only be adopted after answering five questions:

~~~mermaid
flowchart TD
    A["Building app / library / service / CLI?"] --> B{"Control Java 25 runtime?"}
    B -->|"No / multiple runtimes"| C["Prefer lower --release compatibility"]
    B -->|"Yes"| D{"Feature final in JDK 25?"}
    D -->|"No"| E["Isolated PoC with risk sign-off"]
    D -->|"Yes"| F{"Clear benefit and verification tests?"}
    F -->|"No"| G["Keep current code/config"]
    F -->|"Yes"| H["Trial, benchmark, and security check"]
    H --> I{"Passes CI, SLOs, rollback?"}
    I -->|"Not yet"| G
    I -->|"Yes"| J["Controlled adoption"]
~~~

Record the decision in a short ADR:

| Criterion | Example: checkout service | Conclusion |
| --- | --- | --- |
| Product type | Containerized REST service, team controls JDK | Authorized to upgrade runtime to 25. |
| Feature | `ScopedValue` for immutable correlation context | Final in Java 25. |
| Benefit | Avoids threading parameters across layers; clear binding scope | Worth a PoC. |
| Risk | Framework tracing/MDC does not auto-sync; async tasks do not auto-inherit | Requires thread-hop integration tests. |
| Tests | Sync requests, exceptions, executors, shutdown, zero context leakage | Mandatory gate. |
| Decision | Introduce ScopedValue only in an internal adapter layer after tests PASS | Do not mechanically replace every `ThreadLocal`. |

This approach works for libraries, services, CLIs, and standalone apps alike; simply adjust priority criteria and runtime control level.

## 13. Synthesis exercises across four product types

### Scenario A — Inventory management application

An internal application running exclusively on Java 25; class `ValidatedQuantity` extends a base class whose constructor expects a valid argument.

**Task:** write a constructor validating quantity before `super(...)` per JEP 513; if the program uses many `java.base` APIs, try `import module java.base;` and comment on readability. **Pass criteria:** clear invariant check, no invalid `this` usage, tests for valid and invalid values.

### Scenario B — Shared cryptography library

The library supports Java 21 and Java 25, and a team wants to use `javax.crypto.KDF` in the public API.

**Task:** outline both options (keep `--release 21` vs. raise minimum to 25), compatibility costs, implementation isolation strategies, and the CI matrix. **Pass criteria:** never claim Java 21 compatibility if published artifacts/APIs require 25; never use HKDF for password hashing.

### Scenario C — Payment service

A 100-replica service needing stable p99 latency, frequent startups, and under heap pressure.

**Task:** design measurements **baseline → AOT → Compact Object Headers → Generational Shenandoah** (one independent variable per experiment), collect JFR data, log `-Xlog:aot`, and define rollback. **Pass criteria:** data-driven decisions, never flipping all JVM flags together where root cause cannot be attributed.

### Scenario D — Operations helper CLI

Tool `inspect-config` reads a file, prints validation info, and runs in a JDK 25 image.

**Task:** implement a compact source file version using instance `main` and `IO.println`, compare with a standard `main` class, and measure startup with and without AOT across repeated invocations. **Pass criteria:** readable script, no hardcoded secrets, and never treating the implicitly declared class as a public library API.

## 14. Adoption checklist and references

Before opening a PR that uses Java 25 features, check off these conditions:

- [ ] Clearly identified project type (**app / library / service / CLI**) and who controls the runtime.
- [ ] Documented minimum JDK, `--release` target, CI runtime, and JDK update policy.
- [ ] Chosen feature is **final in Java 25**, or has an explicit waiver if preview/incubator/experimental.
- [ ] Not using removed/unsuitable APIs, not relying on 32-bit x86, and not carrying old JVM flags blindly.
- [ ] For libraries, public APIs and bytecode do not violate the declared minimum JDK.
- [ ] For services, tested under real **workload**, measured JFR, heap, GC, startup, p95/p99, and verified context propagation.
- [ ] For CLIs, compact source and module imports genuinely reduce complexity.
- [ ] For cryptographic APIs, KDF follows protocol design, protects keying material, and avoids homegrown algorithms.
- [ ] Regression tests, benchmarks or reproducible evidence, and a rollback plan are in place.

### Official references to consult

1. [OpenJDK — JDK 25 Project](https://openjdk.org/projects/jdk/25/): JEP list and release status.
2. [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): overview of APIs, previews, runtime, JFR, and migration-impacting changes.
3. [Oracle — Java Language Changes for SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): JEP 507/511/512/513 and language status.
4. [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511) and [Oracle — Module Import Declarations](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html).
5. [JEP 512 — Compact Source Files and Instance Main Methods](https://openjdk.org/jeps/512) and [Oracle — Compact Source Files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html).
6. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) and [Oracle — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html).
7. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506) and [Java SE 25 ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html).
8. [JEP 510 — Key Derivation Function API](https://openjdk.org/jeps/510) and [Java SE 25 KDF API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html).
9. [JEP 514 — AOT Command-Line Ergonomics](https://openjdk.org/jeps/514), [JEP 515 — AOT Method Profiling](https://openjdk.org/jeps/515), [JDK 25 `java` man page](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html).
10. [JEP 518 — JFR Cooperative Sampling](https://openjdk.org/jeps/518), [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520), [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html).
11. [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519), [JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521), [Oracle — Garbage Collection Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/).

**Conclusion:** Java 25's value does not lie in packing a codebase with the newest syntax, but in **choosing the right final features for the right product, preserving compatibility where needed, adopting standard security APIs, and measuring operational gains**. For every decision, pin the actual JDK version, read documentation for that exact release, and verify through tests or benchmarks rather than guesswork.
