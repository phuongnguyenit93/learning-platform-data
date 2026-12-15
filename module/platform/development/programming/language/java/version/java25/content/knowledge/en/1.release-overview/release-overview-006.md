# Principles for Evaluating Features by Stability, Benefit, and Upgrade Cost

## 1. Why do we need an evaluation framework before using Java 25 features?

Java 25 was released in September 2025 and is a **Long-Term Support (LTS)** line supported by many JDK vendors. Yet an LTS JDK **does not mean every feature appearing in that release is finalized**. Alongside standardized language/API features, JDK 25 also contains proposals in preview, incubator, or experimental status, suitable only for evaluation under controlled conditions.

When upgrading systems from Java 17/21 to Java 25, separate two decisions:

1. **Upgrading the runtime/compiler to JDK 25:** to gain an updated platform, long-term vendor support, and VM, tooling, and standard library improvements; you can upgrade **without** rewriting the application to use new language features.
2. **Selectively adopting individual Java 25 features:** each must demonstrate a distinct benefit, sufficient stability, and acceptable adoption/reversal cost.

For example, a Spring Boot service can run on JDK 25, continue compiling source at the Java 21 level if compatibility is needed, and then test AOT cache and JFR gains in a test environment. There is no requirement to immediately rewrite every constructor to the new syntax, ship preview APIs to production, or convert every `ThreadLocal` to `ScopedValue`.

**Lesson scope:** part of *Java 25 Overview*, topic **"Principles for Evaluating Features by Stability, Benefit, and Upgrade Cost"**, in module `JAVA_VERSION_JAVA25`. The lesson prioritizes knowledge applicable today: checking JEP status, standard APIs, upgrade testing, measuring impact, risk control, and cost planning. Experimental ideas are listed only for classification and to decide **not to use them in production code**, never presented as stable APIs.

### Learning outcomes

After this lesson, you will be able to:

- Distinguish the stability of a **JDK release**, a **JEP/feature**, and the **dependency ecosystem**.
- Choose worthwhile features based on stability, measurable benefit, and upgrade cost.
- Write a concise evaluation record including a baseline, benchmark methodology, and rollback criteria.
- Use current tools such as `jdeps`, `jdeprscan`, `javac --release`, and JFR to assess risks.
- Understand why Java 25 LTS still requires compatibility testing across JDK vendor, build tools, frameworks, AOT, security, and runtime behavior.

## 2. Three decision axes that must be evaluated independently

~~~mermaid
flowchart TD
    A["A JDK 25 feature / change"] --> S["Stability and API commitment level"]
    A --> B["Measurable benefit"]
    A --> C["Migration cost and risk"]
    S --> D{"Passes mandatory hard gates?"}
    B --> D
    C --> D
    D -->|No| E["Do not adopt / experiment only"]
    D -->|Yes| F["PoC and benchmark"]
    F --> G{"Evidence meets threshold?"}
    G -->|No| E
    G -->|Yes| H["Controlled rollout"]
    H --> I["Post-deploy measurement and maintain rollback"]
~~~

**Stability** answers: *Is the API/syntax finalized, does it still require experimental flags, and is its support scope clear?*

**Benefit** answers: *How much startup latency, CPU/heap, or operational error rate does it cut, or how much boilerplate does it remove?* A "cleaner-looking code" improvement has value, but its scope should be bounded to avoid unnecessary large refactors.

**Upgrade cost** answers: *How much code must change, which toolchains must upgrade, how is an AOT cache built/tested, what is the CI/CD cost, and how long does rollback take?* Cost must include ongoing maintenance, not just initial coding time.

A very high benefit score must never compensate for a security violation, a disallowed preview API, or an unsupported platform. Therefore, the workflow must enforce **mandatory exclusion gates** before scoring benefits.

## 3. "Stability" is more than just the LTS label

### 3.1. Stability of the JDK line

JDK 25 is an LTS line by commitment of several vendors, yet **update schedules, patches, support duration, licensing, and CPU architectures** depend on the vendor/distribution. Carrying the LTS label does not automatically guarantee that every binary, container base image, and framework has full support.

When choosing a runtime, verify against current data:

| Question | Required evidence |
| --- | --- |
| Which JDK 25 distribution? | Vendor, build number, checksum, download source |
| Until when are security updates provided? | Official support roadmap and actual contract tier |
| Which OS/CPUs does the runtime support? | OS/architecture matrix, container image |
| Are there licensing requirements? | License for the exact version, usage scope, and update cutoff |
| Do frameworks support Java 25 yet? | Compatibility matrix and actual tests |
| When a CVE drops, who ships updates and who deploys them? | Operational owner and patching schedule |

Java 25 no longer supports OpenJDK's **32-bit x86 port** (JEP 503); if legacy workloads remain on that architecture, resolve the platform issue rather than merely bumping the JDK version. Do not confuse an x86-family CPU with using the **32-bit x86 port**: most modern x86-64 deployments are a different platform.

### 3.2. Stability of individual features

| Status | Proper interpretation | Default policy |
| --- | --- | --- |
| **Final / permanent** | API/syntax finalized in the JDK release under review | Can be evaluated for production adoption when benefits are clear and tests pass |
| **Preview** | Design published for feedback; may change or be dropped | PoC/evaluation per policy only; do not treat as a long-term product foundation without approval |
| **Incubator** | Experimental API in a separate module; still subject to change | Restrict to trials; do not treat as a stable contract |
| **Experimental** | Experimental or diagnostic JVM/tooling capability | Enable intentionally, understanding platform/overhead/flags and scope limits |
| **Removed / deprecated for removal** | No longer supported or scheduled for removal | Exclude from new designs; prioritize removing legacy dependencies |

**Crucial note on timing:** a JEP may be in preview when **Java 25 ships**, and later change status in another JDK release. When making decisions on a JDK newer than Java 25, consult **newer JEPs and docs for the exact target JDK** rather than copying a 2025 preview label as a permanent description of the API. This lesson records statuses **as of JDK 25** and discourages writing new code against superseded old APIs.

### 3.3. Previews must be enabled explicitly

Example testing a JDK 25 preview language feature **in a lab environment**:

~~~bash
javac --enable-preview --release 25 PreviewExample.java
java --enable-preview PreviewExample
~~~

Do not use these two commands to argue that preview code fits a multi-version production application. Code compiled for JDK 25 preview may need edits when moving to the next JDK. `--enable-preview` merely permits preview usage for the matching version—it **does not** guarantee language/API stability.

Features already final in JDK 25, such as `ScopedValue` and `Module Import Declarations`, do not require `--enable-preview` simply to use them.

## 4. Java 25 capabilities worth evaluating today

The table below reflects statuses **as of JDK 25**. It is not an order to "use everything," but a prioritized checklist for matching capabilities to real problems.

| Capability | JEP | JDK 25 Status | Scenarios worth evaluating |
| --- | ---: | --- | --- |
| `ScopedValue` | 506 | Final | Immutable context with scoped processing needing clearer lifecycle than thread-local state |
| Key Derivation Function API (`javax.crypto.KDF`) | 510 | Final | Applications needing standard HKDF/key derivation instead of custom implementations |
| Module Import Declarations | 511 | Final | Sample code/small utilities needing concise imports of packages exported by a module |
| Compact Source Files and Instance Main Methods | 512 | Final | Small programs, learning examples, CLIs/one-file utilities |
| Flexible Constructor Bodies | 513 | Final | Validating input/initializing fields safely before `super(...)` or `this(...)` per language rules |
| AOT Command-Line Ergonomics | 514 | Delivered | Evaluating startup/warm-up with a simpler AOT cache creation flow |
| AOT Method Profiling | 515 | Delivered | Improving warm-up/JIT via profiles generated from representative runs |
| JFR Cooperative Sampling | 518 | Delivered | Evaluating JFR profiling stability and characteristics |
| Compact Object Headers | 519 | Delivered | Verifying footprint/throughput in object-heavy applications |
| JFR Method Timing & Tracing | 520 | Delivered | Targeted diagnostics of key methods with JFR |
| Generational Shenandoah | 521 | Delivered | Evaluating the collector when app latency/heap traits fit |

Here **delivered** only means the JEP shipped in JDK 25; it does not automatically mean the feature fits every workload or every vendor. JVM/GC/JFR features require measurements and implementation checks rather than treating "final" as proof of performance.

### Group not yet ready for main product paths merely because it is "new"

| Capability in Java 25 | JEP | Status in Java 25 | Prudent choice |
| --- | ---: | --- | --- |
| Stable Values | 502 | Preview | Trial on a PoC branch; track API status in the target JDK |
| Structured Concurrency | 505 | Fifth Preview | Evaluate task-scope patterns without locking product code to JDK 25 preview signatures |
| Primitive Types in Patterns, `instanceof`, `switch` | 507 | Third Preview | Trial syntax and track changes across releases only |
| PEM Encodings of Cryptographic Objects | 470 | Preview | Do not depend on a preview API for production security contracts |
| Vector API | 508 | Tenth Incubator | Trial in specialized benchmarks with a stable fallback |
| JFR CPU-Time Profiling | 509 | Experimental | Enable only for bounded diagnostics; check platform support |

This table does not teach preview interfaces as finalized APIs. Instead, it teaches **how to recognize commitment levels**. For applications running on a newer JDK, check that release's docs/JEPs to see whether features have finalized or changed usage.

## 5. Put a real problem ahead of feature names

A problem-driven selection table:

| Existing problem | Capability to try | What must be measured |
| --- | --- | --- |
| Learning/CLI code has too much boilerplate | Compact source files, module imports | How many lines saved, readability, and packaging impact? |
| Constructor validation had to sit after `super(...)` the old way | Flexible constructor bodies | Which workarounds are eliminated; are inheritance tests safer? |
| Temporary context leaks when using `ThreadLocal` | `ScopedValue` | Is the scope clean, immutable, and aligned with async/task lifecycles? |
| Need safe HKDF key derivation | `javax.crypto.KDF` | Are algorithm/provider support, key handling, and security policies satisfied? |
| Slow startup/scale-out | AOT cache/profiling | How much does p50/p95 startup drop with a real cache and workload? |
| Slowdown from CPU or anomalous latency | JFR (including new 25 capabilities) | Can bottlenecks be found without unacceptable overhead? |
| High heap footprint with many objects | Compact object headers | How much do RSS/heap/GC shrink on a real workload? |

**Never use tools to invent a problem.** If startup is already below SLO thresholds, an AOT cache may not justify extra CI/CD complexity. If code is already simple and stable, there is no reason to refactor thousands of constructors just to "look like Java 25."

## 6. Calculate benefits with metrics, not gut feeling

Choose a baseline and representative metrics, and measure before/after under identical conditions.

| Value category | Metrics | How to capture |
| --- | --- | --- |
| Startup performance | startup p50/p95, time-to-ready | From JVM start to verified readiness |
| Warm-up | throughput/latency in the first N minutes | Representative traffic across phases |
| Latency | p50/p95/p99 per endpoint/use case | Compare under identical QPS and data |
| Resources | RSS, heap, CPU, GC pauses, allocations | JFR/JMX/metrics with identical config |
| Security | count of homegrown crypto deps, issue count | Threat-model/crypto-provider audit |
| Code quality | duplicate code, context-cleanup sites, test coverage | Review diff scope and post-deploy defects |
| Operations | MTTR, triage cost, rollback count | Real incidents and game-day drills |
| Compatibility | passing tests, reflection/agent/framework errors | CI matrix and canary |

For performance, run multiple iterations, warm up workloads properly, and control for CPU throttling, GC, and workload noise. One faster launch is not enough to prove JDK 25 or a JEP yields meaningful improvement.

**Calculation example:** baseline startup p95 is 4.0 s; after building a valid AOT cache it drops to 3.0 s. Relative reduction = `(4.0 - 3.0) / 4.0 = 25%`. Yet production rollout still depends on memory usage, cache build time, reproducibility, and cross-environment compatibility.

## 7. Account fully for upgrade costs

Separate one-time costs from ongoing maintenance costs:

| Cost group | Questions |
| --- | --- |
| Build/CI | Do Maven/Gradle, compilers, test runners, annotation processors, and plugins recognize JDK 25 yet? |
| Frameworks/libraries | Do Spring, Hibernate, drivers, Byte Buddy, mocking/agents, and Testcontainers support it? |
| Runtime/container | Are base images, architectures, GCs, native libraries, and startup scripts compatible? |
| Source migration | How hard is fixing legacy code, internal APIs, reflection, illegal access, or previews? |
| Tests and benchmarks | Do integration, performance, chaos, and security tests need additions? |
| Operations | Do monitoring, JFR agents, heap diagnostics, debug symbols, or rollback paths change? |
| AOT | Are representative training and cache storage per artifact/JDK/OS/CPU needed? |
| Security/compliance | Crypto providers, TLS, certificates, licensing, and CVE patching plans? |
| Training | Does the team understand `ScopedValue`, structured tasks, AOT/JFR, and new tools? |
| Long-term maintenance | Cost of maintaining multiple JDKs, code branches, and build profiles over time? |

A simple estimation model:

~~~text
Total cost =
  development / code-fix cost
+ testing and benchmarking cost
+ CI/CD + deployment infrastructure cost
+ recurring operational cost
+ training, support, and compliance cost
+ risk and rollback contingency cost
~~~

Do not collapse total cost into a vague "difficulty score." Specify person-days, impacted pipelines, allowed downtime windows, and infrastructure costs if budget approval is required.

### Distinguish technical cost from behavior-change cost

Upgrading from Java 21 to 25 **while keeping the same source level** typically touches far less code than simultaneously adopting Java 25 syntax, switching GCs, changing security providers, and redesigning async flows. Changing too many variables at once makes root-cause analysis painful when bugs appear.

Therefore, split the work into **upgrading the runtime**, **verifying operations**, and then **selectively adopting features that deliver clear benefits**.

## 8. Applying the principles to features finalized in Java 25

Not every final feature has the same benefit-to-cost ratio. Read each example below as an **evaluation case**, not advice to refactor an entire system.

### 8.1. Compact source files and instance main methods — JEP 512

When writing a small utility or a first lesson, Java 25 permits a concise style:

~~~java
// File: Hello.java (JDK 25)
void main() {
    IO.println("Hello from Java 25");
}
~~~

Run with JDK 25:

~~~bash
java Hello.java
~~~

This feature is **final in Java 25**; it is not preview syntax needing `--enable-preview`. `IO.println(...)` belongs to `java.lang.IO` in Java 25 and handles simple console printing.

Three-axis evaluation:

- **Stability:** final, using standard JDK 25 tooling.
- **Benefit:** short source programs, easy onboarding, compact scripts/utilities.
- **Cost:** low for standalone files, but high if forcing multi-package Spring Boot apps into a structure meant for small programs.

**Reasonable decision:** encouraged in tutorials, exercises, and simple CLIs. Do not try to replace every ordinary class in a large codebase. If a utility must run on Java 21, reconsider because Java 25 source is not backward-compatible with a Java 21 compiler.

### 8.2. Module Import Declarations — JEP 511

Java 25 allows importing packages exported by a module as follows:

~~~java
import module java.base;

void main() {
    var names = List.of("alpha", "beta");
    IO.println(names);
}
~~~

This example uses Java 25 source syntax. Its purpose is shortening code that uses many standard packages; for example, `List` comes from `java.util`, exported by `java.base`.

**Do not misunderstand:** `import module java.base;` does **not** create a `module-info.java` for an application, does not declare project module-graph requirements, does not open internal packages, and is not a way to bypass JPMS encapsulation.

In large applications, explicit imports often make a source file's dependencies easier to spot. Pick module imports only when readability gains clearly outweigh the reduced visibility of which names enter scope.

### 8.3. Flexible Constructor Bodies — JEP 513

In some cases, a constructor must validate inputs **before** passing data to a superclass constructor. Java 25 allows certain valid statements before `super(...)` or `this(...)`:

~~~java
class BaseCapacity {
    BaseCapacity(int capacity) {
        // Initialize superclass state.
    }
}

class StorageCapacity extends BaseCapacity {
    StorageCapacity(int capacity) {
        if (capacity <= 0) {
            throw new IllegalArgumentException("capacity must be positive");
        }
        super(capacity);
    }
}
~~~

Mandatory boundary: statements before `super(...)` cannot freely use the `this` object being constructed; language rules restricting instance state/dispatch in the constructor prologue must be respected.

**Value:** expresses validation more naturally, reducing some workarounds or unnecessary helper calls. **Cost:** requires building with a JDK/source level supporting Java 25; no need to alter old constructors if they are already clear and safe.

### 8.4. ScopedValue — JEP 506

`ScopedValue` provides a mechanism to attach context data over a **bounded dynamic scope**, designed around values that remain immutable after binding. Example:

~~~java
public class ScopedContextDemo {

    private static final ScopedValue<String> REQUEST_CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_CONTEXT, "diagnostics-only")
                .run(ScopedContextDemo::handle);
    }

    static void handle() {
        String context = REQUEST_CONTEXT.get();
        System.out.println(context);
    }
}
~~~

This illustrates Java 25 code—no preview flag is needed for `ScopedValue`. When the scope ends, the binding is no longer active in that scope; accessing it outside an active binding does not behave like reading a global variable.

Evaluation:

- **Stability:** `ScopedValue` is final in Java 25.
- **Benefit:** clarifies context-data lifecycles compared to improperly cleaned `ThreadLocal` usage; fits many structured operations.
- **Cost and risk:** requires understanding binding scope, child threads, context propagation, active framework APIs, and differences from mutable thread-local state.

**Do not mechanically replace every `ThreadLocal`.** For mutable state needing updates or framework integrations that expect `ThreadLocal`, switching to `ScopedValue` can break the model. Test against actual executors, virtual threads, and tracing/security libraries if used.

### 8.5. Key Derivation Function API — JEP 510

Java 25 adds `javax.crypto.KDF` to derive keying material using supported algorithms. An HKDF example:

~~~java
import java.nio.charset.StandardCharsets;
import javax.crypto.KDF;
import javax.crypto.SecretKey;
import javax.crypto.spec.HKDFParameterSpec;

class KeyDerivationExample {

    static SecretKey deriveAesKey(byte[] ikm, byte[] salt) throws Exception {
        byte[] info = "service-key-v1".getBytes(StandardCharsets.UTF_8);

        var spec = HKDFParameterSpec.ofExtract()
                .addIKM(ikm)
                .addSalt(salt)
                .thenExpand(info, 32);

        KDF kdf = KDF.getInstance("HKDF-SHA256");
        return kdf.deriveKey("AES", spec);
    }
}
~~~

This snippet illustrates the API only, not a complete key-management design. `ikm` must be keying material with suitable entropy; `salt` and `info` carry protocol-specific semantics; providers, key lifecycle, secrets in memory, algorithm policies, and threat models must all be checked.

**HKDF is not a default choice for hashing user passwords.** Password-based key derivation has different requirements (CPU/memory cost, salts, brute-force resistance policies). Never use an HKDF example as a recipe for password handling.

API stability is high, yet **security migration cost** can still be significant if legacy code uses different formats, providers, or protocols. Swap key-derivation logic only with test vectors, protocol compatibility checks, and security review.

## 9. Evaluating AOT cache and practical warm-up gains

JDK 25 continues AOT improvements to cut application startup and warm-up times. Two notable JEPs:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** makes the cache-creation workflow more convenient.
- **JEP 515 — Ahead-of-Time Method Profiling:** supplies profile data from a prior run to aid JIT warm-up optimization.

They neither turn the JVM into a native-image executable nor guarantee identical speedups across all apps.

### 9.1. AOT cache trial pattern

For a Java application packaged as `app.jar` on JDK 25, you can test:

~~~bash
# Training phase: run a representative workload, then stop the app cleanly.
java -XX:AOTCacheOutput=app.aot -jar app.jar

# Experimental deployment phase: reuse the generated cache.
java -XX:AOTCache=app.aot -jar app.jar
~~~

The first command creates the cache once training and assembly finish, per JDK 25's mechanism. For long-running servers, exercise startup and representative business flows, then trigger a controlled shutdown to write the cache. Never assume merely running the command produces a cache while the server stays running.

### 9.2. Mandatory conditions

- Caches depend on the **application build/JDK/OS/CPU and JVM options**. Changing any factor can require regenerating the cache or render it unusable.
- Training must represent actual class loading and startup paths, while excluding real customer data or live secrets.
- Compare **identical app jar, JDK 25 build, and container resources**: run uncached, then cached.
- Record `time-to-ready`, startup p50/p95, warm-up throughput, RSS, CPU, and the cost of building/storing/distributing the cache.
- Roll back by launching the same application without the cache flag if results fall short; avoid changing multiple JVM flags in the same test.

If a server runs 24/7 and restarts rarely, weigh AOT gains against CI/CD complexity. Conversely, serverless functions, fast autoscaling, or batch jobs may benefit far more.

### 9.3. Net-benefit evaluation

An AOT change is worthwhile only when:

~~~text
Measured gains during startup/warm-up
  > cache build cost + storage/distribution + extra deployment complexity
    + cache-incompatibility risk + operational effort
~~~

This formula is a mental model, not a demand to convert everything into currency. If an app violates startup SLOs, even modest gains can matter. If startup is already healthy, cache creation costs may outweigh benefits.

## 10. Evaluating JFR, profiling, and VM improvements

Java Flight Recorder (JFR) remains essential for investigating JVM performance; Java 25 brings profiling/monitoring enhancements such as JEP 518 and 520. JEP 509 (**CPU-Time Profiling**) is **experimental in JDK 25**: trial it only within supported scopes and platforms, not as a default cross-environment CPU meter.

### 10.1. Capturing a JFR baseline

Example using `jcmd` and `jfr` from the matching JDK:

~~~bash
# Find PID via jcmd -l or a process management tool.
jcmd -l

# Example PID 12345: record 120 seconds for analysis.
jcmd 12345 JFR.start name=upgrade-baseline settings=profile duration=120s filename=baseline.jfr

# Inspect recording summary.
jfr summary baseline.jfr
~~~

The number 12345 and filenames are examples. You need JVM process access permissions and a writable output path. In production systems, JFR files may contain stacks, class names, hostnames, or operational details; enforce access controls and retention policies.

When using JFR Method Timing & Tracing (JEP 520), limit scope to methods genuinely under investigation; broad instrumentation can increase overhead. Compare throughput/latency with and without detailed recording enabled.

### 10.2. Evaluating Compact Object Headers and GC

JEP 519 alters object header layout, potentially affecting footprint in applications allocating many objects. Some memory/GC gains come from the new JDK **without source changes**, yet still require measurement.

When evaluating a collector like Generational Shenandoah (JEP 521), consider workload latency, throughput, CPU budget, and heap size. Do not switch to a new GC merely because it shipped in JDK 25; compare against the baseline collector in the exact deployment environment and JDK distribution in use.

### 10.3. Benchmark results must be credible

A minimal benchmark report should record:

| Condition | What to record |
| --- | --- |
| JDK | Vendor, exact `java -version` build |
| App | Commit/artifact checksum, dependencies |
| Environment | OS, CPU, RAM, container limits |
| JVM flags | GC, heap, JFR, AOT, and any other flags |
| Load | Request mix, concurrency, data size |
| Warm-up | Warm-up procedure and measurement window |
| Results | Median, p95/p99, variance, error rate |
| Cost | RSS, CPU, cache artifact size, CI duration |
| Conclusion | Were pre-set thresholds met? |

Never extrapolate synthetic JEP benchmark numbers as a promise for applications heavily bound by databases or network I/O.

## 11. Compatibility checks before upgrading the JDK

JEP stability is only part of the picture. A running application can be affected by runtime changes, stricter JDK internal access, reflection, bytecode instrumentation, or native libraries.

### 11.1. Platform inventory

Start from a written inventory of the running environment:

~~~text
Application: order-service
Current JDK: Java 21 (vendor + exact build)
Target JDK: Java 25 (vendor + exact build)
OS/container: Linux x86-64, digest-pinned image
Build: Maven/Gradle version, compiler plugin, annotation processors
Framework: Spring Boot, Hibernate, database driver
Agents: JFR, tracing, monitoring, security agent
Compatibility: services still on Java 17/21, client libraries
Rollback: current image + old config + traffic-shift plan
~~~

This is a template form, not the actual state of a real system. The goal is avoiding "just swap `JAVA_HOME`" and assuming the upgrade is complete.

### 11.2. Toolchain verification

~~~bash
java -version
javac -version
mvn -version
gradle --version
~~~

When using the Maven Wrapper or Gradle Wrapper, prefer the project's wrapper commands so CI runners use identical versions. With Maven, control the source/API level via compiler settings:

~~~xml
<properties>
    <maven.compiler.release>25</maven.compiler.release>
</properties>
~~~

This is an example **when intentionally compiling Java 25 code**. If artifacts must continue running on Java 21, keep `--release 21` and **do not** use Java 25 APIs in shared source; never confuse "the JDK running the compiler is 25" with "target bytecode and libraries are Java 25."

### 11.3. Detecting JDK internal APIs and deprecated APIs

Current JDK tools aid static analysis:

~~~bash
# Find references to JDK internal APIs.
jdeps --jdk-internals app.jar

# Check usage of APIs deprecated for the target release.
jdeprscan --release 25 app.jar
~~~

Interpret results in the context of actual dependencies. `jdeps` catches only references visible to static analysis; reflection or dynamically generated code may not appear. `jdeprscan` and compiler warnings help build a change list, but cannot replace integration tests.

Also review:

- Bytecode/agent libraries (mocking, instrumentation, APM, code coverage).
- Annotation processors, Lombok, or build plugins supporting the new compiler.
- TLS, certificates, keystore formats, and security providers.
- Native libraries/JNI/FFM and CPU architectures.
- Container base images, timezone data, charsets, and locales.
- JVM flags that were removed or changed behavior.
- GC, memory sizing, startup, and JFR profiling.

Avoid restoring access to JDK internals indefinitely with `--add-opens` or `--add-exports` when public APIs exist; if forced to use them, document which dependency requires them, a removal deadline, and tests for the next JDK upgrade.

### 11.4. Target test matrix

| Layer | Examples | Pass criteria |
| --- | --- | --- |
| Unit | Domain logic, constructors, collections | Results match baseline |
| Integration | Database, message broker, REST clients | Transactions and serialization preserved |
| Security | TLS/crypto providers, token handling | No unintended protocol changes |
| Build | Compile/package/test, reflection, agents | No plugin/bytecode failures |
| Contract | HTTP/JSON, message schemas, gRPC | Legacy consumers remain compatible |
| Performance | Load tests, JFR, AOT, GC | Stays within latency/CPU/memory budgets |
| Deployment | Container image, readiness, startup | Rollout/rollback works cleanly |
| Observability | Logs, metrics, traces, JFR | No lost diagnostics, no leaked secrets |

Never let a new test using Java 25 features break modules or tooling that must remain compatible with older runtimes.

## 12. A scoring framework with exclusion gates

**Hard gates** are checked before scoring:

- The feature is not final and production policy disallows preview/incubator/experimental features.
- The toolchain, framework, or JDK distribution lacks support for the target deployment.
- No tests prove compatibility, or a security violation exists.
- No viable rollback exists for severe incidents.
- Measurement/infrastructure costs exceed mandatory budgets.

If any gate fails, choose **bounded experimentation** or **defer adoption**—never use a high composite score to rationalize away hard-gate risk.

Next, score each criterion from 1 to 5. Suggested rubric:

| Criterion | 1 point | 3 points | 5 points |
| --- | --- | --- | --- |
| Stability & support | Unclear or experimental | Final, but ecosystem evidence is thin | Final; runtime/vendor/toolchain verified |
| Practical benefit | No data | PoC shows positive signals | Representative benchmarks/tests meet goals |
| Low migration cost | Large refactor, many dependencies | Bounded changes with tests | Small change, simple rollback |
| Low operational risk | Risks outage or sensitive data exposure | Needs canary and controls | Does not touch critical path, clear monitoring |
| Maintainability | Increases version/tool lock-in | Team can learn and operate | Documented, owned, tested, update-planned |

Reference total score:

~~~text
Score = 0.30 × Stability
      + 0.30 × Benefit
      + 0.20 × LowMigrationCost
      + 0.10 × LowOperationalRisk
      + 0.10 × Maintainability
~~~

Note that **higher** `LowMigrationCost` and `LowOperationalRisk` mean lower cost and lower risk, so the total score increases toward better options. Weights are illustrative; teams should adjust them for payment/security systems, latency-sensitive services, or educational projects.

Avoid mechanical cutoffs, though rough guidelines help:

- **4.0–5.0** and passes hard gates: prioritize canary trials and post-rollout measurement.
- **3.0–under 4.0:** run further PoCs/benchmarks; deploy only if gains are substantial.
- **Under 3.0:** defer or confine to lab experiments.

A final feature does not automatically earn 5 points for "benefit"; real data is required.

### Example evaluation sheet

~~~yaml
feature: "AOT cache for frequently restarting service"
targetJdk: "25 - vendor/build pinned in CI"
lifecycleAtTargetJdk: "delivered"
problem: "time-to-ready p95 exceeds target"
baseline:
  startupP95Seconds: 4.0
candidate:
  startupP95Seconds: 3.0
risk:
  - "Cache depends on JDK version and artifact"
  - "Training must represent real startup"
  - "Increases CI duration and artifact size"
decision: "Canary; do not enable across all services yet"
acceptance: "p95 reduced >= 15%, CPU/RSS within budget"
rollback: "Drop -XX:AOTCache flag and revert to standard image"
~~~

The YAML sheet above is only a **lesson decision-record template**, not a formal Oracle/OpenJDK format or file required in a repository.

## 13. Case study: migrating services from Java 21 to Java 25

A team maintains 12 Spring Boot services on Java 21. Only three services suffer slow startup p95, one uses `ThreadLocal` for request context, and several rely on an already-vetted cryptography library.

### Approach A — Adopt every feature at once

The team upgrades to Java 25, rewrites constructors broadly, overhauls context propagation, switches GCs, migrates crypto, turns on AOT across all services, and enables new preview APIs. Result: too many variables change simultaneously, making root causes impossible to isolate when failures occur.

Under evaluation principles, this approach **should not be chosen**.

### Approach B — Separate runtime upgrade from feature adoption

**Phase 1: standardize the foundation.** Verify JDK vendor, support roadmap, build plugins, and Spring Boot/driver compatibility; test and canary on Java 25 without changing business APIs.

**Phase 2: prioritize by bottlenecks.** Trial AOT cache on the three slow-starting services, measuring p95 on representative workloads. Leave it off for the nine services without startup issues.

**Phase 3: targeted code improvements.** Evaluate `ScopedValue` only where `ThreadLocal` lifecycle bugs exist and context-propagation tests are in place. Do not refactor working framework integrations without measured gains.

**Phase 4: security/diagnostics updates.** Adopt `KDF` where key derivation is genuinely needed and security-reviewed; use JFR to locate CPU/memory bottlenecks. Never write custom cryptography just to try a new API.

**Phase 5: keep previews in the lab.** Track Structured Concurrency, Vector API, or other previews via PoCs outside mandatory product paths; re-evaluate their status on newer JDKs if future adoption is desired.

Lesson: the core value of upgrading is not "having used every JEP," but **moving to a supported runtime, reducing risk, and solving evidence-backed problems**.

### Illustrative decision table

| Item | Priority | Decision |
| --- | --- | --- |
| Java 25 runtime and security updates | High | Upgrade once ecosystem and smoke/load tests pass |
| AOT for 3 slow-starting services | Medium–High | Canary based on measured results |
| `ScopedValue` in 1 module with context bugs | Medium | PoC and test propagation first |
| Compact source for internal CLIs | Low | Apply where readability benefits |
| Refactoring all constructors | Low | Skip unless solving a clear defect/gap |
| Vector API incubator | Not a production baseline | Specialized benchmarks only |
| Experimental CPU-Time JFR | Incident-driven | Controlled trials on supported platforms |

## 14. Verifiable rollout and rollback workflow

A recommended workflow:

~~~mermaid
flowchart TD
    A["Inventory JDK/vendor/dependencies"] --> B["Select target JDK 25 and hard gates"]
    B --> C["Run tests on new runtime, keep old code"]
    C --> D{"Regression?"}
    D -->|Yes| E["Fix compatibility / halt rollout"]
    D -->|No| F["Isolated PoC per JEP needing benefit"]
    F --> G["Benchmark, security, operations"]
    G --> H{"Supporting evidence?"}
    H -->|No| I["Do not adopt feature"]
    H -->|Yes| J["Canary and observe"]
    J --> K{"SLOs and tests stable?"}
    K -->|No| L["Roll back image/flags"]
    K -->|Yes| M["Controlled expansion and write ADR"]
~~~

Each rollout should change as few variables as possible. For example:

1. Run a production canary changing **only the JDK runtime**.
2. Once stable, trial **only the AOT cache** on one suitable service.
3. Only later consider a small, scoped `ScopedValue` refactor.
4. For JFR, run time-bounded profiling without altering source code.
5. If testing a new GC, separate it from AOT rollouts so metrics remain interpretable.

Monitor at least startup p95, error rate, latency p95/p99, memory RSS, CPU, GC pauses, crashes/restarts, connection pools, TLS failures, and tracing/exporter errors. Retain pre-upgrade artifacts/container images for reliable rollback.

Never work around issues by temporarily deleting failing tests or spraying `--add-opens` broadly without evaluating consequences; manage compatibility exceptions with explicit expiration dates.

## 15. Common mistakes when evaluating features

### "LTS means every JEP is stable"

False. The JDK line and an individual feature's status are separate concerns. Java 25 LTS explicitly includes preview, incubator, and experimental features.

### "Without previews, Java 25 has no value"

False. The runtime foundation, finalized features, JFR tooling, VM/JIT/AOT improvements, and security updates deliver value without previews.

### "Final means guaranteed faster"

False. Final syntax may improve expressiveness rather than performance. For VM/JFR/AOT changes, gains depend on workload and configuration.

### "Updating the JDK requires raising source level to 25"

False. To maintain Java 21 compatibility, use the newer compiler/JDK with `--release 21` and stick to target APIs. Actively adopting Java 25 APIs requires consumers to have a matching runtime.

### "AOT cache is like native image and works on any machine"

False. Caches are tied to the application build, JDK/platform, and relevant flags. Build caches under controlled build/deploy policies and measure benefits.

### "ScopedValue replaces every ThreadLocal"

False. `ScopedValue` fits scoped context with immutable bindings, not all patterns of mutable thread-local state.

### "Broad JFR has zero performance impact"

False. JFR has low-overhead modes, yet detailed method timing/tracing or specialized events still require benchmarking and bounded scope. Experimental CPU-time profiling should not be enabled everywhere by default.

### "Green unit tests are enough"

False. JDK upgrades can affect reflection, agents, TLS, native libraries, GC, and runtime flags. Integration, performance, and canary testing are needed.

### "Java licensing is identical across all vendors and updates"

False. Evaluate licensing and support duration per distribution, update version, usage model, and contract. Never infer perpetual free usage rights from the LTS label.

## 16. Short ADR template to finalize upgrade decisions

An *Architecture Decision Record* (ADR) need not be long, but must tell others **why**, **what evidence supports it**, and **when to revisit it**.

~~~markdown
# ADR: Evaluating [Java 25 feature name]

- Date / owner:
- JDK vendor, build, OS/architecture:
- Official JEP/API source:
- Status in target JDK version:
- Problem and SLOs/quality criteria to improve:
- Baseline option:
- Feature-enabled option:
- Hard gates: pass/fail and explanation
- Measured benefits: p50/p95, CPU, RAM, or code-quality metrics
- One-time cost, recurring operational cost:
- Security/compatibility risks and contingencies:
- Decision: adopt / continue PoC / defer
- Canary and rollback plan:
- Review date/trigger:
~~~

This template works for three very different decision types:

- **Choosing the JDK 25 runtime:** focus on compatibility, support, security updates, and operations.
- **Using final source features:** focus on readability, toolchain support, and target bytecode/API.
- **Using VM optimizations or tooling:** focus on benchmarks, platform, flags, deployment cost, and diagnostics.

Do not turn an ADR into a rubber stamp to skip tests. Every approved item should link to runnable commands, reports, or verifiable evidence.

## 17. Hands-on exercise: selecting features for a hypothetical system

### Prompt

You own an order-management service running Java 21 with Spring Boot, PostgreSQL, and a metrics/tracing stack. The team wants to move to Java 25 for long-term support. Reported issues:

- Startup p95 exceeds requirements during scale-out.
- One module implements a custom internal HKDF utility.
- Some request context uses `ThreadLocal` and is occasionally forgotten to be cleared on error paths.
- The team wants to rewrite every main class and constructor to "look like Java 25."
- One member wants to enable every new JFR event and preview feature directly in production.

### Tasks

1. **Create an inventory:** record JDK vendor/build, build tools, frameworks, drivers, agents, OS/CPU, and target support policy.
2. **Split the two decisions:** upgrading the Java 25 runtime separately from adopting individual features.
3. **Classify stability:** for `ScopedValue`, `KDF`, compact source, constructor bodies, AOT, and JFR; explicitly mark preview/experimental items to restrict.
4. **Build a benefit table:** propose baseline startup, CPU, memory, error-rate, and context checks.
5. **Define hard gates:** library compatibility, licensing, security, rollback, canary.
6. **Trial AOT cache in a lab:** run a representative workload, measure startup with/without cache, never using real customer data.
7. **Evaluate `ScopedValue`:** write a small PoC with immutable scope, verify behavior outside scope and across real async paths; do not replace every `ThreadLocal`.
8. **Evaluate `KDF`:** cross-check the standard API against test vectors and provider config; request security review before replacing internal crypto.
9. **Build a decision matrix:** pick one improvement to canary, one to keep in PoC, and one change to defer.
10. **Write an ADR:** every conclusion must include rationale and post-deployment observability.

### Suggested expected outcomes

| Proposal | Reasonable conclusion |
| --- | --- |
| Runtime upgrade 21 → 25 | Prioritize once toolchain/framework and deployment matrix pass |
| AOT for slow-starting service | PoC/benchmark, then canary if benefits are proven |
| `ScopedValue` for leaked context | Small refactor with lifecycle and async-propagation tests |
| `KDF` replacing custom HKDF utility | Prioritize security review and compatibility checks first |
| Compact main for entire Spring Boot app | Unnecessary; solves no real pain point |
| Rewriting all constructors to new syntax | Defer unless fixing a concrete bug/gap |
| Enabling experimental CPU-Time JFR on all pods | Do not do; trial selectively only when diagnosing |
| Preview APIs in core production code | Defer per policy; verify status on target JDK |

Results do not have to match every row verbatim. An alternative decision can still be valid if backed by **measurable evidence, clear risk gates, and a rollback plan**.

### Self-assessment questions

1. Does Java 25 being LTS mean every JEP in 25 is final?
2. Why separate upgrading the JVM runtime from refactoring source to use new JEPs?
3. When is `--release 21` useful even though the build runs on JDK 25?
4. Why is `ScopedValue` not a one-to-one replacement for every `ThreadLocal`?
5. Why might an application that rarely restarts not need an AOT cache?
6. For `KDF`, why does a final API still require a threat model and test vectors?
7. Must a preview feature in JDK 25 stay preview forever in subsequent JDKs?
8. Why must a high benefit score never override a security or support hard gate?
9. Which GC/JVM changes can affect an application without changing source code?
10. What information must accompany a "20% speedup" claim so others can reproduce it?

## 18. Java 25 feature approval checklist

- [ ] Verified JDK vendor, exact build, OS, CPU, and security-update end date.
- [ ] Checked official docs for the JEP/API **on the actual deployed JDK**, not old preview articles as the final reference.
- [ ] Feature is final/delivered, or governed by an explicit experimentation policy.
- [ ] Did not pick removed APIs or legacy features as a base for new code.
- [ ] Identified a real problem and target benefit metrics to improve.
- [ ] Preserved baseline, test data, and benchmark environment for reproducibility.
- [ ] Verified frameworks, dependencies, build tools, bytecode agents, and native libraries.
- [ ] Ran `jdeps`/`jdeprscan` plus supplemental tests for reflection/runtime behavior.
- [ ] If using Java 25 source, documented runtime requirements and consumer compatibility.
- [ ] If using crypto APIs, prepared test vectors, provider review, and threat model.
- [ ] If using AOT, established representative training, cache rebuild policy, and no-cache fallback.
- [ ] If using detailed JFR profiling, bounded scope, checked overhead, and protected data.
- [ ] Accounted for development, CI/CD, operational, training, and risk costs.
- [ ] Passed hard gates before scoring benefits.
- [ ] Defined canary rollout, monitoring metrics, and a viable rollback plan.
- [ ] Recorded an ADR or brief document noting the decision, owner, and review date.

**Concluding principle:** *Using Java 25* can be the right platform upgrade for modern systems, while *adopting each Java 25 feature* must have its own justification. Favor finalized APIs/syntax with proven practical benefits and tests; restrict preview/incubator/experimental capabilities to authorized bounds, and never revive superseded legacy techniques. Good decisions are backed by evidence, costed upfront, and reversible if initial assumptions fail.

## 19. Official references and how to keep knowledge current

The sources below help verify JEP status and behavior **for JDK 25**, and do not replace checking compatibility matrices for your actual vendor and target JDK.

- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): lists notable changes to review when migrating.
- [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): confirms finalized and preview language features.
- [Oracle JDK 25 Migration Guide](https://docs.oracle.com/en/java/javase/25/migrate/preparing-migration.html): compatibility guidance, `jdeps`, compiler, and pre-upgrade checks.
- [Java SE 25 — Preview Features](https://docs.oracle.com/en/java/javase/25/language/preview-language-vm-features.html): how to enable preview and cross-release compatibility limits.
- [JDK 25 — javac command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html): `--release`, `--enable-preview`, and compilation options.
- [JDK 25 — java command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): launcher flags and AOT cache.
- [Java SE 25 — javax.crypto.KDF](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/KDF.html): API and key-derivation methods.
- [JDK 25 — JFR performance troubleshooting](https://docs.oracle.com/en/java/javase/25/troubleshoot/troubleshoot-performance-issues-using-jfr.html): using JFR to investigate performance.
- [OpenJDK Project JDK 25](https://openjdk.org/projects/jdk/25/): list of JEPs integrated into the release.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): support timelines by JDK line and product.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [JEP 510 — KDF API](https://openjdk.org/jeps/510), [JEP 511 — Module Import Declarations](https://openjdk.org/jeps/511), [JEP 512 — Compact Source Files](https://openjdk.org/jeps/512), [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): foundations for the finalized feature examples.
- [JEP 514 — AOT Command-Line Ergonomics](https://openjdk.org/jeps/514), [JEP 515 — AOT Method Profiling](https://openjdk.org/jeps/515), [JEP 520 — JFR Method Timing & Tracing](https://openjdk.org/jeps/520): tooling/VM features to evaluate against real workloads.

**How to keep documentation from going stale:** when a feature moves from preview → final in a subsequent JDK release, update the assessment using that release's docs/JEPs and re-run tests. Never copy preview code from an older release, never extrapolate backwards from the latest release notes to assume support in Java 25, and never conflate an API's status with vendor support commitments.
