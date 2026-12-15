# AOT cache and the startup and warmup problem

A Java application typically takes time before it is ready to serve because the JVM must load classes, link classes, create a number of shared objects, and collect execution profiles before the JIT has enough data to optimize hot methods. For long-running services, this cost can be amortized over time. For microservices, short-lived jobs, CLIs, or continuously scaling-out environments, startup time and the first few minutes after startup can account for a significant share of serving time.

HotSpot's **Ahead-of-Time Cache (AOT cache)** shifts part of the preparable work into the training and cache-building phases. In production, the JVM reuses class information, a number of pre-prepared heap objects, and method profiles from the training run. As a result, the JVM can start faster and begin optimizing code earlier.

In JDK 26, the notable addition is JEP 516: AOT object caching works with any garbage collector, including ZGC. AOT cache does not turn an application into a native executable, does not save the entire process state, and does not eliminate the JIT. It is a JVM startup/warmup optimization that needs to be trained with a representative workload and measured on the application itself.

## 1. Two distinct periods: startup and warmup

Startup is the period from when the JVM starts running until the application is ready to accept work. Warmup is the subsequent phase, when the JVM continues loading remaining classes, performs on-demand linking/initialization, collects profiles, and compiles hot methods with the JIT.

An application can start fast yet still be slow on the first few requests. For example, the first endpoint call may trigger a set of serializers, proxies, validators, and data-processing paths; the JIT also does not yet have enough profiles to optimize this execution path. Therefore, measuring only the time to `main` or the time until the process appears is not enough.

| Phase | Common work | How can AOT cache help? |
|---|---|---|
| JVM startup | Loading the runtime, reading class metadata, and initializing core components | Reuses prepared class data |
| Application startup | Loading, linking, and initializing frequently used application/library classes | Reduces repeated load/link work; reuses a number of prepared objects |
| Warmup | Collecting call frequencies, branches, receiver types, and method profiles | Provides method profiles from training so the JIT can optimize earlier |
| Steady state | Running a steady workload after hot paths have been optimized | Usually not the primary benefit; measure whether throughput changes |

Do not lump startup and warmup into a single metric. A cache may improve time to first request without greatly improving time to steady-state throughput; conversely, method profiles can help warmup even if startup time changes little.

## 2. What is an AOT cache and how is it formed?

An AOT cache is an archive file, typically with the `.aot` extension, that stores artifacts HotSpot can produce before production runs. The mechanism was introduced in JDK 24 via JEP 483 (Ahead-of-Time Class Loading and Linking), simplified in JDK 25 via JEP 514, augmented with method profiling via JEP 515, and extended with GC-independent object caching in JDK 26 via JEP 516.

Key components within the scope of JDK 26:

- **Class data and load/link state:** The JVM can reuse classes that were loaded and linked during preparation instead of repeating all that work when running the application.
- **Selected heap objects:** For example, `Class` objects along with related `String`s, byte arrays, and associated objects can be stored in the cache. These are objects the JVM determines can be safely reused; the cache is not an arbitrary snapshot of the entire heap.
- **Method execution profiles:** JEP 515 (JDK 25) brings profiles from training into the AOT cache. The JIT can use this data early after startup instead of starting profile collection from scratch.

JDK 26 does not require applications to switch to a different runtime. Applications still run on HotSpot, with dynamic class loading, reflection, and JIT as usual. If the cache cannot be used, the JVM can run without the AOT cache.

### AOT cache and CDS

Class Data Sharing (CDS) is the foundation for sharing class metadata across JVM runs. AOT cache extends this approach by also preparing class loading/linking, objects, and profiles for the application. CDS is not a deprecated technology; class-sharing mechanisms remain part of the platform. For applications on JDK 25 and later, AOT cache is a more convenient integrated choice when the goal is to optimize the application's own startup and warmup.

## 3. Three deployment phases: training, assembly, production

The AOT cache workflow has three phases:

```mermaid
flowchart TD
    A["Training: run the application with a representative workload"] --> B["Record AOT configuration and profiles"]
    B --> C["Assembly: create the .aot file"]
    C --> D["Production: launch with the AOT cache"]
    D --> E["Reuse class/object data"]
    D --> F["JIT uses profiles early and continues adapting"]
```

**Training** runs the application on the target JDK and feeds it representative workflows. The JVM records class information, savable initialization state, eligible objects, and profiles. The training workload should cover the features and processing paths commonly used in production.

**Assembly** uses the AOT configuration file to create the `.aot` archive. With the simplified usage introduced in JDK 25, the JVM can automatically launch a second process to perform assembly after training finishes.

**Production** runs the application again with the `.aot` file. The JVM loads the cache if compatible; otherwise, `auto` mode can continue running normally without using the cache.

Training is not just running anything once and expecting a good cache. If training only calls a health check while production processes transactions, queries, JSON, TLS, templates, or complex serializers, the cache may miss important classes and profiles. Conversely, running the entire test suite or debug paths unused in production can bloat the cache and include data that yields no benefit.

## 4. Creating and using an AOT cache on JDK 26

JEP 514 simplifies the workflow with launcher flags. The most common approach is to leave `AOTMode=auto` (the default) and specify `AOTCacheOutput` during training.

Example with an application run from a JAR:

**Training phase**

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
```

Run the application and generate a representative workload. For a server that does not exit on its own, send test traffic and then stop the application gracefully so the JVM ends the record phase and completes assembly. When `AOTCacheOutput` is specified, `auto` mode switches to `record`; after training finishes, the JVM launches a second process to create `app.aot`.

**Production phase**

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

`AOTCache` specifies the archive for the JVM to read. In `auto` mode, if the archive is compatible, the JVM uses it; if the cache cannot be loaded, the application still continues running without the cache. This is the appropriate behavior for production because the cache is only a performance optimization.

The class-path example is similar:

```bash
# Training
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.Main

# Production
java -XX:AOTCache=app.aot -cp app.jar com.example.Main
```

If you need to separate each step explicitly or keep the configuration file to control the build pipeline, you can use the explicit mode:

```bash
# Training: write collected data into app.aotconfig
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp app.jar com.example.Main

# Assembly: do not run the application; create app.aot from configuration
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar com.example.Main

# Production
java -XX:AOTMode=auto -XX:AOTCache=app.aot -cp app.jar com.example.Main
```

In JDK 26, `AOTCache` is read in `on`/`auto` mode, and is used as the destination file in `create` mode. `AOTCacheOutput` is used in `record` or `auto` to specify the archive to create. Do not pass both `AOTCache` and `AOTCacheOutput` in the same command.

## 5. Understanding `AOTMode` modes

| Mode | Purpose | Main behavior |
|---|---|---|
| `auto` | Default; suitable for production and simple usage | Records if `AOTCacheOutput` is set; uses the cache if a readable cache is present; otherwise runs without a cache |
| `off` | Disables AOT cache | Ignores related AOT options |
| `record` | Training | Runs the application and writes AOT configuration; if `AOTCacheOutput` is specified, runs assembly afterward |
| `create` | Assembly | Reads AOT configuration and writes the archive; does not run the application |
| `on` | Fail-fast production | Requires loading the cache; compatibility errors cause the JVM to report an error and exit |

In production, prefer `auto` so the application does not depend on the archive. Use `on` when validating the cache in a pipeline or when you want to detect incompatible configurations immediately. For diagnostics, you can add `-Xlog:aot` to see whether the JVM loaded the cache.

## 6. JDK 26: AOT object caching with any garbage collector

Before JDK 26, the object format in an AOT cache depended on how the GC represented the heap and references. An archive mapped directly into the heap in a specific format might be incompatible across collectors. This limited the ability to use AOT object caching with ZGC.

JEP 516 adds a GC-neutral object format. Instead of requiring objects in the archive to have the exact same memory layout as the target heap, the JVM can read objects sequentially, convert them into a representation suitable for the active collector, and load them in the background in parallel with application startup. As a result, AOT cache can be used with any HotSpot GC, including ZGC.

JDK 26 provides two object representation modes:

| Format | Loading mechanism | Characteristics |
|---|---|---|
| GC-specific / mappable | Maps cached objects into memory in a GC-compatible format | Can be very fast when the file is already in the filesystem cache, suitable for warm starts |
| GC-agnostic / streamable | Reads sequentially and materializes objects onto the current GC's heap | Better collector compatibility; can hide disk read latency on cold starts, but uses CPU for background conversion/loading |

HotSpot has heuristics to choose the appropriate format based on the training environment and runtime configuration. The `-XX:+AOTStreamableObjects` flag allows requesting the streamable format when testing or explicitly controlling this choice:

```bash
java -XX:+AOTStreamableObjects -XX:AOTCacheOutput=app.aot -jar app.jar
```

Do not enable this flag by default just because the application uses ZGC; JDK 26 already supports AOT object caching with ZGC. Start with the default, measure cold start and warm start, and only force the streamable format if the workload and hardware limits show a benefit.

## 7. AOT method profiling and the role of the JIT

The JIT normally needs to observe the running application to learn which methods are hot, which object types call sites typically receive, which branches are taken, and which loops need optimization. Collecting profiles increases warmup time.

JEP 515 (JDK 25) allows the AOT cache to store method execution profiles from training. When production starts, the JIT can use the available profiles to start optimizing earlier. The JVM still continues observing and updating profiles at runtime; training data is not a guarantee that every production run will behave identically.

This has two consequences:

- Training must be representative of the production workload. If training misses real processing paths, profiles may not guide the JIT toward the methods that are actually hot.
- If production has a significantly different workload, the JIT still has to adapt. AOT profiles do not replace dynamic profiling and do not guarantee optimal performance for every input.

The JDK 26 AOT cache is not a native image and does not turn all bytecode into a standalone executable. The JIT remains the primary component for optimizing running code in the process. The value of method profiles is shortening the time it takes for the JIT to have useful data.

## 8. The cache has compatibility constraints

An AOT cache is not an archive arbitrarily shared across all versions and environments. It is tied to:

- A specific application, identified by class path, `-jar`, or module path.
- The JDK release.
- The operating system and CPU architecture.

When you change the application or dependency JARs, class path order, JDK release, OS, or CPU architecture, you need to regenerate the cache. Build the cache together with the exact artifact and runtime image to be deployed; do not reuse a cache from a different application build just because the JAR name is the same.

Some JVM options can also render the cache unusable, especially options or agents that interfere with class loading or transformation. For example, a JVMTI class-file load hook or bytecode-transforming agent can cause training data to no longer match production. `-XX:+AOTClassLinking` enables deeper optimizations, such as pre-resolving certain `invokedynamic` calls, but archives created with enhanced class linking have additional compatibility restrictions in production. When `AOTMode` is used, JDK 26 enables `AOTClassLinking` automatically; it can be disabled with `-XX:-AOTClassLinking` if needed for compatibility with a specific configuration.

When the cache cannot be loaded:

- `AOTMode=auto`: The JVM continues running without using the cache. Logs can be inspected with `-Xlog:aot`.
- `AOTMode=on`: The JVM reports an error and exits. Use this mode for fail-fast checks, and do not apply it indiscriminately in production where the command line is controlled by the deployment environment.

## 9. Designing a useful training workload

Good training does not need to exercise every feature of the system; it needs to exercise the flows that occur frequently and matter for startup/warmup. A practical workflow:

1. Use the exact JDK, artifact, dependencies, and JVM flags intended for production.
2. Start the application in an isolated training environment with safe test data.
3. Wait for the application to finish startup, then send a set of requests representing common endpoints and business flows.
4. Cover critical components such as serialization, validation, data access, security filters, templates, HTTP clients, and common error handling.
5. Exclude test tools, profilers, debug agents, or admin paths absent in production if they alter class loading or the workload.
6. Stop the application gracefully to complete writing the AOT configuration and assembly.
7. Package the `.aot` file into the same deployment bundle with the compatible artifact and JDK.

For servers that must run continuously, you can use a training-only admin endpoint or the framework's shutdown mechanism to end training in a controlled manner. Do not forcibly terminate the training process before cache writing completes.

## 10. Measuring before and after enabling AOT cache

Do not evaluate AOT cache with a single run on a developer machine. Compare in a production-like environment across multiple iterations. Metrics to track:

| Metric | How to measure |
|---|---|
| Time to ready | From process start until the health/readiness probe succeeds |
| First-request latency | Latency of the first request and initial requests per critical endpoint |
| Warmup time | Time for throughput/latency to stabilize within SLO thresholds |
| Steady-state throughput | Throughput after warmup, to detect regressions |
| CPU and RSS | CPU cost at startup, extra CPU for streamable objects, resident memory |
| Heap and GC | Post-startup heap, allocation, GC frequency and pause times |
| Cache build | Training/assembly time and `.aot` file size |

Run at least these scenarios:

- Without an application AOT cache.
- With an AOT cache on a cold start (filesystem cache not yet warm).
- With an AOT cache on a warm start (archive already in the filesystem cache).
- With the GC used in production; if switching between G1 and ZGC, re-verify the cache and object format choice.

Keep hardware, JDK build, heap, GC, class path, and workload identical. Separate training/assembly time from production startup time. A good first-run result does not guarantee long-run improvements; verify both warmup and steady state.

## 11. How AOT cache differs from CRaC and Native Image

| Technology | Approach | When suitable |
|---|---|---|
| HotSpot AOT cache | Stores class/link/object/profile data for the JVM to reuse at startup | Want to improve startup/warmup while keeping the dynamic Java runtime |
| CRaC | Checkpoints and restores the state of a running process | Can manage resource lifecycles and an appropriate restore environment |
| GraalVM Native Image | Compiles the application into a native executable with a different runtime model | Want to deploy a native binary and accept the corresponding compatibility/runtime limits |

AOT cache changes the existing Java deployment model far less: it still uses the JVM and bytecode, without compiling the application into a native image. CRaC and Native Image solve different problems, with their own build and operational requirements. They should not be treated as toggles of the same feature.

## 12. Common pitfalls

- **Unrepresentative training:** Calling only the health endpoint causes the cache to miss classes and profiles of real business logic.
- **Using a cache from the wrong version:** Updating the JDK, dependencies, or artifacts while still carrying the old cache into production.
- **Confusing the cache with a process snapshot:** AOT cache does not preserve open sockets, threads, in-flight requests, or full application state.
- **Expecting to eliminate the JIT:** Method profiles help the JIT optimize early; they do not replace the JIT or guarantee every method is compiled.
- **Forcing a GC format without measuring:** Streamable and mappable formats have CPU, disk, and warm/cold start trade-offs. Let the default heuristics work before tuning manually.
- **Including profilers/agents in training:** Class-transforming agents can make the cache incompatible or produce a cache that differs from production.
- **Requiring the cache to load in production:** Use `auto` to have a fallback path; use `on` in fail-fast tests.
- **Measuring only startup:** Ignoring first-request latency, warmup, throughput, and post-startup CPU/RSS costs.

## 13. Status and version milestones

The AOT cache capabilities described in this article are HotSpot/JDK features, not Java language preview or incubator APIs:

| JDK | JEP | Contents |
|---|---|---|
| JDK 24 | JEP 483 | AOT Class Loading and Linking; introduces the AOT cache workflow with training, assembly, and production |
| JDK 25 | JEP 514 | Simplifies the command line and AOT cache usage |
| JDK 25 | JEP 515 | Stores method execution profiles in the AOT cache for earlier JIT warmup |
| JDK 26 | JEP 516 | AOT object caching with any GC, including ZGC, via a GC-agnostic object format and sequential loading |

JDK 26 does not turn AOT cache into a standard Java API callable from every JVM. It is a HotSpot feature controlled primarily by command-line flags. `-XX` options are HotSpot-specific; when switching to another JVM implementation, check support instead of assuming compatibility.

## 14. Key takeaways

- Startup and warmup are two distinct issues; measure readiness, first request, and time to steady state.
- AOT cache was introduced in JDK 24; JDK 25 added ergonomics and method profiles; JDK 26 added GC-independent object caching.
- The workflow consists of workload-representative training, `.aot` file assembly, and production reuse.
- `-XX:AOTCacheOutput=app.aot` is used for training/building; `-XX:AOTCache=app.aot` is used to load the cache.
- `AOTMode=auto` is suitable for production because the application can still run if the cache is unusable; `on` is used for fail-fast checks.
- JEP 516 enables AOT object caching with any GC, including ZGC; the streamable object format has CPU and disk trade-offs.
- Method profiles help the JIT optimize earlier, but do not replace the JIT and do not guarantee every workload matches training.
- Regenerate the cache when changing artifacts, dependencies, JDK release, OS, or CPU architecture; verify compatibility with VM options/agents.

## References

- [JDK 26 java command: Ahead-of-Time Cache options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [JDK 26 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html)
- [JDK 26 Release Notes: Ahead-of-Time Object Caching with Any GC](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JEP 483: Ahead-of-Time Class Loading and Linking (JDK 24)](https://openjdk.org/jeps/483)
- [JEP 514: Ahead-of-Time Cache Command-Line Ergonomics (JDK 25)](https://openjdk.org/jeps/514)
- [JEP 515: Ahead-of-Time Method Profiling (JDK 25)](https://openjdk.org/jeps/515)
- [JEP 516: Ahead-of-Time Object Caching with Any GC (JDK 26)](https://openjdk.org/jeps/516)
- [Inside Java: Performance Improvements in JDK 26 — JEP 516](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [Spring Boot Reference: AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html)
