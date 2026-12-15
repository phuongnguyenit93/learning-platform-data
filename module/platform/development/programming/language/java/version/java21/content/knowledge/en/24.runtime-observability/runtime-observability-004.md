# `Thread.dump_to_file` via `jcmd` and Choosing a Dump Format

## 1. What is `Thread.dump_to_file` used for?

In Java 21, `jcmd` provides the `Thread.dump_to_file` diagnostic command to write a thread dump to a file. The key feature of this command is that it lists both **platform threads and virtual threads**, making it helpful for investigating applications that use virtual threads in large numbers.

A thread dump contains information about threads and their stack traces at the time of collection. When an application hangs, responds slowly, or has too many waiting tasks, a dump helps answer questions such as:

- Which threads are running and at which stack frames?
- Which virtual threads are waiting on I/O, a lock, or a synchronizer?
- Are multiple tasks paused at the same piece of code or library call?
- Are threads waiting at the same bottleneck or spread across multiple processing layers?

This command is especially useful when virtual threads need to be observed. A traditional thread dump does not provide the same scope of visibility for large numbers of virtual threads. However, dumps from `Thread.dump_to_file` have their own specific purpose and dataset; they should not be treated as a full replacement for every type of traditional thread dump.

## 2. Identifying the Java process to dump

First, find the PID of the JVM experiencing issues:

```bash
jcmd -l
```

The command lists JVM processes that `jcmd` can discover, along with the main class and partial startup information. Once the PID is known, you can ask the JVM to display the diagnostic commands it supports:

```bash
jcmd 12345 help Thread.dump_to_file
```

Replace `12345` with the actual PID. Querying help on the target JVM itself confirms the command and options accepted by that runtime. This is a useful step when working with multiple JDK distributions or environments with different update releases.

`jcmd` must be run on the same machine as the target JVM and under the same effective user/group used to start the JVM. If the process is not found or attach is denied, check the PID, user, access permissions, and runtime environment before concluding the command is unsupported.

In containers, the PID shown on the host may differ from the PID inside the container. `jcmd -l` also does not list JVMs running in separate Docker processes in some configurations. In such cases, run `jcmd` inside the correct container or use the PID namespace seen by the target process. The dump file path must also exist and be writable within the filesystem used by the target JVM.

## 3. Generating a text dump

To generate a dump that is easy to read directly in a terminal or editor, choose the `text` format:

```bash
jcmd 12345 Thread.dump_to_file -format=text /var/tmp/app-threads.txt
```

In Java 21, the documented format values are `text` or `json`. The `text` format is suitable when operators need to open the file, search stack traces using `grep`, compare manually, or attach it to an incident report.

Example basic workflow:

1. Identify the exact PID using `jcmd -l` or a process management tool.
2. Choose an absolute path that the user running the JVM has permission to write to.
3. Run `Thread.dump_to_file -format=text`.
4. Verify the file was created and has content.
5. Record the timestamp, PID, and application condition alongside the file for easy correlation.

Avoid using a relative path if the target process's working directory has not been clearly identified. An absolute path prevents mistaking files created on the host, container, or a different working directory.

## 4. Generating a JSON dump

When automated analysis or tool processing is needed, choose JSON:

```bash
jcmd 12345 Thread.dump_to_file -format=json /var/tmp/app-threads.json
```

JSON is suitable for feeding into analysis tools, parsers, or diagnostic pipelines. For example, an internal system can read the JSON file to group threads by state, name, stack frame, or attributes exported by that JDK version.

The JSON format is useful when:

- Thousands or tens of thousands of virtual threads need to be analyzed.
- You want to filter or group threads automatically instead of reading the entire file manually.
- You want to integrate dump data into dashboards or incident investigation systems.
- You need structured data for repeated processing by scripts.

JSON does not automatically give the dump more runtime information than text. The two formats serve different reading and processing workflows; they do not change the scope of information collected by the command.

When writing a parser, verify the data against the exact JDK running and handle cases where fields are absent. Do not assume the internal JSON structure will be identical across all JDK versions or write parsers that depend on undocumented fields.

## 5. Comparing text and JSON

| Criterion | `-format=text` | `-format=json` |
|---|---|---|
| Primary target | Direct human reading | Tools or analysis programs |
| Opening in an editor | Immediately readable | May require a formatter or JSON viewer |
| Searching stack traces | Use an editor, `grep`, `findstr` | Use a parser, `jq`, or code |
| Grouping and aggregating many threads | Possible, but harder to process structurally | More convenient for structured processing |
| Automated integration | Requires text parsing | Better suited for data pipelines |
| Runtime information | Per the command's dump content | Same data scope, represented as JSON |

Quick selection rule:

- Choose **text** when an on-call operator needs to inspect stack traces immediately and share them with incident responders.
- Choose **JSON** when you need to filter, group, compare, or integrate the dump into tools.
- If you do not yet know what the receiving tool supports, verify the expected input format before collecting production dumps.

## 6. The `-overwrite` option

By default, do not assume the command will overwrite an existing file. If you intentionally want to overwrite, you can use `-overwrite`:

```bash
jcmd 12345 Thread.dump_to_file -overwrite -format=json /var/tmp/app-threads.json
```

Only use this option after confirming the old file is no longer needed. During an incident investigation, name files with the PID and timestamp so multiple snapshots can be kept and compared over time.

Example filenames:

```text
threads-12345-2026-11-16T101500Z.txt
threads-12345-2026-11-16T101530Z.txt
threads-12345-2026-11-16T101600Z.txt
```

These names are merely a naming convention. Choose a time format and timezone consistent with application logs for convenient correlation.

## 7. Information scope and dump limitations in Java 21

`Thread.dump_to_file` lists both platform threads and virtual threads. This is an advantage when an application creates many virtual threads and you need to inspect active or waiting tasks.

However, the Java 21 documentation explicitly notes that this dump does not include certain information present in traditional thread dumps, such as:

- Object addresses.
- Lock/monitor ownership information as in traditional dumps.
- JNI statistics.
- Heap statistics.

Therefore, do not rely solely on a `Thread.dump_to_file` output to conclude a monitor deadlock or fully identify which thread owns an object monitor. This command also does not replace heap dumps, GC logs, or Java Flight Recorder.

A dump is observational data for diagnostics, not a consistent snapshot of the entire JVM at a single instant. Collection does not pause the entire application in the manner of a traditional stop-the-world thread dump; thread states can change while the command is gathering information. When you need to understand progression, take multiple dumps spaced apart over time and correlate them with timestamps, logs, and metrics.

## 8. Distinguishing `Thread.dump_to_file` from `Thread.print`

The two commands serve different ways of observing:

| Command | Output method | When appropriate |
|---|---|---|
| `Thread.print` | Prints thread dump to `jcmd` output | Quick look at traditional thread information and extended options supported by the command |
| `Thread.dump_to_file` | Writes dump to a file in text or JSON format | Collecting a thread dump that includes virtual threads and saving it as an artifact for analysis |

Examples:

```bash
jcmd 12345 Thread.print
jcmd 12345 Thread.dump_to_file -format=text /var/tmp/threads.txt
jcmd 12345 Thread.dump_to_file -format=json /var/tmp/threads.json
```

If detailed lock/monitor information is needed, check the capabilities of `Thread.print` and appropriate management tools. If all virtual threads need to be seen, use `Thread.dump_to_file` per the Java 21 guide. The two commands can complement each other within the same investigation.

## 9. Workflow for capturing multiple dumps to find stuck threads

A single dump file only shows the state observed during that capture. To identify threads that are stuck for a long time or repeatedly returning to the same stack trace, collect a series of snapshots.

Example on Linux/macOS:

```bash
jcmd 12345 Thread.dump_to_file -format=text /var/tmp/threads-1.txt
sleep 10
jcmd 12345 Thread.dump_to_file -format=text /var/tmp/threads-2.txt
sleep 10
jcmd 12345 Thread.dump_to_file -format=text /var/tmp/threads-3.txt
```

Or use JSON if automated analysis is needed:

```bash
jcmd 12345 Thread.dump_to_file -format=json /var/tmp/threads-1.json
sleep 10
jcmd 12345 Thread.dump_to_file -format=json /var/tmp/threads-2.json
```

When comparing, pay attention to:

1. Which threads appear in multiple snapshots with virtually unchanged stack traces?
2. Are many virtual threads waiting at the same API, semaphore, or client pool?
3. Is the number of threads in the same state growing over time?
4. Are new tasks being created without old tasks finishing?
5. Do stack traces point to a blocking call, queue, lock, or external service?

Do not conclude a thread is stuck solely because its stack trace is identical across two snapshots. A task may legitimately wait on a database or socket for an extended period. Cross-check with request age, timeouts, pool metrics, and logs at the dependency layer.

## 10. Combining with JFR and metrics

Thread dumps show where threads are; JFR and metrics help explain what happened beforehand or why threads had to wait.

For Java 21 applications using virtual threads, you can record JFR to observe relevant events:

```bash
jcmd 12345 JFR.start name=virtual-thread-check settings=profile duration=2m filename=/var/tmp/virtual-thread-check.jfr
```

After the recording finishes, you can view virtual thread events:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed /var/tmp/virtual-thread-check.jfr
```

JFR adds information about virtual thread lifecycles, pinning, and runtime events. When investigating slow requests, also combine:

- Request latency and the age of currently running requests.
- Number of tasks waiting in an executor or semaphore.
- Database pool: active, idle, pending, and acquisition timeouts.
- HTTP client: pending requests, timeouts, connection errors, and response times.
- GC pauses, allocation rate, and heap occupancy if memory pressure is suspected.
- Distributed traces to identify which span accounts for most of the duration.

Do not use thread dumps to replace database, HTTP client, or external system metrics. A virtual thread may be waiting in a JDBC call, while the actual root cause is a database lock wait or connection pool exhaustion.

## 11. Common errors when using `Thread.dump_to_file`

| Error or misconception | Cause | Resolution |
|---|---|---|
| `jcmd -l` does not see the JVM in a container | PID namespace or process is in a separate Docker process | Run `jcmd` inside the container or identify the PID in the correct namespace |
| Attach denied | Different effective user/group or attach restrictions | Run as the proper user and check environment permissions |
| Cannot create file | Path does not exist, lacks write permission, or filesystem is full | Use a writable absolute path and check disk space |
| File already exists | Command was not instructed to overwrite | Use a new filename or `-overwrite` when genuinely needed |
| Using `-format=plain` on Java 21 | Java 21 documented values are `text` or `json` | Use `-format=text` or `-format=json` |
| No lock ownership visible in dump | `Thread.dump_to_file` does not contain lock information like a traditional dump | Collect additional dumps/tools with appropriate lock information |
| JSON parser fails after upgrading JDK | Data structure can change across versions | Check the runtime's schema/format and make parsers tolerant of optional fields |
| Dump is too large | Application has very many virtual threads | Use JSON and filtering tools; save the file where there is sufficient storage |
| Concluding deadlock from one snapshot | Dump does not perform deadlock detection and is not a consistent snapshot | Cross-check multiple snapshots, lock diagnostics, and resource metrics |

## 12. Protecting dump files

Thread dumps can contain thread names, class names, internal packages, file paths, URLs, queue names, request information, or data embedded in task names. Therefore:

- Store dumps in a directory where only necessary operators have read permission.
- Do not automatically upload dumps to tickets or external services without checking data policies.
- Do not overwrite snapshots being used as investigation evidence.
- Delete or archive according to the system's retention period.
- When sharing for support, review for sensitive information in thread names, stack traces, and paths.

For applications with tens or hundreds of thousands of virtual threads, dump files can be large. Ensure sufficient disk space before collecting, especially in containers with limited ephemeral storage.

## 13. Format selection and collection checklist

Before running the command, verify:

1. Have you identified the exact PID of the Java 21 JVM?
2. Is `jcmd` running on the same machine/container and under the right user/group?
3. Does the output path exist, have write permissions, and have enough space?
4. Does the investigator need to read directly, or is a parser/automated tool needed?
5. Have you chosen `-format=text` or `-format=json` to match the need?
6. Does the output file already exist; is `-overwrite` needed?
7. Do you need to collect multiple snapshots for comparison?
8. Are `Thread.print`, JFR, GC logs, database/HTTP metrics, or distributed traces also needed?
9. Is the dump file stored and shared in accordance with security policy?

## 14. Official References

- [Java SE 21 — Virtual Threads, Viewing Virtual Threads in jcmd Thread Dumps](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): how to create `text` and `json` dumps, the scope of listed threads, and information limitations.
- [Java SE 21 — The `jcmd` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): how to identify PIDs, send diagnostic commands, attach requirements, and `jcmd` syntax.
- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): platform thread and virtual thread models.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual thread design and observability tools in Java 21.

In Java 21, use `jcmd <pid> Thread.dump_to_file -format=text <file>` when direct stack trace reading is needed, or `-format=json` when structured analysis is required. This command lists both platform and virtual threads, but does not contain full lock, JNI, or heap information like a traditional dump. Identify the right process and file write permissions, collect multiple snapshots when progression tracking is needed, and combine with JFR and metrics to find the root cause rather than drawing conclusions from a single dump.
