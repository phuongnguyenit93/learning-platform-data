# Checking Version-Specific GC Options When Upgrading from JDK 21 to Newer JDKs

When upgrading an application from JDK 21 to a newer JDK, review ZGC JVM options against the exact target version. The most important change is `-XX:+ZGenerational`: in JDK 21 and 22, this option enables Generational ZGC; in JDK 23, Generational ZGC becomes the default and non-generational mode is deprecated; starting in JDK 24, non-generational mode and the `ZGenerational` option have been removed.

Therefore, a configuration previously used on JDK 21 such as `-XX:+UseZGC -XX:+ZGenerational` should not be copied verbatim to JDK 24 or later. On newer versions, only `-XX:+UseZGC` is needed to select ZGC; the collector runs in generational mode. Other heap and diagnostic options should still be verified against the target runtime's documentation.

## 1. Why Did the ZGenerational Option Change?

Generational ZGC divides the heap into two logical generations:

- **Young generation:** where new objects are allocated and collected more frequently because many objects end their lifecycles early.
- **Old generation:** where long-lived objects are retained and collected on an appropriate cadence.

This organization leverages the weak generational hypothesis: most newly created objects soon become unreferenced. By focusing frequent collections on the young region, Generational ZGC can reduce overall heap GC work in many workloads.

JDK 21 introduced Generational ZGC into ZGC as an opt-in mode so applications had time to test it before it became the default. Later, the OpenJDK project transitioned to maintaining only generational mode. This transition creates a direct change in JVM options that must be handled when upgrading JDKs.

## 2. Version-by-Version JDK Change Table

| Version | Default mode when `-XX:+UseZGC` is enabled | `ZGenerational` status | Configuration to remember |
|---|---|---|---|
| JDK 21 | Non-generational | Present; off by default | Add `-XX:+ZGenerational` to enable Generational ZGC |
| JDK 22 | Non-generational | Present; off by default | Same as JDK 21, add `-XX:+ZGenerational` to enable generational |
| JDK 23 | Generational | Still present; non-generational deprecated for removal | No need to add `+ZGenerational`; `-XX:-ZGenerational` remains only as a transition option for compatibility testing |
| JDK 24 | Generational | Removed along with non-generational mode | Use `-XX:+UseZGC`; do not pass `ZGenerational` with either `+` or `-` |
| JDK 25 and JDK 26 | Generational | Gone | Use `-XX:+UseZGC`; verify remaining options against target version documentation |

Note: "Generational by default" in JDK 23 and later only refers to ZGC's mode when the application has selected ZGC. It does not mean ZGC automatically becomes the default garbage collector for every JVM. Without `-XX:+UseZGC`, the JVM still picks the default collector based on its environment and configuration.

## 3. JDK 21 Configuration and Post-Upgrade Configuration

### JDK 21: explicitly enabling Generational ZGC

On JDK 21, enabling ZGC alone is not enough to select generational mode. Both options are required:

```bash
java \
  -XX:+UseZGC \
  -XX:+ZGenerational \
  -Xms2g \
  -Xmx8g \
  -Xlog:gc* \
  -jar app.jar
```

If `-XX:+ZGenerational` is omitted, JDK 21 uses non-generational mode when ZGC is enabled. Thus, when an application runs Generational ZGC on JDK 21, record that clearly before comparing performance with a newer JDK.

### JDK 23: no need to re-enable generational mode

JDK 23 selected Generational ZGC as the default. Configuration can be shortened:

```bash
java \
  -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -Xlog:gc* \
  -jar app.jar
```

`-XX:+ZGenerational` is still recognized in JDK 23, though redundant because the default is already enabled. Conversely, `-XX:-ZGenerational` can re-select non-generational mode during the transition period, yet that mode is deprecated for removal. Do not keep this disabling option in new production configurations.

### JDK 24 and later: remove ZGenerational from the command line

Starting in JDK 24, non-generational ZGC is removed and the `ZGenerational` option no longer exists. Configurations for JDK 24, 25, or 26 should look like:

```bash
java \
  -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -Xlog:gc* \
  -jar app.jar
```

If `-XX:+ZGenerational` or `-XX:-ZGenerational` is still passed, the newer JVM may exit immediately at startup with an `Unrecognized VM option` error. Remove this option from scripts and deployment configs rather than trying to keep it by ignoring unrecognized options.

## 4. Handling Applications That Must Run Across Multiple JDKs

If the same application still supports JDK 21 while also deploying on JDK 24 or later, avoid using one fixed list of JVM options containing `-XX:+ZGenerational` for every runtime.

You can manage configurations by major version:

```text
JDK 21 / 22:
    -XX:+UseZGC -XX:+ZGenerational

JDK 23:
    -XX:+UseZGC

JDK 24+:
    -XX:+UseZGC
```

Another approach is maintaining separate JVM configuration files per image/runtime. If a script selects options by version, read the version from the exact Java executable that will run the application, not from a different `java` in `PATH`.

Do not use `-XX:+IgnoreUnrecognizedVMOptions` to mask removed-option errors. That can allow the JVM to start while hiding configurations that are no longer applied; the application may then fail to run in the GC mode the operations team thinks was configured.

## 5. Auditing Options Across the Deployment Environment

JVM options do not live only in `java -jar` commands. When upgrading JDKs, search everywhere JVM arguments can be injected:

- Dockerfiles, container images, entrypoints, and startup scripts.
- Kubernetes Deployments/StatefulSets, Helm values, ConfigMaps, and deployment manifests.
- Systemd services, Windows service wrappers, and application launch scripts.
- Environment variables `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, and platform-provided runtime configurations.
- CI/CD configurations, test runners, Maven/Gradle daemons, or application packaging tools.

Specifically search for both `-XX:+ZGenerational` and `-XX:-ZGenerational`. The enabled form often appears in JDK 21 configs; the disabled form may remain from non-generational comparison tests on JDK 23.

### Confirming the actual runtime in use

Run commands with the exact Java executable configured for the service:

```bash
java -version
java -XX:+UseZGC -XX:+PrintFlagsFinal -version
```

On Linux/macOS, you can filter relevant flags:

```bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 | grep -E 'UseZGC|ZGenerational'
```

On Windows PowerShell:

```powershell
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 | Select-String 'UseZGC|ZGenerational'
```

The output verifies which flags still exist and their current values. On JDK 24 and later, no `ZGenerational` line appears because the option was removed. `PrintFlagsFinal` does not replace checking the service's actual command line; verify the executable, environment variables, and startup arguments of the process.

For a running process, you can inspect using `jcmd` from the same JDK:

```bash
jcmd <pid> VM.command_line
jcmd <pid> VM.flags
```

`VM.command_line` shows the command line used to launch the JVM; `VM.flags` displays effective VM flags. Replace `<pid>` with the actual process ID.

## 6. ZGC Options Still Worth Reviewing After Dropping ZGenerational

Removing `ZGenerational` does not mean every ZGC option was deleted. Heap, memory uncommit, and logging settings remain supported in newer JDK documentation. Choose them according to application goals and check against the exact deployed JDK.

| Option | Purpose | Usage / caution |
|---|---|---|
| `-XX:+UseZGC` | Selects ZGC | Remains the option to enable ZGC on newer JDKs |
| `-Xmx<size>` | Sets maximum heap limit | Ensure heap contains live set and has enough headroom for allocations while GC runs |
| `-Xms<size>` | Sets initial/minimum heap | When set equal to `-Xmx`, ZGC does not uncommit heap below this level |
| `-XX:SoftMaxHeapSize=<size>` | Sets a soft limit for heap | ZGC tries to stay below this yet can exceed it up to `-Xmx` to avoid allocation stalls |
| `-XX:-ZUncommit` | Disables returning unused heap to OS | Reduces commit/uncommit activity at the cost of retaining more memory |
| `-XX:ZUncommitDelay=<seconds>` | Sets how long memory must stay unused before uncommit | Current ZGC documentation lists the default as 300 seconds |
| `-XX:+AlwaysPreTouch` | Pre-touches heap pages at startup | Can help stabilize latency but slows startup and commits memory early |
| `-Xlog:gc*` | Logs GC via Unified Logging | Used to compare GC cycles, pauses, and heap activity after upgrading JDK |

ZGC is designed to self-tune; the JVM automatically adjusts generation sizes, GC thread counts, and tenuring thresholds based on workload. Typically start by providing sufficient `-Xmx`, observing data, and then tuning further. Do not copy internal flags wholesale from old configs without supporting metrics.

If the goal is minimizing footprint, letting ZGC uncommit unused memory back to the OS may fit well. If the goal is very low latency and the environment has enough RAM, you can test `-Xms` equal to `-Xmx` together with `-XX:+AlwaysPreTouch`. This is a trade-off among footprint, startup, and latency; measure in the actual environment.

## 7. Logging and Re-Measuring After a JDK Upgrade

Do not declare a migration successful simply because the JVM starts. Run the same representative workload and collect GC logs:

```bash
java \
  -XX:+UseZGC \
  -Xms2g \
  -Xmx8g \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar app.jar
```

If deeper analysis is needed, collect JDK Flight Recorder data:

```bash
java \
  -XX:+UseZGC \
  -XX:StartFlightRecording=filename=zgc-migration.jfr,settings=profile \
  -jar app.jar
```

When comparing JDK 21 against a newer JDK, keep workload, data, concurrency, and CPU/RAM limits equivalent. Monitor at least:

- Application throughput and p95/p99 response times.
- GC pauses and collection cycle durations.
- Heap occupancy, live set, and allocation rate.
- CPU used for GC versus CPU for the application.
- Signs of allocation stalls, memory pressure, and process footprint.

Generational ZGC often benefits workloads creating many short-lived objects, yet does not guarantee every application is faster across every metric. Workloads with different profiles may see no improvement or may degrade. Rely on measurements rather than solely on the GC mode name.

## 8. Common Upgrade Errors

| Symptom | Cause | Resolution |
|---|---|---|
| JDK 24+ reports `Unrecognized VM option 'ZGenerational'` | Startup script still contains `+ZGenerational` or `-ZGenerational` | Remove this option; keep `-XX:+UseZGC` if selecting ZGC |
| JDK 21 runs ZGC without generational mode | Missing `-XX:+ZGenerational` | Add the option when aiming for Generational ZGC on JDK 21/22 |
| JDK 23 still has `-XX:-ZGenerational` | Legacy config forces non-generational mode | Remove the disabling flag; that mode is deprecated for removal |
| Assuming JDK 24+ auto-selects ZGC without config | Confusing ZGC's default mode with the JVM's default collector | Add `-XX:+UseZGC` if the application requires ZGC |
| Service runs yet logs do not reflect expected config | Checked the wrong Java executable or missed env vars/startup wrappers | Check `java -version`, `jcmd VM.command_line`, and `jcmd VM.flags` on the exact process |
| Latency changes after migration | Differences in allocation, heap sizing, uncommit, CPU, or workload | Capture GC logs/JFR and compare in an equivalent environment |

## 9. Pre-Deployment Checklist

1. Confirm target JDK major version and vendor.
2. Locate all JVM arguments across scripts, containers, services, CI, and environment variables.
3. Check whether old configs contain `-XX:+ZGenerational` or `-XX:-ZGenerational`.
4. If targeting JDK 21/22, keep `+ZGenerational` when enabling generational mode.
5. If targeting JDK 23, remove the disabling flag; generational is already default.
6. If targeting JDK 24 or later, delete both enabled and disabled `ZGenerational` forms because the flag was removed.
7. Keep `-XX:+UseZGC` if ZGC is intended; review `-Xms`, `-Xmx`, `SoftMaxHeapSize`, and uncommit against resource limits.
8. Test launch using the exact target JDK executable and verify `VM.command_line`/`VM.flags`.
9. Run a representative workload, collect `-Xlog:gc*` or JFR, and compare latency, throughput, CPU, and heap.
10. Deploy only once startup options, GC behavior, and application SLOs are verified.

## Official References

- [Oracle Java SE 21 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/z-garbage-collector2.html)
- [Oracle Java SE 22 — Available Collectors](https://docs.oracle.com/en/java/javase/22/gctuning/available-collectors.html)
- [Oracle — Significant Changes in JDK 23](https://docs.oracle.com/en/java/javase/26/migrate/significant-changes-jdk-23.html)
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
- [Oracle Java SE 26 — The Z Garbage Collector](https://docs.oracle.com/en/java/javase/26/gctuning/z-garbage-collector.html)
- [Oracle Java SE 26 — The java Command and GC Options](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [OpenJDK JEP 439 — Generational ZGC](https://openjdk.org/jeps/439)
- [OpenJDK JEP 474 — ZGC: Generational Mode by Default](https://openjdk.org/jeps/474)
- [OpenJDK JEP 490 — ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490)
