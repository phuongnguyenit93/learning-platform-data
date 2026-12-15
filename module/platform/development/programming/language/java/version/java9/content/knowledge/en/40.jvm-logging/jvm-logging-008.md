# Adjusting JVM Logging Configuration at Runtime via Diagnostic Command

## Objectives

Within **JVM Logging**, Java 9 introduced Unified Logging to record information from virtual machine components such as garbage collection, class loading, the compiler, and the runtime. Configuration can be set at startup with **-Xlog**, or adjusted while the JVM is running using the diagnostic command **jcmd <PID> VM.log**.

This article focuses on using the supported diagnostic command to inspect the current log configuration, enable an additional log group, choose verbosity levels, route logs to a file, configure rotation, change decorators, and disable logging when needed. Examples use current Unified Logging syntax on JDK 17+ and were verified on JDK 24; JDK 26 documentation continues to describe the same **VM.log** command.

## 1. Unified Logging and the Scope of VM.log

Unified Logging is the **JVM**'s logging system. Each log event has:

- **Tag set**: the component or topic emitting the event, e.g., **gc**, **class**, **jit**, **os**.
- **Level**: verbosity level, from **error**, **warning**, **info**, **debug** to **trace**; **off** disables a log selection.
- **Output**: where logs are written, such as **stdout**, **stderr**, or a file.
- **Decorators**: metadata prepended to each log message, such as uptime, timestamp, PID, thread ID, level, and tags.

**jcmd <PID> VM.log** controls HotSpot JVM Unified Logging. It does not modify configurations of application loggers such as SLF4J, Logback, Log4j, or **java.util.logging**; those systems maintain separate configurations.

Keep in mind that configurations changed via **jcmd** apply only to the running process. Upon application restart, either re-apply via command or place the corresponding configuration on the **-Xlog** command line.

## 2. Finding the Right JVM and Checking Supported Commands

Before sending a diagnostic command, identify the exact target process.

List JVMs visible on the machine:

```bash
jcmd -l
```

Output shows PIDs and main class names. Pick the PID of the application under investigation; never send commands to a guessed PID or another process's PID.

Check the diagnostic commands supported by the target JVM:

```bash
jcmd <PID> help
jcmd <PID> help VM.log
```

The second command prints the description, syntax, and options of **VM.log**. Available commands can differ across JVMs, JDK releases, and execution environments. Therefore, check the help output of the exact process before applying commands.

**jcmd** must run on the same machine as the target JVM and under the same effective user/group that launched the JVM. If attach permissions are lacking or the PID is not visible in the tool's process namespace, the command may fail. In containers, the PID shown on the host and the PID inside the container may differ; identify the PID in the proper namespace.

## 3. VM.log Options

General syntax:

```bash
jcmd <PID> VM.log [options]
```

Options are passed in **key=value** or **key** form:

| Option | Purpose |
|---|---|
| **output** | Selects the name or index of the log output to configure; e.g., **stdout**, **stderr**, **#0**, or **file=...** |
| **output_options** | Configures output settings, such as file size and rotated file count |
| **what** | Selects tag sets and levels to record |
| **decorators** | Selects metadata prepended before log messages |
| **list=true** | Lists current log configuration and available tags, levels, and decorators |
| **rotate=true** | Requests the JVM to rotate log outputs that support rotation |
| **disable=true** | Disables all logging and clears the current log configuration |

You can view the configuration before changing it:

```bash
jcmd <PID> VM.log list=true
```

Output typically lists outputs by index, such as **#0** for stdout and **#1** for stderr. A file output added later will also appear with its own index. Use **list=true** to check actual configuration rather than assuming output indices or states.

## 4. Selecting Tags and Levels with what

The **what** value uses Unified Logging tag selection syntax:

```text
tag[+tag...][*][=level]
```

Some examples:

| Value | Meaning |
|---|---|
| **gc=info** | Log garbage collection information |
| **gc=debug** | Log GC at debug verbosity |
| **gc+heap=debug** | Debug logs for the combined gc and heap tag group |
| **class+load=info** | Monitor class loading events |
| **safepoint=info** | Record safepoint information |
| **all=warning** | Select logs from all tag sets at warning level and above |

Multiple selections can be specified, separated by commas. Tags combined with **+** require log events to match that tag combination; **\*** acts as a wildcard to match broader tag sets.

Current levels include **off**, **trace**, **debug**, **info**, **warning**, and **error**. Higher verbosity can produce larger log volumes. When investigating an issue, start with narrow tags and levels, then increase detail only as needed.

**VM.log list=true** displays the tags and levels supported by the target JVM. Use that list to avoid specifying tags that do not exist in the running JVM build.

## 5. Writing Runtime Logs to a File and Configuring Rotation

Example enabling GC debug logging into a dedicated file:

```bash
jcmd <PID> VM.log output="file=/var/log/myapp/gc-runtime.log" what="gc=debug" decorators="uptime,level,tags" output_options="filecount=5,filesize=10M"
```

Meaning:

- **output="file=..."** creates or configures a file output.
- **what="gc=debug"** selects GC logs at debug level.
- **decorators="uptime,level,tags"** prepends uptime, level, and tag set to each line.
- **output_options="filecount=5,filesize=10M"** requests retaining up to five files in rotation with a target size of roughly 10 MB per file.

The path must exist or be creatable by the JVM under its process permissions. The user running the JVM needs write permission to the target directory. On Windows, replace the example path with a valid system file path, such as **file=C:\logs\gc-runtime.log**.

After configuring, verify again:

```bash
jcmd <PID> VM.log list=true
```

In the list, verify that the file output, tag selection, decorators, and output options match expectations. If an existing output needs adjustment, use the name or index shown in the list, such as **output=#2**.

## 6. Changing Decorators and Outputs

Decorators add context to log messages. Common values:

| Decorator | Information |
|---|---|
| **time** | Current time in ISO-8601 format |
| **utctime** | UTC time |
| **uptime** | Time elapsed since JVM startup |
| **pid** | Process ID |
| **tid** | Thread ID |
| **level** | Level of the log event |
| **tags** | Tag set of the log event |
| **hostname** | Host name |

Example configuring an existing output to log GC info with timestamp and PID:

```bash
jcmd <PID> VM.log output=#0 what="gc=info" decorators="time,pid,level,tags"
```

**none** removes decorators:

```bash
jcmd <PID> VM.log output=#0 decorators=none
```

Outputs can have independent tag selections and decorators. If an output already has multiple configurations, read the **list=true** result after each change to make sure only the intended output was modified.

## 7. Rotating and Disabling Logging

When requesting the JVM to rotate log outputs:

```bash
jcmd <PID> VM.log rotate=true
```

This command applies to log outputs that support rotation. For file outputs, size-based and file-count rotation are additionally controlled by **output_options**.

To disable all logging and clear the current configuration:

```bash
jcmd <PID> VM.log disable=true
```

This is a sweeping operation: it turns off JVM logging and clears the log configuration, including default configurations. Use it only when the intent is to stop all logs; if you only want to reduce one log group, reconfigure **what** for the corresponding output instead of disabling everything.

After making changes, run **jcmd <PID> VM.log list=true** to check the final state.

## 8. Complete Operational Workflow

Suppose a Java application is running and needs extra GC logging collected for a period of time:

1. Run **jcmd -l** to locate the PID.
2. Run **jcmd <PID> help VM.log** to verify available commands and options.
3. Run **jcmd <PID> VM.log list=true** to record the initial configuration.
4. Add a file output with **what="gc=debug"** and suitable rotation.
5. Verify again using **list=true**.
6. Observe the log file while the application continues running.
7. Once sufficient data is gathered, use **rotate=true** if you want to seal the current file.
8. Restore the recorded configuration after completing the investigation.

Example command sequence on Linux:

```bash
jcmd -l
jcmd 12345 help VM.log
jcmd 12345 VM.log list=true
jcmd 12345 VM.log output="file=/var/log/myapp/gc-runtime.log" what="gc=debug" decorators="uptime,level,tags" output_options="filecount=5,filesize=10M"
jcmd 12345 VM.log list=true
jcmd 12345 VM.log rotate=true
```

Replace **12345** with the actual PID. Example commands operate on the target JVM; never blindly run illustrative PIDs on a live system.

## 9. Java Example to Test Diagnostic Commands

Create a JVM that stays alive long enough and deliberately triggers several GC events to provide observable data. This is a standalone test program, not application logging configuration code:

```java
public class GcLogProbe {
    public static void main(String[] args) throws InterruptedException {
        System.out.println("PID=" + ProcessHandle.current().pid());

        for (int i = 0; i < 30; i++) {
            System.gc();
            Thread.sleep(1000);
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -Xlint:all GcLogProbe.java
java GcLogProbe
```

The program prints its PID and continues running for roughly 30 seconds. In another terminal, using the printed PID:

```bash
jcmd <PID> VM.log list=true
jcmd <PID> VM.log output="file=gc-runtime.log" what="gc=info" decorators="uptime,level,tags" output_options="filecount=2,filesize=1M"
jcmd <PID> VM.log list=true
```

The file **gc-runtime.log** will contain GC events generated after the output is configured. The example uses **System.gc()** to produce events; runtime environments may disable explicit GC, so do not treat results from this probe as a guarantee of GC frequency in real applications.

## 10. Startup Configuration vs. Runtime Adjustment

There are two points at which Unified Logging can be configured:

| Approach | When applied | Tool |
|---|---|---|
| Startup configuration | At JVM creation | **-Xlog** option on the java command |
| Runtime configuration | While JVM is running | Diagnostic Command **jcmd <PID> VM.log** or JMX |

Startup configuration example:

```bash
java -Xlog:gc=info:file=gc.log:uptime,level,tags -jar app.jar
```

Post-startup adjustment example:

```bash
jcmd <PID> VM.log output="file=gc-runtime.log" what="gc=info" decorators="uptime,level,tags"
```

JVM documentation allows runtime logging control via Diagnostic Commands; diagnostic commands are also exposed as MBeans, allowing configuration changes via JMX when management infrastructure is properly set up.

Runtime configuration affects only the running process. If the same configuration is needed across restarts, add the corresponding selection to the startup configuration or service launch scripts.

## 11. Scope, Permissions, and Common Pitfalls

- **PID not found**: check **jcmd -l**, user permissions, and container namespaces.
- **VM.log unavailable**: run **jcmd <PID> help** on the exact JVM; command availability depends on implementation and version.
- **Attach denied**: use the same machine and effective user/group as the JVM process; check security policies and environment permissions.
- **No new logs appearing**: verify tags, level, output, file write permissions, and configuration via **list=true**.
- **Log file too large**: narrow **what**, lower level from debug/trace to info or warning, and set **filesize**/**filecount**.
- **No logs in file**: verify the file output was actually added and not confused with stdout/stderr outputs.
- **Disabling logging too broadly**: **disable=true** clears the entire configuration; use only when intending to stop all JVM logging.
- **Confusing JVM logs with application logs**: **VM.log** does not alter configurations for Logback, Log4j, SLF4J, or **java.util.logging**.
- **Using unsupported tags**: view tag and level lists via **VM.log list=true** or **-Xlog:help** on the exact JDK.

Enable detailed logging only within the necessary scope and for an appropriate duration. Debug or trace levels can increase file size and overhead; monitor disk space, log access permissions, and procedures for reverting configuration after investigation.

## Conclusion

To adjust Unified Logging while the JVM is running, identify the correct PID, check **help VM.log**, inspect the configuration with **list=true**, and choose the needed output, tags, levels, and decorators. Use **output_options** to manage log files, **rotate=true** to rotate logs, and **disable=true** only when all logging must stop.

**jcmd <PID> VM.log** is the current diagnostic command for JVM logging. Verifying configuration after every change and restoring state once investigation finishes helps capture sufficient data while keeping generated log volume under control.

## References

- [JDK 26 — The jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [JDK 26 — The java Command: Unified Logging](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [JDK 26 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)