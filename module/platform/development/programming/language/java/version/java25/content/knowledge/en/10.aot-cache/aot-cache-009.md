# Identifying why a cache is incompatible, unused, or rejected

## 1. Goal and scope

This lesson belongs to the **AOT cache** chapter of the **JAVA_VERSION_JAVA25** module. Java 25 continues advancing startup and warm-up improvements for Java applications via the Ahead-of-Time (AOT) cache. Two major enhancements in JDK 25 are:

- **JEP 514 — Ahead-of-Time Command-Line Ergonomics:** simplifies cache creation via `-XX:AOTCacheOutput`.
- **JEP 515 — Ahead-of-Time Method Profiling:** adds method-execution profiles from the training run to the AOT cache so the JIT has optimization data right at the start of the next run.

The AOT cache was introduced in JDK 24 by JEP 483. In JDK 25, the cache supports both loaded/linked class info and method profiles. Used properly, applications can reduce class loading/linking work and shorten warm-up. However, a cache is built for **a specific application, a specific JDK, and a specific platform**. Changing artifacts, dependencies, JDK, or deployment environment can render the cache unsuitable.

This lesson focuses on the operational question: **why does a `.aot` file exist yet the JVM does not use it, uses it partially, or rejects loading it?** We will distinguish:

1. Cache was not requested or was disabled.
2. JVM could not locate or read the cache file.
3. Cache is incompatible with the application, JDK, OS/CPU, or JVM options.
4. Cache loaded, yet failed to cover needed classes/execution paths.
5. Cache is used, yet failed to improve startup as expected.
6. Training run did not represent the production workload.
7. Spring Boot build/deploy used the wrong JAR layout or classpath.

**Version boundaries:** the commands and behavior below target **HotSpot JDK 25**. Some constraints may be lifted in newer JDKs. Do not take commands from JDK 24 or a newer JDK and assume they apply verbatim to Java 25.

After this lesson, you can:

- Build caches using the single-step or three-phase workflow.
- Distinguish `AOTMode=auto`, `off`, `record`, `create`, and `on` in JDK 25.
- Use AOT logs to spot skipped or rejected caches.
- Verify consistency of JDK, application, classpath/module path, JAR timestamps, and JVM flags.
- Design training runs with representative workloads, including hot paths for JEP 515.
- Distinguish HotSpot AOT cache from Spring AOT processing, CDS archives, and GraalVM Native Image.
- Establish workflows to build, test, package, and replace caches per build.

## 2. What does the AOT cache do and not do?

### 2.1. What does the cache store in JDK 25?

An AOT cache is a container holding JVM artifacts collected or prepared before the application runs. In JDK 25, related optimizations include:

- Information about classes already read, parsed, loaded, and linked (*class loading and linking*).
- Heap objects shareable via the AOT cache mechanism.
- Method-execution profiles recorded during the training run per JEP 515, giving the JIT execution-behavior data before production runs start.

Method profiles are not a fixed native image of the entire application. The JIT can still collect data and optimize as production workloads change. The cache shifts part of the work earlier; it does not freeze the JVM's optimization decisions completely.

### 2.2. What the AOT cache is not

| Concept | Role | Relation to AOT cache |
|---|---|---|
| HotSpot AOT cache (`.aot`) | Caches artifacts for subsequent JVM runs | Main topic of this lesson |
| CDS archive (`.jsa`) | Class metadata/data sharing mechanism from earlier JDKs | Predecessor/related mechanism; on Java 25 prefer AOT cache where supported |
| Spring AOT processing | Analyzes application context and generates code/hints for Spring apps | Can be combined with JVM AOT cache, though it is a separate step |
| GraalVM Native Image | Compiles the application into a native executable | Not a HotSpot `.aot` file |
| JIT compilation | Dynamic compilation while the app runs | Can leverage method profiles saved in the AOT cache |

If an application ran Spring AOT processing without building a JVM AOT cache, that does **not** mean it uses a `.aot` file. Conversely, the JVM AOT cache does not generate Spring AOT configuration classes.

### 2.3. Why is the cache environment-specific?

Oracle JDK 25 ties an AOT cache to:

1. A specific application, identified via `-classpath`, `-jar`, or `--module-path`.
2. A specific JDK release.
3. A specific operating system and CPU architecture.

Therefore, `orders-service`'s cache is not a shared cache for `billing-service`. A cache built on Linux x86-64 cannot be carried over blindly to Windows or Linux ARM64. A cache from an older build should not be reused after changing code or dependencies.

A safe operational rule is **binding the cache to the exact build artifact and target platform**; whenever the build, JDK, or platform changes, regenerate the cache.

## 3. Understanding the cache creation workflow in JDK 25

The AOT cache has three logical phases:

~~~mermaid
flowchart LR
    T["Training run: execute representative workload"] --> C["AOT configuration: observations and statistics"]
    C --> A["Assembly: create .aot file"]
    A --> P["Production run: load cache"]
~~~

JEP 514 lets you combine training and assembly into one common command. The three-phase workflow remains helpful when controlling resources or separating environments.

### 3.1. One-step workflow: `AOTCacheOutput`

For a simple classpath application:

~~~bash
# Training + assembly in one command
java -XX:AOTCacheOutput=app.aot \
     -cp app.jar com.example.App
~~~

The JVM runs the app to record needed info. When the process exits, the JVM launches a second JVM for assembly and writes `app.aot`.

Next run:

~~~bash
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.App
~~~

In JDK 25, default `AOTMode=auto` switches to training when `AOTCacheOutput` is present; if no output path is given, the JVM tries loading a usable cache and, if none fits, runs without an AOT cache.

**Resource note:** the assembly JVM is a separate process. If the training run uses `-Xmx2g`, the assembly JVM may need a heap of the same size. A one-step cache build can need nearly double the configured heap, plus native memory and OS/container overhead. In memory-constrained containers, training may finish while assembly fails for lack of RAM.

Extra JVM options can be passed to the assembly process via `JDK_AOT_VM_OPTIONS`. Use this intentionally; do not pass flags altering the environment in ways that make assembly incompatible with production.

### 3.2. Three-phase workflow: controlling training and assembly separately

When resources are tight or you want to train in a near-production host and assemble on a machine with more RAM/CPU:

**Phase 1 — Training:**

~~~bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconfig \
     -cp app.jar com.example.App
~~~

Run a representative workload for the app. The JVM writes data into `app.aotconfig`.

**Phase 2 — Assembly:**

~~~bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconfig \
     -XX:AOTCache=app.aot \
     -cp app.jar
~~~

The JVM reads training config and produces `app.aot`. In this phase, the application's main class is not run like a production invocation.

**Phase 3 — Production:**

~~~bash
java -XX:AOTCache=app.aot \
     -cp app.jar com.example.App
~~~

Three phases separate training and assembly costs. Still, classpath, JDK, and platform must be managed consistently; never treat `.aotconfig` as a cache transferable to a different application.

### 3.3. Key AOT options in JDK 25

| Option | Role | Notes |
| --- | --- | --- |
| `-XX:AOTCacheOutput=app.aot` | Writes cache; in default mode runs training then assembly | Do not use with `-XX:AOTCache` |
| `-XX:AOTCache=app.aot` | Specifies cache to load in production; in `AOTMode=create` specifies output target | Path must be accessible |
| `-XX:AOTConfiguration=app.aotconfig` | Specifies training/assembly configuration file | `create` requires this file |
| `-XX:AOTMode=auto` | Default mode, automatically chooses record/on/off | Recommended for production needing fallback |
| `-XX:AOTMode=off` | Does not use AOT cache | Other AOT options are ignored |
| `-XX:AOTMode=record` | Runs training and records data | Needs output or configuration specified |
| `-XX:AOTMode=create` | Assembles from configuration file | Does not execute application main |
| `-XX:AOTMode=on` | Requires loading cache; exits on error | Used for diagnostics/fail-fast |

`-XX:AOTCache` and `-XX:AOTCacheOutput` must not be used simultaneously in the same command.

**Do not use `AOTMode=required` in JDK 25 examples.** Valid values listed in Java 25 documentation are `auto`, `off`, `record`, `create`, and `on`. Never take a mode name from another JDK's docs and apply it to JDK 25.

## 4. Distinguishing a rejected cache from an unused cache

An application starting normally does not prove the AOT cache loaded.

### 4.1. `auto` mode: can fall back silently

In JDK 25:

- If `AOTCacheOutput` is specified, `auto` switches to `record` to create the cache.
- If no output is specified and the cache can load, `auto` switches to `on`.
- If no loadable cache exists, `auto` switches to `off`.
- If a cache is rejected as incompatible or inaccessible, the JVM keeps running the application without using the cache.

This fits production when the app must keep serving even if the optimization fails to engage. Yet it also hides cache failures if you only monitor HTTP health or exit codes.

### 4.2. `on` mode: fail-fast for diagnostics

When testing a cache, use:

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -cp app.jar com.example.App
~~~

If the cache is missing or the environment fails requirements, the JVM reports an error and exits instead of silently running uncached. This mode is valuable in CI or compatibility tests.

Do not default to `AOTMode=on` in production if launchers, agents, or deployment platforms can inject JVM options outside the application's control. A monitoring flag added later could prevent the JVM from booting.

### 4.3. Status classification table

| Symptom | Meaning | How to check |
| --- | --- | --- |
| App runs, no cache logs | AOT may be off or not requested | Inspect command line and `AOTMode` |
| `auto` runs yet cache is skipped | Fell back to normal execution | Add `-Xlog:aot` |
| `on` errors at startup | Cache unloadable or incompatible | Read exact error log, check file and environment |
| Cache loads yet many classes load from JAR | Incomplete cache coverage or shifted classpath | Use `-Xlog:class+load` and verify training coverage |
| Cache used yet warm-up stays long | Method profiles mismatch workload or runtime still needs extra optimization | Inspect training run and JEP 515 |
| Cache build produces no output file | Training/assembly unfinished, wrong path, or out of resources | Check exit status, write permissions, and assembly logs |

## 5. Matrix of cache incompatibility causes

### 5.1. Application or dependencies changed

An AOT cache is tied to a specific application. The following changes warrant rebuilding the cache:

- Rebuilding JARs from new source.
- Changing classes or resources affecting application structure.
- Adding, removing, or bumping dependency versions.
- Changing executable JAR packaging or module path.
- Changing classpath order.
- Altering JAR timestamps when build/copy steps fail to preserve metadata.

Do not reuse a cache from a prior build merely because its filename is still `app.aot`. Filenames do not define application identity.

**Resolution:** in build pipelines, create the cache after the final artifact is packaged; bind the cache to build ID/digest and target platform. Whenever artifacts or dependencies change, rebuild the cache with the build.

### 5.2. Mismatched JDK or vendor/build

The cache must be created and used with compatible JDKs. Do not assume sharing major version `25` suffices if training and production use different JDK distributions/builds.

Check:

~~~bash
java -version
java -XshowSettings:properties -version
~~~

In pipelines, record:

- JDK vendor.
- JDK version/build.
- Path to `java` binary.
- JVM options.
- Container base image.

A common mistake is building the cache with a JDK in a build container while the production image pulls `java` from a different distribution or patch level. Keep the exact same JDK build for cache creation and deployment per environment compatibility rules.

### 5.3. Different OS or CPU architecture

An AOT cache is not portable across platforms. For example:

| Training | Production | Decision |
| --- | --- | --- |
| Linux x86-64 | Linux x86-64 same JDK | Usable if other conditions match |
| Linux x86-64 | Linux AArch64 | Build separate cache for AArch64 |
| Linux | Windows | Build separate cache |
| Developer macOS machine | Linux container | Do not reuse macOS cache |
| JDK 25 | JDK 26 | Build new cache for target JDK |

In multi-architecture CI, build separate caches per target, e.g. `app-linux-amd64.aot` and `app-linux-arm64.aot`. Never push one shared cache file to every node.

### 5.4. Classpath, module path, and JAR order

This is a very common cause, especially for Spring Boot apps.

For classpaths:

- Use a stable list of JARs.
- Avoid directory entries, `*` wildcards, and nested JARs in cache workflows.
- Preserve JAR order between training and production.
- Preserve JAR timestamps.
- Production should use the same classpath (or a superset per Spring Framework guidance); appended entries at the end are not considered cached.

For module paths, check whether the module list and launch method match cache creation.

**Error-prone example:**

~~~bash
# Training
java -XX:AOTCacheOutput=app.aot \
     -cp "lib/*:app.jar" com.example.App

# Production
java -XX:AOTCache=app.aot \
     -cp "app.jar:lib/*" com.example.App
~~~

Wildcard expansion and ordering can vary across runs. Use an explicit, stable classpath in build and deploy scripts.

On Windows, classpath entries are separated by semicolons (`;`); Linux/macOS use colons (`:`). Never copy classpath strings verbatim from one OS to another.

### 5.5. Incompatible JVM options or JVMTI agents

An AOT cache is an optimization; it does not guarantee compatibility with every JVM flag or every agent modifying classes at runtime.

One cause cited in Oracle documentation is JVMTI options/agents that alter class loading. For instance, agents calling `AddToBootstrapClassLoaderSearch` or `AddToSystemClassLoaderSearch` can invalidate cache conditions.

Inspect:

- `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and options injected by containers.
- `-javaagent` or native JVMTI agents.
- Bytecode patching/transformation flags.
- Differences between training and production JVM options.
- `AOTClassLinking` and its limits if used.

Do not strip monitoring agents from production just to make the cache work without assessing security/observability needs. First test loading the cache with the real configuration, then isolate options one by one in a test environment to pinpoint the exact conflict.

### 5.6. Garbage collectors and JDK 25-specific limits

In JDK 25, the AOT cache does not yet support ZGC. If production uses ZGC, do not assume the cache will work as it does with G1/Parallel GC.

This is a version-specific limit: JDK 26 introduces JEP 516, enabling AOT object caching with any GC. Therefore, on JDK 25 check your collector; when upgrading to JDK 26 or later, consult the target release docs instead of keeping the old restriction.

Do not switch production collectors solely to force a cache to work without benchmarking pause times and throughput. Weigh the collector fit for your workload against real AOT gains.

### 5.7. Missing file, wrong path, or access permissions

Simple cases often mistaken for compatibility errors:

- Relative paths resolved from a different working directory.
- Cache not yet created because training/assembly never finished.
- Assembly process lacked directory write permissions.
- Production container lacks the `.aot` file.
- File mounted read-only or application user lacks read permissions.
- Pipeline renamed or pruned the cache artifact.
- Cache written to a temp folder while deployment points elsewhere.

Prefer absolute paths in production:

~~~bash
java -XX:AOTCache=/opt/app/cache/app.aot \
     -XX:AOTMode=auto \
     -jar /opt/app/app.jar
~~~

Verify the file beforehand using OS tools (`ls -l`, `stat` on Linux/macOS, or `Get-Item` in PowerShell), and confirm the JVM user has read permission.

## 6. Training run does not represent production

### 6.1. Why does training coverage matter?

JEP 515 lets the cache retain method-execution profiles from the training run. If training only starts the app and exits, post-startup processing paths may go unrepresented.

Suppose a Spring Boot service has:

- Login API.
- Data read API.
- Order creation API.
- Pricing calculation API.
- Payment API.
- Background event worker.

If training hits only health checks, hot methods in order creation/payment flows remain largely unobserved. The cache may still load, yet warm-up benefits fall short.

### 6.2. Designing a representative workload

A training plan should include:

1. Realistic startup and initialization paths.
2. Popular requests.
3. Frequent business branches.
4. Framework/serializer/client components actually used.
5. Key background tasks if running in the same process.
6. Representative input data free of production secrets.
7. Enough duration to execute paths needing profiles.

You do not need to run full stress tests, regression suites, or heavy test frameworks that only load classes never used in production. An oversized cache packed with unrelated classes can raise footprint and lower effectiveness.

### 6.3. When should you not rely solely on `spring.context.exit=onRefresh`?

Spring Framework provides a mode to exit after `ApplicationContext` refresh:

~~~bash
java -XX:AOTCacheOutput=app.aot \
     -Dspring.context.exit=onRefresh \
     -jar application.jar
~~~

This helps record class loading/initialization during startup. However, with Java 25, the AOT cache also holds method profiles. If the goal is reducing warm-up once serving requests, training that exits right after refresh will miss business execution.

Pick one of two clear goals:

- **Startup-focused cache:** training targets context initialization and eager singletons.
- **Startup + warm-up cache:** training continues running a production-like workload after the context is ready.

Do not compare these two caches by a single number without noting workload differences.

## 7. Ordered diagnostic workflow

~~~mermaid
flowchart TD
    A["App runs yet cache has no effect"] --> B["Verify .aot file exists and is readable"]
    B --> C{"AOTMode=auto?"}
    C -->|Yes| D["Enable -Xlog:aot to observe fallback or cache load"]
    C -->|No| E["Use AOTMode=on for fail-fast"]
    D --> F["Check JDK / OS / CPU / application identity"]
    E --> F
    F --> G["Check classpath, JAR order, timestamps, module path"]
    G --> H["Check JVM options, JVMTI agents, GC"]
    H --> I["Check training workload and class coverage"]
    I --> J["Rebuild cache from exact build and target platform"]
    J --> K["Re-measure startup, warm-up, and class loading"]
~~~

### Step 1 — Confirm the cache actually exists

Check:

- `.aot` file exists.
- File size is greater than 0.
- Owner/ACL permits the JVM to read it.
- Command-line path points to the exact file.
- File was produced after training and assembly finished cleanly.

### Step 2 — Separate auto fallback from fail-fast

Production typically uses:

~~~bash
java -XX:AOTCache=/opt/app/cache/app.aot \
     -XX:AOTMode=auto \
     -Xlog:aot \
     -jar /opt/app/app.jar
~~~

In test environments:

~~~bash
java -XX:AOTCache=/opt/app/cache/app.aot \
     -XX:AOTMode=on \
     -Xlog:aot \
     -jar /opt/app/app.jar
~~~

If `auto` runs fine while `on` fails, treat it as a cache compatibility issue rather than an application logic bug.

### Step 3 — Compare runtime fingerprints

Record from both training and production:

| Attribute | Must match? | How to verify |
| --- | --- | --- |
| JDK release/build and vendor | Yes, matching JDK build is safest | `java -version` |
| OS and CPU architecture | Yes | `uname -a`, `uname -m`; Windows check System Information |
| Application artifact | Yes | Build ID/SHA-256 of JAR |
| Classpath/module path | Must be compatible and preserve order | Record full command line |
| JAR timestamps | Preserved | `stat`/`Get-Item` |
| JVM options | Must be compatible | `jcmd VM.command_line`, container config |
| JVMTI agents | Avoid agents altering class loading incompatibly | Check `-javaagent`, `-agentlib` |
| Garbage collector | JDK 25 does not use AOT cache with ZGC | Check GC flags |

### Step 4 — Enable AOT and class-loading logs

To find why a cache fails to load:

~~~bash
java -XX:AOTCache=app.aot \
     -XX:AOTMode=auto \
     -Xlog:aot \
     -Xlog:class+load=info:file=class-load.log \
     -cp app.jar com.example.App
~~~

`-Xlog:aot` shows cache-related messages. `-Xlog:class+load=info` logs class-loading sources; classes loaded from cache usually show source `shared objects file`.

Do not stop after finding a single `AOT cache loaded` line. Also check which classes were uncached and why. A cache can load yet cover only part of the application.

### Step 5 — Inspect the JVM's effective command line

While the application is running:

~~~bash
jcmd -l
jcmd <pid> VM.command_line
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Replace `<pid>` with the actual process ID. `VM.command_line` helps uncover flags injected by containers, service managers, or deployment environments absent from local scripts.

### Step 6 — Rebuild the cache and re-measure

After fixing the environment:

1. Delete the stale cache from build output or rename the file.
2. Build the exact final artifact.
3. Run training with the target's JDK/OS/CPU.
4. Exercise a representative workload.
5. Wait for assembly to finish and confirm the `.aot` file.
6. Test with `AOTMode=on`.
7. Benchmark startup/warm-up multiple times against an uncached baseline.
8. Publish the cache only with the verified build/platform.

## 8. Common errors and resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `AOT cache file does not exist` | Wrong path, never built, or artifact not copied | Check path, permissions, and artifact pipeline |
| `AOT cache cannot be loaded` | App/JDK/OS/CPU incompatible | Rebuild on exact build and target |
| `auto` shows no error yet startup doesn't improve | JVM fell back to uncached mode | Add `-Xlog:aot`, try `AOTMode=on` |
| `on` exits right at startup | Cache rejected or incompatible option | Read logs and compare runtime fingerprints |
| Some classes not loaded from cache | Training didn't load them or classpath drifted | Expand workload, inspect class-load log |
| Cache works locally yet fails in container | Different JDK/architecture/working dir/permissions | Compare image, user, JDK build, and paths |
| Cache created yet assembly OOMs | Secondary assembly JVM needs heap and native memory | Split record/create into three phases or raise memory limit |
| Cache lacks useful method profiles | Training didn't run business paths | Run production-like training |
| Cache stops working after JDK upgrade | Cache tied to JDK release | Rebuild cache for target JDK |
| Cache skipped after adding library | Application classpath changed | Rebuild cache after dependency resolution |
| Cache works with G1 yet fails with ZGC on JDK 25 | JDK 25 lacks AOT cache support for ZGC | Use supported GC config or upgrade to JDK with JEP 516 after evaluation |
| Spring Boot executable JAR ignores cache | Nested JAR/layout fails class-loading rules | Extract executable JAR and train/use same extracted form |
| Cache file empty or missing after stopping training | JVM killed or assembly unfinished | Wait for clean shutdown or use `jcmd AOT.end_recording` |

## 9. Spring Boot case: extracted JAR and cache mismatch

The AOT cache is a JVM feature, yet Spring Boot's executable JAR structure directly impacts class loading.

### 9.1. Using extracted form

For Spring Boot versions supporting tools jarmode, the basic workflow:

~~~bash
# Extract executable JAR
java -Djarmode=tools -jar my-app.jar extract --destination application

cd application

# Training + cache creation
java -XX:AOTCacheOutput=app.aot \
     -Dspring.context.exit=onRefresh \
     -jar my-app.jar
~~~

Production:

~~~bash
java -XX:AOTCache=app.aot -jar my-app.jar
~~~

You must run the cache with **the exact same extracted application form**. Never build a cache from an extracted layout and then switch to running a nested executable JAR under a different class-loading layout.

### 9.2. Improving warm-up as well

In Java 25, method profiles are stored in the AOT cache per JEP 515. Using only `spring.context.exit=onRefresh` focuses training on startup and can miss hot methods once the app handles requests.

To improve warm-up too:

1. Start the application using the exact extracted layout.
2. Run a near-production workload (popular APIs, serialization, business paths, client initialization).
3. End training cleanly so the cache is written.
4. Use the cache with the same artifact, JDK, and platform.
5. Measure startup and time to reach target throughput/latency.

Do not use heavy full integration/regression suites as default training if they load many classes absent in production. Pick a purposeful smoke workflow.

### 9.3. Spring Boot 3.x and 4.x

JVM AOT cache support requires Java 25+. Different Spring Boot releases have their own packaging/extract instructions. Consult the docs for your exact Spring Boot release; do not copy jarmode flags or directory structures from another major version without verifying.

With Java 25+, Spring Boot recommends AOT cache when possible. CDS still exists in the JDK, yet older CDS guides should not serve as the default path for new Java 25 applications.

## 10. Training caches for long-running apps and ending recording

A training run may be a server application that does not exit on its own after serving requests. When the JVM starts with `-XX:AOTCacheOutput` or `-XX:AOTMode=record`, you can actively end recording using `jcmd`:

~~~bash
jcmd <pid> AOT.end_recording
~~~

This ends AOT training and writes results to the file specified by `-XX:AOTConfiguration` and/or `-XX:AOTCacheOutput`.

Requirements:

- The JVM must have launched in AOT training mode.
- `jcmd` must run on the same host with matching effective user/group.
- Verify output and cache file after the command completes.
- Never run this command on live production processes outside controlled operational plans.

If the training process exits normally, the JVM can also finish recording on shutdown. Avoid `kill -9`, forced termination, or container eviction before the cache finishes writing.

## 11. Measuring whether the cache actually helps

A successfully loaded cache does not guarantee noticeable user-facing gains. Measure at least three groups:

| Metric | Question | How to measure |
| --- | --- | --- |
| Startup time | From JVM start until app is ready | Startup logs, readiness probes, or benchmark harness |
| Warm-up time | How long until steady throughput/latency | Run representative load and track metrics over time |
| Cache coverage | How many classes/method profiles actually help | `-Xlog:class+load`, AOT logs, and training JFR |

### 11.1. Designing A/B measurements

Compare at least two configurations:

- Baseline: without cache (`-XX:AOTMode=off`).
- Candidate: with cache (`-XX:AOTCache=app.aot`).

Keep identical:

- JDK build and JVM options.
- OS/CPU and container limits.
- Artifact and classpath.
- GC, heap size, environment variables.
- Startup readiness criteria and workload.
- Run counts, machine state, and outlier handling.

Run multiple iterations and compare medians/percentiles, never concluding from a single startup. Separate JVM startup time from waits on databases/networks/service dependencies; a JVM cache does not eliminate external service latency.

### 11.2. When the cache does not help much

Several valid reasons:

- Most startup time goes to database migrations, remote config, networking, or external services.
- Training workload was unrepresentative, yielding unhelpful method profiles.
- Startup is already very brief and class loading/linking is not the bottleneck.
- Cache covers only part of the classpath.
- Production workload differs substantially from training.
- Time to peak performance matters little for long-lived processes.
- Cost of building, storing, and distributing caches exceeds real benefits.

In these cases, do not pile on arbitrary JVM flags. Use profilers/JFR to find the real bottleneck before investing in AOT caching.

## 12. Recommended CI/CD workflow

~~~mermaid
flowchart TD
    A["Build application artifact"] --> B["Resolve dependencies and target platform"]
    B --> C["Production-like training run on JDK 25"]
    C --> D["Assembly builds .aot"]
    D --> E["Smoke test with AOTMode=on"]
    E --> F{"Cache loads successfully?"}
    F -->|No| G["Fail cache job, save logs and fingerprint"]
    F -->|Yes| H["Benchmark startup/warm-up"]
    H --> I["Publish app + cache by build/platform"]
    I --> J["Deploy with AOTMode=auto"]
    J --> K["Monitor AOT logs and startup metrics"]
~~~

A pipeline can attach metadata:

~~~yaml
application:
  build-id: <commit-or-build-id>
  artifact-sha256: <sha256>
  classpath-fingerprint: <ordered-list-or-hash>

runtime:
  java-vendor: <vendor>
  java-version: <exact-build>
  os: <os-name-and-version>
  architecture: <cpu-architecture>
  gc: <collector>
  jvm-options: <normalized-options>

aot:
  cache-file: app.aot
  training-profile: <workflow-id>
  created-at: <timestamp>
  validation: passed
~~~

This is a CI artifact metadata template, not a standard JVM config file. Use it to prevent stale or cross-architecture caches from deploying by mistake.

**Recommended policy:**

- Build the cache after dependency resolution and packaging complete.
- Version caches by artifact digest + JDK build + OS/architecture.
- Run smoke tests with `AOTMode=on` in CI to catch compatibility errors.
- Use `AOTMode=auto` in production when keeping the app running despite rejected caches is preferred.
- Monitor AOT logs and startup metrics to detect fallbacks.
- When a cache fails, retain training/production logs and metadata for reproduction.

## 13. Troubleshooting checklist

### When the JVM does not load the cache

- [ ] `.aot` file exists and is non-empty.
- [ ] Cache path is exact and readable by the JVM.
- [ ] Training and production use the exact same JDK build.
- [ ] OS and CPU architecture are compatible.
- [ ] Application artifact has not changed since training.
- [ ] Classpath/module path and JAR order match.
- [ ] JAR timestamps are preserved.
- [ ] No unsuitable wildcards, directories, or nested JARs.
- [ ] JVM options/JVMTI agents do not alter class loading.
- [ ] GC is supported on the current JDK.
- [ ] Tested `AOTMode=on` in a diagnostic environment.
- [ ] Enabled `-Xlog:aot`.

### When the cache loads yet performance does not improve

- [ ] Training workload includes representative startup and business paths.
- [ ] Hot methods needing optimization were exercised.
- [ ] Class-loading logs reviewed to assess cache coverage.
- [ ] JVM startup separated from database/network initialization.
- [ ] Multiple runs measured against an uncached baseline.
- [ ] Warm-up profiles and time to target throughput/latency compared.
- [ ] Test-only classes and unused workloads kept out of training.

## 14. Comprehensive hands-on lab

**Scenario:** a Java 25 application runs in a container. Locally `app.aot` builds fine, yet production shows no startup gain. Adding `AOTMode=on` makes the JVM report the cache cannot load.

### Part A — Reproducing baseline

1. Check `java -version`, vendor, and build.
2. Record command line, classpath, JAR timestamps, OS, and CPU.
3. Run the application uncached for a startup baseline.
4. Create a cache with `-XX:AOTCacheOutput=app.aot`.
5. Confirm the file exists after training and assembly finish.

**Pass** when full training-environment metadata is captured and a valid cache file exists.

### Part B — Reproducing mismatch errors

Vary one factor at a time in a test environment:

1. Use a different JDK build.
2. Change JAR order in the classpath.
3. Swap one dependency for a different version.
4. Change OS/architecture if an environment is available.
5. Add a JVMTI/Java agent transforming classes.
6. Use ZGC on JDK 25.

For each run, save AOT logs and distinguish errors causing cache rejection from those only shrinking cache coverage.

**Pass** when distinct symptoms are not lumped under one generic “broken cache” label.

### Part C — Remediation

1. Rebuild the cache on the exact JDK/platform.
2. Use a stable classpath and preserve timestamps.
3. Remove incompatible options/agents in tests, or confirm another production strategy.
4. Add a representative workload to training.
5. Verify with `AOTMode=on`.
6. Re-run production mode with `auto` and inspect logs.

**Pass** with evidence the cache loads and required classes load from the cache.

### Part D — Evaluating benefits

1. Run multiple iterations with cache off.
2. Run multiple iterations with cache on.
3. Compare median startup, warm-up, and class coverage.
4. Analyze remaining time attributable to external dependencies.
5. Decide whether to keep or drop the cache based on measurements.

**Pass** when conclusions reflect the measured workload and environment without assuming a cache always speeds up every app.

## 15. Self-assessment questions

1. In which JDK and JEP was the AOT cache introduced?
2. How does JEP 514 change cache creation in Java 25?
3. What data does JEP 515 add and which phase does it affect?
4. Why can't one `.aot` file be shared across all applications?
5. Which environment attributes must stay consistent between training and production?
6. How does `AOTMode=auto` differ from `AOTMode=on` when a cache fails to load?
7. Why might an app run fine while its cache was actually rejected?
8. How do you check whether a cache actually loaded?
9. Why can classpath order and JAR timestamps affect the cache?
10. Why avoid wildcards or direct class directories in Spring AOT cache workflows?
11. Why might health-check-only training fail to improve warm-up?
12. Does JEP 515 eliminate JIT runtime profiling?
13. When should the three-phase workflow be used instead of one-step `AOTCacheOutput`?
14. Why can one-step cache creation need nearly double the heap?
15. What role does `JDK_AOT_VM_OPTIONS` play?
16. When is `jcmd AOT.end_recording` useful?
17. Why shouldn't JDK 25 use AOT caches with ZGC?
18. What are the differences between HotSpot AOT cache, Spring AOT processing, and GraalVM Native Image?
19. How should a pipeline handle the cache when upgrading the JDK or changing dependencies?
20. Why run A/B startup/warm-up measurements before deciding to keep the cache?

## References

- [Oracle JDK 25 — The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): modes, options, compatibility limits, fallback, and logging.
- [Oracle JDK 25 — The jcmd Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `AOT.end_recording` command and JVM diagnostics.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): JEP 514 and JEP 515.
- [OpenJDK JEP 483 — Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483): AOT cache foundation.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): one-step cache creation workflow.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): method profiles in the cache.
- [Inside Java — Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): training, assembly, workloads, memory, and cache diagnostics.
- [Spring Framework 7.1 — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): classpath, JAR timestamps, extracted layout, and method profiles.
- [Spring Boot 4.2 — AOT Cache](https://docs.spring.io/spring-boot/reference/packaging/aot-cache.html): extracting and using AOT caches for executable JARs.
