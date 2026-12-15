# Configuring the JVM to use the cache and verifying successful cache loading

## Lesson objectives

HotSpot JVM's **Ahead-of-Time Cache (AOT cache)** stores data prepared before an application runs, reducing work needed during startup and warm-up. Instead of having every process always start from scratch reading, parsing, loading, and linking classes, the JVM can reuse data created during a suitable training run.

In Java 25, the AOT cache brings two notable improvements:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** simplifies cache creation via a single `-XX:AOTCacheOutput=...` command; the JVM handles the training phase and subsequent cache creation step automatically.
- **JEP 515 — Ahead-of-Time Method Profiling:** brings method profiling data from the training run into the cache, giving the JIT earlier data to start optimizing hot code when the application boots.

This lesson **Configuring the JVM to use the cache and verifying successful cache loading** belongs to the **AOT cache** chapter of the **JAVA_VERSION_JAVA25** module. The content focuses on how to create the cache, configure the JVM for production runs, verify cache usage, and handle cache incompatibilities.

After this lesson, you can:

1. Distinguish AOT cache from Spring AOT processing, Class Data Sharing (CDS), and GraalVM Native Image.
2. Create an AOT cache using Java 25's single-command workflow or separate training and assembly workflows.
3. Configure `-XX:AOTCache`, `-XX:AOTMode`, and diagnostic flags for their intended purposes.
4. Prepare a training workload representative of the production application.
5. Verify cache loading via unified logging and fail-fast mode.
6. Identify why a cache is skipped, incompatible, or failing to yield performance improvements.
7. Evaluate differences between Java 25 and JDK 26 so older version limits are not misapplied.

> **Version note:** main commands in this lesson target HotSpot JDK 25. AOT cache was introduced in JDK 24; Java 25 adds the one-command workflow and method profiling. As of JDK 26, JEP 516 extends object caching to every garbage collector, including ZGC. Caches remain tied to the application, JDK, and platform that created them; do not treat a JDK 25 cache file as a shared artifact for JDK 26.

## 1. What problem does the AOT cache solve?

When starting a Java application, the JVM must perform extensive work before the first request is handled steadily:

- Read classes from JARs or the module path.
- Parse bytecode, build metadata, and load classes.
- Link classes, resolve references, and initialize required classes.
- Create initial runtime and framework objects.
- Collect execution statistics so the JIT identifies hot methods and optimizes code.

For a Spring Boot application with many libraries, startup may load thousands of classes and create many framework objects. The AOT cache helps shift part of this work to a pre-deployment stage.

~~~mermaid
flowchart LR
    subgraph Training["Training — JDK 25"]
        APP1["Run application<br/>with representative workload"] --> OBS["Record class loading,<br/>heap objects, and method profiles"]
        OBS --> CACHE["Assembly<br/>create app.aot"]
    end
    subgraph Production["Production"]
        CACHE --> JVM["JVM starts<br/>-XX:AOTCache=app.aot"]
        JVM --> REUSE["Reuse prepared<br/>data"]
        REUSE --> JIT["JIT continues optimizing<br/>based on real workload"]
    end
~~~

The AOT cache does not replace the JVM and does not turn the application into a native executable. The application still runs on HotSpot, still uses bytecode and the JIT. With Java 25, method profiles in the cache give the JIT information about frequently called methods right from the start, instead of waiting for all profiling to be re-collected after a new process launches.

### 1.1. Distinguishing four concepts

| Mechanism | Role | Main output | When to use |
|---|---|---|---|
| **JVM AOT cache** | Reuses pre-collected class/object data and method profiles | `.aot` file | Improving HotSpot startup and warm-up |
| **CDS / AppCDS** | Shares prepared class data across runs/processes | `.jsa` archive | Sharing class metadata and reducing class-loading work |
| **Spring AOT processing** | Analyzes application context and generates code/hints at build time | Generated source/classes per Spring build | Optimizing Spring configuration and initialization in suitable environments |
| **GraalVM Native Image** | Compiles application and dependencies into a native executable | Native binary | Deploying a native runtime with its own model and constraints |

These mechanisms can work together in an optimization strategy, but they are not synonymous. For instance, enabling Spring AOT processing does not automatically create a HotSpot `.aot` file; having a `.aot` file does not mean the application was compiled into a native executable.

## 2. AOT cache milestones relevant to Java 25

The AOT cache evolved across multiple releases. When reading guides or operating applications, distinguish the capabilities of the JDK building the cache from the JDK consuming it.

| Release | Change | Significance |
|---|---|---|
| **JDK 24 — JEP 483** | Ahead-of-Time Class Loading & Linking | Introduces AOT cache into HotSpot; supports caching class and object data to improve startup |
| **JDK 25 — JEP 514** | Ahead-of-Time Command-Line Ergonomics | Simplifies cache creation via `-XX:AOTCacheOutput` |
| **JDK 25 — JEP 515** | Ahead-of-Time Method Profiling | Stores method profiles in the AOT cache so the JIT has early optimization data |
| **JDK 26 — JEP 516** | Ahead-of-Time Object Caching with Any GC | Extends AOT object caching to every GC, including ZGC |

For Java 25:

- A single command can perform both training and assembly.
- Method profiles can be saved in the cache to help warm-up.
- JDK 25 AOT object caching still has limitations regarding ZGC.
- If deploying with JDK 26, rebuild the cache using JDK 26 and leverage JEP 516 improvements.

Do not apply Java 25 limitations to JDK 26. Conversely, do not use a cache built with JDK 26 for a process running JDK 25.

## 3. Lifecycle of an AOT cache

The logical workflow has three phases:

1. **Training:** run the application with a representative workload so the JVM observes loaded classes, initialized objects, and frequently executed methods.
2. **Assembly:** convert training data into an AOT cache file.
3. **Production:** launch the application with the cache file so the JVM reuses prepared data.

JEP 514 lets you combine training and assembly into a single command, though both steps still occur internally. For long-running applications, `jcmd` can end a training session at the right time and instruct the JVM to write the results.

### 3.1. Training must represent production

An AOT cache is only helpful if training observes execution paths that appear in deployment:

- Normal application startup path.
- Frequently used controllers/services.
- Request types representing real workloads.
- Frameworks, serializers, drivers, and clients in use.
- Hot methods the JIT needs to optimize early.

If training only starts the Spring context and immediately exits, the cache may aid startup but lack sufficient method profiles for business flows. If training runs an entire test suite full of mocks/frameworks absent in production, the cache may store unnecessary classes.

**Principle:** choose a sufficiently representative workload; you do not need peak load or stress testing during training.

### 3.2. Caches are tied to the application and platform

An AOT cache is created for a specific combination:

- Application, identified via classpath, JARs, or module path.
- JDK version.
- Operating system and CPU architecture.

If any of these change, create a new cache. When updating JARs, adding dependencies, or changing the JDK, do not reuse an old cache as if it remained valid.

## 4. Creating a cache with one command in Java 25

This is the most convenient workflow per JEP 514.

Suppose the application is packaged as `app.jar` with main class `com.example.App`. Run the training workload:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar \
     com.example.App
~~~

The JVM will:

1. Launch the application in training mode.
2. Collect data while the workload runs.
3. Once training ends, launch a secondary JVM for assembly.
4. Write the cache to `app.aot`.

You do not need to pass `-XX:AOTMode=record` when using this default automatic workflow. When `-XX:AOTCacheOutput` is present, the default `auto` AOT mode switches to training/record and runs the subsequent assembly step.

### 4.1. Running bounded workloads

If the application is a CLI tool or integration test runner that exits after the workload finishes, simply let the process exit normally. The JVM will run assembly and write the cache.

For long-running server applications, you can:

- Run a dedicated training instance in staging or a training environment.
- Send a representative workload to the instance.
- End training with a diagnostic command once enough data is gathered.

Example against a running process:

~~~bash
jcmd -l
jcmd 12345 AOT.end_recording
~~~

Replace `12345` with the actual PID. `AOT.end_recording` instructs the JVM to finish AOT training and write results to the configured paths. The user running `jcmd` must be on the same host with matching effective user/group permissions for the target process.

### 4.2. Resource considerations of the one-command workflow

In the automatic workflow, the secondary JVM used for assembly may need its own heap comparable to the training process's heap. Thus, the cache creation environment needs enough memory for both training and assembly; peak usage can be roughly twice the heap configured for one JVM.

For instance, if training runs with:

~~~bash
java -Xms2g -Xmx2g \
     -XX:AOTCacheOutput=app.aot \
     -cp app.jar \
     com.example.App
~~~

then the cache creation environment must budget extra memory for the assembly JVM. Inside small containers, the single-command workflow may fail during assembly even if the training app ran fine.

When RAM-constrained, use the split training and assembly workflow in the next section to run the two steps on machines with different resource profiles.

## 5. Separating training and assembly

A split workflow is helpful when:

- A server application needs to run for a period before ending training.
- You want to train in a near-production environment but assemble on a host with more CPU/RAM.
- You want to save the training configuration file separately for inspection and reuse in a build pipeline.
- You want explicit control over when training ends.

### 5.1. Training phase

~~~bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -cp app.jar \
     com.example.App
~~~

The JVM writes training data into `app.aotconf`. If the app is a server, send a representative workload and then run:

~~~bash
jcmd 12345 AOT.end_recording
~~~

Training output is written to the specified AOT configuration file.

### 5.2. Assembly phase

Run another JVM to build the cache:

~~~bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -cp app.jar
~~~

In `create` mode, the JVM reads the training configuration and builds the cache file; the application is not executed again during assembly.

### 5.3. Production phase

Use the cache in the launch command:

~~~bash
java -XX:AOTCache=app.aot \
     -cp app.jar \
     com.example.App
~~~

If `AOTMode` is omitted, the default mode is `auto`. The JVM will attempt to load the cache if compatible; if the cache cannot be used, the application can still run without AOT benefits.

### 5.4. Comparing the two cache creation methods

| Criterion | Single command `AOTCacheOutput` | Split training/assembly |
|---|---|---|
| Operational steps | Fewer | More steps |
| Training config file management | JVM uses a temporary file automatically | Can specify `app.aotconf` explicitly |
| App needs to exit | Yes, or end recording via `jcmd` | Can actively end via `jcmd` |
| Resources | Training and assembly JVM may need RAM simultaneously | Can place training and assembly on different machines |
| Best fit | CLIs, integration workflows, well-resourced hosts | Long-running servers or tightly controlled pipelines |

Both workflows produce the same type of AOT cache. Choose based on deployment style and resource availability, not an assumption that one creation method always runs faster.

## 6. Configuring the JVM to use the cache in production

In production, pass the cache path with:

~~~bash
java -XX:AOTCache=app.aot \
     -cp app.jar \
     com.example.App
~~~

If packaged as an executable JAR:

~~~bash
java -XX:AOTCache=app.aot \
     -jar app.jar
~~~

Place the cache file in a location readable by the process, such as the release directory or a dedicated artifact directory. Do not write caches into ephemeral directories wiped on container restart if you intend to reuse them across restarts.

### 6.1. Understanding AOT modes properly

| Mode | Behavior |
|---|---|
| `auto` | Default mode; chooses record, on, or off depending on flags and cache loadability |
| `off` | Does not use AOT cache |
| `record` | Runs application for training, writes configuration data |
| `create` | Assembles cache from training configuration file |
| `on` | Runs production and requires the JVM to load the cache; fails if unable to load |

In `auto`:

- If `-XX:AOTCacheOutput` is present, the JVM switches to training/record and then creates the cache.
- If no output is specified and the cache is loadable, the JVM runs in `on` mode.
- If no valid cache exists, the JVM runs normally without using an AOT cache.

### 6.2. Should production use `auto` or `on`?

<badge color="success">Production recommendation</badge>

Use default `auto` or specify it explicitly:

~~~bash
java -XX:AOTMode=auto \
     -XX:AOTCache=app.aot \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
~~~

When the cache fails to load, the JVM continues running without a cache. This fits environments prioritizing application availability.

Use `on` for **strict verification** in staging or CI:

~~~bash
java -XX:AOTMode=on \
     -XX:AOTCache=app.aot \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
~~~

If the cache is incompatible, the JVM stops with an error instead of silently running without a cache. This is a good way to detect a bad cache in test pipelines. Do not enable fail-fast in production if missing a cache is not a reason to halt the service.

## 7. Verifying successful cache loading

Do not simply see `app.aot` exists and conclude the JVM used it. Check logs and runtime behavior.

### 7.1. Enabling unified logging for AOT

Run the application with:

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
~~~

`-Xlog:aot` shows details about loading and using the AOT cache. Combine with `AOTMode=on` so verification fails clearly if the cache cannot be used.

When inspecting class-loading sources, add:

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -Xlog:class+load=info:file=aot-classload.log \
     -cp app.jar \
     com.example.App
~~~

In the class-loading log, classes loaded from the cache can show source `shared objects file`. Use this indicator to verify specific classes are being reused.

### 7.2. Quick check in production runs

With production `auto` mode, you can enable diagnostic logs for a verification run:

~~~bash
java -XX:AOTCache=app.aot \
     -Xlog:aot \
     -Xlog:class+load=info:file=aot-classload.log \
     -cp app.jar \
     com.example.App
~~~

Then:

1. Confirm logs report no incompatible or missing cache messages.
2. Look up several application/framework classes expected to be cached.
3. Verify the class-loading source is `shared objects file` for cached classes.
4. Compare startup time and time to steady throughput against a cache-free run.
5. Note uncached classes to determine whether training missed execution paths.

Not every class is necessarily loaded from the cache. Some classes loading normally does not prove the entire cache failed.

### 7.3. Verification evidence and conclusions

| Evidence | Can conclude | Cannot yet conclude |
|---|---|---|
| `app.aot` file exists | Cache was created | Production JVM loaded the cache |
| JVM launched with `-XX:AOTCache=app.aot` | JVM was asked to use cache | Cache is definitely compatible |
| `-XX:AOTMode=on` starts successfully | Cache passed load checks in that run | Application is definitely faster |
| `-Xlog:aot` records cache loaded | JVM accepted the cache | Every class is in the cache |
| Class-loading log shows `shared objects file` | Some classes were reused from cache | All business flows were trained |
| Startup/warm-up benchmark improves | Cache benefits the measured workload | Improvement matches production identically |

## 8. Conditions for cache reuse

An AOT cache depends tightly on both its creation and runtime environments.

| Component | Requirement |
|---|---|
| JDK | Use the exact JDK version that created the cache |
| Operating system | Same compatible platform |
| CPU architecture | Same architecture |
| Application | Same build/artifact |
| JARs | Preserve contents and timestamps |
| Classpath | Same list and order; production may use a superset under JVM rules |
| Classpath entries | Prefer explicit list of JARs; avoid directories, wildcards, and nested JARs |
| JVM options | Do not change flags that break cache compatibility |
| Training workload | Representative of startup and real operational flows |

### 8.1. Classpath and JAR order

When creating a cache using a classpath, pass an explicit list of JARs instead of wildcards or directories:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -cp "app.jar:lib/core.jar:lib/driver.jar" \
     com.example.App
~~~

The example above uses Linux/macOS classpath separators. On Windows, the classpath separator is a semicolon.

When using the cache, preserve the classpath list and order used during training. The production classpath can be a superset under supported conditions, though extra JARs will lack corresponding cached data. For Spring Boot executable JARs, use **executable JAR unpacking support** to meet AOT cache and CDS classpath requirements.

### 8.2. Rebuilding the cache after each build

A cache is not an artifact independent of the application. Rebuild the cache when:

- Rebuilding the application and changing bytecode.
- Adding, removing, or updating dependencies.
- Upgrading the JDK or switching JDK distributions.
- Changing operating system or CPU architecture.
- Modifying classpath/module path or JVM options that affect compatibility.

In CI/CD, bind `.aot` files to the exact application artifact, JDK, and platform. Do not copy an old cache into a new image just because filenames match.

## 9. Optimizing training for Spring Boot

Spring Framework supports creating AOT caches for Spring applications. For executable JARs, unpacking lets the JVM receive the classpath as a list of JARs instead of relying on nested JAR structures.

### 9.1. Cache optimizing startup only

One way to build a cache for Spring is exiting the application context after refresh:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -Dspring.context.exit=onRefresh \
     -jar application.jar
~~~

This helps prepare classes and objects needed for startup. However, **with Java 25 and later**, the AOT cache also stores method profiles. Exiting right after `ApplicationContext` refresh may prevent training from traversing representative business flows needed for useful method profiles.

### 9.2. Training with a production-like workflow

To take advantage of JEP 515:

1. Start the application with cache output.
2. Run a portion of production-like workload, such as health checks, reads/writes, popular endpoints, and core integration flows.
3. End training in a controlled way.
4. Check the cache file and assembly logs.
5. Run production mode with the same artifact and classpath.

If the application needs a database/broker during training, use a test environment with equivalent configuration and safe data. Do not use real secrets or customer data merely to build a cache.

### 9.3. Example training for a Spring Boot application

~~~bash
java -XX:AOTCacheOutput=application.aot \
     -jar application.jar
~~~

Once the process is running, send a representative workload via HTTP tests or integration tests. When done:

~~~bash
jcmd 12345 AOT.end_recording
~~~

Here `12345` is the PID of the training process. After the JVM finishes recording and builds the cache, run:

~~~bash
java -XX:AOTCache=application.aot \
     -Xlog:aot \
     -jar application.jar
~~~

In real pipelines, separate training and production profiles so you never accidentally touch real databases, credentials, message brokers, or endpoints.

## 10. Controlled performance evaluation

The AOT cache aims to improve **startup time** and **warm-up time**, without guaranteeing every application runs faster on every workload.

### 10.1. Measuring three cases

| Case | Command | Purpose |
|---|---|---|
| Without cache | `java -cp app.jar com.example.App` | Baseline |
| With cache | `java -XX:AOTCache=app.aot -cp app.jar com.example.App` | Measure benefit |
| Mandatory cache | Add `-XX:AOTMode=on` | Verify cache actually loads |

Keep JDK, artifact, JVM options, heap configuration, host machine, and workload identical. Run multiple iterations; separate cold starts from warm starts, and measure both time to first request and time to reach steady throughput.

### 10.2. Metrics to track

- Time from process start to application readiness.
- Time to handle the first request.
- Throughput and latency during warm-up.
- CPU and memory during training/assembly.
- Cache file size.
- Proportion of classes loaded from cache.
- Launch errors or cache mismatch warnings.

Do not compare just a single run. Filesystem caches, container image layers, JIT warm-up, and machine state can change results significantly.

### 10.3. What if results do not improve?

If the cache loaded successfully yet startup/warm-up did not improve, check:

1. Does the training workload resemble production?
2. Were hot classes and methods executed during training?
3. Is startup truly bound by class loading/linking, or by networking, database, DNS, or service discovery?
4. Is the JVM using the exact same JDK, classpath, and configuration as training?
5. Was the cache rebuilt for the latest build?
6. Are gains masked by container cold starts, storage I/O, or non-JVM initialization?

The cache can reduce JVM work, but it cannot shorten waits for databases, remote services, or data migrations.

## 11. Differences between Java 25 and JDK 26 to remember

This lesson focuses on Java 25, though current deployments should recognize improvements arriving in the next JDK.

| Aspect | Java 25 | JDK 26 |
|---|---|---|
| Basic AOT cache | Yes, since JDK 24 | Yes |
| One-command cache creation | Yes, JEP 514 | Yes |
| Method profiles in cache | Yes, JEP 515 | Yes |
| AOT object caching with ZGC | Some optimizations needing heap-object caching not fully supported | Extended to support every GC per JEP 516 |
| Cache compatibility across versions | No | No; must build a new cache for JDK 26 |

**Note:** JEP 516 is a JDK 26 enhancement, not a Java 25 feature. If an application still runs JDK 25 with ZGC, do not assume AOT optimizations requiring cached heap objects work as they do on JDK 26. If upgrading to JDK 26, rebuild the cache with JDK 26 and re-verify performance under the new GC setup.

Do not carry a cache built on JDK 25 over to JDK 26. Caches are artifacts bound to the JDK release and platform.

## 12. Troubleshooting common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `.aot` file not created | Training did not finish or assembly failed | Check exit status, logs, and memory capacity |
| Production JVM ignores cache | Wrong path, cache mismatch, or mode off | Use `-Xlog:aot`, check path and AOT mode |
| App runs but shows no benefit | `auto` mode fell back to no cache | Run staging with `-XX:AOTMode=on` to surface errors |
| `AOTMode=on` exits immediately | Cache incompatible or unreadable | Read mismatch logs, rebuild cache |
| Cache unused after deploying new build | JAR or dependencies changed | Build cache for the exact new artifact |
| Cache fails on another host | Different JDK, OS, or CPU architecture | Build separate caches per deployment platform |
| Spring Boot cache contains few classes | Nested JAR or incompatible classpath | Use executable JAR unpacking support, check classpath |
| Assembly fails due to OOM | Secondary JVM needs extra heap | Separate training and assembly or increase resources |
| Faster startup but slow first requests | Training lacked method profiles | Run production-like workload during training |
| Large cache with low effectiveness | Training loaded many unused classes | Narrow workload scope and rebuild cache |
| ZGC on Java 25 misses expected optimizations | JDK 25 AOT object caching limits | Evaluate JDK 26/JEP 516 or a GC supported on JDK 25 |
| Larger cache does not lower startup | Bottleneck lies outside class loading/JVM | Measure network, database, initialization, and container startup |

### 12.1. Cache fails to load yet application keeps running

In production, `AOTMode=auto` lets the JVM keep running when a cache is incompatible. This is safer fallback behavior for availability, though performance reverts to uncached levels.

Therefore:

- Use `auto` for deployments needing continuity.
- Use `on` in CI/staging to confirm cache compatibility.
- Enable `-Xlog:aot` when diagnosing causes.
- Do not ignore cache mismatch warnings in release pipelines.

## 13. CI/CD deployment checklist

A pipeline creating and releasing an AOT cache should:

1. Select the exact target JDK, OS, and CPU architecture.
2. Build the application artifact and lock dependencies.
3. Prepare a representative training workload.
4. Build `.aot` with `AOTCacheOutput` or record/create workflows.
5. Verify the cache file was created and assembly succeeded.
6. Run smoke tests with `AOTMode=on` and `-Xlog:aot`.
7. Measure startup/warm-up against baseline.
8. Bind the cache to the exact build ID, JDK, and platform.
9. Package app and cache into the same release artifact or publish under matching manifests.
10. When app/JDK/platform changes, create a new cache.

### 13.1. What should the artifact manifest record?

| Field | Example |
|---|---|
| Application build | `shop-service-1.8.0` |
| JDK | `25.0.x` |
| OS/architecture | `linux-x86_64` |
| Cache file | `shop-service.aot` |
| Training workload | `checkout-smoke-v3` |
| Classpath fingerprint | Hash of ordered JAR list |
| Creation time | Timestamp of training/assembly |
| Validation | Result of running `AOTMode=on` |
| Benchmark | Startup p50/p95 and warm-up throughput |

These fields are project artifact-management conventions, not a mandatory JVM manifest format.

### 13.2. Safety when building caches

An AOT cache can contain data pre-prepared by the JVM, including object state within the cache's optimization scope. Therefore:

- Build caches from trusted artifacts and controlled pipelines.
- Do not use real credentials or customer data in training unless required.
- Restrict read/write permissions on cache files.
- Do not treat the cache as storage for secrets or application data.
- Do not reuse caches across incompatible releases.
- Verify cache provenance just like other build artifacts.

## 14. Acceptance test matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| A1 | Create cache with `-XX:AOTCacheOutput` | JVM completes training and produces `.aot` file |
| A2 | Create cache with split record/create | Training configuration file and cache file exist |
| A3 | Run with `-XX:AOTCache=app.aot` | JVM attempts to load cache |
| A4 | Run with `-XX:AOTMode=on` | Fails fast if incompatible |
| A5 | Run with `-XX:AOTMode=auto` on bad cache | App continues running without cache |
| A6 | Enable `-Xlog:aot` | Diagnostic logs on cache loading appear |
| A7 | Enable `-Xlog:class+load` | Identifies some classes from shared objects file |
| A8 | Modify JAR after training | Old cache is no longer valid |
| A9 | Change JDK/OS/CPU | New cache built for the new environment |
| A10 | Training workload lacks hot paths | Benchmarks show limited warm-up benefit |
| A11 | Training with production-like workload | Method profiles align better with target paths |
| A12 | Run assembly in RAM-limited container | Pipeline handles secondary JVM footprint or splits steps |
| A13 | Use JDK 25 with ZGC | Version object-caching limits documented |
| A14 | Use JDK 26 with ZGC | Extended support verified per JEP 516 |
| A15 | Upgrade application build | Pipeline creates and verifies a new cache |

A successful run with `AOTMode=on` proves the cache can load in that configuration; only benchmarks prove performance gains.

## 15. Hands-on exercise

You have an application `shop-service.jar` running on JDK 25, using Spring Boot with three main flows: application startup, order lookup, and order creation.

Perform:

1. Verify the JDK and record baseline startup/warm-up without cache.
2. Run the application with `-XX:AOTCacheOutput=shop-service.aot` in a training environment.
3. Generate a workload covering health checks, order lookups, order creation, and representative persistence operations.
4. End training and confirm the cache file was created.
5. Run the production command with `-XX:AOTCache=shop-service.aot`.
6. Repeat with `-XX:AOTMode=on -Xlog:aot` to verify successful cache loading.
7. Enable class-loading logs and confirm some classes are reused from the cache.
8. Compare startup p50/p95, first request, and warm-up throughput.
9. Modify a dependency and retry the old cache to observe mismatch; build a new cache and confirm recovery.
10. Write rollback instructions for launching without cache if the cache is incompatible in production.

**Deliverables:** training/production commands, cache file with metadata, logs confirming successful load, before/after benchmark table, and cache-rebuild checklist on upgrades.

## 16. Quick operational checklist

Before releasing:

- Exact JDK 25 and matching target OS/CPU.
- Training includes a workload representative of production.
- Cache created from the exact application artifact.
- Classpath/JAR order and timestamps kept consistent.
- `.aot` file bound to the corresponding release.
- Production uses `-XX:AOTCache`.
- CI/staging verified with `-XX:AOTMode=on`.
- Production logs diagnosable with `-Xlog:aot`.
- Benchmarks measure both startup and warm-up, not single-run times.
- GC constraints reviewed by JDK, especially Java 25 vs. JDK 26 differences.
- Cache rebuilt after changing JDK, build, dependencies, or platform.
- Cache contains no unnecessary secrets or sensitive data.

## Official references

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache introduced in JDK 24.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): simplifies cache creation with `-XX:AOTCacheOutput`.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): adds method profiles to the cache in JDK 25.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): extends object caching to every GC in JDK 26.
- [Oracle Java SE 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): options `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, and logging.
- [Oracle Java SE 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): diagnostic command `AOT.end_recording`.
- [Inside.java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): Java 25 workflow, method profiling, requirements, and cache verification.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): creating and using caches for Spring applications, classpath requirements, and production-like training.
- [Oracle JDK 26 Release Notes — JEP 516](https://www.oracle.com/java/technologies/javase/26-relnote-issues.html): changes supporting AOT object caching with ZGC and other GCs.
