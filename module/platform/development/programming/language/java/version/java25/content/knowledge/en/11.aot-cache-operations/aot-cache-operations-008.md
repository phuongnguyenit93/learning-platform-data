# Balancing Training Costs, Cache Size, and Operational Benefits

## 1. Which JVM Costs Does the AOT Cache Address?

A Java application can spend considerable time during startup because the JVM must locate classes, read bytecode, load classes, verify, and link references. Once the application runs, the JVM continues collecting execution data so the JIT compiler can decide which methods warrant compilation into optimized machine code. These two phases create two distinct types of cost:

- **Startup:** bringing the application from process creation to readiness to serve.
- **Warmup:** the period after startup during which performance continues changing as the JVM gathers profiles and compiles hot code.

The **Ahead-of-Time cache (AOT cache)** enables the JVM to pre-prepare certain optimization data during a training run, save it into a cache file, and reuse it in subsequent runs. In Java 25, the AOT cache combines class loading/linking and pre-prepared objects with **method execution profiles** from the training run. Thanks to JEP 515, the JIT can use existing profiles right at JVM startup instead of waiting to collect all profiles from scratch during the current run.

The AOT cache is a HotSpot/JVM feature introduced via JEP 483 in JDK 24. Java 25 adds two important operational enhancements:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** simplifies the cache creation workflow with `-XX:AOTCacheOutput`.
- **JEP 515 — Ahead-of-Time Method Profiling:** stores method execution profiles from the training run to assist warmup and earlier JIT compilation.

The lesson **Balancing Training Costs, Cache Size, and Operational Benefits** belongs to the **AOT Operations** chapter of the **JAVA_VERSION_JAVA25** module. The module focuses on Java 25 capabilities applicable to modern development, including compact source files, module imports, flexible constructor bodies, `ScopedValue`, KDF API, AOT cache, JFR, and JDK upgrade evaluation. This lesson focuses on operational decisions: **when to create a cache, how long to train, what resources to budget, and whether benefits outweigh costs**.

### Learning outcomes

After this lesson, you will be able to:

1. Distinguish AOT cache benefits for startup vs. warmup.
2. Create a Java 25 cache using the one-command `-XX:AOTCacheOutput` workflow.
3. Select a training workload representative of the real application.
4. Estimate CPU, RAM, training duration, assembly, file size, and cache distribution costs.
5. Understand cache dependencies on the application, JDK release, operating system, and CPU architecture.
6. Measure baseline and cached variants using equivalent workloads, heap, JVM flags, and environments.
7. Calculate the break-even point and decide whether to create, distribute, or drop the cache.
8. Diagnose rejected caches and deploy to production with an appropriate fallback mode.

> **Current scope:** uses the HotSpot AOT cache in JDK 25, JEP 514, and JEP 515. Main examples do not rely on legacy CDS workflows or preview flags. The AOT cache still runs alongside the JVM and JIT; it does not compile the application into a native executable like a native-image workflow.

## 2. What Does the AOT Cache Contain and What Does It Not Replace?

### 2.1. Pre-prepared information types

In Java 25, the AOT cache can store artifacts such as:

- **Class metadata and loaded/linked class states:** reduces repetitive work at JVM startup.
- **Pre-prepared heap objects:** eligible objects can be restored from the cache.
- **Method execution profiles (JEP 515):** execution behavior data collected from the training run, helping the JVM make earlier optimization decisions.

Method profiles are observational data about execution behavior, not ahead-of-time compiled machine code for everything. In production, the JVM still includes the JIT compiler and can continue profiling, compiling, optimizing, or deoptimizing based on actual behavior.

### 2.2. How the AOT cache differs from other optimizations

| Mechanism | Primary work | Best suited when |
|---|---|---|
| HotSpot AOT cache | Reuses trained class/linking artifacts, heap objects, and method profiles | Wanting better startup/warmup while remaining on the JVM |
| JIT compilation | Compiles methods while the app runs and the JVM has runtime execution data | Optimizing performance for real runtime workloads |
| Native image | Compiles app and runtime into a native executable via a separate build process | Deployment model and runtime constraints fit native compilation |
| Spring AOT processing | Generates build-time metadata/source for the framework | Reducing framework initialization work; can be combined with the JVM AOT cache |

The AOT cache **does not eliminate the JIT**, does not guarantee every method has optimized machine code immediately at startup, and does not fix bottlenecks caused by databases, networking, lock contention, or application algorithms.

### 2.3. Startup and warmup are two goals to measure separately

A cache can shorten the time from JVM launch to application readiness while also improving initial requests via method profiles. However, those improvements do not imply maximum throughput after several minutes will rise proportionally.

For example, a service might achieve:

- Shorter startup because class loading/linking work is reused.
- Faster stabilization of initial requests because the JIT has profiles from the training run.
- Nearly unchanged steady-state throughput because after warmup, both baseline and cached JVMs have optimized the same hot paths.

Therefore, do not use "startup time" alone to conclude the AOT cache benefits the entire system.

## 3. Cost Model — Training, Assembly, Cache, and Production

The AOT cache workflow has three conceptual phases:

```mermaid
flowchart LR
    A["Training run<br/>Representative workload"] --> B["AOT configuration<br/>History and profiles"]
    B --> C["Assembly<br/>Create cache file"]
    C --> D["Production run<br/>Load AOT cache"]
    D --> E["Measure startup, warmup,<br/>RAM, and throughput"]
```

| Phase | Resources consumed | Output or benefit |
|---|---|---|
| Training | CPU and RAM to run the app, load classes, execute workload, and collect profiles | Training data, statistics, and profiles |
| Assembly | CPU, RAM, and I/O to read configuration and build the cache | Cache file |
| Distribution | Storage, network, image/artifact registry, and rollout time | Cache delivered to each deployment environment |
| Production | Cache storage footprint, cache loading work, and JVM runtime | Potentially faster startup/warmup |

### 3.1. Training cost

The training run must exercise the application with a sufficiently representative workload. If the application handles login, database queries, JSON serialization, service calls, or message processing, training should traverse those critical paths in a safe environment.

Training cost scales with run duration, active threads, and workload breadth. Running too briefly may capture only startup profiles; running too long can increase CI costs without adding much useful information.

### 3.2. Assembly cost

In Java 25's one-command workflow, specifying `-XX:AOTCacheOutput` runs training and then launches a second JVM to assemble the cache. While convenient, the pipeline must reserve resources for **both the training process and the assembly process**.

For containers with tight RAM limits, measure peak memory during cache creation. Do not assume the machine has enough RAM simply because the application runs stably with its current `-Xmx`. To separate resource loads, use the split `record` and `create` workflow to run assembly on a higher-capacity build machine.

### 3.3. Cache size and distribution

The cache file is an artifact that must be stored, versioned, and delivered to runtime. Size depends on the application, classpath, cached objects, and recorded profiles; there is no fixed number across projects.

When budgeting, account for:

- Cache size per application.
- Number of versions retained for rollback.
- Number of JDK releases, operating systems, and CPU architectures supported.
- Registry/image storage and deployment bandwidth.
- Cache rebuild time after each application or runtime update.

A service with a cache of a few dozen MB may be worthwhile if it helps hundreds of instances start faster. Conversely, a large cache, modest gains, and frequent releases can make distribution costs unjustifiable.

### 3.4. Operational costs after enabling the cache

Production still requires JVM heap, metaspace, code cache, GC, and application resources as before. The AOT cache can reduce some startup and warmup work, yet it must not be assumed to reduce RSS or heap by a fixed percentage.

Measure at minimum:

- Startup until the application is genuinely ready.
- Latency of the first request and requests during warmup.
- CPU across startup, warmup, and steady state.
- RSS/peak memory, heap, metaspace, and GC.
- Throughput and p95/p99 latency under equivalent load.
- Cache size and load/deployment time.

## 4. Java 25 One-Command Workflow: Creating and Using the Cache

### 4.1. Preparing the exact runtime and artifact

Before creating the cache:

1. Install a supported patched JDK 25 and use that exact JDK for training, assembly, and production.
2. Build the application and dependencies into the final artifact.
3. Record JDK vendor/version, OS, CPU architecture, classpath/module path, and JVM arguments.
4. Choose where to store the cache file in the build artifact directory or CI workspace.
5. Prepare the training workload and safe test data.

Example for a JAR/classpath application:

```bash
java --version
java -XX:AOTCacheOutput=app-cache \
     -cp app.jar \
     com.example.App --training
```

`-XX:AOTCacheOutput=app-cache` instructs the JVM to write the cache to `app-cache`. With the default AOT mode `auto`, the presence of this option puts the JVM into record mode; when training ends, the JVM launches assembly to produce the cache.

The JDK uses standard extensions `.aot` for caches and `.aotconfig` for AOT configurations. Filenames in examples are shortened for readability; in real pipelines, include versions or build IDs.

In the example, `--training` is an illustrative application-defined argument, not a JVM option. Replace it with the appropriate command or workload for your application.

### 4.2. Running production with the cache

Once the cache file is successfully created:

```bash
java -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

For production, `AOTMode=auto` is the default choice recommended by JDK documentation: if the cache is compatible, the JVM loads and uses it; if it cannot be loaded, the application runs without the cache. This provides useful fallback behavior when the environment might inject unexpected JVM options or agents.

To verify whether the cache is accepted:

```bash
java -Xlog:aot \
     -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

Inspect AOT logs to confirm the cache loaded or find why it was skipped. Do not draw conclusions solely from the cache file existing.

### 4.3. Training continuously running applications

For server applications that do not exit automatically after processing the workload, terminate recording via the diagnostic command `AOT.end_recording`:

```bash
jcmd -l
jcmd <pid> AOT.end_recording
```

Replace `<pid>` with the process ID of the training JVM. The command ends AOT recording and writes output to the file specified by `-XX:AOTConfiguration` and/or `-XX:AOTCacheOutput`.

`jcmd` must run on the same machine as the same effective user as the target JVM. For isolated containers, determine the PID within the right process namespace. Never send this command by mistake to a production JVM serving live requests.

### 4.4. Do not use `AOTCacheOutput` and `AOTCache` in the same command

The two options have opposing roles:

| Option | Purpose |
|---|---|
| `-XX:AOTCacheOutput=app-cache` | Write/create cache after training |
| `-XX:AOTCache=app-cache` | Read and use cache in production |

JDK 25 does not permit using both options on the same command line. To use an existing cache as input for extended training or for multi-step control, use the AOT modes and configuration files per section 5.


## 5. Separating Training and Assembly for Resource Control

The one-command workflow suits many applications, yet it does not always fit low-RAM build runners or environments needing to archive training data separately. Java 25 continues supporting the split workflow via `AOTMode`, `AOTConfiguration`, and `AOTCache`.

### 5.1. Record phase: running only training

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar \
     com.example.App --training
```

During this phase:

- The JVM runs the application with the training workload.
- History and profile data are written to the configuration file.
- The application actually executes; this is where you feed in a representative workload.
- The configuration file can be saved as an intermediate artifact for assembly in a later step.

If the application runs continuously, use `jcmd <pid> AOT.end_recording` to finish training. This instructs the JVM to flush recorded data to the configured file.

### 5.2. Create phase: generating the cache from configuration

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app-cache
```

The `create` phase reads the configuration and writes the cache file. The application **does not execute its workload again** in this step. This is advantageous when you want to train on a production-like host and build the cache on a build runner with more CPU/RAM.

### 5.3. Production phase

```bash
java -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

The same cache can be used across multiple instances provided they meet compatibility conditions. Do not create a single cache and distribute it unconditionally across different JDKs, OSes, or CPU architectures.

### 5.4. AOT modes in Java 25

| Mode | Role | When to use |
|---|---|---|
| `auto` | Default; automatically chooses record, on, or off based on options and loadable cache | Production and common workflows |
| `off` | Does not use the AOT cache | Baseline measurement or issue isolation |
| `record` | Runs the application to collect training data | Separate training |
| `create` | Reads AOT configuration and creates cache | Separate assembly |
| `on` | Attempts to load cache; if unable, JVM reports an error and stops | Fail-fast checks in CI/staging |

In production, prefer `auto` when the application must continue operating if a cache is incompatible. `on` is helpful in verification pipelines or staging because it surfaces cache errors early; avoid enabling it by default across all production instances if an unexpected JVM option could prevent startup.

`-XX:AOTCache` and `-XX:AOTCacheOutput` cannot be used on the same command line. With `AOTMode=create`, `-XX:AOTCache` is the output path written; in production, that same option is the cache file read.

## 6. Is Method Profile Training Representative?

### 6.1. JEP 515 makes workload quality even more important

The AOT cache stores more than classes loaded at startup. Java 25 can also store method execution profiles from the training run. The JIT uses those observations to make compilation and optimization decisions earlier in production.

Thus, a training run that only initializes the Spring context or loads classes may help startup, yet fail to produce good profiles for business paths. If an application has multiple functional flows, train across a slice of workload representative of real-world usage.

For instance, an e-commerce service might need to exercise:

- Login and request authentication.
- Reading product listings and product details.
- Cart creation and price calculation.
- Order creation and data persistence.
- Payload serialization/deserialization.
- Required calls to downstream services or message brokers.
- Common error branches such as invalid input or out-of-stock states.

It is unnecessary to test every input combination. Select high-frequency flows, latency-sensitive flows, and code paths that initialize numerous components.

### 6.2. Too short, too long, and skewed training

| Training pattern | Likely consequence | Mitigation |
|---|---|---|
| Startup-only | Class artifacts may be captured, yet few business flow profiles | Add post-startup workload |
| Single endpoint only | Profiles skew toward one flow, leaving others unobserved | Cover multiple key routes |
| Non-production-like data | Unrepresentative branches, object types, or method frequencies | Use synthetic/sanitized data with realistic distributions |
| Training too short | Critical flows or methods did not execute enough times | Extend purposefully, measure marginal profile gains |
| Training too long | Wastes CPU, time, and build cost for diminishing returns | Compare varying training durations |
| Trained on old version | Profiles and cache do not match new artifact | Recreate after building a new release |

There is no universal training duration for all applications. A CLI running for seconds and a Spring Boot service handling hundreds of routes have different needs. Measure marginal return: does adding 5 minutes of training improve startup/warmup enough to justify the cost?

### 6.3. Using safe training data

Training should replicate application behavior without needing real customer data. Prefer:

- Synthetic datasets matching production distributions.
- Anonymized or approved data.
- Test/staging service dependencies configured close to production.
- Dedicated credentials and secrets for the training environment.

Do not write sensitive information into logs or artifacts just to build a cache. An AOT cache is a deployment artifact that must be protected, access-controlled, and retained under policies similar to other build artifacts.

### 6.4. Example with Spring Boot

Spring Boot supports the AOT cache on Java 25 and later. For executable JARs with nested dependencies, Spring Boot documentation requires unpacking the application so the JVM sees a suitable classpath layout:

```bash
java -Djarmode=tools -jar my-app.jar extract --destination application
cd application
```

Then run training on the extracted application. If the goal is solely startup/class loading, `-Dspring.context.exit=onRefresh` can be used. With Java 25 and JEP 515, however, collecting useful method profiles requires running a production-like workflow slice, sending test traffic to the application, and ending training with `jcmd <pid> AOT.end_recording`.

Example command to start training:

```bash
java -XX:AOTCacheOutput=app-cache \
     -jar my-app.jar
```

In another terminal, use your prepared load generator to hit the endpoints to be trained. Once the scenario completes, find the PID and end the AOT recording. Then verify the cache file was created.

When running in production, you must use **the exact same extracted application form** and classpath used when creating the cache:

```bash
java -XX:AOTCache=app-cache \
     -jar my-app.jar
```

Do not use a cache trained on an extracted layout and then revert to running a nested dependency JAR differently without verifying compatibility. With Spring Boot, preserve classpath order, JAR files, and dependency timestamps across the cache creation and usage pipeline.

### 6.5. Avoid training just to produce a file

Having a cache file does not mean having a quality cache. A successfully created cache that misses critical flows may yield small startup gains and fail to improve warmup as expected.

Store a training descriptor alongside the cache: application version, JDK, workload list, duration, request counts by category, test dataset, and JVM options. This allows comparing caches across releases and explaining performance shifts.


## 7. Compatibility and When to Recreate the Cache

The AOT cache is not a universal file shared across builds. The JDK binds the cache to the application, JDK release, and runtime platform.

### 7.1. Conditions that must be controlled

| Component | Operational requirement |
|---|---|
| Application | Use the exact artifact and classpath/module path trained |
| Dependencies | Keep the exact versions, classpath order, and JAR files |
| JDK | Use the same JDK release; deployment policy should pin vendor/build and recreate the cache on JDK upgrades |
| Operating system | Build separate caches per target OS |
| CPU architecture | Do not use an x86-64 cache on AArch64 or vice versa |
| JVM options | Keep compatible options between training and production |
| Java agents | Check agents that instrument classes or use JVMTI; they can prevent the cache from loading |

For reproducibility, place the cache alongside the exact build it belongs to and record metadata: commit/build ID, JAR checksum, JDK version, OS, CPU architecture, classpath, JVM flags, and training timestamp.

### 7.2. When must it be recreated?

Create a new cache after changes that may alter the application or compatibility conditions:

- Rebuilding the application or changing dependencies.
- Changing classpath, module path, JAR order, or packaging layout.
- Upgrading JDK release or changing distribution/runtime per deployment policy.
- Switching OS or CPU architecture.
- Changing JVM options or Java agents that render the cache incompatible.
- Major workload shifts making old method profiles unrepresentative.

Do not copy a cache from a previous release hoping the JVM will patch the differences automatically. The cache is an artifact generated for a specific combination; if that combination changes, build a new cache.

### 7.3. Options that can affect cache loading

JDK documentation notes that a cache may fail to load when the application, JDK release, OS/CPU, or certain JVM options are incompatible. Diagnostic tools using JVMTI or class-file load hooks can affect the cache.

`-XX:+AOTClassLinking` enables additional class linking optimizations. When explicit AOT modes are used, this option is enabled automatically; it can be disabled via `-XX:-AOTClassLinking` if checking compatibility with environments having other options. This is an advanced setting and should only be changed after measurement and testing.

Do not pile on arbitrary JVM options to force a cache to load. First run with real production options and inspect `-Xlog:aot` to learn the cause.

### 7.4. Specific rules for Spring Boot

For Spring Boot executable JARs, the cache should be created and used on the **extracted application layout** per Spring Boot guidelines. Preserve:

- The same extracted directory structure.
- The same set of JARs and classpath order.
- Dependency JAR timestamps matching the trained layout.
- The same JDK and runtime platform.

A cache created from a different classpath layout may be ineffective or rejected. Do not change how the JAR is launched after creating the cache without re-measuring.

## 8. Balancing RAM, File Size, and Deployment Costs

### 8.1. Distinguish three numbers

Do not collapse everything into a single "cache size" concept:

1. **Cache file size:** bytes stored in the workspace, artifact registry, or container image.
2. **Peak memory during cache creation:** includes both the training JVM and assembly JVM; the one-command workflow can require extra RAM when the assembly JVM launches.
3. **Production runtime memory footprint:** RSS, working set, heap, and memory used by the JVM/application in the real environment.

A 100 MB cache file does not mean production RSS rises by exactly 100 MB. Likewise, a small cache file does not guarantee the application uses less RAM. Measure each metric individually.

### 8.2. Budgeting resources for the one-command workflow

`-XX:AOTCacheOutput` automates recording and assembly, yet assembly runs in a separate JVM process. In pipelines with large heaps, allocate headroom for this phase rather than sizing RAM solely for the training JVM.

If the build runner has tight resource limits:

- Reduce concurrent training jobs.
- Monitor peak RSS and container memory limits throughout the process.
- Avoid setting a large `-Xms` if the application does not require such a large initial heap.
- Switch to the split `record` and `create` workflow to run assembly on a build machine with more RAM/CPU.
- Ensure the assembly host still uses the JDK release, OS, and CPU architecture compatible with the target cache.

JVM options can be passed to the assembly process via the `JDK_AOT_VM_OPTIONS` environment variable. Use it only when assembly requires separate tuning; record the options used so cache creation remains reproducible.

### 8.3. Estimating storage capacity

With multiple applications and platforms, cache file count grows with the number of supported combinations:

```text
Caches to retain
  = number of applications
  × supported application versions
  × supported JDK releases/runtimes
  × OS/CPU architecture combinations
```

This estimates artifact count, not a byte-size formula. To budget storage, multiply each application's actual cache size by the retained versions and platforms.

For example, one service keeping three rollback versions across two CPU platforms and two JDK releases could require up to 12 cache artifacts if every combination is built separately. You can reduce the count by standardizing runtimes/platforms across the organization, without reusing caches outside compatibility bounds.

### 8.4. Where to store the cache?

| Location | Pros | Considerations |
|---|---|---|
| Artifact registry | Clear versioning, checksums, and rollback | Increases registry storage and download time |
| Container image layer | Cache ships with release, simple deployment | Larger images; each platform needs its own artifact |
| Volume or mounted file | Can update cache independently of image | Must synchronize cache version with application |
| Local ephemeral disk | Easy to test, no separate registry needed | Cache can be lost when instances are replaced |

In production, prefer a distribution mechanism that identifies precisely which cache belongs to which build. Avoid placing a generic file named `app-cache` in a shared location across multiple releases without versioning or checksums.

## 9. Measuring Benefits: Baseline, Startup, Warmup, and Steady-State

### 9.1. Preparing a fair measurement

Create two configurations:

- **Baseline:** run the exact same application on JDK 25 without the AOT cache.
- **Cached:** run the exact same artifact and runtime with the generated cache file.

Baseline example:

```bash
java -XX:AOTMode=off \
     -cp app.jar \
     com.example.App
```

Cached example:

```bash
java -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

Hold constant between the two runs:

- JDK vendor/version, heap, GC, and other JVM options.
- Application artifact, dependencies, and input data.
- CPU, RAM, container limits, and host load.
- Definition of when startup completes.
- Load scenario and measurement duration.

If heap, GC, agents, or CPU limits change between the two configurations, you can no longer tell whether differences come from the AOT cache or the other changes.

### 9.2. Measuring startup to ready state

Do not measure only from typing `java` until the `main` method begins. For web services, measure from process creation until the readiness endpoint succeeds or the application actually accepts requests.

Record:

- JVM startup time.
- Framework/container readiness time.
- Time to readiness.
- Time to first successful request.

Measure multiple times and use medians, p95, or appropriate distributions. Separate cold-start and warm-start if OS/page caching influences results.

### 9.3. Measuring warmup

Run a load test with stable rate and data. Break results into time windows, e.g., 0–30 s, 30–60 s, 1–3 min, and steady state.

Monitor:

- Request throughput.
- p50, p95, and p99 latency.
- CPU usage and compilation activity.
- GC pauses/allocations.
- Time to reach SLO or target throughput thresholds.

AOT method profiles can help hot methods get optimized sooner. If the training workload differs from production, benefits may shrink or fail to appear on real paths.

### 9.4. Measuring steady state and memory

After warmup, continue running load long enough to see if the AOT cache affects steady-state performance. A cache that only shortens startup without changing throughput can still be highly valuable for scale-to-zero apps; conversely, long-lived services with rare restarts may not recoup training costs.

Also record:

- RSS and peak RSS.
- Heap used/committed.
- Metaspace and code cache.
- GC frequency and pauses.
- Cache file size.
- Cache load time and rollout time.

Do not conclude the AOT cache lowers memory solely from heap graphs. Compare RSS and container working set under identical conditions.

### 9.5. Confirming the cache is actually used

Use `-Xlog:aot` to see whether the JVM accepted or rejected the cache. If the cache is rejected while the JVM continues in `auto` mode, your startup measurement may actually be a baseline run.

In a controlled check, use:

```bash
java -XX:AOTMode=on \
     -XX:AOTCache=app-cache \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
```

`on` mode halts the JVM if the cache cannot be loaded, which is useful for CI/staging validation. Once verified, production should usually use the default `auto` mode for fallback.

## 10. Calculating Break-Even and Investment Decisions

### 10.1. Estimating time saved per startup

Let:

- `T0`: baseline startup time.
- `T1`: startup time using the AOT cache.
- `ΔT = T0 - T1`: time saved per startup.
- `N`: number of startups over the evaluation period.

Estimated total startup time saved:

```text
Startup time saved = N × ΔT
```

Hypothetical example:

| Metric | Baseline | Cached |
|---|---:|---:|
| Startup to ready | 4.0 s | 2.5 s |
| Savings per startup | — | 1.5 s |
| Startups/month | 10,000 | 10,000 |
| Startup time saved/month | — | 15,000 s |

These numbers merely illustrate the math, not a general Java 25 benchmark.

### 10.2. Calculating creation and distribution costs

Record:

- Training duration.
- Assembly duration.
- CPU time and peak RAM for both phases.
- Cache upload/download time.
- Additional storage and number of retained versions.
- Cost of recreating the cache on every release.

A simple time-based break-even formula:

```text
N_break_even
  ≈ (T_training + T_assembly + T_distribution)
     / ΔT_startup
```

This formula is only an approximation when quantities are normalized to the same time unit. It omits storage costs, cloud CPU/RAM billing rates, and the business value of meeting SLOs. When making production decisions, convert resources into monetary cost and include latency reduction benefits during warmup.

### 10.3. When are benefits usually worth it?

| System characteristic | Priority to evaluate AOT cache |
|---|---|
| Serverless or scale-to-zero, spawning new processes frequently | High, because startup directly impacts response time |
| Kubernetes autoscaling launching many pods under load spikes | High, if startup is a rollout/scale-out bottleneck |
| Short-lived CLIs or jobs where every launch has significant overhead | Worth benchmarking |
| Long-running services with rare restarts where warmup does not affect SLO | Calculate ROI carefully |
| Rapidly changing apps with volatile dependencies | Weigh cache rebuild and distribution costs |
| Apps already having fast startup and few hot paths | Benefits may be small |

Do not decide based solely on a single local benchmark. Compare benefits under the real deployment model: instance counts, rollout frequency, scale-out frequency, and latency requirements.


## 11. Integrating the AOT Cache into CI/CD and Rollouts

### 11.1. Recommended build workflow

A pipeline can be organized in the following steps:

```mermaid
flowchart TD
    A[Build application artifact] --> B[Pin JDK, OS, and CPU architecture]
    B --> C[Train with selected workload]
    C --> D[Assemble AOT cache]
    D --> E[Validate cache with AOTMode=on]
    E --> F[Publish app + cache + metadata]
    F --> G[Deploy production with AOTMode=auto]
    G --> H[Measure startup, warmup, and SLO]
    H --> I{Cache compatible and beneficial?}
    I -->|Yes| J[Keep cache for release]
    I -->|No| K[Rebuild, adjust workload, or drop cache]
```

The pipeline should create the cache **after the final artifact is packaged**. Creating the cache before altering JARs or dependencies can render it incompatible with the published artifact.

### 11.2. Simple CI script example

The Bash example below assumes:

- `app.jar` is already built.
- The runner uses JDK 25 on the exact OS/CPU architecture of production.
- The application accepts `--training` to run the training workload and exit.
- The application can launch in smoke-test mode via `--smoke`.

```bash
set -euo pipefail

java --version
java -XX:AOTCacheOutput=app-cache \
     -cp app.jar \
     com.example.App --training

test -s app-cache

# Fail-fast in CI: cache must load.
java -XX:AOTMode=on \
     -XX:AOTCache=app-cache \
     -Xlog:aot \
     -cp app.jar \
     com.example.App --smoke

sha256sum app.jar app-cache
ls -lh app.jar app-cache
```

`--training` and `--smoke` are application-defined contracts, not JVM options. For continuously running server applications, run a load generator during training and finish with `jcmd <pid> AOT.end_recording`.

After validation passes, publish the **artifact pair** consisting of the JAR and cache along with build metadata. If CI creates a cache without verifying it loads, the pipeline may publish an existing file with zero operational value.

### 11.3. Production launch

Production can run with the default `auto` mode:

```bash
java -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

If the cache is incompatible, the JVM continues running without using the cache. Capture AOT logs in staging or during verification passes to confirm whether the cache is actually being used.

Do not use `AOTMode=on` as the default for all production instances if the application must still start when the cache is missing or rejected. Use `on` for validation/fail-fast; use `auto` for fallback capability.

### 11.4. Release-scoped caches and rollback

Name artifacts with clear identifiers, for example:

```text
orders-service/
  2026.11.27-build-184/
    app.jar
    app-cache
    aot-metadata.json
```

Metadata should include:

- Application version/commit and artifact checksum.
- JDK vendor, version, and build.
- OS and CPU architecture.
- Training workload version and duration.
- JVM arguments used during training/assembly.
- Cache size and checksum.
- Cache load verification and benchmark results.

When rolling back, deploy the exact JAR/cache pair from the prior release. Do not combine a new release's JAR with an old cache simply because the main class name is unchanged.

## 12. Diagnosing Failures and Unbeneficial Cache Scenarios

| Symptom | Possible cause | Check or resolution |
|---|---|---|
| Failed to create cache file | Training did not finish, JVM couldn't write file, or assembly failed | Check exit code, write permissions, disk space, and AOT logs |
| Cache file exists yet JVM ignores it | Incompatible app/JDK/OS/CPU or JVM options | Run `-Xlog:aot`, compare training and production metadata |
| CI passes yet production skips cache | CI and production differ in JDK build, classpath, or agents | Pin runtime, preserve dependency order, and check Java agents |
| Startup virtually unchanged | Startup dominated by network/database or cache failed to load | Inspect logs, measure class loading and readiness time |
| Startup improves yet warmup unchanged | Training missed business execution paths | Train with a production-like workload and re-measure |
| Unstable warmup | Training profiles unrepresentative of real traffic | Broaden workload or rebuild cache |
| Assembly OOMs | Runner lacks RAM when second JVM launches | Reduce concurrency, add headroom, or split `record`/`create` |
| Container image grows too large | Cache packaged in image for many platforms/releases | Measure size, retain only needed versions, consider separate distribution |
| Cache requires frequent regeneration | App/dependencies/JDK change constantly | Calculate cost per release; standardize runtime or drop cache if ROI is low |
| Spring Boot cache has no effect | Training and production use different JAR layouts | Use extracted application for both phases |
| Cache fails when enabling monitoring agent | Incompatible agent/JVMTI class-file hook | Check options and agents; test exact production config in staging |
| Benchmark results swing widely | Host load, cold/warm filesystem cache, or unstable workload | Repeat multiple runs, fix environment, and report medians/percentiles |

### 12.1. Distinguishing cache errors from application errors

The AOT cache is an optimization. When running production with `AOTMode=auto`, a rejected cache normally causes the JVM to continue starting without AOT benefits. If the application still fails afterward, investigate application, dependency, or runtime configuration errors separately.

When strict checking is needed, run `AOTMode=on` in CI/staging to turn unloadable caches into explicit errors. Do not change classpath, heap, GC, and Java agents simultaneously while diagnosing; each simultaneous change obscures the root cause.

### 12.2. When should the cache be dropped?

Drop the AOT cache if controlled benchmarks show:

- Negligible startup/warmup improvement.
- Frequent cache rejections due to changing deployment environments.
- Training and assembly consume more CPU/RAM than the value gained.
- Cache size pushes image or rollout sizes over budget.
- Application update frequency renders caches perpetually stale.
- Primary bottlenecks lie in the database, networking, or business logic rather than JVM startup/warmup.

The AOT cache is an optional optimization, not a requirement for a Java 25 application to run correctly.

## 13. Hands-On Exercise: Build, Measure, and Decide

### 13.1. Objective

Create a small JAR application, train a cache on JDK 25, run baseline and cached variants, and record cache creation costs alongside operational benefits.

### 13.2. Prepare the application

Create `src/com/example/App.java`:

```java
package com.example;

public final class App {

    private static long calculate(int rounds) {
        long result = 1;
        for (int i = 1; i <= rounds; i++) {
            result = 31 * result + (i % 97);
        }
        return result;
    }

    private static void trainingWorkload() {
        for (int i = 0; i < 20_000; i++) {
            calculate(200);
        }
    }

    public static void main(String[] args) {
        if (args.length > 0 && args[0].equals("--training")) {
            trainingWorkload();
            System.out.println("training workload completed");
            return;
        }

        if (args.length > 0 && args[0].equals("--smoke")) {
            System.out.println("smoke result: " + calculate(1_000));
            return;
        }

        System.out.println("normal result: " + calculate(1_000));
    }
}
```

This is an illustrative workload showing a repeatedly invoked method. It does not represent a production application and is not a general performance benchmark. When practicing with real services, substitute realistic request scenarios and appropriate test data.

### 13.3. Build the JAR

From the project directory:

```bash
javac --release 25 -d out src/com/example/App.java
jar --create --file app.jar \
    --main-class com.example.App \
    -C out .
```

Classes reside inside the JAR so the classpath has a stable structure matching cache requirements. Record the JDK and JAR checksum before training.

### 13.4. Create and verify the cache

```bash
java -XX:AOTCacheOutput=app-cache \
     -cp app.jar \
     com.example.App --training

test -s app-cache

java -XX:AOTMode=on \
     -XX:AOTCache=app-cache \
     -Xlog:aot \
     -cp app.jar \
     com.example.App --smoke
```

If the fail-fast command succeeds, the cache is accepted under that test configuration. Save the logs and cache file size.

### 13.5. Compare baseline and cached

Run multiple iterations in the same environment:

```bash
java -XX:AOTMode=off \
     -cp app.jar \
     com.example.App

java -XX:AOTCache=app-cache \
     -cp app.jar \
     com.example.App
```

Measure wall-clock startup and time to output/ready. Repeat enough times to reduce host-load noise. For server applications, add a readiness probe and load test to measure warmup/latency, as the CLI example above only demonstrates the workflow.

### 13.6. Record results

| Metric | Baseline | AOT cache | Difference |
|---|---:|---:|---:|
| Training time | None | Record measurement | — |
| Assembly time | None | Record measurement | — |
| Cache file size | None | Record measurement | — |
| Startup median | Record measurement | Record measurement | `T0 - T1` |
| Startup p95 | Record measurement | Record measurement | `p95 baseline - p95 cached` |
| Warmup to SLO | Record measurement | Record measurement | Record difference |
| Peak RSS | Record measurement | Record measurement | Record difference |
| Steady-state throughput | Record measurement | Record measurement | Record difference |

Do not put fabricated numbers into benchmark reports. Use execution results from your test machine and clearly document JDK, CPU, OS, heap, GC, iteration count, and measurement methodology.

## 14. Acceptance Checklists and Operational Decisions

### Before creating the cache

- [ ] Pinned JDK 25, vendor/build, OS, and CPU architecture.
- [ ] Application artifact and dependencies finalized.
- [ ] Classpath/module path stabilized and recorded.
- [ ] Training workload represents startup and critical execution paths.
- [ ] Training data contains no unnecessary sensitive information.
- [ ] Runner has sufficient CPU, RAM, storage, and assembly headroom.

### Before publishing

- [ ] Cache file created completely.
- [ ] Cache loads successfully in validation with `AOTMode=on`.
- [ ] Checksums and metadata recorded for JAR and cache.
- [ ] Cache size and creation cost measured.
- [ ] Baseline and cached measured in identical environments.
- [ ] Startup, warmup, memory, and throughput inspected.
- [ ] Decided whether benefits outweigh costs.

### When deploying to production

- [ ] JAR and cache belong to the same release/build.
- [ ] Runtime JDK, OS, and CPU are compatible.
- [ ] Classpath and JVM options match training.
- [ ] Production uses `AOTMode=auto` if fallback is required.
- [ ] AOT logging can be enabled for diagnostics.
- [ ] Plan exists to recreate cache when app/JDK/platform changes.
- [ ] Rollback uses the exact artifact pair from the previous release.

### Decision to keep or drop the cache

Keep the cache when it produces measurable gains for startup/warmup or SLOs, and training, assembly, storage, and distribution costs stay within budget. Drop the cache when gains are small, the environment is unstable, or maintenance costs exceed operational value.

## 15. Official Documentation and Version Scope

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache foundation, training/assembly/production, and compatibility conditions.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` option and streamlined cache creation in Java 25.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method execution profiles in the AOT cache to assist JIT and warmup.
- [Oracle Java 25 — The `java` Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode`, fallback, and logs.
- [Oracle Java 25 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording` diagnostic command.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): confirms JEP 514 and JEP 515 in JDK 25.
- [Spring Boot — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extracted application and training/loading caches in Spring Boot.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): classpath, extracted layout, and recommendations for using production-like workloads to collect method profiles.

*Reference scope: November 27, 2026.* This lesson uses Java 25's HotSpot AOT cache, JEP 514, and JEP 515. Main examples do not rely on legacy CDS workflows or preview flags. Real-world effectiveness depends on the application, workload, JDK vendor/build, OS, CPU architecture, and deployment approach; benchmark on the target environment before broad adoption.
