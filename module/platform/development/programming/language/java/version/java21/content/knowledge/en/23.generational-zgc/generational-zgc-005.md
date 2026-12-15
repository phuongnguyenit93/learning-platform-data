# Verifying the Actual Collector via Startup Logs and GC Logs

When enabling Generational ZGC, you must verify that the JVM initialized the right collector and the right generational mode. Merely seeing flags in a deployment file or the line `Using The Z Garbage Collector` is not enough to conclude both: that startup line confirms ZGC was chosen, yet does not distinguish generational from non-generational mode on Java 21.

With Java 21, the explicit configuration to enable Generational ZGC is `-XX:+UseZGC -XX:+ZGenerational`. After startup, inspect startup logs, actual process flag values, and GC events. GC logs containing `Minor Collection` and `Major Collection` indicate that the runtime is collecting across two generations.

## 1. Identifying the Right Mode by JDK Version

In Java 21, ZGC has two modes. `-XX:+UseZGC` selects ZGC; to enable Generational ZGC, `-XX:+ZGenerational` must be added:

```shell
java -XX:+UseZGC -XX:+ZGenerational -jar application.jar
```

If Java 21 is run with only `-XX:+UseZGC`, the JVM uses non-generational ZGC. Therefore, you cannot check `UseZGC=true` alone and conclude Generational ZGC is in use.

| Runtime | How to interpret ZGC configuration |
| --- | --- |
| JDK 21 | Use `-XX:+UseZGC -XX:+ZGenerational` to enable Generational ZGC. `-XX:+UseZGC` alone is non-generational mode. |
| JDK 23 | Generational ZGC becomes the default when ZGC is enabled; non-generational mode is deprecated. |
| JDK 24 and later | ZGC only has generational mode; the `ZGenerational` flag has been removed. Use `-XX:+UseZGC` and do not pass the old flag. |

This is a runtime version difference, not a difference between application configurations. When investigating an environment, always verify the exact JDK running the process; `java` in a terminal may not be the binary used by a service, container, or launcher.

## 2. Enabling Startup Logs and GC Logs

In Java 21, GC logging uses Unified JVM Logging. Use `-Xlog:gc*` to record GC information, including initialization details and collection events:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc* -jar application.jar
```

To save logs to a file and rotate files by size:

```shell
java -XX:+UseZGC -XX:+ZGenerational -Xlog:gc*:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M -jar application.jar
```

This example writes logs to `gc.log`, including wall-clock time, uptime, level, and tags; it keeps up to five rotated files with a target size of roughly 20 MB per file. The destination directory must exist and the account running the JVM must have write permissions.

If more detail is needed to investigate a specific issue, you can raise the log level:

```shell
-Xlog:gc*=debug,safepoint=info:file=gc-debug.log:time,uptime,level,tags:filecount=5,filesize=20M
```

Do not leave `trace` level enabled continuously in production without evaluating log volume, I/O, and storage capacity. Start with `-Xlog:gc*`, then increase verbosity for the window needed during investigation.

## 3. Reading the Startup Banner: Confirming ZGC Was Selected

When ZGC initializes successfully, logs typically contain a line similar to:

```text
[0.007s][info][gc] Using The Z Garbage Collector
```

This line shows that the JVM selected ZGC. If startup logs indicate a different collector, or the JVM exits with `Unrecognized VM option`, re-check the runtime and JVM arguments.

However, the banner does not explicitly state Generational or non-generational. In Java 21, both modes can print the same `Using The Z Garbage Collector` line. Therefore, use the banner to confirm the collector, then verify `ZGenerational` and observe GC events.

## 4. Verifying Effective Flag Values

### Checking at startup

You can instruct the JVM to print the final values of flags:

```shell
java -XX:+UseZGC -XX:+ZGenerational -XX:+PrintFlagsFinal -version
```

In the output, locate `UseZGC` and `ZGenerational`. For a Java 21 process using Generational ZGC, the final value of both must be `true`. The flag origin field is also useful to see whether the value came from the command line or another source; formatting details may vary across JDK releases.

### Checking a running process

If the service is already running, use `jcmd` from the corresponding JDK:

```shell
jcmd -l
jcmd <pid> VM.version
jcmd <pid> VM.command_line
jcmd <pid> VM.flags -all
```

- `VM.version` confirms the JVM version of that exact process.
- `VM.command_line` shows the launch command and arguments.
- `VM.flags -all` shows current flag values; look for `UseZGC` and `ZGenerational`.

With Java 21, to confirm Generational ZGC you must see `UseZGC = true` and `ZGenerational = true`. If you only see `UseZGC = true` while `ZGenerational = false`, the process is running non-generational ZGC.

On Linux/macOS you can filter output with `grep`; on Windows you can use `findstr`. For example:

```shell
jcmd <pid> VM.flags -all | grep -E 'UseZGC|ZGenerational'
```

```powershell
jcmd <pid> VM.flags -all | findstr /I "UseZGC ZGenerational"
```

`VM.command_line` helps inspect the configuration passed at launch; `VM.flags -all` is where to check final effective flag values. Do not rely solely on config files or environment variables as proof that the runtime applied that configuration.

## 5. Identifying Generational ZGC via GC Events

After startup, let the application run under enough workload for GC to perform collections. In Generational ZGC logs, events are typically labeled by collection type:

```text
[0.007s][info][gc] Using The Z Garbage Collector
[0.255s][info][gc] GC(0) Major Collection (Warmup)
[0.381s][info][gc] GC(0) Major Collection (Warmup) 26M(10%)->106M(41%) 0.126s
[0.512s][info][gc] GC(1) Minor Collection (Allocation Rate)
[0.517s][info][gc] GC(1) Minor Collection (Allocation Rate) 162M(63%)->10M(4%) 0.005s
```

This is illustrative output; timestamps, GC IDs, causes, and numbers vary by workload, JDK update, and environment. Pay attention to event names:

- `Minor Collection` collects the young generation. This is a frequent collection to reclaim short-lived objects.
- `Major Collection` processes both the young and old generations. It does not mean a long stop-the-world full GC as the term implies in some other collectors; most ZGC work runs concurrently with the application.
- `Allocation Rate`, `Warmup`, or other causes explain why the collection was triggered. Do not assume every application will exhibit the exact same sequence of causes.

The presence of `Minor Collection` alongside `Major Collection` is evidence that GC logs reflect two generations. If the log only has the startup banner without collection events yet, that is not sufficient to conclude generational mode is inactive: the workload may not have generated enough allocation pressure to trigger GC.

## 6. Using Detailed Logs to Understand Each Generation

When deeper analysis is needed, `-Xlog:gc*` provides more granular tags, such as `gc,phases`, `gc,heap`, and `gc,init`. You can increase the level for the entire GC group:

```shell
-Xlog:gc*=debug:file=gc-debug.log:uptime,level,tags:filecount=5,filesize=20M
```

In Generational ZGC logs, phases may be associated with either the young or old generation. Examine the tags and phase content together with the GC ID to tell which collection a phase belongs to. Do not just search for the word `Young` or `Old` in an isolated line; correlate the GC ID, collection type, and corresponding start/end lines.

Phase logs are very helpful for understanding which collection consumes time, yet log formatting is an implementation detail and may change across JDK updates. Log parsing tools should tolerate format changes and not depend on a single rigid string.

## 7. Checking the Right JVM in Services, Containers, and Kubernetes

A common mistake is running `java -version` in an operator's terminal and assuming the service uses the same runtime. A service may run from a different JDK, receive flags from scripts or environment configurations, or run inside a separate container.

Practical procedure:

1. Identify the Java process PID on the exact host or container.
2. Run `jcmd <pid> VM.version` to confirm the actual JDK.
3. Run `jcmd <pid> VM.command_line` to view process arguments.
4. Run `jcmd <pid> VM.flags -all` to verify the final values of `UseZGC` and `ZGenerational`.
5. Read GC logs for that exact process, checking the startup banner and collection events.

With containers, run `jcmd` inside the same container or an attachable process namespace environment. If Java runs as PID 1 inside a container, that PID may be `1` inside the container yet a different PID on the host. Attach tools also require appropriate process access permissions and user context.

If attaching via `jcmd` is not possible, enable `-Xlog:gc*` directly in the service startup configuration, restart per deployment procedure, and collect logs from the exact instance. Also inspect `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, entrypoint scripts, and application server JVM configs if any.

## 8. Conclusions You Should Not Draw from GC Logs

| Observation | Conclusion you can draw | Conclusion you cannot yet draw |
| --- | --- | --- |
| `Using The Z Garbage Collector` | The JVM selected ZGC. | Does not prove it is Generational ZGC. |
| `UseZGC = true` | The flag selecting ZGC is enabled. | On Java 21, does not prove `ZGenerational` is enabled. |
| `UseZGC = true`, `ZGenerational = true` on Java 21 | Runtime flags confirm Generational ZGC mode was selected. | Does not indicate whether GC meets latency/throughput goals. |
| `Minor Collection` and `Major Collection` appear | Logs reflect young and dual-generation collections. | Does not prove heap sizing or performance suits the workload. |
| No `Minor Collection` seen yet | No such event occurred in the observed log window. | Does not prove Generational ZGC is inactive; the workload may not have triggered GC yet. |
| Startup banner missing from file | That file does not contain the corresponding startup line. | Does not prove ZGC was not selected; logs may go to stdout/stderr or another file. |

GC logs are a tool for collector verification and behavioral analysis. To evaluate performance, also inspect allocation rate, live set, heap headroom, CPU, pause times, collection durations, and application latency under a representative workload.

## 9. Common Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `Using The Z Garbage Collector` appears without `Minor Collection` | The banner only confirms ZGC; `ZGenerational` may be missing, or workload has not triggered GC yet. | Check `ZGenerational` with `jcmd`; continue observing under an appropriate workload. |
| `UseZGC=true`, `ZGenerational=false` on Java 21 | Only the ZGC collector was enabled. | Add `-XX:+ZGenerational` to JVM arguments and restart. |
| Logs lack startup banner | Logging was configured late or output goes elsewhere. | Set `-Xlog:gc*` from startup and inspect stdout, stderr, and log files. |
| Service runs G1 despite expecting ZGC | Service did not receive JVM arguments or uses a different runtime. | Inspect `VM.version`, `VM.command_line`, and `VM.flags -all` for the exact PID. |
| `Unrecognized VM option: ZGenerational` | Runtime may be older than Java 21 or newer than Java 23 where the flag was removed in JDK 24. | Verify the actual JDK; use version-appropriate flags. |
| GC log is missing its beginning | File was rotated, overwritten, or collected only after startup. | Check log rotation and retain the file containing startup for each process. |
| Cannot run `jcmd` | Wrong PID/container, different user, or attach restricted. | Run in the right process namespace with proper permissions; enable GC logs from startup if attach is unavailable. |
| Minor/Major events exist yet application is still slow | An active collector does not mean the workload is optimized. | Analyze pauses, concurrent cycles, CPU, allocations, live set, and application latency. |

## 10. Verification Checklist

1. Confirm the exact JDK and exact running process.
2. On Java 21, check the command line for `-XX:+UseZGC -XX:+ZGenerational`.
3. Enable Unified GC logging with `-Xlog:gc*` from JVM startup.
4. Check for the startup banner `Using The Z Garbage Collector`.
5. Use `jcmd <pid> VM.flags -all` or `-XX:+PrintFlagsFinal` to confirm final values of both flags.
6. Observe the workload long enough to see collection events; look for `Minor Collection` and `Major Collection`.
7. Keep GC logs rotated and include PID/timestamp if running multiple instances.
8. Evaluate performance using application metrics, not solely by collector name.

## 11. Official References

- [JEP 439 — Generational ZGC](https://openjdk.org/jeps/439): Generational ZGC design introduced in JDK 21.
- [Java SE 21 — Available Collectors](https://docs.oracle.com/en/java/javase/21/gctuning/available-collectors.html): how to enable ZGC and Generational ZGC in Java 21.
- [Java SE 21 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html): ZGC behavior and configuration.
- [Java SE 21 — The `java` Command](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): Unified Logging `-Xlog`, tags, levels, output, and log rotation.
- [Java SE 21 — `jcmd`](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): sending diagnostic commands to a running JVM.
- [Oracle JDK 21 Release Notes](https://www.oracle.com/java/technologies/javase/21-relnote-issues.html): Generational ZGC and activation flags in JDK 21.
- [Java SE 24 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html): from JDK 24 onward ZGC is always generational and the `ZGenerational` flag is removed.
