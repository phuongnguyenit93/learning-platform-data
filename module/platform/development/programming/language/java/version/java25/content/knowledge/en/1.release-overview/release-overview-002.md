# Distinguishing Final, Preview, Incubator, and Experimental Features in JDK 25

> **Chapter:** Java 25 Overview  
> **Scope:** `JAVA_VERSION_JAVA25` — learning the Java 25 changes that **remain meaningful for modern Java development**, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, the key derivation API, AOT cache, and JFR. This lesson explains **release status** to make sound technology choices when upgrading the JDK.  
> **Content principle:** Focus on knowledge still applicable as of **2026-11-27**. Do not teach reusing superseded old preview APIs/syntax; preview examples are explicitly marked as **JDK 25 only** and must be cross-checked against the target JDK's API when moving to 26/27.

Java 25 was released on **2025-09-16** and belongs to a JDK line supported long-term by many vendors. However, **a long-term support JDK does not mean every included feature is already final**. Among JDK 25's 18 JEPs, there are **12 finalized/permanent changes**, **4 preview**, **1 incubator**, and **1 experimental**. A JEP can be an API, language syntax, JVM mechanism, observability tool, or platform removal; do not assume "JEP" automatically means "a new API to use." A JEP being *integrated* into the JDK only means the change landed in the release—**it does not prove the feature is final**.

## 1. What do the four statuses tell us?

| Status in JDK 25 | Meaning | How to use | Stability and deployment decision |
|---|---|---|---|
| **Final / permanent** | The design has been incorporated into the Java SE standard or the corresponding official JDK/HotSpot component | Usually used directly **without** `--enable-preview`; some runtime mechanisms require **separate enablement/tuning options** | Prefer when designing long-lived production code; still test JDK, OS, and performance compatibility |
| **Preview** | Fully specified and implemented to gather feedback, but **not guaranteed to stay unchanged** in later releases | `javac --enable-preview --release 25` and `java --enable-preview` when using **JDK 25** preview language/API features | Suitable for spikes, labs, and controlled trials; must check for changes when upgrading the JDK |
| **Incubator** | Experimental JDK API/tool, typically distributed in a `jdk.incubator.*` module | For Vector API: `--add-modules jdk.incubator.vector` when compiling/running as a project | No guarantee of API stability; may remain incubating across multiple releases |
| **Experimental** | Usually a JVM/JFR capability for measurement, feedback gathering, or operational research; has its own enablement mechanism | Depends on the feature. **JFR CPU-Time Profiling** in JDK 25 requires enabling the `jdk.CPUTimeSample` event on Linux | Do not equate with preview; check platform limits, measurement overhead, and availability on the runtime in use |

**Crucial distinction:** `--enable-preview` does **not** enable every "non-final" feature. It applies to preview language/VM/API features for the exact release; incubating modules use `--add-modules`; experimental JVM options typically have their own unlock/toggle mechanism. A specific exception is **JEP 509**, which is a JFR event marked experimental but **does not require** `-XX:+UnlockExperimentalVMOptions`—only enabling the event in the recording. Nor does this event require `--enable-preview`.

A **final** feature may still be **opt-in** to avoid altering default JVM behavior. For example, Compact Object Headers (JEP 519) is finalized in JDK 25 but requires JVM configuration to use in this release line; "final" describes the maturity status of the feature, not whether it is enabled by default.

## 2. Map of JDK 25's 18 JEPs

### 2.1. Final / permanent group

| JEP | Feature / Change | Value that remains applicable | Notes |
|---|---|---|---|
| **506** | **Scoped Values** | Pass immutable context within a dynamic scope; useful with virtual threads and structured application flows | **Final in 25**, no longer preview |
| **510** | **Key Derivation Function API** | `javax.crypto.KDF` and HKDF help derive keys from keying material in a standard way | **Final** API; understand the threat model and algorithm before use |
| **511** | **Module Import Declarations** | `import module java.base;` imports packages exported by a module | **Final** syntax; does not imply adding `requires` or expanding access rights |
| **512** | **Compact Source Files and Instance Main Methods** | Write small programs with `void main()`, `IO.println(...)` | **Final**; suited to command-line snippets, learning, and small scripts |
| **513** | **Flexible Constructor Bodies** | Validate/transform arguments before `super(...)` or `this(...)` within language rules | **Final**; reduces need for old workarounds |
| **514** | **Ahead-of-Time Command-Line Ergonomics** | Simplifies the workflow to create and use an AOT cache | Official JVM mechanism; configuration depends on deployment environment |
| **515** | **Ahead-of-Time Method Profiling** | Helps reduce warm-up time using previously collected profiling data | Does not guarantee every app gets faster; measure startup and warm-up |
| **518** | **JFR Cooperative Sampling** | Improves stability of JFR stack sampling | Observability tool improvement, not a new business API |
| **519** | **Compact Object Headers** | Reduces object header overhead on suitable JVMs | Final, but enablement mechanism and defaults depend on **version**; measure memory/GC |
| **520** | **JFR Method Timing & Tracing** | Measures method timing and call paths with JFR via selective configuration | Does not mean recording all methods all the time; control overhead |
| **521** | **Generational Shenandoah** | Generational mode of Shenandoah GC is now final | Applies only on supporting JDK builds/platforms; compare throughput, pauses, memory |
| **503** | **Remove the 32-bit x86 Port** | Compatibility information when choosing a JDK 25 runtime | This is a **platform removal**, not an API to learn to use |

**Only the first 11 entries** are mechanisms/capabilities to consider learning and applying; JEP 503 is essential to know so you **avoid** planning JDK 25 deployments on the removed 32-bit x86 port. Do not teach development for the obsolete port.

### 2.2. Preview, incubator, and experimental group

| JEP | Feature | Status **specifically in JDK 25** | Characteristic flags / conditions |
|---|---|---|---|
| **470** | PEM Encodings of Cryptographic Objects | **First Preview** | `--enable-preview` if compiling/running preview `PEMEncoder`/`PEMDecoder` APIs |
| **502** | Stable Values | **First Preview** | `--enable-preview` for `java.lang.StableValue` |
| **505** | Structured Concurrency | **Fifth Preview** | `--enable-preview`; `StructuredTaskScope` API may still change |
| **507** | Primitive Types in Patterns, `instanceof`, `switch` | **Third Preview** | `--enable-preview` for new primitive pattern syntax |
| **508** | Vector API | **Tenth Incubator** | `--add-modules jdk.incubator.vector`; `--enable-preview` is not required just for Vector API |
| **509** | JFR CPU-Time Profiling | **Experimental** | Linux; enable `jdk.CPUTimeSample` in JFR recording, no preview flag needed |

**At the time of writing (11/2026), JDK 27 has been released.** When starting new projects on JDK 27, teams exploring experimental areas must read **JDK 27's JEPs** rather than copying JDK 25 code: primitive patterns remain in preview, Structured Concurrency remains in preview, Vector API remains in incubator, and PEM remains in preview; JDK 25's `StableValue` concept has evolved into **Lazy Constants** in later releases. The classification **within JDK 25** must not be rewritten to match JDK 27's status: these are two distinct milestones.

## 3. Final features: how to use them in Java 25 code?

### 3.1. `ScopedValue` (JEP 506) — final, no preview needed

`ScopedValue` lets you pass an immutable-binding value over the scope of a call, which is very useful when a function needs to read context without threading parameters across many layers. Unlike `ThreadLocal`, the binding has an explicit scope and ends automatically when the call completes.

```java
public class RequestContextDemo {
    private static final ScopedValue<String> TRACE_LABEL =
            ScopedValue.newInstance();

    static void handle() {
        System.out.println("context=" + TRACE_LABEL.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(TRACE_LABEL, "request-demo")
                .run(RequestContextDemo::handle);
    }
}
```

Run with JDK 25:

```bash
javac --release 25 RequestContextDemo.java
java RequestContextDemo
```

Do not pass `--enable-preview`. `ScopedValue` is suited for **one-way context passing** within a dynamic scope; it does not replace every `ThreadLocal` use case that holds mutable state. For child threads, context inheritance depends on the actual concurrency mechanism used; do not assume every `Thread` or executor inherits bindings.

### 3.2. Compact source files, instance `main`, and `IO` (JEP 512)

A `Hello.java` file can be simply:

```java
void main() {
    IO.println("Hello from Java 25");
}
```

Run:

```bash
java Hello.java
```

This is **final** syntax in JDK 25. `IO.println` resides in `java.lang.IO` in JDK 25; old styles from earlier preview rounds are no longer needed. You can use it for learning examples, CLI utilities, and quick checks. Large projects should still organize explicitly named classes/packages/modules instead of using compact source files for every application component.

### 3.3. Module import declarations (JEP 511)

Example file `ModuleImportDemo.java`:

```java
import module java.base;

public class ModuleImportDemo {
    public static void main(String[] args) {
        var names = List.of("Ada", "Duke", "Lin");
        names.stream().map(String::toUpperCase)
                .forEach(System.out::println);
    }
}
```

`import module java.base;` allows using `List` and `Stream` from packages exported by `java.base` without individual package/class imports. It is a **source-code convenience**, does not replace `module-info.java`, does not grant access to private packages, and can cause class name collisions when importing multiple modules. When ambiguous, add an explicit single-type import.

### 3.4. Flexible constructor bodies (JEP 513)

In Java 25, you can validate arguments **before** calling the superclass constructor:

```java
class BaseAccount {
    BaseAccount(String id) {
        System.out.println("Created " + id);
    }
}

class Account extends BaseAccount {
    Account(String id) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("id is required");
        }
        super(id.trim());
    }
}
```

This syntax is final. Statements placed before `super(...)` must obey the language's semantic restrictions, such as not arbitrarily accessing instance state `this` before the superclass constructor is invoked. In production code, still consider factories/builders when construction becomes complex.

### 3.5. Key Derivation Function API (JEP 510)

JDK 25 provides the final `javax.crypto.KDF` API. Using it with HKDF derives purpose-specific keys from keying material with sufficient entropy. Illustrative API pattern (variables `initialKeyMaterial`, `salt`, and `info` must be prepared according to the protocol design):

```java
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;
import java.security.spec.AlgorithmParameterSpec;

// Example inside a method, with input variables already prepared:
KDF hkdf = KDF.getInstance("HKDF-SHA256");
AlgorithmParameterSpec params = HKDFParameterSpec.ofExtract()
        .addIKM(initialKeyMaterial)
        .addSalt(salt)
        .thenExpand(info, 32);
SecretKey aesKey = hkdf.deriveKey("AES", params);
```

The API is **final** in 25, requiring no `--enable-preview`. Do not pick HKDF merely because it is new: algorithm selection, `info` context, key length, key rotation, and secret management must follow the security protocol in use. **HKDF is not a password hashing function** for storing user passwords.

### 3.6. AOT cache, JFR, and GC: final does not mean enabled automatically

JEP 514/515 make the **AOT cache and profiling** workflow easier to use for improving startup/warm-up. They are JDK/HotSpot capabilities to **measure and optimize startup**, not replacements for full AOT compilation or native executables. When evaluating, measure startup time, warm-up latency, post-warm-up throughput, cache size, and cache reusability across classpath changes.

JEP 518/520 extend Java Flight Recorder for sampling and method timing/tracing observability. These JFR capabilities are officially integrated; getting useful data still requires configuring recordings/events and inspecting results with `jfr` or JDK Mission Control. Do not enable broad per-method tracing in production without characterizing overhead.

JEP 519/521 are HotSpot GC/object-layout changes. When selecting Compact Object Headers or Generational Shenandoah, check the JVM flags/defaults **of the exact JDK release**; do not take an experimental flag from JDK 24 and apply it to finalized JDK 25 or to JDK 27 where defaults may differ. Measure on a real workload before changing GC in production.

## 4. Preview: apply flags at both compile time and runtime

JDK 25's preview JEPs include:

- **JEP 470:** `PEMEncoder` and `PEMDecoder` — tests a unified API for converting certificates, keys, and cryptographic objects to/from PEM.
- **JEP 502:** `StableValue` — a structure holding once-initialized data, allowing JVM optimizations akin to stable values.
- **JEP 505:** `StructuredTaskScope` — structures the lifecycle, cancellation, and error handling of concurrent subtasks by scope; in JDK 25 this is still **fifth preview**.
- **JEP 507:** support for primitive types in patterns/`instanceof`/`switch`; JDK 25 is **third preview**.

These APIs/syntaxes must not be considered final simply because they shipped in an official JDK release. Short example **specifically for JDK 25**:

```java
// StablePreview25.java — JEP 502, preview API of JDK 25
public class StablePreview25 {
    public static void main(String[] args) {
        StableValue<String> value = StableValue.of();
        System.out.println(value.orElseSet(() -> "initialized once"));
    }
}
```

Compile and run using **javac/java from JDK 25**:

```bash
javac --release 25 --enable-preview StablePreview25.java
java --enable-preview StablePreview25
```

If `--enable-preview` is omitted, the compiler reports that preview APIs are not enabled; if enabled at compile time but omitted at runtime, programs using preview features may fail to run. Do not use `--release 21` or `--release 24` to enable JDK 25 previews: the compiler allows preview only for the **current release**.

**Timeliness note:** JDK 25's `StableValue` should not be carried over verbatim to newer Java versions. In JDK 26/27, the design evolved under the name **Lazy Constants** with API changes. Therefore, the example above serves to understand the *preview lifecycle* in 25; it is not a long-term recipe for JDK 27. When adopting a lazy constant construct in production, read the specification of the target JDK or continue using existing `final`/safe-initialization mechanisms if you do not want preview risk.

### 4.1. Maven example if a project **intentionally** trials preview

With `maven-compiler-plugin` and a project setting `maven.compiler.release=25`, enable it on the compiler:

```xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <configuration>
                <compilerArgs>
                    <arg>--enable-preview</arg>
                </compilerArgs>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <argLine>--enable-preview</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

The snippet above is an **integration configuration fragment**, not a standalone `pom.xml`. When running the application outside tests via `java -jar`, `spring-boot:run`, or a container, pass `--enable-preview` to the **application JVM** using the right mechanism for your launcher/plugin. Do not assume compiler flags carry over to every runtime process.

### 4.2. What preview does not promise

- APIs may be renamed, change signatures, change packages, remain in preview, or be removed in a subsequent release.
- Libraries compiled depending on **JDK 25** previews may need to be **recompiled** when moving to another release.
- Building and running with preview does not guarantee support from static analyzers, IDEs, test runners, and server runtimes.
- Therefore, document where preview is used, limit blast radius, test when upgrading the JDK, and plan the transition to a final API once available.

## 5. Incubator: how is the Vector API different from preview?

**JEP 508** is the **Vector API (Tenth Incubator)** in JDK 25, located in module **`jdk.incubator.vector`**. Its goal is to express SIMD computations on data vectors using a hardware-independent API. The compiler/JVM can emit efficient vector instructions on capable CPUs.

### 5.1. Module declaration example

```java
// Vector25.java
import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

public class Vector25 {
    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    public static void main(String[] args) {
        float[] input = new float[SPECIES.length()];
        float[] output = new float[input.length];

        for (int i = 0; i < input.length; i++) {
            input[i] = i + 1;
        }

        FloatVector vector = FloatVector.fromArray(SPECIES, input, 0);
        vector.mul(2.0f).intoArray(output, 0);
        System.out.println(java.util.Arrays.toString(output));
    }
}
```

Run with JDK 25:

```bash
javac --add-modules jdk.incubator.vector Vector25.java
java --add-modules jdk.incubator.vector Vector25
```

`--enable-preview` is not needed **solely to use** the Vector API. A "using incubating module" warning may appear because incubator reflects the experimental state of the API. After changing JDKs, verify whether the incubator module still exists and whether the API changed. As of JDK 27, the Vector API is still in its **12th incubator**, not yet final.

Use the Vector API only when profiling identifies a vectorizable compute hotspot and benchmarks on the exact deployment CPU confirm gains. For ordinary business code, **do not** rewrite every loop with vectors; depending on an incubator module increases JDK upgrade costs.

## 6. Experimental: JFR CPU-Time Profiling (JEP 509)

JEP 509 adds **CPU-time profiling** to JFR on **Linux**, using the `jdk.CPUTimeSample` event to sample CPU time, including when Java threads execute native code. This is a performance-diagnostics mechanism, not a business API.

Key characteristics to remember:

1. In JDK 25, `jdk.CPUTimeSample` is an **experimental JFR event** and is **disabled by default**.
2. It is supported only on **Linux** in JDK 25; there is no promise across all OSes/JVM vendors.
3. Do not use `--enable-preview` or `--add-modules jdk.incubator.vector` to enable a JFR event.
4. Specifically for JEP 509, `-XX:+UnlockExperimentalVMOptions` is **not required**; simply enable the event in the recording.
5. Read results via `jfr print`, `jfr view`, or JDK Mission Control and cross-check against other CPU metrics.

Example running the `CpuWorkload` application **on Linux JDK 25** with a 30-second recording:

```bash
java '-XX:StartFlightRecording=jdk.CPUTimeSample#enabled=true,duration=30s,filename=cpu-time.jfr' CpuWorkload
jfr view cpu-time-hot-methods cpu-time.jfr
```

`CpuWorkload` represents a compiled program that runs long enough to generate samples. If it exits before 30 seconds, configure recording persistence appropriately or use `jcmd` against a running process. You can use `jfr print --events jdk.CPUTimeSample cpu-time.jfr` to inspect individual events. Results also depend on the JDK build, load, and process permissions.

**Experimental does not mean "ready for use as a stable production feature."** Measure overhead, compare data across multiple runs, and verify support from your runtime vendor before putting the event into long-term monitoring pipelines. Conversely, JFR improvements **JEP 518** and **JEP 520** are finalized in 25; they do not inherit an experimental label merely because they belong to JFR.

## 7. Flag selection and error behavior table

| Purpose | Compile JDK 25 | Run JDK 25 | What not to do |
|---|---|---|---|
| `ScopedValue`, module import, compact source, flexible constructors, `KDF` | `javac --release 25` (or run source file) | `java ...` | Adding unnecessary preview flags and mistaking final features for preview |
| Stable Values, Structured Concurrency, PEM API, primitive pattern **preview** | `javac --release 25 --enable-preview ...` | `java --enable-preview ...` | Enabling on only one side or taking 25 preview code to run on JDK 27 |
| Vector API incubator | `javac --add-modules jdk.incubator.vector ...` | `java --add-modules jdk.incubator.vector ...` | Assuming Vector API is final or only needs `--enable-preview` |
| Experimental JFR CPU-Time Profiling | Compile application normally | Configure `jdk.CPUTimeSample#enabled=true` in JFR on Linux | Using preview flags or assuming every experimental event requires JVM unlock |
| AOT cache / Compact Headers / Generational Shenandoah | Compile code normally | Appropriate JVM/cache/GC options per JDK/build | Confusing "final" with "enabled by default" |

### Practice classifying scenarios

- IDE reports `StableValue is a preview API and is disabled by default`: a **preview** API is in use, requiring JDK 25 and the right flags if continuing the trial. Do not fix it by importing an unrelated `StableValue` from an external package.
- Compiler reports `package jdk.incubator.vector is not visible`: **`--add-modules jdk.incubator.vector`** is needed, and confirm the current JDK still includes that module.
- Final `ScopedValue` code requires `--enable-preview` to compile: verify you are actually using **JDK 25** and calling **25's API signature**; do not blindly copy fourth-preview code from JDK 24.
- No `jdk.CPUTimeSample` events appear: check that you are on Linux, enabled the event in JFR, and recorded long enough. Do not deduce that `--enable-preview` will fix it.
- On JDK 27, `StableValue` no longer has the same name/shape as in JDK 25: check **JDK 27's Lazy Constants** rather than forcing `--release 25 --enable-preview` on the new compiler.

## 8. Which features should go into production?

Suppose a Java application team already has CI and is preparing to move from Java 21/25 to newer JDKs.

| Need | Preferred choice | Decision criteria |
|---|---|---|
| Small programs, training examples, quick inspection tools | Final compact source files / `IO` | Use JDK 25+; do not force into large project architectures |
| Passing read-only context in a call scope | Final `ScopedValue` | Check propagation semantics when using multiple threads |
| Shortening imports for programs/labs | Final module import | Avoid overly broad imports causing ambiguity in large codebases |
| Object initialization with validation before superclass constructor | Final flexible constructor bodies | Preserve invariants and avoid premature instance state access |
| Deriving keys for modern protocols | Final KDF API | Have a threat model, verify keying material, salt/info, and algorithms |
| Evaluating startup performance | Final AOT cache/profiling | Measure with exact classpath/workload; have a cache invalidation strategy |
| Runtime CPU/method diagnostics | Final JFR features 518/520 | Have a recording policy and overhead limits |
| Large-scale SIMD data processing | Incubator Vector API in trials | Benchmarks prove gains, accept API churn risk |
| Prototyping structured concurrency/lazy constants | Preview on an experimental branch | Ready to adapt for JDK 26/27 |
| Inspecting CPU-time samples on Linux | Experimental JFR 509 | Use as controlled diagnostics, verify vendor support |

Prefer **final APIs** for code maintained over many years. Preview/incubator/experimental features remain useful for learning and evaluating roadmaps; their existence helps teams prepare early, but they are **not guarantees** of API stability or benchmark outcomes.

## 9. Checklist for upgrading to JDK 25 and staying current

1. **Confirm the actual JDK in use:** `java -version`, `javac -version`, IDE config, Maven/Gradle toolchain, Docker base image, and CI runner.
2. **Lock in the target JDK:** If the project chooses 25, use the **JDK 25** status table; if moving to JDK 27, consult **JDK 27** documentation for all preview/incubator features. A code branch using 25's previews is not a "portable" artifact across JDK generations.
3. **Check classfile/tooling:** Java 25 emits class file **major version 69**; upgrade build plugins, bytecode scanners, code coverage, profilers, and test tools if they cannot yet read the new classfile version.
4. **Classify dependencies and flags:** identify what uses `--enable-preview`, `--add-modules`, experimental JFR events, or HotSpot options. Do not let dev-environment flags accidentally drop out in runtime/containers.
5. **Evaluate real benefits:** run functional and security tests, measure startup/AOT warm-up, GC performance, memory footprint, and JFR overhead under controlled workloads. Do not infer improvements from JEP names.
6. **Verify platform support:** JDK 25 removed the 32-bit x86 port; verify OS, CPU architecture, and vendor support when switching JDKs.
7. **Manage experiments:** isolate preview/incubator/experimental usage to trial modules/branches and add compilation tests **when upgrading the JDK**. If intending to use in production, document an engineering decision covering compatibility risk and rollback.
8. **Cross-check current status:** as of **2026-11-27**, JDK 27 is GA. Notably, **JEP 502 Stable Values** from 25 has evolved into **Lazy Constants**; do not use old API documentation for the new version.

### Summary exercise

Given the following cases, determine **status in JDK 25**, required flags, and deployment decision:

| Case | Correct classification in 25 | Action |
|---|---|---|
| Using `ScopedValue.where(...).run(...)` to pass context | Final | Run normally on JDK 25, test binding scope |
| Using `PEMEncoder` in a certificate-issuance tool prototype | Preview | Enable preview for compile/runtime; verify API when upgrading JDK |
| Optimizing array addition with `FloatVector` | Incubator | Add incubator module at compile/run, benchmark |
| Sampling CPU-time with `jdk.CPUTimeSample` on Linux | Experimental | Enable JFR event for recording, evaluate overhead |
| Writing `void main() { IO.println("Hi"); }` | Final | Run source file on JDK 25, no preview needed |
| Enabling Compact Object Headers to reduce overhead | Final, but depends on JVM config | Measure performance, enable/tune for exact JDK 25 |
| Copying 25's `StableValue` code to JDK 27 | Must not be treated as a final/stable API | Read Lazy Constants design in JDK 27, update code |

**Pass criteria:** learners can explain the **feature's status**, **activation flags**, **risks when changing JDKs**, and **when to apply it**. Do not memorize "every new feature is preview" or "every feature in an LTS JDK is final."

## 10. Official lookup sources

Prefer documentation **pinned to the exact version** and official release notes; avoid relying on blog posts describing older previews as if the API remained intact:

1. [JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html) — list of JEPs and status for **JDK 25**, released 2025-09-16.
2. [Java SE 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — language, libraries, JFR, runtime upgrades, and removals.
3. [Java SE 25 — Preview Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html) — how to enable `--enable-preview` and version compatibility constraints.
4. [Java SE 25 — API Preview List](https://docs.oracle.com/en/java/javase/25/docs/api/preview-list.html) — confirms `StableValue`, `StructuredTaskScope`, and PEM API are preview.
5. [Java SE 25 — Compact Source Files](https://docs.oracle.com/en/java/javase/25/language/compact-source-files-instance-main-methods.html), [Module Imports](https://docs.oracle.com/en/java/javase/25/language/module-import-declarations.html) — **final** syntax.
6. [Java SE 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — **final** syntax and semantics.
7. [JEP 510 / Java 25 Security Enhancements](https://inside.java/2025/09/24/jdk25-security-enhancements/) — final KDF and preview PEM.
8. [What's new for JFR in JDK 25](https://inside.java/2025/06/03/new-jfr-jdk25/) — experimental JFR CPU-time, JFR method timing/tracing.
9. [Java SE 27 — Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) and [Significant Changes JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — cross-check current status of preview/incubator features when upgrading past JDK 25.
10. [OpenJDK JEP Index](https://openjdk.org/jeps/0) and [JDK 25 Project](https://openjdk.org/projects/jdk/25/) — original JEP list to check evolution history.

**Final rule:** when describing Java 25, always classify **according to JDK 25's own status**; when designing code today, decide based on the **JDK you actually intend to run**. What is final in 25 forms a solid foundation for modern code; what remains preview/incubator/experimental are experimental options that must be guarded with flags, tests, and an upgrade strategy.
