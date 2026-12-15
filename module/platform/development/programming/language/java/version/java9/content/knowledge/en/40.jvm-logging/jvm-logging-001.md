# The -Xlog Syntax of the Unified Logging System

`-Xlog` is a HotSpot JVM option for configuring **Unified JVM Logging**: a common logging system for internal virtual machine components, such as garbage collection (GC), class loading, class initialization, safepoints, JIT, and operating system activity. Unified Logging was introduced in JDK 9 via JEP 158 and remains the current JVM log configuration mechanism.

`-Xlog` is a JVM-level option passed when launching the process. It does not replace `java.util.logging`, SLF4J, or application business loggers. An application can simultaneously use its own logger for business messages and `-Xlog` to observe internal JVM activity.

## Objectives

- Understand the purpose and scope of Unified JVM Logging.
- Correctly read the structure of the `-Xlog` option.
- Select tags, tag combinations, wildcards, and log levels.
- Route logs to stdout, stderr, or a file.
- Choose decorators to include time, PID, thread ID, level, and tags.
- Configure file rotation using `filesize` and `filecount`.
- Combine multiple log selections and understand configuration ordering.
- Use `-Xlog:help` to look up tags and syntax on the current runtime.
- Inspect or change the running configuration using `jcmd VM.log`.
- Distinguish JVM logging from application logging and avoid excessive log volume.

## 1. What Is Unified JVM Logging?

Before Unified Logging, JVM components had separate logging mechanisms and options. JDK 9 introduced a common framework so JVM components share the same model for tags, levels, outputs, and decorators.

Unified Logging allows operators to:

- Select the exact group of activities to observe, such as `gc`, `class+load`, or `safepoint`.
- Increase or decrease the level of detail without enabling all logs.
- Send logs to the console or a file.
- Add metadata such as uptime, PID, thread ID, and tag set.
- Limit file sizes and retain a number of generations to prevent unbounded disk growth.
- Change configuration at runtime via diagnostic commands when supported by the JVM.

This mechanism is intended for JVM diagnostics and operations. Verbose log levels such as `debug` or `trace` can generate large amounts of data; enable them only within the necessary scope and monitor I/O impact.

## 2. General Structure of -Xlog

General syntax:

~~~text
-Xlog[:what[:output[:decorators[:output-options]]]]
~~~

Components:

| Part | Role |
| --- | --- |
| `what` | Selects a tag or tag combination, along with the log level |
| `output` | Selects `stdout`, `stderr`, or `file=filename` |
| `decorators` | Selects metadata prepended to each log message |
| `output-options` | Configures file rotation and runtime-supported output options |

Example:

~~~text
-Xlog:gc*=info:file=logs/gc-%p.log:uptimemillis,pid,level,tags:filecount=5,filesize=10M
~~~

Reading from left to right:

1. `gc*`: selects tag sets containing the `gc` tag.
2. `=info`: logs `info` and more severe levels.
3. `file=logs/gc-%p.log`: writes to a file; `%p` is replaced by the process ID.
4. `uptimemillis,pid,level,tags`: adds time since JVM startup, PID, level, and tag set.
5. `filecount=5,filesize=10M`: rotates files at the size threshold and keeps the configured number of generations.

Colons (`:`) separate configuration parts; commas (`,`) separate multiple tag selections or multiple output options depending on position. Therefore, keep the element order intact.

## 3. Tags and Tag Selection

Each JVM log message is associated with a tag set. A tag describes the component or topic producing the log. Some common tags:

| Tag | Typically observed content |
| --- | --- |
| `gc` | Garbage collection |
| `safepoint` | Safepoints and thread stop times |
| `class` | Class loading, initialization, resolution |
| `jit` | JIT compilation activity |
| `os` | Operating system interactions |
| `container` | Container environment information on supported runtimes/platforms |
| `exceptions` | JVM-level exceptions |
| `metaspace` | Metaspace-related activity on runtimes with this tag |

The tag list is not fixed across every JVM build or every version. Run `java -Xlog:help` on the exact target runtime to view available tag sets.

### 3.1. Plus sign (+): combining tags

The `+` sign requires a log message to have the corresponding tag combination:

~~~text
-Xlog:gc+heap=debug
~~~

This selection targets tag sets where `gc` and `heap` appear together. Without a wildcard, matching is exact for the specified tag combination; a message with only `gc` will not automatically match `gc+heap`.

Other examples:

~~~text
-Xlog:class+load=info
-Xlog:class+init=info
-Xlog:gc+ref=debug
~~~

### 3.2. Comma (,): multiple selections

A comma separates independent selections:

~~~text
-Xlog:gc=info,safepoint=info
~~~

The selection above requests log messages belonging to `gc` or `safepoint` at level `info` or higher. A message tagged with both tags is not treated as a `gc+safepoint` selection; if you want to require both tags to be present together, use `+`.

### 3.3. Wildcard (*)

A wildcard after a tag or tag combination expands matching to tag sets containing at least the stated tags:

~~~text
-Xlog:gc*=info
-Xlog:gc+heap*=debug
~~~

`gc*=info` includes multiple tag sets containing `gc`, such as detailed GC groups. `gc+heap*=debug` includes tag sets containing both `gc` and `heap`, along with other additional tags.

Do not use a broader wildcard than necessary in production if the goal is only a small log group; many tag sets can cause log volume to grow rapidly.

## 4. Log Levels

Unified Logging has the following levels, from less verbose to more verbose:

| Level | Meaning |
| --- | --- |
| `off` | Disables the corresponding selection |
| `error` | Errors |
| `warning` | Warnings |
| `info` | Operational information |
| `debug` | Detailed diagnostic information |
| `trace` | Highest level of detail among standard levels |

Examples:

~~~text
-Xlog:gc=info
-Xlog:gc=debug
-Xlog:gc=trace
~~~

When `debug` is selected, `debug` messages and more severe levels such as `info`, `warning`, and `error` are logged. `trace` expands further to include even more detailed messages. Choose the lowest level that still answers the diagnostic question to reduce log volume.

`off` can be used to exclude a selection from a combined configuration, for example:

~~~text
-Xlog:gc*=info,safepoint*=off
~~~

This selection enables GC logs at level `info` and disables tag sets containing `safepoint`.

## 5. Choosing the Log Destination

`output` supports three main types:

| Output | Destination |
| --- | --- |
| `stdout` | Standard output of the process |
| `stderr` | Standard error of the process |
| `file=filename` | Log file opened and managed by the JVM |

If the output part is omitted from a selection, the default output is stdout. In operational configurations, explicitly specify the output to avoid confusion between JVM logs and application output.

### 5.1. Writing to stdout

~~~text
-Xlog:gc=info:stdout:uptime,level,tags
~~~

Suitable when the container runtime, process supervisor, or log collector already reads the process's stdout. JVM logs and application `System.out` may appear together in this stream.

### 5.2. Writing to stderr

~~~text
-Xlog:class+load=info:stderr:time,level,tags
~~~

Suitable when the operations system collects stderr separately. JVM logs on stderr may still appear alongside stack traces or other process error messages.

### 5.3. Writing to a file

~~~text
-Xlog:gc*=info:file=logs/gc.log:uptime,level,tags
~~~

The parent directory of the file must exist and the user running the JVM must have write permissions. Relative paths are resolved from the process working directory. In service or container environments, use a stable path and have a retention policy.

## 6. Decorators

A decorator is metadata placed before the log content. One or more decorators can be chosen, separated by commas.

| Decorator | Meaning |
| --- | --- |
| `time` | Current date and time in ISO-8601 format |
| `utctime` | UTC time |
| `uptime` | Time since JVM startup, in seconds |
| `timemillis` | Value corresponding to `System.currentTimeMillis()` |
| `uptimemillis` | Milliseconds since JVM startup |
| `timenanos` | Value corresponding to `System.nanoTime()` |
| `uptimenanos` | Nanoseconds since JVM startup |
| `hostname` | Host name |
| `pid` | JVM Process ID |
| `tid` | Thread ID |
| `level` | Log level |
| `tags` | Tag set of the log message |
| `none` | Add no decorators |

Example:

~~~text
-Xlog:gc=info:stdout:time,uptime,pid,tid,level,tags
~~~

The log may look like:

~~~text
[2026-11-06T10:15:30.120+0000][12.345s][4321][27][info][gc] GC event
~~~

This is a formatting example; actual timestamps, PIDs, thread IDs, levels, and messages depend on the run.

If the decorators part is omitted, the runtime uses its default set, usually `uptime`, `level`, and `tags`. You can specify `none` when compact output is needed for a parser or collection pipeline.

## 7. File Writing and Log Rotation

Unified Logging can automatically rotate files based on size and generation count. Two important output options:

| Option | Meaning |
| --- | --- |
| `filesize=10M` | Target size per file; supports K, M, G suffixes |
| `filecount=5` | Number of file generations kept in rotation |

Example:

~~~text
-Xlog:gc*=info:file=logs/gc-%p.log:uptimemillis,pid,level,tags:filecount=5,filesize=10M
~~~

The JVM writes logs to a file whose name contains the PID, targets approximately 10 MB per file, and manages up to the configured number of generations. Actual file size is not strictly guaranteed to match the exact threshold because rotation occurs at log write boundaries.

`%p` in the filename is replaced with the PID; `%t` can be used to include the JVM startup timestamp in the filename. Available placeholders and output options may vary by runtime; verify with `-Xlog:help`.

Setting `filecount=0` disables rotation. In that case, an existing file may be overwritten when the JVM starts; use this only when the file lifecycle is explicitly controlled.

### 7.1. Example: per-process file and rotation

~~~text
-Xlog:gc=debug:file=logs/gc-%p.log:uptime,level,tags:filecount=5,filesize=20M
~~~

This configuration is useful when multiple JVMs run on the same host or share the same log directory. The PID distinguishes files per process; rotation bounds storage usage.

## 8. Common Practical Configurations

### 8.1. Monitoring GC at info level

~~~text
-Xlog:gc=info:stdout:uptime,level,tags
~~~

Use when you need to see major GC events without collecting all internal details.

### 8.2. Monitoring multiple GC groups

~~~text
-Xlog:gc*=info:file=logs/gc-%p.log:uptimemillis,pid,level,tags:filecount=5,filesize=10M
~~~

The wildcard allows observing multiple GC-related tag sets. File rotation helps control disk usage.

### 8.3. Observing safepoints alongside GC

~~~text
-Xlog:gc=info,safepoint=info:stdout:uptime,level,tags
~~~

Useful when investigating pause durations or safepoint activity alongside GC events.

### 8.4. Monitoring class loading

~~~text
-Xlog:class+load=info:stderr:time,level,tags
~~~

Used to discover which classes are loaded at runtime and assist in classpath/class loader investigations. Log volume can be large in applications with many dependencies.

### 8.5. Monitoring class initialization

~~~text
-Xlog:class+init=info:file=logs/class-init.log:uptimemillis,pid:filecount=3,filesize=5M
~~~

Suitable when investigating class initialization timing and startup order.

### 8.6. Monitoring container environment

~~~text
-Xlog:os+container=trace:stderr:uptime,level,tags
~~~

This tag set is useful on runtimes/platforms that support container logging. Verify the tag using `-Xlog:help` on the target machine.

## 9. Multiple Selections and Multiple -Xlog Options

A single configuration can contain multiple selections separated by commas:

~~~text
-Xlog:gc=info,safepoint=info:stdout:uptime,level,tags
~~~

You can also pass multiple `-Xlog` options on the command line to configure different outputs:

~~~text
java -Xlog:gc=info:file=logs/gc.log:uptime,level,tags -Xlog:class+load=info:file=logs/class-load.log:uptime,level,tags com.example.Main
~~~

Options are processed in command-line order. When multiple configurations affect the same output, a later configuration may replace an earlier configuration for that output. Therefore, avoid repeating configurations for the same output unintentionally.

### 9.1. Disabling existing configuration and enabling a specific group

~~~text
-Xlog:disable -Xlog:safepoint=trace:file=logs/safepoint.log:uptime,level,tags
~~~

`-Xlog:disable` clears existing logging configurations, including default warning/error configurations. Subsequent selections re-enable the specified log groups. Order matters: place `-Xlog:disable` before the selections you want to keep.

Do not disable the entire configuration if your goal is only to add one more log group. Use this only when you want to take full control over all JVM log output.

## 10. Inspecting Configuration on the Running Runtime

Tag sets, decorators, and some output options may vary by JDK version, build, or JVM implementation. The most important lookup command is:

~~~text
java -Xlog:help
~~~

This command prints the supported syntax, levels, decorators, tags, and examples. Run it on the exact runtime that will be used in production; do not take a tag list from another version and assume every tag is present.

To check JVM options:

~~~text
java -version
java -Xlog:help
~~~

`-Xlog` is a HotSpot JVM extended option. If the application runs on a different JVM implementation, check that implementation's documentation rather than assuming this option is supported.

## 11. Changing Logging Configuration While the JVM Is Running

Unified Logging can be controlled with the `VM.log` diagnostic command via the `jcmd` tool on supported JVMs.

List Java processes:

~~~text
jcmd -l
~~~

View the current logging configuration:

~~~text
jcmd <pid> VM.log list=true
~~~

`VM.log` can list, add, or modify output configurations, tag selections, decorators, and output options; it also supports rotating outputs. Verify exact runtime syntax with:

~~~text
jcmd <pid> help VM.log
~~~

Typically, `jcmd` must run on the same machine as the target JVM and under a user with appropriate permissions. Only modify configurations of processes you are authorized to administer.

## 12. Complete Example Running on Java 9+

This example creates a nested class, then prints one line to stdout and one line to stderr. JVM logs are routed to a separate file so you can observe the difference between internal JVM logs and application output.

**File:** `XlogSyntaxDemo.java`

~~~java
public class XlogSyntaxDemo {
    static final class Sample {
    }

    public static void main(String[] args) {
        new Sample();
        System.out.println("application stdout");
        System.err.println("application stderr");
    }
}
~~~

Compile source compatible with Java 9:

~~~text
javac --release 9 XlogSyntaxDemo.java
~~~

Create the log directory before launching:

~~~text
mkdir logs
~~~

Run and route class initialization logs to a rotating file:

~~~text
java -Xlog:class+init=info:file=logs/class-init-%p.log:uptimemillis,pid:filecount=3,filesize=1M XlogSyntaxDemo
~~~

Application output on stdout:

~~~text
application stdout
~~~

Application output on stderr:

~~~text
application stderr
~~~

The file `logs/class-init-<pid>.log` contains JVM log lines about class loading/initialization and runtime information. For example, some lines might look like:

~~~text
[31ms][7280] Start class verification for: XlogSyntaxDemo$Sample
[31ms][7280] End class verification for: XlogSyntaxDemo$Sample
~~~

Timestamps, PIDs, and line counts depend on the run. The example was verified on OpenJDK 24.0.2; the source was compiled with `javac --release 9`. The `-Xlog` syntax has existed since Java 9, while the supported tags and options should be checked using `-Xlog:help` on the target JDK.

## 13. JVM Logging vs. Application Logging

`-Xlog` records JVM events. It does not automatically record application `Logger.info()` calls.

| Need | Appropriate tool |
| --- | --- |
| Monitoring GC, safepoints, class loading, JIT | Unified JVM Logging via `-Xlog` |
| Logging business messages, request IDs, user actions | Application logging API/framework |
| Routing application logs to console or file | Application logging handlers/backends |
| Collecting process logs in containers | stdout/stderr or agent/runtime logging collector |

An application can use both. Log sources should be distinguished during collection so JVM events are not confused with business events.

## 14. Performance and Operational Impact

- Logging at `debug` or `trace` can generate large volumes of data and increase I/O.
- File output requires write permissions, disk space, and a rotation policy.
- Writing to stdout/stderr may experience backpressure from a collector or process supervisor.
- Use narrow tag selections to collect only necessary information.
- Choose decorators based on the investigation goal; PID and thread ID are useful with multiple processes/threads.
- Do not leave file rotation accidentally disabled; `filecount=0` can cause old files to be overwritten.
- Do not let JVM logs mix into the same application log file without a classification convention.
- After an investigation completes, lower the level or remove diagnostic configurations that are no longer needed.

## 15. Common Pitfalls

| Pitfall | Cause | Solution |
| --- | --- | --- |
| Expected logs do not appear | Tag or level does not match | Check tags with `-Xlog:help`; increase level only when truly needed |
| Enabled `gc` but missing detailed logs | Selection `gc` does not cover all detailed tag sets | Use `gc*` or the appropriate specific tag combination |
| Used `+` when wanting either of two tags | `+` requires a tag combination | Use multiple selections separated by commas |
| Logs go to the wrong stream | Output omitted or mistakenly set to `stdout`/`stderr` | Explicitly specify the output in configuration |
| Cannot create log file | Directory does not exist or lacks write permission | Create the directory before JVM startup and check permissions |
| Log file grows too large | Rotation not configured properly | Use `filesize` and `filecount` |
| Old files lost after startup | `filecount=0` or non-rotating configuration | Set an appropriate generation count and check the file pattern |
| Logs missing metadata | Decorators omitted or set to `none` | Select `uptime`, `level`, `tags`, `pid`, or `tid` as needed |
| New configuration overrides previous one | Multiple `-Xlog` options affect the same output in order | Merge selections or use separate outputs |
| `jcmd VM.log` cannot connect | Wrong PID, insufficient user permissions, or different process environment | Check `jcmd -l`, permissions, and target runtime |
| Used a tag not present on target JDK | Tag list varies by version/build | Run `java -Xlog:help` directly on the target runtime |
| Expecting `-Xlog` to capture application loggers | Confusing JVM logging with application logging | Use JUL/SLF4J/backends for business logs |

## 16. Best Practices

1. Start from the diagnostic question, then choose the corresponding tags.
2. Use `-Xlog:help` to confirm tags, levels, and decorators on the exact runtime.
3. Explicitly specify `what`, output, and decorators in operational configurations.
4. Use `+` to require combined tags; use commas for multiple selections; use `*` when matching extended tag sets.
5. Enable `debug` or `trace` within a limited scope and monitor log volume.
6. Use stdout/stderr when the platform collects process streams; use files when managing separate log files.
7. Configure `filesize` and `filecount` to control file rotation.
8. Ensure log directories and write permissions exist before starting the JVM.
9. Include the PID in filenames when multiple JVMs write logs together.
10. Use `jcmd <pid> VM.log list=true` to inspect the runtime configuration.
11. Disable or reduce diagnostic logging after completing an investigation.
12. Distinguish JVM logs from application logs.
13. Rely only on syntax and tags verified by the current runtime; do not assume all JDK builds share identical tag sets.

## 17. Self-Check

- Which JDK introduced Unified JVM Logging? JDK 9.
- What is the primary configuration option? `-Xlog`.
- What is `-Xlog:help` used for? Printing syntax, tags, levels, decorators, and examples supported by the runtime.
- What does the `+` sign mean in tag selection? Requires the combined tags to appear together.
- What does a comma between selections mean? Selects multiple independent log groups.
- When is the `*` wildcard used? When matching tag sets containing the specified tag or tag combination along with additional tags.
- What are the standard levels? `off`, `error`, `warning`, `info`, `debug`, `trace`.
- What types of output exist? `stdout`, `stderr`, `file=filename`.
- What does the `uptime` decorator represent? Time elapsed since JVM startup.
- What do the `pid` and `tid` decorators provide? Process ID and thread ID.
- What do `filesize` and `filecount` do? Configure target file size and number of rotated files.
- What does `-Xlog:disable` do? Clears existing logging configurations, including defaults.
- Which command inspects the running configuration? `jcmd <pid> VM.log list=true`.
- Does `-Xlog` replace application business loggers? No.
- Why should you check `-Xlog:help` on the target machine? Tag sets and some options depend on JDK version/build.

## References

- [JEP 158: Unified JVM Logging](https://openjdk.org/jeps/158)
- [JDK 9 Release Notes — JVM Tuning Enhancements](https://docs.oracle.com/javase/9/whatsnew/)
- [The java Command — Unified Logging](https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html)
- [The jcmd Command — VM.log](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html)

Key takeaway: **`-Xlog` selects tags and levels, routes output, adds decorators, and manages rotation for internal JVM logs.** Use `-Xlog:help` on the target runtime to verify the exact supported tags and options.