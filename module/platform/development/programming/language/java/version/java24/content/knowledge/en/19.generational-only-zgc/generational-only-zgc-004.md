# Auditing Startup Scripts and GC Configurations After Upgrading: ZGC Is Generational-Only

> **Chapter:** ZGC Is Now Generational-Only  
> **Module:** `JAVA_VERSION_JAVA24` — examines Java 24 capabilities that remain useful on modern JDKs; distinguishes standard changes, version-dependent behavior, operational choices, and upgrade testing.  
> **Updated:** 2026-11-29. [JEP 490](https://openjdk.org/jeps/490) **removed non-generational ZGC in JDK 24**. On HotSpot JDK 24–27, when `-XX:+UseZGC` is selected, ZGC operates **generationally**; the `ZGenerational` option has been removed. As of JDK 27, the JVM defaults to **G1** if no collector is specified, per [JEP 523](https://openjdk.org/jeps/523). This guide prioritizes configurations **applicable today**; legacy commands appear only for identification and migration, not as usage recommendations.

## 1. Real-World Issues When Upgrading the JVM

A service running JDK 21/23 with non-generational ZGC configured as:

```bash
# LEGACY — for identification only, DO NOT use this command on JDK 24+.
java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar service.jar
```

Upgrading the JDK while keeping the same startup flags can cause:

- The JVM warns that it is **ignoring** an old option, so the app starts but no longer runs the mode operators think it is using.
- The JVM **refuses to start** with `Unrecognized VM option 'ZGenerational'`, depending on version/vendor.
- Someone editing the launcher removes `-XX:+UseZGC` as well, causing the collector to be chosen **by default**—which on JDK 27 is **G1**, violating prior latency requirements.
- Heap/headroom no longer fits after changing collectors, leading to GC pressure, allocation stalls, or memory limit breaches.
- GC observability dashboards still rely on non-generational ZGC assumptions/events and report misleading data.

**Proper fix when you still want ZGC:**

```bash
# JDK 24–27: select ZGC; do not and must not keep ZGenerational.
java -XX:+UseZGC -Xmx4g -jar service.jar
```

**Distinguish two "default" statements:**

1. **Inside ZGC:** starting in JDK 24, only **generational** remains.
2. **The garbage collector the JVM selects if no GC flags are passed:** on **JDK 27 it is G1**, **not ZGC**.

Removing `ZGenerational` does not make ZGC the default collector. To keep ZGC, keep `-XX:+UseZGC`.

## 2. Timeline and Compatibility Across JDKs

| Version | Milestone | Flags That Previously Had Meaning | Current Usage Guidance |
|---|---|---|---|
| **Java 21** | [JEP 439](https://openjdk.org/jeps/439): Generational ZGC selectable; non-generational still common. | `-XX:+UseZGC -XX:+ZGenerational` enabled generational; `-XX:+UseZGC` alone could select non-generational mode. | Understand only to handle rollbacks/migrations from older JDKs. |
| **Java 23** | [JEP 474](https://openjdk.org/jeps/474): generational became the **default mode when selecting ZGC**; non-generational deprecated for removal. | `-XX:-ZGenerational` could still select legacy mode. | Do not carry legacy options to newer releases. |
| **Java 24** | [JEP 490](https://openjdk.org/jeps/490): removed non-generational ZGC. | `-XX:+UseZGC` selects generational ZGC; `ZGenerational` no longer has supported effect. | Remove all `-XX:±ZGenerational` flags. |
| **Java 25–26** | Continues generational-only ZGC in HotSpot. | Use only `-XX:+UseZGC` to request the collector. | Smoke-test flags and performance on the target JDK. |
| **Java 27** | [JEP 523](https://openjdk.org/jeps/523): **G1 is default in all environments** when no collector is chosen. | `-XX:+UseZGC` remains valid to select generational ZGC. | Do not rely on the JVM default when a service requires ZGC. |

**Historical info is not an API to keep forever:** If a Java 21 tutorial requires `-XX:+ZGenerational`, that **is no longer accurate** for JDK 24+. Some JDK 24/25 builds accept it while **printing an ignore warning**, while some JDK 26/27 builds fail with an error; the technical conclusion remains **remove the flag from modern scripts**, and do not use `-XX:+IgnoreUnrecognizedVMOptions` to hide errors.

## 3. How Does Generational ZGC Affect Operations?

ZGC is a low-latency garbage collector: most collection work runs **concurrently** with application threads. The generational model separates a **young generation** for newly created objects and an **old generation** for longer-lived objects; the JVM automatically tunes generation sizes, scheduling, and thresholds.

```mermaid
flowchart LR
    A["Application allocates object"] --> Y["Young generation"]
    Y -->|"Dies early"| F["Reclaim memory"]
    Y -->|"Lives long enough"| O["Old generation"]
    O -->|"When needed"| C["Concurrent GC cycle"]
    A -.->|"Reference stores"| B["GC barriers and generational metadata"]
    B -.-> Y
    B -.-> O
```

ZGC collects without requiring Java programs to call new APIs. The JVM picks the collector from flags and platform, independent of `javac --release 24` or `--enable-preview`.

| Trait | Expected Benefit | What Should Not Be Claimed |
|---|---|---|
| Generational | Handles workloads more efficiently when most objects are short-lived. | "Switching to generational always boosts throughput for every program." |
| Concurrent GC work | Supports low-pause latency for large heaps. | "All pauses are always 0 or guaranteed under 1ms." |
| Auto-tuning | Self-adjusts generation sizes, GC threads, and tenuring thresholds. | "No need to measure heap headroom or allocation stalls." |
| Standard Java semantics | Does not change reference/monitor/JLS semantics in Java code. | "A properly running collector eliminates OOME/container kill risk." |

## 4. JVM Flag Conversion Table

| Found Option | Status Before Upgrade | Decision for JDK 24–27 |
|---|---|---|
| **`-XX:+UseZGC`** | Enabled ZGC; mode depended on pre-24 JDK. | **Keep** if you want to use generational ZGC. |
| **`-XX:+ZGenerational`** | Selected generational ZGC on older JDKs. | **Remove**; no longer a flag to enable. |
| **`-XX:-ZGenerational`** | Selected legacy non-generational ZGC. | **Remove**; this mode has been removed. |
| `-XX:+UseG1GC` | Selects G1. | Use if **intentionally** switching to G1; do not enable alongside `UseZGC`. |
| No GC flag passed | Ergonomics chooses collector. | **JDK 27 defaults to G1**; unsuitable if ZGC is required. |
| `-Xmx<size>` | Maximum Java heap. | **Keep but re-evaluate** against live set and allocation headroom. |
| `-Xms<size>` | Initial/minimum heap. | Tune separately for latency/commit; not required to equal `-Xmx`. |
| `-XX:SoftMaxHeapSize=<size>` | Soft target for heap, **not a hard limit**. | Still supported with ZGC; can grow up to `-Xmx` when needed. |
| `-XX:-ZUncommit` | Does not return unused heap regions to the OS. | Still a tuning option; measure RSS/latency trade-offs. |
| `-XX:ZUncommitDelay=<seconds>` | Wait interval before uncommitting. | Valid depending on JDK; measure by workload. |
| `-XX:+AlwaysPreTouch` | Pre-touches heap pages at startup. | Can increase startup/RSS, suitable for some low-latency configs. |
| `-Xlog:gc*`, `-Xlog:gc+init=info` | GC logging. | Useful for verifying collector, pauses, and GC pressure. |

### 4.1. Why Not Use an Option to Ignore JVM Errors?

Do not add `-XX:+IgnoreUnrecognizedVMOptions` just so the process still starts with `ZGenerational`. "Error-free startup" can mask invalid flags, leading operators to believe a collector was selected when it actually was not. **Inventory, remove, and re-verify** is the auditable solution.

## 5. Where in the System Can Legacy Flags Hide?

Do not edit only a single line in `start.sh`: multiple layers can **inject JVM options** that do not appear in Java source code.

| Places That May Contain Flags | What to Check |
|---|---|
| Shell/PowerShell/Windows Service | `*.sh`, `*.ps1`, `*.bat`, `*.cmd`, systemd `ExecStart`, service wrappers. |
| Java launcher environment | `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, `_JAVA_OPTIONS`. |
| External tooling | `JAVA_OPTS`, `JAVA_OPTIONS` read **by frameworks/buildpacks/wrappers**; not all are consumed automatically by `java`. |
| Docker image | `ENTRYPOINT`, `CMD`, Dockerfiles, and scripts copied in. |
| Kubernetes | `command`, `args`, `env`, ConfigMaps, Helm values, rendered manifests, operator defaults. |
| CI/CD | Maven/Gradle JVM args, smoke-test jobs, runner environment, release pipelines. |
| Monitoring/APM | Startup hooks and instrumentation agents may inject flags automatically. |

### 5.1. On Linux/macOS: Static Scan

```bash
# Run in an authorized project directory; limit to text file extensions.
grep -RInE --include='*.sh' --include='*.yml' --include='*.yaml' \
  --include='Dockerfile*' --include='*.properties' \
  'ZGenerational|UseZGC|UseG1GC|SoftMaxHeapSize' .

# Print only the variable NAME containing the legacy flag, not the full value (which may hold secrets).
for name in JAVA_TOOL_OPTIONS JDK_JAVA_OPTIONS _JAVA_OPTIONS; do
  if printenv "$name" 2>/dev/null | grep -q 'ZGenerational'; then
    printf 'Found ZGenerational in %s\n' "$name"
  fi
done
```

Do not print entire variables containing credentials/tokens to public CI logs; filter or mask data before sharing. Some configurations are generated dynamically by Helm/operators or fetched outside the repository, so **a static scan does not prove the entire runtime is clean**.

### 5.2. On Windows PowerShell

```powershell
Get-ChildItem -Recurse -File -Include *.ps1,*.cmd,*.bat,*.yaml,*.yml,*.properties |
  Select-String -Pattern "ZGenerational|UseZGC|UseG1GC|SoftMaxHeapSize"

@("JAVA_TOOL_OPTIONS", "JDK_JAVA_OPTIONS", "_JAVA_OPTIONS") |
  ForEach-Object {
    $value = [Environment]::GetEnvironmentVariable($_)
    if ($value -match "ZGenerational") {
      Write-Warning "Detected ZGenerational in environment variable $_"
    }
  }
```

This finds issues **on the current machine**. Production may run under a different process manager or image, so inspect the actual running process in the next section.

## 6. Fixing Startup Scripts on Linux and Windows

### 6.1. POSIX Shell: `start-service.sh`

```bash
#!/bin/sh
set -eu

JAVA_BIN=java
APP_JAR=service.jar

# JDK 24+: ZGC is generational-only.
exec "$JAVA_BIN" \
  -XX:+UseZGC \
  -Xms512m -Xmx4g \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags \
  -jar "$APP_JAR"
```

`exec` replaces the shell with the Java process, letting containers/service managers deliver SIGTERM and track the exit code of the actual process. `-Xms512m -Xmx4g` are **illustrative numbers only**, not a claim that every 4 GiB container has room for `-Xmx4g`. JAR paths and log policies must match your deployment.

### 6.2. Windows PowerShell: `start-service.ps1`

```powershell
param([string]$Jar = "service.jar")

$jvmArgs = @(
    "-XX:+UseZGC",
    "-Xms512m",
    "-Xmx4g",
    "-Xlog:gc*,gc+init=info:stdout:uptime,level,tags"
)

& java @jvmArgs -jar $Jar
exit $LASTEXITCODE
```

PowerShell uses **array arguments**, avoiding `Invoke-Expression` to concatenate command strings from untrusted input. Under a Windows Service, `java` may resolve to a different path than `JAVA_HOME`; verify the actual Java version.

### 6.3. Illustrative Diff of What Needs Fixing

```diff
- java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar service.jar
+ java -XX:+UseZGC -Xmx4g -jar service.jar

- java -XX:+UseZGC -XX:+ZGenerational -Xmx4g -jar service.jar
+ java -XX:+UseZGC -Xmx4g -jar service.jar
```

The two `-` lines above are **legacy configurations to delete**, not commands to run on current JDKs. If the goal is to **switch to G1**, evaluate and document the performance rationale rather than accidentally dropping `-XX:+UseZGC`.

## 7. Verifying Startup and the Actually Selected GC

### 7.1. Checking JVM Flag Acceptance on the Target JDK

```bash
java -version
java -XX:+UseZGC -Xlog:gc+init=info -version

# On JDK 27: no GC specified → JVM defaults to G1.
java -Xlog:gc+init=info -version
```

GC initialization log output shows the active collector, though wording and labels can vary by vendor and JDK version. Do not write tests asserting **an exact fixed log string**. If a JVM build or architecture does not support ZGC, the program may fail to start; catch this in CI.

### 7.2. `PrintFlagsFinal` on Linux and PowerShell

```bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
  grep -E 'UseZGC|UseG1GC|SoftMaxHeapSize|ZUncommit'
```

```powershell
java -XX:+UseZGC -XX:+PrintFlagsFinal -version 2>&1 |
  Select-String 'UseZGC|UseG1GC|SoftMaxHeapSize|ZUncommit'
```

Check that `UseZGC` is active and two collectors are not enabled simultaneously. However, this command **launches a new JVM**; it does not yet prove the deployed process uses the same options.

### 7.3. Running Process: `jcmd`

```bash
# Replace PID 12345 with the real PID, run on the right host/namespace and user.
jcmd -l
jcmd 12345 VM.version
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
```

These commands confirm the **JDK build**, startup flags, and heap state of the real JVM. `VM.flags -all` shows a broader list if supported by the runtime. `jcmd` requires attach permissions/matching user, and not all container runtime images include the tool; use logs/metrics when attach permissions are restricted. **Do not post full `VM.command_line` output** to public tickets if the launcher passes tokens or secrets.

## 8. GC Logging and Java Flight Recorder After Upgrading

### 8.1. Log Configuration with Rotation

```bash
java -XX:+UseZGC -Xms512m -Xmx4g \
  -Xlog:gc*,gc+init=info:file=zgc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar service.jar
```

Monitor GC cycles, memory occupancy, pause durations, allocation stall indicators, and collector initialization. In containers, sending logs to stdout may also be preferable to writing files. Use `java -Xlog:help` to inspect supported tags/levels; do not enable every tag at `trace` in production without measuring logging overhead.

### 8.2. JFR and Observability Limitations on JDK 27

```bash
java -XX:+UseZGC -Xms512m -Xmx2g \
  -XX:StartFlightRecording=filename=zgc.jfr,dumponexit=true,settings=profile \
  -jar service.jar
jfr summary zgc.jfr
```

**JDK 27 Note (JDK-8382740):** Oracle **disabled the `jdk.OldObjectSample` event** when using generational ZGC due to performance impact from weak references in the old generation. Some other updates may also backport this change. Consequently:

- Leak profiling dashboards relying on this event may **have no data**, even when GC operates normally.
- Absence of the event **does not prove** the application has no memory leak.
- Use other supported JFR events/heap metrics, heap dumps, or suitable tools, while evaluating collection overhead.
- Record observability changes as part of migration; do not check only whether the service responds to HTTP requests.

## 9. Java Example to Verify the JVM and Run an Allocation Workload

The file `ZgcRuntimeAudit.java` uses standard Java APIs. It prints the VM version, GC MXBeans, and allocates short-lived objects for log observation. This example **does not change the GC** and does not guarantee a fixed collection count.

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.RuntimeMXBean;

public final class ZgcRuntimeAudit {
    private static volatile byte[][] retained;

    public static void main(String[] args) throws InterruptedException {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

        System.out.println("VM: " + runtime.getVmName());
        System.out.println("Version: " + runtime.getVmVersion());
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("Collector: %s, cycles=%d%n",
                    gc.getName(), gc.getCollectionCount());
        }

        byte[][] slots = new byte[32][];
        for (int i = 0; i < 2048; i++) {
            int index = i % slots.length;
            slots[index] = new byte[256 * 1024];
            slots[index][0] = (byte) i;
        }
        retained = slots;

        System.out.println("Heap used bytes: "
                + memory.getHeapMemoryUsage().getUsed());
        for (GarbageCollectorMXBean gc :
                ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("After allocations: %s, cycles=%d%n",
                    gc.getName(), gc.getCollectionCount());
        }
        int seconds = args.length == 0 ? 0 : Integer.parseInt(args[0]);
        if (seconds > 0) {
            Thread.sleep(seconds * 1_000L);
        }
    }
}
```

Run using an actual JDK 24 or newer:

```bash
javac --release 24 ZgcRuntimeAudit.java

java -XX:+UseZGC -Xms128m -Xmx512m \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags ZgcRuntimeAudit

java -XX:+UseG1GC -Xms128m -Xmx512m \
  -Xlog:gc*,gc+init=info:stdout:uptime,level,tags ZgcRuntimeAudit
```

The program allocates roughly 512 MiB in total **over multiple passes** while keeping at most 32 arrays of 256 KiB (~8 MiB) live at once, plus overhead. Collector bean counts, bean names, cycle counts, and reported memory usage depend on the JVM, GC, JIT, and measurement timing. **Do not hardcode collection counts or bean names** in correctness tests. If you need time for `jcmd` to attach, pass a duration in seconds such as `ZgcRuntimeAudit 10`.

## 10. Heap Sizing and Latency After Moving to Generational ZGC

Oracle's JDK 24 and 27 documentation both emphasize: with ZGC, the most important tuning knob is usually **`-Xmx`**. ZGC collects concurrently while the application allocates, so the heap must hold the **live set** and have enough **headroom** for Java threads to keep allocating while GC runs.

| Metric | If Constrained | Proper Remediation |
|---|---|---|
| **Live set** | Insufficient room for live data. | Measure retained heap, reduce object retention, or raise max heap reasonably. |
| **Allocation rate** | GC cannot keep pace with new allocations. | Profile allocations, check GC CPU and headroom. |
| **GC CPU / throttling** | Concurrent GC threads face CPU contention; tail latency may degrade. | Measure CPU quota, thread pressure, and throughput; do not blindly tweak GC flags. |
| **Heap headroom** | Allocation stalls or OOME may occur. | Measure heap occupancy; consider raising `-Xmx` within RSS limits. |
| **Container memory** | RSS includes heap, metaspace, stacks, direct buffers, code cache, native memory. | Leave buffer outside `-Xmx` and watch for cgroup OOM kills. |
| **Latency stability** | Commit/uncommit can cause spikes; warm-up also has cost. | Test `-Xms`/`-Xmx` and `AlwaysPreTouch` with real benchmarks. |

### 10.1. Soft Maximum Is Not a Hard Limit

```bash
java -XX:+UseZGC -Xms1g -Xmx5g \
  -XX:SoftMaxHeapSize=4g \
  -jar service.jar
```

`-XX:SoftMaxHeapSize=4g` is a **soft target** for ZGC heuristics; when needed, the JVM can grow the heap up to **`-Xmx5g`**. Even so, process RSS still includes native allocations. `SoftMaxHeapSize` must never be treated as the container's hard memory limit.

### 10.2. Uncommit and `-Xms = -Xmx`

By default, ZGC can **return unused heap regions to the OS**. It will not shrink below `-Xms`; if `-Xms = -Xmx`, uncommit is effectively disabled as a consequence of the minimum heap size.

```bash
# Test only in environments with ample RAM; trades off higher startup/RSS.
java -XX:+UseZGC -Xms4g -Xmx4g \
  -XX:+AlwaysPreTouch -jar service.jar
```

Oracle suggests considering this configuration when prioritizing latency stability, though it is **not a best practice for every service**. For small applications or RAM-constrained containers, the trade-off may be unacceptable. Choose values based on heap profiles, allocation pressure, and SLAs, rather than copying from another machine.

### 10.3. Do Not Use G1 Flags to Tune ZGC

`-XX:G1HeapRegionSize`, `-XX:G1IHOP`, and G1-only parameters do not replace setting sufficient `-Xmx` for ZGC. `-XX:MaxGCPauseMillis` is a pause target documented by Oracle for G1/Parallel; do not use it expecting ZGC to hit a hard target. **Avoid enabling two collectors at once**, and simplify launchers down to genuinely supported flags.

## 11. Docker, Kubernetes, and Release Pipelines

### 11.1. Container Image Selecting One Collector Deliberately

```dockerfile
# Illustrative: replace with a supported image/version in production.
FROM eclipse-temurin:25-jre
WORKDIR /app
COPY service.jar /app/service.jar
ENTRYPOINT ["java", "-XX:+UseZGC", "-Xms512m", "-Xmx2g", "-jar", "/app/service.jar"]
```

Buildpacks/operators can alter the ENTRYPOINT or inject JVM flags from the environment. Verify the **image digest** and actual Pod command line; the Java process may run a different JDK version than expected from the container tag.

### 11.2. Kubernetes Container Example

```yaml
# Standalone snippet, not a complete Deployment.
containers:
  - name: service
    image: registry.example.invalid/service:jdk27
    command: ["java"]
    args:
      - "-XX:+UseZGC"
      - "-Xms512m"
      - "-Xmx2g"
      - "-Xlog:gc*,gc+init=info:stdout:uptime,level,tags"
      - "-jar"
      - "/app/service.jar"
    resources:
      requests:
        memory: "3Gi"
      limits:
        memory: "3Gi"
```

This example **leaves** 1 GiB between `-Xmx2g` and the `3Gi` limit for off-heap regions; **it is not a universal formula**. Actual memory needs depend on direct memory, thread counts, metaspace, JIT, JNI, and workload.

### 11.3. CI Gates Must Check Both Static Config and Runtime

1. **Static:** scan built/rendered configuration files; **fail if the `ZGenerational` string remains** on JDK 24+ paths.
2. **JVM smoke:** using the **exact target JDK image**, run `java -XX:+UseZGC -Xlog:gc+init=info -version`; verify the process starts.
3. **App smoke:** run the real JAR with production-like flags; verify health, error logs, collector, and memory.
4. **Load tests:** compare p50/p95/p99, CPU, heap, allocation stalls, GC pauses, and RSS under representative load.
5. **Observability:** verify JFR/GC dashboards remain meaningful, especially `OldObjectSample` on newer JDKs.
6. **Rollback:** store matching images/JDKs and JVM flag sets; do not try to share identical startup flags between JDK 21 and 27.

## 12. Keep ZGC or Choose G1 on JDK 27?

ZGC is often considered when **tail latency** is critical, but it carries concurrent GC costs and heap headroom demands. G1 is designed to balance throughput and pause goals for many applications; on JDK 27, it is the default collector in all environments.

| Operational Goal | Option to Test | Mandatory Measurements |
|---|---|---|
| Very sensitive to p99/p999, large heap | Generational ZGC with `-XX:+UseZGC`. | Allocation stalls, GC CPU, memory headroom, p99. |
| Balanced throughput/latency with minimal tuning | G1 (JDK 27 default or `-XX:+UseG1GC`). | Throughput, p95/p99, GC pauses, CPU/RSS. |
| High batch throughput | Test G1/Parallel/ZGC on the same target JVM. | Jobs/sec, total CPU, memory, pause acceptability. |
| Small container, limited RAM | Benchmark properly before choosing. | Peak RSS, native overhead, startup, and OOM kills. |

```bash
# Same JDK, same artifact, and same resource limits:
java -XX:+UseG1GC -Xms1g -Xmx4g -Xlog:gc* -jar service.jar
java -XX:+UseZGC  -Xms1g -Xmx4g -Xlog:gc* -jar service.jar
```

**Do not** compare JDK 23 non-generational ZGC against JDK 27 G1 and attribute all differences to JEP 490: JIT, GC, compact object headers, AOT, and runtime changes all exist too. To choose a current collector, compare **G1 and ZGC on the same JDK version**, in the same container, with the same workload and warm-up conditions.

## 13. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `Unrecognized VM option 'ZGenerational'` | Flag was removed; JVM rejects it. | Remove both `-XX:+ZGenerational` and `-XX:-ZGenerational`. |
| Warning `Ignoring option ZGenerational` while app still runs | Flag is obsolete and no longer changes GC mode. | Remove flag even if JVM starts; tighten CI static checks. |
| JDK 27 runs G1 despite previously using ZGC | Launcher dropped `-XX:+UseZGC`. | Keep `UseZGC` if intended; verify via logs/flags. |
| Both `UseZGC` and `UseG1GC` present | Multiple flag injection sources conflicting. | Consolidate configuration so only one collector is selected. |
| Startup still reports old flag despite script edit | Environment variable, Helm-rendered config, or image wrapper. | Inspect the live process via `jcmd` and the image entrypoint. |
| `java -version` looks right, but service runs a different Java | Multiple Java installations or undeployed image. | Check `jcmd PID VM.version`, image digest, and runtime logs. |
| Service shows allocation stalls or OOME | Insufficient heap headroom or concurrent GC falling behind allocation. | Measure live set, allocation rate, GC CPU, and cgroups; adjust capacity. |
| RSS exceeds `SoftMaxHeapSize` | Soft max is not a hard cap, and off-heap regions exist. | Monitor `-Xmx`, native memory, and container RSS. |
| JFR lacks `jdk.OldObjectSample` on JDK 27 | Event is disabled for generational ZGC. | Use alternative diagnostics; do not conclude there are no leaks. |
| GC log does not appear | Wrong log path/permissions/flags or container stdout redirection. | Verify `-Xlog:help`, path, and log rotation. |
| `jcmd` cannot attach | Wrong namespace/user, image lacks tools, or policy blocks attach. | Run with appropriate host/user or granted observability tools. |
| Slower after upgrade | Not just GC: JDK, heap, CPU quota, and workload may differ. | Separate same-JDK collector comparisons from before/after upgrade measurements. |

## 14. Checklist for a JDK Upgrade PR

```text
[ ] Record old/new JDK vendor, build, OS/CPU, and image digest.
[ ] Confirm which collector was used before the upgrade.
[ ] Search for ZGenerational in scripts, manifests, CI, and env.
[ ] Remove both -XX:+ZGenerational and -XX:-ZGenerational on JDK 24+.
[ ] Keep -XX:+UseZGC if ZGC is still required.
[ ] Do not enable G1 and ZGC flags simultaneously.
[ ] Re-evaluate -Xmx, -Xms, SoftMaxHeapSize, container RSS/headroom.
[ ] Smoke-test java -version and -Xlog:gc+init on the target JDK.
[ ] Smoke-test the real application; inspect effective JVM flags/logs.
[ ] Compare p50/p95/p99, CPU, RSS, GC pauses, and allocation stalls.
[ ] Verify JFR/GC dashboards, especially OldObjectSample.
[ ] Canary rollout, verify alerts, and prepare JDK+flags rollback.
```

### 14.1. When Is a PR Acceptable?

- **Valid config:** No `ZGenerational` remains; `UseZGC` is explicitly set if ZGC is desired.
- **Valid runtime:** `VM.version`, `VM.command_line`, and GC init logs of the **actual process** match the design.
- **Healthy app:** startup and health/integration tests pass without rejected flags or OOME.
- **SLAs met:** latency, CPU, GC pressure, and heap/RSS sit within agreed thresholds.
- **Recovery plan:** rollback covers both the JDK image and JVM arguments compatible with the older release.

If rolling back to JDK 21, `-XX:+UseZGC` **does not automatically guarantee** generational mode as in JDK 27. Each major JDK therefore needs a matching launcher/configuration; never maintain a shared flag set assuming identical semantics.

## 15. Self-Check Exercises

**Exercise 1 — Migrating from JDK 23:** Given `java -XX:+UseZGC -XX:-ZGenerational -Xmx4g -jar app.jar`, write a JDK 27 launcher command that still uses ZGC. *Answer:* Remove `-XX:-ZGenerational`, keep `-XX:+UseZGC`, and verify the GC init log.

**Exercise 2 — Two kinds of defaults:** Explain why "ZGC is generational-only" **does not** mean "HotSpot JDK 27 runs ZGC by default." *Hint:* JEP 523 selects G1 if no GC flag is supplied.

**Exercise 3 — Ignored flag:** A JDK 25 app runs with the warning `Ignoring option ZGenerational`. Should it be left alone because "it has no impact"? *Hint:* No; newer JVMs can fail startup, and the configuration no longer reflects real behavior.

**Exercise 4 — Soft maximum:** With `-Xmx5g -XX:SoftMaxHeapSize=4g`, can ZGC use 4.5 GiB of Java heap? *Yes,* soft max is not a hard limit.

**Exercise 5 — Container memory:** Image limit is 3 GiB with `-Xmx3g`. List the off-heap native regions needing headroom and explain why the Pod can be OOMKilled even if the heap never exceeds `-Xmx`.

**Exercise 6 — JFR:** After upgrading to JDK 27, `jdk.OldObjectSample` does not appear. Why can't you conclude there are no leaks? *Hint:* the event is disabled with generational ZGC.

**Exercise 7 — Choosing a collector:** Design an A/B test on JDK 27 for G1 and ZGC with identical workload, `-Xmx`, CPU quota, and warm-up. Record p99, GC stalls, CPU, and peak RSS.

**Exercise 8 — Finding injected flags:** The Helm manifest has no `ZGenerational`, yet the JVM still fails with the flag error. Check `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, startup wrappers, image entrypoints, and buildpacks.

**Exercise 9 — Checking the right PID:** The terminal reports JDK 27, while the service runs a different JVM. Show `jcmd PID VM.version` and `jcmd PID VM.command_line` for diagnosis.

**Exercise 10 — Rollback:** Why does rolling back from JDK 27 to JDK 21 require re-checking generational flags instead of merely swapping the image tag?

## 16. Conclusion

Starting in **JDK 24**, **ZGC is generational-only**. You must **completely remove the `ZGenerational` flag** from JDK 24–27 launchers; do not keep `+ZGenerational` or `-ZGenerational` even when an older JVM build still accepts it with an ignore warning. When an application **needs ZGC**, you must still pass **`-XX:+UseZGC`**. On **JDK 27**, if no GC is specified, HotSpot defaults to **G1**, not ZGC.

A successful migration requires verifying **both configuration code and the live process**: scripts, environment variables, Docker/Kubernetes, CI runners, `jcmd`, startup logs, heap/headroom sizing, JFR, and SLA metrics. Parameters such as `-Xmx`, `SoftMaxHeapSize`, uncommit, and GC logging remain valuable, but must be tuned against the **current runtime and workload**, not pre-Java 24 non-generational ZGC guidance.

## 17. Official Documentation

1. [OpenJDK — JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490) — the transition point in JDK 24.
2. [OpenJDK — JEP 439: Generational ZGC](https://openjdk.org/jeps/439) — JDK 21 context for reading legacy configs.
3. [OpenJDK — JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474) — JDK 23 change prior to removing legacy mode.
4. [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) — confirms JEP 490.
5. [Oracle — Java SE 24, The Z Garbage Collector](https://docs.oracle.com/en/java/javase/24/gctuning/z-garbage-collector.html) — confirms `ZGenerational` removal; heap sizing and uncommit.
6. [Oracle — Java SE 27, The Z Garbage Collector](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html) — current guidance on headroom, `-Xmx`, `SoftMaxHeapSize`, uncommit, and latency.
7. [Oracle — JDK 27 `java` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — `-XX:+UseZGC` and supported GC flags.
8. [OpenJDK — JEP 523: Make G1 the Default Garbage Collector in All Environments](https://openjdk.org/jeps/523) — default collector change in JDK 27.
9. [Oracle — JDK 27 `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — checking `VM.command_line`, `VM.flags`, `GC.heap_info`.
10. [Oracle — JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — `jdk.OldObjectSample` disabled with generational ZGC (JDK-8382740).
11. [Inside.java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) — default GC and JFR updates in recent JDKs.
12. [Oracle — JDK 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/) — guidance on collector selection and workload tuning.
13. [Oracle — JDK 27 Garbage-First GC](https://docs.oracle.com/en/java/javase/27/gctuning/garbage-first-g1-garbage-collector.html) — comparing G1 and ZGC on the target runtime.
14. [Oracle — JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — record of non-generational ZGC removal.

> **Limitations:** Sample Dockerfiles, YAML snippets, scripts, and `-Xmx` numbers are educational examples; choose real artifacts/images and memory budgets appropriate for your production system. The Markdown authoring step (STEP 4) did not independently execute benchmarks, CI, or STEP 6 academic Content QA.
