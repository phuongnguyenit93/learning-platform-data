# Evaluating Startup Time, Memory, and Single-Command Invocation Experience

A Spring Shell application can be used as a long-running REPL or as a CLI that executes a single command and exits. These two usage patterns have different performance profiles. With a REPL, startup overhead is amortized across many commands. With a single-invocation CLI, users wait for the JVM, Spring ApplicationContext, command runner, and business logic to finish on every process invocation.

When evaluating a distribution, measure three distinct areas:

- **Time:** from process invocation until results are produced and the process exits; time until Spring is ready; latency of the first command.
- **Memory:** Java heap, off-heap JVM memory, and OS-observed process memory.
- **Invocation experience:** concise syntax, consistent output, exit codes, behavior in scripts, and the wait time users actually perceive.

This lesson uses Spring Shell 3.1.6 and Spring Boot 3.1.x as the API baseline. JVM and GraalVM Native Image examples must be run on the same machine, with the same data, and under the same configuration for comparisons to be meaningful.

## 1. Identify Usage Pattern Before Benchmarking

Spring Shell supports two primary interaction modes:

- **Interactive:** the user opens a REPL and enters multiple commands within a single process.
- **Non-interactive:** a single command is passed on the command line, executes, and the process exits.

Spring Shell also provides `ScriptShellRunner` to execute script contents. These runners are driven by `ShellApplicationRunner` based on application arguments. Runners can be enabled or disabled via `spring.shell.interactive.enabled`, `spring.shell.noninteractive.enabled`, and `spring.shell.script.enabled`.

With a REPL, users pay the startup cost once and then run many commands:

~~~text
$ project-cli
shell:> project list
shell:> project show --id 101
shell:> project close --id 101
shell:> exit
~~~

With a single-command CLI, each invocation can spawn a new JVM and Spring context:

~~~text
$ java -jar project-cli.jar project list
$ java -jar project-cli.jar project show --id 101
~~~

Therefore, benchmarking `project list` inside an already running JVM does not answer the same question as benchmarking `java -jar ... project list`. Clearly state whether you are measuring new-process startup or command latency inside an already-started REPL.

## 2. Identify the Timing Milestones to Measure

Do not collapse all timings into a single "startup" number. A CLI invocation can be broken down into milestones:

~~~mermaid
flowchart LR
    A["OS creates process"] --> B["JVM initialization"]
    B --> C["Spring ApplicationContext"]
    C --> D["ShellApplicationRunner"]
    D --> E["Parse and invoke command"]
    E --> F["Write output"]
    F --> G["Close context"]
    G --> H["Process exits"]
~~~

| Milestone | Meaning | Appropriate Measurement |
|---|---|---|
| Process launch | When the OS begins running the executable | External wall clock outside the process |
| Spring started | Context has refreshed and emitted `ApplicationStartedEvent` | Spring Boot startup metric |
| Spring ready | Application runners have completed and app emits `ApplicationReadyEvent` | Spring Boot startup metric |
| First output | User sees the first output | Measured externally or via timestamps |
| Command complete | Business logic and command output have finished | Measured around the command or process |
| Process exit | Process has completely terminated | External wall clock outside the process |

For a standalone command invocation, the most important timing to users is usually **end-to-end**: from command invocation until the process exits. This figure includes JVM initialization, Spring startup, command processing, output writing, and process shutdown.

For a REPL, measure the time to open the shell separately from the execution time of subsequent commands. Do not add startup time to every command in an already active session.

## 3. Measuring End-to-End Time with External Tools

An external wall clock measures the exact experience perceived by scripts, CI, or users. You can use Hyperfine to run a command repeatedly, gather statistics, and compare multiple executables.

Example comparing an executable JAR with a native binary on Linux:

~~~bash
hyperfine --warmup 3 --runs 30 --export-json benchmark.json \
  'java -jar build/libs/project-cli.jar project list' \
  './build/native/nativeCompile/project-cli project list'
~~~

Hyperfine runs each command in a separate process. It supports warmups, multiple runs, statistical analysis, outlier detection, and JSON/CSV/Markdown export. You can use the same tool on Windows; replace the native binary path with the `.exe` built for Windows.

A simple benchmark command for the JAR alone:

~~~bash
hyperfine --warmup 3 --runs 30 \
  'java -jar build/libs/project-cli.jar project list'
~~~

### 3.1. Understanding Warmup Properly

`--warmup 3` runs the command three times before starting measured runs. This typically warms OS caches, such as disk caches for the JAR file and libraries.

However, when each benchmark iteration launches a new process, warmup **does not carry JIT state from the previous process** to the next run. Every new JVM still has to initialize and perform its own optimization passes.

Report at least two scenarios:

- **First run / cold start:** the first invocation after building, rebooting, or inside a controlled cold-cache environment.
- **Warm file cache:** subsequent invocations after the OS has already read the artifact and libraries.

Do not flush system-wide caches on shared machines just to manufacture cold-start numbers. When a cold-cache benchmark is needed, use an isolated machine or environment and document the preparation steps.

### 3.2. Run Enough Iterations and Read Statistics

A single run is insufficient to draw conclusions. Timings can vary due to:

- CPU contention from other processes.
- Disk caches and antivirus scanners.
- Garbage collection.
- JIT compilation.
- Database or network connections.
- Data loading and application cache state.

Run multiple iterations, retain raw data, and report median, dispersion, and min/max; only report p95 when the sample size is large enough for percentiles to be meaningful. When using Hyperfine, save the JSON output for recalculation instead of copying only a single summary line.

Do not run multiple benchmarks in parallel on the same machine if the goal is comparing latency. CPU, disk, and memory contention will skew results.

## 4. Measuring with OS Clocks

Built-in OS tools can be used for quick checks without installing Hyperfine.

On Linux with GNU Time:

~~~bash
/usr/bin/time -v java -jar build/libs/project-cli.jar project list
~~~

GNU Time output includes Elapsed (wall clock) time and Maximum resident set size. Peak RSS is the largest resident memory footprint the process occupied in RAM as measured by the OS.

On macOS, `time -l` can display maximum resident set size; field names and units differ from GNU Time.

On Windows PowerShell, measure wall-clock time:

~~~powershell
Measure-Command {
    & java -jar .\build\libs\project-cli.jar project list | Out-Null
}
~~~

To measure peak memory on Windows, use Windows Performance Monitor, Windows Performance Recorder, or a process tracing tool. Taking a single `Get-Process` snapshot after the command finishes does not capture the peak of a short-lived process. If writing a polling loop over `WorkingSet64`, the polling interval can miss brief spikes; document clearly that the number is a sampled peak.

## 5. Distinguishing Spring Startup from Total Process Time

Spring Boot 3.1.x provides startup metrics:

- `application.started.time`: time from application start to `ApplicationStartedEvent`.
- `application.ready.time`: time until the application emits `ApplicationReadyEvent`, after application/command-line runners have completed.

These metrics pinpoint the portion of time spent in the Spring lifecycle. In a Spring Shell application, the command runner participates in non-interactive execution. Even so, internal metrics do not replace end-to-end process measurement: they do not include all overhead from OS process creation to OS process reclamation.

If a command finishes quickly and `ApplicationContext` closes immediately after the runner, an HTTP metrics endpoint may no longer exist to scrape after the command completes. To collect metrics in that case, export them before the process exits, push to a registry, or write diagnostic results to a file/log in a benchmark profile.

Spring Boot Actuator also provides JVM metrics such as `jvm.memory.used`, `jvm.memory.committed`, `jvm.memory.max`, buffer pools, GC, and threads. Those metrics describe JVM internal state, not the entire process RSS.

## 6. Using ApplicationStartup to Find Slow Initialization Steps

Once you know the total startup time but do not yet know where Spring is spending time, enable `BufferingApplicationStartup`:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.metrics.buffering.BufferingApplicationStartup;

@SpringBootApplication
public class ProjectCliApplication {

    public static void main(String[] args) {
        SpringApplication application =
                new SpringApplication(ProjectCliApplication.class);

        application.setApplicationStartup(
                new BufferingApplicationStartup(2048));

        application.run(args);
    }
}
~~~

`ApplicationStartup` records `StartupStep` events while Spring creates the context, registers beans, and initializes them. With Actuator, you can configure the startup endpoint to view the timeline as JSON in a diagnostic environment.

Use this data to locate steps such as:

- Component scanning and bean definition processing.
- Bean creation and dependency injection.
- Auto-configuration.
- Repository or client initialization.
- Reading configuration or connecting to external systems.

This is a Spring context profiling tool. It does not fully measure JVM bootstrap, OS overhead of loading the JAR file, or total command execution time after the context is ready.

## 7. Using Java Flight Recorder to Profile the JVM

Java Flight Recorder (JFR) captures JVM events such as allocations, garbage collection, class loading, threads, and CPU usage. You can enable recording when running the JAR:

~~~bash
java \
  -XX:StartFlightRecording:filename=project-cli.jfr,dumponexit=true,settings=profile \
  -jar build/libs/project-cli.jar project list
~~~

After the process exits, view a recording summary:

~~~bash
jfr summary project-cli.jfr
~~~

You can use `jfr print` or Java Mission Control for detailed event analysis.

Spring Boot also offers `FlightRecorderApplicationStartup`, integrating Spring startup steps into JFR. This lets you correlate bean initialization timestamps with JVM allocations, GC, and class loading.

JFR and startup tracing can introduce overhead. Use them in dedicated diagnostic runs to find bottlenecks, then disable instrumentation for final benchmark runs.

## 8. Properly Understanding Memory Categories

A JVM process uses multiple memory regions:

| Memory Category | Contents |
|---|---|
| Java heap | Objects managed by the garbage collector |
| Metaspace | Class metadata |
| Code cache | Native machine code compiled by the JIT |
| Thread stacks | Per-thread stacks |
| Direct buffers | Off-heap buffers |
| Native/runtime memory | Native libraries, JVM runtime, and off-heap allocations |
| Memory-mapped files | File regions mapped into the address space |

`jvm.memory.used` only describes memory regions managed by the JVM according to the corresponding meter. It does not equal total process memory.

Process RSS or working set reflects memory pages currently resident in RAM. That number includes the heap plus numerous off-heap regions and mapped libraries. Thus:

- A small heap does not prove the process uses little RAM.
- Committed heap does not mean the entire region is resident in RAM.
- High RSS does not necessarily mean Java objects hold a lot of data.
- Native Image still has a managed heap and can use native memory.

When comparing two distributions, state clearly whether you are reporting heap used, heap committed, maximum heap, or peak RSS. Never compare a JVM heap metric against a native executable's RSS and conclude one uses less memory.

## 9. Measuring Heap and Memory Metrics with Actuator

When an application includes Spring Boot Actuator and Micrometer, JVM metrics are registered automatically. Common names include:

| Metric | Meaning |
|---|---|
| `jvm.memory.used` | Memory currently used in a JVM region |
| `jvm.memory.committed` | Memory committed by the JVM to the OS |
| `jvm.memory.max` | Maximum limit of the corresponding memory region |
| `jvm.gc.pause` | Pause duration due to garbage collection |
| `jvm.threads.live` | Number of live threads |

Metrics can be queried via the Actuator metrics endpoint in a running process, for example:

~~~text
GET /actuator/metrics/jvm.memory.used
GET /actuator/metrics/jvm.memory.committed
~~~

To inspect a specific region, use the `area` or `id` tags provided by the meter. For instance, heap and non-heap are separate regions; do not sum or compare without specifying tags.

For a single-command CLI, the process may exit before an endpoint can be queried. In that case, use one of these approaches:

- Push metrics to an external registry before the context closes.
- Write a snapshot to a log/file in a benchmark profile.
- Run the command in a process that keeps the context open for internal diagnostics, but never substitute those numbers for end-to-end one-shot measurements.
- Use JFR and OS process monitors to observe peak memory.

Do not enable Actuator or bundle exporters into production artifacts solely for one-off measurements if they alter the footprint shipped to end users.

## 10. Measuring Process Peak RSS

For a short-lived CLI, peak RSS from OS tools is a practical metric for understanding how much RAM the process actually occupies.

On Linux:

~~~bash
/usr/bin/time -v java -jar build/libs/project-cli.jar project list
~~~

Look for the `Maximum resident set size (kbytes)` line. Run the same command with the same dataset across all artifacts.

On macOS:

~~~bash
/usr/bin/time -l java -jar build/libs/project-cli.jar project list
~~~

On Windows, use Performance Monitor or Windows Performance Recorder to record process working set and private bytes throughout the run. You can observe manually via Process Explorer, though for very short commands a time-series recorder is needed to avoid missing the peak.

Measure multiple times and record the observed median/peak. If a benchmark tool only reports wall-clock time, never infer memory from runtime. Both metrics must be collected separately.

## 11. Comparing JVM and GraalVM Native Image

Spring Shell 3.1.6 supports native compilation built on Spring Framework and Spring Boot AOT. During a native build, the application context is prepared at build time and GraalVM performs reachability analysis to produce an executable.

With Gradle, the Spring Shell 3.1.6 documentation instructs using the GraalVM Native Build Tools plugin and running:

~~~bash
./gradlew nativeCompile
~~~

The native executable is generated under `build/native/nativeCompile`. With Maven and the Spring Boot parent, you can use the `native` profile as configured by the project:

~~~bash
./mvnw package -Pnative
~~~

Native Image can reduce startup time and memory footprint for some CLIs, but it is not guaranteed to outperform on every workload. Consider:

- Build time and RAM required for native compilation.
- Executable size.
- Libraries using reflection, dynamic proxies, JNI, or dynamically loaded resources.
- Reachability metadata needed for third-party libraries.
- Differences in throughput, GC, and runtime behavior.
- Maintenance overhead of per-OS/architecture build pipelines.

GraalVM performs static analysis at build time. Dynamically accessed elements that cannot be inferred at build time may require reachability metadata. Spring Shell provides some hints, yet third-party libraries may still need extra configuration.

### 11.1. Tracking Native Memory in Native Image

Native Memory Tracking (NMT) for Native Image is disabled by default and must be enabled when building the executable using `--enable-monitoring=nmt`. Once built with NMT support, you can request a report on process exit:

~~~bash
./project-cli -XX:+PrintNMTStatistics
~~~

NMT helps observe several runtime-managed native/off-heap regions. It does not replace OS peak RSS and may not track every region allocated directly by libraries through custom mechanisms.

Do not conflate native compilation time with runtime startup time. These two figures inform separate decisions: artifact release cost vs. artifact runtime experience.

## 12. Benchmarking JARs and Native Executables Fairly

Use the exact same command, inputs, configuration, and data source. Example:

~~~bash
hyperfine --warmup 3 --runs 30 \
  'java -jar build/libs/project-cli.jar project list' \
  './build/native/nativeCompile/project-cli project list'
~~~

Before comparing, verify:

1. Both artifacts run the same code version and dataset.
2. Same OS and CPU architecture.
3. JVM uses the exact JDK version and JVM flags intended for release.
4. Native executable is built with a recorded GraalVM version.
5. Identical environment variables, profiles, logging config, and database.
6. Outputs match in content and commands perform the same business work.
7. No other benchmark processes are causing contention.

Record separately:

- Size of the JAR and native executable.
- Build duration.
- End-to-end process time.
- Peak RSS.
- Heap metrics if collected.
- Exit code and output accuracy.

A native executable is tied to its target OS and architecture. Never compare a Linux binary against a JAR running on Windows and attribute the entire difference to the JVM or GraalVM.

## 13. Measuring the First-Command Experience in a REPL

For a REPL, measure two segments:

- Time from launching the executable until the first prompt is ready.
- Time from pressing Enter until the first command's output appears.

The first command may absorb lazy initialization costs, configuration loading, opening connections, or populating caches. Subsequent commands may be faster because those resources are already initialized.

A REPL benchmark scenario should record timestamps at three points:

1. When the shell displays the first prompt.
2. When the command is submitted.
3. When the command completes and output has been written.

Do not use the timing of the second command in a REPL to represent the first command. Likewise, do not use in-REPL command timings as a substitute for one-shot process latency.

If users typically run only one command, optimizing one-shot startup and output matters more than shaving a few milliseconds off the fifth command in a long REPL session.

## 14. Optimizing the Single-Command Invocation Experience

Spring Shell 3.1.6 offers the `spring.shell.noninteractive.primary-command` property for applications serving a single main purpose. When configured, other runners are disabled and `NonInteractiveShellRunner` uses the selected command as the primary command.

Example:

~~~yaml
spring:
  shell:
    noninteractive:
      primary-command: project list
~~~

Without a primary command configured, users invoke:

~~~bash
java -jar project-cli.jar project list --format json
~~~

With a primary command configured, the syntax can be shorter:

~~~bash
java -jar project-cli.jar --format json
~~~

This lets the application be packaged like a dedicated single-purpose tool. Re-verify help and options because the command name no longer appears in the invocation.

If the application needs a REPL, do not configure a primary command merely to shorten syntax. Select runners based on actual usage requirements.

## 15. Closing ApplicationContext After a Command

Spring Shell executes commands through a Spring Boot application runner. By default, `ApplicationContext` typically closes once runners finish, unless components keep the process alive—such as schedulers or non-daemon threads.

You can configure:

~~~yaml
spring:
  shell:
    context:
      close: true
~~~

This property registers a handler requesting context closure after the shell finishes its execution logic. It is not enabled by default in Spring Shell 3.1.6.

If a single-command CLI hangs and fails to exit, check for:

- `@EnableScheduling` or unnecessary schedulers.
- Active executors or thread pools.
- Connection pools or clients spawning background threads.
- Hooks or listeners holding onto resources.
- Created resources that were never closed.

Never add `System.exit(0)` to paper over an unmanaged thread. Properly close resources and verify the process exit code.

## 16. Tuning the JVM Based on Measurements

If a JAR remains the right choice, measure before changing JVM flags. Areas to examine include:

- Removing unnecessary dependencies and auto-configurations.
- Avoiding bean creation or external connections before a command needs them.
- Reducing unnecessary logging in the one-shot path.
- Using lazy initialization if shifting some cost from startup to the first command is acceptable.
- Tuning heap sizing only with measurements and target memory limits in hand.
- Inspecting GC pauses and allocations with JFR before changing collectors or flags.

Lazy initialization can speed up startup while slowing down the first invocation of a bean. For a single-command CLI, if that bean is guaranteed to be used immediately, total end-to-end time might not decrease. Measure first-command latency as well.

Do not lower `-Xmx` solely to achieve lower RSS. An undersized heap can trigger frequent GC and increase total runtime. Do not add multiple JVM flags at once, as it becomes hard to isolate which change produced the result.

## 17. Evaluating Output and Exit Codes

A fast command with awkward output still delivers a poor CLI experience. For commands invoked from scripts or CI, evaluate:

- Can it be invoked with a memorable single-line command?
- Does it ask for prompts or stdin when running non-interactively?
- Is success output stable enough for scripts to parse?
- Do diagnostics pollute `stdout`?
- Do errors return a non-zero exit code?
- Are there unexpected timeouts or retries?
- Does the command exit the process promptly?

A practical convention:

- `stdout`: primary results, as text or JSON.
- `stderr`: diagnostics, warnings, and error messages.
- Exit code `0`: command succeeded.
- Non-zero exit code: command failed or input was invalid.

Script example:

~~~bash
project-cli --format json > result.json
status=$?

if [ "$status" -ne 0 ]; then
  echo "project-cli failed with code $status" >&2
  exit "$status"
fi
~~~

If a stable pipeline is needed, do not print banners or startup logs into the same stream as JSON. You can disable the banner via Spring Boot configuration:

~~~yaml
spring:
  main:
    banner-mode: "off"
~~~

Measure both execution time and output size. A command generating thousands of lines can spend more time writing to a terminal or pipe than executing business logic.

## 18. Designing a Benchmark Matrix

A useful benchmark should cover scenarios reflecting how the application is actually used:

| Scenario | JVM JAR | Native Image | Goal |
|---|---|---|---|
| `--help` | Measure | Measure | Minimum startup latency |
| Lightweight command, no network access | Measure | Measure | Startup and parser overhead |
| Command reading small dataset | Measure | Measure | Startup plus business logic |
| Command creating data | Measure | Measure | Persistence impact |
| First REPL prompt | Measure | Measure | Shell launch experience |
| Second command in REPL | Measure | Measure | Post-startup overhead |

You do not need to run every scenario if the product serves only one usage style. Choose commands representative of typical user workflows.

## 19. Recording Reproducible Results

Maintain a table recording results for each release:

| Field | Value to Record |
|---|---|
| Commit / version | Artifact source revision |
| Spring Shell / Spring Boot | Dependency versions |
| JDK / GraalVM | Runtime and compiler |
| OS / architecture | Operating system, CPU architecture |
| Artifact | JAR or native executable |
| Artifact size | File size |
| Command | Command and options benchmarked |
| Cache condition | Cold or warm |
| Runs | Number of measurements |
| Median / p95 | Process execution time |
| Peak RSS | Peak process memory |
| JVM heap | Used / committed / max if collected |
| Exit code | Execution result |
| Output check | Whether output is accurate and stable |

Do not publish benchmark numbers from one machine as a universal guarantee. Use them as a baseline for the exact same build and runtime environment. If the JDK, GraalVM, CPU, OS, or dependencies change, establish a new baseline.

## 20. End-to-End Benchmarking Workflow

You can follow this workflow for each release:

1. Build the release JAR and native executable if supported by the project.
2. Record commit, dependency versions, OS, CPU, and RAM.
3. Choose a representative command with identical inputs and datasets across all artifacts.
4. Verify output and exit code before measuring performance.
5. Run one isolated warm check to confirm the environment and caches.
6. Measure cold-start and warm-file-cache separately as two groups.
7. Use Hyperfine to run repeated iterations and export JSON.
8. Measure peak RSS using OS tools.
9. Use Actuator, `ApplicationStartup`, or JFR in a separate diagnostic run to find bottlenecks.
10. Disable diagnostic instrumentation and re-run the final benchmark.
11. Compare median, dispersion, peak RSS, artifact size, and invocation experience.
12. Archive results to compare against the next release.

When numbers look anomalous, do not rush to tweak flags. First verify caches, background processes, datasets, network conditions, logs, and whether dependencies initialize identically.

## 21. Common Evaluation Mistakes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Measuring only the `Started ... in ...` log line | Omits OS process overhead and shutdown time | Measure end-to-end externally |
| Using the second REPL command to represent one-shot runs | Skips JVM and Spring startup | Measure a fresh process for each invocation |
| Comparing JAR heap against native RSS | Metrics have different scopes | Compare matching metric types |
| Running only once | Skewed by caches and machine load | Repeat multiple runs and report statistics |
| Using warmup and calling it cold start | Warmup heats caches | Report cold and warm separately |
| Using `Thread.sleep` to time a command | Fixed sleep does not reflect completion | Record timestamps or wait for completion |
| Lowering `-Xmx` immediately to reduce RAM | Can increase GC and slow down commands | Inspect heap, GC, and RSS first |
| Comparing native build time with JAR startup | Build time and runtime are separate phases | Record build and runtime costs separately |
| Enabling JFR in all benchmark runs | Instrumentation can add overhead | Use JFR in separate diagnostic runs |
| Ignoring exit codes | Command may print output yet still fail | Verify both output and exit status |
| Letting startup logs leak into JSON | Scripts cannot parse output | Separate `stdout`/`stderr` and disable banner when needed |
| Ignoring OS/architecture | Native binaries are platform-dependent | Compare on the same platform |

## 22. Practice Exercise: Benchmarking a Project CLI Command

Suppose the application has a `project list` command that returns a list of projects and supports JSON output.

Steps:

1. Build the release executable JAR.
2. Build the native executable if GraalVM is available in the environment.
3. Run the same command with the same dataset on both artifacts.
4. Verify valid JSON output and exit code `0`.
5. Run Hyperfine with warmup and at least 30 runs.
6. Export JSON data to archive the results.
7. Measure peak RSS separately with OS tools.
8. Enable `BufferingApplicationStartup` or JFR to inspect slow initialization steps.
9. Disable instrumentation and re-measure.
10. Try configuring `spring.shell.noninteractive.primary-command` if the CLI serves only one command.
11. Confirm `stdout` contains only JSON and diagnostics go to `stderr`.
12. Compare time, memory, artifact size, and syntax ergonomics.

Record results in the table:

| Metric | JAR | Native | Notes |
|---|---:|---:|---|
| Artifact size |  |  |  |
| Cold process time |  |  |  |
| Warm process time |  |  |  |
| Median |  |  |  |
| p95 (if sample size allows) |  |  |  |
| Peak RSS |  |  |  |
| Exit code |  |  |  |
| Valid output |  |  |  |

Do not fill in estimated figures. Only record results measured in the actual benchmarked environment.

## 23. Pre-Release Checklist

- [ ] Determined whether users run REPL, non-interactive, or scripts.
- [ ] Measured end-to-end process time for single-command invocations.
- [ ] Measured startup and first command separately for REPL mode.
- [ ] Distinguished `application.started.time` from `application.ready.time`.
- [ ] Measured heap and peak RSS as two distinct metric types.
- [ ] Recorded JDK, GraalVM, OS, and architecture.
- [ ] Benchmarked across multiple runs with clear cache conditions.
- [ ] Verified output and exit codes.
- [ ] Verified `stdout`/`stderr` separation for scripts.
- [ ] Tested primary-command syntax if the product has only one command.
- [ ] Verified that the process exits upon completion.
- [ ] Disabled diagnostic instrumentation in final benchmark runs.
- [ ] Saved results for comparison with future releases.

## 24. Conclusion

Evaluating a Spring Shell application requires looking at how users actually run it. For a REPL, you need the time to open the shell and the latency of the first command. For a single-command CLI, you must measure the full process lifecycle from OS launch to process exit.

Use Hyperfine or OS timers to measure end-to-end time; use `application.started.time`, `application.ready.time`, `ApplicationStartup`, and JFR to diagnose bottlenecks inside Spring/the JVM; use peak RSS to evaluate process memory and Actuator to inspect heap metrics. When comparing a JAR with Native Image, hold the command, data, OS, and configuration constant, and keep build costs separate from runtime performance.

A solid distribution starts up fast enough for its workload, stays within memory limits, offers ergonomic invocation syntax, produces consistent output, and provides reliable exit codes for scripts. Draw conclusions only after repeated measurements in an environment representative of end users.

## References

- [Spring Shell 3.1.6 Reference: Building and Native Support](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Shell 3.1.6 Reference: Single Command and Context Close](https://docs.spring.io/spring-shell/docs/3.1.6/docs/index.html)
- [Spring Boot 3.1 Reference: Application Startup Tracking](https://docs.spring.io/spring-boot/docs/3.1.x/reference/html/features.html)
- [Spring Boot 3.1 Reference: Actuator Metrics](https://docs.spring.io/spring-boot/docs/3.1.x/reference/html/actuator.html)
- [Spring Boot 3.1 Actuator API: Metrics and Startup](https://docs.spring.io/spring-boot/docs/3.1.x/actuator-api/htmlsingle/)
- [Oracle JDK 21: The java Command and Flight Recording Options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html)
- [GraalVM Native Image: Overview and Reachability Metadata](https://www.graalvm.org/latest/reference-manual/native-image/)
- [GraalVM Native Image: Memory Management](https://www.graalvm.org/reference-manual/native-image/MemoryManagement/)
- [GraalVM Native Image: Native Memory Tracking](https://www.graalvm.org/latest/reference-manual/native-image/debugging-and-diagnostics/NMT/)
- [Hyperfine: Command-line Benchmarking Tool](https://github.com/sharkdp/hyperfine)
