# Checking Tags and Options on the Running JVM

Unified JVM Logging provides a unified logging system for HotSpot JVM components. When investigating GC, class loading, safepoints, the compiler, or another runtime component, you need to determine **which tags, levels, decorators, and output options the running JVM supports**. The list varies by version, vendor, and build; do not copy a tag list from another machine and assume the target JVM supports it as well.

There are two separate questions:

- **What does the current JVM binary support?** Run `java -Xlog:help` using the exact launcher you want to check.
- **What does a running JVM process support and currently have configured?** Use `jcmd <pid> VM.log list` and `jcmd <pid> help VM.log` to query the target process directly.

`-Xlog:help` simply prints information and exits; it does not enable logging or alter configuration. `VM.log list` also only reads current state. `VM.log` commands with arguments that modify configuration are separate operations and require careful consideration before running in production.

## 1. Identify the Exact JVM to Inspect

Before reading tags, verify which runtime the `java` command points to:

~~~bash
java -version
~~~

On Windows, you can inspect the path resolved by the shell:

~~~powershell
Get-Command java
where.exe java
~~~

On Linux/macOS:

~~~bash
command -v java
which java
~~~

If a machine has multiple JDKs installed, `java -Xlog:help` checks only the binary invoked by the current `java` command. To check a specific JDK, invoke its launcher using the full path:

~~~bash
"$JAVA_HOME/bin/java" -Xlog:help
~~~

In Windows PowerShell:

~~~powershell
& "$env:JAVA_HOME\bin\java.exe" -Xlog:help
~~~

This command does not read the configuration of an already running process. A service might have been launched from a different JDK or inside another container. When checking a running process, get its PID and query it directly with `jcmd`.

## 2. Checking Tags, Levels, and Options with -Xlog:help

Run:

~~~bash
java -Xlog:help
~~~

The output describes the syntax and groups supported by the current runtime:

- **Log levels:** `off`, `trace`, `debug`, `info`, `warning`, `error`.
- **Log tags:** component names or event types, such as `gc`, `heap`, `class`, `os`, `safepoint`, `thread`, `jit`.
- **Decorators:** metadata at the start of each log line, such as `uptime`, `time`, `pid`, `tid`, `level`, `tags`.
- **Outputs:** `stdout`, `stderr`, or `file=<filename>`.
- **Output options:** such as `filesize`, `filecount`, `foldmultilines`.
- **Logging mode:** the runtime may list support for asynchronous logging and related options.

Example excerpt of output on Zulu OpenJDK 24.0.2:

~~~text
Available log levels:
 off, trace, debug, info, warning, error

Available log decorators:
 time, utctime, uptime, timemillis, uptimemillis,
 timenanos, uptimenanos, hostname, pid, tid, level, tags

Available log outputs:
 stdout/stderr
 file=<filename>

Available log output options:
 foldmultilines=..
 filesize=..
 filecount=..
~~~

The actual tag list is much longer. Use the full output of `-Xlog:help` on the exact runtime for reference; tags in examples are illustrative, not a fixed list across all JVMs.

## 3. Distinguishing Single Tags, Tag Sets, and Wildcards

Each log message has a level and a **tag set**. Tags describe the content or JVM component associated with the message.

Selection syntax has the form:

~~~text
tag1[+tag2...][*][=level][,...]
~~~

| Syntax | Meaning |
| --- | --- |
| `gc` | Selects the exact tag set consisting only of tag gc |
| `gc+heap` | Selects the tag set containing both gc and heap |
| `gc*` | Selects tag sets containing gc, including combinations with other tags |

The `+` sign combines tags within a single tag set; commas separate multiple independent selections.

Examples:

~~~bash
# Only messages with tag set gc
java -Xlog:gc=info -version

# Messages having both gc and heap tags
java -Xlog:gc+heap=debug -version

# Tag sets containing gc
java -Xlog:gc*=info -version

# Select two independent groups
java -Xlog:gc=info,safepoint=info -version
~~~

Without a wildcard, the JVM matches only exact tag sets. Therefore, `gc+heap` does not mean "any message with tag gc or heap." Use `gc*` when you want to cover combinations containing `gc`.

`all` is a meta-tag selecting all tag sets provided by the runtime. It is a broad selection that can produce massive log volume; do not enable it indiscriminately in production.

## 4. Understanding Log Levels

Current levels:

| Level | Verbosity |
| --- | --- |
| `off` | Disables logging for the corresponding selection |
| `error` | Errors |
| `warning` | Warnings |
| `info` | Operational information |
| `debug` | Detailed diagnostic information |
| `trace` | Deepest level of detail |

When `=debug` is selected, the JVM writes messages at debug and less verbose levels such as info, warning, and error; trace messages are excluded. `=trace` produces the highest volume of information.

Example:

~~~bash
java -Xlog:gc=debug -version
~~~

If a tag set is valid yet no corresponding event occurs during the run, no output may appear. That does not prove the tag is unsupported. Distinguish between:

1. Whether the tag is in the supported list.
2. Whether the combined tag set is used by the runtime.
3. Whether events at the chosen level occur during the observation window.

Do not escalate to `trace` unless necessary; overly verbose logging increases disk usage, I/O, and processing overhead.

## 5. Checking Decorators

Decorators add context to each log message. Common names:

| Decorator | Content |
| --- | --- |
| `time` | Date/time timestamp |
| `utctime` | UTC time |
| `uptime` | Time since JVM startup |
| `uptimemillis` | Uptime in milliseconds |
| `pid` | Process ID |
| `tid` | JVM Thread ID |
| `level` | Message level |
| `tags` | Message tag set |
| `hostname` | Hostname |

Example:

~~~bash
java -Xlog:gc=info:stdout:uptime,level,tags -version
~~~

If you need to correlate logs across multiple processes, the `pid` decorator is useful. If you need to know which group a message belongs to, keep `tags`. If you want relative time since JVM startup, use `uptime`.

You can use `none` to omit decorators:

~~~bash
java -Xlog:gc=info:stdout:none -version
~~~

Select only decorators listed in the target runtime's output; abbreviated names may appear alongside full names.

## 6. Checking Outputs and Output Options

Unified Logging supports three main output types:

- `stdout`: standard output.
- `stderr`: standard error.
- `file=<filename>`: write to a file.

Example writing GC logs to a separate file with PID and file rotation:

~~~bash
java -Xlog:gc*=info:file=gc-%p.log:time,level,tags:filecount=5,filesize=10M -jar app.jar
~~~

In the example:

- `gc*=info` selects tag sets containing `gc` at level info.
- `file=gc-%p.log` creates a file with the PID in its name.
- `time,level,tags` adds timestamp, level, and tag set.
- `filesize=10M` sets the target size per file.
- `filecount=5` configures the number of rotated files retained.

`filesize` is a target size, not a guarantee that the file will stop at that exact byte. Setting `filecount=0` disables rotation; existing files may be overwritten. Check the target directory and write permissions before starting the application.

Other output options such as `foldmultilines=true` collapse multi-line log events into a single line by escaping newlines. Enable this only when downstream consumers require single-line formatting and compatible encoding.

## 7. Inspecting a Running JVM Process with jcmd

`java -Xlog:help` checks the launcher invoked in the terminal. To inspect a running process, use `jcmd`.

On the same machine:

~~~bash
jcmd -l
~~~

This command lists Java processes visible to the tool, typically along with PID and main class. Choose the application's PID, then check its version:

~~~bash
jcmd <PID> VM.version
~~~

List available tags, levels, decorators, and current log configuration:

~~~bash
jcmd <PID> VM.log list
~~~

View syntax and options supported by the process's command:

~~~bash
jcmd <PID> help VM.log
~~~

`VM.log list` returns both the target process's available tags/levels/decorators and the currently configured outputs, for example:

~~~text
Available log levels: off, trace, debug, info, warning, error
Available log decorators: time, utctime, uptime, pid, tid, level, tags
Available log tags: ... gc, heap, os, safepoint, thread, ...
Log output configuration:
 #0: stdout all=warning uptime,level,tags foldmultilines=false
 #1: stderr all=off uptime,level,tags foldmultilines=false
~~~

This is an abbreviated illustrative output. Tag names, decorators, and output configuration depend on the target process. Read the active configuration in the `Log output configuration` section; do not confuse the supported capabilities list with the active selections.

## 8. Changing Logging on a Running Process

Once PID, tags, and syntax are verified, you can modify Unified Logging configuration without restarting the JVM using the `VM.log` diagnostic command.

Example enabling `gc+heap` logging at debug level, writing to stdout with three decorators:

~~~bash
jcmd <PID> VM.log output=stdout what=gc+heap=debug decorators=uptime,level,tags
~~~

Re-read the configuration after changing it:

~~~bash
jcmd <PID> VM.log list
~~~

`VM.log` options include:

| Option | Purpose |
| --- | --- |
| `output` | Select the name or index of the output to configure |
| `what` | Select tag set and level |
| `decorators` | Select decorators |
| `output_options` | Configure options for the output |
| `list` | List current configuration |
| `rotate` | Request rotation of log outputs |
| `disable` | Disable logging and clear configuration |

`VM.log list` and `help VM.log` are read-only inspection operations. `VM.log` commands with `what`, `output`, or `disable` alter the configuration of a live process serving users. Record the prior configuration before changing it and verify again afterward.

Do not use `disable=true` as a generic "clear logs" command: it disables all logging and wipes out default configurations for warning/error as well. Execute it only when you understand the impact and have a plan to restore configuration.

## 9. Complete Java Example: Keeping a JVM Alive to Inspect with jcmd

The following program prints its own PID and then waits up to 60 seconds. During that window, open a second terminal to run `jcmd` against the printed PID. This is a test program that does not alter any JVM configuration on startup.

Create the file `LoggingProbe.java`:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public class LoggingProbe {
    public static void main(String[] args) throws InterruptedException {
        long pid = ProcessHandle.current().pid();
        System.out.println("READY pid=" + pid);
        System.out.flush();

        CountDownLatch stop = new CountDownLatch(1);
        stop.await(60, TimeUnit.SECONDS);
    }
}
~~~

Compile and run in the first terminal:

~~~bash
javac --release 17 -Xlint:all LoggingProbe.java
java LoggingProbe
~~~

Example stdout:

~~~text
READY pid=82956
~~~

The PID changes on each run. In the second terminal, replace `<PID>` with the printed number:

~~~bash
jcmd <PID> VM.version
jcmd <PID> help VM.log
jcmd <PID> VM.log list
~~~

After checking the initial configuration, you can test runtime configuration on the probe process itself:

~~~bash
jcmd <PID> VM.log output=stdout what=gc+heap=debug decorators=uptime,level,tags
jcmd <PID> GC.run
~~~

If the tag set is supported and the output is enabled, stdout of the test process will show lines like:

~~~text
[0.652s][debug][gc,heap] GC(0) Heap before GC invocations=0 (full 0):
[0.660s][info ][gc,heap] GC(0) Eden regions: 1->0(2)
[0.661s][debug][gc,heap] GC(0) Heap after GC invocations=1 (full 1):
~~~

Uptime, GC counts, and heap figures vary by runtime. `GC.run` asks the JVM to perform a GC; use this only in test programs or when you understand its impact on the target process. Never trigger GC solely to verify logging in production.

The program exits automatically after 60 seconds. You can skip the `GC.run` step if you only want to view the list of tags and configuration.

## 10. Interpreting Results Properly

When checking a configuration, follow this order:

1. `java -version` to identify the launcher.
2. `java -Xlog:help` to see tags, levels, decorators, outputs, and output options of that launcher.
3. `jcmd -l` to locate the process to investigate.
4. `jcmd <PID> VM.version` to confirm the target process's runtime.
5. `jcmd <PID> VM.log list` to inspect supported features and active configuration.
6. `jcmd <PID> help VM.log` to confirm available runtime options.
7. Choose the narrowest tag set and level that answer the diagnostic question.
8. If modifying runtime configuration, re-read `VM.log list` and verify actual output.
9. After completing the investigation, restore the configuration recorded prior to the change.

If `jcmd -l` does not list a process running inside a separate container, check the PID inside the appropriate container/process namespace and run the tool in an environment able to attach to that JVM.

## 11. Common Pitfalls and Troubleshooting

- **Tag exists on machine A but not on machine B:** check `-Xlog:help` on each runtime; the tag list depends on version and build.
- **Used `java -Xlog:help` but still don't know what the service process uses:** query the live PID with `jcmd <PID> VM.log list`.
- **PID not found:** verify the process is alive, on the right machine/container, and the tool sees the same PID namespace.
- **Cannot attach:** verify user/group permissions, execution environment, attach listener/security policy, and JVM diagnostic command support.
- **`VM.log` unavailable in the process:** verify the runtime supports Unified Logging and this command; use `jcmd <PID> help` to inspect actual available commands.
- **Valid configuration but no logs visible:** check level, exact tag set, wildcards, output, whether events occurred, and whether another configuration is overriding the same output.
- **Used `gc+heap` when wanting only the gc tag:** `+` requires messages to carry both tags.
- **Used a comma as a tag combination operator:** commas create separate selections; use `+` for combined tag sets.
- **Enabled `all` or `trace` in production:** log volume can surge; narrow tags/levels and choose bounded outputs.
- **Log file grows uncontrollably:** configure `filesize` and `filecount`; check write permissions and disk space.
- **Assuming the tag list represents all valid combinations:** `-Xlog:help` lists tags; actual selections also depend on tag sets used by log sites.
- **Using output from another JDK as the baseline:** always inspect the actual runtime, especially when running in container images or different JDK vendors.

## 12. Safe Operational Workflow

- Record vendor, version, build, and binary path.
- Obtain the tag/option list from the exact JVM being checked.
- Read the active configuration before making changes.
- Start with info or debug level on a narrow tag set.
- Choose stdout/stderr or files according to the log collection system.
- When writing to files, configure rotation and size limits.
- Monitor log volume, I/O, and performance impact.
- Modify the target process only after confirming PID and understanding command impact.
- Record the initial configuration so it can be restored.
- Do not treat a static tag list from one machine as guaranteed across every environment.

## References

- [Java Launcher — Unified Logging (-Xlog), Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [jcmd — Diagnostic Commands, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [JEP 158: Unified JVM Logging](https://openjdk.org/jeps/158)

`java -Xlog:help` is the fastest way to check the logging capabilities of the exact JVM binary; `jcmd <PID> VM.log list` checks the runtime and configuration of a running process. Combining these two steps helps select tags, levels, decorators, and output options tailored to the environment while avoiding unsupported logs or generating volume beyond diagnostic needs.