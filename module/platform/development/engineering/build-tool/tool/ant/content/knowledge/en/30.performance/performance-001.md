# Timing Each Stage Before Optimizing Apache Ant

A slow **Apache Ant** run does not mean every part of the build is slow. Time may be concentrated in Java compilation, test execution, resource copying, JAR creation, dependency downloading, or an external command invoked by Ant. Without measuring first, tweaking `build.xml` by guesswork can easily waste effort without improving completion time.

The principle of this lesson is **establishing a baseline, identifying the time-consuming stage, optimizing only the high-impact part, and re-measuring under the same conditions**. This approach applies both when building a small Java project on a local machine and when analyzing an Ant pipeline running in CI.

## 1. Understanding What Is Being Measured

In Ant, a build file typically consists of **targets** containing **tasks**. Targets can depend on other targets via `depends`, so invoking a single final target can trigger multiple sequential stages.

Example build flow:

```mermaid
flowchart LR
    A[prepare] --> B[compile]
    B --> C[test]
    C --> D[package]
    D --> E[deploy]
```

Each stage can contain multiple smaller tasks. For instance, `compile` uses `<javac>`; `test` uses `<junit>` or `<exec>`; `package` uses `<jar>` or `<zip>`; `deploy` might invoke `<copy>`, `<scp>`, or an external script. To analyze accurately, you need to distinguish between types of metrics:

| Metric | Interpretation | What is it used for? |
|---|---|---|
| **Total build time** (*wall-clock time*) | Elapsed real time from when the Ant command starts until it finishes | Evaluating the actual experience of the user or CI |
| **Target time** | Duration Ant spends executing a selected target | Identifying which stage takes the most time |
| **Task time** | Duration a specific task takes to execute | Distinguishing `javac`, `copy`, `jar`, or external commands within the same target |
| **CPU time** | CPU time consumed, which differs from wall-clock time when waiting on I/O | Helping distinguish CPU-bound work from I/O-bound waiting |
| **Work volume** | Number of compiled files, number of tests, copied files, input/output sizes | Explaining why execution time varies between runs |

**Note:** `Total time` in the Ant log is the overall duration of the Ant run; it is not a breakdown of each stage's duration. Beyond target execution, process-level measurements can also include JVM startup, buildfile parsing, task configuration, and other overhead. Therefore, do not expect the sum of all sub-measurements to always match `Total time` exactly.

## 2. Starting from a Buildfile with Clear Stages

Consider a simple Java project with the following structure:

```text
ant-demo/
├── build.xml
├── src/
│   └── demo/
│       └── Main.java
├── resources/
│   └── app.properties
├── build/                    # Generated during build
└── dist/                     # Generated during packaging
```

The following `build.xml` splits steps into targets so they are easy to identify when measuring:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project name="ant-demo" default="package" basedir=".">
    <property name="src.dir" location="src"/>
    <property name="resource.dir" location="resources"/>
    <property name="classes.dir" location="build/classes"/>
    <property name="dist.dir" location="dist"/>

    <target name="clean">
        <delete dir="build"/>
        <delete dir="dist"/>
    </target>

    <target name="prepare">
        <mkdir dir="${classes.dir}"/>
        <mkdir dir="${dist.dir}"/>
    </target>

    <target name="compile" depends="prepare">
        <javac srcdir="${src.dir}"
               destdir="${classes.dir}"
               includeantruntime="false"/>
    </target>

    <target name="copy-resources" depends="prepare">
        <copy todir="${classes.dir}">
            <fileset dir="${resource.dir}"/>
        </copy>
    </target>

    <target name="package" depends="compile,copy-resources">
        <jar destfile="${dist.dir}/ant-demo.jar"
             basedir="${classes.dir}"/>
    </target>
</project>
```

Here, `package` depends on `compile` and `copy-resources`, and both of those targets depend on `prepare`. Within the same project execution, Ant only needs to run the shared dependency target `prepare` once. When measuring, you need to know which targets **actually executed**, not just the target name passed on the command line.

Run two scenarios in sequence:

```bash
# Clean build from scratch: remove old outputs then run the required stages
ant -f build.xml clean package

# Repeated build: keep outputs from the previous run
ant -f build.xml package
```

These two runs represent two different workloads. The first must compile and recreate artifacts; the second may compile almost nothing if source files and outputs have not changed. **Do not use repeated-build timings to conclude that clean-build time has improved.**

## 3. Measuring Total Time of the Ant Command

Measuring at the overall level first reveals the latency that users or pipelines actually experience. Keep targets, inputs, and measurement conditions constant when comparing.

### On Linux or macOS

You can use the operating system's `time` utility:

```bash
time ant -f build.xml clean package
```

In environments where `/usr/bin/time` supports the POSIX `-p` option:

```bash
/usr/bin/time -p ant -f build.xml clean package
```

Illustrative output example:

```text
BUILD SUCCESSFUL
Total time: 12 seconds

real 12.84
user 18.12
sys 1.65
```

- `real`: actual elapsed time the user waits; this is usually the primary metric when evaluating build speed.
- `user`: CPU time spent executing user-space code.
- `sys`: CPU time spent on system calls.

`user + sys` does not necessarily equal `real`: a program may wait on I/O, use multiple threads/processes, or be affected by CPU scheduling. The output format of `time` can vary by shell and operating system.

### On Windows PowerShell

Use the .NET stopwatch to measure wall-clock time while also checking the exit code:

```powershell
$timer = [System.Diagnostics.Stopwatch]::StartNew()
& ant -f build.xml clean package
$exitCode = $LASTEXITCODE
$timer.Stop()

Write-Host ("Elapsed: {0:N3} seconds" -f $timer.Elapsed.TotalSeconds)
if ($exitCode -ne 0) {
    throw "Ant failed with exit code $exitCode"
}
```

Record the **success status** as well. A build that fails before the test stage may finish unusually fast, but that is not a valid performance improvement. Timings from failed builds should not be mixed with measurements from successful builds.

## 4. Measuring by Target and Task with an Ant Listener

Total build metrics tell you *how slow* it is, but not *where* it is slow. Ant supports the **BuildListener** mechanism to receive events such as `targetStarted`, `targetFinished`, `taskStarted`, and `taskFinished`. A timing listener lets you observe stages without inserting measurement commands into every target.

With an Ant distribution that includes `org.apache.tools.ant.listener.ProfileLogger`, you can run:

```bash
ant -f build.xml \
    -listener org.apache.tools.ant.listener.ProfileLogger \
    clean package
```

On Windows PowerShell, write it on a single line to avoid shell line-continuation issues:

```powershell
ant -f build.xml -listener org.apache.tools.ant.listener.ProfileLogger clean package
```

`-listener` instructs Ant to load a listener by class name. When the listener is available, the log includes additional timing data for the targets/tasks recorded by the listener. **Formatting and granularity depend on the Ant version and listener class**; do not rely on a fixed output string format for parsing. If a class-not-found error occurs for the listener, check your Ant version and classpath, or use the alternative measurement methods in the next section.

Example data table extracted from a build run (hypothetical numbers for analysis practice):

| Target | Duration | Signal |
|---|---:|---|
| `clean` | 0.3 s | Removes old output |
| `prepare` | 0.1 s | Creates directories |
| `compile` | 8.9 s | Java compilation accounts for the majority |
| `copy-resources` | 0.4 s | Copies resources |
| `package` | 1.1 s | Creates JAR |
| **Full command** | **11.6 s** | Includes overhead outside target durations |

In this scenario, `compile` is the first candidate to investigate: 8.9 seconds out of 11.6 seconds total. Optimizing `mkdir` would save only a tiny fraction, even if that step is easier to modify.

### When No Profiling Listener Is Available

You can measure a single target with an external command, for example:

```bash
time ant -f build.xml compile
```

However, **this measurement may include `depends` targets**, plus Ant/JVM startup overhead. It reflects the time to fulfill the `compile` request from a given state, not necessarily the pure duration of the `<javac>` task alone. Do not add up timings from separate Ant invocations as if they represent a single combined build run.

If task-level detail is needed without a built-in listener, you can implement a custom `BuildListener` to record start/end timestamps using a monotonic clock such as `System.nanoTime()`. This fits large projects that require frequent profiling, though built-in tools should be preferred to avoid extra maintenance overhead.

## 5. Adding Timestamps in `build.xml` for Local Observation

For a specific block of work, Ant provides the `<tstamp>` task to record a **timestamp** into a property:

```xml
<target name="compile" depends="prepare">
    <tstamp>
        <format property="measure.compile.start"
                pattern="yyyy-MM-dd HH:mm:ss.SSS"/>
    </tstamp>

    <javac srcdir="${src.dir}"
           destdir="${classes.dir}"
           includeantruntime="false"/>

    <tstamp>
        <format property="measure.compile.end"
                pattern="yyyy-MM-dd HH:mm:ss.SSS"/>
    </tstamp>

    <echo message="compile: ${measure.compile.start} -> ${measure.compile.end}"/>
</target>
```

Illustrative output example:

```text
[echo] compile: 2026-11-13 09:15:10.120 -> 2026-11-13 09:15:14.650
```

The difference between the two timestamps is approximately 4.53 seconds in this example. `<tstamp>` helps observe progression, but it **does not compute duration automatically**. Wall-clock timestamps can be affected if the system clock changes, and Ant properties are generally immutable once set. Therefore, use **distinct property names** for start and end; if you need high-precision timing or repeated measurements in a loop, use a monotonic timer in a listener or script rather than trying to overwrite the same property.

If a task fails and Ant aborts the target, the end timestamp may not be printed. This is another reason why measuring via `taskFinished`/`targetFinished` events or an external process is often more convenient for failure diagnostics.

## 6. Distinguishing Clean Build, Incremental Build, and No-op Build

A performance measurement is only meaningful when the **input state** is explicitly specified.

| Run type | Condition | Meaning of the measurement |
|---|---|---|
| **Clean build** | Generated outputs are deleted, then the build runs | Evaluates the cost of producing outputs from scratch |
| **Incremental build** | Outputs are kept and a portion of source/resources is modified | Evaluates build cost during active development |
| **No-op build** | No inputs have changed and existing outputs are already valid | Evaluates remaining overhead when most tasks have no new work |

Example workflow separating the cases:

```bash
# Clean build: measures the full clean + package sequence
ant -f build.xml clean package

# No-op build: no files modified since the previous run
ant -f build.xml package

# Incremental build: modify one .java file in a controlled way,
# then re-run the same target and record the time
ant -f build.xml package
```

Ant's `<javac>` task can rely on modification timestamps and the presence of `.class` files to select which files need compilation. Other tasks such as `<copy>` and `<jar>` also have update behavior based on inputs and outputs. Do not assume **every run performs the same amount of work** simply because the same target is invoked.

For clean-build measurements, note that `ant clean package` includes the time spent deleting outputs. If you want to measure only artifact creation *after cleaning*, run `clean` as a preparation step **outside the timer** and only time `package`:

```bash
ant -f build.xml clean
time ant -f build.xml package
```

These two measurements answer two different questions:

- `time ant clean package`: how long does the entire process take, including cleanup?
- `ant clean` followed by `time ant package`: how long does building artifacts from a clean state take on its own?

When reporting, pick a clear definition and apply it consistently before and after optimization.

## 7. Designing Measurements for Reliable Data

A single run can be noisy due to the operating system, background processes, caches, CPU load, disk, and network. Therefore, **measure multiple runs** with identical setup and workload.

### 7.1. Keeping Conditions Stable

Before measuring, record:

1. **Tool versions:** Ant version, JDK version, OS, and tools invoked by external tasks.
2. **Command and buildfile:** `-f`, targets, `-D...` properties, JVM options, and relevant classpath.
3. **Input state:** clean/incremental/no-op, number of Java files, number of tests, resource size, dependency state.
4. **Execution machine:** CPU, RAM, disk type, and background load; if measured on CI, record the runner name and resource constraints.
5. **Environmental factors:** network access, proxy, dependency repository, antivirus, disk I/O, and other processes.

If you change the JDK, test count, and machine configuration at the same time, you cannot reliably attribute timing improvements to `build.xml` changes alone.

### 7.2. Repeated Runs and Using the Median

Suppose five runs of the same scenario produce:

```text
Run 1: 20.1 seconds
Run 2: 19.9 seconds
Run 3: 22.8 seconds
Run 4: 20.0 seconds
Run 5: 19.8 seconds
```

Sorted: `19.8; 19.9; 20.0; 20.1; 22.8`. **The median is 20.0 seconds**. The 22.8-second value may have been caused by a background task or an unusually slow I/O spike. The median is useful because it is less skewed by outlier slow or fast runs; at the same time, keep and inspect all data points if variance is high.

You can repeatedly measure a **no-op build** in PowerShell:

```powershell
$results = foreach ($run in 1..5) {
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    & ant -f build.xml package
    $code = $LASTEXITCODE
    $timer.Stop()

    if ($code -ne 0) {
        throw "Ant failed in run $run with exit code $code"
    }

    [pscustomobject]@{
        Run     = $run
        Seconds = [math]::Round($timer.Elapsed.TotalSeconds, 3)
    }
}
$results | Format-Table -AutoSize
```

This script intentionally **does not run `clean`**, making it suitable for inspecting repeated builds from the same source set with existing outputs. To measure a clean build multiple times, each iteration must reset to a clean state in the exact same way—either by calling `clean` before the timed section or by including `clean` in the timed command according to your chosen definition.

### 7.3. Avoiding Measurement Overhead That Distorts Conclusions

Running Ant with `-verbose` or `-debug` can generate massive log output and increase I/O. These modes are useful for **diagnosis**, but when comparing performance, keep the **same log level** between the baseline and the optimized result. For tasks processing thousands of files, printing per-file details can sometimes become a significant fraction of runtime.

If work connects to external services, timing may depend on network latency or server load. Record relevant supporting metrics (request count, transfer volume, cache status) to avoid misattributing the cause to Ant.

## 8. Identifying the Highest-Impact Stage

Suppose a build produces the following data (for illustration only):

| Stage | Time | Approximate share of 20.7 s total |
|---|---:|---:|
| Prepare | 0.2 s | 1% |
| Compile | 4.6 s | 22% |
| Test | 14.2 s | 69% |
| Package | 0.9 s | 4% |
| Remaining overhead | 0.8 s | 4% |
| **Total** | **20.7 s** | **100%** |

When the `test` target accounts for nearly 69% of the time, there is a strong basis to investigate testing first. That **does not yet prove** the test framework itself is the cause: the time might come from application startup, test database creation, file writes, network waits, or specific slow tests. Continue measuring inside that stage before changing how it runs.

A simple calculation helps avoid unrealistic expectations:

\[
T_{\text{new}} \approx T_{\text{other}} + T_{\text{optimized stage,new}}
\]

For example, reducing test time by 20% from `14.2 s` to around `11.36 s` saves roughly `2.84 s`. If all other parts remain unchanged, the new total build is close to `17.86 s`, about `13.7%` faster than `20.7 s`. Conversely, even completely eliminating the `0.2 s` prepare step saves less than 1% of total time at most.

This is why you should prioritize **stages that take significant time and can be optimized safely**, rather than optimizing simply because a task looks complex in XML.

### Interpreting Results When Targets Run in Parallel

If a build uses `<parallel>` or a task spawns multiple threads/processes, durations can overlap. The sum of individual task or branch durations may be **greater than the wall-clock time of the entire build**. In that case:

- Use the wall-clock time of the whole build to evaluate the final outcome.
- Inspect per-branch durations to spot slow work or waiting points.
- Do not directly add overlapping intervals to compute the total.
- Identify the branch determining completion time (*critical path*) before optimizing.

For example, if two tasks run concurrently—one taking 8 seconds and the other 5 seconds—the sum of the two task durations is 13 seconds, while the parallel section, barring other overhead, can finish in around 8 seconds. Reducing the 5-second task to 3 seconds will have little effect on wall-clock time if the 8-second task still determines overall completion.

## 9. From Metrics to Optimization Hypotheses

Only **after** identifying the slow stage should you choose the corresponding investigation and improvement path:

| Measurement finding | Diagnostic questions before editing | Possible optimization direction |
|---|---|---|
| `compile` is slow | How many `.java` files are actually compiled? Does a no-op build re-run `javac`? | Check up-to-date conditions and output paths; avoid unnecessary recompilation |
| `test` is slow | Which tests are slow? Are they waiting on services or sharing resources? | Split test groups, improve fixture setup; consider parallelism only when tests are independent |
| `copy-resources` is slow | Are thousands of unchanged files being re-copied? Is the disk slow? | Copy only needed files, narrow the `fileset`, eliminate redundant operations |
| `package` is slow | Does the archive contain unnecessary files or is it overly large? | Adjust packaged contents and input paths according to product requirements |
| `<exec>` is slow | Is the time spent inside Ant or inside the invoked program? | Measure the child tool; optimize where the real work happens |
| Slow on CI, fast locally | Do the CI runner, network, cache, JDK, or filesystem differ from local? | Standardize the environment; separately measure dependency downloads and initialization |

Every change must preserve the **correctness of build outputs**. Reducing time by skipping important tests, omitting required files from packaging, or reusing stale invalid artifacts is not a successful optimization.

A controlled workflow:

1. Write a specific hypothesis: "`compile` is slow because every source file is recompiled during a no-op build."
2. Gather evidence: `<javac>` logs, compiled file count, output state, and target duration.
3. Change only one related group of configurations.
4. Re-run the same scenario, verify the build succeeds, and check that artifacts remain valid.
5. Compare medians, variance, and before/after target times.

If results do not improve or variance exceeds the change magnitude, treat the conclusion as **insufficient evidence** and continue measuring under more stable conditions before deciding to keep the change.

## 10. Baseline and Post-Optimization Comparison Report Template

A concise record helps anyone reproduce the measurement:

```text
Project: ant-demo
Runner: Linux CI runner, 4 vCPU, JDK 21
Ant: record exact version from the environment used
Buildfile: build.xml
Command: ant -f build.xml clean package
Build type: clean, including clean duration
Runs: 5, all BUILD SUCCESSFUL
Log level: default; identical configuration for both groups

Baseline (seconds): 20.1, 19.9, 22.8, 20.0, 19.8
Baseline median: 20.0 s

Hypothesis: copy-resources re-processes unchanged data
Change: narrow fileset to only the resources required for packaging

Post-optimization (seconds): 17.5, 17.4, 17.6, 17.3, 17.5
Post-optimization median: 17.5 s
Difference: 2.5 s reduction (~12.5%)
Verification: build succeeded; required artifact contents remain complete
```

The numbers above **are hypothetical examples**, not experimental results from `ant-demo`. In a real report, include profiler numbers for each target to explain where the saved time came from. If `copy-resources` barely dropped while total build time fell sharply, another factor may be at play; verify before drawing conclusions.

### Per-Stage Tracking Table Template

| Stage | Baseline (s) | After change (s) | Difference | Notes |
|---|---:|---:|---:|---|
| `prepare` | — | — | — | Fill in median across runs under identical conditions |
| `compile` | — | — | — | Record number of compiled files |
| `test` | — | — | — | Record number of tests and results |
| `package` | — | — | — | Record artifact size and contents |
| **Full build wall-clock** | **—** | **—** | **—** | Count successful builds only |

Complex profiling tools are not mandatory; even a per-target timing table combined with several repeated runs is enough to prevent many misguided optimization decisions.

## 11. Common Pitfalls When Measuring Ant Performance

### Looking Only at `Total time` and Tweaking Random Tasks

`Total time` does not point out the slow stage. Add target/task timing first to see which work accounts for the largest share.

### Comparing a Clean Build Against an Incremental Build

Two different workloads cannot be compared directly to conclude that a buildfile change is better. Measure the same build type and explicitly document how input state is reset.

### Summing Timings from Multiple Separate Ant Commands

Each command incurs startup overhead and may re-trigger `depends` targets; caches and outputs may also differ. The sum of independent measurements does not accurately represent a single `ant package` call. Profile a full build run to observe stage boundaries.

### Treating the Single Fastest Run as the Benchmark

An unusually fast run may result from warm caches or less work. Run multiple iterations and examine the median alongside variance; investigate anomalous values if present.

### Measuring in Debug Mode and Comparing Against Normal Mode

Overly verbose logging alters I/O cost. Keep the same logging level in both groups. Separate diagnostic runs from runs used to draw performance conclusions.

### Ignoring Artifact Correctness

A fast command that produces missing `.class` files, resources, JAR contents, or skipped tests fails the build's purpose. Every post-optimization evaluation should confirm `BUILD SUCCESSFUL` and run appropriate output checks.

### Failing to Separate Ant Time from External Tool Time

When `<exec>` invokes a compiler, package manager, script, or deployer, the observed time covers the entire invocation. To find the actual bottleneck, capture timing from the child tool instead of prematurely optimizing the `<exec>` element in XML.

## 12. Practice Exercise

Suppose you run `ant -f build.xml clean package` and record the following hypothetical timings:

```text
clean          0.6 s
prepare        0.2 s
compile        7.8 s
copy-resources 0.3 s
package        1.0 s
Full command  10.4 s
```

Answer for yourself:

1. Which target should be investigated first if the goal is to reduce clean build time?
2. Can you conclude that modifying `<javac>` alone will save nearly 7.8 seconds?
3. If a second run shows `compile` taking only `0.1 s`, should this be recorded as a code-fix improvement or a repeated build effect?
4. If several tasks are moved to run in parallel, should you sum individual task times to calculate the total duration?

**Analysis hints:**

- `compile` takes the most time, so start by inspecting the number of compiled files, classpath, and actual compilation cost.
- You cannot yet claim the entire 7.8 seconds can be saved; you must identify the specific root cause and verify with post-change measurements.
- The second run may be an incremental or no-op build; maintain identical input states when comparing two buildfile versions.
- In a parallel flow, durations overlap; evaluate using the full command's wall-clock time and the execution critical path.

Once you have practice results, try adding a profiling listener or timestamps to observe `compile` and `package` individually. Repeat measurements for both clean builds and no-op builds, documenting the conditions of each run. This way, before optimizing, you establish a **verifiable baseline**, know **which stage consumes the time**, and have a reliable method to confirm that subsequent changes genuinely make the build faster.
