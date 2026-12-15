# Reading Thread Dumps with Virtual Thread Support Using JDK 21 Tools

A virtual thread is a `Thread` managed by the Java runtime, not permanently bound to an OS thread. Because a single JVM can run thousands or millions of virtual threads, traditional thread dumps focused on platform threads cannot fully represent the activity of an application using virtual threads.

In JDK 21, the appropriate tool to capture a dump including virtual threads is the `jcmd <pid> Thread.dump_to_file` command. This command writes a thread dump to a file in text or JSON format, including both platform threads and virtual threads. JSON is suited for analysis tools; text is convenient for manual reading. You should understand the limitations of this dump: it does not provide all the lock information, object addresses, JNI, or heap statistics present in traditional thread dumps.

## 1. Why is a separate thread dump needed for virtual threads?

Traditional thread dumps are commonly captured using `jstack` or `jcmd <pid> Thread.print`. On JDK 21, these tools do not fully list virtual threads. A virtual thread may be waiting on I/O and unmounted from its carrier; in that case, the OS only sees the platform thread/carrier and does not see all the waiting Java tasks.

`jcmd <pid> Thread.dump_to_file` was added to observe both platform threads and virtual threads. It is useful when investigating:

- Slow or hung requests in thread-per-request applications.
- Many virtual threads waiting on a socket or a synchronization condition.
- Tasks not completing even though active platform thread count is low.
- Discrepancy between concurrent request count and carrier thread count.
- Tasks stuck at a specific call stack, library, or wait point.

A thread dump is a point-in-time state snapshot, not an execution history. If you need to know how long a virtual thread waited, when it was unparked, or during what interval it was pinned, combine thread dumps with Java Flight Recorder (JFR).

## 2. Distinguishing virtual threads and carriers in a dump

A virtual thread is the application's unit of execution. A carrier is the platform thread onto which the runtime mounts a virtual thread to execute code. When a virtual thread unmounts while waiting, the carrier can run another virtual thread.

Therefore:

- A carrier does not represent a fixed request throughout its entire lifecycle.
- A virtual thread can run on multiple different carriers at different times.
- When a virtual thread unmounts, it still exists and may be waiting on I/O or synchronization.
- The number of carriers in a dump does not reflect the total number of virtual threads in the application.

When reading a dump, look for the name, ID, state, and stack trace of the virtual thread to understand what the request/task is doing. Do not deduce that a virtual thread does not exist simply because it does not appear in the OS thread list.

## 3. Prerequisites for running jcmd

`jcmd` is a diagnostic tool included with the JDK. Use the tool from a JDK compatible with the target process's runtime. Before running, verify:

1. The machine running `jcmd` is the machine hosting the target JVM.
2. The user running `jcmd` has the same effective user and group as the target JVM process.
3. The PID belongs to the exact Java process to investigate.
4. The destination file path is writable by the JVM process and has enough disk space.
5. JVM attach permission is not disabled by operational configuration.

In container environments, the PID seen from the host may differ from the PID inside the container. Execute the command within the same container or the same PID namespace as the target JVM to avoid targeting the wrong process.

## 4. Finding the JVM PID

Run `jcmd -l` to list Java processes visible to the tool:

```bash
jcmd -l
```

Example output:

```text
18420 com.example.OrderApplication
19208 com.example.WorkerApplication
```

If the application to investigate is `OrderApplication`, use PID `18420` in subsequent commands. Do not copy this sample PID into a real environment; PIDs change on each run.

If the process does not appear:

- Check whether the JVM is running on the current machine or PID namespace.
- Check whether the user running `jcmd` has attach permissions.
- If running in a container, check from inside the container.
- Use `jcmd <pid> help` to confirm the process accepts diagnostic commands.

## 5. Checking command syntax on the target JVM

The list of diagnostic commands depends on the running JDK and VM. You can query the JVM directly:

```bash
jcmd 18420 help Thread.dump_to_file
```

To see all available commands:

```bash
jcmd 18420 help
```

Replace `18420` with the actual PID. This step is especially useful when applications run across multiple JDK versions or when diagnostic scripts are used in multiple environments.

## 6. Generating a text thread dump

In JDK 21, the following command writes a human-readable thread dump to a file:

```bash
jcmd 18420 Thread.dump_to_file -format=text /var/tmp/order-threads.txt
```

Choose an absolute path that the target JVM has permission to write to. On Windows you can use a path like `C:\temp\order-threads.txt`; on Linux you can use `/var/tmp/order-threads.txt` or an authorized diagnostic directory.

Text is suitable when engineers need to open the file and read stack traces in an editor. If the application has very many virtual threads, the file can be large; plan for storage capacity and use a distinct filename for each dump.

## 7. Generating a JSON thread dump

To feed the dump into analysis tools or process it with scripts, use JSON:

```bash
jcmd 18420 Thread.dump_to_file -format=json /var/tmp/order-threads.json
```

JSON is designed to be read and analyzed by tools. Avoid writing parsers that depend on undocumented internal details without checking the JDK version. If an analysis tool requires a specific schema, verify that it supports the dump format produced by the running JDK.

In both formats, the command creates a file containing thread information from the target JVM. There is no need to stop or restart the application just to take a dump.

## 8. Differences from jstack and Thread.print on JDK 21

| Tool | Primary content on JDK 21 | When to use |
|---|---|---|
| `jstack <pid>` | Traditional thread dump, focused on platform threads | Investigating platform threads and traditional stack traces |
| `jcmd <pid> Thread.print` | Traditional thread dump of platform threads | Observing platform threads; has an option to show `java.util.concurrent` locks |
| `jcmd <pid> Thread.dump_to_file -format=text <file>` | File dump containing platform threads and virtual threads | Manual reading of applications using virtual threads |
| `jcmd <pid> Thread.dump_to_file -format=json <file>` | JSON dump containing platform threads and virtual threads | Analysis tools, dashboards, or automated processing |

On JDK 21, do not use `jstack` or `Thread.print` as evidence that no virtual threads are waiting. Capture `Thread.dump_to_file` as well to observe virtual threads.

### Note when running on newer JDKs

Diagnostic tool behavior has continued to expand after JDK 21. The JDK 26 `jcmd` documentation describes `Thread.print` as printing platform threads and mounted virtual threads. This is still not equivalent to dumping all virtual threads, because unmounted virtual threads are not mounted virtual threads at dump time.

`Thread.dump_to_file` remains the choice for writing all threads to a file. When investigating on newer JDKs, check `jcmd <pid> help Thread.print` and the documentation for that exact runtime version instead of applying JDK 21 limitations verbatim.

## 9. Reading thread states and stack traces

When opening a dump file, read in this order:

1. Locate the virtual thread by name or ID.
2. Check the thread's state at dump time.
3. Read the stack trace from application frames down into library/JDK frames.
4. Identify the blocking call, wait point, or running code segment.
5. Compare multiple dumps taken some time apart to see whether the stack changes.

Common states:

| State | How to interpret during investigation |
|---|---|
| `RUNNABLE` | The thread is runnable or running; does not guarantee it is consuming CPU at the exact moment of the dump |
| `WAITING` | Waiting for another action, typically without a timeout |
| `TIMED_WAITING` | Waiting with a time limit, e.g., sleep or timed wait |
| `BLOCKED` | Waiting to acquire an intrinsic monitor |
| `TERMINATED` | The thread has terminated; usually no longer an active task |

`Thread.State` is a general description. In particular, `RUNNABLE` does not prove a thread is continuously using CPU; certain native calls or OS operations can keep a thread from making progress even while its state remains `RUNNABLE`.

Do not conclude deadlock solely from one thread being in `BLOCKED` or `WAITING`. Inspect the related threads, the resources they wait on, and lock relationships. JDK 21 `Thread.dump_to_file` dumps do not provide full lock information or deadlock detection like traditional dumps.

## 10. Recognizing common stack patterns

Certain stack patterns can suggest investigation paths:

| Stack indicator | Possibilities to check |
|---|---|
| Socket read or network client call | Request is waiting for an external service response; check timeouts, latency, and connections |
| `LockSupport.park` or `java.util.concurrent` synchronizer classes | Task is waiting on a queue, semaphore, lock, or future; find the component that wakes it |
| `Thread.sleep` | Task is actively waiting; check backoff, retry, or delay logic |
| Database driver or JDBC call | Query execution or connection acquisition is waiting; check connection pool and query duration |
| Many identical stacks in the same service call | Could be high load, a slow dependency, or a shared bottleneck |
| Same virtual thread appearing with an unchanged stack across multiple dumps | Task may be stuck, waiting long, or depending on an event that has not occurred |

Specific class and method names depend on the implementation, provider, driver, and JDK. Start from frames belonging to the application or libraries the application uses directly, then follow the calls down into the JDK layer.

## 11. Using meaningful virtual thread names

Default names can help distinguish virtual threads, but do not always indicate the request or task type. When creating virtual threads directly, name them by role and optionally add a sequence number:

```java
Thread requestThread = Thread.ofVirtual()
        .name("http-request-", 0)
        .start(() -> handleRequest(request));
```

With an executor that creates a virtual thread per task, you can pass a `ThreadFactory`:

```java
import java.util.concurrent.Executors;

var factory = Thread.ofVirtual()
        .name("background-job-", 0)
        .factory();

try (var executor = Executors.newThreadPerTaskExecutor(factory)) {
    executor.submit(this::rebuildIndex);
}
```

Thread names should describe the type of work and should not contain access tokens, personal data, or full request URLs with sensitive queries. If you need to correlate with a specific request, use a controlled request ID in logs/tracing rather than embedding secrets into thread names.

## 12. Limitations of JDK 21 thread dumps

A thread dump from `Thread.dump_to_file` provides visibility into virtual threads, but does not replace all other diagnostic tools.

Important limitations on JDK 21:

- No object addresses.
- No lock information as in traditional thread dumps.
- No JNI statistics or heap statistics.
- Does not perform deadlock detection.
- The dump is not a consistent stop-the-world snapshot; state can change while the dump is being generated.
- When there are very many virtual threads, the file can be very large, and generating/reading the dump incurs I/O, CPU, and storage costs.

Therefore:

- Use `Thread.dump_to_file` to see virtual threads and their call stacks.
- Use `Thread.print -l` to inspect platform thread locks within the capabilities of traditional dumps on JDK 21.
- Use JFR to see events over time, including pinning and I/O operations.
- Use heap dumps or memory management tools when the issue involves object retention or the heap; a thread dump is not a heap dump.

## 13. Combining with Java Flight Recorder

A thread dump shows where tasks are at the moment of sampling. JFR provides timestamped events to answer when a task started, ended, or was pinned.

Virtual thread-related events in JDK 21:

| Event | Meaning | Default configuration |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread starts | Disabled by default |
| `jdk.VirtualThreadEnd` | Virtual thread ends | Disabled by default |
| `jdk.VirtualThreadPinned` | Virtual thread is pinned and carrier is not released longer than threshold | Enabled by default, 20 ms threshold |
| `jdk.VirtualThreadSubmitFailed` | Cannot start or unpark virtual thread, usually due to resource issues | Enabled by default |

You can read recorded events in a JFR file:

```bash
jfr print --events jdk.VirtualThreadStart,jdk.VirtualThreadEnd,jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed recording.jfr
```

`jdk.VirtualThreadStart` and `jdk.VirtualThreadEnd` must be enabled in the JFR configuration or JDK Mission Control before recording if you need them. `jdk.VirtualThreadPinned` helps find pinning cases long enough to exceed the threshold; absence of this event does not prove every blocking operation unmounted successfully.

A useful investigation workflow is to take thread dumps while the issue is occurring while keeping a JFR recording covering that time range. Then correlate thread names/IDs, stack traces, timestamps, and pinning events.

## 14. Practical incident investigation workflow

When an application using virtual threads is slow or shows signs of hanging, you can follow these steps:

1. Record the timestamp, JDK version, PID, request load, and symptoms.
2. Run `jcmd -l` to confirm the PID.
3. Verify command syntax with `jcmd <pid> help Thread.dump_to_file`.
4. Capture one text dump for quick reading and one JSON dump if automated analysis is needed.
5. Find virtual threads by name, state, and relevant stack traces.
6. Repeat the dump after an interval to identify which stacks remain unchanged.
7. If pinning or time-based issues are suspected, capture JFR and inspect virtual thread events.
8. Check external dependencies, connection pools, timeouts, locks, and resource limits according to the discovered stacks.
9. Store dumps and recordings in a location with restricted access; delete or expire them according to operational policy.

Do not immediately increase the carrier count or restart the application just because many virtual threads are waiting. First determine whether they are waiting on I/O, a lock, a semaphore, a connection pool, or another task.

## 15. Protecting thread dump files

Thread dumps commonly contain thread names, class names, packages, code paths, and internal application details. Some thread names or stacks may expose tenants, endpoints, or system structure if the application puts that data into names.

Treat dump files as internal diagnostic artifacts:

- Write to a directory with restricted access permissions.
- Do not place dump files in public directories or web roots.
- Do not attach them to public tickets without reviewing for internal information.
- Control retention periods and download permissions.
- Use filenames with PID/timestamp without sensitive data.

JSON does not make the data in a dump any less sensitive than text. Protect both formats equally.

## 16. Summary

On JDK 21, use `jcmd <pid> Thread.dump_to_file -format=text <file>` for manual reading or `-format=json` to feed into analysis tools. This is the dedicated command for observing both platform threads and virtual threads; traditional `jstack` and `jcmd Thread.print` do not display all virtual threads in JDK 21.

Read dumps by identifying threads, states, and stack traces, then comparing multiple samples. Remember the JDK 21 dump limitations regarding lock information, object addresses, JNI/heap statistics, and deadlock detection. Combine with JFR when you need to understand behavior over time or investigate pinning. When running on newer JDKs, re-check the capabilities of `Thread.print` and `Thread.dump_to_file` for that exact runtime version.

## References

- [Oracle Java 21 — Virtual Threads: Viewing Virtual Threads in jcmd Thread Dumps](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — the `Thread.dump_to_file` command, text/JSON formats, and dump limitations.
- [Java SE 21 — jcmd Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html) — how to send diagnostic commands to a running JVM and operational requirements.
- [JEP 444: Virtual Threads](https://openjdk.org/jeps/444) — why there is a separate thread dump for virtual threads and characteristics of the dump format.
- [Oracle Java 21 — JDK Flight Recorder Events for Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html) — start/end, pinned, and submit failed events.
- [Java SE 26 — jcmd Command](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html) — newer behavior of `Thread.print`, including platform threads and mounted virtual threads.
