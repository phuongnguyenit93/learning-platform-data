# Using a cache with -XX:AOTCache

> **Update milestone: 27-11-2026.** AOT Cache was introduced in JDK 24 (JEP 483), streamlined in creation in JDK 25 (JEP 514), extended with method profiling in JDK 25 (JEP 515), and gained object caching with any garbage collector in JDK 26 (JEP 516). In JDK 27, the `-XX:AOTCache`, `-XX:AOTCacheOutput`, and `-XX:AOTMode` flags remain the official way to create and use the cache. This is a HotSpot runtime feature, not a Preview or Incubator feature.

## 1. What problem does AOT Cache solve?

When starting a Java application, the JVM normally has to perform a lot of work before the application can process its first request:

- Locate and read classes from JARs or modules.
- Parse bytecode and build internal representations of classes.
- Load, link, and initialize required classes.
- Create foundational objects and runtime structures.
- Collect profiles during execution so the JIT identifies hot methods and optimizes code.

This work can repeat on every startup. For CLIs, serverless functions, short-lived jobs, or services frequently scaling from zero, startup and warm-up time directly affect time to first request and time to steady-state throughput.

**Ahead-of-Time Cache (AOT Cache)** saves reusable optimization results from a training run. When the application starts next time with a compatible cache, the JVM can load cached classes and objects while using the collected profile data so the JIT starts optimizing earlier.

AOT Cache targets two goals:

| Goal | Meaning |
|---|---|
| Startup | Shortens the time from launching the JVM until the application is ready to process work. |
| Warm-up | Gives the JIT profiles from a previous run to identify hot methods sooner, reducing time to steady performance. |

AOT Cache does not turn a Java application into a native executable. The JVM still runs bytecode, still supports dynamic class loading, still executes the JIT, and can continue optimizing at runtime. The cache only shifts part of preparable work into the earlier cache-creation phase.

## 2. What does AOT Cache contain?

AOT Cache is HotSpot's container for pre-generated artifacts. Across JDK releases:

- JDK 24 (JEP 483) introduced the AOT cache for class loading and linking, plus archiving heap objects.
- JDK 25 (JEP 515) added method execution profiles so the JIT has data on hot methods right from startup.
- JDK 26 (JEP 516) improved heap object storage and loading so AOT object caching works with any garbage collector, including ZGC.
- JDK 27 continues using the current AOT Cache flags and adds the clearer alias `-XX:AOTMode=required` for mandatory cache-loading mode.

Do not view AOT Cache as a file containing all native machine code of the application. Method profiling supplies data to the JIT; the JIT still decides and compiles native code at runtime.

## 3. Three phases of AOT Cache

The full workflow consists of three phases:

~~~mermaid
flowchart LR
    A["Training<br/>Run representative workload"] --> B["AOT Configuration<br/>app.aotconfig"]
    B --> C["Assembly<br/>Create AOT Cache"]
    C --> D["AOT Cache<br/>app.aot"]
    D --> E["Production<br/>Run application with cache"]
~~~

| Phase | What the JVM does | Artifact |
|---|---|---|
| Training | Runs the application with a representative workload, recording classes, objects, and eligible profile data. | AOT Configuration (`.aotconfig`). |
| Assembly | Reads configuration, builds reusable artifacts, and writes the cache. | AOT Cache (`.aot`). |
| Production | Launches the application and loads a compatible cache. | Cache is read, not re-trained. |

Training needs to run processing paths meaningful to production. If it only runs the main method and exits without traversing important business flows, the cache may miss needed classes or profiles.

## 4. Quick cache creation with -XX:AOTCacheOutput

Since JDK 25, JEP 514 simplifies the common task: training and assembly can be run in one command via `-XX:AOTCacheOutput`.

Suppose the application is packaged in `app.jar`:

~~~text
java -XX:AOTCacheOutput=app.aot -jar app.jar
~~~

During this run:

1. The JVM runs the application in training mode.
2. The JVM collects information while the application operates.
3. When the application exits, the JVM automatically performs assembly using a second JVM process.
4. The `app.aot` file is created for use on subsequent runs.

Then launch the application with the cache:

~~~text
java -XX:AOTCache=app.aot -jar app.jar
~~~

This is a good way to begin experimenting because it requires only two commands.

### 4.1. Training must run a sufficient workload

If the application is a web service, training should include steps similar to production startup:

- Initialize the framework and dependency injection.
- Register routes/controllers.
- Establish connections or initialize clients appropriately for the training environment.
- Run a number of requests representative of common flows.
- Execute important initialization branches needed by production.

Avoid running a full stress test or overly broad test suite if they only load many unnecessary classes. The more unused items a cache holds, the more time and memory creating and loading the cache can cost.

Do not build a cache from a run cut artificially short just so the JVM exits fast. Cache quality depends on how representative the training workload is.

### 4.2. Resource note when using AOTCacheOutput

The single-command approach can launch an additional JVM process for assembly. The assembly process uses its own heap configured similarly to the training process. Consequently, in RAM-constrained environments, total memory demand during cache creation can approach double the heap configured for one process.

For instance, if training runs with `-Xmx2g`, creating the cache can need around an extra 2 GB of heap for the assembly JVM, in addition to other memory regions of both processes.

If the build machine is small or the container has a tight memory limit, consider splitting training and assembly into three phases so assembly can run on a machine with more RAM/CPU.

## 5. Creating a cache in three separate phases

When independent control over training and assembly is needed, use `-XX:AOTConfiguration` and `-XX:AOTMode`.

### 5.1. Training phase

~~~text
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
~~~

The JVM runs the application and writes training data to `app.aotconfig`. This is a configuration file, not yet the cache used for production.

If training with a classpath and main class:

~~~text
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -cp app.jar com.example.Main
~~~

### 5.2. Assembly phase

~~~text
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -cp app.jar
~~~

The JVM reads training data in `app.aotconfig` and creates `app.aot`. In this phase the application is not executed like a production run; the JVM performs only assembly work.

In `create` mode, `-XX:AOTCache=app.aot` specifies the output cache file.

### 5.3. Production phase

~~~text
java -XX:AOTCache=app.aot -jar app.jar
~~~

The JVM loads the cache if it is compatible with the application, JDK, platform, and active runtime options.

Three separate phases are suitable when:

- Training needs to run in a production-like environment.
- Assembly needs more CPU or RAM than the training environment.
- You want to store the AOT Configuration to inspect, manage, or regenerate the cache.
- You want to separate artifact building from running the application.

## 6. Meaning of AOT flags

Main flags in JDK 27:

| Flag | Function |
|---|---|
| `-XX:AOTCache=cachefile` | Reads the cache in production; in `create` mode, this is also the output cache path. |
| `-XX:AOTCacheOutput=cachefile` | Specifies the cache to create; in default `auto` mode, triggers automatic training and assembly. |
| `-XX:AOTConfiguration=configfile` | Specifies the training configuration file to write or read. |
| `-XX:AOTMode=mode` | Selects operating mode: `auto`, `off`, `record`, `create`, `required`, or alias `on`. |
| `-XX:+AOTClassLinking` | Enables advanced class-linking optimizations when creating the cache; may add runtime compatibility constraints. |
| `-XX:+AOTStreamableObjects` | Requests the GC-agnostic streamable object format in situations needing this option. |
| `-Xlog:aot` | Displays diagnostic information about using or rejecting the AOT Cache. |

Common file extensions:

- AOT Cache: `.aot`
- AOT Configuration: `.aotconfig`

Do not use `-XX:AOTCache` and `-XX:AOTCacheOutput` simultaneously on the same command line. They are mutually exclusive options.

## 7. Understanding AOTMode modes

JDK 27 has the following modes:

| Mode | Behavior |
|---|---|
| `auto` | Default. Automatically selects training, production, or AOT off depending on cache flags. |
| `off` | Does not use AOT Cache; other AOT options are ignored. |
| `record` | Runs training and writes AOT Configuration. Can be combined with AOTCacheOutput to automatically perform assembly afterward. |
| `create` | Reads AOT Configuration and creates AOT Cache; does not run the application. |
| `required` | Requires loading the AOT Cache; if it cannot be loaded, the JVM reports an error and exits. |
| `on` | Alias for `required` in JDK 27; should not be used in new configurations. |

### 7.1. How auto mode chooses

If `-XX:AOTMode` is omitted, the JVM uses `auto`:

| Condition | Mode chosen by JVM | Result |
|---|---|---|
| `-XX:AOTCacheOutput=...` is present | `record` | Training; then assembly. |
| No AOTCacheOutput, but a loadable cache is present | `required` | Runs production with the cache. |
| No loadable cache is present | `off` | Runs the application normally, without using a cache. |

In production, `auto` is usually the safe choice. If the cache is incompatible or cannot be loaded, the JVM can continue running the application without using the cache.

### 7.2. When is required mode used?

`required` forces the JVM to load the cache. If the cache is missing, the wrong version, or incompatible with runtime options, the JVM reports an error and stops launching.

Use this mode in CI or staging to confirm the cache is genuinely used:

~~~text
java -XX:AOTCache=app.aot -XX:AOTMode=required -jar app.jar
~~~

In JDK 27, `on` is a legacy alias for `required`; prefer `required` in new configurations because `on` may be deprecated and removed in a future release.

Do not force `required` in production if the deployment environment can inject JVM options or agents outside the application team's control. In that case the cache may fail to load and the application will not start.

## 8. Conditions for reusing an AOT Cache

An AOT Cache is not a shared cache for every Java application. Under JDK 27, a cache is tied to the combination of:

1. A specific application, identified via classpath, JAR, or module path.
2. A specific JDK release.
3. A specific operating system and CPU architecture.

When any of these factors change, the cache must be regenerated.

### 8.1. Keeping training and production environments consistent

Important principles:

- Training and production use the same JDK release.
- Training and production use the same OS and CPU architecture.
- Preserve JAR timestamps across build/deploy if the workflow relies on them.
- Use an explicit list of JARs as the classpath; avoid directories, wildcards, and nested JARs in the training classpath.
- The production classpath must be compatible with the training classpath; the production classpath may be a superset of the training classpath per AOT Cache rules.
- Keep JAR order and module options consistent.
- Do not use JVMTI agents that alter the class loader search path via `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch`.
- The training workload must closely match application behavior in production.

A code change, dependency change, or JDK upgrade can invalidate an old cache. Build pipelines should regenerate the cache alongside the application artifact rather than carrying a cache across unrelated versions.

### 8.2. Example compatibility matrix

| Training | Production | Should the cache be reused? |
|---|---|---|
| JDK 27, Linux x64, app build A | JDK 27, Linux x64, same app build A | Yes, if classpath and JVM option conditions match. |
| JDK 27, Linux x64 | JDK 27, Windows x64 | No; different OS. |
| JDK 27, Linux x64 | JDK 27, Linux ARM64 | No; different CPU architecture. |
| JDK 26, Linux x64 | JDK 27, Linux x64 | No; different JDK release. |
| app build A | app build B with changed classes/dependencies | Regenerate the cache. |
| Training classpath A | Production classpath is superset of A | May be compatible if remaining conditions are satisfied. |
| Training has `--add-modules X` | Production uses `--add-modules Y` | Cache may be unusable due to differing module options. |

## 9. JEP 516: AOT object caching with any GC

Before JDK 26, certain AOT optimizations requiring archived heap objects did not work with ZGC. The previous object storage method depended on memory-mapping object data into the heap according to a specific garbage collector's layout. Different GCs represent object references and layouts differently and therefore could not share a single mapping format.

JEP 516 adds a GC-agnostic object format and a sequential background object-loading mechanism. As a result, AOT object caching can be used with any garbage collector, including:

- G1
- Serial
- Parallel
- ZGC
- Shenandoah (if available in the JDK distribution)

The two object cache types have trade-offs:

| Object cache type | Characteristics |
|---|---|
| GC-specific / mappable | Can start very fast when cache data is already in the filesystem cache; depends on compatible GC layout and configuration. |
| GC-agnostic / streamable | Loads and materializes objects independently of GC layout; useful when supporting different GCs or reducing disk latency impact on cold start, though it may use extra CPU for streaming/materialization. |

The JVM can choose the suitable method based on the environment and training data. `-XX:+AOTStreamableObjects` is an advanced option to request the streamable format when explicit control over this choice is needed. There is no need to add that flag for every application.

Since JDK 26, there is no longer a reason to avoid ZGC just to use AOT object caching. Benchmark on the actual production GC because object loading mode and CPU/I/O costs can differ.

## 10. What changed across JDK 24, 25, 26, and 27?

| JDK | AOT improvement | Practical implication |
|---|---|---|
| JDK 24 — JEP 483 | AOT Class Loading & Linking | Introduces AOT Cache, the training/assembly/production workflow, and class/heap object caching. |
| JDK 25 — JEP 514 | AOT Command-Line Ergonomics | Allows common cache creation with a single `-XX:AOTCacheOutput` command. |
| JDK 25 — JEP 515 | AOT Method Profiling | Brings method execution profiles into the cache so the JIT optimizes earlier at startup. |
| JDK 26 — JEP 516 | AOT Object Caching with Any GC | Extends AOT object caching to any GC, including ZGC, via a GC-agnostic format. |
| JDK 27 | Retains AOT Cache flags; adds `required` alias for `on` | Use `-XX:AOTMode=required` instead of `on` in new configurations. |

These changes build on one another. When creating a cache with JDK 27, you receive the improvements integrated from prior releases, provided the cache is created and used with compatible environments.

## 11. Diagnosing when the cache is not used

### 11.1. Enabling AOT logging

Add:

~~~text
-Xlog:aot
~~~

Example:

~~~text
java -XX:AOTCache=app.aot -Xlog:aot -jar app.jar
~~~

The log can indicate whether the cache was opened or rejected, along with reasons such as:

- Cache file not found.
- Application mismatch with the cache.
- Different JDK release or platform.
- Incompatible JVM options.
- Module options differ between training and production.
- Incomplete or unreadable cache.

### 11.2. Using required for fail-fast checks

~~~text
java -XX:AOTCache=app.aot -XX:AOTMode=required -Xlog:aot -jar app.jar
~~~

If the cache cannot be loaded, the JVM reports an error instead of silently running without the cache. This is useful in CI or staging.

After confirming the cache is valid, production can use the default `auto` so the application still starts if the cache hits unexpected issues.

### 11.3. Inspecting class loading

You can combine:

~~~text
-Xlog:aot,class+load=info
~~~

Class-loading logs help show which classes are loaded from the shared archive source and which are still loaded normally. This is useful extra data when verifying whether the cache covers the intended startup path.

### 11.4. Common causes

| Symptom | Possible cause | Resolution |
|---|---|---|
| JVM runs but shows no benefit | `auto` mode fell back to off. | Enable `-Xlog:aot` or try `required` in staging. |
| Cache fails to load on another machine | Different JDK, OS, or CPU architecture. | Build the cache on the target platform. |
| Cache not used after updating JARs | App build/dependencies changed. | Regenerate the cache after each appropriate build. |
| Cache incompatible with modules | `--add-modules` or module options differ from training. | Synchronize module options. |
| Cache fails when agent is enabled | Agent uses JVMTI class-loader search hooks or modifies classes. | Check the agent and compatibility with AOT Cache. |
| Training cache has little effect | Workload failed to load needed classes or hit hot methods. | Add representative paths, avoid overly broad tests. |
| Cache creation runs out of RAM | `AOTCacheOutput` spawns a second assembly JVM. | Separate training/assembly or increase build resources. |

## 12. Designing an AOT Cache workflow for CI/CD

A suitable workflow for a service application:

~~~mermaid
flowchart TD
    A["Build application JARs"] --> B["Run representative training"]
    B --> C["Create AOT cache"]
    C --> D["Validate with AOTMode=required"]
    D --> E{"Cache loads successfully?"}
    E -->|Yes| F["Package app + app.aot"]
    E -->|No| G["Inspect -Xlog:aot and fix compatibility"]
    G --> C
    F --> H["Deploy with -XX:AOTCache=app.aot"]
    H --> I["Measure startup, warm-up and memory"]
~~~

Steps to include in the pipeline:

1. Build the application and dependencies.
2. Run a production-like training workload.
3. Create the AOT Cache with `AOTCacheOutput` or the three phases.
4. Confirm the cache exists and has a reasonable size.
5. Run a smoke test with `AOTMode=required`.
6. Package the AOT Cache with the exact matching application version and target JDK.
7. Deploy using `-XX:AOTCache=...`.
8. Measure startup, warm-up, and resources after deployment.

An AOT Cache is an artifact tied to a specific build and runtime. Version or store the cache by build ID, JDK release, and platform. Do not share a single cache file across multiple application versions or machine architectures.

## 13. Measuring AOT Cache effectiveness

AOT Cache can reduce startup and warm-up, though it does not guarantee every application improves equally.

Measure at least four groups:

| Metric | Meaning |
|---|---|
| Time to first useful work | Time from launch until the application completes its first useful task. |
| Time to readiness | Time until the service is ready to accept requests. |
| Time to steady-state throughput | Time to reach steady throughput after JIT warm-up. |
| CPU, RSS, and memory footprint | CPU cost, resident memory, and resources during startup. |

Compare three configurations:

1. Normal run, without AOT Cache.
2. Run with AOT Cache.
3. Run with AOT Cache and the real production GC, especially if the application uses ZGC.

Benchmark conditions:

- Same JDK release, OS, CPU, and heap settings.
- Same application build and dependencies.
- Same startup workload.
- Separate cold start from warm start; the filesystem cache can affect cache read time.
- Run multiple iterations and report median/p95 where appropriate.
- Measure cache build time and resource cost in the build pipeline as well.
- Do not measure only how fast `main()` exits; measure when the service is truly ready.

AOT Cache shifts part of the work from runtime to training/assembly. When an application is deployed and restarted repeatedly, the cost of creating the cache is amortized across many launches. For long-running applications with infrequent restarts, startup gains may be less significant.

## 14. Practice exercises

Using JDK 27 and a test JAR application:

1. Run the application normally and record startup time until ready.
2. Create a cache with `-XX:AOTCacheOutput=app.aot`.
3. Verify the `.aot` file created after the training application exits.
4. Re-run with `-XX:AOTCache=app.aot`.
5. Enable `-Xlog:aot` and confirm the cache loads.
6. Run with `-XX:AOTMode=required` to test fail-fast.
7. Create a cache in three phases using `app.aotconfig`.
8. Compare RAM cost between the one-command and three-phase approaches.
9. Train with a workload that skips secondary features; then add a representative workload and compare startup/warm-up.
10. Test using the cache with G1 and ZGC on JDK 26/27; note differences.
11. Try changing the JDK release or dependencies to observe cache compatibility.
12. Integrate cache creation into CI and tie the cache to the application build ID.

Recording table:

| Test | JDK | Cache | GC | Startup | Readiness | Warm-up | Notes |
|---|---|---|---|---:|---:|---:|---|
| Baseline | 27 | No | G1 | | | | |
| Production cache | 27 | Yes | G1 | | | | |
| ZGC cache | 27 | Yes | ZGC | | | | |
| Required validation | 27 | Yes | G1 | | | | |

## 15. Pre-deployment checklist

- [ ] Cache created from the exact application build and dependencies.
- [ ] Training workload represents the startup path and production business logic.
- [ ] Training and production use the same JDK release, OS, and CPU architecture.
- [ ] Classpath/module path and module options are compatible.
- [ ] JAR timestamps are preserved per the packaging process.
- [ ] Cache is regenerated when the application, dependencies, or JDK change.
- [ ] Cache verified with `-XX:AOTMode=required` in CI/staging.
- [ ] Production has an appropriate fallback strategy; `auto` is usually safer than `required`.
- [ ] `-Xlog:aot` enabled when diagnostics are needed.
- [ ] RAM required for the assembly JVM accounted for when using `AOTCacheOutput`.
- [ ] Benchmarked on the actual GC and target platform.
- [ ] Cache versioned and deployed with the corresponding application artifact.

## Official references

- [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514)
- [JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
- [JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
- [The java Command — Java SE 27, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [JDK 26 Release Notes — AOT Object Caching with Any GC](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Release Notes — AOTMode required alias](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations — Inside Java](https://inside.java/2026/01/09/run-aot-cache/)
- [Performance Improvements in JDK 26 — Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
