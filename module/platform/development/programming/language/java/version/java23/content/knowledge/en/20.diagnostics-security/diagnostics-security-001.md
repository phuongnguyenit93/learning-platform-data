# `jcmd`, JFR, and Reproducible Measurements

When a Java application runs slowly, consumes increasing memory, or exhibits abnormal latency, data should be collected from the exact JVM and exact workload before changing code or tuning flags. You can combine the following tools:

- **`jcmd`** sends diagnostic commands to a running JVM to inspect state, threads, heap, flags, or control recordings.
- **Java Flight Recorder (JFR)** records timestamped events about the JVM, application, and environment into a `.jfr` file for timeline analysis.
- **JDK Mission Control (JMC)** opens recordings and displays charts and tables covering code, memory, GC, threads, locks, and I/O, helping identify the root cause of issues.
- **Java Microbenchmark Harness (JMH)** helps measure small code snippets with warmup, measurement iterations, and separate JVM forks.

These tools serve diagnostics. A single `jcmd` run, a single thread dump, or a single JFR file is not a benchmark proving a code change is faster. To compare performance, you must control the workload, warm up the JVM, and repeat measurements under reproducible conditions.

## Tool Status on JDK 27

`jcmd` and JFR are current diagnostic tools in JDK 27. JFR is built into the JVM; JMC is a separate application that must be installed.

| Component | Role | Status / Usage |
|---|---|---|
| `jcmd` | Sends diagnostic commands to a running JVM | Tool included with the JDK, invoked directly from `JAVA_HOME/bin` |
| JFR | Records JVM/application events over time | Built into the JDK; recordings can start at JVM launch or on a running JVM |
| `jfr` | Summarizes, filters, and prints `.jfr` file contents | Command-line tool included with the JDK |
| JMC | Analyzes recordings via charts, tables, and reports | Installed separately; not part of the standard JDK installation |
| JMH | Java benchmarking with warmup, measurement iterations, and forks | Separate OpenJDK benchmarking tool, not a JDK component |

Commands and examples in this guide follow JDK 27. Some diagnostic commands or `-XX` flags may vary by JVM and version; always check `help` on the target process itself before running.

## Attach Prerequisites Before Using `jcmd`

`jcmd` cannot arbitrarily connect to a JVM from any machine or account. Before attaching, verify the following conditions:

1. **Same machine:** run `jcmd` on the machine running the target JVM.
2. **Same OS identity:** the user running `jcmd` must have the same effective user and group identifiers as the account that started the JVM.
3. **Attach mechanism enabled:** the JVM must not have been started with `-XX:+DisableAttachMechanism`. This option disables the attach mechanism; attach is enabled by default.
4. **Compatible tool:** prefer `jcmd` from the same JDK version as the target JVM. Oracle does not support using `jcmd`, `jinfo`, `jmap`, or `jstack` from one JDK version to diagnose a JVM from a different JDK version.
5. **Correct PID and process environment:** verify the PID in the exact machine/container and exact user namespace.

If the JVM runs inside a separate Docker container, `jcmd -l` on the host does not list processes inside that container. Obtain the PID inside the container using OS tools such as `ps`, then run `jcmd` in an environment with access to the process as the matching user. Do not guess PIDs from the host process list.

### Checking the Attach Mechanism

If `jcmd` cannot find the JVM or reports it cannot attach, check the startup command line and user permissions. If the process has:

```bash
-XX:+DisableAttachMechanism
```

then attach is disabled. This mechanism cannot be re-enabled externally via a `jcmd` command; you must update the startup configuration and restart the JVM according to appropriate operational procedures.

Attaching allows reading sensitive process information and can instruct the JVM to perform diagnostic operations with significant impact. Grant permissions only to necessary operational accounts, target the exact process, and evaluate the impact of each command before running in production.

## Discovering JVMs and Common `jcmd` Commands

### Listing Java Processes

```bash
jcmd -l
```

This command displays the PID, main class, and command line of JVMs the tool can list. Running without arguments is equivalent to `jcmd -l`.

### Viewing Commands Supported by the Target JVM

```bash
jcmd 12345 help
jcmd 12345 help JFR.start
```

Replace `12345` with the actual PID. The command list depends on the target JVM; use `help` to view the syntax and options of the running version. Diagnostic command options use the `key` or `key=value` format.

### State Inspection Commands

| Command | Information | Impact per JDK 27 Documentation |
|---|---|---|
| `jcmd 12345 VM.version` | HotSpot/JDK version of the process | Low |
| `jcmd 12345 VM.command_line` | Command line used to start the JVM | Low |
| `jcmd 12345 VM.flags` | VM flags and current values | Low |
| `jcmd 12345 VM.security_properties` | Active Java security properties | Added in JDK 27 |
| `jcmd 12345 VM.uptime` | JVM uptime | Low |
| `jcmd 12345 GC.heap_info` | General Java heap information | Medium |
| `jcmd 12345 Thread.print` | Stack traces of platform threads and mounted virtual threads | Medium; depends on thread count |
| `jcmd 12345 GC.class_histogram` | Heap statistics by class | High; depends on heap size and contents |
| `jcmd 12345 GC.heap_dump C:\temp\heap.hprof` | Generates a heap dump | High; may require a full GC |

Example of a quick JVM check:

```bash
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.security_properties
jcmd 12345 VM.uptime
jcmd 12345 GC.heap_info
```

Do not run every diagnostic command in bulk out of habit. Start with low-impact commands, then choose deeper commands based on your hypothesis. `GC.class_histogram` and `GC.heap_dump` can significantly increase pauses or I/O; use them only when specific heap data is needed and their impact has been assessed.

### Capturing a Thread Dump

```bash
jcmd 12345 Thread.print
```

You can request additional information and lock details:

```bash
jcmd 12345 Thread.print -e=true -l=true
```

A thread dump is a point-in-time snapshot of thread states. One snapshot may show threads blocked or waiting on locks, but that alone is not enough to conclude a deadlock or a persistent condition. When investigating intermittent issues, take multiple snapshots spaced apart and correlate them with JFR.

## What Does JFR Record?

JFR is an event collection and profiling framework built into the JDK. Each event carries a timestamp and may contain details about the JVM, executing code, and environment. Common event categories include:

- **Duration event:** records an operation with a start and end time, such as waiting on a lock or I/O.
- **Instant event:** records an event occurring at a single point in time, such as a thread becoming blocked.
- **Sample event:** samples periodically, such as thread CPU sampling.
- **Custom event:** events defined by the application or libraries.

Recordings can provide data on CPU, allocations, GC, threads, lock contention, exceptions, file I/O, socket I/O, class loading, and the system environment. This data helps answer: *what happened during the window when the application experienced issues?*

JFR has low overhead, though not zero. The `default.jfc` configuration typically incurs under 1% overhead according to JDK 27 documentation and is suitable for continuous recording. `profile.jfc` collects more events, can have a higher performance impact, and should be used over short windows when profiling detail is needed.

| Recording Settings | Purpose | Usage |
|---|---|---|
| `default.jfc` | Continuous monitoring, low overhead | Keep long-running recordings or capture incidents over time |
| `profile.jfc` | Collects additional profiling data | Short recordings while reproducing a bottleneck |
| Custom `.jfc` | Enables/disables or modifies event settings | Created from built-in templates, enabling only needed events |

Both built-in configuration files reside in `JAVA_HOME/lib/jfr`. Do not edit `default.jfc` or `profile.jfc` directly; create a custom copy when changing event settings.

## Starting a Recording with `jcmd`

Assume the application PID is `12345`. Start a two-minute recording with the profiling configuration:

```bash
jcmd 12345 JFR.start name=checkout-profile settings=profile duration=2m filename=C:\temp\checkout-profile.jfr
```

Parameters:

- `name=checkout-profile`: names the recording so it can be checked, dumped, or stopped.
- `settings=profile`: selects a configuration that collects more detail than `default`.
- `duration=2m`: automatically ends after two minutes.
- `filename=...`: file path written when the recording ends.

The filename and path must match the target process's operating system; the destination directory must exist and the JVM user must have write permission.

### Checking Running Recordings

```bash
jcmd 12345 JFR.check
```

To inspect the event settings of a specific recording:

```bash
jcmd 12345 JFR.check name=checkout-profile verbose=true
```

### Dumping Data While Keeping the Recording Running

```bash
jcmd 12345 JFR.dump name=checkout-profile filename=C:\temp\checkout-snapshot.jfr
```

`JFR.dump` writes currently buffered data to a file while the recording continues running. This is useful when you need to save a snapshot while still monitoring the process.

### Stopping a Recording and Saving the File

```bash
jcmd 12345 JFR.stop name=checkout-profile filename=C:\temp\checkout-final.jfr
```

`JFR.stop` terminates the recording. Specify `filename` if you want to save the data; without a path, recording data is discarded. Keep track of the recording name returned by `JFR.start` to avoid stopping the wrong recording.

### Continuous Recording with Size Limits

For systems that need to retain a recent rolling window of data, use `default` with age and size limits:

```bash
jcmd 12345 JFR.start name=continuous settings=default disk=true maxage=1h maxsize=512M
```

When an investigation is needed, dump the retained data:

```bash
jcmd 12345 JFR.dump name=continuous filename=C:\temp\last-hour.jfr
```

The `maxage` and `maxsize` limits keep continuous recording storage bounded. Choose values appropriate for your disk capacity and environment retention policies.

## Starting JFR at JVM Launch

If an application runs briefly, cannot be attached to in time, or has attach disabled, configure JFR on the launch command line:

```bash
java -XX:StartFlightRecording:name=startup,settings=profile,duration=2m,filename=C:\temp\startup.jfr -jar app.jar
```

This captures the startup phase as well. If you only want a long-term low-overhead recording, consider `settings=default` along with `maxage`/`maxsize` limits.

There is no need to add `-XX:+FlightRecorder`: JDK 27 marks this option as deprecated and notes that since JDK 8u40 it is no longer required to use JFR. Use `-XX:StartFlightRecording` when you need a recording from startup.

## Reading `.jfr` Files with the Command-Line Tool

JDK 27 provides the `jfr` command to inspect recordings without opening JMC.

```bash
jfr summary C:\temp\checkout-final.jfr
```

`jfr summary` displays event counts and recording size. To inspect specific events:

```bash
jfr print --categories GC --events CPULoad C:\temp\checkout-final.jfr
```

You can export JSON for downstream processing:

```bash
jfr print --json --events jdk.GarbageCollection C:\temp\checkout-final.jfr
```

`jfr view` aggregates events into predefined views; `jfr view all-views file.jfr` lists available views, while `jfr view all-events file.jfr` lists all events. For large files, filter by category/event instead of printing everything.

## Analyzing Recordings with JDK Mission Control

JMC is not part of a standard JDK installation; it must be installed separately. After opening a `.jfr` file, use its analysis views to inspect:

| Section in JMC | Data to Observe | Diagnostic Question |
|---|---|---|
| Automated Analysis | Warnings and analysis rules | Does the recording show bottleneck signs worth investigating? |
| Code / Method Profiling | CPU-consuming methods and stack traces | Which methods take the most execution time? |
| Memory / Allocation | Allocations by class and call site, live set | Which object types are allocated heavily or growing steadily? |
| Garbage Collections | GC events, pauses, heap before/after GC | Is GC correlated with latency spikes? |
| Threads | CPU sampling, thread states, thread count | Which threads run heavily, wait long, or are blocked? |
| Locks | Lock contention and wait durations | Is synchronization contention reducing throughput? |
| I/O | File and socket read/write | Where is the application waiting on I/O? |
| Environment | CPU, memory, OS, and other processes | Is the environment experiencing competing load or resource limits? |

JMC helps narrow down hypotheses; it does not prove causality by itself. For instance, a method with many CPU samples is a candidate for review; you must determine the workload, call frequency, and real impact before optimizing.

## A Reproducible Diagnostic Workflow

A practical workflow should start with a specific question and then gather data under identical, repeatable conditions.

### Step 1: Describe the Symptom and Hypothesis

Examples:

- p99 latency increases when load reaches 500 requests/second.
- CPU rises without a corresponding increase in throughput.
- Post-GC heap grows across consecutive cycles.
- Many thread pool threads wait on the same lock.
- Database read or HTTP call durations increase.

Record start/end timestamps, affected endpoints or jobs, error rates, and load conditions. Avoid vague descriptions such as "the app is slow" without thresholds or reproduction criteria.

### Step 2: Verify the Process and Configuration

```bash
java -version
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
```

Record the JDK build, JVM flags, heap sizing, collector, command line, and uptime. When comparing two versions of an application, confirm both use the same JDK, configuration, and allocated resources.

### Step 3: Record a Baseline and Reproduce the Workload

Define the workload before running:

- Same dataset, data size, and initial cache state.
- Same request mix, read/write ratio, concurrency, and request rate.
- Same warmup and measurement durations.
- Same JDK build, JVM flags, heap, GC, and container CPU/memory limits.
- Minimize background processes and competing load; document any that cannot be eliminated.

Create a baseline run using the current version. Save the command line, configuration, logs, JFR recording, and key metrics.

### Step 4: Warm Up Before Taking Measurements

The JVM performs JIT compilation, class loading, profile collection, and cache warming over time. Results captured right after process startup may reflect startup and compilation rather than steady state.

For long-running service workloads, run the same kind of load during a warmup phase before starting measurements. Exclude the warmup period from steady-state metrics. If the goal is to measure startup or cold start, isolate that as a separate experiment and keep identical conditions across all runs.

### Step 5: Record JFR During the Measurement Window

After warmup, start a fixed-duration recording—for example, two minutes with `profile.jfc`. Sustain the workload throughout this window, then stop it or let it finish automatically. Use JMC to locate hot methods, allocations, GC, locks, or I/O tied to the symptom.

For continuous monitoring in production, use `default.jfc` with age/size limits. When an incident occurs, dump the recording covering that timeframe. Do not leave heavy profiling events enabled continuously without justification.

### Step 6: Repeat and Compare

Run multiple independent trials under the same conditions. Starting with 5 measurement runs per version is a practical rule of thumb, increasing the count if results vary widely. Where possible, interleave baseline and candidate runs to reduce effects from CPU temperature, background load, or environmental drift over time.

Report the median, dispersion, and relevant percentiles. For API latency, typically track p50, p95, p99, and error rate; for throughput, report requests/second alongside CPU and memory usage. Do not report only the mean if tail latency is what users experience.

### Step 7: Change One Variable and Re-Verify

If you change algorithms, heap size, GC flags, and thread pools all at once, it is hard to know which factor caused the difference. Change one targeted group of variables, document the configuration, and re-run the same procedure. After confirming performance, verify correctness and behavior under production-like load.

## Using JMH for Microbenchmarks

JFR observes real applications under load; JMH is designed to build and run benchmarks for small Java code snippets. Do not use a hand-written `for` loop with a single timing run as a microbenchmark conclusion: results can be skewed by JIT optimizations, dead-code elimination, constant folding, allocation effects, and harness overhead.

Example benchmark with warmup, measurement, and forks:

```java
import java.util.stream.IntStream;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(3)
public class SumBenchmark {
    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, 100_000).toArray();
    }

    @Benchmark
    public long sum() {
        long result = 0;
        for (int value : values) {
            result += value;
        }
        return result;
    }
}
```

In this example:

- `@Warmup` specifies 5 warmup iterations, one second each.
- `@Measurement` collects 5 measurement iterations, one second each.
- `@Fork(3)` executes the benchmark across three separate JVM forks to reduce cross-run JVM state effects.
- `@Setup(Level.Trial)` prepares data outside the measured code.
- The benchmark method returns its result so the harness observes the computed value.

These values are illustrative starting points, not optimal settings for every benchmark. Adjust duration, iteration count, forks, and state according to workload stability. OpenJDK recommends creating a standalone JMH project using the Maven archetype; running benchmarks inside an IDE has a harder-to-control environment and yields less reliable results.

JMH does not replace load tests or JFR on a running service. Use JMH to compare an isolated computation; use load tests with JFR to evaluate impact on the integrated application.

## Why a Snapshot Is Not a Benchmark

| Data | What It Shows | What Cannot Be Concluded Alone |
|---|---|---|
| One `jcmd Thread.print` | Thread states at the moment of capture | Threads are permanently blocked or in a persistent deadlock |
| One `GC.heap_info` | Heap state at the moment of capture | Heap has an upward trend or memory leak |
| One `GC.class_histogram` | Object counts/sizes by class at one instant | Allocation rate or cause of heap growth |
| One JFR recording | Events within a specific time window and workload | Every other workload will hit the same bottleneck |
| One benchmark trial | One observation from a single run | The candidate is consistently faster |

To establish trends, you need a time series of observations or multiple independent runs. A single snapshot helps form hypotheses; recordings and repeated measurements verify them.

## Controlling Overhead and Protecting Diagnostic Data

- Prefer `default.jfc` for long-term recordings; use `profile.jfc` only for short windows when additional events are required.
- Mind `jcmd` impact: `Thread.print` has medium impact; `GC.class_histogram` and `GC.heap_dump` have high impact.
- Do not run heap dumps or path-to-GC-roots during peak traffic without evaluating pause times, file size, and I/O.
- JFR recordings can contain command lines, system properties, environment variables, class names, stack traces, and file paths. Treat recordings as sensitive operational data; restrict read permissions and inspect them before sharing externally.
- **JDK 27 adds JFR In-Process Data Redaction (JEP 536):** by default, JFR redacts command-line arguments and initial values of environment variables/system properties identified as sensitive before writing them to a recording. This is best-effort protection for specific events, not a guarantee that every secret in every event or custom event is redacted.
- `-XX:FlightRecorderOptions:redact-key` filters environment variable and system property keys; `redact-argument` filters command-line arguments. Filters use case-insensitive `*` and `?` globs. Prefix the list with `+` to extend the default filters; omitting `+` replaces the default filters. The value `none` disables the corresponding filter.
- Inspect the default filters and syntax on the exact runtime with `java -XX:FlightRecorderOptions:help`. Do not disable default redaction in production merely for analysis convenience.
- Redaction does not replace access control on `.jfr` files. Inspect contents before sharing; you can use `jfr scrub` to strip events or event groups that should not be shared from a recorded file.
- Use bounded-duration and size-limited recordings. Clean up `.jfr` files once analysis is complete according to retention policies.
- Do not enable `-XX:+FlightRecorder` in new configurations; this option is deprecated and unnecessary for using JFR.

## Sample Workflow from Attach to Analysis

Complete example on JDK 27, assuming PID `12345`:

```bash
# 1. Identify the process and verify runtime
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line

# 2. Check JFR commands and options available on the target JVM
jcmd 12345 help JFR.start

# 3. Start a recording during the workload reproduction window
jcmd 12345 JFR.start name=api-investigation settings=profile duration=2m filename=C:\temp\api-investigation.jfr

# 4. Check recording status if needed
jcmd 12345 JFR.check name=api-investigation

# 5. Once written, view summary and relevant events
jfr summary C:\temp\api-investigation.jfr
jfr print --categories GC --events CPULoad C:\temp\api-investigation.jfr
```

Open `api-investigation.jfr` in JMC to review the timeline, CPU, allocations, GC, threads, locks, and I/O. Repeat the same workload across baseline and candidate; compare metrics within matching steady-state windows.

### Adding Redaction Filters on JDK 27

If your application uses organization-specific sensitive keys, add application filters while preserving the defaults:

```bash
java '-XX:FlightRecorderOptions:redact-key=+*db*password*;*service*token*,redact-argument=+*api*key*' \
     -XX:StartFlightRecording:settings=profile,filename=app.jfr \
     -jar app.jar
```

In this example, `+` retains the default patterns and appends custom patterns. Quote the entire JVM option value because `;` is both the filter delimiter and a special character in shells. Check actual options with `-XX:FlightRecorderOptions:help`, then verify the recording:

```bash
jfr print --events jdk.JVMInformation,jdk.InitialSystemProperty,jdk.InitialEnvironmentVariable app.jfr
```

Redaction applies only to the events documented by JDK 27: `redact-key` affects `jdk.InitialSystemProperty`, `jdk.InitialEnvironmentVariable`, and certain fields in `jdk.JVMInformation`; `redact-argument` affects the command line in `jdk.JVMInformation`, `java.command` in `jdk.InitialSystemProperty`, and corresponding command-line strings in `jdk.InitialEnvironmentVariable`. Other events, such as `jdk.ProcessStart` or `jdk.InitialSecurityProperty`, are not automatically redacted by these filters.

## Tool Selection Summary

| Question | Tool / Approach |
|---|---|
| Which JDK and flags is the JVM running with? | `jcmd VM.version`, `VM.command_line`, `VM.flags` |
| Which security properties are active? | `jcmd VM.security_properties` (JDK 27+) |
| Where are threads running, waiting, or blocked? | `jcmd Thread.print`, then cross-check multiple snapshots/JFR |
| What happened during a latency spike? | JFR recording over the exact workload window |
| Which methods, allocations, GC, locks, or I/O are suspect? | Open the JFR recording in JMC |
| What events and size does a recording contain? | `jfr summary`, `jfr print`, `jfr view` |
| Is a small method faster or slower? | JMH with warmup, measurement iterations, and forks |
| Is a service version better under real load? | Fixed workload, warmup, multiple runs, JFR, and latency/throughput metrics |

## References

- [The `jcmd` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — attach prerequisites, PID, diagnostic commands, JFR start/check/dump/stop, and impact.
- [Diagnostic Tools — Java SE 27 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html) — jcmd, JFR, JMC, event types, recording templates, and troubleshooting workflow.
- [Flight Recorder Configurations — Java SE 27](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html) — `default.jfc`, `profile.jfc`, and creating custom settings.
- [The `jfr` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html) — `summary`, `print`, `view`, `configure`, `metadata`, and `scrub`.
- [The `java` Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `DisableAttachMechanism`, `StartFlightRecording`, and deprecated status of `-XX:+FlightRecorder`.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `VM.security_properties` and JFR In-Process Data Redaction added in JDK 27.
- [JEP 536: JFR In-Process Data Redaction](https://openjdk.org/jeps/536) — redacting sensitive data in command-line arguments, environment variables, and system properties before writing to JFR.
- [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html) — confirmation that JFR In-Process Data Redaction is integrated in JDK 27.
- [JDK Mission Control User Guide](https://docs.oracle.com/en/java/java-components/jdk-mission-control/9/user-guide/jdk-mission-control.html) — JMC, JVM Browser, JMX Console, and JFR analysis.
- [OpenJDK JMH](https://github.com/openjdk/jmh) — purpose of JMH, setting up benchmark projects, and recommendation to run standalone for higher reliability.
