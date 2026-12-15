# Role of ahead-of-time method profiling in warming up code

## 1. The problem: why do Java applications need warm-up?

When a Java application first starts, HotSpot does not yet know precisely which methods will be called frequently, which conditional branches dominate, which object types appear at polymorphic call sites, or which methods deserve aggressive optimization. The JVM begins executing bytecode, collects data at runtime, and uses the **Just-in-Time compiler (JIT)** to compile hot methods into optimized machine code.

That process creates **warm-up**. For long-running applications, this cost may be amortized once the system stabilizes. For CLI tools running a few seconds, functions-as-a-service, containers frequently scaling from zero, or processes restarting continually, warm-up can consume a large share of the time spent serving initial requests.

**Ahead-of-Time Method Profiling (JEP 515)** was finalized in **Java 25** to improve this process. During a **training run**, the JVM collects **method execution profiles** and saves them in the **AOT cache**. On subsequent runs, the JIT can read the collected profiles right from the start, identify hot methods earlier, and begin optimizing without waiting for a large volume of new profiling data.

This lesson **Role of ahead-of-time method profiling in warming up code**, part of the **AOT cache** chapter in the **JAVA_VERSION_JAVA25** track, guides you to:

1. Distinguish profiling, AOT cache, AOT method profiling, and JIT compilation.
2. Understand what JEP 515 adds to the AOT cache already present since Java 24.
3. Build a cache using Java 25's simplified workflow and reuse it in production runs.
4. Design a training workload representative enough for profiles to be useful.
5. Evaluate startup, warm-up, and steady-state performance with repeatable measurements.
6. Verify cache compatibility with artifacts, JDK, operating system, and CPU.

**Version scope:** examples use **JDK 25** HotSpot. JEP 515 is a finalized feature, requiring no preview flags or application source changes. JEP 483 introduced the AOT cache in JDK 24; JEP 514 simplifies cache creation in JDK 25; JEP 515 adds method profiles to the cache to improve warm-up.

## 2. Distinguishing profiling, AOT, and JIT

These terms are related but not synonymous:

| Concept | Timing | Role |
| --- | --- | --- |
| **Runtime profiling** | While the application runs | The JVM observes call frequency, receiver types, branches, and execution behavior to guide optimization decisions. |
| **JIT compilation** | At runtime | Compiles bytecode to machine code once the JVM has enough data and decides which methods need optimization. |
| **AOT cache** | Created before a production run | Stores reusable AOT artifacts, such as loaded/linked class data, cached objects, and method profiles in Java 25. |
| **AOT method profiling (JEP 515)** | Trained before production and reloaded at startup | Carries profiling data from the training run to the next run so the JIT has early information. |
| **AOT compilation** | Depends on technology/runtime | Compiles code before the application runs. This is not what JEP 515 automatically does for all Java methods. |

~~~mermaid
flowchart TD
    A["Training run on representative workload"] --> B["HotSpot executes and collects method profiles"]
    A --> C["Loads classes and creates other AOT artifacts"]
    B --> D["AOT cache"]
    C --> D
    D --> E["Production run loads cache"]
    E --> F["JIT has early profiles"]
    F --> G["Compiles and optimizes hot methods sooner"]
    G --> H["Runtime profiling continues"]
    H --> I["JIT adapts to actual workload"]
~~~

**Core point:** JEP 515 stores **data describing execution behavior**; it does not turn the entire application into a native executable. The JIT still runs at runtime, still observes new behavior, and can still change decisions when real workloads differ from training.

## 3. What information does a method profile contain?

As a method executes, HotSpot can collect statistics for the compiler. Depending on the execution point, this information helps the JVM understand:

- How frequently a method is called.
- Which object types a polymorphic call site typically receives.
- Which conditional branches are most often taken.
- Loop behavior and which call sites present optimization opportunities.
- Which methods become hot and deserve compiler priority.

Do not view a method profile as a detailed log of every invocation. It is internal statistical data serving HotSpot's optimization decisions; applications do not create profile objects manually or call a dedicated API to record these metrics.

For example, suppose a service has a main processing path:

~~~text
HTTP request
  -> OrderService.place()
      -> PricingService.calculate()
          -> DiscountPolicy.apply()
      -> InventoryService.reserve()
~~~

If the training workload primarily exercises standard order placement, the JVM can record the key methods and call sites along that flow. When production starts with the cache, the JIT receives this data earlier to prioritize optimizing common execution paths.

If training only runs health checks without calling `OrderService.place()`, profiles may not reflect key business paths. The cache may still contain class info and other artifacts, yet method profiling benefits for the order flow will be limited.

### Profiles are informed hints, not rigid contracts

Training only observes a sample workload at a point in time. If production has different request shares, data types, or branches, old profiles may no longer predict well. The JVM continues profiling at runtime and can adjust optimizations based on new behavior; AOT profiles do not lock the application into one execution path.

## 4. What does JEP 515 add to the AOT cache?

**JDK 24 – JEP 483: Ahead-of-Time Class Loading & Linking** introduced the AOT cache into HotSpot. The cache allows reusing prior work, particularly reading, parsing, loading, and linking classes; it can also store pre-prepared objects.

**JDK 25 – JEP 515: Ahead-of-Time Method Profiling** extends this workflow by storing method execution profiles from the training run in the AOT cache. When a production run loads the cache, the JIT can access profiles from the prior run right from the beginning instead of waiting long enough to collect them again.

| Version | Related component | Significance for startup/warm-up |
| --- | --- | --- |
| **JDK 24 – JEP 483** | AOT class loading and linking, AOT cache | Reduces part of startup work by reusing cached class artifacts and objects. |
| **JDK 25 – JEP 514** | AOT command-line ergonomics | Simplifies cache creation, enabling training and assembly in a single command. |
| **JDK 25 – JEP 515** | AOT method profiling | Places training profiles into the cache so the JIT starts optimizing earlier. |
| **JDK 26 – JEP 516** | AOT object caching with any GC | Extends AOT object caching to every garbage collector, including ZGC. This is a post-Java 25 improvement. |

**Do not misattribute results:** if comparing an uncached app against an app using a Java 25 cache, differences may come from both class/object data and method profiles. Do not conclude all measured improvement comes solely from JEP 515 unless experiments isolate those factors.

## 5. How does the AOT cache improve startup and warm-up?

Two durations must be distinguished:

- **Startup time:** from process launch until the application is ready to accept work or completes its first unit of work.
- **Warm-up time:** the period the application needs to reach near-steady performance after startup.

Without a cache, the JVM must load/link classes and collect profiles during the current run. With a cache, some class-loading work is prepared beforehand, while method profiles tell the JIT early which methods are likely hot.

~~~mermaid
flowchart LR
    A["JVM startup"] --> B["Load application"]
    B --> C["Initial execution"]
    C --> D["Collect runtime profiles"]
    D --> E["Identify hot methods"]
    E --> F["JIT compiles / optimizes"]
    F --> G["Steady performance"]
~~~

~~~mermaid
flowchart LR
    A["JVM startup + load AOT cache"] --> B["Class artifacts and method profiles available"]
    B --> C["JIT can prioritize hot methods early"]
    C --> D["Runtime continues observing and adjusting"]
    D --> E["Steady performance reached sooner if profiles match"]
~~~

**AOT method profiling does not eliminate all warm-up.** The app may still need to initialize connections, load data, spawn threads, allocate objects, compile unprofiled code, or handle workloads unseen during training. The main benefit is reducing the time the JIT spends rediscovering the behavior of trained execution paths.

An application may improve time-to-first-request and reach steady throughput sooner, though the degree of improvement depends on workload, JDK build, hardware, GC, heap settings, and training representativeness.

## 6. Creating an AOT cache in Java 25 with one command

JEP 514 simplifies the common workflow. For an application packaged as a JAR:

~~~bash
# Training run and assembly in one workflow
java -XX:AOTCacheOutput=app.aot -jar app.jar
~~~

While the application runs, execute a representative workload. When the process terminates, the JVM finishes writing the cache and performs the necessary assembly step. Then use the cache on subsequent runs:

~~~bash
# Production run using the created cache
java -XX:AOTCache=app.aot -jar app.jar
~~~

For an application launched via classpath:

~~~bash
# Training
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.App

# Production
java -XX:AOTCache=app.aot -cp app.jar com.example.App
~~~

Parameters **-XX:AOTCacheOutput** and **-XX:AOTCache** are two options for two different stages; **do not pass both simultaneously** in the same command. The standard extension for the cache is **.aot**.

### 6.1. Training an HTTP service

For a server application, the training run can stay active while you send requests from another testing tool:

1. Start the application with **-XX:AOTCacheOutput=build/aot/app.aot**.
2. Wait for the server to finish startup.
3. Send a representative workload from a test runner or script.
4. Cover main processing paths, common branches, and meaningful request types.
5. Stop the application in a controlled manner so the JVM finishes building the cache.
6. Relaunch the same artifact with **-XX:AOTCache=build/aot/app.aot**.

Example launch command:

~~~bash
java -XX:AOTCacheOutput=build/aot/app.aot -jar build/libs/app.jar
~~~

Once the server is ready, send requests with your project's tools. For example:

~~~bash
curl -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{"sku":"SKU-1","quantity":2}'
~~~

The request is illustrative; substitute valid endpoints and payloads for your application. Do not use sensitive production data or train directly on customer-facing systems if those operations could place orders, send emails, charge payments, or cause unintended side effects.

### 6.2. Resource considerations of single-command mode

With **-XX:AOTCacheOutput**, the JVM performs training and then launches a second JVM for the assembly step. The second JVM can use its own heap comparable to the training run's heap. Therefore, memory-constrained environments must budget extra resources; a single cache-creation command may need nearly double the configured heap during assembly.

If the training environment is small or containers have tight memory limits, consider splitting training and assembly into two steps. You can train in a near-production environment and assemble on a build machine with more CPU/RAM, provided AOT cache compatibility requirements are respected.

## 7. Split workflow: training, assembly, and production

Java 25 still supports an explicit workflow when stage-by-stage control is needed:

~~~bash
# 1. Training: execute the application and record statistics
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -jar app.jar
~~~

Run the representative workload in the training process and shut down the application cleanly. Then build the cache:

~~~bash
# 2. Assembly: read training config and write cache
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -cp app.jar
~~~

The assembly phase does not execute the application. It uses data collected from training to create the AOT cache.

~~~bash
# 3. Production: run the application with the cache
java -XX:AOTCache=app.aot -jar app.jar
~~~

| Phase | Key flags | Outcome |
| --- | --- | --- |
| Training | **-XX:AOTMode=record**, **-XX:AOTConfiguration=...** | Configuration file .aotconf containing training data. |
| Assembly | **-XX:AOTMode=create**, **-XX:AOTConfiguration=...**, **-XX:AOTCache=...** | AOT cache file .aot. |
| Production | **-XX:AOTCache=...** | Application loads cache and leverages compatible artifacts. |

For common workflows, **JEP 514 lets you use -XX:AOTCacheOutput to combine training and assembly**. The split workflow remains helpful when different resource allocations are needed, when retaining the configuration artifact, or when diagnosing cache creation failures.

### AOTMode and behavior when the cache is unusable

| Mode | Behavior |
| --- | --- |
| **auto** | Default. If AOTCacheOutput is set, runs training/assembly; if a readable cache exists, uses it; if no suitable cache exists, runs normally. |
| **record** | Performs training and writes AOT configuration. |
| **create** | Assembles cache from AOT configuration; does not run the application. |
| **on** | Requires the cache to load; if incompatible, the JVM reports an error and exits. |
| **off** | Disables using the AOT cache. |

In production, the default **auto** mode is usually safer because if the cache cannot be read, the application can still run without cache benefits. **on** mode is useful for fail-fast checks in CI or compatibility diagnostics; do not enable it casually if operational policy requires the app to keep running when the cache is unusable.

To see why a cache is used or skipped:

~~~bash
java -XX:AOTCache=app.aot -XX:AOTMode=auto -Xlog:aot -jar app.jar
~~~

For fail-fast verification:

~~~bash
java -XX:AOTCache=app.aot -XX:AOTMode=on -Xlog:aot -jar app.jar
~~~

## 8. Designing training workloads so method profiles are useful

Method profile quality depends directly on what the training run actually executes. A training run that merely boots the app and exits may record the startup path, yet fail to reflect hot business paths.

### Paths to cover

- **Startup path:** loading config, instantiating beans, registering handlers, opening required connections.
- **Happy path:** the most common requests or tasks.
- **Hot service path:** methods frequently called during business processing.
- **Polymorphic call sites:** call sites that can receive multiple implementations or object types.
- **Common branches:** conditional branches carrying most real traffic.
- **Serialization/parsing:** JSON, XML, protocol, or mapping if they sit on hot paths.
- **Realistic-frequency error paths:** cover only when those errors are a regular part of operational workload and safe to simulate.

You do not need to force every rare branch or the entire test suite to execute in training. Loading too many unnecessary classes and libraries can bloat the cache without improving key execution paths.

### Example workload breakdown

| Scenario | Assumed share | Purpose |
| --- | ---: | --- |
| Order lookup | 55% | Covers common read path. |
| Order creation | 25% | Covers validation, pricing, and persistence. |
| Order cancellation | 10% | Covers state updates. |
| Promotional order | 8% | Covers additional pricing branches. |
| Invalid input | 2% | Covers common error handling. |

These percentages are planning examples, not a standard distribution for every system. Derive ratios from aggregated operational data stripped of user-identifying details.

### Training for server and batch applications

**Server:** keep the process running during training, send requests per representative scenarios, then shut down cleanly to build the cache.

**Batch:** run one or more batches with sizes and data distributions near production. Avoid overly tiny datasets if they prevent core processing branches from running.

**Short-lived CLI:** execute critical processing paths repeatedly in training if that reflects real application behavior. For a process that inherently performs one very brief task, measure whether cache creation and loading overhead are worth the warm-up saved.

## 9. Small example: building a cache for a program with a hot method

The following example has one method called repeatedly and one called only with an extra flag:

~~~java
public final class HotPathDemo {

    private static long hotMethod(long value) {
        return (value * 31 + 17) ^ (value >>> 3);
    }

    private static long occasionalMethod(long value) {
        return value * value + 101;
    }

    public static void main(String[] args) {
        int iterations = args.length == 0
                ? 2_000_000
                : Integer.parseInt(args[0]);

        long checksum = 0;
        for (int i = 0; i < iterations; i++) {
            checksum += hotMethod(i);
        }

        if (args.length > 1 && "--occasional".equals(args[1])) {
            checksum += occasionalMethod(iterations);
        }

        System.out.println("checksum=" + checksum);
    }
}
~~~

Compile and package:

~~~bash
mkdir -p out
javac --release 25 -d out HotPathDemo.java
jar --create --file hotdemo.jar --main-class HotPathDemo -C out .
~~~

Build a cache with a workload frequently calling `hotMethod`:

~~~bash
java -XX:AOTCacheOutput=hotdemo.aot -jar hotdemo.jar 2000000
~~~

Re-run with the cache and the same workload:

~~~bash
java -XX:AOTCache=hotdemo.aot -jar hotdemo.jar 2000000
~~~

If production frequently uses the **--occasional** branch, training must exercise that branch too:

~~~bash
java -XX:AOTCacheOutput=hotdemo-full.aot \
     -jar hotdemo.jar 2000000 --occasional
~~~

Then run the generated cache with the matching flag:

~~~bash
java -XX:AOTCache=hotdemo-full.aot \
     -jar hotdemo.jar 2000000 --occasional
~~~

This example illustrates supplying different workloads. A method profile is recorded when the method is actually executed; if training never calls `occasionalMethod`, do not expect its profile to reflect production behavior.

**Do not draw performance conclusions from a single run.** This program primarily illustrates the workflow. For meaningful measurement, run multiple independent iterations, control CPU/GC/heap, avoid competing processes, and compare both startup and post-startup loops.

## 10. Which applications and environments is a cache compatible with?

An AOT cache is not a universal artifact for every JAR and host. A cache is tied to:

1. **Application:** how the application is represented via classpath, JARs, or module path.
2. **JDK release:** the cache is built for a specific JDK release.
3. **Operating system and CPU architecture:** the cache is platform-dependent.

When rebuilding the application, changing dependencies, changing JDK release, or switching OS/CPU architecture, build a new cache. In release pipelines, treat the `.aot` file as an artifact built for the exact application build and runtime target, not a long-lived shared cache.

### Things to keep consistent

| Component | Practical requirement |
| --- | --- |
| Application JAR | Training and production use the exact same built artifact. |
| Dependency JARs | Keep the same dependency set and classpath order; rebuild cache if changed. |
| JAR timestamps | Keep timestamps stable between training and production as required by the cache. |
| Classpath | Use an explicit JAR list; avoid directories, wildcards, and nested JARs in AOT workflows. |
| JDK | Use the same JDK release for training, assembly, and production; lock the verified distribution/build. |
| OS/CPU | Build separate caches per target platform. |
| JVM options | Keep flags affecting class loading, module path, and runtime layout compatible. |
| Application behavior | Training should simulate production execution paths. |

The production classpath must be compatible with the training classpath; the safest practice is preserving the exact JAR list and order. If dependencies are added or packaging changes, rebuild the cache for the new artifact instead of relying on unexpected compatibility.

### Do not reuse old caches after a new release

For example, release `app-1.4.0.jar` has cache `app-1.4.0.aot`. When moving to `app-1.4.1.jar`, train and build a new `app-1.4.1.aot`. Changing JAR contents, adding libraries, or altering the classpath still constitutes changing the application; renaming files does not restore cache compatibility.

## 11. Garbage collector limitations in Java 25

An important detail when adopting AOT cache on Java 25: **AOT object caching in JDK 24/25 does not yet support ZGC**. The issue lies in how cached heap object state is represented and loaded, which is tied to the memory formats of certain garbage collectors.

**JDK 26 – JEP 516: Ahead-of-Time Object Caching with Any GC** expanded object caching to work with every garbage collector, including ZGC. Therefore:

- If the application runs on **JDK 25** and wants full AOT cache benefits, choose a garbage collector supported for JDK 25 AOT cache and verify on the exact vendor build.
- If production requires **ZGC**, do not back-project JDK 26 compatibility onto JDK 25.
- When upgrading to **JDK 26+**, rebuild the AOT cache with the new JDK release and re-test on the target collector.

This limitation belongs to the runtime version, not a permanent limitation of AOT method profiling. JEP 515 remains current Java 25 knowledge; JEP 516 is the follow-on improvement in JDK 26.

## 12. Observing training and verifying cache usage

### 12.1. Using JFR to understand the training workload

**JDK Flight Recorder (JFR)** can help reveal which classes are loaded and which methods appear frequently in a recording. JFR is an observability tool; it is **not** a mandatory mechanism for building method profiles in the AOT cache. HotSpot records profiles automatically during training.

Example enabling a recording:

~~~bash
java -XX:StartFlightRecording=filename=training.jfr,settings=profile \
     -XX:AOTCacheOutput=app.aot \
     -jar app.jar
~~~

Once the process exits and the recording is written, inspect hot methods:

~~~bash
jfr view hot-methods training.jfr
~~~

To check loaded classes, use `jdk.ClassLoad` events or `jfr print` commands appropriate to the recording. The output helps identify which components the training run touched. You do not need JFR enabled on every production run if recording overhead is unsuitable.

### 12.2. Checking that the AOT cache loaded

When running production:

~~~bash
java -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
~~~

In test environments, you can use:

~~~bash
java -XX:AOTCache=app.aot -XX:AOTMode=on -Xlog:aot -jar app.jar
~~~

**AOTMode=on** causes the JVM to fail if the cache cannot be used, fitting compatibility verification steps. After confirmation, production should typically use default `auto` mode so the application still runs if the cache is unusable.

### 12.3. Distinguishing cache logs from performance proof

A message showing the JVM loaded the AOT cache proves the cache was accepted; it does **not** prove the application is faster. Measure startup, warm-up, latency, and throughput in the same environment. Conversely, seeing no gain in one run does not prove the cache failed; the workload may simply not benefit from the cached artifacts.

## 13. Evaluating effectiveness with controlled benchmarks

To evaluate AOT method profiling, measure multiple dimensions:

| Metric | Question |
| --- | --- |
| **Time to first useful request** | How soon after process start does the first request finish? |
| **Time to readiness** | How long until the application is ready for traffic? |
| **Warm-up curve** | How do latency/throughput improve across intervals after startup? |
| **Steady-state throughput** | After warm-up, does handled work volume change? |
| **Latency percentiles** | How do p50, p95, and p99 differ during early and steady phases? |
| **CPU and memory** | Do cache creation, loading, or runtime costs increase? |
| **Cache size** | How much larger do method profiles and other artifacts make the cache file? |

### Minimum comparison matrix

| Variant | Purpose |
| --- | --- |
| **No AOT cache** | Baseline of normal JVM execution. |
| **AOT cache from representative training** | Evaluates combined benefit of Java 25 AOT cache, including class/object artifacts and method profiles. |
| **Cache from shallow training** | Evaluates result sensitivity to workload coverage; not a pure isolation of JEP 515 alone. |

Do not compare uncached JDK 24 against cached JDK 25 and attribute the entire difference to JEP 515: JDK, compiler, runtime, and cache all changed simultaneously. To isolate the method-profile piece specifically, design controlled experiments and understand supported diagnostic flags for that exact JDK release; do not rely on internal/undocumented flags in production.

### Benchmark rules

1. Use identical artifact, dependencies, JDK build, OS/CPU, heap, GC, and JVM options across comparisons.
2. Separate training/assembly time from production startup time.
3. Run each variant multiple times, alternating order to reduce OS cache and CPU thermal effects.
4. Measure from a fresh process; never use an already warmed process to represent startup.
5. Send identical request mixes and input data using stable test loads.
6. Report medians and appropriate percentiles, not just the fastest run.
7. Explicitly note whether the cache loaded successfully via `-Xlog:aot`.
8. Check post-warm-up latency as well; the goal is reaching useful performance sooner without steady-state regression.

There is no fixed speedup ratio across all applications. A long-lived program with rare restarts and a light startup path may never recoup training/cache overhead. A short-lived application with clear repetitive paths and heavy startup/warm-up may benefit noticeably.

## 14. Common errors and how to handle them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Cache not created after training | Process didn't exit, wrong directory write permissions, or assembly failed. | Check shutdown, paths, write permissions, and JVM logs. |
| `AOTMode=on` reports incompatible cache | Different JDK, artifact, classpath, OS/CPU, or JVM options. | Rebuild cache using exact target artifact and runtime. |
| `auto` runs normally with no benefit | Cache not loaded or workload uncovered by training. | Enable `-Xlog:aot`, verify cache and training paths. |
| Startup improves yet first request stays slow | Request path untrained or blocked on dependency/I/O init. | Add representative workload and measure first request separately. |
| Cache built but file is huge | Training loaded many unneeded classes/paths. | Narrow training to startup path and core business flows. |
| Cache unused after rebuild | JAR/dependencies/classpath changed. | Generate a new cache for the exact build artifact. |
| Cache unused after JDK upgrade | Cache is tied to JDK release. | Retrain and rebuild cache using the new JDK. |
| Results differ between local machine and production | OS/CPU, JDK vendor/build, or classpath differ. | Build per-platform caches and lock runtime environments. |
| Training lacks profiles for hot methods | Workload didn't call methods or wasn't representative enough. | Send requests/tasks covering hot paths; inspect with JFR. |
| Single-command cache creation runs out of RAM | Assembly runs in a second JVM with its own heap. | Split training and assembly or allocate more memory. |
| App using ZGC on JDK 25 misses full AOT cache benefits | JDK 25 AOT object caching limitations. | Use a collector supported on JDK 25 or evaluate JDK 26+. |
| Profiles mismatch after traffic changes | Training workload no longer representative. | Retrain on new production workload and re-benchmark. |

### Quick investigation checklist

1. Confirm runtime is JDK 25 and record full vendor/build.
2. Confirm the cache was created after training, not just a configuration file.
3. Verify artifact, classpath, dependency order, and JAR timestamps.
4. Confirm OS/CPU and garbage collector suit the JDK in use.
5. Use `-Xlog:aot` or `AOTMode=on` in test environments to check cache loadability.
6. Verify training called key methods.
7. Re-measure on a fresh process with the same workload before concluding.

## 15. Deploying AOT cache in CI/CD

A clean pipeline can create the cache after building the artifact and before packaging the image:

~~~text
Build application JAR
       |
       v
Create isolated training environment
       |
       v
Run representative workload with AOTCacheOutput
       |
       v
Graceful shutdown and cache assembly
       |
       v
Verify cache with AOTMode=on + Xlog:aot
       |
       v
Benchmark smoke test
       |
       v
Package matching JAR + matching AOT cache
       |
       v
Deploy to matching JDK / OS / CPU runtime
~~~

### Packaging principles

- Pair the JAR and cache under the same build ID or source revision.
- Name the cache traceably, e.g., `app-1.4.1-linux-x64-jdk25.aot`.
- Build separate caches per OS/CPU target.
- Never reuse a cache after changing dependencies or rebuilding the JAR.
- Promote the cache only when verification and benchmark checks meet project criteria.
- Keep uncached launch available as fallback if the cache fails to load.
- Keep cache write permissions in the build stage and minimal read permissions at runtime.

For containers, embed the cache in the image or mount from an artifact store in a way guaranteeing the file matches the JAR and runtime. Avoid sharing a single cache volume across different application versions.

### Cache is an optimization artifact, not business data

The AOT cache should not contain sensitive user data from the training workload. Use synthetic or anonymized data, train in an isolated environment, and check whether pre-initialized objects are safe to reuse. Never use training runs to process real payments, send real notifications, or write irreversible business data.

## 16. Hands-on exercises and self-check questions

### Exercise A — Comparing uncached vs. cached

1. Compile `HotPathDemo` from section 9 with JDK 25.
2. Measure multiple runs without AOT cache.
3. Create `hotdemo.aot` with `-XX:AOTCacheOutput`.
4. Re-run the same JAR and arguments with `-XX:AOTCache`.
5. Record startup time, completion time, and run-to-run variance.

**Pass:** explain the difference between training time and production time; do not draw conclusions from a single run.

### Exercise B — Is the training workload representative?

Build two caches for the same app: the first runs only startup/health checks; the second also runs order creation, lookup, and promo branches. Compare cache size, hot methods, and warm-up curves.

**Pass:** explain why profiles depend on workload and why adding every rare branch is not necessarily beneficial.

### Exercise C — Testing AOT modes

Run the application with `AOTMode=on` to confirm cache loading. Then modify the JAR or use a cache from another JDK release in a test environment and observe the error. Try `auto` and `-Xlog:aot` to observe fallback behavior.

**Pass:** distinguish `on`'s fail-fast behavior from `auto`'s fallback.

### Exercise D — Separating training and assembly

Create `.aotconf` with `AOTMode=record`, then create `.aot` with `AOTMode=create`. Record resource consumption and compare with the single-command `AOTCacheOutput` workflow.

**Pass:** explain why splitting steps helps when assembly needs extra CPU/RAM or when storing the configuration artifact separately.

### Exercise E — Observing hot methods

Record JFR during a training run, inspect `jfr view hot-methods`, and compare against the sent workload. Pick an uncalled business path, add it to training, and build a new cache.

**Pass:** distinguish JFR recordings for analysis from internal method profiles the JVM saves into the AOT cache.

### Exercise F — Checking platform compatibility

Build a cache on one platform and try using it on a different JDK release or CPU architecture in a test environment. Document why separate caches are needed and how pipelines bind caches to artifacts/runtimes.

**Pass:** identify application, JDK, OS, and CPU as binding constraints of a cache.

### Self-check questions

1. How does method profiling in JEP 515 differ from JFR profiling?
2. Why do method profiles help the JIT optimize earlier after JVM startup?
3. Does JEP 515 pre-compile all Java methods into native code?
4. What parts do JEP 483, JEP 514, and JEP 515 each contribute to Java 25's AOT cache?
5. Why might a training workload running only health checks fail to improve main business warm-up?
6. How does `-XX:AOTCacheOutput` differ from `-XX:AOTCache`?
7. When should `record` and `create` be split into two steps?
8. Why must an AOT cache be rebuilt after rebuilding a JAR or upgrading the JDK?
9. How does `AOTMode=auto` differ from `AOTMode=on` when a cache is incompatible?
10. Why can't you assume a fixed speedup percentage across all applications?
11. Which version improves the AOT cache ZGC limitation on Java 25?
12. Which metrics must be measured to prove warm-up improved?

## 17. Official references

- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method execution profiles placed into the AOT cache in Java 25.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifies the AOT cache creation workflow.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache and initial training/assembly/production workflow in JDK 24.
- [The java Command — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): options `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, and diagnostics.
- [Performance Improvements in JDK 25 — Inside Java](https://inside.java/2025/10/20/jdk-25-performance-improvements/): explains JEP 515's impact on JIT warm-up.
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations — Inside Java](https://inside.java/2026/01/09/run-aot-cache/): guide on training workloads, cache creation, compatibility checks, and measuring hot methods.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): JDK 26 change enabling AOT object caching across every GC.
- [Oracle JDK 26 Release Notes — JEP 516](https://www.oracle.com/java/technologies/javase/26all-relnotes.html): confirms AOT cache support with ZGC and other garbage collectors in JDK 26.

**Currency note:** JEP 515 is a finalized Java 25 feature, not a preview feature. AOT method profiling remains valuable when running applications on JDK 25; however, distinguish JDK 25's AOT object caching limits from JDK 26's JEP 516 improvement. Do not use experimental/undocumented diagnostic flags as default production settings.

**Deliverables:** a program with a hot path, an AOT cache built from a training workload, a production command loading the cache, `-Xlog:aot` output, JFR/hot-method evidence if used, a before/after benchmark table, and an artifact/JDK/OS/CPU compatibility checklist. Through these, you demonstrate the role of method profiles in helping the JIT start optimizing earlier and know when the AOT cache brings practical benefits to Java 25 applications.
