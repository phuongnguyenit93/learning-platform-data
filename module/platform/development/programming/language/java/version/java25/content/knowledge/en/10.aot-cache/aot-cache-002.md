# The relationship between AOT cache, class loading, class linking, JIT, and CDS

## 1. Goal: understanding AOT cache across the entire JVM lifecycle

In **JAVA_VERSION_JAVA25**, the AOT cache is a capability for optimizing startup and warm-up times of Java applications. To use it properly, you need to understand which phases of the JVM it affects and how it relates to **class loading**, **class linking**, **JIT compilation**, and **Class Data Sharing (CDS)**.

This lesson focuses on Java 25 and its currently supported mechanisms:

- **JEP 483 — Ahead-of-Time Class Loading and Linking:** the foundation of the AOT cache introduced in JDK 24, storing class and object data that can be reused across runs.
- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** finalized in Java 25, simplifying cache creation with a single common command.
- **JEP 515 — Ahead-of-Time Method Profiling:** finalized in Java 25, bringing method execution profiles from the training run into the AOT cache so the JIT has optimization information earlier.
- **CDS:** the class data sharing mechanism still exists; the AOT cache builds on this foundation and expands the scope of optimization.
- **JIT:** remains the dynamic compiler inside the JVM. The AOT cache helps the JIT start optimizing earlier; it does not replace the entire dynamic compilation process.

After this lesson, you should be able to answer:

1. Where do class loading, linking, and initialization occur in a class's lifecycle?
2. What data does the AOT cache store, and what work does it help skip when the JVM starts?
3. How does JEP 515 help the JIT when method profiles from the training run are available?
4. How does the AOT cache differ from CDS, and when should you prefer the AOT cache on Java 25?
5. How must the cache be regenerated when the application, JDK, operating system, or CPU architecture changes?
6. How can you verify that the cache is actually being used and delivering benefits for your workload?

**Version scope:** the examples use Java 25 AOT cache syntax and do not require preview features. Do not confuse the AOT cache with GraalVM Native Image, Spring AOT processing, or compiling an entire application into a native executable.

## 2. The big picture: from bytecode to machine code

A typical Java program is compiled into bytecode. At runtime, the JVM loads classes, links classes, initializes classes when needed, and executes bytecode. The JIT observes behavior and compiles suitable methods into machine code during execution.

The AOT cache supplements data collected in a prior training run to reduce part of the repeated work on subsequent startups.

```mermaid
flowchart TD
    A["Java source"] --> B["javac / bytecode in JAR"]
    B --> C["JVM startup"]
    C --> D["Class loading"]
    D --> E["Class linking<br/>verify / prepare / resolve"]
    E --> F["Class initialization when needed"]
    F --> G["Bytecode execution"]
    G --> H["JIT collects runtime profiles"]
    H --> I["JIT compiles hot methods<br/>into native code"]
    T["Training run"] --> J["AOT cache"]
    J --> D
    J --> E
    J --> H
```

In a run with a cache, the JVM can reuse already-processed class data and recorded method profiles. The JIT still operates to generate machine code and continues adapting to the application's actual behavior.

An accurate way to state this is:

- The AOT cache **shifts part of the class preparation and profile collection work earlier**, to the training/assembly phase.
- The JIT **still compiles dynamically in production**, but can receive profiles early to start optimizing hot methods sooner.
- The JVM still executes the application on the Java runtime; the AOT cache does not eliminate bytecode, does not guarantee that every method already has native code, and does not turn a JAR into a native executable.

## 3. Class loading, linking, and initialization are three distinct phases

To understand the cache, you need to distinguish three steps in a class's lifecycle.

### 3.1. Class loading — loading the class definition

The class loader finds and loads a class definition from an appropriate source, for example:

- A JAR on the classpath or module path.
- The JDK runtime image.
- A custom class loader.
- Bytecode generated dynamically or provided by a framework/agent.

The result of loading is that the JVM has an internal structure representing the class for subsequent steps to process. The fact that a class is present in a JAR does not mean that the class has already been loaded into the JVM.

### 3.2. Class linking — linking the class

According to the Java Virtual Machine Specification, linking consists of three main tasks:

| Step | Role | Example |
|---|---|---|
| **Verification** | Checks that bytecode is valid and safe according to JVM rules | Checking operand stack types, control flow, and valid access |
| **Preparation** | Allocates storage structures for static fields and assigns default values | A static field of type `int` initially has value 0 |
| **Resolution** | Converts symbolic references into suitable direct references at runtime | Resolving the class, field, or method name referenced by bytecode |

Resolution may be performed eagerly or lazily depending on the case and how the JVM operates. Therefore, you should not assume that all symbolic references across the entire application are resolved at a single moment before execution.

Java HotSpot also has advanced linking optimizations, such as resolving some `invokedynamic` instructions before the application starts running, when the cache is created with an appropriate configuration.

### 3.3. Class initialization — initializing the class

Initialization runs static field initializers and static initializer blocks according to JVM rules when a class needs to be initialized. This is a separate step from loading/linking.

Example:

```java
class PricingRules {
    static final int DEFAULT_RATE = loadDefaultRate();

    static {
        System.out.println("PricingRules initialized");
    }

    private static int loadDefaultRate() {
        return 10;
    }
}
```

A class may be loaded or linked before its static initializer runs. Do not infer that the AOT cache causes every static initializer of the application to run before production or allows skipping initialization side effects.

**Key takeaway:** the AOT cache helps the JVM reuse prepared data under compatible conditions; it does not alter the language contract regarding when classes are initialized and does not guarantee that every class of the application is preloaded.

## 4. CDS is the foundation; AOT cache expands the optimization scope

**Class Data Sharing (CDS)** allows saving processed class data in an archive so multiple JVM launches can share/reuse that data. CDS helps reduce class loading time and memory footprint in suitable scenarios.

The AOT cache was introduced in JDK 24 via JEP 483, building on the CDS foundation and expanding toward application-specific optimization:

| Aspect | CDS | AOT cache on Java 25 |
|---|---|---|
| Goal | Share class data across JVM runs | Speed up startup and warm-up using multiple kinds of AOT data |
| Primary data | Processed class metadata stored in an archive | Class data, heap objects, and method execution profiles added in Java 25 |
| Scope | Can use the JDK default archive or an application archive | Tied to the application, JDK release, OS, and CPU architecture |
| Class linking | Reuses prepared class data according to archive capabilities | Can add AOT class loading/linking optimizations, including advanced class linking when appropriate |
| Method profiles | Not a primary goal of traditional CDS | JEP 515 puts method profiles from training into the cache |
| Java 25 | Still supported | Should be evaluated first before manually creating CDS archives |

CDS **has not been removed** and is not a legacy API. However, for Java 25 and later, Spring Boot documentation now recommends preferring the AOT cache when usable. CDS remains valuable when compatibility is required or when a workload/platform does not yet meet the requirements for using the AOT cache.

An AOT cache is not simply a CDS file with a renamed extension. It is a cache serving multiple AOT optimizations and has its own training, assembly, and production workflow.

## 5. AOT class loading and linking: what does the cache help the JVM do?

JEP 483 introduces a workflow to prepare in advance part of the data that the JVM normally has to process at application startup.

During the training run:

1. Run the application with the corresponding JDK and configuration.
2. The JVM records the classes and related data that are used.
3. The JVM collects the information needed to create the cache.
4. The assembly phase creates an AOT cache file usable in subsequent runs.

During the production run:

1. The JVM checks whether the cache is compatible with the application, JDK, and environment.
2. If compatible, the JVM loads the AOT cache data.
3. Part of the class loading/linking work is reused instead of repeating all of it.
4. The JVM continues executing bytecode, initializing classes when needed, and using the JIT.

```mermaid
flowchart LR
    A["Training JVM"] --> B["Class usage + AOT data"]
    B --> C["AOT cache assembly"]
    C --> D["app.aot"]
    D --> E["Production JVM"]
    E --> F["Reuse cached class data"]
    F --> G["Execute application"]
```

### Advanced AOT class linking

HotSpot has the `-XX:+AOTClassLinking` option to perform advanced linking optimizations when creating the cache, such as pre-resolving some `invokedynamic` instructions. This can further improve startup/warm-up, but increases compatibility requirements between training and production.

In Java 25:

- When using `-XX:AOTMode`, `AOTClassLinking` is enabled automatically; it can be explicitly disabled with `-XX:-AOTClassLinking`.
- When `-XX:AOTMode` is not specified, `AOTClassLinking` defaults to off to preserve compatibility with traditional CDS usage patterns.
- A cache created with advanced linking optimizations may not be usable if production adds certain incompatible JVM flags.

Do not enable extra advanced options just because their names sound faster. First create the cache the simple way, measure its effect, and only then experiment with additional optimizations in a controlled environment.

## 6. JEP 515: method profiles help the JIT start earlier

The JIT compiler usually needs to observe the running application to learn which methods are hot, which branches are frequently taken, which object types appear at polymorphic call sites, and related execution information. Once profiles are available, the JIT can make appropriate compilation and optimization decisions.

Having to collect profiles from scratch on every startup means the application needs time to reach an optimal state. This is part of **warm-up**.

JEP 515 in Java 25 allows method execution profiles from the training run to be stored in the AOT cache. When the production JVM starts, HotSpot can use these profiles earlier, helping the JIT begin optimizing hot methods without waiting for all the data to be collected again.

```mermaid
flowchart TD
    A["Training run with representative workload"] --> B["Record method execution profiles"]
    B --> C["AOT cache containing profiles"]
    C --> D["Production JVM startup"]
    D --> E["JIT reads available profiles"]
    E --> F["JIT can compile hot methods early"]
    F --> G["Application reaches steady state faster"]
    D --> H["Runtime continues collecting new profiles"]
    H --> I["JIT continues adapting"]
```

**The JIT is still the JIT:** method profiles are not pre-generated native code for every method. The JIT still decides what to compile and generates native code at runtime; training data only gives the JVM better initial information.

### Warm-up example

Suppose an order-processing API frequently calls:

- `OrderService.calculateTotal()`
- `PricingService.findDiscount()`
- `InventoryService.reserve()`

During the training run, a representative workload calls these methods with data and usage ratios close to production. The AOT cache can carry method profiles into production. The JIT can identify hot paths early and start optimizing sooner.

If training only hits the health endpoint and stops, profiles may mainly reflect startup and health checks. The order-processing methods are not executed enough to produce useful profiles. The cache may still help class loading/linking, but the benefit of method profiling may be low.

## 7. AOT cache is not native compilation

The term “ahead-of-time” easily causes the misconception that Java compiles the entire application into machine code before deployment. With HotSpot's AOT cache in Java 25, that is not the right mental model.

| Mechanism | What is prepared in advance? | What does the runtime still do? |
|---|---|---|
| **AOT cache / JEP 483** | Class loading/linking data and some heap objects | The JVM still loads uncached classes, initializes classes, and executes |
| **AOT method profiling / JEP 515** | Method profiles from the training run | The JIT uses profiles and continues optimizing at runtime |
| **JIT compilation** | Not a pre-production build step; compiles dynamically while the JVM runs | Generates native code for selected methods and adjusts when needed |
| **CDS** | Class data in an archive | The JVM still runs bytecode/JIT at runtime |
| **GraalVM Native Image** | Native executable built at build time via the native-image toolchain | Runs a native executable, not the standard HotSpot JIT model |

Java 25's AOT cache keeps the application inside the JVM model. It does not eliminate the JIT, does not turn all bytecode into native code, and is not equivalent to GraalVM Native Image.

Options `-XX:AOTCache`, `-XX:AOTCacheOutput`, and `-XX:AOTMode` are HotSpot VM options, not Java SE APIs guaranteed across every JVM implementation. When using a distribution other than Oracle HotSpot, confirm that the vendor supports the corresponding AOT options and check the release notes for that specific binary.

## 8. The three-phase workflow: training, assembly, and production

The JDK describes the AOT cache deployment lifecycle in three phases:

| Phase | Goal | Artifact |
|---|---|---|
| **Training** | Run the application with a representative workload to record AOT data | AOT configuration or internal training data |
| **Assembly** | Use training data to build a reusable cache | `.aot` file |
| **Production** | Launch the application with a compatible cache | JVM process using the AOT cache |

```mermaid
flowchart TD
    A["Build application artifact"] --> B["Training: run representative workload"]
    B --> C["Collect AOT data / method profiles"]
    C --> D["Assembly: build cache"]
    D --> E["Publish app + app.aot"]
    E --> F["Production: java -XX:AOTCache=app.aot"]
    F --> G["Verify cache usage + measure startup/warm-up"]
    G --> H["Deploy or rebuild cache when artifact changes"]
```

The key point is that training and production must be sufficiently similar for the cache to be useful and compatible. Training is not an arbitrary one-off run whose cache file can be reused for every application version.

## 9. Creating and using an AOT cache with Java 25

JEP 514 simplifies the cache creation command for the common case.

Suppose the application is packaged as `app.jar`, with startup class `com.example.Main`.

### 9.1. Single-command training and cache creation

```bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.Main
```

With the default `AOTMode=auto`, specifying `-XX:AOTCacheOutput` causes the JVM to perform training and then run assembly to create the cache. The application actually executes during the training phase, so you need to drive a representative workload during this run and terminate the process according to your application's lifecycle.

### 9.2. Production launch with the cache

```bash
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
```

If running from an executable JAR:

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
java -XX:AOTCache=app.aot -jar app.jar
```

These two commands illustrate creating and using the cache. In production, place the cache alongside the artifact in a managed deployment layout and pass the correct path.

### 9.3. Modes you need to know

| Mode | Meaning | When to use |
|---|---|---|
| `auto` | Default mode; automatically chooses record/create or uses the cache if possible | Usually suitable for production and simple cache creation |
| `record` | Runs the training application and writes the AOT configuration | When you want to separate training from assembly |
| `create` | Reads the configuration and builds the AOT cache; does not run the application | When the pipeline separates the assembly step |
| `on` | Requires the JVM to use the cache; fails with an error and exits if it cannot load | Debugging/fail-fast to confirm cache compatibility |
| `off` | Does not use the AOT cache | Baseline benchmarking or temporary disablement |

In production, `auto` is usually safer when the cache might be incompatible: the JVM continues running without the cache. `on` is useful for catching issues in testing because it fails fast; do not enable it blindly in production if failing to load the cache would prevent the application from starting.

### 9.4. Verifying cache usage

You can add logging:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -Xlog:aot \
     -cp app.jar com.example.Main
```

`-Xlog:aot` shows information about loading and using the AOT cache. If you need to diagnose class loading, you can add `-Xlog:class+load` to inspect where classes are loaded from. Do not rely solely on the existence of `app.aot`; verify that the JVM actually loads the cache and measure the results.

## 10. AOT cache with Spring Boot executable JARs

Spring Boot supports the AOT cache on Java 25 and later. For executable JARs containing nested dependencies, Spring Boot documentation instructs you to **extract the application** before training and run the cache on the extracted layout.

Example:

```bash
java -Djarmode=tools -jar my-app.jar \
     extract --destination application

cd application

java -XX:AOTCacheOutput=app.aot -jar my-app.jar
```

During this training run, execute a workload representative of production—such as calling APIs to read orders, create orders, calculate pricing, and query inventory. Then stop the application in a controlled way to finish writing the cache.

Production:

```bash
cd application

java -XX:AOTCache=app.aot -jar my-app.jar
```

**Why must you use the extracted form?** The AOT cache depends on how the classpath is presented to the JVM. Running with the original nested JAR may not satisfy the cache's class-loading requirements. Spring Boot provides the extract tool to create a compatible layout.

### Startup-only training or business-workload training?

Some Spring Boot examples use `-Dspring.context.exit=onRefresh` to exit immediately after the ApplicationContext refreshes. This can be useful when the goal is solely to optimize startup/context initialization.

However, **with Java 25 and JEP 515**, if you want useful method profiles, you need to run representative business processing paths during training. If you only refresh the context and exit, profiles may not cover the hot methods of real workloads.

Therefore, choose training based on your goal:

- If you only need to optimize class loading/linking and Spring context initialization: startup training may suffice for that goal.
- If you want to benefit from AOT method profiling: you need to replay a representative workload after the application starts.
- If you want to evaluate production readiness: use synthetic or sanitized data, check side effects, and prevent training from triggering unintended real transactions.

## 11. Compatibility requirements and when to regenerate the cache

An AOT cache is tied to a specific combination of application and environment. According to JDK documentation, the main factors include:

- **Application:** the classpath, JARs, or module path used to run it.
- **JDK release:** the cache is built for a specific JDK release.
- **OS and CPU architecture:** for example, Linux x86-64 differs from Linux AArch64 or Windows x64.

If any factor changes, regenerate the cache.

| Change | Rebuild cache? | Explanation |
|---|---|---|
| Bytecode or resource changes in application JAR | **Yes** | Cache is tied to the application artifact |
| Dependency or classpath order changes | **Yes** | The class-loading environment has changed |
| JDK release/update upgrade | **Yes** | Cache targets a specific JDK release; do not assume an old cache can be reused |
| OS or CPU architecture change | **Yes** | Cache depends on the underlying platform |
| JVM options affecting class loading/linking change | **Check and usually rebuild** | Some configurations can make the cache incompatible |
| Workload pattern changes while binary stays the same | **Consider retraining** | Cache may remain valid, but profiles may no longer be representative |
| Configuration change not affecting classpath or behavior | **Not necessarily** | Evaluate impact instead of rebuilding mechanically |

With Spring Boot, pay extra attention to:

- Use the same JDK/distribution and matching version in training and production.
- Preserve JAR timestamps when the cache workflow requires it.
- Do not rebuild or repackage the JAR after training and reuse the old cache; if the artifact changes, build a new cache.
- Use a classpath consisting of an ordered list of JARs; avoid directories, wildcards, or nested JARs in incompatible packaging layouts.
- The production classpath must match the training classpath; Spring Framework documentation allows the production classpath to be the same classpath or extended at the end under documented conditions.
- Create a new cache when the application artifact changes; do not reuse a previous build's cache just because the filename is the same.

Do not place a single `.aot` file into an image used across all CPU architectures. Build separate cache artifacts per JDK release, OS, architecture, and application build.

## 12. Relationship between training profiles and production behavior

JEP 515 gives the JIT early profiles, but **profile quality depends on the training workload**.

For example, suppose a payment application has three request groups:

| Request group | Assumed production share | Key method |
|---|---:|---|
| Transaction lookup | 60% | `TransactionService.find()` |
| Payment creation | 30% | `PaymentService.authorize()` |
| Refund | 10% | `RefundService.process()` |

If training only replays transaction lookups, profiles will skew toward lookup methods. When production handles many payments or refunds, the profiles may not adequately reflect actual behavior.

Recommendations:

1. Collect sanitized workload ratios from production or staging.
2. Choose representative flows, not just the easiest ones to execute.
3. Cover happy paths, validation, recoverable errors, and important business branches.
4. Avoid training data containing real tokens, credentials, or customer data.
5. Build the cache from the artifact and workload matching the upcoming release.
6. Re-evaluate when traffic patterns change significantly.

You do not need to recreate every production scenario. The goal is training that is representative enough for the cache to be beneficial, while keeping the process safe, repeatable, and free of unintended side effects.

## 13. Measuring effectiveness: startup, warm-up, and resources

The AOT cache targets startup and warm-up. You should not declare success just because startup time dropped in a single run.

### 13.1. Measurements to take

| Metric | Meaning | How to measure |
|---|---|---|
| **Process startup time** | Time from JVM launch to application-ready milestone | Measure via orchestrator/readiness or application timestamps |
| **Warm-up time** | Time for throughput/latency to reach a steady zone | Run repeated workload and track latency/throughput |
| **Time to first request** | Time until the first valid request completes | Load generator or test harness |
| **CPU startup cost** | CPU consumed during startup | OS/container metrics or JFR |
| **RSS/heap** | Memory footprint during startup and steady state | JVM/container metrics |
| **Error rate** | Impact of the cache on application behavior | Integration tests and production canary |

### 13.2. Designing a controlled benchmark

Run at least three variants:

- **A — baseline:** run the same application without an AOT cache.
- **B — AOT class data:** run with a cache created from an appropriate workload.
- **C — AOT cache with method profiles:** training exercises representative business paths so method profiles are included in the cache.

Keep JDK, OS, CPU, container limits, classpath, application artifact, GC configuration, and workload identical. Run warm-up and multiple iterations; measure cold start separately from steady state.

Comparison formulas:

\[
\text{Startup improvement (\%)} =
\frac{T_{\text{baseline}}-T_{\text{AOT}}}
{T_{\text{baseline}}}\times 100
\]

\[
\text{Warm-up improvement (\%)} =
\frac{W_{\text{baseline}}-W_{\text{AOT}}}
{W_{\text{baseline}}}\times 100
\]

Illustrative example:

| Metric | Baseline | With AOT cache | Change |
|---|---:|---:|---:|
| Startup to ready | 4.0 s | 3.2 s | 20% reduction |
| Warm-up to 90% target throughput | 30 s | 20 s | 33.3% reduction |
| RSS after 60 s | 420 MiB | 405 MiB | ~3.6% reduction |

These are **illustrative numbers showing how to calculate**, not performance guarantees for Java 25. Actual impact depends on the application, workload, classpath, environment, and JVM configuration. Some applications may see small gains or benefits too minor to justify the cache creation pipeline.

### 13.3. Do not ignore the JIT after startup

AOT method profiling can speed up warm-up, but the runtime JIT still has to adapt to real data. Measure:

- Latency across time windows after startup.
- Throughput at normal and peak traffic levels.
- CPU ratio during startup and steady state.
- JFR compilation events if you need to analyze when the JIT compiles methods.
- Behavior when the production workload differs from training.

If startup is fast but steady-state throughput drops or p99 increases, the cache is not necessarily optimal for the system.

## 14. Diagnosing when the AOT cache is not used

When the JVM starts without using the cache, check in order:

| Symptom | Common cause | Resolution |
|---|---|---|
| Cache missing or unreadable | Wrong path, file permissions, artifact not copied | Check path, permissions, and artifact publishing step |
| Cache incompatible with application | JAR, classpath, or module path differs from training | Build cache from the exact artifact and classpath |
| Different JDK release | Training and production use different JDKs | Rebuild cache with the production JDK |
| Different OS/CPU | Cache built on another architecture | Build separate caches per platform |
| Incompatible JVM options | Agent or flag alters class loading | Inspect `-Xlog:aot` and compare options |
| Spring Boot uses nested JAR | Application not extracted as instructed | Use extracted form before training |
| Cache used but little improvement | Training lacks representative workload or app is not startup/warm-up bound | Re-measure bottlenecks and design appropriate training |

To diagnose:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -Xlog:aot \
     -Xlog:class+load \
     -cp app.jar com.example.Main
```

If you need fail-fast verification, run in a test environment with `-XX:AOTMode=on`. When the cache cannot be loaded, this mode errors and exits; `auto` mode continues without using the cache in incompatible cases.

Do not enable `-XX:AOTMode=on` in production just to “make sure the cache is used” if an incompatible cache could prevent all instances from starting. Production usually prioritizes availability; use logs, health checks, and canaries to verify cache usage.

## 15. Ensuring safety in the cache creation pipeline

An AOT cache is a build/deployment artifact. Manage it as part of the release:

- Tie the cache to application version, commit, JDK vendor/build, OS, architecture, and JAR digest.
- Do not reuse a cache from an unknown branch or artifact.
- Build the cache in an environment with synthetic or sanitized data.
- Restrict read/write permissions on cache artifacts; do not make the cache public if organizational policy treats runtime data in the cache as sensitive.
- Do not include secrets, tokens, or credentials in the training workload.
- Keep the cache creation process repeatable and record the JVM command/options.
- Rebuild the cache when upgrading the JDK, changing the base image, or updating the application artifact.
- Maintain a cache-free fallback startup path and test the fallback path.
- Measure startup/warm-up after each cache build; do not assume a new cache is always better than the previous one.

For containers, build separate caches per platform and store them with the image digest or release manifest. Avoid building a cache on a developer workstation and copying it to production Linux or a different CPU architecture.

## 16. Hands-on lab: observing class loading, JIT, and AOT cache

### Step 1 — Prepare a sample application

Create an application with methods called repeatedly, for example:

```java
package com.example;

public class Main {

    static long calculate(int limit) {
        long total = 0;
        for (int i = 1; i <= limit; i++) {
            total += (long) i * i;
        }
        return total;
    }

    public static void main(String[] args) {
        int iterations = args.length == 0
                ? 100_000
                : Integer.parseInt(args[0]);

        long result = 0;
        for (int i = 0; i < iterations; i++) {
            result += calculate(100);
        }

        System.out.println(result);
    }
}
```

Compile and package into a JAR with an appropriate manifest/classpath. Use the same JDK 25 and the exact same binary for all benchmark variants.

### Step 2 — Run the baseline

```bash
java -cp app.jar com.example.Main
```

Record startup time, completion time, CPU, and program output.

### Step 3 — Create the cache

```bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.Main
```

This run performs training and simultaneously creates the cache. In this sample app, the loop calling `calculate` is the workload used to record profiles.

### Step 4 — Run with the cache

```bash
java -XX:AOTCache=app.aot \
     -Xlog:aot \
     -cp app.jar com.example.Main
```

Check the logs to see whether the cache is used and compare the business output with the baseline.

### Step 5 — Modify the artifact to test specificity

Modify bytecode in the JAR, rebuild the JAR, and try the old cache. Observe that the cache may become incompatible. Then create a new cache from the new artifact and verify again.

Do not use an incompatible cache result as a performance benchmark; first ensure the JVM is actually using the cache.

### Step 6 — Try training without workload

Create a server application or an application with multiple business paths. Train using only startup/health checks, then retrain with a representative workload. Compare warm-up to understand why method profiles need to reflect real execution paths.

### Results table to record

| Run | Cache | Training workload | Startup | Warm-up | Cache loaded? |
|---|---|---|---:|---:|---|
| A | No | None | ... | ... | N/A |
| B | Yes | Startup | ... | ... | ... |
| C | Yes | Representative business workload | ... | ... | ... |
| D | Old cache after JAR change | Incompatible | ... | ... | ... |

**Completion criteria:** distinguish class loading/linking data from method profiles; explain that the JIT still runs in production; create a Java 25 cache and verify cache loading; know when the cache must be rebuilt and how to measure real benefits.

## 17. Checklist for bringing AOT cache to production

- [ ] Use JDK 25 and confirm the actual environment distribution/build.
- [ ] Understand that AOT cache was introduced in JDK 24 via JEP 483; Java 25 adds JEP 514 and JEP 515.
- [ ] Distinguish class loading, linking, initialization, and JIT compilation.
- [ ] Understand that CDS is still supported; AOT cache is an extension mechanism, not a reason to assume CDS was removed.
- [ ] Do not confuse AOT cache with GraalVM Native Image or Spring AOT processing.
- [ ] Training workload is representative of production; if useful method profiles are desired, real business methods must execute.
- [ ] Cache is created from the exact application artifact, JDK release, OS, and CPU architecture.
- [ ] For Spring Boot, use an extracted executable JAR as documented and do not rely on an incompatible nested JAR.
- [ ] Verify classpath, module path, JAR timestamps, and JVM options.
- [ ] Enable `-Xlog:aot` logs to verify that the cache is actually loaded.
- [ ] Production uses an appropriate fallback mode; `AOTMode=on` is used only intentionally for fail-fast checks.
- [ ] Benchmark baseline, class-data cache, and cache with method profiles under identical conditions.
- [ ] Measure startup, warm-up, throughput, p95/p99, CPU, RSS, and JIT behavior.
- [ ] Have a process to rebuild the cache when artifact, JDK, OS, or CPU changes.
- [ ] Manage the cache as a release artifact with digest, provenance, access permissions, and fallback.
- [ ] Training does not cause unintended side effects or use sensitive data outside authorized boundaries.

### Official references

1. [JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483)
2. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514)
3. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
4. [Oracle Java 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
5. [Oracle — Significant Changes in JDK 25 Release](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
6. [Oracle — Consolidated JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html)
7. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html)
8. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html)
9. [Java Virtual Machine Specification — Loading, Linking, and Initialization](https://docs.oracle.com/javase/specs/jvms/se25/html/jvms-5.html)
10. [Inside.java — Performance Improvements in JDK 25](https://inside.java/2025/10/20/jdk-25-performance-improvements/)
