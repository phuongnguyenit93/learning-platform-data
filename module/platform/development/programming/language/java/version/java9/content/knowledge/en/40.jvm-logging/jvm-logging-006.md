# Monitoring GC and Class Loading with the Right Tags

## Objectives

After this lesson, you will be able to:

- Enable Unified JVM Logging using the `-Xlog` option.
- Choose the right tags to monitor Garbage Collection (GC), class loading, class unloading, and class initialization.
- Distinguish tags, tag sets, wildcards, and log levels.
- Choose suitable outputs, decorators, and log rotation for real runtime environments.
- Enable or modify logging configuration while the JVM is running using `jcmd VM.log`.
- Read logs to investigate GC pauses, heap changes, and class loader issues.
- Use current syntax on modern JDKs and identify legacy GC logging flags that need replacement.

## 1. What Is Unified JVM Logging?

Unified JVM Logging is the common logging system of the HotSpot JVM. Before Java 9, many JVM components used separate logging flags. Java 9 introduced Unified Logging via JEP 158; JEP 271 migrated GC logging onto this same system.

Primary configuration uses the command-line option:

~~~bash
java -Xlog:gc*=info,class+load=info -jar app.jar
~~~

The example above instructs the JVM to log:

- Events whose tag set contains the `gc` tag, at level `info` or higher.
- Events whose tag set consists strictly of `class` and `load`, at level `info` or higher.

Unified logging continues to be used in current JDKs. Tag names and tag combinations may vary by version, vendor, and VM type. Verify against the exact deployed JVM using `java -Xlog:help` before placing a configuration into production.

**Scope:** `-Xlog` is a HotSpot/OpenJDK VM option. Other JVMs may provide their own logging mechanisms.

## 2. Structure of the -Xlog Option

General syntax:

~~~text
-Xlog[:[tag-selection][:[output][:[decorators][:output-options]]]]
~~~

A configuration consists of four parts:

| Part | Role | Example |
|---|---|---|
| Tag selection | Selects events and verbosity level | `gc*=info` |
| Output | Selects where logs are written | `file=logs/gc.log` |
| Decorators | Prepends metadata before log content | `uptime,level,tags` |
| Output options | Configures file writing and rotation | `filecount=5,filesize=10M` |

Complete example:

~~~bash
-Xlog:gc*=info:file=logs/gc.log:uptime,level,tags:filecount=5,filesize=10M
~~~

Reading from left to right:

1. Select all tag sets containing `gc`.
2. Write to file `logs/gc.log`.
3. Add uptime, level, and tag set to each line.
4. Rotate files at a threshold of roughly 10 MB and keep 5 rotated files.

If output is omitted, logs default to `stdout`. If decorators are omitted, the JVM defaults to `uptime`, `level`, and `tags`.

## 3. Understanding Tags, Tag Sets, and Levels

Every JVM log message has a level and a tag set.

### 3.1. Tags and tag sets

Tags indicate which component or event type the log relates to. Examples:

- `gc`: Garbage Collection.
- `class`: class-related activity.
- `load`: class loading events.
- `unload`: class unloading events.
- `init`: class initialization.
- `heap`: heap information.
- `phases`: processing phases.
- `ref`: reference processing.

A tag set can contain multiple tags. The `+` sign selects tags that must appear together:

~~~bash
-Xlog:gc+ref=debug
~~~

This configuration selects tag sets containing both `gc` and `ref`. Logs tagged only `gc` or only `ref` do not match.

A comma separates multiple independent selectors:

~~~bash
-Xlog:gc,class+load=info
~~~

This configuration selects logs with tag `gc` or tag set `class+load`. The comma does not mean a single tag set containing both groups.

### 3.2. Wildcard

Without a wildcard, a selector matches the exact tag set. The `*` sign expands the selector to match tag sets containing the stated tags.

~~~bash
-Xlog:gc=info
~~~

Selects only the exact `gc` tag set.

~~~bash
-Xlog:gc*=info
~~~

Selects tag sets containing `gc`, such as `gc`, `gc,heap`, or `gc,phases`, if emitted by the current JVM.

Wildcards are useful for an overall GC investigation because many detailed logs include additional sub-tags.

### 3.3. Log levels

Current levels:

| Level | Verbosity |
|---|---|
| `off` | Disables logs matching the selector |
| `trace` | Very detailed |
| `debug` | Detailed for investigation |
| `info` | Commonly used operational info |
| `warning` | Warnings |
| `error` | Errors |

A selector set to `info` receives logs at `info` and more severe levels such as `warning` and `error`. Raise to `debug` or `trace` only when investigating specific details, as log volume can grow considerably.

## 4. Choosing Tags to Monitor Garbage Collection

GC logging helps answer questions such as:

- When did GC occur and what triggered it?
- How many collections occurred and how long were the pauses?
- How did heap usage change before and after GC?
- Which phase is consuming the most time?
- Are there signs of allocation pressure or heap not being reclaimed as expected?

### 4.1. Starting with the gc tag

~~~bash
java -Xlog:gc=info -jar app.jar
~~~

This is a compact configuration to view major GC events. Logs typically show collection type, cause, duration, and related capacity figures.

### 4.2. Monitoring tag sets containing gc

~~~bash
java -Xlog:gc*=info -jar app.jar
~~~

Use when a broader picture is needed. Depending on the collector and JVM version, logs may include detailed groups for heap, phases, references, regions, metaspace, or collector ergonomics decisions.

### 4.3. Choosing detail by issue

Useful selectors on current HotSpot JVMs:

| Selector | Purpose |
|---|---|
| `gc+heap=debug` | Track heap information around GC events |
| `gc+phases=debug` | View timing and activity of GC phases |
| `gc+ref=debug` | Investigate reference processing |
| `gc+ergo*=debug` | View GC decisions and heuristics |
| `gc+age*=debug` | Investigate object age info when emitted by the collector |

Combined example:

~~~bash
-Xlog:gc=info,gc+heap=debug,gc+phases=debug
~~~

Do not enable all tags at `trace` for long periods. Start with `gc=info`, identify the area needing investigation, and raise the level for the specific tag.

Sub-tags and log sites depend on the collector. Check `-Xlog:help` and test on the exact running JDK/collector before relying on a particular selector.

## 5. Monitoring Class Loading with the Right Tags

Class loading is the process where the JVM loads class definitions into the runtime. They can come from the classpath/module path, JARs, custom class loaders, generated classes, or other runtime mechanisms.

### 5.1. Monitoring loaded classes

~~~bash
java -Xlog:class+load=info -jar app.jar
~~~

The `class+load` tag set focuses on class loading events. Logs usually include the class name, class loader, and class source when provided by the JVM.

Use when investigating:

- Which JAR or location a class came from.
- Why a custom class loader is loading classes.
- Why the same class name appears in multiple class loaders.
- Why startup loads many classes or unexpected classes.

If more detail is needed, try:

~~~bash
-Xlog:class+load=debug
~~~

### 5.2. Distinguishing load, unload, and init

These three activities are related but not identical:

| Tag set | Meaning |
|---|---|
| `class+load` | The JVM loads the class definition |
| `class+unload` | The JVM unloads the class definition when eligible |
| `class+init` | The JVM initializes the class, e.g., running static initializers |

Example monitoring both class loading and unloading:

~~~bash
-Xlog:class+load=info,class+unload=info
~~~

If static initialization timing or order is suspected, add:

~~~bash
-Xlog:class+init=info
~~~

A loaded class is not necessarily initialized immediately. Nor is a class unloaded immediately when the application stops using it; the class loader must become unreachable and the JVM must perform an appropriate collection cycle.

## 6. Combining GC and Class Loading in One Configuration

To monitor both types of events:

~~~bash
java -Xlog:gc*=info,class+load=info -jar app.jar
~~~

If logs need to be separated for easier analysis and retention:

~~~bash
java \
  -Xlog:gc*=info:file=logs/gc.log:uptime,level,tags:filecount=5,filesize=20M \
  -Xlog:class+load=info:file=logs/class-load.log:uptime,level,tags:filecount=5,filesize=20M \
  -jar app.jar
~~~

Two separate outputs help:

- Analyze GC without filtering out class loading lines.
- Keep separate rotation policies per file.
- Easily ship each file to a log collection system.
- Reduce noise when comparing timelines.

If multiple `-Xlog` directives target the same output, a later configuration may replace an earlier one in appearance order. Check the final output with `-Xlog:help` and startup logs to avoid accidentally overwriting selectors.

## 7. Choosing Output, Decorators, and Rotation

### 7.1. Output

Basic outputs:

- `stdout`: writes to standard output.
- `stderr`: writes to standard error.
- `file=filename`: writes to a file.

Examples:

~~~bash
-Xlog:gc*=info:stderr
~~~

Writes GC logs to standard error.

~~~bash
-Xlog:gc*=info:file=logs/gc.log
~~~

Writes GC logs to a file. Ensure the directory exists and the process has write permissions.

### 7.2. Decorators

Decorators add context to the beginning of each log line:

| Decorator | Meaning |
|---|---|
| `time` | Date and time |
| `utctime` | UTC time |
| `uptime` | Time since JVM startup |
| `pid` | Process ID |
| `tid` | Thread ID |
| `level` | Log level |
| `tags` | Tag set |

Example:

~~~bash
-Xlog:gc*=info:stdout:time,uptime,pid,level,tags
~~~

An illustrative log line:

~~~text
[2026-11-07T10:15:21.120+0000][12.345s][1234][info][gc] GC(7) Pause Young ...
~~~

This illustrates the format; actual timestamps, PID, GC ID, and content depend on the run.

### 7.3. File rotation

Example:

~~~bash
-Xlog:gc*=info:file=logs/gc.log:uptime,level,tags:filecount=5,filesize=20M
~~~

- `filesize=20M`: target size before rotating the file.
- `filecount=5`: keeps up to 5 rotated files, in addition to the active file.
- Actual size may be approximate rather than an exact boundary.

Rotation bounds log disk usage. Set retention according to disk capacity, GC frequency, and incident investigation requirements.

## 8. Changing Logging While the JVM Is Running with jcmd

It is not always possible to restart an application to add JVM flags. The `VM.log` diagnostic command lets you inspect and change Unified Logging configuration while the process is running.

List JVMs:

~~~bash
jcmd -l
~~~

View current log configuration:

~~~bash
jcmd <pid> VM.log list
~~~

Enable GC and class-load logging on stdout:

~~~bash
jcmd <pid> VM.log output=stdout what="gc*=info,class+load=info" decorators="uptime,level,tags"
~~~

Where:

- `<pid>` is the process ID of the target JVM.
- `output` specifies the output to configure.
- `what` selects tag sets and levels.
- `decorators` selects metadata prepended to log lines.

`jcmd` must run on the same machine as the target JVM and under the same effective user/group ID that started the JVM. Some container environments or OS permissions may restrict attach capability.

After making changes, run again:

~~~bash
jcmd <pid> VM.log list
~~~

to verify the actual configuration.

## 9. Complete Example: Triggering Class Loading and GC Events

Create **JvmUnifiedLoggingDemo.java**:

~~~java
public final class JvmUnifiedLoggingDemo {

    private static volatile Object allocationSink;

    public static void main(String[] args) throws Exception {
        // Ask the JVM to load several classes at runtime.
        Class<?> zipClass =
                Class.forName("java.util.zip.GZIPInputStream");
        Class<?> instantClass =
                Class.forName("java.time.Instant");

        // Allocate objects to demonstrate allocation pressure.
        // Assign to a volatile field so allocations remain observable.
        for (int i = 0; i < 32; i++) {
            allocationSink = new byte[512 * 1024];
        }
        allocationSink = null;

        // Request GC; the JVM may ignore this if explicit GC is disabled.
        System.gc();

        System.out.println("loaded = " + zipClass.getName());
        System.out.println("loaded = " + instantClass.getName());
        System.out.println("explicit GC requested");
    }
}
~~~

Create the output directory and compile with JDK 17:

~~~bash
javac --release 17 -Xlint:all -d out JvmUnifiedLoggingDemo.java
~~~

Before running, create the log directory. On Linux/macOS run `mkdir -p logs`; in Windows PowerShell run `New-Item -ItemType Directory -Force logs`.

Run with both tag groups writing to a single file:

~~~bash
java \
  -Xlog:gc*=info,class+load=info:file=logs/jvm.log:uptime,level,tags:filecount=5,filesize=10M \
  -cp out JvmUnifiedLoggingDemo
~~~

Program stdout:

~~~text
loaded = java.util.zip.GZIPInputStream
loaded = java.time.Instant
explicit GC requested
~~~

The file `logs/jvm.log` may contain lines similar to:

~~~text
[0.0xxs][info][class,load  ] JvmUnifiedLoggingDemo source: file:/...
[0.1xxs][info][class,load  ] java.util.zip.GZIPInputStream source: jrt:/java.base
[0.2xxs][info][gc     ] Using G1
[0.3xxs][info][gc     ] GC(0) Pause Full ...
~~~

The lines above only illustrate format and tag sets. Actual collector name, GC numbers, timings, class loading order, and log contents depend on the JDK, collector, heap, and execution environment.

Quickly inspect the log file in Windows PowerShell:

~~~powershell
Select-String -Path logs/jvm.log -Pattern '\[gc'
Select-String -Path logs/jvm.log -Pattern '\[class,load'
~~~

On Linux/macOS:

~~~bash
grep '\[gc' logs/jvm.log
grep '\[class,load' logs/jvm.log
~~~

`System.gc()` is only a hint. It may not trigger a collection if explicit GC is disabled or the runtime decides not to perform one. Do not use it to force GC in production or assume every call causes a full collection.

The example uses Java 9-compatible APIs and syntax. You can verify compilation with:

~~~bash
javac --release 9 -Xlint:all -d out9 JvmUnifiedLoggingDemo.java
~~~

The `-Xlog` option has also existed since Java 9 and remains present in modern JDKs.

## 10. Reading Logs to Find Root Causes

### 10.1. When GC pauses increase

Start from `gc=info` or `gc*=info`, then examine:

- Has collection frequency spiked suddenly?
- In which collection type did pause time increase?
- Does heap usage after GC drop as expected?
- Are there multiple back-to-back collections in a short span?
- Did traffic, allocation rate, or heap configuration change around the same time?

If you need to understand which phase takes time, add `gc+phases=debug`. If heap occupancy is needed, try `gc+heap=debug`.

A single log entry is not enough to conclude a memory leak. Correlate with heap usage, allocation rate, GC metrics, application load, and data across multiple cycles.

### 10.2. When startup is slow or class loading looks abnormal

Use `class+load=info` to see which classes are loaded and their sources. Look for:

- Classes coming from unexpected JARs or modules.
- The same class name appearing from different loaders.
- Many classes generated dynamically or loaded repeatedly during startup.
- Class loading timestamps matching slow startup phases.

If slow static initializers are suspected, also enable `class+init=info`. Class loading and class initialization are two distinct activities; logging one tag does not replace the other.

### 10.3. When class unloading is not happening

Use:

~~~bash
-Xlog:class+unload=info,gc*=info
~~~

Class unloading depends on class loader reachability and GC decisions. Seeing no unload lines over a short interval does not automatically prove a memory leak.

## 11. Costs and Limits When Enabling Logs

- `info` is usually suitable for starting operational investigations.
- `debug` and `trace` can generate much more data, increasing I/O and affecting performance.
- `gc*=info` is broader than `gc=info`, so files can grow rapidly.
- `class+load=info` can produce many lines when applications load large numbers of classes.
- Log files may contain internal paths, class names, JAR names, and environment details. Apply appropriate access permissions and retention policies.
- Log formats may differ across JDK versions and collectors. Legacy parsers built for pre-Java 9 GC formats may need updates.
- Tag sets are not identical across all HotSpot builds. Always verify with `-Xlog:help`.

Asynchronous logging can be enabled with:

~~~bash
-Xlog:async
~~~

Async logging uses a bounded intermediate buffer. When the buffer fills up, drop mode may discard logs; stall mode may make logging threads wait. Weigh the trade-off between log completeness and application impact before enabling it.

## 12. Legacy Flags to Replace

GC logging was migrated to Unified Logging in Java 9. On modern JVMs, use `-Xlog` instead of legacy GC logging flags.

| Legacy flag | Current configuration |
|---|---|
| `-XX:+PrintGC` | `-Xlog:gc` |
| `-XX:+PrintGCDetails` | `-Xlog:gc*` |
| `-Xloggc:gc.log` | `-Xlog:gc:file=gc.log` |
| `-verbose:class` | `-Xlog:class+load=info,class+unload=info` |

Legacy flags like `-XX:+PrintGC` and `-XX:+PrintGCDetails` were deprecated during the transition. `-Xloggc` is also a deprecated option on modern JDKs. Do not build new configurations based on them.

The new GC log format may differ from legacy logs. If systems rely on scripts or parsers expecting pre-Java 9 GC formats, test and update parsers before upgrading the runtime.

## 13. Common Pitfalls

### Using a comma instead of a plus sign

`gc,class+load` selects two independent selectors. `gc+class+load` requires all three tags in the same tag set. Choose carefully according to intent.

### Thinking gc=info covers all GC details

`gc=info` selects strictly the `gc` tag set. To include tag sets containing `heap`, `phases`, or other sub-tags, consider the wildcard `gc*=info`.

### Confusing class loading with class initialization

`class+load` logs class loading events; `class+init` tracks class initialization. When investigating startup, both may be needed.

### Leaving debug or trace enabled across all tags for too long

Log volume and I/O overhead can spike sharply. Bound tags, levels, and duration.

### Logging to a file without rotation

Logs can fill the disk. Configure `filesize` and `filecount`, then monitor actual disk usage.

### Assuming all JVMs share the exact same tags

Tag sets depend on VM and version. Run `java -Xlog:help` on the exact runtime to confirm.

### Treating a single GC line as proof of a memory leak

GC logs are only one observation source. Analyze post-GC heap trends, allocations, load, and time across multiple cycles before concluding.

### Using pre-Java 9 GC logging flags on new setups

Use `-Xlog` and verify parsers against current formats.

## 14. Checklist

- [ ] Identified the exact JVM/HotSpot version running.
- [ ] Checked tags and levels using `java -Xlog:help`.
- [ ] Used `gc=info` or `gc*=info` according to required visibility.
- [ ] Used `class+load=info` to monitor class loading.
- [ ] Distinguished `class+load`, `class+unload`, and `class+init`.
- [ ] Selected appropriate output and decorators.
- [ ] Configured file rotation if writing logs to disk.
- [ ] Know how to view and change configuration via `jcmd VM.log`.
- [ ] Considered overhead before enabling `debug`, `trace`, or broad wildcards.
- [ ] Updated parsers if legacy GC log formats are no longer compatible.
- [ ] Avoided legacy/deprecated logging flags in new configurations.
- [ ] Verified logs on the exact JDK and collector being deployed.

## 15. References

- [Java SE 25: The java Command – Unified Logging](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html)
- [Java SE 25: The jcmd Command – VM.log](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [JEP 158: Unified JVM Logging](https://openjdk.org/jeps/158)
- [JEP 271: Unified GC Logging](https://openjdk.org/jeps/271)
- [Oracle JDK 9: What's New for JVM Tuning](https://docs.oracle.com/javase/9/whatsnew/)
- [Oracle Migration Guide: Changes to GC Log Output](https://docs.oracle.com/en/java/javase/17/migrate/migrating-jdk-8-later-jdk-releases.html)
