# Distinguishing GC independence from application, JDK, OS, and CPU dependencies

*Status verified against JDK 26 as of 27/11/2026.*

JEP 516 – **Ahead-of-Time Object Caching with Any GC** allows HotSpot's AOT cache to work with any garbage collector (GC), including ZGC. However, "GC independence" only describes the AOT cache's new object-storage format. It does **not** turn a `.aot` file into an artifact shareable across all applications, all JDKs, or all operating systems and CPUs.

According to JDK 26 documentation, an AOT cache is tied to three components:

1. **A specific application**, identified via `-classpath`, `-jar`, or `--module-path`.
2. **A specific JDK release**.
3. **A specific operating system and CPU architecture**.

If any of these three components change, the cache must be regenerated. JEP 516 removes GC dependency only when the object portion of the cache is built in the **GC-agnostic/streamable** format. If objects remain in the **GC-specific/memory-mappable** format, the cache continues to depend on how the GC represents objects and references.

## 1. Separating four compatibility dimensions

When designing an AOT pipeline, evaluate cache reuse across four distinct dimensions:

| Dimension | JDK 26 requirement | What does JEP 516 change? |
|---|---|---|
| GC | Can use G1, Parallel, Serial, Shenandoah, ZGC if the object archive is GC-agnostic | Expands cache usability across GCs |
| Application | Must match the application and classpath/JAR/module path used to create the cache | Unchanged |
| JDK | Must match the JDK release that created the cache | Unchanged |
| OS and CPU architecture | Must match the OS platform and CPU architecture | Unchanged |

A helpful rule to remember: **changing GC may allow reusing a streamable cache; changing the application, JDK release, OS, or CPU architecture requires creating a new cache.**

Do not use the phrase "portable AOT cache" without specifying portable along which dimension. JEP 516 makes the object format independent of the GC; it does not create a cross-platform or cross-JDK-version cache format.

## 2. Why did JEP 516 only solve the GC dimension?

Objects on the heap have headers, references, and memory layouts managed by the JVM/GC. Different GCs can use different reference representations. For instance, compressed oops can use 32-bit references in certain heap configurations, whereas ZGC requires a reference representation carrying its own metadata.

The older memory-mappable format allowed the JVM to map stored objects directly into the heap. That is fast when the cache file is already in the filesystem page cache, but the object bytes must be compatible with how the current heap represents objects and references.

JEP 516 adds the **streamable** format. Rather than depending on addresses or reference encodings of the training-time heap, cache data describes links between objects using logical identifiers. When loading, the JVM reads sequentially, materializes objects into the current heap, and resolves the identifiers into references suitable for the active GC.

The two formats have different trade-offs:

| Object format | Loading mechanism | GC dependent | Characteristics |
|---|---|---|---|
| GC-specific / memory-mappable | Memory-maps objects in a compatible layout | Yes | Very fast when the cache is already hot in the filesystem page cache |
| GC-agnostic / streamable | Reads sequentially and materializes objects in the current heap | No | Works with different GCs; requires extra CPU for streaming/materialization |

Therefore, a streamable cache can be built in a G1 environment and loaded in a ZGC environment, provided the application, JDK release, OS, and CPU architecture remain compatible. A memory-mappable cache does not automatically possess this capability.

## 3. Changing GC: which cases can reuse the cache?

Assume the cache is created on Linux x86-64 with JDK 26 for the `orders-service` application.

| Training | Production | Can the cache be reused? | Condition |
|---|---|---|---|
| G1 | G1 | Yes | Same application, JDK, OS/CPU; either format can be appropriate |
| G1 | ZGC | Yes, if the object archive is streamable | GC-agnostic format must be created during assembly |
| ZGC | G1 | Yes, if the object archive is streamable | Other compatibility dimensions must still hold |
| Parallel | Shenandoah | Yes, if the object archive is streamable | Same application, JDK, OS/CPU |
| G1 | ZGC with GC-dependent memory-mappable cache | Not guaranteed | Regenerate the cache using the streamable format |
| G1 on Linux x86-64 | G1 on Windows x86-64 | No | Different OS; build a cache for Windows |
| G1 on Linux x86-64 | G1 on Linux AArch64 | No | Different CPU architecture; build a cache for AArch64 |
| G1 on JDK 26 | G1 on JDK 27 | No | Different JDK release; build a cache with JDK 27 |

This table isolates the exact meaning of JEP 516: **the GC can change when the cache uses the streamable format; the other three dimensions are not relaxed.**

If production has multiple GC configurations on the same platform, a streamable cache reduces the need to produce a separate cache per GC. If production runs on multiple OSes or CPU architectures, separate artifacts are still required for each platform.

## 4. Application dependency: classpath, JARs, and module path

An AOT cache is built for a specific application. The JDK identifies the application by how it is launched, such as:

- `-classpath`, `-cp`, or `-jar` for class-path applications.
- `--module-path` and the launched module for modular applications.

The JARs and modules composing the application are part of the cache identity. Changing binaries or dependencies can prevent the old cache from loading or keep it from representing the new application.

Examples:

| Change between training and production | Action |
|---|---|
| Same JARs, same dependencies, and same launch setup | Cache can be used if other compatibility dimensions match |
| Replace `orders-service.jar` with a new build | Regenerate the cache |
| Upgrade a dependency JAR version | Regenerate the cache |
| Add, remove, or reorder entries in the classpath | Regenerate the cache and check logs |
| Change module or module path | Regenerate the cache |
| Switch from class path to module path | Regenerate the cache |
| Keep the JAR filename but alter its internal contents | Treat as a new application; regenerate the cache |

Not only the filename matters. A JAR with the same name but altered contents is still a different binary. Therefore, pipelines should key the cache to artifact fingerprints and dependency lockfiles rather than using a fixed `app.aot` name alone.

The training workload should also be distinguished from application identity. Changing the training workload does not necessarily prevent the cache from loading if the binaries and compatibility conditions stay intact. However, if the new workload traverses code paths not observed in the previous training run, the cache may miss useful classes or objects. When production behavior changes substantially, retrain to improve coverage and warmup benefits.

## 5. JDK release dependency

An AOT cache is created for a specific JDK release. A cache built with JDK 26 is not an artifact shared with JDK 27, even when:

- The application uses the same source code.
- JARs and dependencies have not changed.
- The operating system and CPU are the same.
- The garbage collector is the same.
- The object archive already uses the GC-agnostic format.

Example:

```text
Training:
  JDK 26 + orders-service.jar + Linux x86-64 + streamable cache

Production:
  JDK 27 + orders-service.jar + Linux x86-64 + ZGC

Result:
  Do not reuse the JDK 26 cache.
  Re-run training and assembly with JDK 27.
```

When upgrading the JDK, create a new cache in the pipeline for the new release. Do not simply change `JAVA_HOME` and keep the old cache file.

For JDK updates within the same feature release, manage the JDK vendor/build/update as part of a controlled build environment. Documentation scopes the cache to the JDK release; if a JDK vendor or build changes cache compatibility, follow that build's release notes. In pipelines requiring high reproducibility, regenerating the cache after changing the JDK build is safe and easy to verify.

## 6. OS and CPU architecture dependency

An AOT cache is also tied to the operating system and CPU architecture of the environment where it was created. The streamable format is neutral only to how the GC lays out objects/references; it does not turn the cache into a multi-platform binary format.

Examples:

| Training platform | Production platform | Action |
|---|---|---|
| Linux x86-64 | Linux x86-64 | Reusable if other conditions match |
| Linux x86-64 | Windows x86-64 | Build a dedicated cache for Windows |
| Linux x86-64 | macOS AArch64 | Build a dedicated cache for macOS AArch64 |
| Linux AArch64 | Linux x86-64 | Build a dedicated cache for x86-64 |
| Windows AArch64 | Windows x86-64 | Build a dedicated cache for x86-64 |

JDK documentation states the constraint at the OS and CPU architecture level. Do not infer that the exact same CPU model or microarchitecture generation is required if the documentation does not state so. Nonetheless, when deploying across multiple CPU types, still test on the target platform and confirm the JVM loads the cache.

In CI/CD, generate caches per platform pair, for example:

- `linux-x64`
- `linux-aarch64`
- `windows-x64`
- `macos-aarch64`

These names are merely pipeline artifact conventions, not standard names prescribed by the JVM.

## 7. JVM options and agents can also make the cache incompatible

Even when the application, JDK, OS, and CPU are all right, the cache can still fail to load if runtime uses incompatible JVM options.

JDK 26 documentation gives examples of certain JVMTI options. Agents capable of interfering with class loading or transforming bytecode can cause recorded AOT data to no longer match the actual classes at production time.

Items to keep consistent:

- Same classpath/module path and application binaries.
- Same options affecting class loading, linking, or the module graph when they are part of cache conditions.
- Check JVMTI agents, class-file load hooks, profilers, or monitoring tools that transform classes.
- If training enables `-XX:+AOTClassLinking`, check this option's compatibility constraints in production.
- Do not arbitrarily add `--patch-module`, `--upgrade-module-path`, or diagnostic options that alter the class environment without checking cache usability.

There is no guarantee that an AOT cache is compatible with every combination of JVM options. It is an optimization artifact; some runtime configurations can cause the cache to be rejected.

## 8. How to verify the cache actually loaded

JDK 26 supports two main behaviors when production uses a cache:

- `-XX:AOTMode=auto`: default mode. If the cache cannot be used, the JVM continues running without an AOT cache. This is the recommended choice for production.
- `-XX:AOTMode=on`: fail-fast mode in JDK 26. If the cache cannot be loaded, the JVM reports an error and exits. Use in compatibility testing; do not use by default in production if the cache might change outside your control.

Enable AOT logging to see why the cache was used or skipped:

```bash
java -XX:AOTMode=auto \
     -XX:AOTCache=orders-linux-x64.aot \
     -Xlog:aot \
     -cp orders-service.jar com.example.Main
```

In a test pipeline, you can use fail-fast mode:

```bash
java -XX:AOTMode=on \
     -XX:AOTCache=orders-linux-x64.aot \
     -Xlog:aot \
     -cp orders-service.jar com.example.Main
```

If the cache did not load, inspect the log and check in order:

1. Does the cache file exist, is it readable, and is it the right artifact for the application?
2. Did the application, classpath, JARs, or module path change?
3. Is the JDK release the same as when the cache was created?
4. Are the OS and CPU architecture the same?
5. Is the cache object format streamable if production uses a different GC?
6. Did JVM options, JVMTI agents, or instrumentation tools change?

Do not treat the application starting successfully as proof the cache was used. With `auto` mode, the JVM can skip the cache and run normally. You must check `-Xlog:aot` or use fail-fast mode in tests to confirm.

## 9. Deployment example: one application, two GCs, one platform

Suppose `orders-service.jar` is trained on JDK 26 on Linux x86-64. Production has two machine groups: a G1 group and a ZGC group. To share a single cache across both groups, generate the object archive in the streamable format.

Training phase:

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=orders.aotconfig \
     -cp orders-service.jar \
     com.example.Main
```

Assembly phase with streamable format:

```bash
java -XX:+UnlockDiagnosticVMOptions \
     -XX:+AOTStreamableObjects \
     -XX:AOTMode=create \
     -XX:AOTConfiguration=orders.aotconfig \
     -XX:AOTCache=orders-linux-x64.aot \
     -cp orders-service.jar
```

Production on the G1 group:

```bash
java -XX:+UseG1GC \
     -XX:AOTMode=auto \
     -XX:AOTCache=orders-linux-x64.aot \
     -cp orders-service.jar \
     com.example.Main
```

Production on the ZGC group:

```bash
java -XX:+UseZGC \
     -XX:AOTMode=auto \
     -XX:AOTCache=orders-linux-x64.aot \
     -cp orders-service.jar \
     com.example.Main
```

Both groups can use the same cache because the object archive is GC-agnostic. The condition is that both share the same application, JDK release, Linux, and x86-64. If the ZGC group runs JDK 27 or AArch64, a separate cache must be created for that combination.

`-XX:+AOTStreamableObjects` is a diagnostic option to request the streamable format when creating the cache. You do not need to re-enable this option in production just to read a cache already built in that format. Verify the option on the exact JDK 26 build you use; it is not a stable Java API and is unnecessary for ordinary applications if heuristics already pick the right format.

## 10. Designing a cache matrix in CI/CD

A multi-environment pipeline should treat caches as versioned artifacts tied to the inputs that produced them. A conceptual cache key might consist of:

```text
application-id
+ application-artifact-fingerprint
+ dependency-fingerprint
+ jdk-release
+ os
+ cpu-architecture
+ object-cache-format
```

This is a pipeline artifact-management convention, not an internal HotSpot hash formula.

Example deployment matrix:

| Application | JDK | OS | CPU architecture | Object format | Artifact |
|---|---|---|---|---|---|
| orders-service v42 | 26 | Linux | x86-64 | Streamable | `orders-v42-jdk26-linux-x64.aot` |
| orders-service v42 | 26 | Linux | AArch64 | Streamable | `orders-v42-jdk26-linux-arm64.aot` |
| orders-service v42 | 26 | Windows | x86-64 | Streamable | `orders-v42-jdk26-windows-x64.aot` |
| orders-service v42 | 27 | Linux | x86-64 | Streamable | `orders-v42-jdk27-linux-x64.aot` |

The caches above can be shared between G1 and ZGC within each row if the object archive is streamable. Do not share caches across rows merely because they use the same GC.

Recommended workflow:

1. Build the application and lock dependencies.
2. Identify the JDK release, OS, and CPU architecture of each target.
3. Run training using the artifact matching that target.
4. Create the cache and choose the object format aligned with your GC strategy.
5. Verify the cache on a production-like environment using `-Xlog:aot`.
6. Store the cache alongside build metadata and the application fingerprint.
7. When changing app binaries/dependencies, JDK release, OS, or CPU architecture, generate a new cache.
8. When changing only the GC, confirm the cache is streamable before reusing it.
9. Keep `auto` mode in production if the JVM should continue running when the cache is incompatible.

Do not share a single cache across different services just because they run on the same JDK and CPU. Application identity is a mandatory part of the cache.

## 11. Which changes require regenerating the cache?

| Change | Must regenerate? | Reason |
|---|---|---|
| G1 changed to ZGC, streamable cache | Not necessarily | Object archive is GC-independent |
| ZGC changed to G1, streamable cache | Not necessarily | Provided other compatibility conditions hold |
| G1 changed to ZGC, GC-specific memory-mappable cache | Yes | Object format depends on the GC |
| Upgrade JDK 26 to JDK 27 | Yes | JDK release is part of cache identity |
| Change application JARs or dependencies | Yes | The application has changed |
| Change classpath or module path | Yes | How the application is identified has changed |
| Switch Linux to Windows | Yes | Different OS |
| Switch x86-64 to AArch64 | Yes | Different CPU architecture |
| Change training workload without changing application | Not required for compatibility; recommended to retrain to improve coverage | Cache may still load, but be less helpful for the new workload |
| Add JVMTI agent or options altering class loading | Must verify; may need to regenerate or drop incompatible option | Runtime may no longer match cache conditions |
| Move cache file location while keeping contents unchanged | No | Only the artifact path changed, provided the JVM can still read it |

This table helps separate two cases: an **incompatible cache** and a **compatible but suboptimal cache**. Application/JDK/OS/CPU changes require regeneration. Training workload changes may only reduce benefit, yet re-recording is still worthwhile so the cache reflects the new startup path.

## 12. Misconceptions to avoid

- **"JEP 516 makes the cache work on every OS and CPU."** False. It makes the object format GC-independent; OS and CPU architecture remain compatibility requirements.
- **"A JDK 26 streamable cache works on JDK 27."** False. JDK release remains part of cache identity.
- **"With the same GC, one cache can be shared across multiple applications."** False. A cache is built for a specific application.
- **"Having the same JAR name is enough."** False. Actual binaries and dependencies must be compatible; identical filenames do not guarantee identical contents.
- **"Every cache created with JDK 26 is GC-agnostic."** False. The JDK can produce either memory-mappable or streamable object archives. Only the streamable format removes GC dependency.
- **"Training on G1 and running production on ZGC always works."** True only when the object archive is streamable and the application/JDK/OS/CPU are compatible.
- **"The application starting means the AOT cache was used."** False. `auto` mode can skip the cache and continue running.
- **"A cache replaces benchmarking."** False. AOT cache is a startup/warmup optimization; it must be measured on the target workload and platform.

## 13. Release checklist

- [ ] Identified fingerprints for the application, JARs, and dependencies.
- [ ] Locked the JDK release used for training, assembly, and production.
- [ ] Created separate artifacts for each OS and CPU architecture.
- [ ] Identified the production GC and object cache format.
- [ ] If production uses multiple GCs, confirmed the object archive is streamable.
- [ ] Checked JVM options and JVMTI agents that could affect the cache.
- [ ] Tested with `-Xlog:aot` and confirmed the cache actually loaded.
- [ ] Tested fallback behavior when the cache is incompatible.
- [ ] Regenerated the cache when changing the application, JDK release, OS, or CPU architecture.
- [ ] Retrained when the startup workload changed significantly.
- [ ] Benchmarked cold start, warm start, time-to-first-request, and materialization CPU on the target platform.

## References

1. [JEP 516 – Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516)
2. [Oracle Java SE 26 – The java Command, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
3. [Oracle – Consolidated JDK 26 Release Notes](https://www.oracle.com/java/technologies/javase/26all-relnotes.html)
4. [Inside.java – Performance Improvements in JDK 26](https://inside.java/2026/06/09/jdk-26-performance-improvements/)
5. [Inside.java – JDK 26 GC Changes](https://inside.java/2026/02/28/jdk26-gc-changes/)
6. [JEP 483 – Ahead-of-Time Class Loading and Linking](https://openjdk.org/jeps/483)
