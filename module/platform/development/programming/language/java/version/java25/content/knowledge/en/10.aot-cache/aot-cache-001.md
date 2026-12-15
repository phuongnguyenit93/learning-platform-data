# Goals of the AOT cache for startup time and application warmup

> **Chapter:** AOT cache  
> **Module:** `JAVA_VERSION_JAVA25` — Java 25 capabilities still relevant in modern development, including compact source files, module imports, flexible constructor bodies, ScopedValue, the Key Derivation Function API, AOT cache, and JFR.  
> **Focus:** Understanding what work the AOT cache reduces during startup, why Java 25 also improves warmup, how to create and use the cache, and how to measure whether the benefit justifies adding it to the build/deploy pipeline.

## 1. The problem: what must a Java application do before serving requests?

When the JVM launches an application, it cannot immediately serve every request at steady-state performance. Before the first request is handled, the JVM and application must perform substantial work:

- Locate and read classes from the classpath or module path.
- Load classes, verify bytecode, link symbolic references, and prepare metadata.
- Initialize certain classes, static fields, framework contexts, dependency injection, and connection pools.
- Run initial execution paths so the JVM can collect information about method behavior.
- Have the JIT compiler identify frequently called methods and frequently taken branches, and optimize code into native code.
- Complete health checks, connect to dependencies, and reach readiness state.

Two types of latency need to be distinguished:

**Startup time** is the time from process start to a clearly defined milestone, such as JVM startup, Spring ApplicationContext refresh completion, or the instance transitioning to Ready. If class loading/linking and framework initialization account for most of this time, an appropriate cache can help reduce this cost.

**Warmup time** is the period after the application is already running during which performance still varies because the JIT does not yet have enough profiles to optimize hot methods. The first request can be slower than the 1,000th request even when the application is already Ready. Java 25 can use profiles collected in a training run so the JIT starts with available data, shortening this phase.

A service with a 2-second startup that needs 30 seconds to reach steady throughput faces two different problems. Java 25's AOT cache targets both, though different parts of the cache contribute in different ways.

### Real-world scenario

A Spring Boot service runs in Kubernetes. New pods are created during scale-out or after a rollout. If each instance needs many seconds to load classes and initialize the Spring context, the system may lack capacity during scaling. After becoming Ready, the first few requests are still slow because the JIT is collecting profiles.

The AOT cache allows shifting part of the reusable work to the **training/build phase**. When a new instance starts, the JVM can use prepared data instead of repeating all the work from scratch.

The goal is not to eliminate JVM startup, eliminate the JIT, or guarantee every request is equally fast. The goal is to reduce repeated work before and right after the application starts serving.

## 2. What is an AOT cache?

**Ahead-of-Time Cache (AOT cache)** is a storage area for artifacts that HotSpot can prepare before running the application. This concept was introduced in JDK 24 via JEP 483 (*Ahead-of-Time Class Loading & Linking*). Java 25 adds two important improvements:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** simplifies cache creation, allowing training and assembly in a single `-XX:AOTCacheOutput` command.
- **JEP 515 — Ahead-of-Time Method Profiling:** allows including method execution profiles from the training run in the AOT cache so the JIT has data earlier, improving warmup.

In Java 25, the AOT cache can carry loaded/linked class information, eligible stored heap objects, and method profiles recorded during training. The JIT still runs in production; saved profiles help it start optimizing sooner rather than turning the application into a native executable.

### Distinguishing AOT cache from similarly named concepts

| Concept | What is prepared in advance? | Result at runtime |
|---|---|---|
| **Class Data Sharing (CDS)** | Class data processed and stored in an archive | Reduces part of class-loading overhead |
| **AOT cache (Java 24+)** | Class loading/linking, some heap objects, and AOT artifacts; Java 25 adds method profiles | Reduces startup and can shorten warmup |
| **JIT compilation** | Not all prepared upfront; compiler optimizes while the program runs | Produces native code based on actual behavior |
| **GraalVM Native Image** | Compiles the application into a native executable during build | Runs a native binary, does not launch HotSpot in the usual way |
| **Spring AOT processing** | Generates code/metadata to support Spring context initialization | Optimizes framework processing; can be combined with JVM AOT cache, though it is a separate mechanism |

CDS is a related foundation and can continue to be used in compatible environments, but with JDK 25 you should prefer the AOT cache when the application and packaging meet its requirements. Spring Boot now also recommends the AOT cache for Java 25 and later when usable.

**The AOT cache is not a native image.** The application still runs on the JVM, still has necessary class loading, garbage collector, interpreter, and JIT. Nor does the cache guarantee every application class is stored: classes that did not appear in training or are ineligible may still be processed at runtime.

## 3. Two distinct goals: startup and warmup

### 3.1. Reducing startup with prepared class loading and linking

JEP 483 shifts part of the class loading/linking work before production. During training, the JVM observes the classes actually used and builds reusable data. In production, the JVM can use prepared classes to reduce repeated work.

The benefit is usually clearer for applications that:

- Have many dependencies and classes to load.
- Use large frameworks such as Spring Boot, where startup may initialize many beans and libraries.
- Start instances frequently: container scale-out, serverless-like deployments, or integration tests spawning many processes.
- Have a stable classpath between training and production.

The AOT cache does not replace optimizing startup of the application itself. If an application spends 20 seconds calling external services, running migrations, or waiting on a database, reducing class loading may only affect a small fraction of total time.

### 3.2. Reducing warmup with method profiles in Java 25

In a normal run, HotSpot collects profiles as methods execute. The JIT uses this data to decide which methods are hot and optimize according to observed characteristics. Collecting profiles before optimizing creates the warmup phase.

With **JEP 515**, a training run can collect method profiles and place them in the AOT cache. When the production JVM starts with that cache, the JIT can start from observed data instead of starting completely from empty profiles.

This helps if the training workload is representative of production behavior. If training only initializes the framework and exits, it mainly helps class loading/linking and startup; it does not provide enough data about the business paths users will execute.

### 3.3. The JIT continues to adapt

Training profiles are not prophecies for every future request. Production may have:

- Branch ratios different from training.
- Different data types, payload sizes, and concurrency levels.
- Features called only seasonally or during special traffic.
- Changes in configuration, dependencies, or workload after deployment.

HotSpot can still collect profiles at runtime, adjust optimizations, and recompile when needed. AOT method profiling gives the JIT a better starting point; it does not freeze optimization strategy.

## 4. The AOT cache lifecycle: training, assembly, and production

The AOT cache is created through three logical phases:

```mermaid
flowchart TD
    A["Artifact + JDK + runtime configuration"] --> B["Training run"]
    B --> C["Record AOT configuration / profiles"]
    C --> D["Assembly: build .aot file"]
    D --> E["Package cache with artifact"]
    E --> F["Production JVM loads cache"]
    F --> G["Faster startup"]
    F --> H["JIT uses profiles earlier"]
    G --> I["Measure readiness and latency"]
    H --> I
```

**Training:** run the exact application with a representative workload. The JVM records classes, heap objects, and method execution profiles that can be reused. Cache quality depends on what training actually executes.

**Assembly:** the JVM builds the `.aot` cache file from the recorded data. With JDK 25's simplified usage, `-XX:AOTCacheOutput` can coordinate training and automatically launch a second JVM for assembly.

**Production:** launch the application with `-XX:AOTCache=...`. The JVM checks whether the cache is compatible with the current application and environment; if valid, the cache is used for optimization.

In practice, training/assembly can be placed in the build pipeline or training can run in an environment with a near-production workload. The `.aot` file must be released alongside the matching artifact and compatible environment.

## 5. When does the AOT cache create value?

| Context | Potential value | What to verify |
|---|---|---|
| Spring Boot service with many beans/dependencies | Reduces part of startup from class loading/linking | Training must use the exact executable JAR layout and classpath |
| Pods that frequently scale out | Reduces time to bring new instances into capacity | Measure time to Ready, not just JVM process start time |
| Repeatedly invoked CLI | Can reduce startup on each run | Cache must match JDK, classpath, and OS/CPU |
| Worker handling repetitive workloads | Method profiles can help warmup | Training needs to exercise actual processing paths |
| Long-running app up for days, rare startups | Startup benefit may be small | Measure warmup time relative to total lifetime |
| App with constantly changing classpath | Cache easily becomes invalidated | Account for cache regeneration cost in the pipeline |
| Production workload differs greatly from training | Profiles may not be representative | Measure actual warmup, not just successful cache loading |

A simple calculation helps prioritize:

\[
\text{Startup value/day}
\approx
N_{\text{startups}}
\times
\Delta T_{\text{startup}}
\]

For example, if a service has 80 instance startups per day and the AOT cache reduces average time to Ready by 1.5 seconds, total instance wait time can drop by about 120 seconds/day. This is only an illustration; actual value also depends on parallel replica startups, traffic, readiness, and buffer capacity.

For warmup, measure **time to reach SLO/steady throughput**, not just total process run time. A cache that speeds up JVM startup without improving the time to reach target latency may not address the main bottleneck.

## 6. Creating an AOT cache with JDK 25

JEP 514 simplifies cache creation operations. In the common case, simply supply `-XX:AOTCacheOutput` on the training run. With the default `AOTMode=auto`, the JVM switches to record, runs the application to collect data, and automatically launches a second JVM to assemble the cache when the training process finishes.

### 6.1. Java application run from the classpath

Suppose the application is packaged as `app.jar`, with main class `com.example.Main`.

**Training:**

```bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.Main
```

During the training run, generate a workload close to production: call important APIs, process representative messages, exercise frequent business branches, and let the JVM observe method execution. For server applications, keep the process running while generating load, then shut down gracefully so the JVM completes cache creation.

**Production:**

```bash
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
```

These are the two minimal commands for a simple application. In real environments, keep the same classpath declaration style, JDK, OS, and CPU architecture. If the program has multiple libraries, the classpath must be supplied in the exact same order used during training.

### 6.2. Explicit staged cache creation

When you need to keep the training configuration file for inspection or reuse, you can split it into two commands:

```bash
# Training phase: run the application and record statistics.
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.Main

# Assembly phase: build app.aot from the recorded configuration.
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp app.jar com.example.Main
```

In the `create` phase, the JVM reads the AOT configuration and creates the cache; it **does not run the application**. The production phase still uses `-XX:AOTCache=app.aot`.

The explicit approach is useful when a pipeline wants to separate training workload from assembly, retain `.aotconfig` for inspection, or control separate JVM options. For common use cases, Java 25's single `-XX:AOTCacheOutput` command has fewer steps.

### 6.3. Roles of JVM options

| Option | Role | When to use |
|---|---|---|
| `-XX:AOTCacheOutput=app.aot` | Writes cache; with `AOTMode=auto`, triggers record and subsequent assembly | Simple way to create a cache |
| `-XX:AOTCache=app.aot` | Specifies cache for the JVM to load in production; in `create` mode also specifies destination file | Running with cache or explicit assembly |
| `-XX:AOTConfiguration=app.aotconfig` | Specifies the training statistics file | Split record/create workflow |
| `-XX:AOTMode=auto` | Default mode: automatically chooses record/on/off based on options and cache loadability | Usually suitable for production |
| `-XX:AOTMode=record` | Runs training and writes configuration | Manual control |
| `-XX:AOTMode=create` | Assembles cache from configuration; does not run application | Multi-stage pipelines |
| `-XX:AOTMode=on` | Requires loading the cache; fails if unusable | Fail-fast compatibility checks |
| `-XX:AOTMode=off` | Does not use AOT cache | Baseline benchmarks or temporary disablement |

`-XX:AOTCache` and `-XX:AOTCacheOutput` must not be used simultaneously in the same command. They serve different roles: one specifies a cache to read, the other a cache to write.

With the default `auto` mode:

- If `-XX:AOTCacheOutput` is present, the JVM performs training.
- If no output option is set and a valid cache can be loaded, the JVM uses the cache.
- If no usable cache is available, the JVM continues running normally without using the AOT cache.

In production, `auto` allows the application to still start when the cache is incompatible. Use `-XX:AOTMode=on` during testing to catch errors clearly; do not enable this fail-fast mode by default in every production deployment, because an extra flag from a monitoring agent or environment could make the cache incompatible.

### 6.4. Passing options to the assembly JVM

When `-XX:AOTCacheOutput` automatically launches a second JVM for assembly, you can pass extra JVM options to the assembly process via the `JDK_AOT_VM_OPTIONS` environment variable. Use this only when specifically needed and ensure those options are compatible with training/production. You do not need to set this variable for basic workflows.

## 7. Spring Boot: creating a cache from an extracted executable JAR

Spring Boot supports the AOT cache on Java 25 and later. For executable JARs, use the **extracted form** so the classpath is stable and meets cache requirements.

Suppose the artifact is `orders.jar`.

### 7.1. Extract the application

```bash
java -Djarmode=tools -jar orders.jar \
     extract --destination application

cd application
```

After this step, run the application from the `application` directory using the extracted structure. Do not build a cache from a monolithic JAR and assume the cache will work when production uses the extracted layout, or vice versa.

### 7.2. Training aimed only at optimizing startup

Spring Boot can exit after ApplicationContext refresh:

```bash
java -XX:AOTCacheOutput=orders.aot \
     -Dspring.context.exit=onRefresh \
     -jar orders.jar
```

This initializes the ApplicationContext, creates non-lazy singletons, runs the corresponding initialization callbacks, and exits. It is useful when the primary goal is caching class loading/linking and framework startup.

**Limitation:** because the application exits right after refresh, it has not run a representative business workload. Therefore, do not expect it to capture rich method profiles for endpoints or processing flows that were never invoked.

### 7.3. Training to improve warmup as well

If you want to leverage JEP 515, run the application long enough to generate near-production business load:

```bash
java -XX:AOTCacheOutput=orders.aot \
     -jar orders.jar
```

While the process runs, use controlled tests/load generators to execute important workflows, for example:

- Create and read orders.
- Calculate pricing, check inventory, and simulate payment processing.
- Call frequently used endpoints.
- Process messages/events with representative ratios and payload sizes.
- Exercise both happy paths and common handling branches.

After completing the workload, shut down the application gracefully so the JVM finishes training and cache assembly. Use synthetic or sanitized data; do not load real secrets or personal data into training just to generate profiles.

### 7.4. Production using the cache

```bash
java -XX:AOTCache=orders.aot \
     -jar orders.jar
```

The cache must be placed with the artifact and used with the matching extracted form. If the cache is not loaded, check logs and class loading; do not rely merely on the existence of `orders.aot`.

**Spring Boot version:** the commands above rely on Spring Boot's executable JAR tools and AOT cache features. Check the documentation for your exact Spring Boot branch and ensure that version supports the extract workflow. Do not assume an older Spring Boot application can use the feature merely because the machine's JVM is Java 25.

## 8. Training workload determines method profile quality

JEP 515 lets the JIT start from profiles collected during training. If training does not reflect real behavior, profiles may be incomplete or skewed.

### 8.1. What should a representative workload include?

A good training plan is based on sanitized production metrics:

| Component | Example | Reason |
|---|---|---|
| Operation frequency | 60% reads, 30% creates/updates, 10% background tasks | Reflects weights of invoked methods |
| Data size | Small, medium, and large requests following real distribution | Code paths may vary by size |
| Dependencies | Simulated/controlled database, cache, HTTP client, or message broker | Initialization and integration code paths may differ |
| Business branches | Success, not found, validation failure, retry | Avoid skipping critical execution paths |
| Concurrent load | Concurrency level near operational target | Reveals behavior when multiple requests run concurrently |
| Periodic tasks | Batches, schedulers, or consumers if significant | Brings background methods into profiles |

You do not need to simulate all of production. Prioritize operations affecting SLOs, accounting for most traffic, or needing fast warmup after scale-out.

### 8.2. Too little and too much training

| Training | Possible consequence |
|---|---|
| Only start and exit | Cache skews toward startup; few business method profiles |
| Only call health endpoint | Most core processing paths remain unobserved |
| Run unrepresentative workload | JIT may start with profiles mismatched to production |
| Run many unrelated tests | Cache can bloat and hold artifacts yielding no production benefit |
| Use profiles from another app version | Classpath/artifact no longer compatible or profiles unrepresentative |
| Train right workload with different key runtime flags | Cache may fail to load or benefits degrade |

The goal is **sufficiently representative**, not running every test in the system. Choose workload and duration based on coverage of key operations, cache size observation, and performance measurement.

## 9. Compatibility conditions: a cache is not an unconditionally shared file

An AOT cache is tied to the environment that created it. According to JDK documentation, the cache depends on:

- **Application:** classpath, JARs, or module path used to run.
- **JDK release:** changing the JDK release requires rebuilding the cache.
- **Operating system and CPU architecture:** a cache for Linux x64 cannot be assumed to work on Windows or Linux ARM64.

For Spring Boot extracted JARs, pay extra attention to:

- Use the same matching JVM/JDK when creating and using the cache.
- The classpath should be a stable list of JARs; avoid directories and `*` wildcards in the classpath.
- Preserve JAR timestamps during packaging/copying.
- Production classpath must match training classpath and preserve order; extra JARs or directories at the end may run, but will not be cached.
- Do not modify JAR contents after creating the cache.
- If the artifact, JDK, or platform changes, create a new cache.

A cache file existing yet failing to load does **not** prove a JVM bug. Usually, check differences between training and production first.

### 9.1. Storing the cache alongside the artifact

A release pipeline should treat the cache as an artifact built from the exact:

```text
application artifact
+ JDK release/build
+ OS image
+ CPU architecture
+ classpath/module path
+ key runtime options
+ training workload version
```

Do not take a cache from an old build and pair it with a new image just because the filename matches. Store build checksum/metadata next to the cache so deployment verifies the exact artifact–cache pair.

### 9.2. Agents and JVM options that can make the cache incompatible

Some options or tools that intervene in class loading/bytecode (such as certain JVMTI agents or class-file load hooks) can prevent the cache from loading. APM tools, profilers, coverage agents, and instrumentation must be tested alongside the actual production configuration.

Do not disable monitoring agents just to make the cache load without evaluating observability and operational impact. If the cache is incompatible, run the application in `auto` mode so the JVM can fall back, then investigate via logs.

## 10. What the AOT cache does not guarantee

| Misconception | Reality |
|---|---|
| Build cache once and use across all releases | Cache must be regenerated when application/JDK/platform changes |
| AOT cache turns the application into a native binary | Application still runs on the HotSpot JVM |
| Cache eliminates the JIT | JIT continues running and adapting at runtime |
| Training only needs to start the app for warmup | Method profiles require realistic workloads |
| Having a `.aot` file guarantees the JVM used the cache | Must inspect logs and class-loading sources |
| Cache always makes every request faster | Benefits depend on code paths, workload, and environment |
| Cache replaces Spring AOT processing | These are two distinct mechanisms that can complement each other |
| A valid cache means the app is optimized everywhere | I/O, database, network, lock contention, and GC can still be bottlenecks |
| AOT cache is a full build-time compiler system | It stores eligible AOT artifacts; JIT and runtime remain central |

Do not use an AOT cache to mask slow startup caused by application design, such as synchronously initializing too many connections or making unnecessary network calls in constructors. Optimize root causes alongside measuring cache benefits.

## 11. Verifying cache usage and measuring effectiveness

You cannot conclude the AOT cache is working simply because the `.aot` file exists or the process starts successfully. Verify both: **did the JVM load the cache** and **did the application improve on the target metric**.

### 11.1. Inspecting AOT logs

In test environments, add:

```bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=auto \
     -Xlog:aot \
     -cp app.jar com.example.Main
```

`-Xlog:aot` shows details about loading and using the AOT cache. If you want to strictly verify that the cache must load, use fail-fast mode:

```bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -cp app.jar com.example.Main
```

If the cache cannot be used, `AOTMode=on` reports an error and exits. Use this check only in test/staging or when intentionally wanting fail-fast; production should usually consider `auto` so the application keeps running when a cache is incompatible.

### 11.2. Tracking class-loading sources

You can enable unified logging for class loading:

```bash
java -XX:AOTCache=app.aot \
     -Xlog:class+load:file=class-load.log \
     -cp app.jar com.example.Main
```

In the log, classes loaded from the cache can show their source as `shared objects file`. Use this log to determine whether the cache is actually utilized and which classes still must be loaded normally.

Do not leave verbose logging enabled continuously in production without assessing log volume and overhead. This is a targeted diagnostic tool.

### 11.3. Comparing three configurations

To isolate benefits, benchmark at least three configurations:

| Variant | Cache | Training workload | Purpose |
|---|---|---|---|
| A — Baseline | No | None | Default JVM baseline |
| B — Startup cache | Yes | Application initialization only | Measure class loading/linking/startup benefit |
| C — Startup + profile cache | Yes | Production-like workload | Measure added warmup benefit from JEP 515 |

Use the same artifact, JDK, OS/CPU, GC, runtime flags, and test data. Run multiple repetitions and alternate variant order to reduce effects of CPU temperature, OS cache, and machine load.

### 11.4. Choosing the right metrics

| Metric | How to measure | Question |
|---|---|---|
| Process startup | Time from process start to startup log milestone | How much faster do JVM and framework initialize? |
| Readiness time | Time from start to successful health/readiness | Is the instance ready to take traffic sooner? |
| First-request latency | p50/p95/p99 of initial requests | Are first requests still affected by cold start? |
| Warmup curve | Throughput/latency over time or request count | How long until SLO/steady performance is reached? |
| CPU during startup | CPU time/utilization during startup | Was work shifted from runtime to training/assembly? |
| Cache size | `.aot` file size | Is the benefit worth the artifact size? |
| Training/assembly time | Time to create cache | How much does build/release cost increase? |
| Failure/fallback rate | Cache load failure logs | Is the cache stable across deployments? |

Do not compare startup by the time a `Started` log line prints if one variant is not yet truly ready to receive traffic. For web applications, a readiness probe or well-defined health check usually reflects operational goals better.

### 11.5. Example of recording benchmark results

Suppose 30 runs are executed on the same runner, taking medians:

| Metric | No cache | Startup cache | Workload cache |
|---|---:|---:|---:|
| Time to Ready | 4.8 s | 3.6 s | 3.5 s |
| Time to target p95 | 22 s | 21 s | 12 s |
| Cache size | — | 38 MB | 45 MB |
| Training + assembly time | — | 18 s | 95 s |

These are **hypothetical numbers to illustrate how to read results**, not Java 25 performance promises. In the example, the startup cache improves Ready, while workload training delivers clearer warmup gains. If a service lives only 5 seconds, 95 seconds of training may not make sense; if a service is deployed hundreds of times per day, build cost may be acceptable.

## 12. Limitations specific to Java 25 and later versions

### 12.1. Garbage collectors and AOT object caching

In JDK 25, certain AOT optimizations relying on archived heap objects still have garbage collector compatibility limits. In particular, do not assume all object-caching optimizations work fully with **ZGC**.

**JEP 516 — Ahead-of-Time Object Caching with Any GC**, introduced in JDK 26, changes how cached objects are loaded to a GC-neutral format, allowing AOT cache optimizations to work with every garbage collector, including ZGC.

When an application must use ZGC on Java 25:

- Check documentation and release notes for the exact JDK vendor/build.
- Measure which parts of the cache are actually used.
- Do not infer that the entire AOT cache is disabled solely from object-caching limits.
- If full archived-object optimizations with ZGC are required, evaluate upgrading to a JDK with JEP 516 rather than assuming Java 25 already includes it.

### 12.2. JDK release and vendor

Caches depend on the JDK release and can depend on distribution runtime details. Create the cache with the same JDK (vendor/build/patch) used in production, or explicitly verify compatibility before release. Do not grab a cache from a developer machine running a different JDK 25 build and assume every production image can load it.

### 12.3. Distinguishing from older CDS guides

CDS is a predecessor and retains its own docs/options. However, with Java 25 and later, Spring Boot recommends using the AOT cache when possible. Do not take an old guide using only `-XX:ArchiveClassesAtExit` and `-XX:SharedArchiveFile` and call it the Java 25 AOT cache workflow.

Similarly, do not confuse JDK 24 options requiring multiple separated steps with JDK 25's simplified workflow. If separate control is needed, the `record`/`create` flow remains useful; otherwise, `-XX:AOTCacheOutput` is the concise current option.

## 13. Common errors and troubleshooting

| Symptom | Possible cause | Check / Action |
|---|---|---|
| JVM runs but cache does not appear used | `auto` mode fell back or cache is incompatible | Try `-XX:AOTMode=on` in staging and read `-Xlog:aot` |
| `AOT cache is not compatible` or similar message | Different app/classpath/JDK/OS/CPU or JVM options | Compare training and production metadata; regenerate cache |
| Cache exists but has no effect on Spring Boot | Used unextracted executable JAR instead of required layout | Extract application and create/use cache on the same layout |
| Class loading log shows few classes from `shared objects file` | Training did not load needed classes or classpath differs | Expand workload, check classpath and JAR order |
| Startup improves but warmup stays unchanged | Training only initialized context without running business workflows | Retrain with a representative workload |
| Warmup varies inconsistently | Training workload differs from production or profiles unrepresentative | Compare operation ratios, data, and concurrency |
| Cache fails to load when adding monitoring agent | Incompatible agent/JVMTI class transformation | Test each agent and options; read AOT logs |
| Cache size grows sharply | Training ran many classes/tests unused in production | Narrow workload to actually important code paths |
| Cache creation takes longer than expected | Training too long or heavy assembly | Measure training/assembly separately, bound workload reasonably |
| New build uses old cache | Pipeline did not tie cache to artifact version | Build cache per release and publish matching artifact/cache pair |

### Quick diagnostic workflow

1. Record JDK version, vendor, OS, architecture, GC, JVM options, and classpath.
2. Verify the cache was built from the exact artifact, classpath, and JDK.
3. Use `-Xlog:aot`; in staging try `-XX:AOTMode=on` to catch mismatches.
4. For Spring Boot, confirm both training and production use the extracted application layout.
5. Use class-loading logs to see which classes actually load from cache.
6. If the cache loads successfully but warmup does not improve, inspect training workload and JEP 515 method profiles.
7. Re-measure on a representative workload before deciding on rollout.

## 14. Bringing AOT cache into CI/CD and production

A release workflow can be organized into:

```mermaid
flowchart TD
    A["Build artifact"] --> B["Select target JDK / OS / CPU"]
    B --> C["Extract or prepare stable classpath"]
    C --> D["Train with representative workload"]
    D --> E["Assemble .aot"]
    E --> F["Verify cache load in staging"]
    F --> G{"Benchmark meets criteria?"}
    G -->|No| H["Do not release cache; investigate and keep baseline"]
    G -->|Yes| I["Package app + cache in same image"]
    I --> J["Canary deployment"]
    J --> K["Monitor startup, warmup, and cache errors"]
    K --> L["Expand rollout or rollback"]
```

### 14.1. Cache as a release-bound artifact

In CI, store alongside metadata:

- Application version and JAR checksum.
- JDK vendor, release, and patch/build.
- OS image, architecture, and GC.
- Training workload/test harness version.
- JVM options used in training and production.
- Cache size, training/assembly duration, and cache load verification results.

If building for multiple platforms, create separate caches per OS/CPU/JDK combination to be deployed. Do not release a single cache for every cross-platform image.

### 14.2. Canary and fallback

Start with a small group of instances using the AOT cache. Compare against the baseline group:

- Time to Ready and instances lacking capacity during scaling.
- p95/p99 of initial requests and early minutes after deploy.
- Throughput, CPU, memory, and GC.
- Cache load failure/fallback rate.
- Workload stability after the JIT continues optimizing.

Maintain the ability to boot without the cache when rollback is needed. Expand rollout only when gains are repeatable and introduce no startup, memory, classpath, or agent risks.

### 14.3. Adoption decision criteria

Adopt when:

- Startup or warmup is a significant component of SLOs.
- The application starts frequently or needs rapid scaling.
- Classpath, JDK, and deployment platform are stable.
- A safe, representative training workload can be produced.
- Benchmarks show benefits outweighing build and operational costs.

Do not prioritize yet when startup is already very short, the application restarts rarely, artifacts change continuously, workloads are too hard to represent, or cache creation costs exceed measured gains.

## 15. Hands-on exercises and completion criteria

### Exercise 1 — Separating startup and warmup

A Spring Boot service takes 5 seconds to reach Ready and another 25 seconds for p95 to stabilize. Propose two training runs: one using `spring.context.exit=onRefresh` and one using a production-like workload. State the goal of each run and the metrics used for comparison.

### Exercise 2 — Choosing command lines

Given `catalog.jar` with main class `com.example.CatalogApp`, write:

1. The training command producing `catalog.aot`.
2. The production command loading the cache.
3. The staging command forcing fail-fast when the cache is incompatible.
4. The command enabling AOT logs for investigation.

Explain when to use `AOTMode=auto` and why `on` should not be enabled by default in production.

### Exercise 3 — Cache fails to load

A new image contains `orders.aot`, yet `-Xlog:aot` reports the cache is incompatible. List the factors to compare: JDK release, classpath, JAR order, timestamps, OS/CPU, JVM options, and agents.

### Exercise 4 — Training lacking business logic

A team builds a cache with `-Dspring.context.exit=onRefresh` and observes 20% faster startup, but no warmup improvement. Explain why this matches the training workload and design a different training workload.

### Exercise 5 — Java 25 with ZGC

An application uses ZGC on JDK 25. Describe the AOT object caching limitations to watch for, how to verify on the deployed vendor/build, and what JEP 516 changes in JDK 26.

### Exercise 6 — Should we use AOT cache?

A worker runs continuously for 14 days and restarts once a month; an autoscaling API can spin up hundreds of new pods daily. Evaluate AOT cache priority for both systems based on startup, warmup, cache creation cost, and deployment risk.

### Completion criteria

You achieve the lesson objectives when you can:

1. Distinguish AOT cache, CDS, JIT, and native image.
2. Explain JEP 483, JEP 514, and JEP 515 according to their distinct roles.
3. Separate startup improvements from class loading/linking from warmup improvements from method profiles.
4. Create and use `.aot` files with current JDK 25 options.
5. Design representative training workloads rather than merely starting the application when warmup improvement is needed.
6. Correctly state constraints regarding application, JDK release, OS/CPU, classpath, extracted layout, and JVM options.
7. Use logs to verify the cache actually loads and benchmark with readiness/warmup metrics.
8. Design CI/CD to build caches per artifact with fallback-capable rollout.
9. Identify AOT object caching limits with ZGC in Java 25 and distinguish JEP 516 improvements in Java 26.

### References

1. [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache, training/assembly/production, and compatibility conditions.
2. [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplified workflow using `-XX:AOTCacheOutput`.
3. [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): recording method execution profiles in training and improving warmup.
4. [Oracle JDK 25 — The `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, logging, and fallback.
5. [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): overview of JEP 514 and JEP 515 in Java 25.
6. [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extracting executable JARs, training runs, and using the cache with Spring Boot.
7. [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): training, method profiling on Java 25+, and classpath requirements.
8. [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): improvement supporting AOT object caching with any GC in JDK 26.

> **Version note:** This lesson focuses on official Java 25. JEP 483 establishes the AOT cache foundation, JEP 514 simplifies cache creation, and JEP 515 adds method profiling. JDK 25 still has AOT object caching limits with certain GCs; JEP 516 belongs to JDK 26. When deploying, consult the documentation for your exact JDK vendor/build and framework version rather than mixing commands from older releases.
