# Measuring startup, warmup, cache size, and fallback behavior when the cache is unusable

## 1. Purpose and current status

AOT cache (Ahead-of-Time Cache) is a HotSpot JVM feature that shifts part of the work typically repeated on every startup into an earlier preparation phase. The JVM can save loaded/linked class information, selected JDK heap objects, and method profiling data so subsequent runs start faster and reach steady performance earlier.

AOT cache evolved across multiple releases:

| JDK | JEP | Change |
|---|---|---|
| JDK 24 | JEP 483 — Ahead-of-Time Class Loading & Linking | Introduces AOT cache and the training, assembly, production workflow |
| JDK 25 | JEP 514 — Ahead-of-Time Command-Line Ergonomics | Simplifies cache creation via `-XX:AOTCacheOutput` |
| JDK 25 | JEP 515 — Ahead-of-Time Method Profiling | Saves method execution profiles from the training run so the JIT has optimization data earlier |
| JDK 26 | JEP 516 — Ahead-of-Time Object Caching with Any GC | Adds a GC-independent object cache format, allowing use with ZGC as well |
| JDK 27 | Retains current AOT cache | Preserves the JDK 25/26 workflow and `AOTMode` policy |

As of 27/11/2026, JDK 27 is the newer shipped feature release. AOT cache is a HotSpot feature configured via `-XX` JVM options, not a Java language preview or incubator API. Neither `--enable-preview` nor `--add-modules` is needed to use it.

`-XX:AOT...` options are HotSpot implementation options, not a Java SE interface guaranteed across all JVM vendors. Check documentation for the actual runtime before adding them to deployment scripts.

AOT cache is not a snapshot of the entire application heap and is not a native executable. JDK 25 adds method profiles to the cache so the JIT can begin optimizing based on observed behavior. The JIT still compiles, collects new data, and adapts code while the application runs.

This lesson explains how to measure startup/warmup, create a cache using a representative workload, track cache size, and pick safe behavior when the cache is missing or incompatible.

## 2. What work does AOT cache address?

### 2.1. Repeated work on every startup

When starting a Java application, the JVM normally must:

1. Locate and read classes from JARs or modules.
2. Parse, verify, load, and link classes.
3. Initialize internal structures and foundational objects.
4. Execute methods to collect profiles such as call frequency, taken branches, and observed object types.
5. Rely on profiles for the JIT to compile hot methods into optimized machine code.

These steps create two periods to distinguish:

- **Startup time:** time from process start until the application is ready to accept meaningful work.
- **Warmup time:** time from when the application is ready until throughput/latency reaches a steady state near peak performance.

AOT cache shifts part of class loading/linking and method-profile collection to the training run. When production starts, the JVM can reuse the prepared data.

### 2.2. What AOT cache stores and does not store

| Content | Role |
|---|---|
| Loaded and linked classes | Reduces part of repeated load/link work |
| Selected JDK heap objects | For example, `Class` objects along with referenced `String`s or byte arrays |
| Method execution profiles | Gives the JIT behavioral data from the training run earlier |
| Entire application business state | Not a goal of AOT cache |
| User sessions, database data, or in-flight requests | Not treated as a restorable snapshot |
| Native executable replacing the JVM | Not how AOT cache works |

Do not confuse AOT cache with GraalVM Native Image. The application still runs on the HotSpot JVM and keeps the dynamic Java model. Dynamically loaded classes or untrained code paths can still be handled normally by the JVM at runtime.

### 2.3. AOT cache complements CDS

Class Data Sharing (CDS) stores class metadata in an optimized format for JVM reuse. AOT cache extends that approach by additionally storing data needed for class linking, archived heap objects, and method profiles.

| Mechanism | Primary benefit |
|---|---|
| CDS archive | Reuses class metadata, reducing part of class-loading cost |
| AOT cache | Reuses class/heap artifacts and method profiles to improve both startup and warmup |
| JIT runtime | Continues compiling and optimizing based on live behavior while the application runs |
| Native Image | Compiles the application under a different deployment model; not HotSpot's AOT cache |

Usually, evaluate AOT cache on the current JDK before building a separate manual CDS workflow. Do not disable default CDS solely to test AOT cache without a specific reason.

## 3. Three-phase workflow: Training, Assembly, Production

AOT cache has three logical phases:

~~~mermaid
flowchart LR
    T["Training run<br/>Run representative workload"] --> C["AOT configuration<br/>Save observations and profiles"]
    C --> A["Assembly<br/>Create .aot file"]
    A --> P["Production run<br/>Load cache and run application"]
    P --> M["Measure startup, warmup, latency"]
~~~

### 3.1. Training

The JVM runs the application with a representative workload and records:

- Loaded and linked classes.
- Common startup paths.
- Frequently called methods and their execution profiles.
- JDK object data eligible for storage in the AOT cache.

The training run must resemble production in behavior. If it simply starts the application and exits immediately, the cache can assist class loading yet lack enough profiles for hot processing paths.

### 3.2. Assembly

The JVM reads the AOT configuration file and creates the `.aot` cache file. This phase does not run application logic. It is an artifact-preparation step for packaging into a deployment image or bundle.

### 3.3. Production

The production run loads the `.aot` file and continues running the application normally. If the cache is valid, the JVM can reuse the data. If the cache is unusable and mode is `auto`, the application continues running without benefiting from the cache.

## 4. Single-command cache creation with AOTCacheOutput

Since JDK 25, JEP 514 simplifies the workflow with `-XX:AOTCacheOutput`. With JDK 27, the default `AOTMode=auto` recognizes this option and performs both training and assembly.

Example with an application packaged in a JAR:

~~~bash
java -XX:AOTCacheOutput=build/app.aot -cp build/app.jar com.example.Main
~~~

When the application exits normally, the JVM finishes creating the cache at `build/app.aot`. Production run:

~~~bash
java -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

You can specify `AOTMode=auto` explicitly to make intent clear:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

Do not set both `-XX:AOTCache` and `-XX:AOTCacheOutput` in the same invocation; these two options are mutually exclusive.

### 4.1. When to use the single-command workflow?

Suitable when:

- The application can run training and then exit normally.
- The build agent has sufficient CPU and memory to run training and assembly.
- The training workload can be supplied via arguments or a deployment script.
- You want a simple cache-creation workflow in CI.

Note: after training, the JVM spawns a second JVM process to assemble the cache. The second process uses its own heap sized to match the training run's heap configuration. Therefore, the cache-creation environment may need nearly double the configured heap, plus native memory and OS resources.

For example, if training uses `-Xmx2g`, the build container should budget roughly 4 GB of heap for the two JVMs during assembly, excluding off-heap memory. On small build agents, the single-command workflow can hit OOM or be killed by the container runtime.

## 5. Three-step cache creation for resource control

For long-running server applications or memory-constrained build agents, you can separate training and assembly.

### 5.1. Step 1: Training and writing configuration

~~~bash
java -XX:AOTMode=record -XX:AOTConfiguration=build/app.aotconfig -cp build/app.jar com.example.Main
~~~

The application runs the training workload. When the process exits normally, the JVM finalizes `app.aotconfig`.

### 5.2. Step 2: Assembly on a suitable build machine

~~~bash
java -XX:AOTMode=create -XX:AOTConfiguration=build/app.aotconfig -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

In `create` mode, the JVM reads the configuration file and produces the cache. Application logic does not execute during assembly.

Assembly can run on a machine with more CPU/RAM than the training machine. However, the resulting cache must still target the exact JDK release, OS, and CPU architecture of production.

### 5.3. Step 3: Production

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

Use the same JDK release, platform, and classpath matching the created cache.

### 5.4. Why separate into three steps?

| Condition | Single command `AOTCacheOutput` | Three steps |
|---|---|---|
| CI has ample memory | Simple, suitable | May involve extra steps |
| Small build container | May run out of memory when assembly spawns a second JVM | Can train in a production-like environment, assemble on a larger machine |
| Long-lived server training | Needs handling shutdown and assembly after exit | Can decouple training from assembly |
| Want to retain `.aotconfig` for inspection | Can let JVM use a temp file | Explicitly saves and reuses configuration |

Do not reuse an old training configuration after changing the application or dependencies without re-evaluating its validity. When a build changes, regenerate both training and the cache from the new artifact.

## 6. Designing a valuable training workload

### 6.1. Training needs to represent production

AOT cache is effective when the training run loads the classes and exercises the processing paths that production genuinely uses.

Example key flows of an API service:

- Starting Spring/`ApplicationContext`.
- Reading configuration and creating beans.
- Authenticating requests.
- Reading data from the database.
- Serializing/deserializing JSON.
- Calling backing services.
- Handling the most frequently called endpoints.

If training calls only a health-check endpoint, profiles may omit hot business methods. When production receives real traffic, the JIT still has to collect data and warm up those code paths.

### 6.2. Avoid bloating the cache with unrelated workloads

Do not use an entire heavy test suite as default training. Test frameworks, mocking libraries, and tests rarely executed in production can increase the number of classes and data written to the cache without improving real processing paths.

A sound approach:

1. Start the application with production-like configuration.
2. Run smoke tests for startup paths and key endpoints.
3. Send a volume of requests representative of typical traffic.
4. Cover critical branches impacting latency/throughput.
5. End training gracefully so the JVM writes the data.

External services can be mocked during training to avoid side effects, provided mocks keep call paths inside the application close to production. Do not load huge numbers of classes solely to increase coverage if those classes are unused at deployment.

### 6.3. Using safe production-like data

Do not train directly on live data if doing so could send emails, create transactions, update databases, or cause side effects. Use staging, synthetic data, and controlled mocks of external services.

The goal is reproducing code paths and load structure, not copying business data or user state into the cache.

## 7. Measuring startup and warmup properly

Do not conclude AOT cache is beneficial solely because logs show the cache loaded. Measure time until the application is ready and time until it reaches steady performance.

### 7.1. Metrics to separate

| Metric | Practical definition |
|---|---|
| Process startup | From when the launcher creates the JVM process until the application starts |
| Ready time | From process start until the health/readiness check succeeds |
| First useful request | When the first business request completes |
| Warmup time | Time from ready until throughput/latency enters the steady zone |
| Peak/steady throughput | Requests/transactions completed per second after warmup |
| p50/p95/p99 latency | Request latency percentiles once the system has stabilized |
| CPU and memory | CPU during startup/warmup, RSS, heap, and native memory |
| Cache size | Size of the `.aot` file on disk |

For servers, the time from `main()` to `System.out.println("Started")` does not necessarily equal application readiness. Use the health endpoint or the readiness signal used by the orchestrator.

### 7.2. Designing cached vs. uncached measurements

Run both configurations on the same JDK, hardware, classpath, JVM options, and workload:

Without AOT cache:

~~~bash
java -XX:AOTMode=off -cp build/app.jar com.example.Main
~~~

With AOT cache:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

Run multiple iterations and compare medians along with p95/p99 if sample count is large enough. Do not draw conclusions from a single startup run.

### 7.3. Distinguishing cold start and warm start

- **Cold start:** the cache file or data is not yet in the filesystem page cache; reading from storage may add latency.
- **Warm start:** the cache file was read previously by the OS or remains in the page cache; memory-mapped objects can be accessed very quickly.

Cold and warm results can differ markedly. When benchmarking, document how the page cache was prepared and do not compare a single cold start against multiple warm starts.

On JDK 26+, the AOT cache has a GC-specific object format that can memory-map directly; the GC-agnostic/streamable format can read and materialize objects in the background. The streamable format can hide disk latency better on cold starts, yet uses CPU to stream and create objects. Measure both cold and warm starts on real storage.

### 7.4. Measuring warmup under steady load

Use a load generator to apply load in fixed time intervals. Record throughput and latency per interval, for example:

~~~text
Time after readiness   | Throughput | p95 latency
0-10 seconds           | ...        | ...
10-20 seconds          | ...        | ...
20-30 seconds          | ...        | ...
30-60 seconds          | ...        | ...
60-120 seconds         | ...        | ...
~~~

Warmup is considered near steady state when throughput and latency stop changing significantly between consecutive intervals under identical load conditions. Do not use the moment CPU hits 100% or when the first request succeeds as representative of peak performance.

### 7.5. Controlling confounding variables

Keep consistent:

- Same JDK vendor, feature release, and build.
- Same OS, CPU architecture, CPU quota, and memory limit.
- Same `-Xms`, `-Xmx`, collector, and JVM options.
- Same artifact, dependencies, and classpath order.
- Same application configuration, data, and concurrent request count.
- Same filesystem page cache state when measuring cold/warm.
- Same definitions for readiness and warmup duration.

Measure both CPU and memory. A cache can reduce load/link work, yet streaming objects may use extra CPU at startup. A configuration that speeds up startup at the expense of an excessive CPU spike may not suit containers with tight CPU quotas.

## 8. Measuring size and managing cache artifacts

### 8.1. Cache size has no single fixed number

The size of `.aot` depends on:

- Number of classes loaded and linked during training.
- JDK objects eligible to be saved.
- Quantity and content of method profiles.
- Runtime configuration and object cache format.
- Degree to which training covers real startup and processing paths.

There is no standard target size applicable to every application. A larger cache is not necessarily better; it may reflect training loading too many unnecessary classes.

### 8.2. Measuring the cache file on Windows

After creating the cache:

~~~powershell
Get-Item .\build\app.aot | Select-Object FullName, Length, LastWriteTime
~~~

Convert bytes to MiB for easier tracking:

~~~powershell
$item = Get-Item .\build\app.aot
[math]::Round($item.Length / 1MB, 2)
~~~

You can also measure cache-creation time and build-agent resources:

- Training run duration.
- Assembly duration.
- Peak RSS of the two JVMs in the single-command workflow.
- CPU time during assembly.
- `.aotconfig` size if using the three-step workflow.
- `.aot` size packaged into the image/artifact.

### 8.3. File size does not equal added heap

Do not add the entire `.aot` file size onto the heap as if the cache were an application object graph loaded wholly into the heap.

The GC-specific format can memory-map archived objects. The streamable format needs to allocate objects in a GC-compatible way. Class archive regions, mapped pages, page cache, and runtime heap use memory differently.

To evaluate memory footprint, measure together:

- Cache file size.
- Process RSS.
- Committed/used heap.
- Native memory.
- Container memory.
- Page faults and CPU at startup if supported by OS tooling.

### 8.4. Managing caches per build

Caches must be versioned alongside application artifacts. An easy-to-manage layout:

~~~text
artifacts/
  service-1.4.2/
    service.jar
    service.aot
  service-1.4.3/
    service.jar
    service.aot
~~~

Do not overwrite a cache currently used by a production process. Create a new cache in the pipeline, validate it, and switch deployment versions atomically. Keep old caches alongside old artifacts so both can be rolled back together as a pair.

## 9. Compatibility conditions between training and production

An AOT cache is not a file you can arbitrarily carry from one machine to another.

Key conditions:

| Factor | Requirement |
|---|---|
| Application | Same application artifact and corresponding dependency state |
| JDK | Same JDK feature release |
| Operating system | Same compatible OS family |
| CPU | Same architecture |
| Garbage collector | Prefer keeping the same as training; change GC only after confirming the cache uses the GC-agnostic/streamable format and testing on the target runtime |
| JAR timestamps | Preserve JAR timestamps across training and production |
| Classpath | Training uses a list of JARs; do not use directories, wildcards, or nested JARs |
| Classpath order | Production must preserve the training classpath in the same order and may append entries at the end |
| JVM options | Avoid options or agents that transform classes in incompatible ways |
| Workload | Training must represent startup paths and critical production code paths |

If you add, remove, or upgrade libraries, replace JARs, change the JDK, or switch OS or CPU architecture, regenerate the cache.

### 9.1. Classpath and timestamps

Example controllable classpath:

~~~bash
java -XX:AOTCacheOutput=build/app.aot -cp "build/app.jar:lib/core.jar:lib/json.jar" com.example.Main
~~~

On Windows, the classpath separator is a semicolon:

~~~powershell
java -XX:AOTCacheOutput=build/app.aot -cp "build/app.jar;lib/core.jar;lib/json.jar" com.example.Main
~~~

Do not use a classpath containing unpacked class directories, wildcards like `lib/*`, or nested JARs if classpath caching support is desired. For modular applications, use modular JARs on the module path within the constraints of JDK documentation.

JAR timestamps should be preserved between training and production. Pipelines should not repackage identical JAR contents with altered timestamps after building the cache.

### 9.2. Production classpath as a superset

Production may append additional JARs to the end of the training classpath, but JARs already present in training must retain their exact order. Newly appended entries have no cached data from training; the JVM loads them normally.

Do not reorder libraries or swap a JAR of the same name for a different version and expect the old cache to remain valid.

### 9.3. Agents and JVM options

Some JVMTI agents or class-file hooks can transform classes when the JVM starts. That makes the cache incompatible or causes the JVM to refuse using the cache.

For example, agents calling `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch` are a case requiring careful verification. Diagnostic, instrumentation, or module-path options differing from training can also reduce cache usage.

When production runs an APM/profiling agent, create and test the cache with the exact agent and JVM options expected in production. Do not omit the agent in benchmarks if it is always present in production.

## 10. JDK 26: AOT cache works with any GC

### 10.1. The pre-JDK 26 problem

Before JEP 516, some AOT object caching depended on the garbage collector's object/reference format. Objects were memory-mapped into the heap under a specific layout, so a single format could not be shared across all GCs. This limitation prevented AOT object caching from working fully with ZGC.

### 10.2. JEP 516 adds a GC-agnostic object format

JDK 26 adds a GC-independent object format, commonly called the streamable format. The JVM reads objects from the cache and constructs them in the layout used by the active GC rather than requiring the on-disk layout to match the heap directly.

As a result, AOT cache can be used with collectors including ZGC.

| Format | Loading mechanism | Characteristics |
|---|---|---|
| GC-specific / mappable | Memory-maps objects in a compatible layout | Can be very fast when the cache is already in the filesystem page cache |
| GC-agnostic / streamable | Streams and materializes objects in the background | Works with different GCs; needs CPU to build objects but can hide disk latency on cold starts |

The JDK selects the format heuristically. The `-XX:+AOTStreamableObjects` option can be used in advanced testing to request the streamable format. Do not enable this option out of habit; benchmark cold/warm startup and CPU on the deployment environment first.

JEP 516 makes AOT object caching support any GC, yet you should not assume any cache created with an arbitrary GC configuration can switch to another GC without testing. When training and production use different collectors, confirm the stored object format is streamable/GC-agnostic, inspect AOT logs, and test launching with the exact production collector before release.

## 11. Verifying the JVM actually uses the cache

Do not just observe that the `.aot` file exists. Verify the JVM loaded and used the cache.

### 11.1. Unified logging

Run production with:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -Xlog:aot,class+path=info -cp build/app.jar com.example.Main
~~~

`-Xlog:aot` logs information related to the AOT cache. `class+path=info` helps diagnose classpath and class sources.

If the cache is not used, check the log for classpath, JDK, platform, or JVM option mismatches.

### 11.2. Checking class loading

You can add:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -Xlog:class+load=info -cp build/app.jar com.example.Main
~~~

Classes used from the archive may show the source `shared objects file`. Compare how many classes load from the archive versus how many must load normally.

Do not rely on class-loading logs alone to conclude the entire cache is effective. Review AOT logs, startup timings, and benchmark results.

### 11.3. JFR and hot methods

You can use Java Flight Recorder to inspect loaded classes and frequently called methods during training:

~~~bash
jfr configure jdk.ClassLoad#enabled=true
~~~

Then run the application with an appropriately configured JFR recording and analyze it:

~~~bash
jfr print --events jdk.ClassLoad recording.jfr
jfr view hot-methods recording.jfr
~~~

If hot methods in production do not appear in training, expand the training workload accordingly and regenerate the cache.

## 12. Behavior when the cache is missing or unusable

AOT cache is a performance optimization. The application must function correctly even without a cache.

### 12.1. AOTMode=auto — recommended production choice

In JDK 27, `auto` is the default mode:

- If `AOTCacheOutput` is present, the JVM runs training and assembly.
- If a cache is specified and loadable, the JVM uses the cache.
- If the cache is missing, inaccessible, or incompatible, the JVM continues running without using the cache.

This is the right choice for production when you do not fully control every JVM option or agent injected into the command line. A broken cache should not take down the application if it can still run normally without AOT optimization.

Example:

~~~bash
java -XX:AOTMode=auto -XX:AOTCache=build/app.aot -Xlog:aot -cp build/app.jar com.example.Main
~~~

### 12.2. AOTMode=required — use only for fail-fast

`required` demands that the JVM load the cache. If the file is missing or incompatible, the JVM prints an error and exits immediately.

~~~bash
java -XX:AOTMode=required -XX:AOTCache=build/app.aot -cp build/app.jar com.example.Main
~~~

Use this mode in CI or compatibility-check steps to catch errors early. Do not enable it by default in production if an unusable cache should not prevent the service from starting.

The name `on` is an alias for `required`, and JDK documentation advises against using it because it may be deprecated/removed in the future. Use `required` when fail-fast is genuinely needed.

### 12.3. AOTMode=off — uncached baseline

~~~bash
java -XX:AOTMode=off -cp build/app.jar com.example.Main
~~~

Use to establish a benchmark baseline or confirm the application still runs without an AOT cache. Other AOT options are ignored in this mode.

### 12.4. Behavior matrix

| Scenario | `auto` | `required` | `off` |
|---|---|---|---|
| Valid cache | Uses cache | Uses cache | Does not use |
| Cache missing | Runs without cache | Errors and exits | Runs without cache |
| Cache wrong JDK/OS/CPU | Runs without cache | Errors and exits | Runs without cache |
| Cache inaccessible | Runs without cache | Errors and exits | Runs without cache |
| Incompatible JVM option/agent | Runs without cache | Errors and exits | Runs without cache |
| Want baseline benchmark | Unsuitable if cache is found | Unsuitable | Suitable |

Key takeaway: fallback in `auto` guarantees the ability to run without a cache, though startup and warmup may be slower. That is the right behavior for an optional optimization.

## 13. Diagnosing cache failures

| Symptom | Possible cause | Resolution |
|---|---|---|
| JVM reports unable to load cache | Wrong path, missing file, or insufficient read permissions | Check file and access permissions |
| Cache incompatible | Different JDK release, OS, CPU architecture, or app artifact | Regenerate the cache on the exact target |
| Some classes not loaded from cache | Training did not load those classes or classpath differs | Check `-Xlog:aot,class+path=info`, adjust training |
| Startup not faster | Training too short or cache not used | Confirm AOT logs and expand representative workload |
| Warmup still long | Method profiles do not cover hot processing paths | Exercise key business flows during training |
| Build agent OOMs during cache creation | One-step assembly spawns a second JVM with its own heap | Separate training and assembly, shrink training heap, or use a larger build machine |
| Unusually large cache | Training loaded many unnecessary classes/test frameworks | Use smoke tests and a leaner workload |
| Stale cache after upgrading library | Artifact or dependencies changed | Regenerate the cache for the new build |
| Using ZGC yet object cache is unsuitable | Old/incompatible object format | Use JDK 26+ and check streamable object format |
| Production has APM agent while cache was built without it | JVM options/bytecode transformation differ | Build and test the cache with an agent setup matching production |

If the cache fails to load in `auto`, the application still runs. Do not look for ways to bypass compatibility errors by forcing the JVM to use an old cache; build a new cache for the right JDK, artifact, and platform.

## 14. Evaluating costs and benefits

### 14.1. Costs to account for

| Cost | Description |
|---|---|
| Training time | Time spent running the representative workload |
| Assembly time | CPU/RAM to build the cache from training configuration |
| Build storage | Storing `.aot` and possibly `.aotconfig` |
| Artifact distribution | Shipping the cache alongside the application version to production |
| Startup CPU | Streamable format may need CPU to materialize objects |
| Cache maintenance | Regenerating when app/JDK/platform changes |
| Pipeline complexity | CI must manage training, assembly, versioning, and rollback |

### 14.2. When AOT cache pays off

- Applications that start frequently or need rapid scale-out.
- Services with heavy class loading/linking at startup.
- Workloads with repetitive processing paths and relatively stable profiles.
- Serverless functions, CLIs, or short-lived workers where startup is a large fraction of runtime.
- Desire to shorten time to steady throughput after process start.

### 14.3. When benefits may be small

- Very long-running applications where startup is a tiny share of total uptime.
- Startup mainly waits on databases/networks/remote services rather than loading/linking classes.
- Training fails to simulate the real workload.
- Applications dynamically loading many classes after production begins.
- Cache cannot be used due to frequently changing classpaths or agents.
- Pipeline and cache distribution costs outweigh startup/warmup gains.

There is no fixed speedup percentage applicable to all applications. Always measure on the exact JDK, CPU, collector, container, and deployment workload.

## 15. Implementing an AOT cache workflow in CI/CD

A pipeline can perform:

1. Build the application and dependencies into an immutable artifact.
2. Lock the target JDK release, OS, and CPU architecture.
3. Run training with smoke tests and a production-like workload.
4. Create the cache with `AOTCacheOutput` or the three-step workflow.
5. Measure `.aot` file size and assembly duration.
6. Run a smoke test with `AOTMode=required` to confirm cache compatibility.
7. Run startup/warmup benchmarks with and without the cache.
8. Package the cache with the matching application artifact.
9. Deploy to production with `AOTMode=auto` to keep fallback.
10. Monitor AOT logs, startup/readiness, warmup, throughput, and latency.
11. Build a new cache for every build/dependency/JDK/platform change.
12. Roll back both the application and cache to the same version if needed.

Caches should be managed as build artifacts with clear provenance. Do not download caches from untrusted sources, and do not grant write permissions on caches to unnecessary users.

## 16. Pre-production enablement checklist

- [ ] Using the same JDK release and build as the production environment.
- [ ] Training and production run on the same OS/CPU architecture.
- [ ] JAR timestamps and classpath order preserved.
- [ ] Classpath uses only AOT-supported forms; no directories/wildcards/nested JARs.
- [ ] Training exercises representative startup paths and hot methods.
- [ ] Training produces no side effects on production data.
- [ ] Measured training duration, assembly duration, and cache size.
- [ ] Benchmarked startup/readiness and warmup with and without the cache.
- [ ] Confirmed via `-Xlog:aot` that the JVM actually loads the cache.
- [ ] Tested the cache with real APM/JVMTI agents and JVM options.
- [ ] Production uses `AOTMode=auto` to retain fallback capability.
- [ ] Tested scenarios where the cache is missing, stale, or incompatible.
- [ ] Cache versioned alongside the application artifact with a regeneration process.
- [ ] Plan in place for synchronized rollback of application and cache.

## 17. Conclusion

AOT cache reduces startup time and shortens warmup by pre-preparing class loading/linking, selected JDK heap objects, and method execution profiles.

Key points:

- The workflow has three phases: training, assembly, and production.
- JDK 25 enables single-command cache creation with `-XX:AOTCacheOutput`; JDK 27 continues supporting it.
- JDK 25 adds method profiles so the JIT optimizes earlier; the cache is not a native executable replacing the JIT.
- JDK 26 with JEP 516 enables object caching with any GC, including ZGC, via a GC-agnostic format.
- Training must represent production, and the cache must match the JDK, OS, CPU, application artifact, and classpath.
- Measure startup, readiness, warmup, throughput, latency, CPU, memory, and file size instead of looking only at startup time.
- `AOTMode=auto` is the safe production mode because the JVM keeps running uncached if the cache cannot be used.
- `AOTMode=required` suits fail-fast checks; `AOTMode=off` serves as the baseline.
- Whenever the build, dependencies, JDK, or platform change, regenerate the cache.

AOT cache is an optimization deployable via CI/CD. Real value is confirmed only when measurements on a production-like workload show improved startup or warmup while CPU, memory, storage, and operational costs remain acceptable.

## Official references

- [JEP 483 — Ahead-of-Time Class Loading & Linking (JDK 24)](https://openjdk.org/jeps/483)
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics (JDK 25)](https://openjdk.org/jeps/514)
- [JEP 515 — Ahead-of-Time Method Profiling (JDK 25)](https://openjdk.org/jeps/515)
- [JEP 516 — Ahead-of-Time Object Caching with Any GC (JDK 26)](https://openjdk.org/jeps/516)
- [The java Command — Java SE 27, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html)
- [HotSpotAOTCacheMXBean — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/HotSpotAOTCacheMXBean.html)
- [Performance Improvements in JDK 26 — Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations — Inside Java](https://inside.java/2026/01/09/run-aot-cache/)
- [JDK 26 Release Notes — Ahead-of-Time Object Caching with Any GC](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html)
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html)
