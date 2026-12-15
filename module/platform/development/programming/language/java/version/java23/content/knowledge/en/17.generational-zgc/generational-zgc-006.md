# Selecting ZGC with `-XX:+UseZGC` on Supported JDKs

## Objectives

After this lesson, you will be able to:

- Explicitly select ZGC when launching the JVM using `-XX:+UseZGC`.
- Understand JDK 27's default collector when no GC option is specified.
- Distinguish the milestones when Generational ZGC was introduced, became default, and had its non-generational mode removed.
- Avoid using `-XX:+ZGenerational` or `-XX:-ZGenerational` as current configuration.
- Verify the active collector and effective JVM flags using `jcmd`.
- Enable Unified GC Logging to confirm the collector at startup and monitor collection activity.
- Choose a collector based on latency goals, throughput, CPU, memory, and benchmark results.

## Status of ZGC in Current JDKs

ZGC is HotSpot's low-latency garbage collector. Most expensive work such as marking live objects and relocating objects is performed concurrently with application threads. This design aims for short pauses, in exchange for GC CPU consumption and potential throughput reduction compared to some other collectors.

On JDK 27, **G1 is the default collector in all environments** if the application does not specify another collector. This change was completed via JEP 523: before JDK 27, HotSpot could select Serial GC in certain resource-constrained environments; starting in JDK 27, G1 is chosen by default consistently.

To use ZGC, select it explicitly with:

```bash
-XX:+UseZGC
```

The JVM does not automatically choose ZGC merely because an application has a large heap or requires low latency. Without another collector selection option, JDK 27 uses G1.

## Explicitly Selecting the Collector at Launch

Example of launching an application with ZGC:

```bash
java -XX:+UseZGC -Xms2g -Xmx6g -jar application.jar
```

Meaning of the options:

- `-XX:+UseZGC`: instructs HotSpot to use ZGC.
- `-Xms2g`: sets the initial heap to 2 GB.
- `-Xmx6g`: sets the maximum heap limit to 6 GB.
- `-jar application.jar`: runs the application from a JAR file.

The heap values are examples only. Choose the heap size based on the live set, allocation rate, container or host memory limits, and headroom required while GC runs concurrently. ZGC does not automatically make an application use less memory; if the application keeps a large live set, the heap must still be large enough to hold that data.

If no collector is specified:

```bash
java -Xms2g -Xmx6g -jar application.jar
```

On JDK 27, HotSpot selects G1 by default. Both commands can run the same application but use different collectors, so performance must be measured in a production-like environment before deciding.

Do not pass multiple collector selection flags simultaneously, such as `-XX:+UseZGC` and `-XX:+UseG1GC`. Choose one collector explicitly to avoid conflicting configuration and make runtime behavior easy to verify.

## History of Generational ZGC and Removed Flags

Generational ZGC is the ZGC mode that divides the heap into a young generation and an old generation. This mode leverages the hypothesis that many allocated objects become garbage early, while a smaller subset persists long term.

| Version | Change | How to Understand in Configuration |
|---|---|---|
| JDK 21 | JEP 439 introduced Generational ZGC. | ZGC could be selected and generational mode enabled via the option from that period. |
| JDK 23 | JEP 474 made Generational ZGC the default mode when ZGC is selected; non-generational mode was deprecated for removal. | Only ZGC needs to be selected; generational mode is already the default. |
| JDK 24 | JEP 490 removed non-generational mode and the `ZGenerational` option. | There is no longer a non-generational ZGC mode to switch to. |
| JDK 27 | ZGC only has Generational ZGC. | Use `-XX:+UseZGC`; do not add the `ZGenerational` flag. |

The following flags belong to the transition period and are no longer valid configuration for current ZGC:

```text
-XX:+ZGenerational
-XX:-ZGenerational
```

Do not include them in new launch scripts. Starting in JDK 24, non-generational mode was removed; `-XX:+UseZGC` is the required option to select the collector.

## When Should You Consider ZGC?

Oracle describes ZGC as a low-latency collector, with very short pauses that have low dependence on heap size. That makes ZGC worth considering for systems where response time is a high priority, such as:

- APIs or interactive services needing tight control over p95/p99 latency.
- Systems processing large datasets with large heaps that require limiting pauses.
- Services with high allocation loads where long pauses affect deadlines or user experience.

ZGC is not the optimal choice for every workload. Because it performs much of its work concurrently, it requires CPU and memory bandwidth. A workload prioritizing maximum throughput may be better suited to Parallel GC or G1; typical workloads should start with default G1 and measure before switching collectors.

| Primary Priority | Starting Point for Evaluation |
|---|---|
| Default collector, balancing throughput and latency | G1 on JDK 27. |
| Latency is critical, low pauses needed | ZGC via `-XX:+UseZGC`. |
| Throughput is the main priority, longer pauses acceptable | Evaluate Parallel GC with `-XX:+UseParallelGC`. |
| Small application or special environment suited to a simple collector | Can benchmark Serial GC with `-XX:+UseSerialGC`. |

These are starting points for benchmarking, not rules for choosing a collector based solely on heap size. Measure on your actual workload, since live set, allocation rate, CPU, memory limits, and request characteristics all influence the outcome.

## Verifying the Running Collector with `jcmd`

Reading intended settings from a config file or manifest is not enough to prove which collector the JVM is using. Inspect the actual running process.

### 1. Find the PID of the Java Process

```bash
jcmd -l
```

This command lists JVM processes visible to `jcmd` along with their main class and launch information.

### 2. Inspect the JVM Command Line

```bash
jcmd <pid> VM.command_line
```

This command prints the command line used to launch the process. Check whether `-XX:+UseZGC` is present. This serves as evidence of launch arguments, though when confirming current state you should still inspect the flag values inside the JVM.

### 3. Inspect Current Flag Values

```bash
jcmd <pid> VM.flags -all
```

`VM.flags -all` prints flags supported by the VM along with their current values. You can filter collector selection flags to verify:

```bash
jcmd <pid> VM.flags -all | findstr /i "UseZGC UseG1GC UseParallelGC UseSerialGC"
```

On Windows, `findstr` filters the output. On Linux or macOS, `grep` can be used:

```bash
jcmd <pid> VM.flags -all | grep -E "UseZGC|UseG1GC|UseParallelGC|UseSerialGC"
```

When ZGC is selected, `UseZGC` must have the value `true`. When G1 is selected, `UseG1GC` must have the value `true`. Read both the command line and flag values to distinguish options passed by operators from the actual state of the JVM.

`jcmd` must run on the same host or process namespace that can see the JVM, with an effective user/group matching the target process. Inside containers, the PID seen from the host and the PID inside the container may differ; if the process is not visible, run the tool inside the exact container or namespace.

## Confirming the Collector via Unified GC Logging

Logging can be enabled right at startup to identify the collector and track collection cycles.

Basic logging:

```bash
java -XX:+UseZGC -Xlog:gc -jar application.jar
```

More detailed logging, including GC tags:

```bash
java -XX:+UseZGC -Xlog:gc* -jar application.jar
```

When the JVM starts, the GC log includes a line announcing the collector in use, such as `Using The Z Garbage Collector`. If the log shows G1, inspect the command line, environment variables like `JAVA_TOOL_OPTIONS`, launch scripts, and container or application server configurations.

### Writing Logs to Files and Rotation

In long-running environments, write logs to files and configure rotation:

```bash
java -XX:+UseZGC \
  -Xlog:gc*=info,safepoint=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=10M \
  -jar application.jar
```

Explanation:

- `gc*=info`: logs entries whose tags start with `gc` at the `info` level.
- `safepoint=info`: logs safepoint information to cross-reference synchronization durations.
- `file=gc.log`: writes logs to a file.
- `time,uptime,level,tags`: adds wall-clock time, uptime, log level, and tags to each line.
- `filecount=5,filesize=10M`: keeps up to five rotated files with a target size of around 10 MB per file.

If more detail is needed during investigation, you can raise the log level of the relevant tag to `debug` or `trace`. Do not leave overly verbose logging enabled continuously in production without evaluating log volume and overhead.

### Reading Logs to Confirm and Diagnose

When reading logs, pay attention to:

1. Startup lines indicating the selected collector.
2. `GC(...)` events showing the timing, cause, and outcome of collection cycles.
3. `Pause ...` phases showing the duration application threads were stopped at synchronization points.
4. `Concurrent ...` phases showing the duration GC worked while the application kept running.
5. Heap before/after and heap utilization to assess memory reclamation effectiveness.
6. Safepoint logs to distinguish time spent waiting for threads to reach a safepoint from time executing the safepoint operation.

Do not add concurrent time into pause time. A GC cycle can take longer while the application continues making progress. Also do not conclude that a collector is performing well from a single log line; correlate with p95/p99 latency, throughput, CPU, allocation rate, and heap headroom.

## Unified Logging Replaces Legacy GC Logging Flags

Current JDKs use JVM Unified Logging via `-Xlog`. When writing new configurations, prefer:

```bash
-Xlog:gc
-Xlog:gc*
-Xlog:gc*,safepoint
```

Do not build new configurations around legacy logging options such as `-Xloggc`, `-verbose:gc`, or `-XX:+PrintGCDetails`. `-Xloggc` is deprecated and replaced by Unified Logging syntax; legacy GC logging flags have corresponding mappings in the JDK 27 `java` command documentation.

You can view supported syntax and tags in the JVM using:

```bash
java -Xlog:help
```

This is useful when choosing specific tags and levels for the exact JDK build being deployed.

## Safe Rollout Process

When migrating an application from G1 to ZGC, follow these steps:

1. Record the JDK, command line, current collector, heap sizing, and CPU/memory limits.
2. Measure a baseline with G1: throughput, p95/p99 latency, GC pauses, CPU, committed heap, and allocation stalls.
3. Add `-XX:+UseZGC` in a test environment; keep the workload, resource limits, and unrelated configurations identical for a fair comparison.
4. Enable `-Xlog:gc*` during evaluation and confirm startup logs show ZGC.
5. Run `jcmd <pid> VM.flags -all` to confirm `UseZGC` is `true`.
6. Run a representative load long enough, covering both startup and peak load.
7. Compare latency, throughput, CPU, and memory; do not compare only pause times.
8. Roll out broadly only after results meet SLOs and environment resource limits.

If ZGC lowers pauses but raises CPU to the point that throughput or infrastructure cost misses targets, re-evaluate heap, allocation rate, live set, and collector choice. No collector is best for all workloads.

## Common Mistakes

- **Thinking ZGC is chosen automatically for large heaps:** on JDK 27, G1 is the default; `-XX:+UseZGC` must be passed to select ZGC.
- **Checking only configuration files:** environment variables, scripts, containers, or application servers may append other options. Inspect the running JVM with `jcmd`.
- **Looking only at the command line:** `VM.command_line` shows startup arguments; `VM.flags -all` confirms the actual active flag values.
- **Using `-XX:+ZGenerational` on new JDKs:** the option was removed in JDK 24. Current ZGC only has generational mode.
- **Assuming G1 no longer exists when using ZGC:** G1 remains the default collector and remains supported; `-XX:+UseZGC` only selects ZGC for the configured process.
- **Confusing pause time with total GC time:** concurrent phases are not application stop time, yet they still consume CPU and memory bandwidth.
- **Using legacy logging flags:** prefer Unified Logging via `-Xlog` over `-Xloggc` and older PrintGC flags.
- **Evaluating only by pauses:** measure end-to-end latency, throughput, CPU, live set, allocation rate, and heap headroom.
- **Not checking the exact process inside containers:** PIDs and permissions can differ between host and container; run `jcmd` inside the proper environment.

## Conclusion

On JDK 27, G1 is the default collector if an application does not specify a GC algorithm. To select ZGC, pass `-XX:+UseZGC` explicitly. Starting in JDK 24, ZGC only has generational mode, so `-XX:+ZGenerational` and `-XX:-ZGenerational` are neither needed nor allowed. Verify the running process with `jcmd <pid> VM.command_line` and `jcmd <pid> VM.flags -all`, then use Unified Logging (`-Xlog:gc*`) to confirm the collector and monitor actual behavior. Choosing ZGC should be guided by latency requirements and controlled benchmarks, because low pauses come with CPU and memory costs and can impact throughput.

## References

- [Oracle Java SE 27 — Available Collectors](https://docs.oracle.com/en/java/javase/27/gctuning/available-collectors.html) — G1 as default, selecting ZGC with `-XX:+UseZGC`, and collector selection guidelines.
- [Oracle Java SE 27 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — ZGC characteristics, heap sizing, and current options.
- [Oracle Java SE 27 — The java Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC`, GC options, and Unified Logging syntax.
- [Oracle Java SE 27 — The jcmd Command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — `VM.command_line`, `VM.flags -all`, `VM.log`, and sending diagnostic commands to a running JVM.
- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — introduces Generational ZGC in JDK 21.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — sets Generational ZGC as the default mode when ZGC is selected in JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — removes non-generational mode and the `ZGenerational` option in JDK 24.
- [JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — selects G1 as the default collector across all environments starting in JDK 27.
- [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — runtime and GC changes in JDK 27.