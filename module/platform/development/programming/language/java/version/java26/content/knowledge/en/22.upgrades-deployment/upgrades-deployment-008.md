# Rebuilding the AOT Cache for the Target Application and Environment

An AOT cache must be built from the exact application build and for the exact environment where it will run. With JDK 26, a cache is tied to the application (classpath, JARs, or module path), JDK release, and operating system/CPU architecture. Whenever any of these factors change, a new cache must be generated for the corresponding target.

The workflow has three phases: **training** runs the application with a representative workload to record loaded classes and profiling data; **assembly** uses the training data to produce the cache file; **production** runs that exact application build alongside the cache. Training and assembly can be combined into a single command, or split when memory and environment control are required.

The AOT cache is a HotSpot JVM optimization for reducing startup and warm-up times. It is neither a native image nor a Java 26 preview/incubator feature. The `-XX:AOT...` flags are standard JVM options; `--enable-preview` is not needed. JEP 483 introduced AOT class loading/linking in JDK 24, JEP 514 simplified one-step cache creation and JEP 515 added method profiling in JDK 25; JDK 26 continues with JEP 516 to support AOT object caching with any garbage collector.

## 1. Identify the target before creating the cache

A cache is not a portable artifact shared across all environments. Before training, lock down a specific target:

| Component | Must identify | Example |
|---|---|---|
| Application | Build version, entry point, classpath/module path | `billing-service` build 42 |
| JDK | Feature release to run | JDK 26 |
| Operating system | Runtime platform | Linux |
| CPU architecture | Instruction set/architecture | x86-64 or AArch64 |
| Library set | JAR list and classpath order | `app.jar`, `lib-a.jar`, `lib-b.jar` |
| JVM configuration | Options affecting class loading, heap, and GC | G1, ZGC, compressed oops |
| Training workload | Startup and business flows to cache | service init, health check, config load, sample queries |

For example, if an application deploys across three node types, generate three independent caches:

~~~text
app-build42-jdk26-linux-x64.aot
app-build42-jdk26-linux-arm64.aot
app-build42-jdk26-windows-x64.aot
~~~

Filenames only help humans distinguish them. The JVM still checks actual compatibility when loading the cache. Never copy a cache built on Windows x64 to Linux x64, or from x64 to ARM64. If the target changes JDK release, application build, or dependency set, generate a new cache.

The safest approach is running training and assembly inside a container/image matching the production image of each target. For multi-architecture containers, run dedicated pipelines on compatible runners or environments per architecture.

## 2. Prepare an immutable application artifact

Generate the cache after the build completes and dependencies are version-locked. Never train on one JAR build and deploy a rebuilt JAR, even if source code appears identical.

Before training, record:

- Build ID or commit ID.
- Checksums of the application JAR and each dependency.
- JDK vendor/build and feature release.
- OS, CPU architecture, and container image digest.
- Classpath in exact order.
- JVM options affecting class loading, modules, heap, GC, and compressed oops.
- Training workload configuration.

AOT caches require consistency between training and production:

1. Preserve JAR timestamps across training, assembly, and production.
2. Use the exact same JDK release and OS/CPU architecture.
3. Specify the classpath as an explicit list of JARs; avoid class directories, wildcards, and nested JARs in the cache-creation classpath.
4. The production classpath must be a superset of the training classpath; ideally keep the exact same list and order if the application permits.
5. Do not use JVMTI agents calling `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch` during cache creation or loading.
6. Do not change JVM options that alter class loading or the module graph between training and production without checking compatibility.

Example explicit classpath on Linux:

~~~sh
APP_CP="app.jar:lib/library-a.jar:lib/library-b.jar"
~~~

On Windows, the classpath separator is a semicolon instead of a colon:

~~~powershell
$APP_CP = "app.jar;lib\library-a.jar;lib\library-b.jar"
~~~

If using an executable JAR containing nested JARs, do not assume the JVM treats nested JARs like an ordinary classpath list. Use a framework-supported deployment layout that unpacks dependencies into separate JARs, then build the cache against the exact layout running in production.

## 3. Select a representative training workload

Training records loaded/linked classes and, since JDK 25, method profiling data. A cache is effective when training flows resemble what the application typically executes during production startup and warm-up.

A service training workload might include:

1. Launching with the same entry point and JVM settings as production.
2. Initializing the application context, dependency injection, serializers, clients, and connection pools.
3. Exercising health checks and sample requests passing through common handlers.
4. Executing representative read queries or safe business workflows.
5. Traversing high-frequency startup paths, then terminating the process cleanly.

You do not need to run the entire test suite or stress tests during training. Test frameworks and rare branches can load many classes unused in production, bloating the cache for little benefit. If databases, brokers, or external services are needed, use staging environments or mock dependencies that behave closely enough to production; never train against live data if workflows could trigger transactions, emails, or unintended side effects.

Two ways to observe coverage:

- Enable class loading logs during an exploratory run to see which classes load.
- Use Java Flight Recorder with the `jdk.ClassLoad` event and hot-methods views to spot important classes/methods missed by training.

If the production workload shifts significantly—for example, adding new modules, plugins, or startup paths—update the training scenario and rebuild the cache.

## 4. Create the cache in one step with AOTCacheOutput

For applications that can run training and exit cleanly, the one-step approach is the shortest. JDK 26 defaults `AOTMode` to `auto`; when `AOTCacheOutput` is supplied, the JVM automatically switches to `record`, collects observations, and spawns a second JVM to assemble the cache once the training JVM exits.

~~~sh
java \
  -XX:AOTCacheOutput=build/aot/app.aot \
  -cp "$APP_CP" \
  com.example.billing.Main \
  --training
~~~

The `--training` argument in this example is an illustrative application-specific flag, not a JVM option. The application must execute the training workload and exit; the cache file is finalized only after the training process terminates and assembly finishes.

Do not pass `-XX:AOTCacheOutput` and `-XX:AOTCache` in the same command. `AOTCacheOutput` specifies the output file for one-step creation; `AOTCache` loads a cache or specifies the output in `AOTMode=create`.

### 4.1. Memory considerations for the one-step workflow

The second JVM performing assembly has its own heap. If training runs with `-Xmx2g`, the assembly process may also allocate a heap of similar size; the environment must budget memory for both processes. Thus, one-step creation may require roughly double the heap configured for a single JVM, excluding native memory and other processes.

If runners are memory-constrained, training takes long, or assembly runs out of memory, split into the three-phase workflow below. For the one-step workflow, the `JDK_AOT_VM_OPTIONS` environment variable can pass extra options to the second assembly JVM; use it only to tune resources when necessary and re-verify on the exact target JDK.

## 5. Split training and assembly into two commands

Separating training and assembly lets you run training in an environment mimicking the target and run assembly on a machine with the same OS/CPU/JDK release but more RAM or CPU.

### 5.1. Training phase

~~~sh
java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/aot/app.aotconfig \
  -cp "$APP_CP" \
  com.example.billing.Main \
  --training
~~~

The JVM executes the application and writes observations to `app.aotconfig`. This phase needs a representative workload and must use the target's exact JDK release, OS/CPU architecture, and application artifact.

### 5.2. Assembly phase

~~~sh
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/aot/app.aotconfig \
  -XX:AOTCache=build/aot/app.aot \
  -cp "$APP_CP"
~~~

The JVM reads the training configuration file and produces `app.aot`. During the `create` phase, the application itself does not run. Do not append a main class name or invoke the entry point.

The `AOTConfiguration` file and JARs/classpath must match what was used during training. Assembly can run on a beefier host for additional resources, provided it runs the same JDK release and a compatible OS/CPU architecture for the target.

### 5.3. Production phase

~~~sh
java \
  -XX:AOTCache=build/aot/app.aot \
  -XX:AOTMode=auto \
  -cp "$APP_CP" \
  com.example.billing.Main
~~~

Production loads the cache if compatible. `AOTMode=auto` is the default and lets the application continue running without the AOT cache if loading fails.

## 6. Creating a GC-agnostic cache when targets use different collectors

JDK 26 includes JEP 516, extending AOT object caching to work with any garbage collector, including ZGC. The JVM can store objects in a GC-specific/mappable format or a GC-agnostic/streamable format.

| Format | Loading mechanism | Characteristics |
|---|---|---|
| GC-specific (mappable) | Maps object data directly into memory | Can be very fast on warm starts once cached in the filesystem cache; depends on object representation and compatible GC settings |
| GC-agnostic (streamable) | Reads objects sequentially and materializes them into the heap | More portable across collectors; requires CPU time for streaming/materialization |

The JDK uses heuristics to choose the format based on the training environment. If you need to force a streamable cache explicitly, JDK 26 provides the diagnostic option `AOTStreamableObjects`. Example during separate assembly:

~~~sh
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:+AOTStreamableObjects \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/aot/app.aotconfig \
  -XX:AOTCache=build/aot/app-streamable.aot \
  -cp "$APP_CP"
~~~

With the one-step workflow, place these options on the training command so the JVM forwards the format choice to the assembly process:

~~~sh
java \
  -XX:+UnlockDiagnosticVMOptions \
  -XX:+AOTStreamableObjects \
  -XX:AOTCacheOutput=build/aot/app-streamable.aot \
  -cp "$APP_CP" \
  com.example.billing.Main \
  --training
~~~

`AOTStreamableObjects` affects object format when writing the cache; it is not an option required on every production launch. In the one-step workflow, specify it on the training/assembly command so it propagates to the assembly JVM. Because this is a HotSpot diagnostic option, confirm it exists in your exact JDK vendor/build via documentation and runtime `-XX` flags.

If training uses G1 while production uses ZGC, do not assume a mappable cache built under the old settings fits automatically. Generate a streamable cache when cross-collector portability is needed, then verify it on the exact production collector. If there is no requirement to switch collectors, training with the same GC and heap configuration as production is generally simpler.

GC-agnostic does not mean the cache works across different OSes, CPU architectures, JDK releases, or application builds. JEP 516 addresses object format compatibility across garbage collectors only; all other target matching rules still apply.

## 7. Validate the cache before deployment

Do not assume the cache was used merely because the application started. Under `AOTMode=auto`, the JVM may silently ignore an incompatible cache and keep running.

In CI or staging, use `AOTMode=on` for fail-fast verification:

~~~sh
java \
  -XX:AOTMode=on \
  -XX:AOTCache=build/aot/app.aot \
  -Xlog:aot,class+path=info \
  -cp "$APP_CP" \
  com.example.billing.Main \
  --smoke-test
~~~

If the cache is missing or incompatible, the JVM reports an error and exits. This is a pre-release validation check; avoid `on` mode as a standard production setting if the service must remain available when a cache fails to load.

`--smoke-test` in this example is an application-specific flag, similar to `--training` earlier; substitute whatever smoke workflow the application supports.

In production, keep `auto` and enable logging when investigating:

~~~sh
java \
  -XX:AOTMode=auto \
  -XX:AOTCache=/opt/app/aot/app.aot \
  -Xlog:aot,class+path=info \
  -cp "$APP_CP" \
  com.example.billing.Main
~~~

Inspect logs to verify the cache loaded and which classes came from the archive. If the cache is skipped, check:

- JDK release and runtime vendor/build.
- OS and CPU architecture.
- Cache file path, read permissions, and checksum.
- Checksums, timestamps, and ordering of JARs on the classpath.
- JVM options affecting class loading, module graphs, heap, compressed oops, or GC.
- JVMTI agents and diagnostic flags active in production.

When `AOTMode` is specified on the command line, `AOTClassLinking` is enabled automatically unless disabled via `-XX:-AOTClassLinking`. Class linking boosts optimization yet imposes stricter compatibility constraints with certain production options. If production uses special class-loading configurations, verify with `AOTMode=on` before deciding whether `-XX:-AOTClassLinking` is needed.

## 8. Organizing caches per target in CI/CD

Each build/JDK/OS/CPU combination needs its own cache artifact. The pipeline should carry the exact same immutable application artifact through training, assembly, testing, and deployment.

~~~text
Build application and lock dependencies
                 |
                 v
        Select target matrix
       JDK + OS + CPU architecture
                 |
                 v
      Run representative training
       app artifact + target runtime
                 |
                 v
        Assemble target AOT cache
                 |
                 v
      Validate with AOTMode=on
                 |
                 v
   Package app + matching cache + metadata
                 |
                 v
      Deploy with AOTMode=auto
                 |
                 v
       Measure startup and warm-up
~~~

Store metadata alongside the cache, for example:

~~~text
buildId: billing-42
jdkRelease: 26
os: linux
architecture: x86_64
applicationSha256: <checksum>
classpathSha256: <checksum-of-ordered-jar-list>
trainingProfile: smoke-startup-v3
collector: G1
cacheFile: app.aot
~~~

This is team-managed pipeline metadata, not a mandatory JVM format. Do not put secrets, tokens, private keys, or live business data into training metadata.

For multi-architecture images, build and publish caches per target. For example:

| Target | Application artifact | AOT cache |
|---|---|---|
| Linux x86-64 / JDK 26 | `billing-42.jar` + dependency set | `billing-42-jdk26-linux-x64.aot` |
| Linux AArch64 / JDK 26 | `billing-42.jar` + dependency set | `billing-42-jdk26-linux-arm64.aot` |
| Windows x86-64 / JDK 26 | `billing-42.jar` + dependency set | `billing-42-jdk26-windows-x64.aot` |

Do not generate a cache on an x64 build machine and bake it into an ARM64 image simply because Java bytecode is identical. Bytecode is cross-platform, whereas AOT caches have platform-specific constraints.

## 9. Rollout, fallback, and rollback

Deploy the application and its cache as an immutable pair. Never update JARs while retaining a cache from an older build, and never overwrite a cache file currently mapped by running production instances.

A safe rollout workflow:

1. Generate the new cache after build and dependency resolution complete.
2. Validate the cache on the exact target image/runtime using `AOTMode=on`.
3. Run smoke tests and compare startup/warm-up against runs without the cache.
4. Roll out a canary with `AOTMode=auto`.
5. Monitor AOT logs, startup errors, readiness times, and warm-up behavior.
6. Expand rollout once cache loading and performance gains are confirmed.
7. On rollback, revert both the application artifact and the matching cache from the prior build together.

If a cache fails to load in production under `auto`, the application can still start without AOT optimizations. Monitor logs to catch this condition; fallback does not mean the cache is working.

Measure startup and warm-up using a consistent methodology, identical heap/GC configs, identical workloads, and multiple iterations. Separate cold starts from warm starts because filesystem caches alter timings. Never draw performance conclusions from a single run.

## 10. Common errors when building target-specific caches

| Symptom | Cause | Remediation |
|---|---|---|
| Cache built on dev machine fails to load in container | OS/CPU, JDK, or classpath mismatch | Build the cache inside an image/runner matching the target |
| Cache unused after rebuilding JAR | Application or dependencies changed | Rebuild the cache for the new build |
| Training succeeds, but warm-up does not improve | Training workload skipped common paths | Add representative smoke flows and method profiling |
| One-step command runs out of RAM | Second assembly JVM uses its own heap | Split training and assembly or increase assembly memory |
| `AOTMode=on` reports incompatibility | Wrong target, missing file, or differing JVM options | Inspect `-Xlog:aot,class+path=info` and rebuild on the exact target |
| Cache skipped yet application still starts | `AOTMode=auto` fell back | Check logs and validate with `AOTMode=on` in staging |
| Switched from G1 to ZGC and object cache fails to load | Object cache format incompatible with collector/config | Build a streamable cache on JDK 26 and test with target collector |
| Production uses a different classpath than training | Dependencies or JAR order changed | Lock the JAR list and use the exact same classpath |
| Cache lacks classes for a new feature | Training did not exercise the new branch | Update the training workload and rebuild the cache |
| Certain options break `AOTClassLinking` compatibility | Runtime uses differing module/class loading options | Audit production options; consider disabling `AOTClassLinking` if appropriate |
| Deploying one shared cache across architectures | Confusing portable bytecode with portable caches | Build separate cache artifacts per OS/CPU target |

## 11. Pre-release AOT cache checklist

- [ ] Locked target build ID, dependency set, JDK release, OS, and CPU architecture.
- [ ] Training ran against the exact application artifact being deployed.
- [ ] Classpath is an explicit, ordered list of JARs with preserved timestamps.
- [ ] Production classpath is compatible with and a superset of the training classpath.
- [ ] Training workload covers startup paths and common runtime flows.
- [ ] Training creates no unintended production side effects.
- [ ] Selected one-step or three-phase workflow based on runner memory resources.
- [ ] If using one-step, budgeted heap for both the training JVM and assembly JVM.
- [ ] If split, created and read `AOTConfiguration` on compatible JDK/OS/CPU.
- [ ] If switching collectors or needing a GC-agnostic cache, built streamable format and tested on target collector.
- [ ] Checked JVM options, JVMTI agents, and `AOTClassLinking` constraints.
- [ ] `AOTMode=on` passes in CI/staging.
- [ ] Production uses `AOTMode=auto` to allow fallback if cache loading fails.
- [ ] Logs confirm the cache is actually loaded and used.
- [ ] Application and cache are packaged, deployed, and rolled back together.
- [ ] Dedicated cache built for each JDK release and OS/CPU architecture pair.
- [ ] Benchmarked cold start, warm start, and warm-up time under equivalent workloads.

## References

- [Java SE 26 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): cache compatibility scope, `auto`/`record`/`create`/`on` modes, `AOTCacheOutput`, `AOTConfiguration`, and diagnostics.
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache model, training, and consistency requirements between training and production.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): one-step cache creation via `AOTCacheOutput`.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): storing method profiling in the AOT cache.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): GC-agnostic object cache format in JDK 26.
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations — Inside Java](https://inside.java/2026/01/09/run-aot-cache/): training workloads, classpaths, timestamps, assembly resources, and cache inspection.
- [JDK 26 Release Notes — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html): confirms AOT object caching improvements for any garbage collector in JDK 26.
- [Performance Improvements in JDK 26 — Inside Java](https://inside.java/2026/06/09/jdk-26-performance-improvements/): trade-offs between mappable and streamable object caches.
