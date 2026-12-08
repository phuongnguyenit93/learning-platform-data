# Evaluating Optimizations by Execution Time and Output Correctness in Apache Ant

## 1. Goal: Faster Builds Without Compromising Output Correctness

In an **Apache Ant** project, performance optimization typically targets reducing the time spent compiling, testing, copying resources, packaging, generating documentation, or deploying. However, a change that makes the `ant` command finish sooner **is not enough** to conclude the build was successfully optimized.

For example, before optimization:

```text
ant clean verify
BUILD SUCCESSFUL
Total time: 2 minutes 15 seconds
```

After optimization:

```text
ant clean verify
BUILD SUCCESSFUL
Total time: 50 seconds
```

The second outcome looks better, yet critical questions remain: were all Java classes compiled? Did the test suite actually run? Does the generated JAR have the expected contents and entry point? Were new or modified files included in the artifact? Was a task skipped solely because an `uptodate` condition or timestamp check was misconfigured?

Proper optimization evaluation always relies on **two parallel criteria**:

1. **Performance:** for the same workload, the build consumes less time or fewer resources with reproducible improvement.
2. **Output correctness:** produced artifacts and application behavior continue to meet all specified requirements, including clean builds, incremental builds, and target runtime environments.

An optimization is acceptable only when it meets the performance goal **and** preserves correctness. Correctness must be verified with concrete checks rather than relying on `BUILD SUCCESSFUL` alone.

## 2. Distinguishing What to Measure from What to Prove

### 2.1. Performance Metrics

| Metric | Question to answer | How to measure in practice |
|---|---|---|
| **Wall-clock time** | How long does Ant take from start to finish? | External process timing: `time`, `Measure-Command`, `time.perf_counter()` |
| Per-task/target duration | How much time do `javac`, `junit`, `copy`, or `jar` take? | Task/target logs, Ant profiler, or custom timing tools |
| CPU time | How much CPU does the build use, and is it waiting on I/O or network? | `/usr/bin/time`, process monitors, profilers |
| Peak memory | Does the change cause heap exhaustion or spike peak RSS? | OS process monitors, profilers, CI telemetry |
| I/O and caching | Does the build read/write excessive data or re-download dependencies? | Task logs, processed file counts, disk/network monitors |
| Stability | Is the speedup consistent or only a one-off fast run? | Multiple iterations, median, and spread |

**Wall-clock time** is usually the first metric to track because it reflects how long developers or CI actually wait. Still, a single total number does not reveal where to optimize. If `<javac>` accounts for 80% of runtime, optimizing a `<zip>` step that takes 3% yields minimal overall gain.

### 2.2. Levels of Correctness Verification

| Verification level | Example in an Ant project | Defects it can catch |
|---|---|---|
| Task completion | Ant exits 0; no compile or packaging errors | Errors explicitly raised by tasks |
| Automated testing | Unit tests, integration tests, API contract checks | Logic bugs, broken interactions across modules |
| Artifact structure inspection | Inspecting JAR/WAR/ZIP entries, manifests, configs, dependencies | Missing classes, missing resources, wrong paths |
| Artifact execution check | `java -jar`, smoke tests, booting app in a test environment | Non-executable artifacts despite successful compilation |
| Freshness check | Modify a source file and build without `clean`; verify class/artifact updates | Stale caches, missed dependencies, outdated artifacts |
| Byte/checksum comparison | Comparing SHA-256 when contracts require reproducible artifacts | Unwanted byte drift, non-deterministic metadata |
| Deployment check | Running on target JDK/OS/container | Environment, path, or permission mismatches |

Not every project requires byte-identical artifacts before and after optimization. If an optimization intentionally shrinks a JAR by dropping redundant files, the checksum will naturally change. In that case, verify **contents and behavior against specifications**. Conversely, if reproducible builds are required, checksum differences on identical inputs must be explained even if the application still runs properly.

## 3. Defining Measurement Scenarios Before Modifying `build.xml`

Ant orchestrates **targets** and `depends` relationships. Optimizing a target can affect different build workflows differently, so measure the exact workload you intend to improve.

| Scenario | Illustrative command | Purpose |
|---|---|---|
| **Clean build** | `ant clean verify` | Compiles, tests, and packages from scratch; typical of CI or release builds |
| **No-change build** | Second run of `ant dist` | Measures overhead and ability to skip unnecessary work |
| **Incremental build** | Edit one file, then run `ant verify` | Measures update speed and catches missed dependencies |
| **Cross-module change** | Edit a shared API, then run `ant verify` | Checks dependency propagation and required recompilation |
| **Test build** | `ant test` or `ant verify` | Evaluates feedback loop duration for catching regressions |
| **Packaging-only build** | `ant dist` | Evaluates packaging and resource handling |

Target names like `clean`, `test`, `dist`, and `verify` are **common conventions**, not built-in targets present in every `build.xml`. Use your project's real targets and keep the exact same workload when comparing.

Never compare `ant clean verify` before optimization against `ant dist` afterward: the two commands execute different workloads. Likewise, post-optimization timings are only comparable if the same tests execute, unless the stated scope explicitly isolates the packaging stage.

### 3.1. Distinguishing Clean vs. Incremental Correctness

Optimizing incremental builds delivers large gains during development, yet easily introduces **stale-artifact** bugs:

- Editing `App.java` without `App.class` being recompiled.
- Editing a config file while `<copy>` fails to place the updated file into staging.
- Editing an API in module A while dependent module B is not recompiled.
- Changing compiler options while the target is still considered "up to date" because only file timestamps are compared.
- Deleting a source file while its old `.class` file lingers in the output directory and enters the JAR.

Therefore, any incremental speedup must be tested across **added files, modified files, deleted files, and dependency changes** whenever those occur in real workflows. A passing clean build never proves incremental builds are correct.

## 4. Establishing a Reliable Baseline

A **baseline** captures timings and outputs from the unoptimized build as a reference point. Record the baseline before editing configurations; otherwise, it becomes difficult to prove which change produced which time savings.

### 4.1. Holding Experimental Conditions Constant

Record at least:

- Source revision (commit), input datasets, and dependency versions.
- Ant version (`ant -version`), JDK/JVM (`java -version`), OS, and CPU architecture.
- Relevant environment/config settings such as `JAVA_HOME`, `ANT_OPTS`, `JAVA_TOOL_OPTIONS`, and build arguments.
- CPU core count, container CPU/memory limits, and concurrent load on the machine.
- Disk type, cache state, network access, and Maven/Ivy repository or local dependency directories.
- Exact target invocation, e.g., `clean verify`, and whether inputs are reset before each run.

Measure on a machine with minimal background interference. On shared CI runners, timings vary due to queues, host contention, network traffic, and neighbor jobs; take multiple runs and report variance.

### 4.2. Separating Warm-Up Runs from Measured Runs

JVM startup, OS caches, and disk buffers can make the first run behave differently from subsequent ones. You can run one or two **warm-up** runs followed by five to ten measured runs. Every clean-build run must genuinely delete the target output directories; every incremental run must start from the same artifact state and apply an identical change.

Warm-ups are not universally mandatory, but baseline and candidate variants must follow identical procedures. If an experiment specifically targets **cold-build** performance after a fresh checkout or inside a brand-new container, never substitute warm-cache results and claim cold-build gains.

### 4.3. Avoiding Sequential Comparison Bias

Running all baseline iterations in the morning and all optimized iterations later when the machine is idle can distort conclusions. When feasible, maintain two clean checkouts of the same revision and alternate measurements using an **A–B–B–A** or interleaved A/B pattern. Never let both builds share the same `build/` directory or outputs where one run's state alters the next run's work.

In practice, stable environmental parameters and inputs matter even more than run ordering. Document any potential variance caused by environment fluctuations.

## 5. Measuring Total Runtime and Locating Bottlenecks

### 5.1. Operating System Timing

**Linux/macOS — shell built-in `time`:**

```bash
time ant -noinput clean verify
```

Output typically includes `real` (wall-clock), `user`, and `sys`, though formatting varies by shell. Use `real` to compare user-facing wait time. Always verify Ant's exit code, since a build failing early can appear artificially "fast."

**Windows PowerShell:**

```powershell
$elapsed = Measure-Command {
    & ant -noinput clean verify
    if ($LASTEXITCODE -ne 0) {
        throw "Ant failed with exit code $LASTEXITCODE"
    }
}
Write-Host ("Wall-clock: {0:N2} s" -f $elapsed.TotalSeconds)
```

`Measure-Command` captures wall-clock elapsed time for the entire block. To preserve logs, redirect Ant output to a file outside directories wiped by `clean`, while still checking the exit code.

### 5.2. Using Ant Profilers/Loggers to Pinpoint Bottlenecks

Ant supports profiling loggers to inspect task execution times:

```bash
ant -noinput -logger org.apache.tools.ant.listener.ProfileLogger clean verify
```

In Ant builds that include `ProfileLogger`, logs help highlight which tasks consume the most time—such as `javac`, `junit`, `copy`, `jar`, or `exec`. Check your Ant version and available loggers if the class cannot be found. Use profiler figures to **identify suspects**, while keeping before/after comparisons grounded in consistent external wall-clock measurements.

A useful sanity check: if `<javac>` takes 90 seconds out of 120 seconds total, shaving time off a 4-second `<zip>` will have little impact. Build a timing breakdown of stages—or at least the slowest targets—before prioritizing work.

### 5.3. Applying Amdahl's Bound

If a portion accounting for fraction `p` of total time is sped up by factor `s`, the theoretical upper bound on overall build speedup (holding the rest constant) is:

\[
S=\frac{1}{(1-p)+\frac{p}{s}}
\]

For example, if packaging accounts for 10% of build time and is made twice as fast (`p=0.1`, `s=2`), total build speedup is only around:

\[
S=\frac{1}{0.9+0.05}\approx1.053
\]

That is roughly a **5%** total reduction, not 50%. This explains why you should prioritize tasks dominating actual runtime rather than optimizing by intuition.

## 6. Self-Contained Ant Example: Building a Baseline with Tests and Artifact Verification

Let us create a small Java project demonstrating how to measure runtime while capturing evidence of output correctness. Structure:

```text
ant-perf-demo/
├── build.xml
├── src/
│   └── demo/
│       └── App.java
└── test/
    └── demo/
        └── AppTest.java
```

**`src/demo/App.java`**

```java
package demo;

public final class App {
    private App() {}

    public static String message() {
        return "ANT-READY";
    }

    public static void main(String[] args) {
        System.out.println(message());
    }
}
```

**`test/demo/AppTest.java`**

```java
package demo;

public final class AppTest {
    public static void main(String[] args) {
        String actual = App.message();
        if (!"ANT-READY".equals(actual)) {
            throw new AssertionError("Unexpected message: " + actual);
        }
        System.out.println("AppTest passed");
    }
}
```

This illustrative check uses a plain Java main class exiting non-zero on failure so no external JUnit JAR is required. In production projects, replace it with `<junit>` or your active test framework, ensuring test failures fail the build.

**`build.xml`** (requires Ant 1.10.2 or newer for `<jar>`'s `modificationtime` attribute):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-perf-demo" default="verify" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="test.src.dir" location="test"/>
    <property name="build.dir" location="build"/>
    <property name="classes.dir" location="${build.dir}/classes"/>
    <property name="test.classes.dir" location="${build.dir}/test-classes"/>
    <property name="dist.dir" location="${build.dir}/dist"/>

    <target name="clean">
        <delete dir="${build.dir}"/>
    </target>

    <target name="compile">
        <mkdir dir="${classes.dir}"/>
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               debug="true"/>
    </target>

    <target name="compile-tests" depends="compile">
        <mkdir dir="${test.classes.dir}"/>
        <javac srcdir="${test.src.dir}"
               destdir="${test.classes.dir}"
               includeantruntime="false"
               encoding="UTF-8"
               debug="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
            </classpath>
        </javac>
    </target>

    <target name="test" depends="compile-tests">
        <java classname="demo.AppTest"
              fork="true"
              failonerror="true">
            <classpath>
                <pathelement location="${classes.dir}"/>
                <pathelement location="${test.classes.dir}"/>
            </classpath>
        </java>
    </target>

    <target name="dist" depends="compile">
        <mkdir dir="${dist.dir}"/>
        <jar destfile="${dist.dir}/app.jar"
             basedir="${classes.dir}"
             modificationtime="2024-01-01T00:00:00Z"
             roundup="false"
             duplicate="fail"
             update="false">
            <manifest>
                <attribute name="Main-Class" value="demo.App"/>
                <attribute name="Implementation-Version" value="1.0.0"/>
            </manifest>
        </jar>
    </target>

    <target name="verify" depends="test,dist">
        <checksum file="${dist.dir}/app.jar"
                  algorithm="SHA-256"
                  property="artifact.sha256"/>
        <echo message="Artifact SHA-256: ${artifact.sha256}"/>
    </target>
</project>
```

In this buildfile:

- `clean` deletes outputs to measure a full build.
- `compile` and `compile-tests` compile production and test code into separate directories.
- `test` uses `failonerror="true"` so functional failures abort the build.
- `dist` packages the JAR with a pinned `Main-Class`. A fixed entry modification timestamp reduces metadata drift across clean builds in the same environment.
- `verify` executes both testing and packaging, computing a SHA-256 checksum as artifact evidence.

Run:

```bash
ant -noinput clean verify
java -jar build/dist/app.jar
jar tf build/dist/app.jar
```

The application must print `ANT-READY`. The JAR listing must contain `demo/App.class` and `META-INF/MANIFEST.MF`. With identical inputs and toolchain, checksums across clean builds help observe byte-level stability; if they differ, inspect archive manifests and metadata before assuming compiled contents changed.

**To evaluate an optimization**, keep the baseline above and apply one concrete edit to `build.xml`—such as excluding unnecessary resources from the JAR or tightening conditions so `<copy>` updates only changed files. Re-measure `ant clean verify` and `ant verify`, verifying tests, entry listings, and JAR execution just as in the baseline.

## 7. Automating Repeated Runs and Saving Logs

Timing from a single run is noisy. You can use the Python script below as a cross-platform harness that executes the exact selected Ant command repeatedly and retains per-run logs.

Save as **`benchmark_ant.py`** alongside `build.xml`:

```python
from pathlib import Path
import statistics
import subprocess
import sys
import time

RUNS = 7
COMMAND = ["ant", "-noinput", "-f", "build.xml", "clean", "verify"]
LOG_DIR = Path("benchmark-logs")


def run_once(label: str) -> float:
    start = time.perf_counter()
    process = subprocess.run(
        COMMAND,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    elapsed = time.perf_counter() - start

    LOG_DIR.mkdir(exist_ok=True)
    (LOG_DIR / f"{label}.log").write_text(
        process.stdout, encoding="utf-8"
    )

    if process.returncode != 0:
        print(f"{label} FAILED (exit={process.returncode})")
        print(f"See {LOG_DIR / f'{label}.log'}")
        sys.exit(process.returncode)

    print(f"{label}: {elapsed:.3f} s")
    return elapsed


print("Warm-up:")
run_once("warmup")

times = [run_once(f"run-{i:02d}") for i in range(1, RUNS + 1)]
print(f"Median: {statistics.median(times):.3f} s")
print(f"Min:    {min(times):.3f} s")
print(f"Max:    {max(times):.3f} s")
print("Logs:   benchmark-logs/")
```

Run:

```bash
python benchmark_ant.py
```

The script executes one warm-up run followed by seven `ant clean verify` runs and prints median/min/max. Any failed run halts benchmarking immediately so a **failed build duration** is never treated as a valid optimization. Because `benchmark-logs/` sits outside `build/`, the `clean` target does not delete it.

**Note:** this script is designed for *clean builds*. Do not replace `clean verify` with `verify` expecting valid incremental-build measurements: runs one, two, and seven would then perform different amounts of work. To benchmark incremental builds, each iteration must reset to an identical baseline artifact state, apply the same source modification, and only then start the timer.

If PowerShell or POSIX shell is preferred in CI, use those to loop the command instead of Python. Regardless of tooling, record **the exact command, run count, environment versions, inputs, and actual outcomes**, never just a single final timing number.

## 8. Computing Improvement and Interpreting Results

Suppose identical `ant clean verify` runs in the same environment yield these times (illustrative data):

| Run | Baseline (seconds) | Post-optimization (seconds) |
|---:|---:|---:|
| 1 | 123 | 96 |
| 2 | 121 | 94 |
| 3 | 122 | 95 |
| 4 | 121 | 95 |
| 5 | 124 | 93 |
| **Median** | **122** | **95** |

Compute:

\[
\text{Time saved (\%)} =
\frac{T_{\text{before}}-T_{\text{after}}}{T_{\text{before}}}\times 100
\]

\[
\text{Speedup}=\frac{T_{\text{before}}}{T_{\text{after}}}
\]

Using the medians from the table:

\[
\frac{122-95}{122}\times100\approx22.1\%
\qquad
\text{Speedup}=\frac{122}{95}\approx1.28
\]

You can report: *Under the same clean-build scenario, median build time decreased from 122 seconds to 95 seconds, an improvement of approximately 22.1% and a 1.28x speedup.*

This is an illustration of how to present numbers, **not actual results measured on a specific project**.

Never claim a reliable improvement when the difference is smaller than normal environmental noise. Inspect spread (min/max, interquartile range, or standard deviation) alongside sample count. In noisy CI environments, track trends across runs and collect confirmation runs before enforcing strict performance gates.

## 9. Verifying Outputs Before and After Optimization

### 9.1. Automated Tests Must Maintain Coverage

Before optimizing, record the executed test list, results, reports, and report-generating target. Afterward, run the exact same scope with identical test data and ensure exit codes reflect test failures.

When using `<junit>`, configure failures to fail the build appropriately (for example, using a failure property paired with `<fail>`). Generating XML reports while allowing the build to exit 0 on failing tests does not qualify as passing verification.

An "optimization" achieved by skipping slow tests only changes **verification scope**, not build efficiency. If a project intentionally splits unit and integration tests into separate pipelines, report timings separately for each pipeline and preserve each stage's acceptance gates.

### 9.2. Inspecting Artifact Contents and Executability

For a JAR:

```bash
jar tf build/dist/app.jar
java -jar build/dist/app.jar
```

Verify at minimum:

- Required classes and resources are present at their expected paths.
- The manifest includes `Main-Class`, version metadata, and runtime attributes.
- Unwanted files (logs, temp files, sensitive test fixtures) did not enter the artifact.
- The application starts and performs a sample operation.
- Any change in artifact size has a valid explanation rather than missing required files.

For WAR/EAR archives, inspect `WEB-INF/`, `META-INF/`, bundled libraries, servlet/server configuration, and run a smoke test on the target server. For distribution ZIPs, check scripts, directory layout, and executable permissions.

### 9.3. Checksum Comparison: When Does It Apply?

**Linux:**

```bash
sha256sum build/dist/app.jar
```

**PowerShell:**

```powershell
Get-FileHash -Algorithm SHA256 build/dist/app.jar
```

If the product contract requires byte-identical outputs, store baseline checksums and compare post-optimization under **identical source, dependencies, toolchain, and timestamps**. Whenever checksums differ, inspect manifests, entry ordering, timestamps, file permissions, compression settings, and class/resource contents.

If an optimization intentionally changes bytes (e.g., adjusting ZIP compression levels or removing redundant files), a different hash is not automatically an error; evaluate via functional tests, required contents, API compatibility, and deployability, and document that exception clearly in the change report.

### 9.4. Verifying Incremental Builds with Controlled Edits

Follow a repeatable sequence:

1. Run `ant clean verify` to establish a valid baseline artifact state.
2. Modify one specific source file—for instance, change a message string or behavior covered by a test.
3. Run `ant verify` **without `clean`**; confirm the necessary bytecode updates and tests reflect the edit.
4. Add a new resource and confirm it enters the archive if included by build filters.
5. Delete or rename a resource/class; confirm the final artifact no longer contains the stale entry.
6. Run a clean build on the final state and compare **expected behavior and contents** between the incremental build and the clean build.

For `<javac>`, Ant compares modification timestamps between sources and class files to decide incremental compilation; this mechanism does not track every Java dependency edge. When changing public APIs, generating code, or removing classes, watch out for stale compiled classes remaining behind. That is why incremental benchmarks must always inspect outputs, not just elapsed seconds.

### 9.5. Verifying That Failures Are Still Caught

A useful sanity check is **temporarily introducing a deliberate failure in a test branch**:

- Change the return value of `App.message()` to another string while leaving `AppTest`'s assertion unchanged.
- Run `ant test` or `ant verify`; the build must **fail**.
- Restore the original source and re-run; the build must pass.

This confirms tests actually ran and errors are not silently swallowed by settings such as `failonerror="false"`. Perform deliberate breakage only in a disposable/reversible workspace; never commit intentional defects.

## 10. Ant Optimization Ideas and Associated Correctness Risks

| Optimization idea | Potential benefit | Correctness checks required |
|---|---|---|
| Restricting `<javac>` to exact `srcdir`, patterns, and modules | Fewer files compiled | Ensure no required classes are missed; API changes propagate |
| Using incremental builds and `<uptodate>` appropriately | Skips work when inputs are unchanged | Conditions must cover **all** real dependencies, including configs and deleted outputs |
| Narrowing `<copy>`/`<zip>` scan scopes | Less I/O and compression | No missing resources and no lingering stale files |
| Caching dependencies with Ivy or an internal repository | Less network traffic and faster resolution | Dependency versions and checksums remain unchanged |
| Splitting independent targets | Shortens critical path under parallel runs | No concurrent writes to shared outputs; artifact ordering remains valid |
| Using `<parallel>` for truly independent tasks | Better CPU/I/O utilization | Avoid race conditions, concurrent file writes, and hidden dependencies |
| Tuning `ANT_OPTS`/JVM memory | Fewer GC pauses, avoids OOM | No compiler/runtime behavioral drift; stays within CI memory limits |
| Adjusting JAR/ZIP compression level | Saves CPU or archive size | Archives extract cleanly; check byte-identical requirements if applicable |
| Selectively reducing expensive test runs | Faster developer feedback | Clearly separate fast vs. full pipelines; retain required test gates |

With `<parallel>`, Ant does not automatically convert a target graph into a safe parallel schedule. The `build.xml` author must enforce branch independence. If two branches concurrently write to `build/classes`, delete the same temp folder, or build the same JAR, trial runs may look fast while artifacts become non-deterministic.

When using `<uptodate>` or conditional attributes like `if`/`unless` to skip a step, test **relevant input-change scenarios** too—never benchmark only the no-change case. A mistakenly skipped step can still cause Ant to report success while shipping stale outputs.

## 11. Defining Optimization Acceptance Criteria

Define criteria before measuring rather than picking thresholds after seeing the numbers. A practical criteria set may include:

| Category | Example criterion | Artifacts/records to retain |
|---|---|---|
| Clean build performance | Median drops by at least 15% vs. baseline under identical conditions | Per-run times, median, and environment versions |
| Incremental performance | Single-file edit build time drops without redundant full rebuilds | Trace of recompiled files and duration |
| Unit/integration tests | All mandatory tests pass with no unintended test-count drop | Test reports and exit codes |
| Artifacts | Complete classes/resources, valid manifest, application boots cleanly | Entry listing, smoke test results |
| Freshness | Source/resource edits, additions, and deletions propagate under incremental builds | Results of incremental test cases |
| Reproducibility | Identical inputs yield identical checksums if required | Baseline and post-optimization SHA-256 |
| Resources | Peak memory stays within runner limits | Monitoring logs or telemetry |

The **15%** threshold in the table is illustrative, not a universal standard. A 30-minute build may treat an 8% cut as huge; on a 2-second build, a 0.1-second difference may fall inside measurement noise. Criteria should reflect absolute time saved, variance, and the maintenance cost of the optimization.

### Quality Gates in CI

A sound pipeline can follow this flow:

```text
Checkout same revision
          |
          v
      ant clean
          |
          v
      ant verify --------> Unit / integration tests
          |                      |
          v                      v
   Artifact validation      Test reports
          |
          v
      Smoke test
          |
          v
  Record timings, checksums,
  JDK / Ant versions
          |
          v
   Compare baseline / threshold
          |
          v
      Accept or investigate
```

On shared CI runners, avoid turning a tight timing threshold into a hard failure based on **a single** run. Track trends across multiple builds on comparable runners and alert on repeated regressions. Correctness checks—failing tests, missing artifacts, or mismatched checksums when byte-identity is required—must always block release per project policy.

## 12. Optimization Results Report Template

A concise, reviewable summary should include:

**Objective and changes:** reduce runtime of a specific target; summarize diffs in `build.xml`, input resources, or dependency handling.

**Measurement conditions:** revision, Ant/JDK versions, OS, runner/machine specs, exact command, build type (clean/incremental), iteration count, warm-up procedure, and cache state.

**Metrics:** individual before/after timings, medians, spread, absolute savings in seconds, percentage reduction, and speedup.

**Correctness evidence:** test reports, exit codes, smoke tests, artifact contents; checksums if applicable; source/resource mutation checks and clean vs. incremental output parity.

**Limitations:** unmeasured environments, intentional output-byte changes, cache dependencies, CI noise levels, or non-representative dataset sizes.

Example technical conclusion:

> On the same revision and running `ant clean verify` on a fixed runner, the median across five runs dropped from 122 seconds to 95 seconds (an ~22.1% reduction). All required tests passed; the JAR contains all expected classes and resources and passes the smoke test. Controlled source edit, resource addition, and resource deletion scenarios also produced correct outputs under incremental builds. These measurements apply to the JDK and Ant versions recorded in the report and are not extrapolated to other runners.

The figures in this example are hypothetical. In real projects, **never claim tests or benchmarks were executed without the corresponding logs and results**.

## 13. Mistakes That Invalidate Optimization Metrics

### Comparing Ant-Reported Time Without Checking Exit Codes

A task failing early shortens total duration. Treat any failed build as an **invalid benchmark run** and inspect logs to fix the failure.

### Comparing a Clean Build Against a Cached Build

One side wipes `build/` while the other reuses compiled classes—the workloads are unequal. Evaluate clean and incremental builds as separate scenarios.

### Checking Only That the JAR Exists

`app.jar` can still exist while missing dependencies, missing resources, or holding stale classes. Run tests, inspect JAR entries, and execute the artifact.

### Treating Any Checksum Mismatch as Always Fatal or Always Harmless

Checksum changes can stem from ZIP timestamps, manifests, entry order, compression, or actual code/resource differences. Significance depends on product contracts; explicitly state whether byte-identity or functional equivalence is required.

### Ignoring Machine Variance and Run Counts

A single run faster by a few percent proves nothing. Repeat runs, report the median, and preserve spread data to separate genuine gains from noise.

### Optimizing Fast Tasks While Ignoring the Critical Path

If compilation or integration tests dominate runtime, shaving milliseconds off packaging has little effect on release turnaround. Use profiler data and stage shares to guide priorities.

### Editing Freshness Conditions Without Testing Additions and Deletions

An `<uptodate>` check missing a dependency looks blazingly fast simply because the build skips work it ought to do. Always test input mutations and compare against clean-build outputs.

## 14. Suggested Practice Exercises

1. Create the sample project from Section 6. Run `ant -noinput clean verify`, `java -jar build/dist/app.jar`, and `jar tf build/dist/app.jar`; record the outputs.
2. Use the script in Section 7 to measure seven clean builds and save the median, min/max, and logs. Record Ant/JDK versions and environment details.
3. Identify one change in resource handling or packaging that you expect to speed up builds on a larger dataset. Write down your hypothesis before making edits.
4. Re-measure using the exact same command, data, and execution procedure; calculate the improvement rate. If variance is excessive, report that limitation rather than forcing a conclusion.
5. Run tests, smoke tests, and inspect class/resource listings; test modifying, adding, and deleting files and verify incremental outputs.
6. Introduce a deliberate bug in `App` to confirm the `test` target catches failures. Restore the code and confirm the build passes.
7. Write a concise report detailing the changes, measured numbers, correctness evidence, and applicability scope.

## 15. Key Takeaways

In Apache Ant, evaluating performance must start from **a clearly defined build scenario**, collect **repeatable timings**, and locate the tasks consuming the most time. Every optimization must pass appropriate **output correctness** checks: automated tests, artifact structure, execution checks, incremental freshness, and checksums when required.

A faster build has value only when it still produces **the exact product intended for release**. Timing measurements provide evidence of speed; tests and artifact verification provide evidence of correctness. Both forms of evidence must always be reported together.

## References

- [Apache Ant Manual — Running Apache Ant](https://ant.apache.org/manual/running.html): command-line usage, loggers, and Ant options.
- [Apache Ant Manual — Buildfile](https://ant.apache.org/manual/using.html): projects, targets, and dependency relationships.
- [Apache Ant Manual — Javac](https://ant.apache.org/manual/Tasks/javac.html): compilation and limitations of up-to-date checks.
- [Apache Ant Manual — JUnit](https://ant.apache.org/manual/Tasks/junit.html): test execution and failure handling.
- [Apache Ant Manual — Jar](https://ant.apache.org/manual/Tasks/jar.html): artifact packaging and manifests.
- [Apache Ant Manual — UpToDate](https://ant.apache.org/manual/Tasks/uptodate.html): conditions for determining whether outputs are current.
- [Apache Ant Manual — Parallel](https://ant.apache.org/manual/Tasks/parallel.html): concurrent task execution.
- [Apache Ant Manual — Checksum](https://ant.apache.org/manual/Tasks/checksum.html): generating and verifying artifact checksums.
