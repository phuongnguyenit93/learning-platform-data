# Distinguishing HotSpot AOT cache from compiling an application into a native image

Since Java 24, HotSpot has provided the **Ahead-of-Time (AOT) Cache** to reuse class loading, parsing, linking work, and state prepared during a training run. Java 25 continues expanding this mechanism: **JEP 514** streamlines cache creation, while **JEP 515** puts method-execution profiles into the cache so the JIT can begin optimizing earlier. The application still runs on the **HotSpot JVM** and can still use the JIT at runtime.

This is the core difference from **GraalVM Native Image**: Native Image analyzes the application at build time and produces a standalone native executable for the target OS/architecture. That executable does not need to launch the HotSpot JVM. Both technologies share the ahead-of-time concept, yet produce **different artifacts, execution models, compatibility constraints, and deployment workflows**.

This lesson belongs to the **AOT cache** chapter of the `JAVA_VERSION_JAVA25` module. You will learn how to choose the right technology, build caches in JDK 25, train with representative workloads, verify cache loading, measure startup/warm-up impact, and handle version-specific limits. Content relies solely on stable Java 25 capabilities; improvements introduced only in JDK 26+ are clearly noted as different versions.

> **Version to remember:** JEP 483 established the AOT cache foundation in JDK 24; JEP 514 and JEP 515 were delivered in JDK 25. JDK 25 still runs applications on HotSpot. Do **not** treat a `.aot` file as a native executable and do **not** confuse AOT cache with `native-image`.

## 1. Learning objectives

After this lesson, you can:

1. Explain what types of data HotSpot's AOT cache stores and why it helps startup/warm-up.
2. Distinguish the roles of JEP 483, JEP 514, and JEP 515 in Java 25.
3. Build an AOT cache via the single-command workflow or the three-phase training–assembly–production workflow.
4. Design training workloads close to production behavior and know when to split phases to save RAM.
5. Check compatibility across application, JDK, OS/CPU, classpath, and JVM options.
6. Use AOT logs, `jcmd`, and JFR to investigate whether a cache is loaded.
7. Compare AOT cache with GraalVM Native Image across runtime, artifacts, reflection, dynamic loading, and operations.
8. Set up CI/CD to regenerate the cache whenever the application or JDK changes.
9. Measure effectiveness via startup, time-to-first-request, warm-up, throughput, CPU, and memory instead of guesswork.

## 2. What is HotSpot's AOT cache?

An AOT cache is an **optimization artifact for the HotSpot JVM**. The JVM performs in advance some of the work usually required at application startup, then writes results to a cache so subsequent runs can reuse them.

In Java 25, the AOT cache combines major information groups:

- **Prepared class data:** classes already read, parsed, loaded, and linked so the JVM does not repeat all of that work on every launch.
- **Cached heap objects:** selected objects prepared during training that can be reused.
- **Method-execution profiles:** starting with JEP 515, information about methods frequently executed in training is placed into the cache. The JIT can use these profiles early when the application starts, instead of waiting to recollect full profiles from a cold state.

```mermaid
flowchart TD
    A["Application + libraries"] --> B["Training on HotSpot"]
    B --> C["Class loading / parsing / linking"]
    B --> D["Prepared heap objects"]
    B --> E["Method execution profiles"]
    C --> F["AOT cache .aot"]
    D --> F
    E --> F
    F --> G["HotSpot JVM on next run"]
    G --> H["Use class data / archived objects"]
    G --> I["JIT receives profiles early"]
    I --> J["JIT continues compiling native code at runtime"]
```

An AOT cache is **not** a complete copy of the application compiled into standalone machine code. The JVM still has to boot, manage the heap, garbage collection, threads, class loading, and execute the app. The JIT still operates; method profiles merely give the JIT earlier information to pick methods needing optimization.

### 2.1. Which phases does the AOT cache improve?

| Phase | Without AOT cache | With Java 25 AOT cache |
|---|---|---|
| JVM startup | HotSpot must perform required startup preparation steps | Can reuse saved class data and heap objects |
| Class loading/linking | Part of the work repeats in the new run | Compatible classes can be fetched from cache |
| Profile collection | JVM starts observing method execution during the current run | Training profiles can be ready right as the JVM starts |
| JIT compilation | Must wait for runtime profiles to accumulate before optimizing some hot methods | JIT can begin compiling earlier based on saved profiles |
| Long-term runtime | JIT continues optimizing based on actual behavior | JIT continues optimizing and adapting to actual behavior |

Effectiveness depends on workload and similarity between training and production. Long-running applications where startup matters little may gain less than CLIs, short-lived workers, or frequently scaling-out services.

### 2.2. Three JEPs directly relevant to Java 25

| JEP | Release | Role |
|---|---:|---|
| **JEP 483 — Ahead-of-Time Class Loading and Linking** | JDK 24 | Establishes training, assembly, and usage of AOT caches for class loading/linking and prepared data. |
| **JEP 514 — Ahead-of-Time Command-Line Ergonomics** | JDK 25 | Allows creating caches in a simpler workflow using `-XX:AOTCacheOutput`. |
| **JEP 515 — Ahead-of-Time Method Profiling** | JDK 25 | Places method-execution profiles into the AOT cache so the JIT has earlier info, reducing warm-up time. |

No application source changes are needed just to use JEP 514/515. What is needed is running training with an appropriate workload and distributing a compatible cache with the application.

## 3. Native Image is a different compilation model

**GraalVM Native Image** uses the `native-image` tool to analyze classes, methods, and resources reachable from an entry point. The tool performs static analysis under a **closed-world assumption**, then compiles reachable code into a native executable for the target OS/CPU.

```mermaid
flowchart TD
    A["Java bytecode + dependencies"] --> B["native-image build"]
    B --> C["Static reachability analysis"]
    C --> D["Reachable classes / methods / resources"]
    D --> E["Native executable"]
    E --> F["Runs on native runtime"]
    F --> G["Does not launch HotSpot JVM"]
```

Native Image can fit well when a compact executable, very fast startup, or smaller runtime footprint is needed. In return, dynamic features like reflection, dynamic proxies, JNI, resource loading, and dynamic class loading must be analyzed and supplied with reachability metadata when the tool cannot fully infer them automatically.

### 3.1. Direct comparison

| Criterion | HotSpot AOT cache (Java 25) | GraalVM Native Image |
|---|---|---|
| Artifact | `.aot` cache file | Native executable or native shared library |
| Runtime | Still runs on HotSpot JVM | Runs on Native Image's native runtime |
| JVM/JIT | Has HotSpot, has runtime JIT | Does not launch HotSpot JIT to run the app |
| Optimization approach | Reuses class data, heap objects, and method profiles from training | Analyzes reachable code at build time and compiles to binary |
| Dynamic class loading | Remains within JVM model; cache has compatibility conditions | Constrained by closed-world assumption and declared metadata |
| Reflection/proxy/JNI | Works per JVM and library capabilities | May require reachability metadata or build configuration |
| Portability | Cache tied to specific app, JDK, OS, and CPU | Binary tied to target OS/CPU/ABI |
| Diagnostic tools | Keep using JVM tools like JFR, `jcmd`, heap/GC tooling | Uses Native Image diagnostic tools; lacks full HotSpot model |
| Workflow | Training → cache → JVM launch | Native build → deploy executable |
| Primary goal | Reduce startup and warm-up while keeping JVM model | Build native executable, optimize startup and runtime footprint |

**Neither option is universally best for every application.** Choose based on operational needs, reliance on dynamic features, deployment environment, and actual measurements.

### 3.2. Native Image example to recognize the artifact properly

Suppose `app.jar` has an appropriate `Main-Class` manifest and the environment has GraalVM with Native Image installed:

```bash
native-image -jar app.jar app-native
./app-native
```

This command requires the native build tool and an appropriate platform toolchain. The output is the `app-native` executable (actual name/extension depends on OS), not a `.aot` file to pass to `java -XX:AOTCache=...`.

With Native Image, verify reachability metadata for libraries using reflection, proxies, JNI, or dynamically loaded resources. This is an essential part of migrating an application to closed-world compilation.

## 4. When to choose AOT cache vs. Native Image?

| Situation | What to try first | Reason |
|---|---|---|
| App must preserve full HotSpot/JVM model and existing ops tooling | AOT cache | Cache optimizes startup/warm-up without switching runtime to a native executable |
| Scale-to-zero service or frequently launched worker | Benchmark AOT cache; then compare with Native Image | Startup and time-to-first-work can directly impact cost/latency |
| App uses reflection, class loading, or dynamic plugins heavily | AOT cache | The JVM model is more flexible than closed-world Native Image |
| Container needs small footprint and JVM-independent binary | Native Image | Can produce a native executable and remove JVM runtime requirement |
| App relies on JFR/JMX/agents and familiar JVM tooling | AOT cache | Retains HotSpot and the JVM observability ecosystem |
| Libraries lack reachability metadata or Native Image compatibility | Try AOT cache first | Avoids dealing with numerous dynamic-feature constraints right away |
| Startup improvements needed without changing packaging model | AOT cache | Changes mostly involve build/deploy steps and cache artifacts |

The final decision must rest on benchmarks of the real application. Native Image can boot very fast, yet build cost, metadata, library compatibility, and dynamic-loading limits can be substantial. AOT cache retains JVM flexibility without completely eliminating startup/warm-up or producing a standalone executable.

## 5. The AOT cache workflow: training, assembly, production

The basic workflow has three phases:

1. **Training:** run the application on HotSpot with a representative workload. The JVM observes loaded classes, prepared state, and method execution profiles.
2. **Assembly:** use training data to build the `.aot` cache file.
3. **Production:** launch the same application with `-XX:AOTCache=...` to use the cache.

```mermaid
flowchart LR
    T["1. Training run"] --> C["AOT configuration / recorded data"]
    C --> A["2. Assembly"]
    A --> F["app.aot"]
    F --> P["3. Production run"]
    P --> R["HotSpot + AOT cache + JIT"]
```

Training is not a production performance benchmark. Its goal is **observing representative execution paths** so the cache prepares the exact classes and profiles the application will need on the next run.

## 6. Simplest way in Java 25: single-command cache creation

JEP 514 allows combining training and assembly in one command using `-XX:AOTCacheOutput`. Illustrative assumptions:

- `app.jar` is a JAR/classpath list meeting AOT cache rules.
- `com.example.App` is the main class.
- `--training-scenario=representative` is an application-defined argument running common flows.

### 6.1. Training and creating the cache

```bash
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar \
     com.example.App \
     --training-scenario=representative
```

The JVM runs the application in the training phase. Once the process exits, assembly executes to write `app.aot`. Here, default `AOTMode=auto` detects `AOTCacheOutput`, switches to record/training, and then performs assembly.

**Key condition:** the training process must terminate to finish creating the cache. For a continuously running server, plan a controlled shutdown or use the split record/assembly workflow in section 7.

### 6.2. Running production with the cache

```bash
java -XX:AOTCache=app.aot \
     -cp app.jar \
     com.example.App
```

The JVM attempts to load a compatible cache. The application still runs on HotSpot; the JIT continues running at runtime.

### 6.3. Checking whether the cache is used

In staging, you can tell the JVM to fail fast if the cache cannot load:

```bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
```

`-XX:AOTMode=on` fits **verification/fail-fast** when checking configurations. If the cache is missing or incompatible, the JVM reports an error and exits. Once verified, production should usually use `auto` (the default) so the app runs normally even if the cache cannot load:

```bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=auto \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
```

In `auto` mode, if the cache is unusable, the JVM continues running without the cache. That protects availability, though startup/warm-up may be slower. Keep `-Xlog:aot` during verification to spot skipped caches.

## 7. Three-phase workflow when fine-grained control is needed

When you need to separate training and assembly, use an `.aotconfig` configuration file.

### 7.1. Training phase

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar \
     com.example.App \
     --training-scenario=representative
```

The JVM writes training information into `app.aotconfig`. Exercise common business flows, including startup paths, popular requests, and features needing warm-up.

### 7.2. Assembly phase

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp app.jar
```

The JVM reads the configuration file and builds `app.aot`. **The application is not executed during the `create` phase**; this step builds the cache from training data.

### 7.3. Production phase

```bash
java -XX:AOTCache=app.aot \
     -cp app.jar \
     com.example.App
```

Advantages of splitting phases:

- You can train in a near-production environment while assembling on a machine/runner with more CPU and RAM.
- Easy to keep `.aotconfig` separately for investigation or regenerating the cache.
- Avoids overlapping memory requirements of training and assembly inside a single-command run.
- Easier to control differing JVM options once verified compatible with the cache.

### 7.4. Stopping training on long-running applications

If a training server does not exit on its own, use `jcmd` to end AOT recording:

```bash
jcmd <pid> AOT.end_recording
```

This requires the PID of the JVM in training mode. The JVM finishes recording and writes artifacts per `AOTConfiguration`/`AOTCacheOutput`. In operations, use a controlled stop procedure so you do not interrupt business data or leak external resources.

## 8. JEP 515: method profiles help the JIT warm up earlier

Before Java 25, the AOT cache already reused class preparation work. JEP 515 adds **method-execution profiles** from the training run. When the production JVM starts, profiles of frequently called methods can be immediately available; the JIT can start compiling native code sooner.

```mermaid
flowchart TD
    A["Training workload"] --> B["Record method execution profiles"]
    B --> C["Save profiles to AOT cache"]
    C --> D["Production JVM starts"]
    D --> E["JIT reads existing profiles"]
    E --> F["Compile hot methods earlier"]
    F --> G["Reduce warm-up time"]
    D --> H["Runtime continues collecting data"]
```

This **does not mean** the application was completely compiled to native code before deployment. The JIT still performs compilation and can adjust optimizations when runtime behavior diverges from training.

### 8.1. Training workload affects profiles

If training only hits the health-check endpoint, captured profiles may not reflect order processing or real data queries. The JVM will lack useful information for paths not exercised in training.

| Training workload | Resulting profiles/cache | Risk |
|---|---|---|
| Health check only | Startup classes and part of health path | Missing core service methods |
| Representative smoke test | Classes and methods commonly used in smoke tests | May miss rare yet critical features |
| Full test suite with many frameworks | Many classes and methods, including test tools | Cache bloats with classes absent in production |
| Replay anonymized traffic | Closer to production behavior | Needs data safety and reproducibility controls |

You do not need to run every integration test during training. Pick a small scenario covering the paths to optimize, and verify the production classpath contains compatible components.

## 9. Using JFR to understand the training workload

JFR is a JVM observability tool; it is **not** a substitute input file for an AOT configuration. AOT training records cache data on its own. JFR helps you inspect which classes are loaded and which methods execute frequently so you can tune the training workload.

### 9.1. Recording JFR during training

Example short recording:

```bash
java -XX:StartFlightRecording=filename=training.jfr,settings=profile,duration=60s \
     -XX:AOTCacheOutput=app.aot \
     -cp app.jar \
     com.example.App \
     --training-scenario=representative
```

This example fits an application completing training within the chosen window. For longer-running servers, adjust `duration` or control the recording per operational plan. The JFR recording and AOT cache are two separate artifacts.

### 9.2. Inspecting loaded classes and hot methods

```bash
jfr view hot-methods training.jfr
jfr print --events jdk.ClassLoad training.jfr
```

You can enable `jdk.ClassLoad` events in a custom JFC configuration for detailed class-loading visibility. A simpler alternative is `-verbose:class` during a diagnostic run, though output can be very large.

Use the results to answer:

- Did training touch key packages/services?
- Do the hot methods belong to production paths?
- Did test frameworks or auxiliary tools bloat the cache with unneeded classes?
- Are there common post-startup paths missing from training?

Do not make recordings containing sensitive data public artifacts. JFR can capture class, stack, thread, and application activity info; apply proper access and retention policies.

## 10. Compatibility limits of Java 25 AOT caches

An AOT cache is bound to **a specific application state and environment**. You cannot build a cache once and share it indefinitely across releases.

### 10.1. Factors that must match

| Factor | Requirement when using cache |
|---|---|
| Application | Same state of trained JARs/classes and dependencies |
| JDK | Same compatible JDK release/build; rebuild cache on JDK upgrades |
| OS | Same target operating system |
| CPU architecture | Same CPU architecture (e.g., x86_64 with x86_64, AArch64 with AArch64) |
| Classpath/module path | Must obey JAR, order, and classpath set rules between training and production |
| JAR timestamps | Keep JAR timestamps stable between training and production |
| JVM options | Avoid flags altering class loading or instrumentation incompatibly |
| JVMTI agents | Agents with class-file load hooks may prevent cache loading |

**If code or dependencies change, build a new cache for the new build.** Merely changing an image tag name while keeping the exact same binary/digest may keep the cache valid; if JARs, libraries, or the JDK change, rebuild and re-verify.

### 10.2. Important classpath rules

To keep training and production consistent:

- Supply the classpath as an **explicit list of JARs**.
- Avoid unpacked directories, wildcards, or nested JARs in the training classpath.
- Production classpath must be a **superset** of training classpath per AOT rules.
- Preserve JAR timestamps between training and production.
- Use the same JDK release, OS, and CPU architecture.
- Verify against the framework's actual packaging, especially if using executable/fat JARs with nested libraries.

A simple `-cp app.jar` is easier to control than dynamic classpaths. For Spring Boot executable JARs or specialized packaging, test the exact launcher command production uses; do not assume nested JARs always satisfy AOT cache requirements.

### 10.3. Garbage collectors in Java 25

**JDK 24/25 AOT caches do not support ZGC.** If a Java 25 application runs with ZGC, do not design pipelines expecting this cache to load. JEP 516 — Ahead-of-Time Object Caching with Any GC — was introduced in JDK 26 to extend cache support to other GCs. Do not back-project JDK 26 capabilities onto a Java 25 runtime.

When using G1 or another collector, still verify against your exact JDK build, platform, and vendor documentation. Do not draw conclusions solely because the JVM started without errors.

### 10.4. Some JVM options can make the cache incompatible

- Certain JVMTI agents intervene in class loading.
- `--patch-module`, `--upgrade-module-path`, or options altering module/class loading can affect cache usability.
- When explicit AOT mode is enabled, `AOTClassLinking` turns on automatically; toggling it manually or changing module options can create differences between training and production.

Do not try to preserve a cache by forcing mismatched JVM options to share it. Standardize the command line, verify in staging, and regenerate the cache when environment settings must change.

## 11. Memory and cache creation costs

The single-command `-XX:AOTCacheOutput` workflow is convenient, yet the assembly phase spawns a second JVM. In resource-constrained environments, the training JVM and assembly JVM can raise memory demand substantially.

For example, if training runs with `-Xmx2g`, the one-command run may need roughly a **4 GB heap budget** for the training and assembly JVMs, before counting native memory, metaspace, thread stacks, and container overhead.

### 11.1. When to split phases?

| Condition | Approach |
|---|---|
| CI runner has ample RAM and app exits quickly | Use `-XX:AOTCacheOutput=app.aot` |
| Container has tight memory limits | Split `record` and `create` into two jobs/processes |
| Training needs long run in near-production env | Use `AOTMode=record`, control training stop, assemble on another runner |
| Need to keep training file for investigation | Use `-XX:AOTConfiguration=app.aotconfig` |
| Need extra CPU/RAM for assembly | Train in production-like env, assemble on stronger build host |

JVM options can be passed to the assembly process via the `JDK_AOT_VM_OPTIONS` environment variable as documented by the JDK. Configure only when needed and keep parameters compatible with training/production.

## 12. Deploying AOT cache in CI/CD and containers

An AOT cache should be treated as an **artifact produced for a specific build**, not a config file reusable across every release.

A straightforward pipeline:

```mermaid
flowchart TD
    A["Build app.jar"] --> B["Lock JDK + OS/CPU"]
    B --> C["Representative training workload"]
    C --> D["Build app.aot"]
    D --> E["Verify cache in staging"]
    E --> F{"Cache loaded?"}
    F -->|"No"| G["Inspect logs, fix conditions, or drop cache"]
    F -->|"Yes"| H["Benchmark and smoke test"]
    H --> I["Package app.jar + app.aot with release"]
    I --> J["Production JVM"]
```

### 12.1. Storing the artifact with build identity

Record metadata in the pipeline (for example, in the build artifact system's manifest):

```text
application-artifact: app.jar
application-digest: <sha256-of-app.jar>
jdk-vendor: <approved-vendor>
jdk-version: <approved-jdk-25-build>
os: <linux-distro-and-version>
architecture: <amd64-or-arm64>
aot-cache: app.aot
training-scenario: representative-smoke-v1
created-at: <timestamp>
```

This is release-tracking metadata, not a mandatory HotSpot file format. Store the cache and JAR together in the release manifest to avoid pairing a previous build's cache with a new JAR.

### 12.2. Illustrative Dockerfile

The example below assumes a build stage already created `app.jar` and a training stage has the workload/configuration needed to run the application. Adapt the command to how your application accepts a training scenario and shuts down cleanly.

```dockerfile
FROM eclipse-temurin:25-jdk AS aot-training
WORKDIR /work
COPY app.jar /work/app.jar
RUN java -XX:AOTCacheOutput=/work/app.aot \
    -cp /work/app.jar com.example.App \
    --training-scenario=representative

FROM eclipse-temurin:25-jre
WORKDIR /app
COPY app.jar /app/app.jar
COPY --from=aot-training /work/app.aot /app/app.aot
USER 10001:10001
ENTRYPOINT ["java", "-XX:AOTCache=/app/app.aot", "-cp", "/app/app.jar", "com.example.App"]
```

The Dockerfile above is an illustrative structure only. Training must use the right classpath/OS/CPU/JDK and production workload; if the app is a server that does not self-exit, manage the training phase explicitly. A cache built on `linux/amd64` must not be used blindly on `linux/arm64`. For multi-arch builds, create separate caches per target platform.

### 12.3. Securing the AOT cache as a build artifact

An AOT cache can contain class data, prepared heap objects, and method profiles. Therefore:

- Do not train with real secrets/data if the application might load them into archived heap objects.
- Keep cache files in an artifact registry with appropriate read/write permissions.
- Verify digests and bind the cache to the exact app build.
- Do not commit caches to source repositories as long-lived shared files.
- Discard/replace the cache whenever the application, dependencies, or JDK change.
- Apply scanning and retention policies similar to other deployment artifacts.

## 13. Measuring effectiveness: look beyond JVM startup time

The AOT cache targets startup and warm-up. To decide whether to deploy it, measure milestones meaningful to users and the system.

| Metric | How to measure | What to compare |
|---|---|---|
| Process startup | From launcher call until process is ready | With cache vs. without cache |
| Time to first useful work | From start until first request/job completes | Does the cache cut first-task latency? |
| Warm-up time | Time to reach steady throughput/latency | Do method profiles help JIT optimize earlier? |
| First-request latency | Latency of first request and early request batch | Avoid measuring only health endpoints |
| Steady-state throughput | Benchmark after warm-up | Does the cache affect long-term performance? |
| RSS/native memory/heap | Monitor within identical container limits | Does the cache raise memory at startup or assembly? |
| CPU in training/assembly | Measure cache-creation phase separately | Is build cost worth runtime gains? |

### 13.1. Controlled benchmark procedure

1. Keep JDK 25 build, OS image, CPU architecture, JVM flags, and container limits identical.
2. Use the same JAR/dependencies and test data.
3. Run the **uncached** baseline multiple times to measure startup/warm-up distribution.
4. Run **with cache** multiple times using the same workload.
5. Measure both cold starts and warm-up; do not compare one lucky run against an unlucky one.
6. Report medians and appropriate percentiles, such as p50/p95/p99 for request latency.
7. Verify the cache actually loaded via `-Xlog:aot` to avoid counting an uncached run as an AOT result.
8. Run smoke/integration tests to verify behavior is unchanged.
9. Factor cache creation time and resources into total CI/CD cost.

Do not promise a fixed speedup percentage. Results depend on application, training coverage, platform, and workload type.

## 14. Diagnosing when the AOT cache is not used

### 14.1. Enable logging

```bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=auto \
     -Xlog:aot \
     -cp app.jar \
     com.example.App
```

Read messages to see whether the cache was loaded, skipped, or incompatible. For strict checks in staging, replace `auto` with `on` so the JVM fails fast.

### 14.2. Troubleshooting table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cache missing after training | Process didn't exit, training killed, or assembly failed | Check exit status, AOT logs, and assembly phase |
| AOT cache not loaded | Mismatched app/JDK/OS/CPU or unreadable file | Check artifact digest, version, file permissions, and arch |
| Cache skipped at launch | Incompatible JVM options/agents | Run with `-Xlog:aot`, reduce differences between training and production |
| Cache created yet doesn't improve startup | Unrepresentative training workload or app already starts fast | Check class loading, hot methods, measure baseline |
| Cache unused after new deploy | JAR or dependencies changed | Build new cache with binary release |
| Cache fails with ZGC on Java 25 | JDK 25 AOT cache does not yet support ZGC | Pick a supported collector or upgrade to a JDK with JEP 516 after evaluation |
| Works on one architecture, fails on another | Cache built for another OS/CPU | Build separate caches per target |
| Training misses critical methods | Training scenario ran only startup/health | Add representative workload, rebuild cache |
| Single-command cache creation OOMs | Training and assembly JVMs both need heap | Split `record` and `create`, or increase memory budget |
| Framework fat JAR incompatible as expected | Classpath contains nested JARs or different launcher | Check layout, effective classpath, and framework guide |

### 14.3. Do not force the JVM to use a cache at all costs

The AOT cache is an optimization. If incompatible, prioritize keeping the app running properly on HotSpot and treat the cache as an artifact to regenerate. `AOTMode=auto` lets the JVM continue when a cache fails to load; `AOTMode=on` should only be used to catch misconfigurations during verification.

## 15. Acceptance matrix

| ID | Scenario | Expected outcome |
|---|---|---|
| AOT-01 | Confirm `java --version` is JDK 25 | Approved JDK release |
| AOT-02 | Create cache with `-XX:AOTCacheOutput=app.aot` | Training/assembly produces `.aot` file |
| AOT-03 | Relaunch with `-XX:AOTCache=app.aot` | App runs on HotSpot with cache |
| AOT-04 | Run with `AOTMode=on -Xlog:aot` | Compatible cache loads or JVM errors clearly |
| AOT-05 | Run with `AOTMode=auto` when cache is missing | JVM still runs uncached |
| AOT-06 | Compare training/production JDK and OS/CPU | Same target environment |
| AOT-07 | Change JAR/dependency after training | Pipeline creates a new cache |
| AOT-08 | Compare training and production classpaths | Production satisfies superset/compatibility rules |
| AOT-09 | Execute representative workload | Critical flows are trained |
| AOT-10 | Check method profiles in JDK 25 | JIT can use cached profiles for earlier warm-up |
| AOT-11 | Run JFR during training | Can inspect class loading/hot methods to refine workload |
| AOT-12 | Run in RAM-limited container | Cache builds cleanly or splits phases to avoid OOM |
| AOT-13 | Check app running ZGC on Java 25 | Do not assume AOT cache support; record limit |
| AOT-14 | Benchmark with/without cache | Metrics for startup, first work, warm-up, and resources |
| AOT-15 | Inspect cache artifact and permissions | Cache bound to exact build, free of sensitive training data |
| AOT-16 | Compare with Native Image | Distinguish HotSpot `.aot` cache from native executable |

## 16. Hands-on exercises

### Exercise A — Single-command cache creation

Use a CLI app or small service capable of running a representative workload:

1. Record `java --version`, JAR digest, OS, and architecture.
2. Run training with `-XX:AOTCacheOutput=app.aot`.
3. Wait for assembly to finish and inspect the `.aot` file.
4. Re-run with `-XX:AOTCache=app.aot`.
5. Enable `-Xlog:aot` to verify cache loading.
6. Compare startup and time-to-first-work against baseline.

### Exercise B — Splitting training and assembly

1. Run `AOTMode=record` with `AOTConfiguration=app.aotconfig`.
2. Inspect logs and retain training config.
3. Run `AOTMode=create` to produce `app.aot`.
4. Run production with the cache.
5. Compare resource usage between the single-command and three-phase workflows.

### Exercise C — Improving training coverage

Start with health-check-only training. Then add representative business requests, build a new cache, and inspect class loading/hot methods with JFR. Re-measure startup and warm-up. Explain why an overly broad test suite can also bloat the cache with unneeded classes.

### Exercise D — Checking invalidation

Create a cache from `app.jar` version A. Change a dependency or rebuild the JAR as version B, keep the old cache, and test staging with `AOTMode=on`. Record the error/incompatibility; then build a new cache from version B and re-verify.

### Exercise E — Comparing with Native Image

Using the same application if libraries support it:

- Build and run normally on HotSpot.
- Build and run with HotSpot AOT cache.
- Build a Native Image with GraalVM.
- Compare startup, warm-up, peak throughput, RSS, build time, and metadata requirements.

Note which reflection/dynamic-loading features needed extra Native Image configuration. Do not compare solely on a single startup number while ignoring build costs and compatibility.

## 17. Self-assessment questions

1. What kind of file is HotSpot's AOT cache, and why is it not a native executable?
2. What do JEP 483, JEP 514, and JEP 515 contribute to Java 25?
3. How do method profiles in the cache help the JIT improve warm-up?
4. Why does an application still need the HotSpot JVM even with `.aot`?
5. How does the single-command `-XX:AOTCacheOutput` workflow differ from `record/create`?
6. Why does the cache need a training workload representative of production?
7. Which factors render an AOT cache incompatible?
8. Why must JAR timestamps be preserved and classpaths checked?
9. When should `AOTMode=on` be used vs. `auto`?
10. Why can the single-command workflow require more RAM?
11. How does JFR help refine training workloads, and why is a JFR file not an AOT configuration?
12. What is the ZGC limitation of AOT cache in JDK 25?
13. What does Native Image's closed-world analysis imply for reflection and dynamic loading?
14. If an application needs existing JVM tooling/JMX/agents, which choice alters the runtime less?
15. Why must benchmarks cover startup, warm-up, steady-state, and resources?
16. When must a cache be rebuilt after updating the application or JDK?

**Deliverables:** training/assembly/production commands, `app.aot` with build metadata, cache verification logs, JFR recording (if used), benchmark table, and comparison table with Native Image. Do not submit secrets, keys, or production data in sample caches/recordings.

**Completion criteria:** You accurately distinguish **HotSpot AOT cache** from **Native Image**, build a Java 25 cache with the proper workflow, verify cache usage, explain the roles of class data, heap objects, and method profiles, and provide benchmarks proving benefits on a real workload. You also recognize JDK 25 compatibility constraints and know when to choose native compilation.

## 18. Official references

- [OpenJDK JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483)
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514)
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515)
- [Oracle — The java Command, Java SE 25: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
- [Inside.java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/)
- [GraalVM — Native Image](https://www.graalvm.org/reference-manual/native-image/)
- [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC (JDK 26)](https://openjdk.org/jeps/516)

**Key takeaway:** Java 25's AOT cache is an optimization for the **HotSpot JVM**: reusing prepared class/heap data and method profiles to shorten startup/warm-up. Native Image is a **native executable build process** under a closed-world model. Choose the right execution model, train with representative workloads, build caches for the exact build/platform, and measure effectiveness before broad rollout.
