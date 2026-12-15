# Consistency Constraints for JDK, Classpath, OS, and Architecture When Using an AOT Cache

## 1. Learning Objectives and Scope

After completing this lesson, you will be able to:

1. Explain why an **AOT cache is not a "build once, run anywhere" Java artifact** like an ordinary JAR.
2. Identify consistency constraints across **training → cache creation → production**: same application, classpath/module path, JDK, and OS/CPU environment.
3. Build an AOT cache using the exact **three-phase workflow on JDK 24**, and test both compatible and incompatible caches.
4. Distinguish **fallback** behavior when a cache is unusable from **fail-fast** mode for diagnostics.
5. Structure CI/CD pipelines, containers, rolling deployments, and cache invalidation strategies properly.
6. Recognize that **JEP 514 in JDK 25+** simplifies the command syntax without **removing the cache's consistency requirements**.

> **Update status as of November 2026:** **JEP 483 — Ahead-of-Time Class Loading & Linking** introduced the AOT cache mechanism in **JDK 24**; this is a delivered runtime feature, **not a preview language feature**. Compatibility principles around the application, JDK version, operating system, and CPU architecture continue to apply on newer JDKs, including JDK 25–27. JDK 25 includes **JEP 514 — Ahead-of-Time Command-Line Ergonomics**, adding `-XX:AOTCacheOutput` to combine training and cache creation. JDK 24 is a non-LTS release past its standard update cycle; for new systems, choose a vendor-supported JDK (such as JDK 25 LTS) and follow that release's documentation.

This lesson belongs to the **AOT Class Loading and Linking** chapter of module `JAVA_VERSION_JAVA24`. Alongside Stream Gatherers, the Class-File API, virtual threads, and post-quantum cryptography, AOT is a valuable capability to examine during a JDK upgrade, though the **AOT cache only optimizes JVM startup/warm-up**—it does not alter language features, business workflows, or application security code.

## 2. What Is an AOT Cache and What Is It Not?

During normal Java application startup, the JVM must load, parse, and link many classes. For applications with large frameworks, repeating this work across restarts can take significant time.

**JEP 483** allows performing part of class loading and linking ahead of time based on a *training* run, then saving the results into an **AOT cache**. On compatible production runs, the JVM can reuse that data instead of redoing all of the work.

```text
                  TRAINING                  ASSEMBLY                 PRODUCTION

  JDK + app.jar + sample workload
         |
         v
  Run app with AOTMode=record
         |
         v
  app.aotconf (configuration data)
         |
         v
  Same JDK and app, AOTMode=create ----> app.aot (AOT cache)
                                           |
                                           v
                             Same compatibility conditions
                                           |
                                           v
                             java -XX:AOTCache=app.aot -jar app.jar
```

In JDK 24, the cache can hold class metadata and suitable pre-prepared heap objects. In newer JDKs, cached contents may expand further; **never assume `.aot` is simply a bundle of `.class` files or native machine code**.

### Do Not Confuse It with Other Technologies

| Technology | What does it produce? | Portability and purpose |
|---|---|---|
| `javac` / JAR | Class files and Java application | Bytecode runs on JVMs supporting the class-file version, subject to API and dependency limits. |
| **JEP 483 AOT cache** | `.aot` file containing JVM optimization artifacts | **Bound to the application, JDK release, and OS/CPU architecture**; reduces startup and warm-up work. |
| CDS / AppCDS | Shared class-data archive | Related foundational mechanism; JEP 483 builds on similar capabilities while adding ahead-of-time class loading/linking. |
| GraalVM Native Image | Native binary | A distinct build/deployment model, not an `.aot` file used with a standard JVM. |
| JIT | Optimized code generated at runtime | Optimizes based on runtime execution; JDK 24's AOT cache **does not mean the entire app was native-compiled**. |

**Core implication:** you can distribute the same JAR to many places if class-file versions and environments match, but **you must never distribute the same `.aot` across Linux/Windows/macOS, x64/AArch64, or different JDKs assuming it will work**.

## 3. Four Critical Consistency Groups

According to Oracle's `java` documentation for JDK 24 and JDK 27, an AOT cache is tied to **a specific application**, **a JDK release**, **an operating system**, and **a CPU architecture**. If any factor changes, **regenerate the cache**.

| Consistency group | Examples of variation | Correct handling |
|---|---|---|
| **JDK / runtime image** | Switching JDK 24 to JDK 25; updating the JDK inside a container; changing vendor/build | **Regenerate the AOT cache with the exact runtime to be deployed**; do not assume compatibility across releases, updates, or vendors unless explicitly supported. |
| **Application / classpath** | Changing `app.jar`, updating dependencies, reordering JARs in `-cp`, adding plugins, changing launchers | Build the cache **with the exact same artifacts and launch config**; rebuild on every new application release. |
| **Module path / module graph** | Changing `--module-path`, `--module`, `--add-modules`, or module config flags | Keep module settings consistent across phases; on significant changes, regenerate and verify the cache. |
| **Operating system** | Building cache on Windows and deploying to Linux; changing base OS image | Generate the cache on an **OS matching production**, preferably the exact base image. |
| **CPU architecture** | Building on Linux x86-64, deploying to Linux AArch64; multi-arch images | Build **separate caches per architecture**, building and testing on the target platform. |
| **Class-affecting JVM options** | Enabling JVMTI agents, instrumentation, `--patch-module`, `--upgrade-module-path`, or incompatible flags | Check JEP 483 compatibility; the cache may be rejected or only partially used. |
| **Training data** | Training hits only simple endpoints while production hits different code paths | The cache may still load but be **less effective** due to low class coverage; training should represent real startup workloads. |

**This does not mean every single JVM flag and environment variable must match byte-for-byte.** What matters are **the factors the JVM validates to ensure loaded/linked data can be safely reused**. For instance, module or instrumentation flags can invalidate a cache, whereas purely adjusting heap size does not necessarily disable cache usage. When unsure, rely on **`-Xlog:cds`/`-Xlog:aot` logs and testing on the actual JDK** rather than guessing.

### 3.1. What Does "Same JDK" Mean?

A cache created on **JDK 24** cannot be reused as compatible on JDK 25/26/27, even if the Java program itself runs on all those versions. **Class-file compatibility** and **AOT-cache compatibility** are two different things.

Safe practices:

- Record `java -version`, vendor/build, `java.home`, and the JDK image used across training, assembly, and production.
- Pin the JDK using a container image digest or an immutable JDK artifact in the pipeline.
- Whenever changing JDK release, distribution, security patch update, or runtime image, **rebuild and re-verify the cache**; do not assume updates share caches seamlessly.
- Never build a cache with an **arbitrary CI host JDK** and apply it to a minimal `jlink` runtime or a different container image without verifying compatibility.

Environment inspection commands:

```bash
java -version
java -XshowSettings:properties -version
```

In the second output, `java.home`, `java.vendor`, `java.version`, `os.name`, and `os.arch` are useful fields for comparison. These are **diagnostic details**, not a complete official "cache key"—the JVM checks additional constraints.

### 3.2. How Similar Must Classpath and Module Path Be?

The AOT cache depends on the **application as specified by `-classpath`, `-jar`, or `--module-path`**. The actual classes the JVM reads must match the artifacts used to build the cache.

Changes requiring extra caution:

1. **Changing bytes of any JAR**, even if the filename `app.jar` or version string stays the same.
2. **Changing classpath entries or order**: e.g., changing `-cp app.jar:lib/a.jar:lib/b.jar` to a different JAR set.
3. **Changing the module graph**: adding/removing modules, altering `--add-modules`, `--module-path`, or using patch/upgrade/limit module flags.
4. **Using custom class loaders** or frameworks that alter class-loading contents/paths between training and production.
5. **Changing instrumentation agents** with class-file load hooks, such as certain JVMTI, profiler, or observability agents.

For underlying CDS rules, Oracle documents cases where the archive-creation classpath can be a **prefix** of the runtime classpath, alongside restrictions on non-empty directories and exploded modules. However, **never treat a general CDS exception as a guarantee that an AOT-linked cache tolerates arbitrary classpath changes**. Because AOT class linking adds stricter constraints, the simplest and most reliable strategy is **keeping the exact same JARs and launcher configuration** across all phases.

As for paths, the goal is identical **artifact structure and how the JVM resolves them**, not claiming every cache requires identical absolute directory names on every machine. In containers, pick stable paths (such as `/app/app.jar`) during both creation and consumption to avoid unnecessary divergence; if paths must move, test compatibility and inspect target JVM logs.

### 3.3. OS and CPU Architecture

An `.aot` file is not a platform-neutral config blob like JSON. It holds optimized data tightly coupled to how the JVM/OS/CPU stores and accesses memory. Oracle explicitly states that **OS and CPU architecture form part of the cache identity**.

| Cache build environment | Target runtime environment | Conclusion |
|---|---|---|
| Linux x86-64 | Linux x86-64, same JDK/app | **Likely compatible**; still verify build/runtime flags and actual cache load. |
| Linux x86-64 | Linux AArch64 | **Do not share cache**; build an arm64 cache. |
| Windows x86-64 | Linux x86-64 | **Do not share cache** even though both are 64-bit. |
| macOS AArch64 | Linux AArch64 | **Do not share cache** because the OS differs. |
| Linux x86-64, JDK 24 | Linux x86-64, JDK 25 | **Do not share cache** because the JDK release differs. |
| Linux x86-64, JDK 24, app v1 | Linux x86-64, JDK 24, app v2 | **Regenerate cache** when JARs/dependencies/module config change. |

Even when OS and architecture match, differences in CPU capabilities, JDK image, JVM flags, and library loaders can affect usability and performance. **Same architecture name is a necessary condition, not a sufficient guarantee.**

## 4. Correct AOT Cache Creation Workflow on JDK 24

### 4.1. Creating a Sample JAR Application

Create `AotDemo.java`:

```java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.util.List;

public class AotDemo {
    static String report() {
        String day = LocalDate.now().format(DateTimeFormatter.ISO_LOCAL_DATE);
        List<String> parts = List.of("JDK", "AOT", day);
        return String.join(" / ", parts);
    }

    public static void main(String[] args) {
        System.out.println(report());
    }
}
```

Run in a dedicated directory; make sure both `java` and `javac` are **JDK 24**, then:

```bash
java -version
javac -version
javac -d classes AotDemo.java
jar --create --file app.jar --main-class AotDemo -C classes .
java -jar app.jar
```

Output looks like `JDK / AOT / 2026-11-29` (the actual date depends on system time).

Prefer a **JAR over a directory-only classpath** to reduce divergence between training and deployment. When using CDS/AOT class linking, classpaths pointing to directories of unpacked classes carry documented Oracle restrictions; a JAR is the more reproducible path.

### 4.2. Phase 1 — Training (`record`)

```bash
java -XX:AOTMode=record \
     -XX:AOTConfiguration=app.aotconf \
     -jar app.jar
```

That uses POSIX shell line continuation. In **Windows PowerShell or CMD**, put it on one line:

```text
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconf -jar app.jar
```

The application **actually runs** while the JVM writes loaded-class info and cache data into `app.aotconf`. For HTTP services, training should boot up, send a representative workload, and shut down **in a controlled manner** to flush all data; do not simply call `main` and exit immediately if that skips key code paths.

**Do not treat `.aotconf` as a config file to hand-write or edit.** It is generated by the JVM for AOT assembly and should be kept alongside the matching artifacts and JDK.

### 4.3. Phase 2 — Assembly (`create`)

Still using the **exact same JDK 24** and application launcher/configuration:

```bash
java -XX:AOTMode=create \
     -XX:AOTConfiguration=app.aotconf \
     -XX:AOTCache=app.aot \
     -jar app.jar
```

This command **does not execute `main` business logic** as training did; it reads the configuration file and builds `app.aot`. Per JDK 24 documentation, `-XX:AOTMode=create`, `-XX:AOTConfiguration`, and `-XX:AOTCache` must be combined to specify the output.

**Do not use the newer `-XX:AOTCacheOutput=...` command as if it existed in JDK 24.** That improvement arrived in JDK 25. This distinction matters when reading tutorials written for newer JDKs.

### 4.4. Phase 3 — Production (Reuse)

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

With the right application/JDK/OS/architecture and compatible flags, the JVM can load the AOT cache and reduce startup/warm-up work. Default `auto` mode fits most production setups because when a cache is incompatible, the JVM keeps running **without using the cache**.

To verify via logs on JDK 24:

```bash
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

To test **fail-fast** (JDK 24):

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

In JDK 24's `on` mode, if the cache cannot be used, the JVM **exits with an error** instead of silently running without cache. Use this mode in CI or debugging; in production, prefer `auto` when you do not fully control JVM options added by the platform.

**Note:** Running `AotDemo` only illustrates the lifecycle; a tiny program like this may show no noticeable improvement. The cache pays off more when an application loads and links many classes at startup. Never cite a fixed speedup number.

## 5. Why Can Inconsistency Cause the Cache to Be Rejected?

In JDK 24, `-XX:AOTMode=...` automatically enables **AOT class linking** unless `-XX:-AOTClassLinking` is explicitly passed. This allows the JVM to store extra linking results—such as certain `invokedynamic` resolutions—at the cost of **stricter compatibility rules** than many pure-CDS scenarios.

Examples of safe reasoning:

| Introduced discrepancy | Why it is a concern | Resolution |
|---|---|---|
| `app.jar` content changed | Bytecode/resources/dependencies no longer match cached data | Build a new cache alongside the release. |
| Trained with `-cp app.jar:lib/a.jar` but run with `-cp lib/a.jar:app.jar` | Alters class lookup order, potentially changing resolved classes | Generate consistent classpaths from the build pipeline. |
| Added `--add-modules` in production | Module graph differs from cache recording | Regenerate with exact production module options; inspect logs about module flags. |
| Enabled profiler/agent with JVMTI class-file load hook | Agent can transform bytecode during loading | Verify compatibility; profile without AOT if needed, or rely on fallback. |
| Changed `--patch-module`, `--upgrade-module-path`, `--limit-modules` | These options alter module resolution/loading; CDS docs note strict limits | Do not assume an AOT-linked cache works when adding them; verify and adjust config. |
| Changed JDK distribution/update | AOT artifacts can depend on JVM implementation details | Rebuild with the deployed JDK; do not ship unverified old caches. |
| Changed OS/container/architecture | Cache includes platform-dependent structures | Build caches per target OS+architecture. |

Part of the cache or specific optimizations may be skipped when conditions do not match. **Successful application startup does not mean the cache was used.** Always check logs and compare startup/warm-up on representative workloads. When `auto` falls back, the application runs accurately yet slower, hiding misconfigurations unless observed.

## 6. Changes from Java 25 Onward: Simpler Commands, Same Constraints

**JEP 514 — Ahead-of-Time Command-Line Ergonomics** in **JDK 25** introduces `-XX:AOTCacheOutput=`. You can run training and create the cache in one launcher command, though recording and assembly still occur under the hood:

```bash
# JDK 25+: record + create workflow orchestrated from a single command.
java -XX:AOTCacheOutput=app.aot -jar app.jar

# Production (JDK 25+):
java -XX:AOTCache=app.aot -jar app.jar
```

The launcher spawns the cache-creation phase after training, with additional resource demands. For memory- or CPU-constrained build environments, the two-command **record → create** workflow remains useful and easier to control.

**What has not changed:**

- The cache remains bound to **application/JDK/OS/architecture**; it does not become cross-platform.
- Changing JARs, module graph, JDK, or target OS/CPU still requires **rebuilding the cache**.
- Training must still represent real application execution paths.
- You still must verify the cache **was loaded** in the runtime environment.
- `-XX:AOTCache=` remains how production specifies the cache file.

**Difference in debug mode:** JDK 24 docs use `-XX:AOTMode=on` for *fail-fast*. Newer releases introduce `required` (JDK 27 treats `on` as a legacy alias to avoid in future guides). On JDK 27, verify like this:

```bash
java -Xlog:aot -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar

# Use only in tests/CI to force detection of incompatibilities:
java -XX:AOTMode=required -XX:AOTCache=app.aot -jar app.jar
```

During upgrades, **never carry a Java 24 `.aot` cache onto Java 25 or 27**. Upgrade the JDK, rebuild the application for the target JDK, train and build the cache using the new JDK, and test both with and without the cache. `--enable-preview` is not needed for AOT class loading/linking alone.

## 7. Designing Reproducible CI/CD and Containers

A common deployment challenge: the same application must run across environments like staging/prod, Linux x86-64, and Linux arm64. When using an AOT cache, treat it as an **optimization artifact derived from an identifying key tuple**, not a global immutable asset.

### Proposed Artifact Structure

```text
release-2026.11/
  app.jar
  runtime/             # Pinned JDK/runtime image
  aot/
    linux-amd64/
      app.aot
    linux-arm64/
      app.aot
  manifest/
    app-sha256.txt
    runtime-build.txt
    aot-origin.txt
```

This is an **organizational convention** example, not a JVM-mandated layout. Manifests help CI/CD verify provenance:

| Metadata to record | Why? |
|---|---|
| SHA-256 of `app.jar` and dependencies | Detects bytecode/class-source changes even when filenames stay unchanged. |
| `java -version` and runtime image details | Ties the AOT cache to the exact JDK. |
| OS, architecture, and container image digest | Ensures the cache artifact matches the target platform. |
| Classpath and module-path commands/settings | Keeps module resolution and class loading consistent. |
| Key JVM flags (`-XX:AOTMode`, agents, module options) | Catches incompatible flags that trigger fallback. |
| Training workload details | Tracks class coverage and supports future reproduction. |

### Operating Per Platform

1. **Build `app.jar` once** if the project allows the same bytecode across target JDKs.
2. **Create separate AOT caches** in dedicated jobs matching production's JDK + OS + architecture (e.g., Linux/amd64 and Linux/arm64).
3. Use an **immutable JDK/runtime image** across cache creation and execution—ideally within the same compatible pipeline/container to avoid path and environment drift.
4. Package/attach the matching cache variant into the corresponding image/artifact; avoid mixing `linux-amd64/app.aot` into an arm64 image.
5. Before rollout, verify the cache file is present and actually used by the JVM. Use `on` on JDK 24 or `required` on JDK 27 in **verification pipelines**, rather than forcing fail-fast on every production node if platform-injected options fluctuate.
6. During rolling deployments, pair **release v1** with v1's cache and **v2** with v2's cache; never overwrite a shared cache while both versions serve traffic.
7. Configure **fallback**: when a cache does not match, the app can still run uncached; monitor fallback counts, startup latency, and memory to detect regressions.

**Anti-pattern to avoid:** building a multi-arch image from one Docker layer containing an x64-built `app.aot` and reusing that layer for ARM. While `app.jar` bytecode may be portable, the AOT cache **does not satisfy architecture constraints**.

### Can You Build the Cache on a CI Host Different from Production?

It depends specifically on JDK/OS/architecture and class/agent setup. To minimize risk, **build caches on the same class of environment as production**. When using emulators or cross-architecture builds, never assume a CI job succeeding on an x64 host produced a valid ARM cache; verify `os.arch` **inside the cache-building JVM** and test on the target runtime.

## 8. How to Detect an Incompatible Cache

### Method 1: Checking at the JVM Level

On **JDK 24**, run:

```bash
# Inspect whether the cache loads and view CDS/AOT logs:
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar

# Force an error if the cache cannot be used:
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

On **JDK 25+ / 27**, use the `aot` log tag:

```bash
java -Xlog:aot -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

If logs report the cache was rejected, find the cause **before benchmarking**. Never measure "AOT performance" on a run that fell back to normal startup.

### Method 2: Testing a Controlled Change

Build a cache with `app.jar` v1. Then **keep that cache file and build an `app.jar` v2 with different content** by modifying program output, recompiling, and repackaging. Test:

```bash
java -Xlog:cds -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Then run a fail-fast check on JDK 24:

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

Depending on the change and JVM checks, logs may indicate the cache is mismatched, part of sharing was skipped, or `on` mode refuses to start. **Do not depend on one exact error string** across all JDKs. The core lesson is: application artifact changed → **build a new cache**.

Restore `app.jar` v1 or create a fresh cache for v2 before benchmarking. Do not copy `app.aot` to another machine just to force a cross-OS experiment without a proper sandbox; understanding the compatibility rule suffices.

### Method 3: Comparing Against an Uncached Baseline

```bash
java -XX:AOTMode=off -jar app.jar
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

Measure multiple iterations on the same machine and workload. On Java 24, you can add `-Xlog:cds` for the cached run. Compare **startup time**, time to request readiness, **warm-up latency**, RSS/heap, and throughput, as a cache can influence more than one metric. Never draw conclusions from a single run or from the absence of JVM errors.

## 9. Common Sources of Confusion

| Symptom or assumption | Accurate analysis | Action |
|---|---|---|
| "The JAR runs on Linux and Windows, so the cache must too." | JARs and AOT caches have different constraints. | Build separate caches per OS/architecture. |
| "Only switched JDK 24 → 25; the app didn't change so the cache works." | The cache is bound to the JDK release. | Rebuild the cache on JDK 25. |
| "Using the same name `app.jar` means the cache is still valid." | Filename does not guarantee identical bytes or dependencies. | Pin checksums, package immutably, regenerate on build changes. |
| "Built on x64, copied to ARM64—the JVM will translate the cache." | No such cross-architecture support exists. | Train/create separately for ARM64. |
| "Running cleanly means the cache was applied." | `auto` can fall back without caching. | Inspect `-Xlog:cds`/`-Xlog:aot` and measure. |
| "`on` and `required` are identical on every JDK." | JDK 24 uses `on`; JDK 27 prefers `required`, keeping `on` only as an alias. | Use the **version-appropriate** option. |
| "`-XX:AOTCacheOutput` exists on Java 24." | JEP 514 added it in **JDK 25**. | Java 24 uses `record` + `create`. |
| "Training loaded a few classes, so all of production is optimized." | Caches generally cover code paths exercised during training. | Use representative workloads and evaluate coverage. |
| "An incompatible cache always breaks the app." | `auto` can run normally without the cache. | Log fallbacks and maintain an uncached path. |
| "Adding an agent in production won't affect AOT." | Certain JVMTI/class-file load hooks can break AOT linking conditions. | Check JEP 483 and test with the agent in staging. |
| "With an AOT cache, JIT is unnecessary." | JDK 24's AOT cache focuses on ahead-of-time class loading/linking; JIT remains vital. | Benchmark startup/warm-up and runtime properly. |
| "`-cp classes` and `-jar app.jar` are equivalent for caching." | Launchers/classpaths differ, and some CDS/AOT options restrict directories. | Keep launch style uniform; prefer JARs. |

## 10. Hands-On Exercises and Checklist

### Exercises

1. On JDK 24, build a JAR from `AotDemo.java`, run the full **`record → create → production`** sequence, and note the two files `.aotconf` and `.aot` along with their roles.
2. With the same cache file, run `-XX:AOTMode=auto` and `-XX:AOTMode=on`. If the cache matches, how do the commands differ **when an error occurs**?
3. Modify `app.jar` bytecode while keeping the same filename. Inspect AOT logs and explain why the cache must be regenerated.
4. Build a matrix for 2 JDK releases (24, 25) × 2 architectures (`amd64`, `arm64`) × 2 app versions (v1, v2). How **many cache variants** must be managed if every combination is deployed? Explain your answer (8 variants).
5. Compare two pipelines: one builds the cache on macOS/arm64 and deploys to Linux/arm64; the other builds the cache directly inside Linux/arm64. Which complies with OS constraints?
6. On JDK 25+, try `-XX:AOTCacheOutput=app.aot` and explain why separate testing on the target OS/architecture is still required.
7. Write a release checklist ensuring: matching JDK/runtime image, JAR checksums, module options, OS/arch, agent config, training workload, verification, and fallback.

### Checklist

- [ ] Distinguish bytecode/JARs from an AOT cache.
- [ ] Know that JEP 483 is a runtime improvement in JDK 24, not preview syntax.
- [ ] Know that an AOT cache is **bound to the application, JDK release, OS, and CPU architecture**.
- [ ] Understand that classpath/module path, dependencies, module options, and agent instrumentation affect compatibility.
- [ ] Can create a cache via the three phases **record/create/run on JDK 24**.
- [ ] Do not use `-XX:AOTCacheOutput` on JDK 24; know it is a **JDK 25+** improvement.
- [ ] Understand `auto` fallback and `on`/`required` fail-fast behavior per release.
- [ ] Know how to use `-Xlog:cds` (JDK 24) and `-Xlog:aot` (newer JDKs) for verification.
- [ ] Have a policy to rebuild caches when JDK, app, OS/arch, or critical JVM flags change.
- [ ] Build separate caches per platform and release; measure performance on realistic workloads.

## Official References

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — JDK 24 design basis, consistency checks between training and production.
2. [Oracle JDK 24 — `java` launcher, Ahead-of-Time Cache section](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache) — three phases, `record/create/auto/on` modes, JDK/app/OS/arch constraints, and error handling.
3. [Oracle JDK 24 — `java` launcher, Restrictions on Class Path and Module Path](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#restrictions-on-class-path-and-module-path) — CDS/classpath restrictions, module paths, and options affecting sharing.
4. [Oracle JDK 25 — `java` launcher, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache) — JEP 514, `AOTCacheOutput`, and streamlined cache creation.
5. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — changes starting in JDK 25.
6. [Oracle JDK 27 — `java` launcher, Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache) — confirms constraints still apply, plus `AOTMode=required` and `-Xlog:aot`.
7. [Oracle JDK 24 — Unified Logging, `-Xlog`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#enable-logging-with-the-jvm-unified-logging-framework) — capturing diagnostic logs for cache loading.
8. [Spring Boot Reference — Class Data Sharing / AOT Cache](https://docs.spring.io/spring-boot/3.4/reference/packaging/class-data-sharing.html) — application/framework example using `record`, `create`, and `run` (check against your exact Spring Boot version).
