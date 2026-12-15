# Running Applications with an AOT Cache and Verifying Cache Usage

## 1. Problem: From Creating a Cache to Confirming the JVM Actually Uses It

A Java application typically has to load, parse, verify, and link many classes during startup. For short-lived services, serverless functions, or frequently deployed instances, this cost can account for a significant share of **startup time** and **warm-up time**.

**Ahead-of-Time Class Loading & Linking (JEP 483)**, officially integrated starting in **JDK 24**, allows the JVM to perform part of class loading and linking ahead of time using an **AOT cache** built from a *training run*. On subsequent production runs, the JVM can reuse that pre-prepared data instead of repeating all corresponding work. This is an optimization initiative under **Project Leyden** and HotSpot's CDS mechanism; it is **not** a compiler that turns the entire application into a native executable like GraalVM Native Image.

This lesson, in the **AOT Class Loading and Linking** chapter of module `JAVA_VERSION_JAVA24`, establishes a repeatable workflow:

1. Package the application into a consistent JAR.
2. **JDK 24:** run training with `-XX:AOTMode=record` and create the cache with `-XX:AOTMode=create`.
3. Run the matching application with `-XX:AOTCache=...`.
4. **Verify that the cache is actually used**, rather than merely checking that the `.aot` file exists.
5. Test missing or incompatible caches to see the difference between **fallback** and **fail-fast**.
6. Use the simpler workflow in JDK 25 LTS and JDK 26–27 for modern development.

**Most important point:** An application running successfully with `-XX:AOTCache=app.aot` **does not by itself prove** the JVM loaded that cache. With `AOTMode=auto`, HotSpot can **continue running without using the cache** whenever the cache is unusable. Therefore, you must inspect JVM diagnostics or use a fail-fast mode during verification.

### Version Status (Updated 2026-11-29)

| JDK | JEP | What still applies |
| --- | --- | --- |
| **24** | [JEP 483](https://openjdk.org/jeps/483) | AOT class loading/linking is **final**; cache creation uses **two JVM commands**: `record` then `create`. |
| **25 LTS** | [JEP 514](https://openjdk.org/jeps/514), [JEP 515](https://openjdk.org/jeps/515) | `-XX:AOTCacheOutput=app.aot` allows **training and assembly in one user command**; the cache also supports **method execution profiles** to improve warm-up. |
| **26** | [JEP 516](https://openjdk.org/jeps/516) | Improves AOT object storage so it works with more garbage collectors, including ZGC. |
| **27** | Continues AOT mechanisms | Uses `AOTCacheOutput` and `AOTCache`; diagnoses via `-Xlog:aot` and provides **`AOTMode=required`** for fail-fast verification. |

**JDK 24 (non-LTS)** is the context for learning JEP 483. When starting a new system, prefer a JDK actively supported in your deployment environment, such as JDK 25 LTS, and **do not copy legacy commands verbatim into JDK 27 when clearer modern syntax exists**. `-XX:...` flags are mechanisms of **HotSpot / compatible JDKs**, not guarantees that every JVM vendor or Java SE implementation exposes the exact same options.

## 2. What Does the AOT Cache Store, and What Does It Not?

In **JDK 24**, the AOT cache contains pre-prepared artifacts for class loading and linking, including **Java class metadata and safely cacheable heap objects**. It inherits the class-sharing concept (CDS) while also allowing pre-optimization of certain linking steps before the application actually runs.

When an application starts:

```mermaid
flowchart LR
    A["app.jar + matching JDK"] --> B["Training: run representative workload"]
    B --> C["app.aotconfig"]
    C --> D["Assembly: build app.aot"]
    D --> E["Deploy app.jar + app.aot"]
    E --> F["Production JVM"]
    F --> G{"Cache valid?"}
    G -->|"Yes"| H["Use AOT data"]
    G -->|"No + auto"| I["Fallback; app still runs"]
    G -->|"No + required/on"| J["JVM reports error and exits"]
```

Key takeaways:

- **Training** observes execution paths of the application to identify which classes and artifacts to prepare.
- **Assembly** builds the `.aot` cache file from the recorded data.
- **Production** loads a compatible cache to reduce part of startup cost; JIT, GC, class loading, and other runtime work **still occur**.
- **Not a RAM snapshot of a process** that restores all state like a checkpoint. User sessions, transactions, network connections, and request state are not "frozen and restored" in that sense.
- **Not a native-image compiler.** Input remains a Java application, launched via `java` on a suitable JVM.
- **Does not promise a fixed percentage improvement.** Startup depends on CPU, classpath, I/O, framework, training workload, JVM settings, and the application itself.

Starting in JDK 25, AOT also stores **method execution profiles** via JEP 515 to help JIT optimize earlier. Do not interpret this as "JDK 24 already compiled all machine code ahead of time" or "JDK 27 no longer needs JIT"; those descriptions are inaccurate.

## 3. Preparing a Reproducible Application JAR

We will build a small Java program with **deterministic output**. Treat the commands below as hands-on instructions in **a dedicated demo directory**; authoring this lesson creates no extra Java source files outside the two assigned Markdown/YAML files.

Save the following as **`AotStartupDemo.java`** in your practice environment:

```java
import java.util.List;

public final class AotStartupDemo {

    record Item(String name, int unitPriceCents, int quantity) {}

    static final class PricingService {
        int totalWithDiscount(List<Item> items) {
            int subtotal = items.stream()
                    .mapToInt(item ->
                            Math.multiplyExact(
                                    item.unitPriceCents(),
                                    item.quantity()))
                    .sum();

            // 10% discount per the example's integer arithmetic rule.
            return subtotal - subtotal / 10;
        }
    }

    public static void main(String[] args) {
        List<Item> items = List.of(
                new Item("book", 1_200, 2),
                new Item("pen", 300, 4));

        int amount = new PricingService().totalWithDiscount(items);
        System.out.println("Invoice total (cents) = " + amount);
    }
}
```

Arithmetic check: `2 × 1200 + 4 × 300 = 3600` cents; a 10% discount leaves **3240** cents. Every successful run should print:

```text
Invoice total (cents) = 3240
```

This is merely an arithmetic example involving class loading, a record, a lambda, a stream, and a service class. Because the application is tiny, **you may not measure any significant startup improvement**. When evaluating real systems, use the actual application and workload rather than relying on this example to claim speedups.

### 3.1. Compiling and Packaging

Use the **exact JDK that will create and run the cache** (for example, JDK 24 for the JEP 483 workflow):

```bash
java -version
javac -version
javac --release 24 -d classes AotStartupDemo.java
jar --create --file app.jar --main-class AotStartupDemo -C classes .
java -jar app.jar
```

When practicing on JDK 25/26/27, you can still pass `javac --release 24` to constrain language/bytecode and APIs to the JDK 24 baseline for the demo program; **that does not allow reusing an AOT cache across different JDKs**.

Choose a **JAR rather than a class directory** to avoid certain AOT/CDS limitations/differences when the classpath contains unpacked directories. For applications with many dependencies, ensure they are packaged and placed on the classpath in an AOT-compatible layout.

### 3.2. Keeping Runtime Inputs Consistent

Training, assembly, and production must stay consistent across relevant components:

- `app.jar` must be the **exact same version** with identical contents; avoid rebuilding the JAR between phases.
- If the application uses `-cp` with multiple dependency JARs, keep the **same classpath and order**. Avoid wildcards `*` that can alter order or membership at deployment time.
- Use a **matching JDK release, OS, and CPU architecture**. A cache cannot be freely moved from JDK 24 to JDK 25 or from Linux x64 to Windows/AArch64.
- Keep VM/module/classloader options affecting class loading/linking consistent; some Java agents or JVMTI class-file load hooks can render the cache unusable.
- Build the cache inside a traceable build/deploy pipeline: whenever the JAR or platform changes, **regenerate the cache**.

Remember that **having an `app.aot` file on disk is only a precondition**, not proof that the JVM loaded it.

## 4. Exact Workflow on **JDK 24**: `record → create → production`

In JEP 483, the full workflow has **three phases**, corresponding to **two preparation commands plus one production command**.

### 4.1. Phase 1 — Training (`record`)

```bash
java -XX:AOTMode=record -XX:AOTConfiguration=app.aotconfig -jar app.jar
```

What happens?

1. **The application actually runs**: `main` is invoked, printing `Invoice total (cents) = 3240`.
2. HotSpot observes class loading/linking work during the training workload.
3. When training ends, data needed for assembly is written to **`app.aotconfig`**.

**`.aotconfig` is not yet a cache for production use.** It is intermediate data for the next phase. Do not run the application with `-XX:AOTCache=app.aotconfig`.

For a non-exiting server, **design a controlled training stop point** to reach a representative warm-up state and then shut down cleanly. Do not train by arbitrarily killing the process and assuming the recording file was written completely. If it must touch a DB, broker, or external API, use a safe test environment; **training executes real code and can cause side effects**.

### 4.2. Phase 2 — Assembly (`create`)

```bash
java -XX:AOTMode=create -XX:AOTConfiguration=app.aotconfig -XX:AOTCache=app.aot -jar app.jar
```

This phase **reads `app.aotconfig` and builds `app.aot`**. The JVM **does not run `main` again** in `create` mode. Do not expect a second `Invoice total` line; verify that `app.aot` was generated and the command exited cleanly.

Keeping `-jar app.jar` in the creation command gives the JVM the same application context as training. For large apps, assembly may need dedicated memory/CPU; put it in the build pipeline or preparation stage rather than re-running it on every startup.

Once `app.aot` is created, `app.aotconfig` can be discarded in deployment (keep it for debugging if needed). **Production only needs the application and matching cache**, with no need to re-run `record`.

### 4.3. Phase 3 — Production (`AOTCache`)

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

The business output remains:

```text
Invoice total (cents) = 3240
```

If the cache is valid, the JVM can reuse pre-prepared class loading/linking artifacts. If not, **default `auto` mode can fall back** and still print the right output. Therefore, **do not stop verification here**.

You can spell out the normal mode explicitly:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -jar app.jar
```

`AOTMode=auto` fits production when availability outweighs strictly requiring the cache. For verification testing, however, we need **JVM logs** and a **fail-fast** check.

## 5. **Confirming the JVM Actually Uses the Cache on JDK 24**

### 5.1. Enabling `-Xlog:cds` Logging

Oracle documents using CDS logs to diagnose AOT cache loading in JDK 24:

```bash
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:cds=info -jar app.jar
```

Inspect JVM logs for entries showing that the **specific archive/cache was opened and mapped successfully**, not merely "application started." If the cache is rejected, logs can report why: mismatched classpath, unreadable file, incompatible VM configuration, different JDK, or metadata mismatch.

**Reading the results accurately:**

- Log confirms **the `app.aot` cache was loaded**: evidence of actual usage.
- Log only shows the **JDK's default CDS archive**: not enough to prove the **application's** cache was used; the JVM ships with its own default archive.
- No clear AOT log, yet the app runs: insufficient evidence; raise the log level or test `AOTMode=on`.
- `app.aot` exists and has size > 0: confirms the file was created, **not** that the runtime used it.

You can inspect where classes are loaded from:

```bash
java -XX:AOTCache=app.aot -Xlog:class+load=info -jar app.jar
```

When classes load from an archive, class-loading logs can show a source like **`shared objects file`**. That is supporting evidence, though you **must still distinguish application classes** such as `AotStartupDemo` from standard JDK classes already inside the default CDS archive.

### 5.2. Fail-Fast Verification with `AOTMode=on` (JDK 24)

```bash
java -XX:AOTMode=on -XX:AOTCache=app.aot -jar app.jar
```

On **JDK 24**, `on` requires the JVM to use the specified AOT cache. If the cache cannot be loaded, the JVM **reports an error and exits** instead of falling back. Therefore, succeeding with the matching `app.aot` cache is a stronger verification signal than running `auto` alone.

**Do not recommend fail-fast in every production environment**: a VM option change from the deployment platform or an added observability agent could prevent the process from starting. Use it in **post-build smoke tests/CI**; if production prioritizes availability when a cache is incompatible, prefer `auto` paired with monitoring to detect skipped caches.

### 5.3. Negative Test: Simulating a Missing Cache

```bash
# 1) Auto: application can still run normally via fallback.
java -XX:AOTMode=auto -XX:AOTCache=missing.aot -Xlog:cds=info -jar app.jar

# 2) On: requires cache; must fail when missing/unusable.
java -XX:AOTMode=on -XX:AOTCache=missing.aot -jar app.jar
```

When `missing.aot` **truly does not exist**, the first case should still print the business result `3240` without using the cache; the second case must fail to start normally. If both "succeed," check the filename, working directory, JVM selection, and launcher arguments.

**Never delete the cache in live production as an experiment.** Run negative tests in an isolated environment to ensure customer-facing services are unaffected.

## 6. **JDK 25–27:** Simpler Cache Creation with `AOTCacheOutput`

JEP 514 in **JDK 25** introduces:

```bash
java -XX:AOTCacheOutput=app.aot -jar app.jar
```

This single command:

1. Launches the application in a **training run**.
2. Records the required configuration data.
3. Automatically runs **assembly** in an auxiliary JVM process.
4. Produces **`app.aot`** for subsequent runs.

For demo apps with a brief `main`, this is great for learning. In real projects, control training termination and resources carefully; this command is **not a JDK 24 feature**.

After creating the cache:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

This is the **recommended workflow for most applications on JDK 25 LTS or newer**, as it is concise and reduces manual steps. When training and assembly need different resource allocations, you can still use separate `record`/`create` phases (still supported in JDK 25–27).

### 6.1. Diagnostics on JDK 27

On **JDK 27**, Oracle recommends **`-Xlog:aot`** when inspecting cache behavior:

```bash
# Enable logging to see whether the JVM accepts app.aot.
java -XX:AOTMode=auto -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Require the exact cache: fail-fast check.
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Negative test: nonexistent file makes required mode fail.
java -XX:AOTMode=required -XX:AOTCache=missing.aot -Xlog:aot=info -jar app.jar
```

**`required` is the preferred name in JDK 27.** `AOTMode=on` remains an alias for `required` but is **discouraged** and may be removed in future releases. When studying **JDK 24**, using `on` matches that release's docs; when writing operational scripts for **JDK 27**, use `required`. Do not mix the two and assume every JDK supports the exact same mode keywords.

### 6.2. Modes by Purpose

| Mode | Suitable JDK | Behavior | When to use |
| --- | --- | --- | --- |
| `-XX:AOTMode=record` | 24–27 | Runs training workload, writes config. | Need to separate training from assembly. |
| `-XX:AOTMode=create` | 24–27 | Builds cache from config, **does not run app**. | Offline assembly or separated resources. |
| `-XX:AOTMode=auto` | 24–27 | Uses cache if valid; can fall back. | Production prioritizing availability. |
| `-XX:AOTMode=on` | JDK 24; legacy alias in JDK 27 | Fail-fast if cache is unusable. | Verifying **JDK 24**. |
| `-XX:AOTMode=required` | JDK 27 | Fail-fast if cache is unusable. | Verifying **JDK 27**. |
| `-XX:AOTMode=off` | 24–27 | Does not use AOT cache. | Comparison/diagnostics; not a "disable app AOT only" baseline. |
| `-XX:AOTCacheOutput=app.aot` | **25+** | Single command for training + assembly. | Concise workflow on modern JDKs. |

**Note:** This table highlights reliable usage in **JDK 24 and 27**. Do not infer that `required` is valid syntax on every intermediate release; on **JDK 25/26**, consult the `java` manpage for your exact runtime when scripting fail-fast checks.

### 6.3. Cost of the "Single Command"

`AOTCacheOutput` does not make two phases cost zero resources: the launcher coordinates an extra **assembly JVM**. Cache creation can demand **significant CPU and memory**, and overlapping heaps can pressure small build machines. If memory-constrained, separate `record` and `create` or provision a cache-building host with adequate resources.

For long-lived services, never enable `AOTCacheOutput` unconditionally on **every production start**, because training must exit to produce the cache; the standard workflow is to **train beforehand** and **deploy the generated cache**.

### 6.4. Improvements Through JDK 27

- **JDK 24 / JEP 483:** class loading/linking and caching foundational AOT artifacts.
- **JDK 25 / JEP 514:** concise `AOTCacheOutput` invocation.
- **JDK 25 / JEP 515:** method execution profiles from training can help JIT warm up faster.
- **JDK 26 / JEP 516:** object caching updated for broader GC compatibility, including ZGC.
- **JDK 27:** cache workflow and `-Xlog:aot` / `required` checks continue to be supported.

Do not assume JDK 24 performance figures apply unchanged to JDK 25/27: optimization mechanisms and workloads differ. **Regenerate the cache on the target JDK and re-measure.**

## 7. Recognizing **Cache Hit**, **Cache Miss**, and Fallback

### 7.1. Four Levels of Evidence

| Observation | Valid conclusion | Insufficient to conclude |
| --- | --- | --- |
| `app.aot` exists, size > 0 | A cache file was created. | The runtime opened or used the file. |
| App runs correctly with `-XX:AOTCache` | Business logic still works. | A cache hit occurred, since `auto` can fall back. |
| JVM log states **`app.aot` cache loaded successfully** | The cache was accepted/mapped. | Every class or operation came from cache; AOT does not cover the entire app. |
| **`on` (JDK 24)** or **`required` (JDK 27)** succeeds with cache and logs the right path | Strong verification that the cache was required and accepted by the JVM. | How many ms startup improved; benchmarking is still needed. |

In logs, prioritize confirming the **exact archive path**, not confusing it with the default CDS archive. To check whether application classes come from the archive, enable `-Xlog:class+load=info` and inspect the load source of **application classes**; `shared objects file` lines for standard JDK classes alone do not prove the application cache took effect.

### 7.2. Sample Observation Scenarios

In a JDK 27 test environment:

```bash
# Valid cache: strict check.
java -XX:AOTMode=required -XX:AOTCache=app.aot -Xlog:aot=info -jar app.jar

# Nonexistent cache: must stop instead of falling back.
java -XX:AOTMode=required -XX:AOTCache=not-present.aot -Xlog:aot=info -jar app.jar

# Nonexistent cache, yet auto can keep running.
java -XX:AOTMode=auto -XX:AOTCache=not-present.aot -Xlog:aot=info -jar app.jar
```

Expected behavior in principle:

1. The first case **succeeds** using the compatible cache file and prints invoice `3240`.
2. The second case **fails at JVM startup**; do not treat this as an application business bug.
3. The third case **can continue running**, printing invoice `3240`, while logs indicate the cache could not be used or the JVM fell back to non-AOT mode.

This section avoids prescribing **fixed log message strings**, since wording, levels, and tags can vary across JDK updates. In practice, save **full logs, exit codes, JDK version, launcher command, and JAR/cache hashes**.

### 7.3. Why `-XX:AOTMode=off` Is Not the Only Baseline

```bash
java -XX:AOTMode=off -jar app.jar
```

This disables AOT caching and can also alter usage of the default archive, so runtime differs from "normal JVM without an app cache." To measure the benefit **specifically of `app.aot`**, compare:

- **Default baseline:** `java -jar app.jar` — the JVM can still use default optimizations such as the JDK's bundled CDS.
- **With app cache:** `java -XX:AOTCache=app.aot -jar app.jar` — confirm cache usage with logs / fail-fast.

`AOTMode=off` remains useful for diagnostics and negative testing, but always state the mode difference clearly when reporting performance results.

## 8. Why Might the Cache Go Unused Even Though the App Runs?

An `.aot` file is bound to the **application build, JDK version, operating system, and CPU architecture**. Changing any of these requires regenerating the cache. Additional dependencies include classpath/module graph, metadata, and compatible VM options.

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| `AOTCache=app.aot` given with no benefit; `auto` still runs. | JVM fell back because the cache is invalid. | Enable `-Xlog:cds` (JDK 24) or `-Xlog:aot` (JDK 27); run fail-fast in CI. |
| Cannot open cache file. | Wrong working directory, path, read permissions, or corrupted file. | Use absolute paths in deployment; check file and permissions. |
| Cache built on JDK 24, runtime is JDK 25/27. | Cache is **JDK-version incompatible**. | Rebuild cache on target JDK; changing `javac --release` alone is not enough. |
| Cache from Linux x64 used on Windows/AArch64. | Different OS/CPU. | Build caches per OS/architecture/platform image. |
| Rebuilt/redeployed `app.jar` or dependency JAR. | Contents, timestamps, or class paths changed. | Build cache from the exact final artifact; lock classpath and order. |
| Class directory or wildcard `-cp "lib/*"` used. | Classpath layout is hard to reproduce or violates archive restrictions. | Prefer **explicit JARs**, stable paths, and fixed order. |
| Important classes were not loaded during training. | Unrepresentative training workload; AOT covers only observed eligible classes. | Exercise key startup paths in training; measure actually cached classes. |
| Java agent, JVMTI class-file load hook, `--patch-module`, or special VM flag present. | Can alter bytecode/module graph or conflict with AOT class linking. | Read logs, verify options in **both training and production**; rebuild cache if needed. |
| Cache built in image A, deployed in image B. | Different JDK build, runtime package, path, or base OS. | Pin image/tag/digest; rebuild cache from the exact target environment. |
| `-XX:AOTMode=required` stops the app from starting. | JVM detected an invalid cache and stopped intentionally. | Read error, rebuild cache; restrict `required` to strict/verification flows. |
| Cache file exists, yet app classes load from JAR. | Not all classes are archivable; may reflect training gaps or loader limits. | Check `class+load` logs and compare coverage; do not expect 100%. |

**Never bypass classloader safety, bytecode verification, or manually patch the cache file** to "force the JVM to accept it." `.aot` is a JVM-generated binary artifact, not a source format for manual editing.

### 8.1. AOT Class Linking and VM Options

`-XX:+AOTClassLinking` lets the JVM perform deeper pre-linking steps (such as certain `invokedynamic` resolutions) during cache creation. However, caches built with pre-linking can be **incompatible with certain runtime arguments** or bytecode instrumentation tools.

Per Oracle, when `-XX:AOTMode` is explicitly specified, AOT class linking is enabled by default in the corresponding workflow; it can be disabled via `-XX:-AOTClassLinking` when compatibility requires it. **Do not toggle it arbitrarily** between phases assuming the cache will work identically. Use JVM logs and follow project testing policies.

If a Java agent actively transforms classes at load time, verify whether those transformations are compatible with AOT linking. Having an AOT cache does not make instrumentation, dynamic loading, or reflection disappear.

## 9. Representative Training and Handling Side Effects

A good training run should touch classes and execution paths **commonly encountered during production startup**, without performing dangerous actions just to "warm up" the cache.

### 9.1. Choosing a Training Workload

For a REST service, you typically want to exercise:

1. Framework initialization, DI container, configuration parser, and route handlers.
2. Serialization/deserialization, HTTP client, logging, and essential modules setup.
3. A few **safe** requests using test data to trigger key initialization paths.
4. Significant startup branches, without forcing rarely used classes to load.
5. Clean application shutdown to complete configuration recording and assembly.

**Training runs real code.** If your app writes to a database, sends emails, triggers payments, or calls external APIs, those actions can **happen during training**. Therefore:

- Use test accounts and staging infrastructure; never provide production credentials.
- Use synthetic data; never copy sensitive data into caches/traces.
- Isolate environments for any side-effecting operations.
- If using a framework's "exit after initialization" support for training, enable it **only during training** and verify its class-loading semantics match production closely.
- Never expect the cache to undo database writes executed during training.

The cache can contain archived heap objects, so **manage access permissions and cache lifecycle as a sensitive build artifact**; avoid training with unnecessary secrets.

### 9.2. Separating Training and Deployment

```mermaid
flowchart TD
    A["Build immutable app.jar"] --> B["Use target JDK/OS/CPU"]
    B --> C["Train with test workload"]
    C --> D["Create app.aot"]
    D --> E["Verify file and logs in smoke test"]
    E --> F{"Fail-fast test passes?"}
    F -->|"No"| G["Analyze logs; fix cache and rebuild"]
    F -->|"Yes"| H["Package app.jar + app.aot"]
    H --> I["Deploy production with auto"]
    I --> J["Monitor cache usage & startup"]
```

If deploying across multiple CPU architectures, set up **separate build/cache branches per architecture**. When switching JDK vendors or applying JVM patch updates, check vendor compatibility and **regenerate caches to avoid risk**. A cache built on a developer laptop is not automatically valid inside a production container.

## 10. Measuring Impact: Startup, Warm-Up, and Correctness

**Cache loaded successfully** and **cache delivers measurable gains** are two distinct claims. Verify both.

### 10.1. Metrics

| Metric | How to interpret |
| --- | --- |
| **Startup latency** | From JVM launch until the application is ready to serve, not just the first `main` line. |
| **Warm-up latency** | Time until the system reaches stable throughput/latency under representative load. |
| **Time to first request** | Latency of the first request or first successful response; may include library loading and I/O. |
| **p50/p95/p99 latency** | Evaluate percentile latency under load rather than recording averages alone. |
| **CPU / RSS / memory footprint** | The cache can alter memory/CPU costs depending on JDK and workload. |
| **Cache use evidence** | AOT/CDS logs, `required/on` smoke test, class-loading source, recorded actual cache path. |

### 10.2. Minimum Experiment

Hold **JAR, JDK, OS/CPU, non-AOT VM options**, inputs, and startup conditions constant. Run multiple iterations, ideally alternating baseline and cached runs to reduce bias from page cache and CPU load.

Baseline:

```bash
java -jar app.jar
```

With cache:

```bash
java -XX:AOTCache=app.aot -jar app.jar
```

Before measuring, confirm the cached run via logs and fail-fast as in Sections 5/6. Include **only runs where the cache actually loaded**. Record:

- Exact `java -version` output and cache build timestamp.
- Hash/contents of JARs, classpath, environment, and VM settings.
- Individual iteration timings; median, p95, and spread/variance.
- Startup/readiness endpoint timings and representative warm-up requests.
- Presence or absence of instrumentation agents, tracing exporters, or remote service noise.

For a tiny application like `AotStartupDemo`, differences may fall within measurement noise. Use JFR, profilers, and real-application telemetry before committing AOT caching to CI/CD pipelines.

### 10.3. Performance and Correctness

Verify identical business responses between cached and baseline runs: monetary totals, JSON schemas, security configuration, route mappings, exception types, and error handling. The AOT cache is a **startup optimization** and must never alter program correctness.

Requests depending on dynamic configuration must still read runtime configuration accurately. Never design applications expecting the cache to preserve configuration values or business data "from training day" in place of proper configuration management.

## 11. Bringing the Cache into Containers and CI/CD

An AOT cache does not ride inside the JAR automatically. Build/deploy must manage **both artifacts**:

```text
release/
  app.jar
  app.aot
```

In a container deployment, you might run (illustrative entrypoint):

```dockerfile
# Illustrative run line only; not a complete Dockerfile.
ENTRYPOINT ["java", "-XX:AOTCache=/opt/app/app.aot", "-jar", "/opt/app/app.jar"]
```

The image must include `/opt/app/app.jar` and `/opt/app/app.aot` with proper read permissions and a matching JDK/architecture. **Never copy a cache built on another JDK into an image without verification**, even if the JAR is identical.

A practical pipeline can include:

1. **Build** an immutable JAR tagged with version/hash.
2. **Prepare a training environment** using the JDK/runtime image matching production.
3. **Record/create** (JDK 24) or **`AOTCacheOutput`** (JDK 25+) on a safe workload.
4. **Validate:** confirm file existence, run **`required/on`** in a smoke test, and verify logs point to the expected archive path.
5. **Functional tests:** cached and baseline runs yield identical results.
6. **Publish** matched-version JAR and AOT cache, packaged per OS/architecture.
7. **Monitor production** with `auto` and proper logging; alert via health checks or telemetry if the cache is skipped.
8. **Invalidate/rebuild** the cache whenever the JAR, dependencies, Java runtime, architecture, or relevant VM options change.

Never run `-XX:AOTCacheOutput` unconditionally at every container startup: doing so makes every container run training and assembly instead of reusing a prebuilt cache, inflating startup time and resource usage.

### 11.1. When Should `required` Be Enforced in Production?

By default, **`auto` is usually safer for availability**. `required` is appropriate when:

- You **accept** that the application will fail to start if the cache is missing.
- The cache artifact is managed as a mandatory dependency.
- Build/deploy checks and rollback procedures are in place.
- SRE/operations actively monitor fail-fast startup reasons.

If the cache is purely a performance optimization, prefer **cache failure → fallback + alert** instead of turning an `.aot` path mistake into a service outage. Ensure fallback is **observable**, so degraded startup performance does not go unnoticed.

## 12. Common Pitfalls and Verification FAQ

| Question or misconception | Answer / resolution |
| --- | --- |
| "Having `app.aot` proves the JVM uses AOT?" | **No.** Enable `-Xlog:cds` (JDK 24) or `-Xlog:aot` (JDK 27); test fail-fast mode in smoke tests. |
| "The app still runs when `app.aot` is missing; why no error?" | `AOTMode=auto` can fall back. This is by design to preserve startup, not proof of cache usage. |
| "`-XX:AOTMode=on` is the latest flag on every JDK?" | JDK 24 uses `on`; JDK 27 prefers `required`, with `on` kept only as a discouraged alias. |
| "Can JDK 24 use `-XX:AOTCacheOutput`?" | **No**; that is a **JDK 25 / JEP 514** improvement. JDK 24 requires `record` and `create`. |
| "If the JAR is identical, does a JDK 24 cache work on JDK 27?" | **No**; caches depend on JDK release, OS/architecture, and classpath/options. |
| "Can I ship `app.aot` to run on a machine without Java?" | **No**; a matching JVM and application are still required. It is not a native executable. |
| "Does the cache replace all class loading and JIT?" | **No**; unseen/dynamic classes and runtime JIT work still happen. |
| "Is seeing `shared objects file` on `java.lang.String` enough?" | **No**; the JVM has a default CDS archive. Check **application classes** and the `app.aot` archive. |
| "Training to build a cache won't call DBs or remote APIs?" | **False**; training **runs the real program**. Use sandboxes and test credentials. |
| "One-command AOT cache creation has zero overhead?" | No; `AOTCacheOutput` also runs assembly in an auxiliary JVM, consuming resources. |
| "Measuring `System.currentTimeMillis()` once is enough?" | No; startup is affected by I/O, OS caches, CPU load, and remote dependencies. |
| "Any Spring Boot fat JAR works out of the box?" | Not guaranteed. Launcher/layered JAR structures and classpaths may require unpack/extract mode for AOT/CDS. |
| "Is `AOTMode=off` identical to a `java -jar` baseline?" | Not quite, because a normal JVM may still use its default CDS archive. |
| "AOT archive matches the JDK, why not the Java agent?" | Some JVMTI/class-file transformation options are incompatible with AOT class linking; inspect logs and test the real prod config. |

### Hands-On Exercises

1. Compile **`AotStartupDemo.java`** and package `app.jar`. Confirm `java -jar app.jar` prints `3240` before enabling AOT.
2. On **JDK 24**, run `record` → inspect `app.aotconfig` → `create` → inspect `app.aot` → run with the cache.
3. On **JDK 24**, enable `-Xlog:cds`; locate the log confirming the application cache. Run `AOTMode=on` with a valid cache and a missing file, recording exit codes.
4. On **JDK 25+**, try the one-step command `-XX:AOTCacheOutput=app.aot`; explain which phases the JVM still executes behind the scenes.
5. On **JDK 27**, compare `-XX:AOTMode=auto` and `-XX:AOTMode=required` when passing `missing.aot`. Verify via `-Xlog:aot` how cache usage and fallback differ.
6. Intentionally build a **modified JAR** and try reusing the old cache. Do this only in testing, inspect logs, and regenerate the cache for the new JAR.
7. Run repeated baseline vs. cached benchmarks, reporting median/p95, JDK version, classpath style, and proof the cache was used.
8. Design a build pipeline for **Linux x64** and **Linux AArch64**, explaining why two separate AOT artifacts are required despite identical Java source.
9. For a service that performs a DB write at startup, design an isolated training run, clean shutdown mechanism, and verification that no production side effects occur.

## 13. Official Documentation and Summary Checklist

### Documentation

- [OpenJDK JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): goals of the AOT cache and JDK 24 workflow.
- [Oracle JDK 24 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html#ahead-of-time-cache): describes `-XX:AOTMode=record/create/auto/on`, `-XX:AOTConfiguration`, `-XX:AOTCache`, and using `-Xlog:cds` for diagnostics.
- [OpenJDK JEP 514 — Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514): `-XX:AOTCacheOutput` starting in JDK 25.
- [OpenJDK JEP 515 — Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515): warm-up improvements in JDK 25.
- [OpenJDK JEP 516 — Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516): AOT object caching support across more GCs in JDK 26.
- [Oracle JDK 27 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html#ahead-of-time-cache): modern usage, `AOTCacheOutput`, `AOTMode=required`, and `-Xlog:aot`.
- [Oracle JDK 25 — `java` launcher: Ahead-of-Time Cache](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html#ahead-of-time-cache): intermediate syntax after JEP 514.
- [Spring Framework — JVM AOT Cache](https://docs.spring.io/spring-framework/reference/integration/aot-cache.html): practical notes on JAR/classpath, reading `-Xlog:class+load`, and deployment environments.
- [Spring Boot — Class Data Sharing / AOT Cache](https://docs.spring.io/spring-boot/3.4/reference/packaging/class-data-sharing.html): example training/extract workflow for Spring Boot apps; check framework version before applying.

### Checklist for Confirming the Cache Was Actually Used

- [ ] `app.jar` and `app.aot` were created from the **same application/JDK/OS/CPU**.
- [ ] Training ran with a representative workload, exited cleanly, and caused no production side effects.
- [ ] The runtime actually received `-XX:AOTCache=...` pointing to the right file.
- [ ] JVM logs (JDK 24: **`-Xlog:cds`**; JDK 27: **`-Xlog:aot`**) confirm the application archive was accepted.
- [ ] Smoke tests with **`on` on JDK 24** or **`required` on JDK 27** succeed with a valid cache and **fail** with a missing cache.
- [ ] Business results are identical with and without the cache.
- [ ] Benchmarks use a proper baseline and do not treat file existence or app output as speed proof.
- [ ] Production selects `auto` or `required` based on SLA/tolerance for cache errors and includes a regeneration plan after upgrades.

**Key takeaway:** JDK 24 (**JEP 483**) creates an AOT cache via **`record → create → run`**; starting in JDK 25 (**JEP 514**), the two preparation steps can be replaced with **`-XX:AOTCacheOutput=app.aot`**. At runtime, pass **`-XX:AOTCache=app.aot`**, **but verify the JVM actually used the cache** with logs and fail-fast tests. `auto` can silently fall back, so "ran successfully" is insufficient proof; on JDK 24 use `-Xlog:cds`/`AOTMode=on`, and on JDK 27 use `-Xlog:aot`/`AOTMode=required`. Always regenerate the cache when the JDK, application, or platform changes, and treat AOT as beneficial only when verified on realistic workloads.
