# Unified Logging and Tag Selection for Class Loading, GC, and Safepoints

Unified Logging is HotSpot's unified logging system introduced in JDK 9. Instead of combining separate logging flags for each subsystem, operators can select log groups using tags, set detail levels, choose output destinations, add decorators, and configure rotation through the `-Xlog` syntax. This is especially useful when investigating class loading, garbage collection, and safepoints because these three activity groups often need to be placed on the same timeline.

Log quality depends on choosing the right tag set and level. `class+load=info` lets you observe loaded classes; `class+unload=info` indicates unloaded classes; `gc*=info` collects the GC log group; `gc+heap=debug` adds heap details; `safepoint=info` records JVM entries into safepoints. When more detail is needed, you can raise the level selectively rather than enabling all logs at trace level.

This lesson explains the structure of Unified Logging syntax, the meaning of tags and levels, how to design configurations for class loading, GC, and safepoints, how to write logs to files with rotation, how to change configurations while the JVM is running, and how to read logs without introducing unnecessary noise or overhead.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the role of Unified Logging in HotSpot starting from JDK 9.
2. Read and construct selectors using tag sets, wildcards, and levels.
3. Distinguish between error, warning, info, debug, trace, and off levels.
4. Select tags for class load, class unload, and class-related activities.
5. Select tags for GC events, heap, phases, and ergonomics.
6. Enable safepoint logging and understand the limits of the recorded information.
7. Choose decorators to correlate logs with timelines and processes/threads.
8. Write logs to stdout, stderr, or files with rotation.
9. Modify or inspect logging configuration using supported runtime tools.
10. Read logs to distinguish class loading, GC pauses, and safepoint delays.
11. Avoid enabling overly verbose logging for prolonged periods.
12. Design reproducible, production-appropriate diagnostic configurations.

## 1. What Is Unified Logging?

### 1.1. A Unified Logging System

Unified Logging consolidates log configuration across multiple HotSpot components into a single interface. A configuration can specify:

- **What:** log group to collect, identified by a tag selector.
- **Level:** message verbosity level.
- **Output:** destination such as stdout, stderr, or a file.
- **Decorators:** metadata attached to each log line.
- **Output options:** options for the output destination, such as file rotation.

Configuration is usually passed via the `-Xlog` JVM option at startup. On some runtimes, configuration can be changed while the process is running using a diagnostic command; capability and syntax must be verified on the target JVM.

### 1.2. Version Scope

Unified Logging was introduced in HotSpot in JDK 9. The `-Xlog` examples in this lesson apply to JDK 9 and later, though tag sets, messages, support levels, and detailed behavior may change across versions or vendor builds.

For JDK 8, legacy logging flags such as `-verbose:class` and `-XX:+PrintGCDetails` are typically used. Do not copy `-Xlog` syntax verbatim to JDK 8.

### 1.3. Unified Logging Is Not Application Logging

Unified Logging records information from the JVM and runtime subsystems. It does not automatically log:

- Application request IDs.
- Business events.
- Request/response payloads.
- Business logs produced by frameworks/applications.
- Full distributed tracing spans/traces.

To correlate JVM logs with requests, synchronized timestamps and appropriate application observability are required. Do not assume every JVM log line contains a correlation ID.

### 1.4. Why Are Class Loading, GC, and Safepoints Important?

These three groups help explain distinct runtime issues:

- Class loading: where classes are found and loaded from, whether class load/unload grows abnormally, and whether startup or redeploy consumes time.
- GC: when collections occur, how long pauses last, what heap looks like before/after, and which phases consume time.
- Safepoints: how the JVM asks threads to stop for VM operations, and whether time-to-safepoint or time-at-safepoint is abnormal.

When recorded on the same timeline, you can check whether class loading or GC coincides with startup/latency spikes, and whether pauses stem from safepoint coordination or actual GC work.

## 2. Structure of `-Xlog` Syntax

### 2.1. General Form

General syntax:

~~~text
-Xlog[:what][:output][:decorators][:output-options]
~~~

Sections can be omitted according to JVM syntax rules. A full example:

~~~bash
-Xlog:gc*,safepoint=info:file=gc-safepoint.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

In the example:

- `gc*` selects tag sets containing the `gc` tag.
- `safepoint=info` selects safepoint at info level.
- `file=gc-safepoint.log` writes to a file.
- `time,uptime,level,tags` adds decorators.
- `filecount=5,filesize=20M` configures rotation per runtime-supported limits.

Read the syntax piece by piece. Colons separate configuration sections; commas can separate multiple selectors or decorators within the same section.

### 2.2. What Selector

The `what` section describes the tag set and level. Examples:

~~~bash
-Xlog:class+load=info
-Xlog:gc*=info
-Xlog:safepoint=debug
~~~

Multiple selectors can be specified:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info
~~~

Each selector is separated by a comma. Check shell quoting when configurations contain special characters or spaces.

### 2.3. Output

Common destinations:

- `stdout`: standard output.
- `stderr`: standard error.
- `file=path`: specified file.

Examples:

~~~bash
-Xlog:gc*:stdout
-Xlog:class+load=info:stderr
-Xlog:gc*:file=gc.log
~~~

If no output is specified, the JVM uses the default destination per Unified Logging rules. When storage control is needed, specify the destination explicitly instead of relying on defaults.

### 2.4. Decorators

Decorators add metadata to each record, such as timestamp, uptime, level, and tags:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Decorators are useful to:

- Sort and correlate logs by time.
- Distinguish logs by process/thread.
- Identify the level and tag set that emitted the message.
- Compare logs with application metrics or JFR.

### 2.5. Output Options

Output options configure how the output destination behaves. For files, common options include:

- `filecount`: number of rotated log files retained.
- `filesize`: size threshold for file rotation.
- `foldmultilines`: how multi-line records are handled if supported by the runtime.

Example:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Valid syntax and values must be confirmed against documentation for the exact JDK. Rotation does not replace your storage system's retention policy.

## 3. Tag Sets and Selectors

### 3.1. A Tag Is a Log Source Label

A log message can carry one or more tags. Tags help categorize subsystems and activity types. A tag set is a combination of tags.

Examples:

- `class+load`: logs related to class loading.
- `class+unload`: logs related to class unloading.
- `gc`: garbage collection log group.
- `gc+heap`: GC-related heap details.
- `gc+phases`: GC phase details.
- `safepoint`: logs about safepoints.

Exact tags depend on the JVM build. Examples in this lesson are common HotSpot tag sets; verify on the running runtime before building long-term configurations.

### 3.2. The Plus Sign Combines Tags

The `+` sign in a selector combines tags of a single tag set:

~~~bash
-Xlog:class+load=info
-Xlog:gc+heap=debug
-Xlog:safepoint+stats=debug
~~~

Selectors with multiple tags are typically narrower than a wildcard selector for an entire subsystem. For example, `gc+heap` focuses on heap information within the GC group rather than every log tagged with `gc`.

### 3.3. Wildcard `*`

The `*` character selects multiple tag sets matching the specified tag. Example:

~~~bash
-Xlog:gc*=info
~~~

This configuration is useful when you need the broad GC group, covering tag sets related to the `gc` tag. It usually produces more data than a specific selector such as `gc+heap=info`.

Do not confuse the wildcard with enabling every JVM log. If you want to select every tag set, the special selector `all` can be used, but carefully consider the resulting log volume.

### 3.4. Multiple Selectors in the Same Configuration

Example:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info
~~~

This configuration records class load/unload, the GC group, and safepoints at info level. You can send all of them to the same file via the output section:

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags
~~~

When log volume is high, splitting files by purpose can simplify analysis and retention.

### 3.5. Overlapping Selectors and Multiple Configurations

A JVM can receive multiple `-Xlog` configurations. Selectors can supplement or override settings according to Unified Logging rules. To avoid surprises, do not combine overlapping selectors without understanding precedence.

When there are multiple configuration sources (startup script, environment, container args), inspect the JVM command line and actual logging configuration. On supported runtimes, use `jcmd <pid> VM.log list` to view active output configurations.

## 4. Levels and Verbosity

### 4.1. Common Levels

Unified Logging levels, from least to most verbose:

| Level | General Meaning | Usage |
|---|---|---|
| `off` | Disable selector | Suppress logs matching selector |
| `error` | Error | Error events needing attention |
| `warning` | Warning | Unusual or notable conditions |
| `info` | Operational info | Commonly used baseline |
| `debug` | Diagnostic detail | Targeted investigation |
| `trace` | Very detailed | Short, controlled investigation |
| `develop` | Development info | May only exist in special/non-product builds |

Available levels and content per level depend on the build. In production, typically start at `info` and increase detail for specific selectors under investigation.

### 4.2. Level Is a Verbosity Threshold

If a selector is set to `debug`, the JVM records messages matching that selector at `debug` level and below per Unified Logging level rules. More detailed levels generally produce more output.

Avoid setting `all=trace` across production for extended periods. It can generate massive log volume, increase I/O, and hinder storage/analysis.

### 4.3. Using Different Levels per Subsystem

Example:

~~~bash
-Xlog:class+load=info,gc*=info,gc+heap=debug,safepoint=info
~~~

Here class load and the GC group are at `info`, heap details are at `debug`, and safepoints are at `info`. When deeper heap behavior investigation is needed, you can raise `gc+heap` alone without raising the level for all logging.

### 4.4. Raising Levels Selectively

A sensible workflow:

1. Start with narrow selectors at `info`.
2. Identify which question the logs cannot yet answer.
3. Raise the level for that exact tag set.
4. Collect for a sufficiently short interval.
5. Inspect output and lower/disable detailed logging after the investigation.

This approach reduces noise and overhead compared to enabling `trace` across the entire JVM.

## 5. Selecting Tags for Class Loading

### 5.1. `class+load`

Common selector:

~~~bash
-Xlog:class+load=info
~~~

Class loading logs can show loaded classes, class loaders, and class sources depending on level/runtime. Useful when investigating:

- Slow startup caused by class loading.
- Incorrect dependencies or classpath.
- Classes loaded from unexpected JARs/paths.
- Plugin/module loading.
- Class loader differences between deployments.
- Growing class counts during operation.

Field details and formats can differ between JDKs. Do not assume every class load record always includes full class loader/source info at every level.

### 5.2. `class+unload`

Selector:

~~~bash
-Xlog:class+unload=info
~~~

Class unloading indicates that class metadata is reclaimed when a class loader becomes eligible and the JVM performs unloading. This is useful information when investigating Metaspace or plugin/redeploy lifecycles.

Not seeing class unload logs does not automatically prove a memory leak. Class unloading depends on class loader reachability, collector, collection conditions, and runtime configuration.

### 5.3. Class Loading and Class Loader Lifecycle

Classes are loaded by a specific class loader. If an application creates a new class loader for plugins/redeploys while references to old loaders remain, classes and metadata may not be unloaded.

Combine:

- `class+load` and `class+unload` logs.
- Class loader statistics if supported by the runtime.
- Metaspace/GC metrics.
- Heap dumps and path to GC roots when needed.

Load/unload logs show events; a heap dump is what finds the objects/references retaining the loader.

### 5.4. Class Loading Can Generate Large Log Volume

Large applications can load thousands of classes during startup or framework scanning. Leaving class load logging at `info` for long periods can create large files.

Consider:

- Enabling only during the startup window.
- Using a separate file.
- Configuring rotation.
- Collecting once in staging to estimate volume.
- Disabling or reducing logs after confirming classpath/dependencies.

### 5.5. Startup Class Loading Log Example

~~~bash
java -Xlog:class+load=info,class+unload=info:file=class-loading.log:time,uptime,level,tags -jar app.jar
~~~

Once the application stabilizes, you can examine class loads by source and timing. If deeper analysis is needed, verify specific tags/levels on the exact JDK before raising to `debug`/`trace`.

## 6. Selecting Tags for Garbage Collection

### 6.1. `gc*`

Broad selector:

~~~bash
-Xlog:gc*=info
~~~

It collects multiple GC-related log groups. Useful as a baseline when observing:

- Collection start/end.
- Collector type or collection type.
- Pause duration.
- Heap occupancy.
- Concurrent cycles.
- Phase details to the extent allowed by the level.

Wildcards can produce more data than specific selectors; choose an appropriate output file and rotation.

### 6.2. `gc+heap`

Selector:

~~~bash
-Xlog:gc+heap=debug
~~~

Provides heap-related details such as occupancy/capacity before or after collection depending on collector and build.

Use when you need to see how the heap changes after GC, without confusing heap used with exact live object count. Uncollected garbage or how a collector reports regions/pools can affect interpretation.

### 6.3. `gc+phases`

Selector:

~~~bash
-Xlog:gc+phases=debug
~~~

Useful for viewing durations or activity of GC phases. Can be used to determine whether pauses are spent mainly in evacuation, marking-related phases, reference processing, or other phases depending on the collector.

Phase names and output structure differ across Serial, Parallel, G1, ZGC, Shenandoah, and versions. Do not apply G1 log reading rules to a different collector.

### 6.4. `gc+ergo`

Selector:

~~~bash
-Xlog:gc+ergo=debug
~~~

Can provide information about GC ergonomic decisions, such as reasons for configuration choices or sizing/adjustment behavior. Useful when you need to understand how the JVM decides collection sizing/strategies.

Detailed messages depend on collector/JDK. Use a higher level for a short investigation window if `info` is insufficient.

### 6.5. `gc+ref` and `gc+metaspace`

Some specialized tag sets can be helpful:

~~~bash
-Xlog:gc+ref=debug
-Xlog:gc+metaspace=info
~~~

- `gc+ref` helps observe reference processing if the runtime provides this tag set.
- `gc+metaspace` helps observe Metaspace-related info in builds with the matching tag.

Do not assume every tag set exists on every JDK. Verify valid selectors and output before adding them to runbooks.

### 6.6. Production Baseline GC Logging Example

~~~bash
-Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

This configuration produces GC logs at `info` level, adds timestamp/uptime/level/tags, and bounds file count/size via rotation. Adjust path, capacity, and retention for your environment.

## 7. Selecting Tags for Safepoints

### 7.1. `safepoint`

Basic selector:

~~~bash
-Xlog:safepoint=info
~~~

A safepoint is a state in which relevant threads have reached a safe point for the JVM to perform certain VM operations. Some operations require stopping application threads for a duration.

Safepoint logs help identify when the JVM enters safepoints along with duration/operation metadata provided by the runtime.

### 7.2. Safepoint Does Not Equal GC

GC may require safepoints, but not every safepoint is a GC. Other VM operations also require threads to reach a safe state.

When you see a long safepoint, read the operation/reason in the log before blaming the collector. If the operation is not GC, tuning the heap or changing collectors may not solve the problem.

### 7.3. `safepoint+stats`

Some HotSpot builds provide a tag set for safepoint statistics, often used with a selector like:

~~~bash
-Xlog:safepoint+stats=debug
~~~

Exact tag sets and output fields depend on the build. When supported, this info can help break down time spent reaching safepoints and thread statistics. If the selector is invalid, check tag sets advertised by the runtime rather than assuming the option exists.

### 7.4. TTSP and Time-at-Safepoint

When analyzing pauses, distinguish:

- Time-to-safepoint (TTSP): time from when the JVM requests a safepoint until the required threads reach it.
- Time-at-safepoint: time spent executing the VM operation once threads are stopped.

If TTSP is high, threads may be taking long to reach a safepoint poll, experiencing scheduling delays, or impacted by native/critical regions. If time-at-safepoint is high, analyze the operation executing inside the safepoint.

Field names and granularity can vary by JDK. Do not infer a breakdown if the log only provides a total duration.

### 7.5. Safepoint Logging Example

~~~bash
-Xlog:safepoint=info:file=safepoint.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

If deeper investigation is needed, you can try stats/debug selectors after verifying support:

~~~bash
-Xlog:safepoint*=debug:file=safepoint-detail.log:time,uptime,level,tags
~~~

Wildcards can increase log volume. Use within a bounded investigation window.

## 8. Decorators and Reading Individual Log Lines

### 8.1. Common Decorators

| Decorator | Meaning |
|---|---|
| `time` | Calendar timestamp |
| `utctime` | UTC timestamp |
| `uptime` | Time since JVM startup, usually in seconds |
| `timemillis` | Timestamp in milliseconds |
| `uptimemillis` | Uptime in milliseconds |
| `pid` | Process ID |
| `tid` | Thread ID |
| `level` | Message level |
| `tags` | Message tag set |
| `none` | No decorators |

Useful decorators depend on the question. For correlation across processes and logs, `time` or `utctime` with `uptime` is often helpful. For logs needing thread distinction, add `tid` if provided by the runtime.

### 8.2. Example Record

Illustrative log line:

~~~text
[2026-12-05T10:15:30.123+07:00][12.345s][info][gc] GC(42) Pause Young ...
~~~

This can be interpreted as:

- Timestamp showing calendar time.
- Uptime 12.345 seconds since JVM start.
- Level `info`.
- Tag `gc`.
- Message describing a GC event/pause.

Exact format depends on decorators, JDK, and log output. The example illustrates structure only, not fixed output.

### 8.3. `time` or `utctime`?

- Use `time` if you need timestamps in the process/environment timezone.
- Use `utctime` if you need to normalize logs across multiple hosts.
- Record timezone and synchronize clocks when correlating with application logs.
- Do not compare calendar timestamps from two hosts while ignoring clock skew.

### 8.4. Uptime Is Useful for Startup

Uptime helps determine how long after JVM start an event occurred. It is useful when analyzing class loading, JIT warm-up, startup GC, and readiness.

If a process restarts, uptime resets. Combine PID/instance ID and timestamps to distinguish multiple runs.

## 9. Output, Files, and Rotation

### 9.1. `stdout` and `stderr`

Writing to stdout/stderr is suitable when the deployment environment already collects console output and manages rotation externally, such as a container logging driver.

However, large log volumes can cause backpressure or increase log ingestion costs. Check runtime container limits and log collection system capacity.

### 9.2. Writing Directly to Files

Example:

~~~bash
-Xlog:gc*=info:file=/var/log/app/gc.log:time,uptime,level,tags
~~~

The advantage is explicit control over path and file retention. The drawback is that the process needs write permissions, sufficient disk space, and appropriate rotation/collection mechanisms.

### 9.3. Size-Based Rotation

Example:

~~~bash
-Xlog:gc*=info:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Typical meaning:

- Retain up to the configured number of rotated files.
- Rotate the file when the size threshold is reached.
- Active and archived files must both be counted in the disk budget.

Verify exact runtime behavior, especially when using multiple outputs or external logging frameworks.

### 9.4. Time-Based Rotation

Unified Logging has JDK-specific output options; do not assume every build supports time-based rotation directly via `-Xlog`. If daily/hourly rotation is needed, use a log collector or appropriate OS mechanism, ensuring the JVM does not continue writing to a renamed file without a reopen mechanism.

### 9.5. Disk and Retention

Calculate storage based on:

- Log rate.
- Level/tag set.
- Retention duration.
- Rotated file count.
- Number of processes/instances.
- Startup/restart frequency.
- Centralized log collection policy.

Set alerts on disk usage and retention. Do not let GC logs or class loading logs fill the filesystem holding application data.

## 10. Practical Configurations for Class Loading, GC, and Safepoints

### 10.1. Operational Baseline: GC and Safepoints

~~~bash
-Xlog:gc*=info,safepoint=info:file=runtime-gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Suitable for observing GC and safepoints at a high-level informational level. Use as a baseline when correlating pauses with latency.

### 10.2. Investigating Class Loading/Unloading

~~~bash
-Xlog:class+load=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

Useful when investigating startup, dependency sources, plugin lifecycles, or class unloading. Enable only as needed if log volume is high.

### 10.3. Investigating Heap and GC Phases

~~~bash
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug:file=gc-detail.log:time,uptime,level,tags:filecount=5,filesize=30M
~~~

This selector increases detail for heap and phases while keeping the GC group at `info`. Verify tag sets and output volume on the specific JDK.

### 10.4. Investigating Detailed Safepoints

~~~bash
-Xlog:safepoint=debug:file=safepoint-detail.log:time,uptime,level,tags
~~~

If more detailed statistics are needed and the tag is supported:

~~~bash
-Xlog:safepoint+stats=debug:file=safepoint-stats.log:time,uptime,level,tags
~~~

Do not enable both detailed levels across the entire production fleet without measuring log rate and overhead.

### 10.5. Combining All Three Groups in One File

~~~bash
-Xlog:class+load=info,class+unload=info,gc*=info,safepoint=info:file=jvm-runtime.log:time,uptime,level,tags:filecount=5,filesize=25M
~~~

A single unified file makes timeline correlation easier, but class load logs can drown GC/safepoint messages in high record volume. When volume is high, splitting files by subsystem is often easier to operate.

## 11. Changing Configuration While the JVM Is Running

### 11.1. Checking the `VM.log` Command

Some HotSpot JDKs allow modifying Unified Logging via the `VM.log` diagnostic command. First verify the command on the target process:

~~~bash
jcmd <pid> help VM.log
~~~

Do not assume every JDK/vendor supports the same options or syntax. If the command is unlisted, use startup configuration or a diagnostic mechanism supported by the runtime.

### 11.2. Listing Current Configuration

A common syntax:

~~~bash
jcmd <pid> VM.log list
~~~

Output can show active outputs, selectors, levels, and decorators. Read the output to avoid adding overlapping selectors or writing to the same file unintentionally.

### 11.3. Adding Temporary Logging

Common command examples on HotSpot:

~~~bash
jcmd <pid> VM.log output=stdout what="class+load=info"
~~~

Or:

~~~bash
jcmd <pid> VM.log output=stderr what="safepoint=debug"
~~~

These are illustrative examples. Use `help VM.log` to confirm parameter names, quoting rules, and output options for the target. Run from the proper user/namespace with attach permissions.

### 11.4. Disabling or Adjusting Configuration

Some runtimes allow updating selectors or disabling outputs via `VM.log`. Syntax depends on the build. Before modifying, save the current configuration using `list` and target only the specific output/selector to change.

Do not disable all logging if another observability configuration is using the same process. If unsure how to disable a selector, let temporary configuration expire via a controlled restart/configuration workflow instead of guessing commands.

### 11.5. Runtime Changes Do Not Necessarily Persist Across Restarts

Configurations changed via diagnostic commands generally apply only to the running process. When the JVM restarts, startup options or deployment configuration determine the new logging.

If a configuration proves useful and needs to be retained, update startup configuration through a controlled deployment process. Do not treat runtime changes as durable configuration changes.

### 11.6. Recording Changes

Record:

- PID/service instance.
- Operator.
- Timestamp.
- Command and selector.
- Output path.
- Enable/disable timestamps.
- Log volume/impact.
- Investigation findings.

This explains why one process has different log detail from the remaining instances.

## 12. Reading Class Loading Logs

### 12.1. Finding Load Timing

Inspect timestamps/uptime and class names. Group by startup stage or workload. Check whether class load events cluster in a particular package/framework.

### 12.2. Checking Class Source

If messages include source/loader information, identify which JAR, module, or classpath a class was loaded from. This is useful when there are dependency conflicts or unexpected classpaths.

Not every log level provides every field. Raise the level selectively when more information is needed.

### 12.3. Distinguishing Class Load from Class Initialization

Class loading, linking, and initialization are distinct phases in the class lifecycle. `class+load` logs indicate loading activity per runtime semantics; they do not prove static initializers have run or that any methods of the class have executed.

If you need to diagnose initialization, check other logs/tags if provided by the runtime, or instrumentation at the application layer.

### 12.4. Class Unload and Metaspace

Class unloading depends on the class loader no longer being reachable and GC/runtime conditions. If Metaspace grows without unload messages, inspect class loader retention, redeploy lifecycles, and GC behavior.

Load/unload logs are evidence of events, not a substitute for heap dumps to locate references retaining class loaders.

## 13. Reading GC Logs

### 13.1. Identifying Collector and Collection Type

Start with initialization messages and collection events. Identify the collector, collection type, and cause if provided by the output.

Do not apply G1 event reading rules to ZGC or Shenandoah. Each collector has different phases, metrics, and representations.

### 13.2. Pause Duration

Look for pause start/end messages or events with durations. Correlate with p95/p99 request latency and application timestamps.

A pause can occur without noticeably impacting requests if no requests are in-flight; conversely, even a short pause can affect latency-sensitive deadlines.

### 13.3. Heap Before and After Collection

Use `gc+heap` at an appropriate level to view occupancy/capacity. Distinguish:

- Heap committed/capacity.
- Heap used.
- Live set after collection.
- Heap max.
- Native memory outside the heap.

Do not conclude a leak from a single high heap-used line. Observe the post-GC baseline across multiple cycles.

### 13.4. Phase Duration

Use `gc+phases` when identifying which phase consumes time. If a pause is long, look at whether most time was spent in evacuation, reference processing, cleanup, or a collector-specific phase.

Phase names and level of detail depend on JDK/collector.

### 13.5. GC Logs and JFR

GC logs are generally suited to collection/pause timelines and heap summaries. JFR can supplement CPU, thread, allocation, and runtime context. Use both when explaining why pauses happen and which requests are affected.

## 14. Reading Safepoint Logs

### 14.1. Identifying the Operation

Safepoint logs can show the VM operation or reason the JVM requested threads to reach a safepoint. Identify the operation before blaming GC.

### 14.2. Measuring Total Time

Total safepoint-related time can include time-to-safepoint and operation execution time. Detailed presentation varies by level/JDK.

If the log only shows a combined duration, do not fabricate separate TTSP and at-safepoint portions.

### 14.3. High TTSP

When TTSP is high, examine:

- CPU scheduling delays or CPU throttling.
- Threads running native/critical paths.
- Threads not yet reaching a safepoint poll.
- Thread count and process activity.
- Runtime/JDK-specific factors.

Do not assume switching collectors will reduce TTSP.

### 14.4. High Time-at-Safepoint

If operation time once threads are stopped is high, identify the specific operation. If it is GC, analyze GC phases/heap; if not GC, investigate the corresponding subsystem.

### 14.5. Correlating with Application Latency

Place safepoint intervals next to request intervals. Determine overlap and scope of affected requests. Time correlation is initial evidence; verify critical paths and recurring patterns before concluding causation.

## 15. Scenario-Based Diagnostic Workflows

### 15.1. Slow Startup

1. Enable `class+load=info` and timestamp/uptime.
2. Measure time from process start to readiness.
3. Identify phases of dense class loading.
4. Check for unusual dependencies/classpaths/sources.
5. Correlate with JFR CPU/compilation and application startup spans.
6. Reduce or disable logging once sufficient evidence is gathered.

### 15.2. Metaspace Growing After Redeploy

1. Enable `class+load` and `class+unload`.
2. Track class loader stats if supported by the runtime.
3. Correlate with Metaspace/GC logs.
4. Check class unloading after collections.
5. If baseline still grows, take a heap dump under suitable conditions to locate loader references.
6. Do not conclude a leak solely from high class load counts.

### 15.3. p99 Rising Suspected Due to GC

1. Enable `gc*=info` and `safepoint=info`.
2. Add `gc+heap=debug` if heap detail is needed.
3. Synchronize timestamps with request metrics.
4. Determine whether pauses overlap requests.
5. If pauses are long, increase detail for `gc+phases`.
6. If TTSP is high, increase safepoint detail and check CPU/scheduling.
7. Use JFR to supplement allocation/CPU/thread context.

### 15.4. JVM Pauses Yet No GC Seen

1. Check safepoint logs and VM operations.
2. Confirm the GC selector covers the right tags/levels.
3. Check other events such as deoptimization/class redefinition if provided by the runtime.
4. Correlate with JFR and application metrics.
5. Do not attribute every safepoint to GC.

### 15.5. Log Volume Too Large

1. Identify which selector produces the most records.
2. Narrow wildcards down to specific tag sets.
3. Lower `trace`/`debug` levels back to `info` once no longer needed.
4. Configure rotation and retention.
5. Split files by subsystem.
6. Disable temporary configurations once the investigation concludes.

## 16. Common Configuration Errors

### 16.1. Invalid Tag Set

A selector can fail because a tag does not exist in that build or a tag combination is invalid. Read the JVM error message, verify tag sets, and test narrow selectors in an equivalent environment.

Do not invent or rename tags by guessing.

### 16.2. Expected Logs Not Appearing

Check:

- Does the selector have the right tag set?
- Is the level detailed enough?
- Does output point to the right file/stream?
- Does the file have write permissions?
- Did the process receive the right startup options?
- Does the runtime support that tag/feature?
- Were logs rotated to another file?

### 16.3. File Not Created

Check path, write permissions, read-only filesystems, disk space, quoting, and option syntax. In containers, the path must exist inside the process's filesystem namespace.

### 16.4. Truncated or Missing Log Lines

Check rotation, stdout collectors, log shipping, disk pressure, and process restarts. When writing to stdout/stderr, external collection systems may have limits or drop policies of their own.

### 16.5. Wildcard Selector Generates Too Much Log Volume

Replace `gc*` with specific needed selectors such as `gc+heap` or `gc+phases`. Keep `info` for baseline and raise to `debug` for short windows.

### 16.6. Decorators Difficult to Correlate

If logs lack timestamps or uptime, aligning them alongside application logs is difficult. Add appropriate decorators on the next run or use other timestamped data. You cannot accurately reconstruct timestamps that were never recorded.

### 16.7. Runtime Command Not Supported

If `jcmd <pid> VM.log` is unavailable, verify the target JDK/vendor and use startup `-Xlog` in an appropriate deployment. Do not assume every process has dynamic logging configuration.

## 17. Migrating from Legacy Logging Flags

### 17.1. Class Loading

Common legacy flag:

~~~bash
-verbose:class
~~~

Can be migrated to:

~~~bash
-Xlog:class+load=info,class+unload=info
~~~

Unified Logging gives clearer control over levels, outputs, decorators, and rotation.

### 17.2. GC

Some legacy flags:

~~~bash
-XX:+PrintGC
-XX:+PrintGCDetails
-XX:+PrintGCDateStamps
~~~

Common Unified Logging configuration:

~~~bash
-Xlog:gc*
~~~

You can add output and decorators:

~~~bash
-Xlog:gc*:file=gc.log:time,uptime,level,tags
~~~

Legacy flags may still be supported as compatibility options in some JDKs, but do not assume they are present or share identical semantics in every release. On JDK 9+, prefer Unified Logging and check documentation for your exact version.

### 17.3. Safepoints

Some older runtimes used separate safepoint statistics flags. On JDKs supporting Unified Logging, start with:

~~~bash
-Xlog:safepoint=info
~~~

If detail is needed, look up supported tag sets and levels rather than copying outdated options that no longer apply.

## 18. Designing Operable Logging Profiles

### 18.1. Lightweight Baseline

A baseline can log GC and safepoints at `info`:

~~~bash
-Xlog:gc*=info,safepoint=info:file=runtime.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Use as a starting point once volume and disk budget have been verified.

### 18.2. Class Loading Profile for Startup

Enable class load/unload during a controlled startup:

~~~bash
-Xlog:class+load=info,class+unload=info:file=class-lifecycle.log:time,uptime,level,tags:filecount=3,filesize=10M
~~~

It is not necessarily appropriate to keep class load logging enabled on every instance for the entire service lifecycle.

### 18.3. GC Investigation Profile

~~~bash
-Xlog:gc*=info,gc+heap=debug,gc+phases=debug,safepoint=info:file=gc-investigation.log:time,uptime,level,tags:filecount=5,filesize=30M
~~~

This is a more detailed profile. Measure log rate and overhead in staging or on a canary instance before rolling out broadly.

### 18.4. Separating Baseline and Temporary Diagnostics

- Baseline: narrow selectors, `info`, stable rotation and retention.
- Temporary diagnostics: targeted `debug`/`trace`, short duration, separate output.
- Post-investigation: restore baseline and record change timestamps.

### 18.5. Managing via Deployment Config

If a log configuration needs to persist across restarts, store startup options in version-controlled deployment configuration. Review changes as part of JVM operations; do not modify a single process live and forget to update the rest of the fleet.

## 19. Checklist Before Enabling Unified Logging

- [ ] JDK vendor/version and Unified Logging support confirmed.
- [ ] Diagnostic question defined.
- [ ] Narrowest possible tag set selected.
- [ ] Appropriate level selected.
- [ ] Decorators with needed timestamps/uptime selected.
- [ ] Explicit output destination chosen.
- [ ] File path has write permissions and adequate capacity.
- [ ] Rotation/retention configured.
- [ ] Log volume and overhead evaluated.
- [ ] Selectors tested on the corresponding JDK/build.
- [ ] Method to verify active configuration determined.
- [ ] Plan in place to lower/disable temporary logging after investigation.
- [ ] Timestamps available to correlate with metrics/JFR/application logs.
- [ ] Log output protected according to data policy.

## 20. Pitfalls to Avoid

1. **Assuming Unified Logging exists in every JDK.** `-Xlog` syntax applies to HotSpot starting from JDK 9; JDK 8 uses legacy mechanisms.
2. **Assuming a tag is a filename or single subsystem.** A tag set can combine multiple tags.
3. **Assuming the plus sign means OR.** Selector `a+b` combines tags within the same tag set.
4. **Assuming wildcard `gc*` enables only one summary GC line.** It can select many GC-related tag sets and generate large log volume.
5. **Assuming enabling `gc*=info` automatically provides all details.** `info` level may lack phase/heap details.
6. **Assuming `debug`/`trace` is always safe to keep enabled long-term.** Log volume, I/O, and overhead can increase substantially.
7. **Assuming every tag set exists on every vendor/build.** Verify selectors on the target runtime.
8. **Assuming class load logs prove class initialization has run.** Loading and initialization are distinct phases.
9. **Assuming absent class unload logs prove a leak.** Unloading depends on class loader reachability and GC conditions.
10. **Assuming every safepoint is a GC.** Other VM operations can also require safepoints.
11. **Assuming safepoint duration is purely GC work.** Distinguish TTSP and time-at-safepoint when data is available.
12. **Assuming GC log heap used equals exact live set.** Reporting style and collection timing affect interpretation.
13. **Assuming timestamp decorators automatically synchronize clocks across hosts.** Clock skew can still exist.
14. **Assuming uptime can be compared directly across two processes.** Uptime resets when a process restarts.
15. **Assuming writing to stdout is always free.** Log collectors/backpressure can incur I/O and ingestion costs.
16. **Assuming rotation equals complete retention.** Account for archived files, central logging, and backups.
17. **Assuming `VM.log` config changes persist across restarts.** Runtime changes usually apply only to the current process.
18. **Assuming dynamic logging commands exist on every JVM.** Check `jcmd <pid> help VM.log`.
19. **Assuming one log file can hold every subsystem without noise.** Splitting files can ease volume management and analysis.
20. **Assuming logs near an incident prove causation.** Correlate with request metrics, JFR, and thread/runtime evidence.

## Conclusion

Unified Logging provides a consistent way to select logs by tags, set levels, add decorators, and route output. For class loading, start with `class+load=info` and `class+unload=info`; for GC, use `gc*=info` as a baseline and add targeted detail with `gc+heap` or `gc+phases`; for safepoints, start with `safepoint=info` and increase detail if you need to break down TTSP or operations.

A good configuration balances detail against log volume, overhead, disk, and analyzability. Choose narrow tag sets, appropriate timestamps/uptime, outputs with rotation and retention; verify tags/syntax on the exact JDK. When runtime adjustments are needed, query `VM.log` on the target process and record changes. Place class loading, GC, and safepoints on the same timeline, then cross-check with JFR and application metrics to explain JVM behavior with evidence rather than guessing from an isolated log line.
