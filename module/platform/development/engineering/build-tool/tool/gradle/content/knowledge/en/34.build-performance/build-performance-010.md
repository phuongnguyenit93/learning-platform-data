# Comparing Repeated Runs and Avoiding Correctness Trade-offs to Speed Up Gradle Builds

## 1. Faster Builds Only Have Value When Results Remain Correct

A Java team optimizing Gradle might look at numbers like:

```text
Before optimization: ./gradlew clean check → 28 seconds
After optimization:  ./gradlew assemble    → 12 seconds
```

You cannot claim the build got 57% faster, because **the two commands perform different work**. `check` runs verification tasks, whereas `assemble` focuses on producing artifacts. Dropping tests, disabling quality checks, or serving stale outputs makes time drop without delivering an equivalent optimization.

Even with the exact same command, two runs can differ due to daemon JVM warm-up, OS file caches, Gradle dependency cache, available CPU cores, server load, network latency, Gradle Build Cache, Configuration Cache, and task up-to-date states.

Accordingly, this lesson enforces **two mandatory conditions** on every optimization:

1. **Measurement fairness**: compare identical workloads and equivalent environments across enough iterations, distinguish warm/cold/incremental/no-op, and record all samples rather than cherry-picking the best run.
2. **Preserving correctness**: outputs, API/ABI, tests, runtime behavior, dependency graphs, security policies, task inputs/outputs, and release artifacts continue to satisfy their defined contracts.

**Success criterion:** accept an optimization only with **reproducible performance evidence** and **uncompromised quality gates**. All timings in this lesson's examples are **illustrative**, not real measurements from a reader's machine.

### 1.1. Proper before–after model

```text
          Define workload and correctness contract
                              |
                              v
                 Baseline A: multiple runs
                              |
                              v
                    One deliberate change
                              |
                              v
                 Candidate B: multiple runs
                              |
                              v
           Compare median / spread / p95 / noise
                              |
               +--------------+---------------+
               |                              |
               v                              v
        Correctness PASS               Correctness FAIL
         + real speedup                       |
               |                              v
               v                       REJECT / REVERT
       Conditionally accept
        + monitor CI regressions
```

Never run Candidate B once on a warm daemon and compare it against Baseline A fetching dependencies from the internet for the first time. That gap reflects **test conditions**, not build-logic changes.

## 2. Build Scenarios That Must Be Measured Separately

In Gradle, saying “build time” is too vague. Specify the exact operation a user is running.

| Scenario | Practical definition | Representative situation |
| --- | --- | --- |
| **Cold start / cold daemon** | Fresh Gradle daemon starting; in-process JIT and caches are cold | Fresh CI runner, first build after opening IDE |
| **Clean build** | Project outputs deleted via `clean`, then tasks execute | Build from a workspace without `build/` |
| **Warm build** | Gradle daemon and some caches are already warm | Developer running commands repeatedly |
| **No-op / up-to-date build** | No source/config changes; tasks skip if inputs/outputs unchanged | Developer hitting Run/Test again |
| **Incremental non-ABI change** | Implementation edited with public API unchanged | Editing a Java method body |
| **Incremental ABI change** | Signature or public API edited | Editing an interface or public method/field |
| **Cache-hit build** | Outputs absent from workspace yet retrievable from Build Cache | Another CI job reusing artifacts |
| **Configuration-cache reuse** | Task graph restored from Configuration Cache | Repeated build with unchanged configuration |
| **Test iteration** | Developer runs only relevant tests | `:app:test` instead of all modules |
| **Full verification** | Runs the entire defined quality gate | `clean check` or release pipeline |

These scenarios **cannot be swapped for one another to claim percentage speedups**.

### 2.1. `clean` does not mean “completely cold”

The command:

```bash
./gradlew clean build
```

deletes build outputs per the `clean` task, yet **does not necessarily** clear:

- Gradle User Home dependency caches.
- Local/remote Build Cache.
- Running Gradle Daemon and its JIT state.
- OS filesystem caches.
- Docker layer caches or external CI caches.
- Configuration Cache in `.gradle` if uninvalidated.

This is a “workspace clean build”, not necessarily a cold-daemon or cold-dependency build. Name the exact scenario in reports instead of using “cold” loosely.

### 2.2. `UP-TO-DATE`, `FROM-CACHE`, and `SUCCESS`

- `UP-TO-DATE`: Gradle verified task inputs/outputs require no re-execution.
- `FROM-CACHE`: task outputs restored from the Build Cache.
- `SUCCESS` / executed: task action actually ran and succeeded.
- `NO-SOURCE`: task had no input sources to process.
- `SKIPPED`: task skipped by task configuration or predicate.

If during a no-op benchmark a change turns `test` into `SKIPPED` instead of `UP-TO-DATE`, inspect **why it skipped**. It may indicate tests were disabled rather than better caching.

## 3. Form a Hypothesis Before Optimizing

A sound experiment starts with a **falsifiable hypothesis**.

Example:

> Moving a custom plugin's configuration-time file scan into a `Provider`/task execution will reduce the warm median of `help` and `:app:test` while leaving task counts, test coverage, generated files, and runtime output unchanged.

A hypothesis should state:

1. **Bottleneck**: configuration, dependency resolution, compilation, tests, I/O, GC, or network.
2. **Single change**: Gradle/plugin upgrade, enabling cache, fixing task inputs, tuning parallelism, etc.
3. **Specific workload**: `help`, `:app:test`, `check`, incremental edit, clean build.
4. **Primary metric**: median elapsed time or p95 (as needed).
5. **Guardrails**: tests, lint, artifact consistency, cache correctness, security.
6. **Pass criterion**: e.g., at least 10% median reduction with acceptable variance on the same host class.
7. **Scope limits**: tested JDK/Gradle versions and platforms.

Never start by “enabling all optimization flags at once to see if it gets faster”, because when timings shift you cannot tell which flag caused the effect.

## 4. Controlled A/B Procedure

### 4.1. Lock Baseline A and Candidate B

- **A**: a commit or tag representing current build logic.
- **B**: a commit containing only the optimization under evaluation, or a well-defined change set.
- Both must execute the **exact same task targets**, test suites, and input data.
- Hold Gradle Wrapper version, JDK, OS, CPU profile, worker count, memory settings, and network policy identical **except for the variable intentionally under test**.
- Prevent Candidate B from resolving different dependency versions via dynamic notations like `1.+` or `latest.release`.
- Record `git rev-parse HEAD`, `./gradlew --version`, toolchain, and CI environment.
- Do not run heavy competing workloads concurrently on the same CPU/disk.

If B itself **is** a Gradle or JDK upgrade, explicitly mark the version as the independent variable rather than pretending the environment didn't change.

### 4.2. Run multiple iterations instead of a single shot

A reasonable starting protocol:

1. Run **3–6 warm-up iterations** (excluded from measurements) for warm-daemon scenarios.
2. Collect **10–20 measured runs** per scenario/variant, or more if variance is high.
3. Alternate A/B in blocks (`A→B→B→A`) or balanced order to curb time-dependent drift.
4. Store **every raw sample**, exit code, task status, and cache hit/miss.
5. Compute median, spread (IQR or deviation), and p95 when sample count warrants.
6. If the delta sits inside noise, do not claim an improvement.
7. Replicate on a second host/runner or different time window for major decisions.

3–6 warm-ups and 10–20 samples are **starting guidelines, not magic statistical cutoffs**. Trial length depends on your goal, noise floor, and expected effect size.

### 4.3. Why execution order causes bias

If you run 10 iterations of A followed by 10 iterations of B:

- B may benefit from a warmer OS file cache.
- JIT may have warmed up further during A.
- A remote cache server may have been populated by A.
- CPU may thermal-throttle in later runs.
- Shared CI runners may experience shifting background load/network traffic between blocks.

Alternating A/B blocks on equivalent environments, or using Gradle Profiler with managed scenarios/mutators, mitigates order bias. **Never run A and B simultaneously on the same host**, as they will contend for shared resources.

### 4.4. Keep a measurement log

A results table should capture:

| Field | Illustrative example |
| --- | --- |
| Baseline commit | `A_SHA` (actual commit hash) |
| Candidate commit | `B_SHA` |
| Gradle | Version from Wrapper |
| Gradle daemon JVM | Vendor/version from `--version` |
| Toolchain | Java 17 |
| OS/runner | Linux CI, 4 vCPU |
| Command/scenario | `check`, no-op or clean |
| Build Cache | On/Off, local/remote |
| Configuration Cache | On/Off, reuse/miss |
| Parallel workers | `--max-workers=4` |
| Warm-ups/iterations | 5/15 |
| Wall-clock samples | CSV metrics from profiler |
| Correctness | JUnit PASS, artifacts verified |
| Anomalies | Dependency downloads, noisy runner |
| Decision | Accept, reject, or repeat |

**Never copy illustrative values into a real report.** Fill in actual data from the exact machine/pipeline tested.

## 5. Gradle Tools for Observability

### 5.1. `--profile`: local HTML report

```bash
./gradlew check --profile --console=plain
```

Gradle generates an HTML profile report typically in:

```text
build/reports/profile/
```

The report provides a high-level timing breakdown of initialization, configuration, and task execution. It is a **single-run profile**, not a multi-iteration statistical benchmark tool. When diagnosing slowness, it is a convenient starting point.

### 5.2. Build Scan: timeline and build cache insights

```bash
./gradlew check --scan --console=plain
```

In environments supporting Build Scan/Develocity and authorized to publish data, a scan reveals:

- Timeline and critical path.
- Which tasks executed, skipped, were `UP-TO-DATE`, or restored `FROM-CACHE`.
- Configuration and dependency resolution durations.
- Test execution times.
- Cache hit/miss status and non-cacheability reasons.
- Worker parallelism, CPU/memory/GC, and network downloads.

**Security warning:** Build Scan can send build metadata, source paths, task names, dependencies, and environment details to a scan service. Use it only when authorized by policy, after reviewing terms/redaction and access controls; never upload scans from sensitive projects blindly.

### 5.3. `--info`, `--debug`, and `--dry-run`

```bash
./gradlew check --info --console=plain
./gradlew check --dry-run --console=plain
```

`--info` helps diagnose why tasks ran or missed caches. `--dry-run` prints only the task plan—**it does not measure execution time or verify tests pass**.

`--debug` emits huge logs that can expose configuration details or sensitive data. Never enable debug by default during benchmarks; massive log I/O also **skews timing measurements**.

### 5.4. Gradle Profiler: multi-iteration benchmarking

[Gradle Profiler](https://github.com/gradle/gradle-profiler) is a standalone tool for running scenarios repeatedly, collecting samples, and outputting CSV/HTML/JSON. Useful flags:

| Flag | Function |
| --- | --- |
| `--benchmark` | Multi-iteration benchmarking mode |
| `--project-dir` | Root build directory |
| `--scenario-file` | HOCON file describing workloads |
| `--warmups` | Number of warm-up runs |
| `--iterations` | Number of measured runs |
| `--output-dir` | Directory for generated reports |
| `--csv-format long` | Long CSV format (one sample per row) |
| `--cold-daemon` | Starts a fresh Gradle daemon per iteration |
| `--no-daemon` | Disables regular daemon reuse |
| `--gradle-version` | Compares specific Gradle versions |
| `--measure-config-time` | Captures finer configuration timing detail |
| `--profile jfr` | Captures Java Flight Recorder profiles where compatible |

With current CLI versions, Gradle Profiler defaults to using the project's **Wrapper** Gradle version. Never mistake the runtime of the `gradle-profiler` wrapper process for the Java application you are building.

**Do not confuse `gradle-profiler --benchmark` with `./gradlew --profile`.** One orchestrates repeated runs and sampling; the other writes a profile report for a single Gradle invocation.

## 6. Java 17 Practice Lab: Keeping Output and Tests as Correctness Standards

We create a small Gradle Java application with deterministic behavior. The goal is not proving a tiny project needs optimization, but providing a **runnable fixture** for practicing profiling and correctness gates.

### 6.1. Directory layout

```text
gradle-benchmark-lab/
├── settings.gradle.kts
├── build.gradle.kts
├── gradle.properties        (optional, no secrets)
├── performance.scenarios    (Gradle Profiler)
├── src/main/java/demo/
│   ├── Calculator.java
│   └── Main.java
├── src/test/java/demo/
│   └── CalculatorTest.java
└── tools/
    └── BenchmarkStats.java
```

Requirements: a Gradle Wrapper compatible with Java 17, JDK 17/toolchain discoverable by Gradle, and Maven Central or dependency cache for JUnit 5. If the project lacks a Wrapper yet, use an installed compatible Gradle once to run `gradle wrapper`.

### 6.2. `settings.gradle.kts`

```kotlin
rootProject.name = "gradle-benchmark-lab"
```

Multi-project complexity is unnecessary to explain measurement discipline. When moving to a real codebase, use its actual root settings, dependency graph, and CI task graph; never extrapolate monorepo speedups from a single-project toy.

### 6.3. `build.gradle.kts`

```kotlin
plugins {
    application
}

group = "dev.learning"
version = "1.0.0"

java {
    toolchain.languageVersion.set(JavaLanguageVersion.of(17))
}

repositories {
    mavenCentral()
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.10.2")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher:1.10.2")
}

application {
    mainClass.set("demo.Main")
}

tasks.test {
    useJUnitPlatform()
}
```

Do not add `-x test` or `test { enabled = false }`. The build script keeps `test` as a real quality gate. `application` provides `run`, while Java tasks provide `classes`, `jar`, `test`, and `check`.

### 6.4. `Calculator.java`

**File `src/main/java/demo/Calculator.java`:**

```java
package demo;

public final class Calculator {
    private Calculator() {
    }

    public static long sumOfSquares(int n) {
        if (n < 0) {
            throw new IllegalArgumentException("n must be non-negative");
        }

        long result = 0L;
        for (long i = 1; i <= n; i++) {
            result += i * i;
        }
        return result;
    }
}
```

Computes the sum of squares from 1 to `n`. For `n=1000`, the result is `333833500`. Calculation is completely deterministic across test inputs, independent of network, clock, locale, or RNGs.

**Limit note:** `long` can overflow for huge `n`; the demo API tests only `0..1000`. Production libraries must document input bounds or use wider numeric types if required.

### 6.5. `Main.java`

**File `src/main/java/demo/Main.java`:**

```java
package demo;

public final class Main {
    private Main() {
    }

    public static void main(String[] args) {
        System.out.println(
                "checksum=" + Calculator.sumOfSquares(1000)
        );
    }
}
```

Produces a concrete result verifiable before and after optimization.

### 6.6. JUnit 5 covering multiple inputs

**File `src/test/java/demo/CalculatorTest.java`:**

```java
package demo;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

final class CalculatorTest {
    @Test
    void matchesClosedFormulaForSmallNonNegativeInputs() {
        for (int n = 0; n <= 1000; n++) {
            long expected = (long) n * (n + 1) * (2L * n + 1) / 6L;
            assertEquals(expected, Calculator.sumOfSquares(n), "n=" + n);
        }
    }

    @Test
    void rejectsNegativeInput() {
        assertThrows(
                IllegalArgumentException.class,
                () -> Calculator.sumOfSquares(-1)
        );
    }
}
```

Correctness is not just a single stdout sample. The test checks a range of inputs plus the negative-input contract. If a candidate swaps in a faster algorithm (e.g., closed-form formula), **both tests must still pass**, and overflow behavior on large inputs must also match contract.

### 6.7. Running verification and checking stdout

From `gradle-benchmark-lab` root, Linux/macOS:

```bash
./gradlew clean check --no-build-cache --no-configuration-cache --console=plain
./gradlew run --quiet
```

Windows PowerShell:

```powershell
.\gradlew.bat clean check --no-build-cache --no-configuration-cache --console=plain
.\gradlew.bat run --quiet
```

**Exact stdout printed by `demo.Main`:**

```text
checksum=333833500
```

`clean check` must actually execute the tests in the fixture. If `test` reports `NO-SOURCE`, your source layout or test discovery is broken and cannot count as a correctness PASS.

### 6.8. Direct check with `javac`/`java`

Although Gradle manages the app, the main Java code uses no external libraries and can compile standalone:

Linux/macOS:

```bash
mkdir -p build/manual-classes
javac -d build/manual-classes src/main/java/demo/Calculator.java src/main/java/demo/Main.java
java -cp build/manual-classes demo.Main
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force build\manual-classes | Out-Null
javac -d build\manual-classes src\main\java\demo\Calculator.java src\main\java\demo\Main.java
java -cp build\manual-classes demo.Main
```

Output remains `checksum=333833500`. This verifies the main Java code independently; it **does not replace** `:test`, as JUnit and the Gradle pipeline verify additional contracts.

## 7. Practicing Scenarios Before Optimizing

### 7.1. Scenario A — clean workspace build

```bash
./gradlew clean check --no-build-cache --no-configuration-cache --console=plain
```

Both Build Cache and Configuration Cache are intentionally disabled to measure full task execution from clean outputs **without disabling tests**. Remember this is still not a cold-dependency or cold-daemon build.

Do not run once and record that single figure. Use Gradle Profiler in section 8 to repeat the exact workload.

### 7.2. Scenario B — no-op build

```bash
./gradlew check --no-build-cache --no-configuration-cache --console=plain
./gradlew check --no-build-cache --no-configuration-cache --console=plain
```

With no edits, Gradle reports `UP-TO-DATE` for compilation/tests, leaving only initialization and configuration. No-op builds answer: “how long must a developer wait when re-running the same command after changing nothing?”.

**Never measure no-op after disabling `test`** and present it as a testing optimization. Inspect task outcomes.

### 7.3. Scenario C — implementation change preserving ABI

In `Calculator.sumOfSquares`, suppose you swap the loop for another implementation **keeping the exact public signature**. That is a non-ABI change. In a multi-project build, Gradle can skip recompiling downstream modules when the ABI stays unchanged.

Not every non-ABI change preserves behavior. Tests across `0..1000` act as the guardrail; if a candidate returns wrong answers, reject it regardless of compile speed.

### 7.4. Scenario D — API change

Renaming `sumOfSquares` to `sumSquares` or altering visibility changes the contract. The build tool must detect and recompile affected consumers. If an optimization mistakenly skips recompiling them, that is a **correctness regression**, not a compile-avoidance win.

Measure non-ABI and ABI workloads separately because they require different amounts of work.

### 7.5. Scenario E — Build Cache on/off

```bash
./gradlew clean check --no-build-cache --console=plain
./gradlew clean check --build-cache --console=plain
```

These two commands **are not a clean A/B comparison** if warm-up, cache population, and configuration states differ; they serve to demonstrate the flags. For a proper comparison, define cold vs. hit cache states per scenario, separate cache population from measured runs, and control the environment.

With `--build-cache`, eligible tasks can report `FROM-CACHE`. Still, a cache hit alone does not guarantee speed: downloading and unpacking outputs over a slow network can cost more than executing a cheap task locally.

### 7.6. Scenario F — Configuration Cache on/off

```bash
./gradlew help --configuration-cache --console=plain
./gradlew help --configuration-cache --console=plain
./gradlew help --no-configuration-cache --console=plain
```

The first two invocations demonstrate storing and reusing the configuration cache when inputs match and build logic is compatible. The third is a non-cached control. `help` isolates configuration overhead cleanly, though it cannot represent full `check`.

If the first run reports configuration-cache incompatibilities, fix the build logic or plugin. **Never rely on `--configuration-cache-problems=warn` as a permanent quality gate**, because warning mode masks violations and risks wrong results when the cache is reused.

## 8. Running Multi-Iteration Measurements with Gradle Profiler

Gradle Profiler is a standalone tool. Install or build it from the [official repository](https://github.com/gradle/gradle-profiler) per compatible release documentation, ensuring `gradle-profiler` is on PATH. It is **not** a built-in Gradle task and does not appear merely because a project applies the Java plugin.

### 8.1. File `performance.scenarios`

In the `gradle-benchmark-lab` root, create:

```hocon
default-scenarios = ["clean_check", "no_op_check", "incremental_non_abi"]

clean_check {
    title = "Clean check"
    tasks = ["check"]
    cleanup-tasks = ["clean"]
}

no_op_check {
    title = "No-op check"
    tasks = ["check"]
}

incremental_non_abi {
    title = "Incremental non-ABI change"
    tasks = ["check"]
    apply-non-abi-change-to = "src/main/java/demo/Calculator.java"
}
```

This uses **Gradle Profiler's HOCON syntax**, not a Gradle Kotlin or Groovy build script.

- `clean_check` runs `clean` as cleanup before each `check` workload.
- `no_op_check` runs `check` repeatedly after warm-up; with stable inputs/outputs, tasks remain up-to-date.
- `incremental_non_abi` uses a Gradle Profiler mutator to modify a Java method body between iterations. Because it mutates source files, run it in a **disposable checkout/worktree**, never a working copy with uncommitted edits.

When using mutators, inspect the diff and test results; mutators simulate structural change types **and do not replace verifying application behavior**.

### 8.2. Running the benchmark

From the project root with Gradle Profiler CLI installed:

```bash
gradle-profiler --benchmark \
  --project-dir . \
  --scenario-file performance.scenarios \
  --warmups 5 \
  --iterations 15 \
  --csv-format long \
  --output-dir benchmark-results
```

PowerShell (single line to avoid line-continuation differences):

```powershell
gradle-profiler --benchmark --project-dir . --scenario-file performance.scenarios --warmups 5 --iterations 15 --csv-format long --output-dir benchmark-results
```

Notes:

- 5 warm-ups and 15 measured iterations are an **example configuration**, not a universal statistical guarantee for every project.
- Gradle Profiler outputs CSV/JSON/HTML into `--output-dir`, preserving all raw samples.
- Scenarios using mutators edit source files during runs, so inspect your worktree afterward.
- Never run another heavy benchmark concurrently on the same host.
- Gradle Profiler often uses a dedicated Gradle User Home inside the project during tests; document exact cache paths and modes so you do not compare mismatched setups.
- First runs may need network access to fetch Gradle distributions and dependencies; exclude setup time from measured samples.
- A HOCON file and CLI command do not prove QA passes on their own. Quality gates must still execute and have their outputs verified.

### 8.3. Warm-daemon vs. cold-daemon benchmarks

To measure daemon startup cost, Gradle Profiler provides:

```bash
gradle-profiler --benchmark --project-dir . --cold-daemon --warmups 2 --iterations 10 check
```

This is a separate scenario from the warm-daemon default. Name it explicitly in reports and never pool cold-daemon and warm-daemon samples into one median.

To inspect a **first-ever startup**, Profiler also supports `--single-shot`. A single sample helps inspect the startup path, yet **cannot** establish statistically meaningful performance regressions.

### 8.4. Comparing Gradle versions

If your hypothesis is that upgrading Gradle improves speed, Profiler can test multiple versions via `--gradle-version` or per-scenario version settings, keeping JDK/OS/inputs constant.

Do not compare Version A on Java 17 against Version B on Java 21 if your goal is isolating the Gradle version effect. When compatibility forces a concurrent JDK bump, label it a **combined migration** instead of attributing the entire speedup to Gradle.

### 8.5. Reading Profiler outputs

Gradle Profiler outputs can include:

```text
benchmark-results/
├── benchmark.html
├── benchmark.csv
└── benchmark.json
```

When reporting, keep:

- All samples, not only the fastest run.
- Median/mean and variation for each scenario.
- Warm-up and iteration counts.
- Build exit statuses and correctness verification.
- Toolchain and baseline/candidate identifiers.
- Notes on cache state, dependency downloads, and CI noise.

**Do not assume output filenames stay identical across all versions/configs**; inspect the actual output directory. CSV layout may be `wide` or `long` depending on flags.

## 9. Choose Appropriate Statistics Instead of Chasing the Minimum

### 9.1. Median

The **median** is the middle value of sorted samples. It is far less sensitive than the mean to occasional outliers. Because build durations often experience GC, host-load, or network spikes, median makes a strong primary metric.

**Synthetic learning dataset**, in milliseconds:

```text
Baseline A:
1200, 1300, 1250, 1400, 1350, 1230, 1280, 1310, 1260, 1290

Candidate B:
900, 950, 920, 990, 960, 910, 930, 940, 970, 980
```

Once sorted, baseline median = **1285 ms**, candidate median = **945 ms**. Relative reduction in median:

```text
(1285 - 945) / 1285 × 100% ≈ 26.46%
```

This is an **illustrative improvement**, not a real Gradle measurement.

### 9.2. P95 and tail latency

**P95** (95th percentile) is the threshold at or below which 95% of samples fall. It matters when teams want to shrink the worst-case slow builds hurting developer flow.

Using the **nearest-rank method** with 10 samples per group, P95 lies at rank `ceil(0.95 × 10) = 10` in the sorted list:

- Baseline P95 = **1400 ms**.
- Candidate P95 = **990 ms**.

**Caution:** With only 10 samples, P95 equals the sample maximum, making it noisy. Serious tail-latency evaluation requires larger sample counts and stating your percentile method explicitly. A 10-run P95 is not a reliable estimate of long-run 95th-percentile behavior.

### 9.3. Mean, standard deviation, and outliers

- **Mean** gives the arithmetic average, easily pulled upward by a few GC or network spikes.
- **Standard deviation** summarizes dispersion under a standard formula; useful, yet not a substitute for inspecting the distribution.
- **IQR** (P75 − P25) resists outliers well.
- **P95** highlights the slow tail.
- **Min** usually shows only the luckiest run, not typical experience.
- **Max** helps spot extreme outliers, though it is highly sensitive to noise.

Never delete slow samples simply because they make Candidate B look worse. When an outlier has a documented external cause (CI host restart, dependency server 503), record the exclusion reason and re-run both groups under a consistent policy.

### 9.4. Speedup ratio vs. percentage reduction

If A median = 20 s and B median = 15 s:

- **Time reduction** = (20 − 15)/20 = **25%**.
- **Speedup factor** = 20/15 = **1.33×**.

Never write “33% faster” when citing a “25% time reduction” without clarifying the math. For team reports, state **time reduction (%)** alongside exact seconds.

## 10. Java 17 Program Computing Median and P95 from Illustrative Samples

To avoid arithmetic mistakes while practicing, write a standalone Java helper. It computes basic statistics over **two fixed illustrative arrays**, without invoking Gradle Profiler itself.

**File `tools/BenchmarkStats.java`:**

```java
import java.util.Arrays;
import java.util.Locale;

public final class BenchmarkStats {
    private BenchmarkStats() {
    }

    private static double median(long[] input) {
        long[] sorted = input.clone();
        Arrays.sort(sorted);

        int middle = sorted.length / 2;
        if (sorted.length % 2 == 1) {
            return sorted[middle];
        }
        return ((double) sorted[middle - 1] + sorted[middle]) / 2.0;
    }

    private static long percentile95(long[] input) {
        long[] sorted = input.clone();
        Arrays.sort(sorted);

        int rank = (int) Math.ceil(0.95 * sorted.length);
        return sorted[Math.max(0, rank - 1)];
    }

    public static void main(String[] args) {
        long[] baseline = {
                1200, 1300, 1250, 1400, 1350,
                1230, 1280, 1310, 1260, 1290
        };
        long[] candidate = {
                900, 950, 920, 990, 960,
                910, 930, 940, 970, 980
        };

        double a = median(baseline);
        double b = median(candidate);
        double reduction = 100.0 * (a - b) / a;

        System.out.printf(
                Locale.ROOT,
                "baseline median=%.1f ms, p95=%d ms%n",
                a, percentile95(baseline)
        );
        System.out.printf(
                Locale.ROOT,
                "candidate median=%.1f ms, p95=%d ms%n",
                b, percentile95(candidate)
        );
        System.out.printf(
                Locale.ROOT,
                "median time reduction=%.2f%%%n",
                reduction
        );
    }
}
```

Run from project root with Java 17:

Linux/macOS:

```bash
mkdir -p tools/out
javac -d tools/out tools/BenchmarkStats.java
java -cp tools/out BenchmarkStats
```

Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force tools\out | Out-Null
javac -d tools\out tools\BenchmarkStats.java
java -cp tools\out BenchmarkStats
```

**Exact stdout:**

```text
baseline median=1285.0 ms, p95=1400 ms
candidate median=945.0 ms, p95=990 ms
median time reduction=26.46%
```

This code is standalone and independent of the Gradle runtime. For real data, parse the CSV generated by Profiler using the same statistical definitions, keeping raw samples and recording metadata alongside.

### 10.1. Do not use this program as automated statistical proof

The Java helper runs no benchmarks, executes no hypothesis tests, and removes no confounders. It demonstrates calculations over supplied samples. Production decisions require **empirical data**, sufficient sample sizes, A/B controls, and correctness gates.

## 11. Metrics Must Be Paired with Quality Guardrails

Every optimization report should present **two side-by-side tables**.

### 11.1. Performance metrics

| Metric | What to record |
| --- | --- |
| Total wall-clock time | Median, p95, `n` samples |
| Configuration time | With/without Configuration Cache reuse |
| Task execution time | Executed tasks and critical path |
| Compile time | Java/Kotlin compile tasks per scenario |
| Test time | Executed test count and test duration |
| Cache hit rate | Local/remote, `FROM-CACHE` |
| Skipped/up-to-date | Counts and reasons |
| Remote cache cost | GET/PUT latency, transfer bytes |
| CPU/memory/GC | Resource pressure and potential regressions |
| Developer workflow | No-op / incremental / test-only |
| CI workflow | Clean/check/release on comparable runners |

### 11.2. Correctness metrics

| Guardrail | Must not regress |
| --- | --- |
| Unit tests | Same tests, assertions, and outcomes |
| Integration tests | Same environment and coverage |
| Static analysis | Checkstyle/PMD/SpotBugs/lint not dropped |
| Source compilation | No modules or source sets omitted |
| Public API/ABI | No unintended contract breakage |
| Runtime behavior | Output, exit codes, and side effects accurate |
| JAR/distribution contents | Same required files, no dropped resources |
| Dependency graph | No silent changes to versions or scopes |
| Security | No cached secrets or open cache write access |
| Reproducibility | Clean checkout still builds valid artifacts |
| Build cache correctness | Cache hits yield exact outputs for inputs |
| Configuration cache correctness | No long-term suppressed violations |
| Test reports | Test XML/reports required by CI remain intact |

If any guardrail FAILS, **REJECT** or fix the change, no matter how strongly the median improved.

## 12. Flawed “Speedups” That Trade Away Correctness

### 12.1. Skipping tests with `-x test`

```bash
./gradlew build -x test
```

This runs faster than `./gradlew build` because it skips `test`. It is a **different workload**, never valid as proof of optimizing the full build. It may fit a local step with separate test runs, while release gates must still execute required tests.

### 12.2. Disabling the test task

```kotlin
tasks.test {
    enabled = false
}
```

The task reports `SKIPPED` without testing anything. To cut test execution time, optimize test splitting, fixtures, forks, or I/O **while keeping all valid tests running**—never disable them.

### 12.3. Hiding test failures

```kotlin
tasks.test {
    ignoreFailures = true
}
```

This lets the build continue even when tests fail. Useful only in specialized report-gathering workflows, **never as a mandatory quality gate**. Never declare a job green if test failures are suppressed.

### 12.4. Forcing `UP-TO-DATE` with fake conditions

Anti-pattern:

```kotlin
tasks.named("compileJava") {
    outputs.upToDateWhen { true }
}
```

This does not mean Gradle verified compiler outputs are valid. Forcing Gradle to treat tasks as up-to-date without real input/output tracking causes stale artifacts. Never use it as a performance hack.

### 12.5. Custom tasks omitting declared inputs

Dangerous example: a task reads `config/templates/schema.json` yet declares only `source.java` as input. When the schema changes, Gradle may skip the task or restore stale cached outputs.

The proper approach is declaring **every input that genuinely affects outputs**:

```kotlin
tasks.register("generateSchemaReport") {
    val schema = layout.projectDirectory.file("config/templates/schema.json")
    inputs.file(schema)
        .withPathSensitivity(PathSensitivity.RELATIVE)

    val report = layout.buildDirectory.file("reports/schema.txt")
    outputs.file(report)

    doLast {
        val text = schema.asFile.readText(Charsets.UTF_8)
        val out = report.get().asFile
        out.parentFile.mkdirs()
        out.writeText(text, Charsets.UTF_8)
    }
}
```

This is an **illustrative task snippet** requiring `config/templates/schema.json` to exist. It is not a production-grade cacheable task type and should not be used to claim Configuration Cache compatibility. For complex tasks, prefer typed task classes and `Property`/`RegularFileProperty` over accessing project models at execution time.

Takeaway: for accurate incremental/cached builds, Gradle must know **everything that actually changes outputs**.

### 12.6. Gaming benchmarks by changing targets

```text
A: ./gradlew clean check
B: ./gradlew :app:compileJava
```

The two commands serve different goals. Compare A and B on **the exact same task set**, or label them as distinct developer workflows. Never collapse them into one “build time” figure.

### 12.7. Turning off lint/static analysis

Dropping `spotbugsMain` or `checkstyleMain` from the CI graph saves time at the expense of quality coverage. Instead, pursue incremental analysis, tighter scoping, proper caching, parallel checks, or tiered workflows **where release gates still run everything**.

### 12.8. Claiming `--offline` as a universal optimization

```bash
./gradlew check --offline
```

Offline mode avoids network traffic when all dependencies are already cached. On a clean CI checkout lacking caches, it fails. Never present it as a universal speedup across environments. Test online clean states when evaluating release reproducibility.

## 13. Valid Optimizations: Targeting the Real Cause of Slowness

### 13.1. Gradle/JDK/plugin updates

Upgrading Gradle/JDK/plugin versions can deliver performance gains, bug fixes, and caching improvements, yet can also alter behavior or compatibility. Keep baseline/candidate clearly separated and run tests, dependency verification, build-logic/plugin compatibility checks, and published artifact smoke tests.

**Never auto-enable experimental features in production** simply because a microbenchmark looked fast; check support matrices and regression risks.

### 13.2. Configuration Cache

`--configuration-cache` trims configuration overhead on repeated builds, provided build logic is compatible; when problems occur, Gradle fails by default (and docs advise against abusing `problems=warn`).

Correctness gate:

1. Run with no cached entry to populate state.
2. Run again and confirm `Configuration cache entry reused`.
3. Modify a relevant configuration input.
4. Verify the cache invalidates and the task graph reflects the change.
5. Read the problems report and fix code instead of suppressing warnings indefinitely.

### 13.3. Build Cache

`--build-cache` reuses outputs when inputs and task implementations match. Correctness requires deterministic tasks, complete input/output declarations, never caching secret-derived outputs, and securing remote cache trust.

Raising cache-hit rates by omitting an important input declaration is **wrong**. It yields fast builds built on stale artifacts.

### 13.4. Parallel execution

`--parallel` runs eligible work concurrently. It can shrink the critical path while raising CPU/memory/disk contention and exposing race conditions in tasks sharing mutable state.

Measure multiple configurations, such as:

```bash
./gradlew check --parallel --max-workers=4
./gradlew check --no-parallel --max-workers=4
```

Hold quality gates and environments constant; separate cold/no-op/incremental scenarios. If outputs become flaky or tests fail intermittently, fix synchronization and task dependencies rather than celebrating a single fast run.

### 13.5. Heap/GC tuning

Raising `org.gradle.jvmargs` reduces GC pauses in memory-bound builds, yet sizing it too high triggers OS swapping, bloats footprint, or starves parallel CI jobs. Measure heap/GC with profiles/JFR instead of slapping `-Xmx8g` on every runner.

### 13.6. Dependency resolution optimization

Trimming redundant repositories, avoiding configuration-phase dependency resolution, pinning versions, using version catalogs/constraints wisely, and removing network calls from plugin `apply` reduce latency. Never drop dependency verification, remove mandatory repositories, or pin wrong versions just to resolve faster.

### 13.7. Optimizing test execution properly

- Split test tasks into unit/integration suites with clear rules.
- Tune `maxParallelForks` to match CPU and memory.
- Trim excessive console log I/O while preserving required reports.
- Fix flaky tests and unnecessary sleep/waits.
- Use stable Test Fixtures and temporary directories.
- Consider test distribution or impacted-test selection in developer loops, keeping **full coverage on release gates**.

A CI pipeline that runs faster by permanently dropping 30% of integration tests is not an equivalent optimization.

## 14. A Cache Hit Does Not Prove Correctness

### 14.1. Build Cache

`FROM-CACHE` means Gradle restored an output matching the cache key it computed. If a custom task **omits declared inputs** or a remote cache suffers poisoning, the restored result can be wrong.

Required policies:

- Complete declared inputs/outputs.
- Deterministic task actions.
- Normalized source paths where applicable.
- Never cache secret outputs.
- Controlled read/write access on remote cache servers.
- Ability for CI to run `--no-build-cache --rerun-tasks` to cross-check results when needed.
- If cache corruption is suspected, rebuild from a clean trusted checkout and verify correctness before re-enabling shared caching.

### 14.2. Configuration Cache

Configuration Cache skips configuration, yet plugins retaining static state or accessing models in the wrong phase can produce errors or wrong behavior. Never leave `--configuration-cache-problems=warn` on to keep CI green; fix build logic and test invalidation when inputs change.

### 14.3. Up-to-date checks

Up-to-date checking is not “arbitrarily skipping work”. It relies on the inputs, outputs, and implementation Gradle tracks. A task reading the system clock or an undeclared external service can skip incorrectly.

If inputs cannot be modeled completely (e.g., probing a live external service), disable caching/up-to-date checks for that task. Correctness outweighs a bogus cache hit.

## 15. Inspect Output Artifacts, Not Just Exit Codes

A `BUILD SUCCESSFUL` build can still emit the wrong artifact after configuration changes. Correctness contracts must define true invariants.

### 15.1. API/ABI and behavior

- Unit tests covering business logic and edge cases.
- Integration/contract tests across public APIs.
- Compiler warnings and static analysis preserved.
- Classloading and runtime classpath verified.
- Bytecode target/version verified after compiler/toolchain changes.
- Fixtures and reproducibility checked when outputs depend on external data.

### 15.2. JAR/distribution contents

After running:

```bash
./gradlew clean build --no-build-cache --no-configuration-cache
jar tf build/libs/gradle-benchmark-lab-1.0.0.jar
```

In the lab, look for at least:

```text
demo/Calculator.class
demo/Main.class
```

If a build-logic change drops `Main.class` or required resources from the JAR, faster build times mean nothing. In real releases, pair checksums, API compatibility checks, integration tests, and artifact verification.

**Byte-for-byte equality** helps when two builds differ only by a purely internal optimization; still, toolchain metadata or timestamps can change hashes while behavior stays identical. Define upfront which level of “same output” applies: byte-identical, ABI-identical, behavior-equivalent, or distribution-equivalent. Never rely solely on checksum equality in place of tests.

### 15.3. Inspecting test reports

Gradle's Java `Test` task writes JUnit XML under `build/test-results/test` and HTML reports under `build/reports/tests/test`. An optimized pipeline must not accidentally delete or omit reports CI expects to parse.

If `:test` reports `NO-SOURCE` or runs 0 tests in a project that contains tests, the quality gate must flag it as an error to investigate.

## 16. Comparing Timings Across CI and Developer Machines

### 16.1. Developer workloads

Developers care most about:

- Repeated no-op commands.
- Compiling a module after a non-ABI edit.
- IDE import/sync.
- Running a single test class or module.
- Warm Gradle Daemon.
- Local Build Cache hits.

If an optimization speeds up clean CI builds while making local no-op builds slower, document that trade-off clearly. Never let a single metric speak for all personas.

### 16.2. CI workloads

CI cares most about:

- Building from fresh checkouts.
- Dependency downloads and cache availability.
- Full tests and verification.
- Artifact publishing/signing.
- Remote Build Cache GET/PUT overhead.
- Parallel runners and CI queue wait time.
- Network and cold container startup.

Total “pipeline latency” includes queue wait, runner provisioning, container image pulls, and artifact uploads. **That is not purely Gradle execution time.** When optimizing Gradle, separate Gradle timings from CI platform overhead.

### 16.3. Hosted runners have high variance

Hosted CI runs on varied hardware with noisy neighbors and fluctuating storage/network performance. For small deltas, a single CI run proves nothing. For important benchmarks, use fixed-size/dedicated hosts or larger sample counts, record hardware identifiers, and compare distributions rather than single pipeline totals.

### 16.4. Cost of the remote Build Cache

A remote cache can cut compile times while costing:

- GET/PUT network latency.
- Packing/unpacking archives.
- CPU hashing inputs.
- Network bandwidth.
- Storage and retention.
- Server operations/security.

Hence the right metric is not “high cache hit %”, but **net wall-clock time saved** alongside correctness. For tiny tasks, cache lookup can cost more than running the task locally.

## 17. Sample Optimization Report Template for PRs

### 17.1. Illustrative table (not real measured data)

| Scenario | Baseline median | Candidate median | Time reduction | Correctness |
| --- | ---: | ---: | ---: | --- |
| Clean check | 54 s | 48 s | 11.1% | PASS |
| No-op check | 7.0 s | 4.5 s | 35.7% | PASS |
| Incremental non-ABI | 19 s | 17 s | 10.5% | PASS |
| Integration tests | 34 s | 34 s | 0.0% | PASS |

These are **hypothetical numbers purely illustrating report formatting**. Real reports must attach raw sample CSVs, `n`, warm-ups, p95/spread, and machine metadata, and mark `PASS` only with verified evidence.

### 17.2. Standard conclusion template

```text
Hypothesis:
  Reduce configuration overhead without changing verification scope.

Baseline / candidate:
  A commit: [commit hash obtained from actual repository]
  B commit: [commit hash obtained from actual repository]

Workload:
  :app:check (warm daemon, no-op)
  :app:check (incremental non-ABI change)
  clean check (workspace clean)

Environment:
  Gradle Wrapper version, Gradle JVM, JDK toolchain,
  OS/CPU/RAM, workers, cache settings, dependency state

Sampling:
  warm-ups: [real count]
  measured iterations: [real count]
  samples: [actual CSV/JSON report path]

Results:
  median, p95, IQR for A and B
  relative time reduction
  uncertainty / notable outliers

Correctness:
  tests actually executed and passed
  artifact/output behavior checked
  lint/static analysis not bypassed
  no cache/configuration issues
  CI release gate passed

Decision:
  Accept / Reject / Repeat, with rationale
```

Bracketed fields in the template must be **populated with real data**, never placeholder runtime outputs or unverified claims.

### 17.3. Thresholds: avoid decisions based on a single number

A team might require, for example:

- Candidate cuts median by at least 10%.
- P95 does not regress beyond an agreed tolerance.
- Zero new flaky tests introduced.
- Release artifact contract unchanged.
- Zero Config Cache, security scan, or dependency verification failures.
- Gains reproducible on standard CI runners.

Base thresholds on baseline variance, code complexity, and maintenance cost. Never accept an optimization that complicates debugging and maintenance for a 1% gain buried inside measurement noise.

## 18. Diagnosing Why Measurements Are Unstable

| Symptom | Common cause | Where to investigate |
| --- | --- | --- |
| First run slow, subsequent runs fast | Daemon/JIT/dependency downloads | Separate warm-ups from measured iterations |
| No-op suspiciously fast | Tasks `UP-TO-DATE` or `SKIPPED` | Inspect task outcomes and quality scope |
| No-op still compiles/tests | Changing inputs or unstable outputs | `--info`, inspect task input tracking |
| Candidate fast when run right after A | Warm OS cache / warmed daemon | Balance A/B order |
| Candidate slow on CI yet fast locally | Different runner, JVM, network, or cache policy | Compare environments, Build Scan |
| `FROM-CACHE` when compile was expected | Key collision/missing input, or valid cache hit? | Inspect task inputs and verify outputs |
| Cache hit % rises yet total time rises | Lookup/upload overhead or trivial task | Measure transfer/packing latency |
| `--parallel` cuts time yet tests flake | Race / shared state | Fix task dependencies; do not claim win |
| Configuration Cache reuse unstable | Dynamic versions / environment inputs | Config Cache report and Providers |
| Candidate `check` runs fewer tasks than A | Verification dropped or module excluded | Compare task graphs and coverage |
| Test failures hidden | `ignoreFailures=true` or pipeline swallows exit code | Restore failing gate |
| Unexpected `NO-SOURCE` | Wrong source path or tests undiscovered | Check test reports and source sets |
| Benchmark p95 swings wildly | Too few samples / noise | Increase iterations; inspect distribution |
| Identical Gradle flags yet timings diverge | Different JDK/Gradle plugin versions | Pin toolchain and Wrapper |
| Sudden spike in benchmark run | CI noisy neighbor, GC, disk pressure | Record CPU/RAM/GC; rerun |
| Warm measurement downloads dependencies | Cache isolation/TTL/network | Log dependency resolution |
| Profiling slows build down | Instrumentation overhead | Separate profile runs from benchmark runs |
| Gradle Profiler edits source files | Active mutator | Use disposable worktree; inspect diff |
| Optimization drops classes from JAR | Broken task graph/packaging | Compare artifact contents and tests |
| Dependency version changed | Dynamic constraints/repositories | Lock/pin versions and inspect graph |
| `--configuration-cache-problems=warn` turns green | Problems downgraded to warnings | Run in fail mode; fix incompatibilities |
| Optimized `help`, build still slow | Bottleneck is not configuration | Measure the real target workload |

### 18.1. Step-by-step debugging workflow

1. Confirm **identical commands/task targets** for A and B.
2. Confirm both maintain the **same correctness gates** and tests actually ran.
3. Verify environment, Gradle Wrapper/JVM, plugins, and dependency versions.
4. Classify clean / no-op / incremental / cache-hit clearly.
5. Inspect bottlenecks with `--profile` or Build Scan.
6. Run multi-iteration Gradle Profiler benchmarks with consistent warm-ups.
7. Gather samples and compute median/p95/variance.
8. Inspect `UP-TO-DATE`, `FROM-CACHE`, and `SKIPPED` outcomes.
9. When suspecting stale outputs, run a correctness check with `--no-build-cache --rerun-tasks` on a trusted checkout.
10. If correctness fails, roll back; if results are inconclusive, gather better evidence and repeat.

## 19. Essential Gradle Commands to Know

| Command | Purpose |
| --- | --- |
| `./gradlew --version` | Pin Gradle and Gradle JVM |
| `./gradlew clean check` | Verification from a clean workspace for current build |
| `./gradlew check --profile` | Local HTML profile |
| `./gradlew check --info` | Diagnose task execution/up-to-date/caching |
| `./gradlew check --scan` | Build Scan when policy permits |
| `./gradlew check --build-cache` | Enable Build Cache |
| `./gradlew check --no-build-cache` | Disable Build Cache |
| `./gradlew help --configuration-cache` | Test Configuration Cache |
| `./gradlew help --no-configuration-cache` | Non-cached configuration control |
| `./gradlew check --parallel` | Test task parallelism |
| `./gradlew check --max-workers=4` | Fix worker count |
| `./gradlew check --dry-run` | Inspect task graph without running tests |
| `./gradlew check --no-build-cache --rerun-tasks` | Force re-execution to verify outputs |
| `./gradlew tasks --all` | Verify target and verification tasks exist |
| `gradle-profiler --benchmark ...` | Multi-iteration benchmarking with Profiler |
| `gradle-profiler --profile jfr ...` | CPU/GC profiling via JFR (where supported) |

Use the exact command fitting your project. In multi-project builds, weigh `:app:check`, `:library:check`, or root `check` per policy; commands with differing task scopes cannot be compared directly.

## 20. Pre-Merge Decision Checklist

1. Are the bottleneck and hypothesis clearly stated?
2. Are baseline and candidate commits isolated?
3. Do both share the exact same task graph and verification scope?
4. Are Gradle Wrapper and plugin versions pinned?
5. Are the Java toolchain and Gradle daemon JVM recorded?
6. Are cache flags and cache states equivalent on both sides?
7. Are clean, no-op, and incremental scenarios measured separately?
8. Are warm-ups and enough measured iterations included?
9. Are raw CSV/JSON/redacted logs archived?
10. Are median and spread reported instead of just the fastest run?
11. Is the P95 calculation method defined and backed by enough samples?
12. Are noise/outliers handled under transparent rules?
13. Is there evidence that tests actually ran and passed?
14. Have unexpected `NO-SOURCE` or `SKIPPED` outcomes been ruled out?
15. Are static analysis, security, and dependency checks intact?
16. Are public API, runtime behavior, and artifact contents verified?
17. Do custom tasks declare all inputs and outputs?
18. Do cache hits restore accurate outputs?
19. Are there zero ignored Configuration Cache violations/warnings?
20. Are Remote Build Cache write permissions and provenance protected?
21. Does the candidate introduce zero flakiness or races under parallel execution?
22. Do developer workflows improve, or at least suffer no severe regression?
23. Are CI gains reproducible on standard runners?
24. Do maintenance and configuration costs justify the gain?
25. Is there a rollback and regression-monitoring plan for production?

**Decision rule:** Accept an optimization only when all critical correctness gates PASS and the measured performance gain clearly exceeds noise for the target goal.

## 21. Practice Exercises

**Exercise A — spotting an invalid comparison.** An engineer compares `clean check` against `assemble` and reports a 40% speedup. Identify the workload mismatches and redesign the experiment.

**Exercise B — building the lab.** Create the complete `gradle-benchmark-lab` from section 6, run `clean check` and `run`, and verify stdout `checksum=333833500`.

**Exercise C — testing correctness.** Alter one operation in `Calculator.sumOfSquares` so it returns a wrong answer for `n=2`. Run `test` and explain why the optimization must be rejected even if runtime drops.

**Exercise D — profiling.** Run `./gradlew check --profile` and locate the HTML report. Which parts belong to configuration, and which to task execution?

**Exercise E — no-op.** Run `check` twice consecutively with identical inputs, explain `UP-TO-DATE`, and explain why the second run does not re-verify all test executions from scratch.

**Exercise F — Build Cache.** Enable `--build-cache` and distinguish `FROM-CACHE` from `UP-TO-DATE`. Why do their performance profiles differ?

**Exercise G — Config Cache.** Run `help --configuration-cache` twice. If a plugin reports a problem, why shouldn't `problems=warn` stay enabled permanently?

**Exercise H — Profiler.** Create `performance.scenarios` and run `gradle-profiler --benchmark` with warm-ups/iterations. Save the CSV and explain each scenario's purpose.

**Exercise I — non-ABI vs. ABI.** Edit a method body vs. a public signature on separate branches. Why does recompilation scope differ?

**Exercise J — statistics.** Run `tools/BenchmarkStats.java` and verify medians 1285 and 945. Compute the 26.46% time reduction and explain why P95 from 10 samples is weak.

**Exercise K — order reversal.** Suppose B always runs after A on the same runner. Design an `A→B→B→A` schedule to mitigate order bias, and list residual noise sources.

**Exercise L — task graph gaming.** A candidate drops `test` from `check`. Why can't its median be compared to baseline?

**Exercise M — missing declared input.** A custom generator reads a JSON schema while declaring only Java sources as input. Predict what happens when the schema changes, and fix the task model.

**Exercise N — parallel flakiness.** Enabling `--parallel` lowers median time yet integration tests occasionally fail. Should you merge? Describe how to fix the race and re-verify.

**Exercise O — remote cache.** `FROM-CACHE` rate is high, yet builds slow down due to network overhead. List the metrics to inspect and how to run a proper comparison.

**Exercise P — artifact equivalence.** Compare manifest, JAR entries, API, behavior, and checksums between baseline and candidate; identify which criteria are strictly mandatory.

**Exercise Q — CI dashboard.** Design median and p95 charts for clean/no-op/incremental runs tracking Gradle/JDK/commit/caches to catch regressions with guardrails.

**Exercise R — release gate.** An optimization causes test failures to be ignored so the pipeline stays green. Fix the configuration and explain why failure signals must be preserved.

### Self-Check Questions

1. Why is a single fast run insufficient to prove a build was optimized?
2. Does `clean` delete Daemon or OS caches?
3. How does a cold daemon differ from a clean workspace?
4. How does a no-op build differ from an incremental change?
5. Which mechanism lets a non-ABI change skip downstream recompilation?
6. Why keep task targets identical when comparing A and B?
7. What kinds of noise do warm-ups mitigate?
8. Why can running all A iterations before all B iterations introduce bias?
9. What advantage does median have when outliers occur?
10. What does P95 measure, and why are 10 samples usually insufficient?
11. How does time reduction (%) differ from speedup factor?
12. How does Gradle's `--profile` differ from Gradle Profiler?
13. What critical-path insights can Build Scan reveal?
14. Why is approval required before uploading Build Scans of sensitive projects?
15. What does Gradle Profiler define in `performance.scenarios`?
16. Why doesn't `cleanup-tasks` in a scenario clear the dependency cache?
17. What does `--cold-daemon` measure compared to the default warm daemon?
18. How do `--build-cache` and `--configuration-cache` optimize different phases?
19. Does `FROM-CACHE` guarantee a task output is valid if declared inputs are incomplete?
20. Why isn't `-x test` a valid optimization for full verification?
21. What risk does `ignoreFailures=true` pose to a release quality gate?
22. Why cannot `--dry-run` verify correctness?
23. Why must an unexpected `NO-SOURCE` on a test task be investigated?
24. Why is a faster build whose JAR omits classes a regression?
25. What does `--rerun-tasks --no-build-cache` help verify?
26. What race conditions can parallel execution expose?
27. Why shouldn't Configuration Cache warning mode be a permanent policy?
28. Why might a high cache hit rate fail to improve elapsed time?
29. Is CI queue wait part of Gradle execution time?
30. When a delta sits within measurement noise, what is the right decision?

## 22. Official Documentation

- [Gradle — Improve the Performance of Gradle Builds](https://docs.gradle.org/current/userguide/performance.html)
- [Gradle — Best Practices for Performance](https://docs.gradle.org/current/userguide/best_practices_performance.html)
- [Gradle — Build Cache Performance](https://docs.gradle.org/current/userguide/build_cache_performance.html)
- [Gradle — Inspect Builds: Build Scan, Profile Report](https://docs.gradle.org/current/userguide/inspect.html)
- [Gradle — Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache.html)
- [Gradle — Enabling Configuration Cache](https://docs.gradle.org/current/userguide/configuration_cache_enabling.html)
- [Gradle — Command-Line Interface](https://docs.gradle.org/current/userguide/command_line_interface.html)
- [Gradle Profiler — GitHub](https://github.com/gradle/gradle-profiler)

**Key takeaway:** Evaluating Gradle optimizations demands **identical workloads + repeated measurements + clear statistics + unchanged correctness gates**. Separate clean, no-op, incremental, cold, and cache-hit scenarios; use `--profile` for diagnosis and Gradle Profiler for sampling; report median, tail latency, and variance instead of picking the fastest run. Never “speed up” builds by dropping tests, hiding failures, omitting declared inputs, or serving stale cache outputs. A build is genuinely better only when it is **reproducibly faster while still producing the exact right artifacts**.
