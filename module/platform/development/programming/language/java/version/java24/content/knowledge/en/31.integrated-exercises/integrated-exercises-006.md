# Designing a Startup Experiment with AOT Cache and a `jlink`-Linked Runtime Image

> **Chapter:** Java 24 Integrated Practice  
> **Module:** `JAVA_VERSION_JAVA24` — developing applications on modern JDKs, evaluating standard capabilities and version-dependent mechanisms (Stream Gatherers, Class-File API, virtual threads, AOT, post-quantum cryptography), and choosing appropriate testing and upgrade strategies.  
> **Reference date:** 29/11/2026. This exercise is based on **JDK 24 / JEP 483** and cross-references **JDK 25 / JEPs 514, 515**, **JDK 26 / JEP 516**, and **JDK 27** Java/JLink documentation. It recommends only supported AOT workflows rather than treating legacy options as universal defaults across all JDKs. **This lesson corresponds to STEP 4 authoring:** commands and sources are practice material and have not been benchmarked on live hardware here.

## 1. Practical Problem and Research Questions

A development team deploys a Java microservice with noticeable startup latency caused by framework initialization, configuration, XML parsing, regex compilation, loggers, and cryptographic providers. The team wants to know whether two techniques reduce startup time and deployment cost:

- **HotSpot AOT cache**, introduced in **JDK 24**: uses a **training** run to persist reusable metadata, reducing class loading, linking, and initialization work when new processes start.
- **`jlink` custom runtime image**: links **only the required Java/JDK modules and dependencies** into a runtime directory containing a platform-specific `bin/java` for a **particular OS/CPU**, rather than shipping the entire JDK.

**Direct task:** *Design a startup experiment using AOT cache and a `jlink`-linked image*. What needs quantitative answers is not a generic "Is AOT faster?", but specifically:

1. Holding **JDK vendor/build, OS/CPU, GC, and app version fixed**, how much does AOT cache change startup time?
2. Does a `jlink` image, **with AOT disabled**, differ from the full JDK in startup or footprint?
3. When combining `jlink + AOT`, are the gains additive? How must the cache be built to remain compatible with the image?
4. Does changing AOT cache affect **CPU, peak RSS, startup variance, time to readiness**, and artifact size?
5. Is there proof the **cache actually loaded**, or did the JVM silently fall back to a non-AOT path?
6. Do results change with minimal vs. representative **training workloads**, warm vs. cold **filesystem cache**, or across JDK/OS/CPU/app versions?

The experiment defines **four core groups** on **one JDK release** and one platform, plus two *default* groups for operational comparison.

### 1.1. Do Not Confuse Three Distinct Concepts

| Concept | What is it? | What it is **not** |
|---|---|---|
| **AOT cache** | Application `.aot` artifact built from training, helping HotSpot reuse ahead-of-time preparation. | **Not** a native executable compiling all Java to machine code; does not guarantee faster startup in every case. |
| **`jlink` image** | A runtime directory containing the JVM and selected modules (plus optional launchers). | **Not** GraalVM Native Image; `jlink` alone does not automatically generate an application AOT cache. |
| **CDS / AppCDS** | Sharing class/metadata archives, the historical foundation for AOT evolution. | `jlink --generate-cds-archive` is **not equivalent** to JEP 483 application AOT cache training. |

**Applicability note:** `java.lang.foreign`, `Stream.gather(...)`, the Class-File API, and other Java 24 APIs may appear in real applications, yet a startup experiment **does not require using those APIs**. We intentionally use a **standard modular Java app with zero external dependencies** to isolate the effects of AOT and `jlink` before scaling up to real frameworks/services.

## 2. Version Milestones: How Java 24 Differs from Java 25–27

| JDK | Primary AOT advances | Appropriate cache creation workflow |
|---|---|---|
| **JDK 24** | **[JEP 483](https://openjdk.org/jeps/483): Ahead-of-Time Class Loading & Linking** — AOT cache storing pre-linked classes and heap objects. | **Two commands/phases:** `-XX:AOTMode=record -XX:AOTConfiguration=...`; then `-XX:AOTMode=create -XX:AOTConfiguration=... -XX:AOTCache=...`. |
| **JDK 25** | **[JEP 514](https://openjdk.org/jeps/514): AOT Command-Line Ergonomics**; **[JEP 515](https://openjdk.org/jeps/515): AOT Method Profiling** to aid warmup/JIT. | Can use **`-XX:AOTCacheOutput=app.aot`** in a single launcher invocation (internally still runs training/assembly). |
| **JDK 26** | **[JEP 516](https://openjdk.org/jeps/516): AOT Object Caching with Any GC**, including ZGC. | JDK 25+ workflow stays supported, adding heap-object caching across all GCs. |
| **JDK 27** | Continues prior AOT mechanisms alongside JVM/GC optimizations; **`AOTMode=required`** is the documented fail-fast mode preferred over the `on` alias. | `-XX:AOTCacheOutput=...` to train/create, `-XX:AOTCache=...` to run, `-XX:AOTMode=required` for validation. |

**Critical boundaries:**

- **JDK 24 lacks JEP 514's single-command `-XX:AOTCacheOutput`.** Never copy a JDK 25 guide and claim it works on JDK 24.
- `-XX:AOTMode=on` is the **fail-fast mode in JDK 24**. **JDK 27** uses **`required`** and documents `on` as an alias **discouraged in new configurations**. The examples below match each release.
- **JDK 25/JEP 515** adds *method profiling*, which does **not** mean JDK 24 stores ahead-of-time compiled JIT machine code for your app in the cache.
- **JDK 26/JEP 516** extends AOT heap-object optimizations to all GCs; **do not** assume a cache generated on JDK 24 transfers unchanged to JDK 26/27.
- `-XX:` flags are **HotSpot-specific**: they are not universally guaranteed across every JVM vendor, implementation, or custom build.

Official sources: [Oracle java command JDK 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html), [Oracle java command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), [Oracle JDK 26 significant changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html).

## 3. 2 × 2 Experimental Design: Runtime × AOT

Keep **one specific JDK build** fixed for an experiment run (e.g., a specific JDK 24 update or JDK 27 update). Independent variables:

- **Runtime:** full JDK `$JDK/bin/java` vs. custom `image-lab/bin/java` linked from **the exact same JDK** via `jlink`.
- **Cache:** AOT disabled (`-XX:AOTMode=off`) vs. using a **dedicated** AOT cache trained for that runtime.

| Group ID | Runtime | App AOT | Meaning |
|---|---|---|---|
| **F0 — Full / Off** | Full JDK | Disabled with `-XX:AOTMode=off` | Baseline isolating out AOT/CDS effects. |
| **F1 — Full / AOT** | Full JDK | `full.aot`, trained on full JDK | Improvement from app AOT on the full runtime. |
| **L0 — Linked / Off** | `jlink` image | Disabled with `-XX:AOTMode=off` | Isolated impact of the linked runtime. |
| **L1 — Linked / AOT** | `jlink` image | `linked.aot`, trained on the exact linked image | Combined impact of `jlink` + app AOT. |
| **F-default** | Full JDK | No AOT flags passed | **Realistic** baseline: JDK may use its default CDS/AOT archive. |
| **L-default** | Linked image | No AOT flags passed | Shows whatever default archives the built image already has. |

**Why include the two default groups?** `-XX:AOTMode=off` can disable default AOT/CDS optimizations too. Comparing only F0 against F1 attributes part of the gain to turning off optimizations that normal runs already get by default. F0/F1/L0/L1 control variables cleanly; the *default* groups answer "what do we gain over how we run today?".

### 3.1. Pipeline Diagram

```mermaid
flowchart TD
    A["Single source set and exact JDK build"] --> B["javac -> modular JAR"]
    A --> C["jlink -> custom runtime"]
    B --> D["F0: Full JDK, AOT off"]
    B --> E["F1: Full JDK + full.aot"]
    C --> F["L0: Linked runtime, AOT off"]
    C --> G["L1: Linked runtime + linked.aot"]
    B --> H["Train/create full.aot on Full JDK"]
    C --> I["Train/create linked.aot on Linked JVM"]
    H --> E
    I --> G
    D --> J["Benchmark: wall, CPU, RSS, ready, size"]
    E --> J
    F --> J
    G --> J
```

**Never take `full.aot` built on the full JDK, swap the binary to `image-lab/bin/java`,** and assume the cache gets used. An AOT cache is bound to **JDK build/runtime image, application launch configuration, OS, and CPU**; changing the module graph, image, or JVM options can invalidate the cache. Each AOT group requires its **own training + assembly + load verification**.

## 4. Variable Control Rules Before Starting

For credible measurements, lock down at least these factors:

| Factor | How to control | Why |
|---|---|---|
| **JDK vendor/build** | Record `java -version`, image digest, patch build. | JIT/GC/AOT changes across releases alter results. |
| **OS/CPU** | Same host/CPU microarchitecture, kernel, architecture, CPU frequency policy. | Caches are not portable across OS/CPU; hardware dominates startup. |
| **JVM flags** | Same `-Xms/-Xmx`, collector, module options, logging flags (except the tested variable). | Heap, GC, CDS/AOT, and module graph affect startup. |
| **App artifact** | Same SHA-256 of `mlib/lab.startup.jar`, same data/config. | Changing bytecode/resources can invalidate the cache. |
| **Training workload** | Exercise the same feature paths matching real execution in each runtime. | Cache helps only code/class/object paths reached during training. |
| **Filesystem cache** | Separate **warm page cache** vs. **cold-ish** measurements if designed. | Reading modules/archives depends heavily on OS page cache. |
| **Machine load** | Avoid competing containers, cron jobs, concurrent builds/downloads, thermal throttling. | Variance from noisy neighbors is not JDK behavior. |
| **Process lifetime** | Lab app **prints READY and exits immediately**; real services measure until health readiness. | `/usr/bin/time` measures total process lifetime, not readiness directly. |
| **Repetitions** | At least 20–30 runs per group, interleaved in order. | Single noisy runs cannot support p50/p95 conclusions. |

**Never merge JDK 24 and JDK 27 numbers into one F0/F1 comparison.** Build **one 2×2 matrix per JDK**; comparing across the two matrices evaluates **all JVM differences**, not AOT alone.

## 5. Preparing the Environment and Lab Project Layout

The commands below use **Bash on Linux** and require GNU `/usr/bin/time` for detailed metrics. On macOS/Windows, module path separators, utilities, and CPU/RSS tools differ; a PowerShell example appears later.

Requirements:

- **64-bit JDK 24+** supporting HotSpot AOT, with `javac`, `jar`, and `jlink`.
- Know the exact `JAVA_HOME` for the tested JDK; never mix JDK 27 `jlink` with JDK 24 `java`.
- A **clean working directory** dedicated to the lab with no stale artifacts; never reuse `.aot` files from prior runs.
- CPU, RAM, disk, and write permissions for `mlib`, `image-lab`, `build`, and `results`.
- No internet, Maven, Gradle, or third-party frameworks needed for the sample Java code.

Create the layout on **the learner's own practice machine**:

```bash
mkdir -p startup-lab/src/lab.startup/lab/startup
cd startup-lab
mkdir -p mods mlib build results

# Use one JDK throughout the lab; verify first:
export JDK="$JAVA_HOME"
"$JDK/bin/java" -version
"$JDK/bin/javac" -version
"$JDK/bin/jlink" --version
```

Directory tree after the learner creates sources and runs the steps:

```text
startup-lab/
  src/
    lab.startup/
      module-info.java
      lab/startup/Main.java
  mods/                       # compiled classes
  mlib/lab.startup.jar        # modular JAR used by Full JDK
  image-lab/                  # jlink-created runtime
  build/
    full.aotconfig
    full.aot
    linked.aotconfig
    linked.aot
  results/                    # measurement logs and CSVs
```

**Do not write these sample sources into this knowledge module.** The listed `Main.java`, `module-info.java`, JAR, image, and caches are **artifacts created by the learner** during the lab, not repository files to modify while authoring Markdown.

## 6. Sample Java App: Verifiable Modular Startup Workload

We simulate three common startup tasks: parsing XML config, normalizing/matching strings, and computing a SHA-256 checksum. These force the JVM to load several library classes while producing **deterministic output** to verify correctness across all four groups.

File `src/lab.startup/module-info.java`:

```java
module lab.startup {
    requires java.xml;
    requires java.logging;
}
```

File `src/lab.startup/lab/startup/Main.java`:

```java
package lab.startup;

import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.time.format.DateTimeFormatter;
import java.util.HexFormat;
import java.util.Locale;
import java.util.logging.Logger;
import java.util.regex.Pattern;
import java.util.stream.IntStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.xml.sax.InputSource;

public final class Main {
    private static final Logger LOG =
            Logger.getLogger(Main.class.getName());

    private static int configWorkers() throws Exception {
        String xml = "<application><workers>240</workers></application>";
        DocumentBuilderFactory factory =
                DocumentBuilderFactory.newInstance();
        factory.setFeature(
                XMLConstants.FEATURE_SECURE_PROCESSING, true);
        var doc = factory.newDocumentBuilder()
                .parse(new InputSource(new StringReader(xml)));
        return Integer.parseInt(
                doc.getElementsByTagName("workers")
                        .item(0).getTextContent());
    }

    private static long prepareRoutes(int count) {
        Pattern route = Pattern.compile("route-([0-9]{3})");
        return IntStream.range(0, count)
                .mapToObj(i -> String.format(
                        Locale.ROOT, "route-%03d", i))
                .filter(value -> route.matcher(value).matches())
                .mapToLong(value ->
                        Long.parseLong(value.substring("route-".length())))
                .sum();
    }

    public static void main(String[] args) throws Exception {
        // Measures only from main() entry, EXCLUDING JVM startup time.
        long mainStart = System.nanoTime();

        int workers = configWorkers();
        long checksumInput = prepareRoutes(workers);
        String timestamp = DateTimeFormatter.ISO_INSTANT.format(
                Instant.parse("2026-09-01T00:00:00Z"));

        byte[] bytes = ("v1|" + workers + "|" + checksumInput
                + "|" + timestamp).getBytes(StandardCharsets.UTF_8);
        String digest = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256").digest(bytes));

        LOG.fine("Startup workflow complete");
        double mainMs =
                (System.nanoTime() - mainStart) / 1_000_000.0;

        System.out.printf(Locale.ROOT,
                "READY checksum=%s main_ms=%.3f%n", digest, mainMs);
    }
}
```

**Why design it this way?**

- `module-info.java` makes the app a **named module**, compatible with `jlink --add-modules lab.startup`.
- `java.xml` and `java.logging` are explicit dependencies; `java.base` is always implicitly required.
- XML avoids external entities/DTDs and enables `FEATURE_SECURE_PROCESSING`, preventing an insecure XML parsing example.
- `SHA-256` hashes fixed data to prove all four execution variants yield the **same checksum**, avoiding random networks or files.
- Only **one `READY` line** prints near process exit, letting GNU `time` capture **startup + work + exit** close to readiness, **though not an exact readiness probe for long-lived services**.
- `main_ms` measures **only time inside `main`**: it excludes JVM boot, bootstrap, module resolution, and most pre-`main` class loading. **Never substitute it for an external wall-clock metric.**

**Do not expect dramatic speedups from this tiny program.** It is a **control workload** for practicing the AOT + `jlink` workflow. Real services have heavier frameworks and I/O; after validating the small lab, repeat the design on a representative workload.

### 6.1. Compiling and Packaging the Module

```bash
# Command for JDK 24+; clean mods/mlib whenever switching JDKs.
"$JDK/bin/javac" --release 24 \
  --module-source-path src -d mods -m lab.startup

"$JDK/bin/jar" --create \
  --file mlib/lab.startup.jar \
  --main-class lab.startup.Main \
  -C mods/lab.startup .

# Inspect module descriptor inside the JAR:
"$JDK/bin/jar" --describe-module \
  --file mlib/lab.startup.jar

# Run with Full JDK; no user-built AOT cache yet:
"$JDK/bin/java" --module-path mlib \
  --module lab.startup/lab.startup.Main
```

Verify output starts with `READY checksum=`; the hash must stay **identical** across all variants (unless source/data changes). `main_ms` depends on the host; never assert a hard-coded timing number.

## 7. Linking a Custom Runtime Image with `jlink`

`jlink` is the **standard JDK tool** for linking modules and their dependencies into a **custom runtime image**. Because our app has a module descriptor, we can bundle the **app module itself** inside the image and create a `startup` launcher.

```bash
# Ensure image-lab does not already exist before calling jlink.
"$JDK/bin/jlink" \
  --module-path "$JDK/jmods:mlib" \
  --add-modules lab.startup \
  --launcher startup=lab.startup/lab.startup.Main \
  --output image-lab

# Inspect the image and run the bundled app module:
./image-lab/bin/java --version
./image-lab/bin/java --list-modules
./image-lab/bin/java \
  --module lab.startup/lab.startup.Main

# Launcher created by jlink:
./image-lab/bin/startup
```

**Path separator note:** `:` separates **Linux/macOS module path** entries; Windows uses `;`. `$JDK/jmods` requires a full **JDK**, not a minimal JRE. Once `jlink` bundles `lab.startup` into the image, you **no longer pass `--module-path mlib`** to run it.

**Do not add compression or stripping flags in your first experiment.** First compare *full JDK vs. jlink module subset*; afterward you can create a separate image with `--strip-debug --compress=zip-6 --no-header-files --no-man-pages` to measure the disk-size vs. startup trade-off. Mixing multiple flags upfront makes causal attribution harder.

### 7.1. What `jlink` Helps With and Its Limits

- `jlink`'s primary benefit is typically **shrinking the distributed runtime footprint**, removing unused tools/modules, and tightening the module set. Startup may or may not improve depending on the app, OS, and filesystem.
- A custom image embeds **native JVM binaries**, so it is **not portable** across Windows/Linux or x64/AArch64. Build with JDK/artifacts targeting the destination OS/CPU and run integration tests.
- Real apps using `ServiceLoader`/crypto providers, locales, charsets, reflection, JNI/FFM, agents, logging, TLS, and resources may require **modules not visible from `requires` alone**. Use `jdeps --print-module-deps`, `jlink --suggest-providers`, or `--bind-services`, plus integration tests.
- `jlink` cannot automatically link **every third-party non-modular library/automatic module**. Frameworks/classpath apps often distribute a **custom runtime of JDK modules + separate app JARs/dependencies** rather than forcing full JPMS conversion untested.
- Keep **JDK build, OS/CPU, and module set consistent**. Changing the image or module list renders any old AOT cache unverified and requires retraining/recreating it.

### 7.2. Image Size Is Not Final Deployment Size

```bash
# On Linux/macOS, compare original JDK and custom runtime sizes:
du -sh "$JDK" image-lab mlib

# After building AOT caches later:
du -h build/*.aot
```

Count the **total** disk cost of **JAR + linked image + AOT cache + configs/resources + native libs**. If the app module **already lives inside `image-lab`**, do not double-count an identical JAR unless your deployment ships a duplicate copy. `.aotconfig` files are build/training intermediates and usually need not ship to production.

## 8. JDK 24: Building Two Independent AOT Caches per JEP 483

**These commands are specific to JDK 24.** Verify first:

```bash
"$JDK/bin/java" -version
./image-lab/bin/java -version
```

Both must belong to the **exact same JDK 24 build** (`image-lab` linked from `$JDK`). On JDK 25–27 the three-phase workflow still works, though the next section shows the shorter command.

### 8.1. F1 — Train + Create on Full JDK

**Training (application actually executes):**

```bash
"$JDK/bin/java" \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/full.aotconfig \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

**Assembly (application startup logic does not run again):**

```bash
"$JDK/bin/java" \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/full.aotconfig \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

**Run app using the cache:**

```bash
"$JDK/bin/java" \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

Afterwards, confirm `build/full.aotconfig` and `build/full.aot` exist and are non-empty. Never confuse **`record`** with a benchmark sample: it is a **training run** incurring config/cache recording overhead and **must not enter production startup measurements**.

### 8.2. L1 — Train + Create on the `jlink` Image JVM

**All phases** must invoke **`./image-lab/bin/java`**, because this AOT cache targets the linked image.

```bash
# Training:
./image-lab/bin/java \
  -XX:AOTMode=record \
  -XX:AOTConfiguration=build/linked.aotconfig \
  --module lab.startup/lab.startup.Main

# Assembly:
./image-lab/bin/java \
  -XX:AOTMode=create \
  -XX:AOTConfiguration=build/linked.aotconfig \
  -XX:AOTCache=build/linked.aot \
  --module lab.startup/lab.startup.Main

# Deployment:
./image-lab/bin/java \
  -XX:AOTCache=build/linked.aot \
  --module lab.startup/lab.startup.Main
```

**Why not build one shared cache?** The full JDK and custom image have **different JDK module sets/paths and VM configurations**. Even with identical Java source, an AOT cache binds to its training/assembly environment. Build **separate caches** and **test fail-fast** to confirm each runtime loads its cache properly.

### 8.3. Verifying Cache Usage on JDK 24

```bash
# Fail-fast: an incompatible cache causes the JVM to exit
# instead of silently falling back without app AOT optimization.
"$JDK/bin/java" \
  -XX:AOTMode=on \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main

# Inspect CDS/AOT logs:
"$JDK/bin/java" \
  -Xlog:cds=info \
  -XX:AOTCache=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main
```

In **JDK 24**, `AOTMode=auto` may fall back if a cache is unusable; `AOTMode=on` enables **fail-fast testing**, and `-Xlog:cds` provides diagnostics. On **JDK 27**, use `required` as shown next. **Do not blindly enable fail-fast mode in production** if environments may attach incompatible JVMTI agents/options; production commonly uses `auto` paired with monitoring of **actual cache hit/usage**, not merely startup success.

## 9. JDK 25–27: `AOTCacheOutput` Streamlines Cache Creation

Starting in **JDK 25 / JEP 514**, you can run **training + assembly** in a single launcher invocation:

```bash
# Requires JDK 25+; do not run this command on JDK 24.
"$JDK/bin/java" \
  -XX:AOTCacheOutput=build/full.aot \
  --module-path mlib \
  --module lab.startup/lab.startup.Main

# Linked image, also generating its own cache:
./image-lab/bin/java \
  -XX:AOTCacheOutput=build/linked.aot \
  --module lab.startup/lab.startup.Main

# Production run commands remain essentially unchanged:
"$JDK/bin/java" -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main

./image-lab/bin/java -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main
```

**One command line does not mean one JVM process.** JEP 514 executes training and launches an **assembly subprocess** once the application exits; budget **CPU, RAM, and disk** for cache creation. In low-RAM environments, the explicit two-step `record → create` workflow on **JDK 25–27 remains useful** so assembly runs on an appropriately sized builder.

**Production boundary:** `AOTCacheOutput` belongs in the **build/training pipeline**, never in production startup scripts regenerating caches on every boot. Pre-build the `.aot` file, package it with the app/runtime, and enforce appropriate file permissions.

### 9.1. JDK 27: Fail-Fast with Current Mode Name

```bash
# JDK 27: use 'required' when verifying cache compatibility.
"$JDK/bin/java" \
  -XX:AOTMode=required \
  -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main

./image-lab/bin/java \
  -XX:AOTMode=required \
  -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main

# Diagnose cache via unified logging:
"$JDK/bin/java" -Xlog:aot=info \
  -XX:AOTCache=build/full.aot \
  --module-path mlib -m lab.startup/lab.startup.Main
```

Per [Oracle java command JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html), `AOTMode=on` is now an **alias** for `required` and is **discouraged** in new code/configs as it may be deprecated/removed later. `auto` is the fallback-capable production mode requiring **monitoring**; `required` is the **CI verification/fail-fast tool**.

**Check log tags per release:** `-Xlog:cds` is documented for JDK 24, while `-Xlog:aot` is documented for current JDKs; if another distribution uses different tags, check `java -Xlog:help` before building log parsers. Never assume **READY** implies the cache loaded.

## 10. Testing Cache Compatibility Before Benchmarking

### 10.1. Constraints Between Training and Production

Per the Java launcher specification, caches typically bind to:

- **Application:** consistent classpath/JAR/module path, module graph, bytecode, and resources.
- **JDK release and HotSpot build**: whenever JDK version/vendor/patch changes, **rebuild and retest the cache**, rather than forcing reuse.
- **OS and CPU architecture**: a Linux x64 cache is **not portable** to Windows x64, Linux ARM64, or another native image.
- **JVM options**: flags altering class linking, module graph, JVMTI class-file hooks, or instrumentation can prevent AOT class linking.
- **AOTClassLinking**: automatically enabled with `-XX:AOTMode` per docs, boosting optimization while tightening compatibility constraints; consult JEP 483 if runtimes use agents, `--patch-module`, or custom class loaders.

**Never judge cache compatibility by build date or filename `app.aot`.** Track metadata: JDK version, vendor, OS/arch, module/app digest, launcher options, image digest, and training scenario.

### 10.2. Safe Negative Tests

| Case | How to test | Expected result |
|---|---|---|
| **Missing cache** | Run `AOTMode=on` (JDK 24) or `required` (JDK 27) pointing to a missing file. | **Fail-fast** instead of generating bogus AOT benchmark numbers. |
| **Wrong image's cache** | Try `linked.aot` on the full JDK in fail-fast mode (staging only). | May be rejected; **even if accepted, never assume portability by design**. |
| **JDK 24 → 27 upgrade** | Take a JDK 24 cache onto JDK 27 and test fail-fast. | **Do not reuse**: rebuild cache. |
| **Changed module/JAR** | Edit app or module dependencies and test old cache. | Treat cache as stale; rebuild for the new artifact. |
| **Agent/JVMTI injection** | Attach production-style agents. | May be incompatible; handle per JEP 483 and record fallback/non-fallback. |
| **`auto` flag** | Supply an invalid cache with logging enabled. | App may still run **without app AOT**; detect via logs. |

**Do not label every AOT incompatibility a "HotSpot bug".** An AOT cache is a conditional optimization, not a promise that arbitrary VM options or module layouts remain compatible. Conversely, **never treat "`READY` printed" as proof the cache took effect**.

## 11. Running Repeated Startup Benchmarks: Measuring from Process Launch

For our lab app that **prints `READY` and exits**, we use **GNU `time`** to measure:

- `elapsed_s`: wall-clock time **from process start to process exit**, covering JVM/bootstrap, app execution, and process teardown.
- `user_s`, `sys_s`: user/system CPU time consumed, useful alongside host load and CPU quotas.
- `max_rss_kb`: peak resident set size reported by GNU `time` on **Linux**; not equal to `-Xmx` Java heap and not uniformly defined across OSes.
- `main_ms` printed by the app: **time inside `main`**, excluding JVM initialization; supplemental only.

**Never run `time java ...` on a long-lived server** and call it startup latency. For real services, measure **from launcher start until the health/readiness endpoint reports healthy**, combined with orchestrator logs/metrics. If the server never exits, `/usr/bin/time` measures process uptime, not readiness latency.

### 11.1. Single Sanity Run to Verify Tooling

```bash
# For Linux with GNU /usr/bin/time, run inside startup-lab.
/usr/bin/time -f 'elapsed_s=%e user_s=%U sys_s=%S rss_kb=%M' \
  "$JDK/bin/java" -XX:AOTMode=off \
  --module-path mlib -m lab.startup/lab.startup.Main

/usr/bin/time -f 'elapsed_s=%e user_s=%U sys_s=%S rss_kb=%M' \
  ./image-lab/bin/java -XX:AOTCache=build/linked.aot \
  -m lab.startup/lab.startup.Main
```

**Note:** On **macOS**, GNU `/usr/bin/time -f` syntax may be unavailable; Windows lacks this utility by default as well. Never directly compare peak RSS across Linux/macOS/Windows from tools with different definitions.

### 11.2. Interleaved Bash Runner for All Four Groups

The script below is a **sample runner the learner creates in the lab**, not a script already executed during authoring. File `run-benchmark.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Run from startup-lab on Linux with GNU time.
# Same JDK build, app JAR, OS/CPU for all 4 groups.
test -n "$JDK"
test -x "$JDK/bin/java"
test -x ./image-lab/bin/java
test -s build/full.aot
test -s build/linked.aot
test -x /usr/bin/time
mkdir -p results

for variant in F0 F1 L0 L1; do
  printf 'round,elapsed_s,user_s,sys_s,max_rss_kb\n' \
    > "results/$variant.csv"
done

expected_checksum=""

run_one() {
  local variant="$1"
  local round="$2"
  local cmd=()
  local output="results/$variant.stdout"
  local errors="results/$variant.stderr"

  case "$variant" in
    F0)
      cmd=("$JDK/bin/java" -XX:AOTMode=off
           --module-path mlib -m lab.startup/lab.startup.Main)
      ;;
    F1)
      cmd=("$JDK/bin/java" -XX:AOTCache=build/full.aot
           --module-path mlib -m lab.startup/lab.startup.Main)
      ;;
    L0)
      cmd=(./image-lab/bin/java -XX:AOTMode=off
           -m lab.startup/lab.startup.Main)
      ;;
    L1)
      cmd=(./image-lab/bin/java -XX:AOTCache=build/linked.aot
           -m lab.startup/lab.startup.Main)
      ;;
    *)
      printf 'Unknown variant: %s\n' "$variant" >&2
      return 1
      ;;
  esac

  # GNU time: append one row per measurement run.
  # Warmup rounds 1..5 are logged separately and EXCLUDED from main CSVs.
  local file="results/$variant.csv"
  if (( round <= 5 )); then
    file="results/warmups.csv"
  fi
  /usr/bin/time -a -o "$file" \
    -f "$round,%e,%U,%S,%M" \
    "${cmd[@]}" > "$output" 2> "$errors"

  local checksum
  checksum="$(sed -n \
    's/^READY checksum=\([[:xdigit:]]*\) main_ms=.*/\1/p' \
    "$output")"
  if [[ -z "$checksum" ]]; then
    echo "Missing READY: $variant round=$round" >&2
    return 1
  fi

  if [[ -z "$expected_checksum" ]]; then
    expected_checksum="$checksum"
  elif [[ "$checksum" != "$expected_checksum" ]]; then
    echo "CHECKSUM MISMATCH: $variant round=$round" >&2
    return 1
  fi
}

# 5 warmups + 30 samples per group. Alternate order to reduce thermal/OS cache bias.
for round in $(seq 1 35); do
  if (( round % 2 == 1 )); then
    variants=(F0 L0 F1 L1)
  else
    variants=(L1 F1 L0 F0)
  fi
  for variant in "${variants[@]}"; do
    run_one "$variant" "$round"
  done
done

printf 'OK checksum=%s\n' "$expected_checksum"
printf 'Results: results/F0.csv F1.csv L0.csv L1.csv\n'
```

Execute on your practice machine:

```bash
chmod +x run-benchmark.sh
./run-benchmark.sh
```

**How the script maintains data integrity:**

1. **Fails immediately** if caches or binaries are missing (prevents bogus empty-cache measurements).
2. Runs the **exact same program** across all four groups and compares checksums to reject mismatched runs.
3. **Alternates order** across F0/L0/F1/L1 to reduce time-drift bias. For stricter randomization, shuffle order using a recorded seed.
4. **Excludes warmup rounds** from primary results; to measure warm OS page cache, analyze stabilized rounds. **Never** confuse harness warmup runs with **AOT training** performed earlier.
5. Saves each variant's latest stdout/stderr for inspection while keeping CSVs purely numeric. With real workloads, ensure logs never contain secrets.
6. **Disables `-Xlog:aot`, JFR, and verbose class-loading during main benchmarks**: they add overhead. Run cache verification separately before or after measurement.

**Too-short measurement runs:** If the app boots very quickly, GNU `time`'s centisecond granularity becomes limiting. Consider nanosecond/monotonic external timers, more repetitions, and a service startup with realistic initialization work rather than drawing conclusions from a few milliseconds.

### 11.3. Do Not Pass Off Warm Page Cache as "Cold Startup"

After launching once, the OS may keep `java`, JARs, modules, and `.aot` files in the **page cache**. Therefore, the loop above reflects a **relatively warm filesystem cache**, typical of repeated process launches on long-lived hosts.

Measuring true cold startup requires a **separate protocol**: controlled VM/machine reboots or isolated cache states plus OS I/O metrics—never run root-level cache-drop commands on shared production hosts. **Never mix cold and warm samples**, and ensure every variant is measured under comparable cache state.

## 12. Reading CSVs, Computing p50/p95, and Analyzing Effects

Each file `results/F0.csv`, `F1.csv`, `L0.csv`, `L1.csv` has the format:

```csv
round,elapsed_s,user_s,sys_s,max_rss_kb
6,...
7,...
```

The `...` above is **illustrative notation**, **not a valid result file**. Use CSVs generated by running the real script; **never invent numbers** for production reports.

### 12.1. Computing Median and p95 from Sorted Elapsed Times

On Linux you can use `awk`/`sort` without Python:

```bash
tail -n +2 results/F0.csv |
  cut -d, -f2 | sort -n > results/F0.sorted

awk '
  { x[NR] = $1 }
  END {
    n = NR
    if (n == 0) exit 1
    if (n % 2 == 1) median = x[(n + 1) / 2]
    else median = (x[n / 2] + x[n / 2 + 1]) / 2
    p95index = int(0.95 * n)
    if (p95index < 0.95 * n) p95index++
    printf "n=%d median_s=%.5f p95_s=%.5f\n",
           n, median, x[p95index]
  }
' results/F0.sorted
```

Repeat for `F1`, `L0`, `L1`. With only **30 samples**, p95 is fairly noisy; **p99 is largely unreliable** without substantially larger sample counts. Report **n, median, p95, range/interquartile range, and host noise**, never announcing "X% faster" from one run.

### 12.2. Report Table to Populate with Real Measurements

| Group | N | Median elapsed (ms) | p95 elapsed (ms) | Peak RSS median (MiB) | CPU user+sys (ms) | Cache verification notes |
|---|---:|---:|---:|---:|---:|---|
| **F0 Full Off** | *fill* | *fill* | *fill* | *fill* | *fill* | AOT disabled |
| **F1 Full AOT** | *fill* | *fill* | *fill* | *fill* | *fill* | AOT load PASS |
| **L0 Linked Off** | *fill* | *fill* | *fill* | *fill* | *fill* | AOT disabled |
| **L1 Linked AOT** | *fill* | *fill* | *fill* | *fill* | *fill* | AOT load PASS |
| **F-default** | *fill* | *fill* | *fill* | *fill* | *fill* | Stock behavior |
| **L-default** | *fill* | *fill* | *fill* | *fill* | *fill* | Stock linked image |

**Units:** `elapsed_s × 1000` gives milliseconds; Linux `%M` reports **kilobytes** of peak RSS, so divide by `1024` for MiB assuming your OS tool uses identical units. `user_s + sys_s` is **CPU-seconds**, which can exceed or fall below elapsed time depending on parallelism. These are distinct metrics—never add CPU time to elapsed time and call it total latency.

### 12.3. Relative Effect Analysis

Let `T(F0)` denote the **median elapsed time** of group F0, and similarly for the other groups. Compute:

**AOT on full runtime:**

\[
\mathrm{Gain}_{AOT,full}
=\frac{T(F0)-T(F1)}{T(F0)}\times100\%.
\]

**`jlink` with AOT off:**

\[
\mathrm{Gain}_{jlink,off}
=\frac{T(F0)-T(L0)}{T(F0)}\times100\%.
\]

**AOT on linked runtime:**

\[
\mathrm{Gain}_{AOT,linked}
=\frac{T(L0)-T(L1)}{T(L0)}\times100\%.
\]

**Combined vs. full/off baseline:**

\[
\mathrm{Gain}_{combined}
=\frac{T(F0)-T(L1)}{T(F0)}\times100\%.
\]

If a result is negative, the new setup was **slower**—do not rewrite it as "0% gain." Effects are **not necessarily linearly additive**: the cache may eliminate work that a smaller image also reduces, or I/O cache footprints may shift.

**Do not forget the operational baseline:** compare **F-default/L-default** against **F1/L1** as well. Gains relative to `AOTMode=off` may look larger than gains over **stock default CDS**—and the latter is what informs production decisions.

## 13. From Startup Time to Production: Missing Metrics

For a microservice serving live traffic, measure across layers:

| Metric | Operational definition | Tooling |
|---|---|---|
| **Process launch → READY** | From spawning the JVM until the app can serve traffic; **not** just `main` entry. | Orchestrator events, health endpoints, high-resolution external probes. |
| **First useful response** | Time until the first business request returns a valid response. | HTTP client/probe and end-to-end traces. |
| **Warmup throughput** | QPS and p95/p99 right after READY vs. steady state. | Load generator/APM with fixed concurrency/traffic pattern. |
| **Peak RSS** | Resident memory of the JVM process, including heap, metaspace, native, and AOT mappings. | OS/cgroup metrics, GNU time, container monitoring. |
| **CPU-seconds to readiness** | Total CPU resources consumed to boot one new instance. | `perf`/OS metrics and process samples. |
| **GC metrics** | Pauses, allocation rate, footprint; keep collector/flags consistent. | `-Xlog:gc*`, JFR/GC analysis in separate runs. |
| **Artifact size** | Runtime image + app code/resources/native + app AOT cache. | `du`/OCI image layers under identical filesystem/content. |
| **Train/build cost** | CPU/RAM/disk time to build AOT caches and builds per day. | CI metrics, artifact sizes, and build logs. |

**JEP 515** in JDK 25 improves **method profile availability** for JIT warmup. A process that **exits immediately** may not reveal method profiling benefits; on real services, measure **load/throughput curves after READY**.

### 13.1. Example Time-to-Ready for an HTTP Service (Design Sketch, Not Immediate Commands)

```text
T0: orchestrator starts spawning the process
T1: JVM enters main()
T2: server binds port
T3: /readyz returns HTTP 200 after essential dependencies are ready
T4: first business request returns a valid response

Startup-to-ready = T3 - T0
Time-to-first-useful-response = T4 - T0
In-main initialization = elapsed time measured from T1 via app instrumentation
```

If an app returns `/readyz=200` as soon as the port binds while database migrations or cache warming are unfinished, `T3` does not reflect true readiness. READY must cover the minimum business and infrastructure preconditions the service promises.

## 14. Three Extensions for Sensitivity Analysis

### 14.1. Training Coverage: Minimal vs. Representative Workload

In our sample app, startup always runs XML/regex/SHA. In a real service, training only a `/health` request can miss large-payload serializers, lazy DI beans, TLS handshakes, SQL drivers, plugin loaders, locales/resources, or post-READY code paths.

Build **two AOT caches** from the exact same JVM/JAR:

- **T-small:** start, hit one health endpoint, shut down cleanly.
- **T-representative:** start, exercise a **broad mix** of APIs/jobs with normalized inputs and counts, shut down cleanly.

Then benchmark the **same** production workload against each cache. **Never compare two caches while changing JDK, data, OS, or flags**; keep those fixed. Recording more classes does **not automatically** mean faster startup: larger caches increase I/O, RSS, and build time.

### 14.2. GC Configuration on JDK 24/25 vs. 26+

On JDK 24/25, certain heap-object AOT optimizations **do not fully apply with ZGC** due to object layout constraints; [JEP 516](https://openjdk.org/jeps/516) in **JDK 26** makes AOT object caching work with **any GC, including ZGC**.

Proper experiment:

1. Compare cache-on vs. cache-off **on the same JDK 26/27** and **same GC**.
2. Test G1 separately and ZGC separately, each with its own matching cache and representative workload.
3. If comparing JDK 24 G1 against JDK 27 ZGC, label clearly that **multiple variables changed**, rather than attributing everything to JEP 516.
4. Never force `-XX:+UseZGC` onto every service just for AOT experiments; choose GC for latency/throughput/heap needs.

### 14.3. `jlink --generate-cds-archive` Is a Different Variable, Not App AOT

`jlink` documents the **`--generate-cds-archive`** plugin to generate a CDS archive if supported by the runtime image. You can add a **fifth variant**:

```bash
# Requires CDS support for the target image/JDK; build a SEPARATE image to compare.
"$JDK/bin/jlink" \
  --module-path "$JDK/jmods:mlib" \
  --add-modules lab.startup \
  --generate-cds-archive \
  --output image-cds
```

This image **is not equivalent** to an application AOT cache trained via `-XX:AOTMode=record`. It is a **new variable**: measure `image-cds` separately with cache off/default, never folding it into L0 of the original 2×2 matrix. Verify plugin availability via `jlink --list-plugins` and build logs; do not assume every vendor build produces a usable archive.

## 15. Windows/PowerShell Supplement and Equivalent Benchmark Definition

On **Windows**, module paths use **`;`** as the separator and binaries end in `.exe`. Using the **same source and design**, adjust JDK paths accordingly:

```powershell
# Run inside startup-lab, using JDK 25/27 Windows x64.
$jdk = "C:\jdk\jdk-27"

& "$jdk\bin\javac.exe" --release 24 --module-source-path src `
  -d mods -m lab.startup
& "$jdk\bin\jar.exe" --create --file mlib\lab.startup.jar `
  --main-class lab.startup.Main -C mods\lab.startup .

& "$jdk\bin\jlink.exe" `
  --module-path "$jdk\jmods;mlib" `
  --add-modules lab.startup `
  --launcher startup=lab.startup/lab.startup.Main `
  --output image-lab

& ".\image-lab\bin\java.exe" -m lab.startup/lab.startup.Main

# On JDK 25+, train/create cache in one launcher invocation:
& ".\image-lab\bin\java.exe" `
  -XX:AOTCacheOutput=build\linked.aot `
  -m lab.startup/lab.startup.Main

# Measure-Command measures total process time until lab app exit:
$elapsed = (Measure-Command {
  & ".\image-lab\bin\java.exe" `
    -XX:AOTCache=build\linked.aot `
    -m lab.startup/lab.startup.Main | Out-Null
}).TotalMilliseconds
"Elapsed process ms = $elapsed"
```

**Do not treat PowerShell's `Measure-Command` as a drop-in replacement for GNU `time`**: it measures total script-block wall time including PowerShell overhead and does not output peak RSS or user/sys CPU time. For cross-OS comparisons, use consistent harnesses and OS-native counters rather than mixing incompatible units on one chart.

**Important:** The PowerShell snippet uses **`AOTCacheOutput`, which requires JDK 25+**. To practice Java 24 specifically on Windows x64, use the three-phase `record/create/runtime` commands from Section 8 with Windows paths.

## 16. Security, Reproducibility, and AOT Artifact Lifecycle

Both AOT caches and custom runtimes are **governed release artifacts**, not temporary files to copy freely between hosts.

### 16.1. Minimum Metadata Set

```yaml
# EXAMPLE metadata in the learner's own release/build notes.
# Do not add this file to the lesson module repository.
experiment: startup-aot-jlink
application: lab.startup
jdk_version: "<exact version/build>"
jdk_vendor: "<vendor>"
os_arch: "<os / cpu / libc>"
jar_sha256: "<digest>"
linked_image_digest: "<artifact digest>"
gc: "<G1/ZGC + exact flags>"
app_launch: "<module/classpath flags>"
cache_full_sha256: "<digest of full.aot>"
cache_linked_sha256: "<digest of linked.aot>"
training_scenario: "<scenario version>"
measurement_n: 30
measurement_state: "warm-page-cache"
```

**Important:** Record the JDK version down to **feature/update/build**, not merely "Java 27"; patch updates can alter JVM/object layouts. Whenever the image, app dependencies, or options change, **rebuild and revalidate the cache**.

### 16.2. Never Use Real Production Secrets/Data Arbitrarily in Training

Training executes **real application initialization code**, may make requests, touch databases, read env/configs, and initialize objects considered for archiving. Never run training against production environments holding secrets/PII without a formal security review and safeguards. Ensure:

- **Synthetic or anonymized datasets**, never baking tokens/private keys into shared artifacts.
- Access controls on `.aot`/`.aotconfig` files, logs, and training workspaces.
- Side-effect isolation: never send real emails, mutate production DBs, or execute live transactions during training.
- Representative yet **safe and controlled** training workloads.
- Checksum/signature and provenance verification before deploying caches.

**Never assume a cache "only stores class names so it cannot leak internal data."** It can hold version-specific archived JDK/app artifacts; treat it as a sensitive build artifact rather than publishing it openly.

### 16.3. Cache Build Cost and Break-Even Point

Because AOT requires **training + assembly before deployment**, quantify the startup ROI:

\[
N_{\mathrm{break-even}} \approx
\frac{C_{\mathrm{training+assembly}}}
     {S_{\mathrm{startup\ saved\ per\ instance}}}.
\]

Here **C** and **S** must share units (such as CPU-seconds or dollar cost). If `S ≤ 0`, startup savings never break even. Also factor in storage/distribution costs, reproducibility, security governance, and fallback risks.

**For autoscaling/serverless**, time-to-READY and startup CPU-seconds can matter greatly. For processes running for months, saving a few milliseconds at boot may matter far less than artifact size, correctness, p99 latency, and build-pipeline simplicity.

## 17. Integrating the Experiment into CI/CD

### 17.1. Clear Responsibilities per Job

| CI job | Responsibility | PASS condition |
|---|---|---|
| **Build** | Compile `--release 24`, build modular JAR and checksum. | App runs; READY checksum matches. |
| **Link image** | Run `jlink` with the same JDK build, check modules/binaries. | `image/bin/java` runs; modules resolve. |
| **Train Full** | Build `full.aot` on Full JDK with representative workload. | Non-empty cache, zero errors, valid file permissions. |
| **Train Linked** | Build `linked.aot` on custom runtime. | Non-empty cache tied to exact runtime/image. |
| **Cache gate** | Run **fail-fast** with matching cache (JDK 24 `on`, JDK 27 `required`). | Cache accepted; if failed, never publish "AOT benchmark". |
| **Correctness** | Compare READY output and integration tests. | All variants exhibit identical business behavior. |
| **Benchmark** | 20–30+ interleaved runs recording OS/JDK/CPU metrics. | Full sample count, error-free, data preserved. |
| **Package** | Ship image/JAR/cache/metadata per architecture. | Checksum/signature valid, zero secrets leaked, supported platform. |
| **Canary** | Measure real readiness/throughput/RSS/p99 under live traffic. | No regressions beyond SLO thresholds. |

### 17.2. Should CI Enforce "AOT Must Be 30% Faster"?

**Do not enforce a rigid percentage threshold from microbenchmarks** without a multi-run baseline. Shared CI runners experience thermal throttling, clock scaling, I/O contention, and noisy neighbors; use dedicated benchmark runners.

1. **Compatibility gate** and **correctness gate** must PASS.
2. **Size budget** stays within product thresholds.
3. **Startup regression threshold** comes from the **statistical distribution** on a dedicated benchmark runner.
4. **Production canary** validates readiness, p95/p99, error rate, and RSS before enabling AOT broadly.
5. If `auto` silently falls back off app AOT, flag it as a telemetry/test failure on cache usage so **misleading performance numbers are never reported**.

### 17.3. Security Patching and Rollback

A JDK/base-image patch can invalidate existing caches. Pipelines should:

- Key caches by **JDK build + module graph + app/image digest**.
- Rebuild caches automatically in the release pipeline whenever JDK, source, dependencies, or OS/CPU change.
- Test alongside production agents/JVMTI options, JVM flags, and GC.
- When cache incompatibility surfaces after rollout, **roll back the complete release bundle** rather than copying an old cache onto a newer runtime.
- In production, prefer **`auto` + observability** when JVM options cannot be guaranteed 100%; reserve fail-fast `required` for CI unless crashing on cache mismatch is desired operationally.

## 18. Troubleshooting When Experiment Results Diverge

| Symptom | Likely cause | Fix |
|---|---|---|
| JDK 24 rejects `AOTCacheOutput` | JEP 514 starts in JDK 25. | Use JDK 24's `record → create` workflow. |
| JDK 24 rejects `AOTMode=required` | JDK 24 uses `on` for fail-fast. | `on` on JDK 24; `required` on JDK 27. |
| App prints READY yet cache was not loaded | `auto` fell back due to mismatch/path/JVM flags. | Test fail-fast and `-Xlog:cds` (JDK 24)/`-Xlog:aot` (JDK 27). |
| Cache file missing | Training exited uncleanly, assembly didn't finish, wrong path. | Check exit codes, logs, and paths; never benchmark empty files. |
| `AOTMode=create` prints little app output | Assembly does not execute business logic. | Expected; measure during actual runtime runs. |
| Full cache fails on linked runtime | JDK modules/paths/image differ from training. | Train/create separate cache using the image's JVM. |
| JDK 24 cache fails on JDK 27 | Caches bind to JDK release/implementation. | Rebuild cache on the target JDK/app. |
| `jlink` reports module not found | Wrong module descriptor, module path, or JMODs. | Check `jar --describe-module`, `jlink --module-path`, `--add-modules`. |
| App runs on Full JDK but fails in image | Missing provider/module/service/resource. | Use `jdeps`, `--bind-services`, `--suggest-providers`, integration tests. |
| Image larger than expected | Module graph or resources pulled extra modules. | Compare `--list-modules` and per-artifact footprint. |
| Cache inflates image size | Added `.aot` and heap-object artifacts. | Weigh disk/RSS/I/O vs. training coverage. |
| F1/L1 slower than F0/L0 | Cache load overhead, workload mismatch, I/O, or noise. | Verify cache hit, workload, warm/cold state, CPU/RSS. |
| AOT verify PASS yet attaching agent breaks it | JVMTI instrumentation/class-file hooks may be incompatible. | Test with production agents; consult JEP 483. |
| `-Xlog` skews benchmark timings | Logging adds I/O overhead. | Run diagnostics separately from timing runs. |
| Cache copied from x64 to ARM64 fails | AOT caches are not portable across OS/CPU. | Build per architecture/image digest. |
| GNU time `-f` fails on macOS | BSD `time` differs from GNU `time`. | Use OS-appropriate tools; never mix incompatible metrics. |
| `time` measures several minutes on a server | It times until process exit. | Measure external readiness probes/health latency. |
| First run very slow, later runs fast | OS page cache, CPU frequency, or thermal state changed. | Separate warm/cold, interleave runs, discard warmups. |
| Four groups produce different outputs | Inputs, data/providers, or artifacts differ. | Halt benchmarking, fix correctness, and re-measure. |

## 19. Misconceptions to Avoid

1. **"`jlink` is like GraalVM Native Image."** False: it produces a custom **JVM runtime**, not an ahead-of-time native executable.
2. **"`jlink` always speeds up startup."** False: its clearest win is module/footprint control; startup must be measured.
3. **"JDK 24 supports `AOTCacheOutput`."** False: JEP 514 starts in JDK 25.
4. **"A JDK 24 AOT cache works on JDK 27 on the same Linux x64 host."** False: rebuild for the target JDK, application, and environment.
5. **"READY means the cache was used."** False: `auto` mode can fall back silently.
6. **"Java 24 AOT cache compiles all bytecode to native machine code."** False: JEP 483 caches class loading/linking; JEP 515 adds method profiling in JDK 25.
7. **"One `time` run is enough."** False: noise, scheduling, and file cache cause variance.
8. **"`main_ms` measures JVM startup."** False: it starts only when `main` begins.
9. **"JDK 26 AOT with ZGC behaves just like JDK 24."** False: JEP 516 extends object caching to all GCs.
10. **"Build caches can be published openly."** False: enforce provenance, permissions, and training-data hygiene.
11. **"`jlink --generate-cds-archive` is application AOT training."** False: it is a CDS archive plugin and must be measured separately.
12. **"A `jlink` image is portable across OSes because Java is portable."** False: custom JVM runtimes and native binaries are OS/CPU-specific.

## 20. Integrated Exercises and Submission Requirements

### Exercise A — Proper Environment Setup

Build `lab.startup`, compile with `--release 24`, package the modular JAR, and link a runtime image from **the exact same JDK**. Submit `java --version`, `jlink --version`, `jar --describe-module`, `image-lab/bin/java --list-modules`, JAR checksum, and image size. **Pass:** identical READY checksum, no mixed toolchains.

### Exercise B — Version-Specific Caching

On JDK 24, use `record → create` to build **separate** Full and Linked caches; on JDK 27, use `AOTCacheOutput`. Submit actual commands, exit codes, file sizes, fail-fast PASS logs, and the missing-cache negative test. **Pass:** prove the JVM actually accepted the cache, not merely that a file exists.

### Exercise C — Controlled Benchmark

Run F0/F1/L0/L1 on the same JDK and CPU with **5 warmups + 30 samples**, interleaved order, recording median/p95 wall time, CPU, peak RSS, artifact size, plus both default groups. Submit CSVs and filesystem-cache state notes. **Pass:** consistent output checksums, training separated from measurement.

### Exercise D — Training Coverage and Warmup

Extend the app with two distinct initialization/feature paths, and generate **T-small** and **T-representative** caches on the same JVM/build. Compare startup p50/p95, cache size, and post-READY throughput. Explain why recording more classes does not automatically make startup faster.

### Exercise E — Security and Release Engineering

Draft release metadata: JDK vendor/build, OS/CPU, JAR checksum, image digest, module graph, and flags. When should caches be invalidated? How are training secrets kept out? When should CI use `required` while production uses `auto`? How do you roll back on a cache mismatch after a JDK/agent update?

### Exercise F — Deployment Decision

Assume a service scales 0→50 instances. Distinguish OCI image pull time, JVM startup, readiness, warmup throughput, RSS/CPU, and cache build/distribution cost. Make a go/no-go decision on AOT/`jlink` grounded in **SLO + ROI**, not novelty.

### 20.1. Grading Rubric

| Criterion | Weight | Pass standard |
|---|---:|---|
| **Versions & commands** | 20% | Accurate JDK 24/JDK 25+ usage; no mismatched release flags. |
| **Linked runtime** | 15% | Valid module graph/launcher, consistent output. |
| **AOT validity** | 20% | Separate caches, fail-fast and log proof. |
| **Fair measurement** | 20% | Four groups + defaults, sufficient samples, accurate metrics/units. |
| **Trade-offs** | 15% | Readiness, RSS, CPU, disk, and training overhead analyzed. |
| **Security/ops** | 10% | Provenance, secrets hygiene, CI gates, canary/rollback. |

**Total: 100%.** Never award points for "X% faster" claims lacking real measured data.

## 21. Experiment Completion Checklist

```text
[ ] Recorded JDK vendor/version/build, OS/CPU, and test host.
[ ] App module-info requires java.xml and java.logging matching source.
[ ] Same modular JAR used across full and linked variants.
[ ] jlink --module-path, --add-modules, --launcher built the image cleanly.
[ ] Full JVM and linked image print the exact same READY checksum.
[ ] F0/L0 use AOTMode=off; F-default/L-default pass no AOT flags.
[ ] JDK 24: separate record/create for full/linked; JDK 25+: AOTCacheOutput.
[ ] No JDK 25-only options applied to JDK 24.
[ ] Cache files are non-empty and compatible with their respective runtime.
[ ] CI fail-fast: JDK 24 on; JDK 27 required.
[ ] Logs confirm cache usage rather than merely READY output.
[ ] Main benchmark runs omit verbose JFR/Xlog overhead.
[ ] At least 5 warmups and 30 valid samples per variant.
[ ] Interleaved run order, checksum verification, training kept out of measurements.
[ ] Reported median/p95, CPU, RSS, and disk footprint.
[ ] Distinguished lab process exit from production service readiness.
[ ] Compared against default CDS/AOT behavior to avoid biased baselines.
[ ] No cache reuse across differing JDKs, images, OSes, or CPUs.
[ ] Did not confuse --generate-cds-archive with app-specific AOT training.
[ ] Caches, JARs, and linked images tracked with checksums, provenance, versioning.
[ ] Training kept free of secrets/PII and production side effects.
[ ] Defined invalidation, CI gates, canary checks, and rollback.
```

## 22. Conclusion

**JDK 24 / JEP 483** brings HotSpot AOT caching for ahead-of-time **class loading and linking** via **record → create → runtime**. **JDK 25 / JEP 514** streamlines CLI usage with `-XX:AOTCacheOutput` and **JEP 515** adds method profiling for warmup; **JDK 26 / JEP 516** extends object caching to every GC; **JDK 27** recommends fail-fast **`required`** over the `on` alias.

**`jlink`** builds modular, OS/CPU-specific runtimes to control artifact footprint; it is **not native-image compilation** and does not guarantee faster startup by itself. Credible experiments measure **full vs. linked; cache off vs. cache on**, build **separate caches** per runtime, and verify cache loading. Compare against **default JVM behavior**, repeat runs, and separate **process startup, READY, and warmup**.

Adopt AOT/`jlink` in production only when **measurements and operational needs** prove real value for autoscaling, startup CPU, image size, or SLOs. Version caches tightly with JDK build/app/image and rebuild on incompatible changes, never running uncontrolled training on sensitive data.

## 23. Official Sources and Further Reading

1. [OpenJDK — JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483) — introduction of AOT cache in JDK 24, training, compatibility, and class linking.
2. [Oracle JDK 24 — The java Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html) — `AOTMode=record/create/auto/on/off`, `AOTConfiguration`, `AOTCache`, and `-Xlog:cds`.
3. [Oracle JDK 24 — The jlink Command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jlink.html) — building linked runtime images from modules.
4. [OpenJDK — JEP 514: Ahead-of-Time Command-Line Ergonomics](https://openjdk.org/jeps/514) — JDK 25 `AOTCacheOutput`, single-command launcher for training/assembly.
5. [OpenJDK — JEP 515: Ahead-of-Time Method Profiling](https://openjdk.org/jeps/515) — JDK 25 warmup/JIT profiling improvements.
6. [OpenJDK — JEP 516: Ahead-of-Time Object Caching with Any GC](https://openjdk.org/jeps/516) — JDK 26 object caching across all GCs including ZGC.
7. [Oracle JDK 26 — Significant Changes](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-26-release.html) — JEP 516 in JDK 26.
8. [Oracle JDK 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `AOTCacheOutput`, `required`, `auto` fallback, and `-Xlog:aot`.
9. [Oracle JDK 27 — The jlink Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jlink.html) — `--module-path`, `--add-modules`, `--launcher`, and `--generate-cds-archive`.
10. [Oracle JDK 27 — The jar Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jar.html) — packaging modular JARs and main classes.
11. [Oracle JDK 27 — The javac Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — `--module-source-path` and `--release`.
12. [Oracle JDK 27 — The jdeps Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--print-module-deps` for real application images.
13. [Oracle JDK 27 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/27/jfapi/) — startup/JVM observability, captured in separate runs.
14. [Inside.java — Run into the New Year with Java's AOT Cache Optimizations](https://inside.java/2026/01/09/run-aot-cache/) — modern workflow and training/assembly costs.
15. [Oracle JDK 27 — The jpackage Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jpackage.html) — native installer packaging.
16. [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — choosing JDK 25 LTS / JDK 27 and vendor lifecycles.
17. [OpenJDK — Project Leyden](https://openjdk.org/projects/leyden/) — long-term direction for reducing startup, warmup, and footprint via AOT.

> **Scope note:** Code and scripts are practice materials for learners to execute in an isolated lab folder. **STEP 4** has not run live benchmarks; collect real metrics on your target JDK/CPU and never fabricate illustrative results as evidence. **STEP 6 technical QA** is a separate stage.
