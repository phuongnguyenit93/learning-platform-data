# Creating a cache with -XX:AOTCacheOutput

**Ahead-of-Time Cache (AOT cache)** is a HotSpot JVM feature that reduces application startup and warmup times by saving certain pre-prepared runtime data. Starting in JDK 25, you can create an application cache with a single `-XX:AOTCacheOutput=<file>` command; the JVM runs training and automatically runs the assembly step to produce the `.aot` file. At deployment, use `-XX:AOTCache=<file>` to load the cache.

AOT cache was introduced in JDK 24 via JEP 483. JDK 25 added single-step cache creation via JEP 514. JDK 26 improved it further with JEP 516: object data in the cache can be loaded with any garbage collector, including ZGC. These mechanisms are preserved in JDK 27. This is a HotSpot runtime feature, not a preview or incubator API.

## 1. What does the AOT cache store and where does it help?

An AOT cache is a file containing artifacts the JVM can prepare before running the application. In JDK 26/27, the cache stores Java classes and heap objects recorded during training. Consequently, subsequent runs can reduce class reading, parsing, loading, and linking work, while pre-initializing certain required objects.

Two primary goals:

- **Startup:** shortening the time from JVM launch until the application is ready to handle its first piece of work.
- **Warmup:** reducing part of the initial work before the application reaches steady operating performance.

AOT cache does not turn an application into a native executable and does not replace the JIT compiler. The JVM still executes bytecode and continues JIT-compiling methods based on live activity. The cache helps shift part of preparable work from startup to the earlier cache-creation phase.

JDK 25 also introduced **JEP 515 — Ahead-of-Time Method Profiling**, a related improvement that makes method execution profiles from a previous run available earlier so the JIT warms up faster. This is a complementary AOT optimization; do not view the `.aot` file as a native executable containing all machine code of the application.

Do not confuse AOT cache with:

| Mechanism | Role |
| --- | --- |
| AOT cache | Stores pre-prepared classes and heap objects to improve HotSpot startup/warmup |
| CDS (Class Data Sharing) | Shares processed class data across JVM processes; AOT cache is the next step with additional artifacts |
| JIT compilation | Compiles bytecode to native code while the application runs, based on live profiles |
| GraalVM Native Image | Compiles the application into a standalone native executable; this is a different deployment model from HotSpot's AOT cache |

## 2. The three-phase workflow

Creating and using the cache has three logical phases:

1. **Training:** run the application with a representative workload. The JVM observes loaded classes, initialized objects, and application activity; data is written to an AOT configuration.
2. **Assembly:** the JVM uses training data to create the `.aot` AOT cache file.
3. **Production:** launch the application with `-XX:AOTCache` to load the cache and leverage the prepared artifacts.

```text
                    Training
     run application with representative workload
                       |
                       v
              AOT Configuration
                       |
                       v
                    Assembly
            create application.aot file
                       |
                       v
                   Production
        java -XX:AOTCache=application.aot ...
                       |
                       v
             Faster startup / warmup
```

Since JDK 25, `-XX:AOTCacheOutput` combines Training and Assembly into a single command. You do not have to manually name or manage the intermediate configuration file in typical cases.

## 3. Creating a cache with one `-XX:AOTCacheOutput` command

Suppose the application is packaged in `app.jar`, with main class `com.example.App`. Run training on the exact target JDK and environment:

```bash
java -XX:AOTCacheOutput=app.aot -cp app.jar com.example.App
```

Or if the JAR has `Main-Class` in its manifest:

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
```

`-XX:AOTCacheOutput=app.aot` instructs the JVM to create a cache at `app.aot`. With the default `-XX:AOTMode=auto`, the JVM automatically switches to `record` mode to perform training. When training ends, the JVM launches a second JVM process to perform Assembly and write the cache.

The command above means:

- The application actually executes during the training phase.
- The workload of this run determines which classes and objects go into the cache.
- When the application exits or recording is stopped, the JVM performs Assembly.
- The `app.aot` file is the output to carry over to the matching production environment.

`-XX:AOTCacheOutput` and `-XX:AOTCache` must not be used simultaneously in the same command. One option creates the cache; the other loads an existing cache.

`-XX` options belong to the HotSpot JVM, not a portable Java SE API for every JVM implementation. When using a JVM distribution other than HotSpot, check the vendor's documentation before adding these flags to launch scripts.

## 4. Training must simulate the production workload

Training is not merely launching the application and exiting immediately. Drive the application through the critical initialization paths and features that production normally uses:

- Initialize configuration, the dependency injection container, and shared services.
- Load classes used in common request flows.
- Create shared objects and reusable initialization data.
- Run smoke tests for critical business flows.
- If needed, use synthetic data or mock external dependencies to trigger the right code paths without depending on production systems.

Avoid running a heavy full test suite or loading classes unused in production just for training. Doing so can bloat the cache and reduce effectiveness. Too shallow a training run is also unhelpful: if an important initialization flow is not executed, the cache will lack artifacts to assist that flow.

For continuously running services, `-XX:AOTCacheOutput` keeps recording while the process remains alive. Recording can be ended using `HotSpotAOTCacheMXBean.endRecording()`; the method returns after the artifacts have finished writing. This MXBean is available starting in JDK 26 in module `jdk.management`. Control it from an external management tool when possible to avoid adding training-only logic inside the application itself.

Example accessing the MXBean from code if the application needs to proactively end recording:

```java
import java.lang.management.ManagementFactory;
import jdk.management.HotSpotAOTCacheMXBean;

HotSpotAOTCacheMXBean aotCache =
        ManagementFactory.getPlatformMXBean(HotSpotAOTCacheMXBean.class);

if (aotCache != null) {
    boolean ended = aotCache.endRecording();
    System.out.println("AOT recording ended: " + ended);
}
```

`endRecording()` does not start recording; recording must be enabled at launch via a JVM option such as `-XX:AOTCacheOutput`. The method returns `true` if recording was active and ended successfully, otherwise `false`.

## 5. Using the cache in production

After creating `app.aot`, launch the application with `-XX:AOTCache`:

```bash
java -XX:AOTCache=app.aot -cp app.jar com.example.App
```

With an executable JAR:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

When `-XX:AOTMode` is omitted, the default mode is `auto`. If the cache can be loaded, the JVM uses it; if the cache does not exist, is inaccessible, or is incompatible, the JVM continues running the application without using the cache. This is the appropriate choice for production because the cache is a performance optimization and should not become a mandatory condition for the application to start.

You can enable unified logging to observe cache loading:

```bash
java -XX:AOTCache=app.aot -Xlog:aot -cp app.jar com.example.App
```

If you need to inspect classpath and artifact usage closely:

```bash
java -XX:AOTCache=app.aot -Xlog:aot,class+path=info -cp app.jar com.example.App
```

Logs help determine whether the cache was accepted and help diagnose why the JVM skipped the cache.

## 6. `AOTMode` differences between JDK 26 and JDK 27

`-XX:AOTCacheOutput` automatically works with the default `auto` mode; no explicit `AOTMode` is required for normal workflows. If fine-grained control is needed, note the following differences:

| Mode | JDK 26 | JDK 27 | Role |
| --- | --- | --- | --- |
| `auto` | Available, default | Available, default | Automatically picks record/production depending on cache options; production can continue if cache fails to load |
| `off` | Available | Available | Does not use AOT cache |
| `record` | Available | Available | Runs the application to record training data |
| `create` | Available | Available | Performs Assembly only from AOT configuration; does not run the application |
| `on` | Available | Available, but is an alias for `required` and discouraged | Loads cache in fail-fast mode |
| `required` | Not yet available | Available | Requires cache to load successfully; JVM stops immediately on error |

In JDK 27, use `required` instead of `on` when fail-fast verification is needed. Do not use `required` in normal production if you want the application to still start when the cache is missing or incompatible. In production, prefer `auto`.

## 7. When should Training and Assembly be split into two commands?

The `-XX:AOTCacheOutput` command is very convenient, but executes both training and assembly within the same workflow. The JVM launches an extra process for Assembly; this process uses its own Java heap sized to match the training JVM's heap. Consequently, the total Java heap required at Assembly time can be roughly double the configured `-Xmx`, before counting metaspace, code cache, and native memory.

For example, if the training JVM uses `-Xmx2g`, the environment needs around 4 GB just for the two Java heaps during Assembly. In small containers, the one-step approach can run out of memory.

When resources are constrained, split the three phases manually:

```bash
# 1. Training: write observations to app.aotconfig
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp app.jar com.example.App

# 2. Assembly: create app.aot from recorded configuration
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar com.example.App

# 3. Production: use the cache
java -XX:AOTCache=app.aot -cp app.jar com.example.App
```

In the Assembly step, the application is not executed; the JVM reads `app.aotconfig` and writes artifacts into `app.aot`. The intermediate configuration file can be deleted after the cache is created and verified.

Splitting steps lets you run training in a lower-resource production-like environment, and then run Assembly on a machine with more RAM/CPU. The Assembly machine must still have the same JDK release, operating system, and compatible CPU architecture as where the cache will be loaded.

## 8. Compatibility conditions and cache lifecycle

An AOT cache is tied to a specific application. JDK documentation identifies the cache by:

- The application represented by `-classpath`, `-jar`, or `--module-path`.
- The JDK release used to create the cache.
- The operating system and CPU architecture.

If any of these factors change, regenerate the cache. In build/deploy pipelines, treat `.aot` as an artifact of the exact application version and platform, not a shared file across all releases.

To keep training and production consistent:

1. Use the same JDK release and same OS/CPU architecture.
2. Use the same application version and dependencies; if JARs or libraries change, regenerate the cache.
3. Preserve JAR timestamps between training and production during packaging/deployment.
4. Ensure the production classpath is compatible with the training classpath; production must include the JARs used during training.
5. For classpath, prefer an explicit list of JARs; avoid classpath directories, wildcards, or nested JARs in the cache workflow.
6. Use a training workload reflecting production initialization flows and features.
7. Avoid JVMTI agents or JVM options that transform classes in ways incompatible with the cache.

For Spring Boot applications packaged as executable/fat JARs with nested JARs, follow the framework's packaging guidance. Spring Boot recommends extracting the application into a deployment directory layout before AOT cache training, and then using that same extracted layout in production.

## 9. JDK 26: AOT cache works with any GC

Before JDK 26, the AOT cache's heap object storage and loading mechanism depended on object layout in the heap, making some optimizations incompatible with ZGC.

**JEP 516 — Ahead-of-Time Object Caching with Any GC** changes object loading to read from an intermediate format independent of the garbage collector. The JVM allocates and links objects in a layout suited to the active collector, rather than mapping a fixed heap format directly into memory.

As a result, starting in JDK 26, AOT cache can be used with any HotSpot-supported garbage collector, including ZGC. There is no need to create a different cache type or enable a ZGC-specific flag.

JEP 516 does not alter the `-XX:AOTCacheOutput` and `-XX:AOTCache` workflow; it extends cache object loading to other GCs. JDK 27 retains this capability.

## 10. Verifying the cache is actually used

After creating the cache, confirm the file exists and has a reasonable size. Then run production with logging:

```bash
java -XX:AOTCache=app.aot -Xlog:aot,class+path=info -cp app.jar com.example.App
```

When strict checking is needed during development or in a pipeline, use fail-fast:

```bash
# JDK 26
java -XX:AOTCache=app.aot -XX:AOTMode=on -Xlog:aot -cp app.jar com.example.App

# JDK 27
java -XX:AOTCache=app.aot -XX:AOTMode=required -Xlog:aot -cp app.jar com.example.App
```

Fail-fast mode stops the JVM if the cache cannot load. This catches incompatible configurations in CI or release checks; normal production should keep `auto` to prevent a broken cache from halting application startup.

After loading the cache successfully, still benchmark startup and warmup on a real workload. Having a `.aot` file does not prove every production class/object is in the cache or that startup will improve by a fixed percentage.

## 11. Reasons a cache is not used

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| JVM runs but does not use the cache | `auto` mode skips missing or incompatible caches | Enable `-Xlog:aot` to see the reason; check path and file read permissions |
| Cache is created but fails to load after deployment | Different JDK release, OS/CPU architecture, or application classpath | Regenerate the cache in the pipeline using the target JDK and deployment platform |
| Cache does not improve startup | Training did not traverse critical initialization paths | Expand the training workload with representative smoke tests |
| Cache becomes incompatible after library updates | JARs/dependencies or timestamps changed | Regenerate the cache after every application build/release |
| One-step creation hits OOM | Second Assembly JVM needs its own heap equal to the training JVM | Reduce training heap appropriately or split Training/Assembly into two commands |
| Some classes are not cached | Training did not load the classes or classpath is incompatible | Check class loading with `-Xlog:class+load`/JFR and redo training |
| Fail-fast mode prevents application from starting | Cache cannot load or JVM options are incompatible | Use `auto` for production; keep fail-fast only in checks |

## 12. Measuring benefits instead of relying only on the cache file

Compare the same application in two configurations:

- Baseline: run without `-XX:AOTCache`.
- AOT: run with `-XX:AOTCache=app.aot`.

Keep conditions identical: JDK, heap, GC, CPU, container limits, JVM options, and input data. Measure multiple times once the environment has stabilized and collect:

- Time from process start until the application is ready to accept requests.
- Time until the first request/operation completes.
- Warmup time until throughput and latency stabilize.
- RSS, native memory, and heap occupancy.
- Rate of successful cache loading across deployments.

AOT cache targets startup and warmup. If the workload is primarily bound by database, network, or business processing after warming up, long-term throughput gains may be small. Also avoid comparing a cold start to a warm start without controlling the OS page cache and other runtime conditions.

## Takeaways

- AOT cache was introduced in JDK 24; JDK 25/JEP 514 added single-command creation with `-XX:AOTCacheOutput`.
- `-XX:AOTCacheOutput=app.aot` performs Training and automatically runs Assembly when recording ends.
- Use `-XX:AOTCache=app.aot` on production runs; default `auto` allows the JVM to continue without the cache if incompatible.
- One-step creation spawns an Assembly JVM with its own heap; budget roughly twice `-Xmx` during that phase.
- The cache is tied to the application/classpath, JDK release, OS, and CPU architecture; regenerate after builds or JDK upgrades.
- Training requires a representative workload and a classpath compatible with production.
- JDK 26/JEP 516 allows loading heap objects from the AOT cache with any GC, including ZGC.
- Use `-Xlog:aot` for diagnostics and benchmarks to verify real gains.
- JDK 27 uses `required` for fail-fast mode; `on` is only a legacy alias. Normal production should use `auto`.

## References

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — AOT cache design and the training/assembly/production workflow.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — creating an AOT cache in one command with `-XX:AOTCacheOutput`.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — improving warmup with method profile data from prior runs.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — supporting object caching with any garbage collector from JDK 26.
- [The `java` Command, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html) — `-XX:AOTCacheOutput`, `-XX:AOTCache`, `AOTMode`, logging, and compatibility conditions.
- [The `java` Command, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `required` mode, `on` alias, and current auto behavior.
- [HotSpotAOTCacheMXBean, Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html) — ending recording via `endRecording()`.
- [JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html) — confirms JEP 516 and AOT object cache capability with ZGC.
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations, Inside.java](https://inside.java/2026/01/09/run-aot-cache/) — single-step example, training conditions, memory costs, and how to verify the cache.
- [Spring Boot AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html) — guide for using AOT cache with extracted executable JARs.
