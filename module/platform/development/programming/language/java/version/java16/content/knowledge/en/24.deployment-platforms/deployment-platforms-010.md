# Verifying Collector Support and Diagnostic Tools on a JDK Distribution

The ability to select a garbage collector (GC) and use diagnostic tools depends on the JVM implementation, JDK vendor, version, operating system, and how the runtime is packaged. Two JDK builds both labeled Java 25 do not necessarily include the same collectors or the same set of tools. Before configuring production, identify the actual VM, verify supported options, confirm which collector is running, and test diagnostic commands against the actual application process.

The HotSpot examples in this article use collectors and tools still maintained on modern JDKs. Java 16 is a feature release past its regular support period; for production, use an LTS JDK maintained by a vendor and check the documentation of that exact distribution. Do not mechanically apply HotSpot flags to OpenJ9 or another JVM implementation.

## 1. Why verify on the exact JDK distribution?

A JDK is a distribution containing a JVM, Java libraries, and tools. Vendors may choose HotSpot or another VM implementation, enable/disable features per platform, and package different sets of tools across a full JDK, a JRE, and a minimal runtime image.

Common differences:

- **VM implementation:** HotSpot and OpenJ9 have different GC flag sets, logging mechanisms, and diagnostic commands.
- **Built collectors:** one HotSpot build may ship Shenandoah, while another distribution does not include that collector.
- **OS/CPU:** a collector may only be supported by the vendor on certain combinations of Linux, Windows, macOS, x64, or ARM64.
- **Tooling:** a full JDK usually includes `jcmd`, `jfr`, and other tools; a JRE or minimally built runtime image may omit them.
- **Version:** GC flags and modes can change across major releases. For example, ZGC on modern JDKs only offers generational mode.

Therefore, record the vendor, version, VM name, OS/architecture, and list of tools when creating images or deploying services.

## 2. Identifying the running JVM implementation and version

Run the following commands in the exact environment that will run the application:

```sh
java -version
java -XshowSettings:properties -version
```

Key properties include:

| Property | Meaning |
|---|---|
| `java.vendor` | JDK vendor |
| `java.runtime.version` | Full runtime version |
| `java.vm.name` | VM implementation name, usually identifying HotSpot or OpenJ9 |
| `java.vm.vendor` | VM vendor |
| `os.name` | Operating system |
| `os.arch` | Architecture of the running Java process |
| `java.home` | Actual runtime used by the JVM |

In PowerShell, you can filter the properties:

```powershell
java -XshowSettings:properties -version 2>&1 |
    Select-String 'java.vendor|java.runtime.version|java.vm.name|java.vm.vendor|java.home|os.name|os.arch'
```

On Linux/macOS:

```sh
java -XshowSettings:properties -version 2>&1 \
  | grep -E 'java.vendor|java.runtime.version|java.vm.name|java.vm.vendor|java.home|os.name|os.arch'
```

If `java.vm.name` does not indicate HotSpot, do not use HotSpot-specific examples like `-XX:+UseG1GC`, `-Xlog:gc*`, or HotSpot `jcmd` commands without consulting that VM's documentation. Sharing the same `java` command name does not mean all JVMs share the same options.

## 3. HotSpot collectors still used on modern JDKs

Common HotSpot collectors target different goals. The names and flags below are HotSpot flags; use them only if the JDK distribution supports that collector.

| Collector | HotSpot selection flag | Key characteristics | Typical workloads to consider |
|---|---|---|---|
| Serial GC | `-XX:+UseSerialGC` | Runs GC sequentially on a single thread; low footprint and overhead | Small applications, small heaps, or low-CPU environments |
| Parallel GC | `-XX:+UseParallelGC` | Pauses the app during GC phases but uses multiple threads to increase throughput | Batch, background processing, or throughput-focused workloads |
| G1 GC | `-XX:+UseG1GC` | Region-based collection combining parallel and concurrent work; balances throughput and pause time | General server applications; usually the default on HotSpot server-class machines |
| ZGC | `-XX:+UseZGC` | Concurrent collector aiming for very short pauses; may consume more CPU for low latency | Latency-sensitive services, large heaps, or low-pause requirements |
| Shenandoah | `-XX:+UseShenandoahGC` | Concurrent collector targeting low pauses; availability depends on the build | Services needing low pauses when the JDK distribution includes Shenandoah |

G1 is typically the default on HotSpot server-class configurations, while Serial may be chosen on smaller configurations. Do not assume defaults are identical on every machine or vendor; inspect runtime flags and GC initialization logs.

### Important updates on modern JDKs

- ZGC introduced generational mode in JDK 21; generational became the default in JDK 23, and non-generational mode was removed in JDK 24. On JDK 24+, `-XX:+UseZGC` selects generational ZGC.
- Generational Shenandoah became a product feature in JDK 25. If supported by the JDK build, it can be enabled with `-XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational`.
- Shenandoah is not present in every distribution. For example, some vendor JDKs may omit it even though they are based on OpenJDK/HotSpot.
- CMS and related flags like `-XX:+UseConcMarkSweepGC` belong to legacy guides; CMS was removed from HotSpot in JDK 14. Do not copy CMS/ParNew configurations from old Java docs into current runtimes.

## 4. Choosing a collector by goal, not by name

There is no fixed performance ranking among collectors. Measure on representative workloads with the same heap, CPU limits, allocation rate, live dataset, and load level.

| Primary goal | Starting point to test | Metrics to monitor |
|---|---|---|
| Low footprint, small apps | Serial | RSS, committed heap, pause times, and CPU |
| High throughput, tolerates longer pauses | Parallel | Requests/second or records/second, CPU, total GC time |
| Balanced for general services | G1 | p95/p99 latency, pause distribution, throughput, heap occupancy |
| Low pauses for latency-sensitive services | ZGC or Shenandoah if available | p99/p999 latency, max pause, CPU overhead, allocation rate, and footprint |

Selection workflow:

1. Run with the JDK's default collector and record a baseline.
2. Set realistic heap limits, accounting for container limits and native memory.
3. Capture GC logs or JFR under the same load scenario.
4. Try another collector if the baseline does not meet targets.
5. Compare throughput, latency tail, CPU, RSS, allocation rate, and pause times.
6. Repeat on the exact JDK vendor, architecture, and runtime image to be deployed.

Do not pick ZGC or Shenandoah purely because of the "low pause" label. Concurrent collectors may use more CPU and alter throughput. Results must be evaluated against the application's SLOs.

## 5. Verifying collectors present in a JDK build

### Listing GC flags

HotSpot can print its list of VM flags:

```sh
java -XX:+PrintFlagsFinal -version 2>&1 \
  | grep -E 'UseSerialGC|UseParallelGC|UseG1GC|UseZGC|UseShenandoahGC|ShenandoahGCMode'
```

In PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 |
    Select-String 'UseSerialGC|UseParallelGC|UseG1GC|UseZGC|UseShenandoahGC|ShenandoahGCMode'
```

The flag list indicates whether the VM exposes the corresponding option and its current default value. However, seeing a flag name does not replace test-launching the collector on the exact platform.

### Test-starting the VM with each collector

You can test flag acceptance using `java -version`:

```sh
java -XX:+UseG1GC -Xlog:gc+init=info -version
java -XX:+UseParallelGC -Xlog:gc+init=info -version
java -XX:+UseSerialGC -Xlog:gc+init=info -version
java -XX:+UseZGC -Xlog:gc+init=info -version
```

If the build includes Shenandoah and supports generational mode on JDK 25+:

```sh
java -XX:+UseShenandoahGC \
  -XX:ShenandoahGCMode=generational \
  -Xlog:gc+init=info \
  -version
```

A successful result should show the VM starting and the initialization log confirming the desired collector. If `Unrecognized VM option`, `Option ... not supported`, or a message that the collector is absent from the build appears, do not use that flag in production configurations. `-version` is only a basic initialization check; you still need to run the actual application and observe the real collector.

### Verifying flags selected by the VM

`PrintCommandLineFlags` displays certain flags chosen by the VM or set via ergonomics:

```sh
java -XX:+PrintCommandLineFlags -version
```

While the application is running, you can inspect process flags using `jcmd` as shown in the next section. Use the GC initialization log to confirm which collector was actually initialized, especially when configurations have many flags or launcher scripts add options.

## 6. Diagnostic tools included in a JDK

On HotSpot JDKs, commonly used tools include:

| Tool | Purpose |
|---|---|
| `jcmd` | Send diagnostic commands to a running JVM; view flags, heap, threads, JFR, and VM info |
| `jfr` | Summarize and print contents of Java Flight Recorder files |
| `jps` | List discoverable JVM processes in the current environment |
| `jstat` | Read certain HotSpot GC/performance counters; useful in some existing monitoring workflows |
| `jconsole` | Monitor a JVM over JMX |
| `jhsdb` | Advanced analysis, typically used for core dumps or hung processes |

Not every runtime image includes all the tools above. A JRE or a runtime image built with `jlink` may omit tool modules to reduce size. Inspect the `bin` directory of the actual runtime:

Linux/macOS:

```sh
command -v java
command -v jcmd
command -v jfr
command -v jps
```

Windows PowerShell:

```powershell
Get-Command java, jcmd, jfr, jps -ErrorAction SilentlyContinue |
    Select-Object Name, Source
```

If the production runtime lacks tools, you can use a separate diagnostic JDK image or matching tools from the same vendor/major version and architecture. Tools must have permission to attach to the target JVM and run in an environment that can see that process.

## 7. Using jcmd as the starting point for diagnostics

`jcmd` is the preferred tool for many modern HotSpot diagnostic tasks. It lets you query the JVM process itself for the commands that VM supports.

List processes:

```sh
jcmd -l
```

View available commands for a process:

```sh
jcmd 12345 help
```

View detailed help for a command:

```sh
jcmd 12345 help GC.heap_info
```

Commonly useful commands:

```sh
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.info
jcmd 12345 GC.heap_info
jcmd 12345 Thread.print
```

Meanings:

- `VM.version`: running VM version.
- `VM.command_line`: JVM startup arguments.
- `VM.flags`: active flags; `VM.flags -all` can show additional flag states.
- `VM.info`: overall VM summary, useful for verifying runtime configuration.
- `GC.heap_info`: heap and collector info as supported by the VM.
- `Thread.print`: thread dump to find blocked threads, deadlocks, or resource waits.

The command list varies by JVM and version. Always run `jcmd PID help` before relying on a specific diagnostic command.

`jcmd` must run on the same host as the JVM and usually requires the same effective user/group as the target process. In containers, `jcmd -l` on the host may not see JVMs in separate PID namespaces; run tools inside the container or configure appropriate permissions/namespaces. Do not grant broader attach permissions than necessary in production.

## 8. Enabling GC logs with Unified Logging

With modern HotSpot JDKs, Unified Logging is the standard way to log GC and safepoints. Example:

```sh
java \
  -Xms2g -Xmx2g \
  -XX:+UseG1GC \
  '-Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags' \
  -jar app.jar
```

Logs can help answer:

- Which collector was initialized?
- When do young, mixed, or full collections occur?
- How long do pauses last and do they affect latency?
- How does heap occupancy change before/after collections?
- Are there allocation failures, evacuation failures, or prolonged concurrent cycles?
- Which safepoints pause the application and for how long?

Do not keep overly verbose log levels enabled long-term without measuring overhead and log volume. Configure proper rotation/retention, ensure the log directory is writable, and avoid filling the filesystem.

Unified Logging with `-Xlog` is HotSpot syntax. Another JVM implementation may use its own logging mechanism; do not copy `-Xlog:gc*` verbatim to OpenJ9 or other VMs without checking their documentation.

## 9. Using Java Flight Recorder to analyze GC and the application

JDK Flight Recorder (JFR) records runtime events such as GC, allocations, thread scheduling, lock contention, class loading, and many other activities. You can start a recording on a running JVM using `jcmd`:

```sh
jcmd 12345 JFR.start \
  name=GCProfile \
  settings=profile \
  duration=60s \
  filename=gc-profile.jfr
```

After the recording completes, view a summary:

```sh
jfr summary gc-profile.jfr
```

Filter GC events of interest:

```sh
jfr print \
  --events jdk.GarbageCollection,jdk.GCPhasePause,jdk.GCHeapSummary \
  gc-profile.jfr
```

`settings=profile` collects more data than the default configuration; measure overhead on real workloads and avoid capturing sensitive data into recording files. JFR can contain information about classes, threads, paths, or application activity; protect `.jfr` files as operational artifacts that may contain internal data.

A common workflow is to keep GC logging enabled for continuous observation, then capture a JFR recording during a window that reproduces an issue. Use JDK Mission Control (JMC) or a suitable JFR reader for deeper analysis. JMC is a separate tool; do not assume every runtime image includes it.

## 10. Native Memory Tracking and heap diagnostics

### Native Memory Tracking

HotSpot's Native Memory Tracking (NMT) tracks internal JVM memory allocation categories. It must be enabled at startup:

```sh
java \
  -XX:NativeMemoryTracking=summary \
  -jar app.jar
```

Then retrieve statistics:

```sh
jcmd 12345 VM.native_memory summary
```

NMT can help distinguish heap usage from several categories of native memory managed by the JVM. It does not track every allocation made by native libraries outside the JVM; when investigating JNI/native leaks, OS tools or suitable profilers are still needed. NMT carries overhead, so enable it only when measurement is needed and evaluate its cost in the target environment.

### Heap histograms and heap dumps

The following commands can be useful when investigating objects retaining large amounts of memory:

```sh
jcmd 12345 GC.class_histogram
jcmd 12345 GC.heap_dump heap.hprof
```

These operations can consume significant time, CPU, I/O, and disk space; a heap dump often has a major impact and can contain sensitive data inside objects. Do not run them arbitrarily on heavily loaded systems. Check `jcmd 12345 help GC.class_histogram` or `help GC.heap_dump` to inspect options for your VM version.

## 11. Monitoring collectors via the Java Management API

Applications can read collector statistics via `GarbageCollectorMXBean`. This is useful for exporting counts and times into metrics, though collector names are implementation-provided information rather than standard identifiers for driving business logic.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcMetricsSnapshot {
    public static void main(String[] args) {
        for (GarbageCollectorMXBean gc
                : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf(
                    "collector=%s, count=%d, timeMs=%d%n",
                    gc.getName(),
                    gc.getCollectionCount(),
                    gc.getCollectionTime());
        }
    }
}
```

`getCollectionCount()` and `getCollectionTime()` may return negative values if the VM does not provide corresponding statistics. Reported time is cumulative collection time as defined by the VM, not necessarily equal to total request-observed pause time. Use GC logs/JFR when detailed pause and phase analysis is needed.

## 12. Differences between HotSpot and OpenJ9

The collector flag and Unified Logging examples in this article are HotSpot examples. Some Java distributions use Eclipse OpenJ9, which has its own collectors, flags, and tools. OpenJ9 uses different GC policies and diagnostic tooling; do not assume `UseG1GC`, `UseZGC`, `ShenandoahGCMode`, or all HotSpot commands exist.

Safe workflow:

1. Read `java.vm.name` and `java.vm.vendor`.
2. Inspect `java -X` and `java -XX:+PrintFlagsFinal -version` if the VM supports those listing mechanisms.
3. Run `jcmd PID help` on the actual process.
4. Follow the GC/diagnostics guide of your vendor and VM implementation.
5. Test flags in staging with a representative workload.

Even when using a HotSpot distribution, verify whether a specific collector is built and supported on the target OS/CPU. "Based on OpenJDK" does not guarantee every collector or tool is present in every binary.

## 13. Minimal runtime images and diagnostic sidecars

A runtime image built with `jlink` contains only selected modules. When adding only `java.base` and application modules, tools like `jcmd` or `jfr` may be omitted. Relevant modules include `jdk.jcmd` and `jdk.jfr`; inspect the module graph and actual image contents before deciding to include them.

List modules in the runtime:

```sh
runtime/bin/java --list-modules
```

Check tools:

```sh
ls runtime/bin/jcmd runtime/bin/jfr
```

On Windows, use `Get-ChildItem` in `runtime\bin` to inspect `.exe` files. If the production image must stay small and should not include diagnostic tools, you can maintain a separate diagnostic image with a JDK of the same vendor/major version and architecture, and run it in an environment with valid attach permissions. Do not randomly copy `jcmd.exe` or libraries from another JDK into a runtime image.

## 14. Pre-release verification process

1. Record JDK vendor, version, VM name, OS, and architecture.
2. Confirm whether the VM implementation is HotSpot or another VM.
3. List GC flags and test-launch the intended collector on the exact binary.
4. Capture GC initialization logs to confirm the collector initialized.
5. Run representative workloads and compare throughput, pauses, latency tail, CPU, and RSS.
6. Confirm `jcmd`, `jfr`, and needed tools are present in the JDK/runtime image or diagnostic image.
7. Test `jcmd PID help`, `VM.flags`, `GC.heap_info`, and JFR recordings in staging.
8. Verify NMT if needed, and enable it at startup.
9. Evaluate the impact of heap dumps/histograms before using them in production.
10. Document vendor/version, GC flags, benchmark results, and diagnostic commands in the operational runbook.

Do not ship new GC flags to production merely because the VM accepts them. A collector choice should only be finalized after measuring with an application, data, and resource limits similar to production.

## 15. Takeaways

- Collectors and diagnostic commands depend on the VM implementation, vendor, JDK version, OS/CPU, and runtime packaging.
- HotSpot commonly provides Serial, Parallel, G1, and ZGC; Shenandoah is only available in builds that include it.
- ZGC on JDK 24+ is generational; generational Shenandoah became a product feature starting in JDK 25 if supported by the distribution.
- CMS has been removed from HotSpot; do not use outdated CMS guides or flags.
- Verify the collector via flag listings, startup tests, and GC initialization logs.
- Use `jcmd` to query available commands and inspect running JVMs; use JFR/GC logs for analysis.
- NMT must be enabled at startup and does not track all native allocations outside the JVM.
- Heap histograms and heap dumps can have major impact, and file access must be controlled.
- Minimal runtime images may omit tools; check them or maintain a separate diagnostic image.
- Measure collectors on real workloads before selecting one for production.

## References

- [JDK 25 HotSpot GC Tuning Guide](https://docs.oracle.com/en/java/javase/25/gctuning/index.html) — collectors, ergonomics, and how to choose a GC.
- [Available Collectors in HotSpot](https://docs.oracle.com/en/java/javase/25/gctuning/available-collectors.html) — Serial, Parallel, G1, ZGC, and selection guidelines.
- [JDK 25 Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html) — `jcmd`, JFR, NMT, and diagnostic tools.
- [jcmd Command Reference](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html) — syntax, attach permissions, and diagnostic commands.
- [JEP 490: ZGC — Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — generational-only ZGC from JDK 24.
- [JEP 521: Generational Shenandoah](https://openjdk.org/jeps/521) — generational Shenandoah as a product feature in JDK 25.
- [Java 25: Generational Shenandoah release notes](https://docs.redhat.com/en/documentation/red_hat_build_of_openjdk/25/html/release_notes_for_eclipse_temurin_25/openjdk25-features) — support and how to enable generational mode in OpenJDK 25 distributions.
