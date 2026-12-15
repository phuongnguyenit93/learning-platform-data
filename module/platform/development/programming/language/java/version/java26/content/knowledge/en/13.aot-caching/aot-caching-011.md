# Regenerating when code, dependencies, or environment become incompatible

An AOT cache is valuable only when generated from the exact matching application version and compatible runtime environment. When application code is rebuilt, library dependencies change, the JDK is upgraded, or the deployment platform switches to another OS/CPU architecture, the cache must be regenerated. Using a stale cache can cause the JVM to reject loading it; in some cases, diagnostic settings or agents also alter compatibility conditions.

AOT cache is a HotSpot JVM optimization intended to reduce startup and warm-up times. It stores pre-prepared artifacts, such as loaded/linked classes, cached JDK objects, and method profiling data in supporting JDKs. It is not a native image: the application still runs on the JVM, and the JIT continues optimizing at runtime.

This lesson focuses on determining whether a cache is stale, distinguishing changes that require regeneration from changes that merely make the training workload less representative, and building a release workflow that pairs each cache with the exact application build.

AOT cache is a HotSpot JVM feature, not a Java SE preview or incubator API; `--enable-preview` is not needed. The `-XX` options used to create and load the cache are HotSpot-specific, so check documentation for the exact JVM you deploy. JEP 483 introduced AOT class loading/linking in JDK 24, JEP 515 added method profiling in JDK 25, and JEP 516 expanded object caching to work with any GC in JDK 26.

## 1. What does an AOT cache depend on?

According to the JDK 26 `java` command documentation, an AOT cache is tied to three main factors:

1. **The application**, identified via classpath, JAR, or module path.
2. **The JDK release** used to create and load the cache.
3. **The operating system and CPU architecture** of the platform.

If any of these factors change, the AOT cache must be regenerated. Additionally, some incompatible JVM options can prevent the cache from loading, such as certain JVMTI agents interfering with class loading.

| Change | Impact | Action |
|---|---|---|
| Modifying source code and repackaging the JAR | Application class contents change | Regenerate the cache for the new build |
| Adding, removing, changing version, or reordering dependency JARs | Classpath and cacheable class set change | Regenerate the cache |
| Changing JDK release, e.g., JDK 26 to JDK 27 | Cache is tied to the JDK release that created it | Regenerate using the target JDK |
| Changing OS or CPU architecture, e.g., Linux x64 to Windows ARM64 | Cache platform is no longer compatible | Regenerate on the target platform |
| Adding agents or JVM options that modify/transform classes | May violate training and production conditions | Check logs; regenerate the cache with matching runtime settings |
| Changing only environment variables unrelated to classpath/JDK/platform | Does not automatically invalidate the cache format, but may change app execution paths | Re-evaluate training coverage; regenerate if startup/hot paths change significantly |
| Changing garbage collector on JDK 26 | JEP 516 adds a GC-agnostic object format, yet caches can also use a GC-dependent memory-mapped format | Check the cache format; if sharing across GCs is needed, build a streamable cache or regenerate on the target collector |

A safe rule for pipelines is to bind a cache to one specific build and never reuse it once the build or dependency set has changed. When unsure whether a change breaks compatibility, regenerating the cache is usually less risky than shipping an old cache.

## 2. Distinguishing an incompatible cache from unrepresentative training

These two situations can manifest differently:

- **Incompatible:** The JVM cannot load the cache because the application, JDK, OS/CPU, or runtime options do not match. The cache must be regenerated for the new environment.
- **Unrepresentative training:** The cache still loads, yet training did not exercise the classes or methods that the current application version frequently uses. The application still runs, though startup/warm-up benefits may be lower.

For example, a new build adds a report-export feature. If training does not exercise the report-export flow, the cache may lack classes loaded exclusively for that flow. That is primarily a training-coverage issue. However, since code and dependencies changed, the cache should still be regenerated for the new build.

A configuration change should also be evaluated from both angles. Changing an external service URL usually does not alter the classpath. Yet if the new configuration enables a module or plugin that loads extra classes at startup, training should run with production-like configuration so the cache covers the right path.

## 3. Creating the cache after every application build

JEP 514 in JDK 25 simplified AOT cache creation with the `-XX:AOTCacheOutput` option. In JDK 26, single-command usage still applies:

~~~sh
# Training run and assembly in a single workflow
java -XX:AOTCacheOutput=app.aot -jar app.jar
~~~

The JVM runs the application to collect training data, then launches a second JVM to create `app.aot` when the training process finishes. In JDK 26, `AOTMode` defaults to `auto`; when `AOTCacheOutput` is present, the JVM switches to `record` mode and runs the subsequent assembly step.

The cache file is written when the training JVM exits. For long-running services, provide a controlled way to end the training session after running sufficient representative workflows; if the process does not exit, cache creation does not complete.

When deploying with the build:

~~~sh
# Production run
java -XX:AOTCache=app.aot -jar app.jar
~~~

Do not reuse `app.aot` after replacing `app.jar` or dependencies. Build a new cache in the pipeline after finishing the build, packaging dependencies, and fixing the target JDK/platform.

For applications using a classpath rather than an executable JAR, use the exact same list of JARs in the exact same order in training and production. Avoid putting class directories, wildcards, or nested JARs on the cache-creation classpath. Preserve JAR timestamps between training and production; some frameworks and packaging flows rely on that condition to identify artifacts properly.

## 4. Separating training and assembly when RAM is limited

The one-step command is convenient, but the second JVM performing assembly has its own heap. In memory-constrained environments, combined heap demand for training and assembly can be roughly double the heap configured for each process.

You can split into three phases to run training and assembly in two different environments:

### 4.1. Training phase

~~~sh
java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=app.aotconfig \
  -cp app.jar \
  com.example.Main
~~~

The application runs with a representative workload. The JVM writes information to `app.aotconfig`. This phase executes the real application, so use a test/staging environment with appropriate data and supporting services.

### 4.2. Assembly phase

~~~sh
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCache=app.aot \
  -cp app.jar
~~~

The JVM reads the training configuration and creates `app.aot`. The application is not run again during assembly. Use a JDK release, OS/CPU, and application artifact compatible with the training phase.

### 4.3. Production phase

~~~sh
java \
  -XX:AOTCache=app.aot \
  -cp app.jar \
  com.example.Main
~~~

Production uses the cache generated alongside the application. Keep the configuration and cache files in the artifact pipeline to trace which build they belong to.

With JDK 26, `-XX:AOTCache` can be used in `create` mode to specify the output cache file. This is the syntax of the current AOT mode; do not copy commands from older JDK guides without checking the target JDK's man page.

## 5. Selecting an appropriate training workload

A cache records only what the JVM observes during training. A startup that is too short may miss important flows; an overly broad test suite may load many classes unused in production and bloat the cache beyond what is necessary.

A good training workflow should:

- Run the exact application version and dependencies to be released.
- Use the same JDK release and OS/CPU architecture as production.
- Exercise common startup paths, such as building the application context, initializing singletons, registering handlers, and loading configuration.
- Run part of a production-like workflow so method profiling captures useful data.
- Avoid heavy test frameworks or rare branches absent from real workloads.
- Not use mocks that alter class-loading structures in ways far removed from production.
- Use the same classpath, same JAR order, and preserve JAR timestamps.

Since JDK 25, JEP 515 includes method profiling in the AOT cache. Thus, training affects not only which classes are preloaded but also data on frequently called methods. Training that omits primary business flows can reduce warm-up benefits even if the cache still loads successfully.

If the application has multiple startup modes, build a representative training set covering key production modes. There is no need to force loading every class in the entire test suite; the goal is a compact cache reflecting the actual workload that will run.

## 6. When do environment changes force regeneration?

### 6.1. Upgrading the JDK

An AOT cache is created for a specific JDK release. When moving from JDK 26 to JDK 27, regenerate the cache with JDK 27. Do not load a cache created by JDK 26 on JDK 27.

In pipelines, generate the cache after selecting the exact JDK runtime to deploy. If changing JDK vendor or build even within the same feature release, regenerate and test against the final runtime to avoid depending on implementation differences.

### 6.2. Changing code and dependencies

Cases requiring regeneration:

- Recompiling application classes.
- Replacing the executable JAR.
- Adding or removing dependencies.
- Upgrading frameworks, logging libraries, drivers, or modules.
- Changing classpath order.
- Modifying JAR contents even while keeping the filename unchanged.

An old cache file may no longer match the set of classes or metadata the JVM sees at runtime. Treat each immutable build as a release unit with its own dedicated cache.

### 6.3. Changing OS or CPU architecture

Do not transfer caches across platforms such as Linux x64, Windows x64, and Linux AArch64. Build the cache on the exact deployment platform or a build environment compatible with the target platform.

If the system releases for multiple architectures, maintain a dedicated cache for each OS/CPU architecture combination. Do not place one shared cache across images/containers running on different platforms.

### 6.4. Changing the garbage collector in JDK 26

Before JDK 26, object caching in the AOT cache used a collector-dependent memory format; this restricted using cached objects with ZGC. JEP 516 adds a GC-agnostic (streamable) format: the JVM reads objects as a stream and materializes them into the heap in a manner suited to the active collector. Consequently, JDK 26 supports AOT object caching with any GC, including G1, Parallel GC, Serial GC, and ZGC.

However, distinguish two object cache forms:

- **GC-specific / memory-mapped**: can start very fast when the cache is already in the filesystem cache, but depends on how the collector represents objects and references.
- **GC-agnostic / streamable**: flexible across collectors; the JVM loads objects sequentially and may use additional CPU to materialize objects.

If training and production use different collectors, do not assume a memory-mapped cache built under the old collector can be used as-is. When cross-GC portability is needed, build a streamable cache using the HotSpot JDK 26 option:

~~~sh
java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=app.aotconfig \
  -XX:AOTCache=app.aot \
  -XX:+AOTStreamableObjects \
  -cp app.jar
~~~

Then validate on the target collector with `AOTMode=on` and re-measure startup/warm-up. If sharing a cache across collectors is unnecessary, the default memory-mappable format may be better suited for warm starts; choose based on the real environment and benchmark numbers.

## 7. JVM options that can prevent the cache from loading

An AOT cache is not compatible with every combination of JVM options. Some JVMTI agents can add or modify classes during startup; options such as `AOTClassLinking` also have their own usage conditions. When `AOTMode` is specified on the command line, `AOTClassLinking` is enabled automatically unless explicitly disabled with `-XX:-AOTClassLinking`; caches created with class linking can be constrained by certain production options. Additionally, do not pass both `-XX:AOTCache` and `-XX:AOTCacheOutput` in the same command.

If the production application runs with agents or diagnostic options differing from training, check compatibility. Do not assume that merely matching the JAR means the cache will load.

For strict checking, run:

~~~sh
java \
  -XX:AOTCache=app.aot \
  -XX:AOTMode=on \
  -Xlog:aot \
  -jar app.jar
~~~

`AOTMode=on` requires the JVM to load the cache; if the cache does not exist or is incompatible, the JVM reports an error and stops. Use this for checks in CI/staging or debugging.

For production, prefer the default `auto` mode:

~~~sh
java \
  -XX:AOTCache=app.aot \
  -XX:AOTMode=auto \
  -Xlog:aot,class+path=info \
  -jar app.jar
~~~

If the cache fails to load, `auto` lets the application continue running without using the cache. This mode is more suitable when availability takes priority; logs show whether the cache was used or skipped.

Do not use `AOTMode=on` as a standard production configuration if the application must still run when the cache fails. Use it as a fail-fast check prior to release.

## 8. Verifying the cache was actually used

An application starting successfully does not mean the AOT cache was loaded. In `auto` mode, the JVM can skip the cache and still run normally.

Enable logging:

~~~sh
java \
  -XX:AOTCache=app.aot \
  -Xlog:aot,class+path=info \
  -jar app.jar
~~~

Inspect AOT messages and class-loading sources. Classes loaded from a shared objects file indicate the JVM is using data saved in the archive/cache. If logs report the cache was skipped, check:

- JDK release and vendor/build.
- OS/CPU architecture.
- Path, read permissions, and integrity of the `.aot` file.
- Classpath or module path and JAR order.
- JAR timestamps.
- JVM options, JVMTI agents, and `AOTClassLinking` configuration.
- Whether the application was rebuilt after training.

You can compare startup times across warm/cold runs, keeping system conditions equivalent. A successfully loaded cache can still yield no improvement if training was unrepresentative or startup is bottlenecked by I/O, network, or external service initialization.

## 9. Defining per-build cache rules in CI/CD

A traceable pipeline should produce the cache as an artifact bound to a build:

~~~text
Build application
      |
      v
Resolve dependency set
      |
      v
Select JDK + OS/CPU target
      |
      v
Run representative training
      |
      v
Assemble AOT cache
      |
      v
Validate with AOTMode=on
      |
      v
Publish application + matching cache
      |
      v
Deploy with AOTMode=auto
~~~

Cache filenames should reflect the build and platform, for example:

~~~text
app-2026.11.27-build42-jdk26-linux-x64.aot
app-2026.11.27-build42-jdk26-linux-arm64.aot
~~~

Do not overwrite a cache currently used by a production version. Build a new artifact, validate the cache with the application package, and deploy them as a pair. When rolling back the application, roll back the exact cache built for that build.

In the pipeline, store release metadata alongside the cache file: commit/build ID, JAR checksums, ordered dependency list, JDK vendor/version, OS, and CPU architecture. This metadata helps pinpoint why a cache is stale without guessing from the filename.

## 10. Notes for Spring Boot and nested executable JARs

Some executable JARs use nested JARs and custom class loaders. AOT cache requires an appropriate classpath; therefore, do not assume every way of running an executable JAR produces an effective cache.

For Spring Boot, current documentation recommends using the extracted application layout so dependencies become a standard list of JARs. When creating the cache, training and production must use the same layout and classpath. If using a superset classpath, JARs appended at the end can run yet will not be cached; when the application's dependency set changes, build a new cache to ensure reproducible results.

Illustrative Spring Boot example depending on extract mode and Spring Boot version:

~~~sh
java -Djarmode=tools -jar application.jar extract --destination application
cd application
java -XX:AOTCacheOutput=app.aot -Dspring.context.exit=onRefresh -jar application.jar
~~~

The `spring.context.exit=onRefresh` option is only appropriate when the training goal is initializing the `ApplicationContext` and exiting. If you want method profiles and startup paths closer to production, run representative workflows instead of stopping immediately after context refresh.

## 11. Common errors

| Symptom | Cause | Resolution |
|---|---|---|
| JVM does not load cache after deploying new build | Cache was built from old code or JARs | Regenerate after each release build |
| Cache fails after JDK upgrade | Cache is tied to the old JDK release | Train and assemble using the target JDK |
| Cache does not work on another machine | Different OS or CPU architecture | Build a dedicated cache for the target platform |
| Cache fails to load after changing dependencies | Classpath, JAR order, or timestamps changed | Use a stable JAR list and create a new cache |
| Cache is created yet gives little warm-up improvement | Training did not run critical business flows | Add a representative workload and method profiling |
| One-step cache creation runs out of RAM | Assembly JVM spawns a second process with its own heap | Split training and assembly into three phases |
| Production runs yet cache is skipped | `AOTMode=auto` falls back when cache is incompatible | Check `-Xlog:aot,class+path=info` and validate in staging with `AOTMode=on` |
| Switching G1 to ZGC causes doubts about cache | Applying old pre-JDK 26 assumptions | Check JEP 516; JDK 26 supports AOT object caching with any GC |
| Spring Boot fails to cache many classes | Nested JAR/custom class loader or unsuitable classpath | Use an extracted application and keep classpath identical to training |
| Training produces an oversized cache | Loaded many classes unused in production | Narrow the training workload and drop unneeded test frameworks |

## 12. Pre-release cache checklist

- [ ] Cache generated from the exact application build to be deployed.
- [ ] Dependency set, classpath/module path, and JAR order match training.
- [ ] JAR timestamps preserved across training and production.
- [ ] Training and production use the same JDK release.
- [ ] Training and production use the same OS/CPU architecture.
- [ ] Training workload represents common startup paths and workflows.
- [ ] New cache created after code changes or dependency updates.
- [ ] Checked JVM options and JVMTI agents that could invalidate the cache.
- [ ] Verified with `AOTMode=on` in CI/staging.
- [ ] Production uses `AOTMode=auto` to keep running if the cache fails to load.
- [ ] `-Xlog:aot,class+path=info` logs confirm the cache is actually used.
- [ ] Application and `.aot` artifacts released/rolled back together.
- [ ] Separate cache maintained per OS/CPU architecture.
- [ ] Benchmarked startup and warm-up before concluding the cache is beneficial.

## References

- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): AOT cache, three training/assembly/production phases, and compatibility conditions.
- [JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): creating a cache in one command with `AOTCacheOutput`.
- [JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): putting method profiling data into the AOT cache.
- [JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): supporting AOT object caching with any garbage collector from JDK 26.
- [JDK 26 java command — Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): `AOTCache`, `AOTCacheOutput`, `AOTConfiguration`, `AOTMode` options, and behavior when the cache is incompatible.
- [Run Into the New Year with Java’s Ahead-of-Time Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/): consistency between training and production, dependencies, JDK, platform, and cache verification.
- [Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/): AOT object caching improvements and GC selection.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring/reference/7.0/integration/aot-cache.html): using the cache with extracted applications and classpath requirements.
