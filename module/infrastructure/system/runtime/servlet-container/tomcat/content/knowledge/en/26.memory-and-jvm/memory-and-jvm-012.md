# Verifying That JVM Settings Are Actually Applied

## 1. Why "Setting a JVM Option" Does Not Mean "Tomcat Is Using It"

When operating Apache Tomcat for Java web applications, engineers often configure `-Xmx`, `-Xms`, GC collectors, system properties, or diagnostic flags in scripts, container images, or service managers. It is easy for a repository configuration to look right while the live process starts through a **different launch path** or receives a different set of options.

For example, `setenv.sh` might contain:

~~~bash
CATALINA_OPTS="-Xms512m -Xmx2g -XX:+UseG1GC"
~~~

Yet the live instance was launched directly by systemd calling `/usr/bin/java` with `-Xmx1024m`; or a new image injects `JAVA_TOOL_OPTIONS` from the platform; or the Pod only has a 1 GiB memory limit. Thus, seeing a line in a file **does not prove a 2 GiB heap is active**.

Three layers must be verified:

1. **Configuration intent (desired):** what do files, manifests, or deployment specs request?
2. **Process inputs (actual input):** which flags and environment variables did the exact Java process receive at launch?
3. **Effective values and runtime behavior (effective/observed):** what heap, GC, container awareness, native memory, and actual limits did the JVM pick?

~~~text
Desired configuration
  - setenv.sh / service unit / manifest
                  |
                  v
Startup mechanism and environment
  - catalina.sh, systemd, container entrypoint,
    Windows service, launch agent
                  |
                  v
Actual Java process
  - java launcher options / env injection
                  |
                  v
JVM effective flags and runtime limits
  - heap, GC, threads, container memory
                  |
                  v
Observed process behavior
  - memory usage, GC pause, OOM, readiness
~~~

This lesson in the **Memory and JVM** chapter explains how to verify each layer using the live running Tomcat process rather than reading a single config file. The goal is stable operations for Connectors, Servlets, sessions, JDBC pools, and WARs—especially across multiple Tomcat instances, containers, or Kubernetes.

## 2. JVM Configuration Sources Can Stack

Depending on startup method, a Tomcat instance can receive JVM options from many sources:

| Source | Example | Common pitfalls |
|---|---|---|
| `$CATALINA_BASE/bin/setenv.sh` | `CATALINA_OPTS="-Xmx2g"` | Service doesn't launch via `catalina.sh` |
| `$CATALINA_HOME/bin/setenv.sh` | Shared flags | Wrong instance when multiple `CATALINA_BASE` exist |
| `JAVA_OPTS` | Heap/system properties | Also applied when running Tomcat stop commands |
| `CATALINA_OPTS` | Server-only startup flags | Ignored if a wrapper bypasses scripts |
| `JDK_JAVA_OPTIONS` | Modern JDK Java launcher options | Injected from environment outside scripts |
| `JAVA_TOOL_OPTIONS` | Tool/VM initialization JVM options | Overlooked when checking command lines or swapping envs |
| `_JAVA_OPTIONS` | Vendor/HotSpot-specific overrides | Portability not guaranteed |
| systemd unit/drop-in | `EnvironmentFile`, `ExecStart` | Unit edited without restarting the service |
| Docker `ENTRYPOINT`/`CMD` | `java -Xmx...` | Container overrides command |
| Kubernetes Pod spec | `env`, `command`, `args` | New manifest hasn't rolled out to live Pods |
| Windows Tomcat service | procrun Java options | `setenv.bat` does not control the service |
| Custom org scripts | launch wrappers / CI variables | Flag concatenation order obscured |

**Never infer JVM flag precedence solely from a table.** Java launchers, environment variables, wrappers, and JVM versions differ in handling; duplicate flags may override each other, while conflicting flags can stop the JVM from starting. Check the **final inputs and effective values of the live process**.

Never print full command lines or environments publicly if they may contain passwords, truststore secrets, tokens, internal endpoints, or sensitive Java system properties.

## 3. `JAVA_OPTS` vs `CATALINA_OPTS`

In Tomcat's standard `catalina.sh`/`catalina.bat` scripts, the two variables serve distinct purposes:

- `JAVA_OPTS` holds Java options applied to most operations run by the script, potentially including server stop commands.
- `CATALINA_OPTS` applies specifically to starting the Tomcat server (`run` and `start`); ideal for heap, GC, or server-only configs.

Example `$CATALINA_BASE/bin/setenv.sh`:

~~~bash
#!/bin/sh
CATALINA_OPTS="$CATALINA_OPTS -Xms512m -Xmx2048m"
CATALINA_OPTS="$CATALINA_OPTS -XX:+UseG1GC"
CATALINA_OPTS="$CATALINA_OPTS -Dapp.environment=staging"
export CATALINA_OPTS
~~~

This is an illustrative config. `-Dapp.environment` should hold only non-sensitive data. Never pass secrets via `-Dpassword=...` because they leak through command lines, JMX, thread/heap diagnostics, and management tools.

When a systemd unit invokes `catalina.sh run`, `setenv.sh` can be sourced. If the unit launches `java ... org.apache.catalina.startup.Bootstrap` directly, Tomcat scripts **never execute** to resolve those variables.

To know real effect, answer: "By **which command**, from **which script**, and in **which environment** was this process launched?" Then read the JVM's actual effective flags.

## 4. `setenv.sh` and Multiple Tomcat Instances

Tomcat commonly separates:

- `CATALINA_HOME`: shared Tomcat distribution installation directory.
- `CATALINA_BASE`: instance-specific config, logs, work, and webapps directory.

~~~text
/opt/tomcat/                         CATALINA_HOME
/srv/tomcat-orders/                 CATALINA_BASE #1
    bin/setenv.sh
    conf/server.xml
    logs/
/srv/tomcat-reports/                CATALINA_BASE #2
    bin/setenv.sh
    conf/server.xml
    logs/
~~~

When each instance needs a different heap, placing `setenv.sh` under its own `CATALINA_BASE/bin` works well. Standard scripts check designated locations per their logic; do not assume a file placed arbitrarily elsewhere will be read.

Suppose one host runs two Tomcat instances:

| Instance | `CATALINA_BASE` | Intended heap |
|---|---|---|
| Orders | `/srv/tomcat-orders` | `-Xmx2g` |
| Reports | `/srv/tomcat-reports` | `-Xmx1g` |

Verification must match **PID to instance** before calling `jcmd`. Checking the Reports PID and seeing 1 GiB does not mean Orders missed `-Xmx2g`.

Also avoid checking just `java -version` from your personal shell: it may point to a different JDK than the running Tomcat process.

## 5. Step One: Verify Exact PID and Java Binary

On an authorized Linux host, start with read-only commands:

~~~bash
ps -eo pid,ppid,user,etime,comm,args | grep '[o]rg.apache.catalina.startup.Bootstrap'
jcmd -l
~~~

`jcmd -l` lists Java processes visible to your account/JDK tools. It is not guaranteed to discover every JVM across all containers/namespaces.

Once you pick the right PID:

~~~bash
PID=12345
readlink -f /proc/$PID/exe
ps -p "$PID" -o pid,ppid,user,etime,args
~~~

`12345` is an example PID, **not your system's real PID**. In Linux containers, host PIDs and container PIDs differ. Run `jcmd` inside the target PID namespace with proper permissions, or via supported attach tooling.

Key checks:

- `/proc/<pid>/exe` shows the actual Java executable used by the process on Linux.
- `ps args` shows command-line flags, yet **misses environment-injected options**.
- Command lines can hold secrets: never paste raw outputs into chats/tickets.
- Confirm Connector ports, `CATALINA_BASE`, service names, or deploy metadata to avoid mixing instances.
- Minimal Java images may omit `jcmd`; use authorized alternatives or secure monitoring channels.

If the process turns out not to be the expected Tomcat instance, stop and correct the PID. All subsequent checks must target the **exact live JVM serving the app**.

## 6. Core Tool: `jcmd VM.command_line`

On HotSpot/OpenJDK with attach enabled and proper permissions:

~~~bash
jcmd 12345 VM.command_line
~~~

Exact output varies by JVM/version, usually showing the Java command, launcher args, and JVM arguments. Illustrative output:

~~~text
12345:
VM Arguments:
jvm_args: -Xms512m -Xmx2048m -XX:+UseG1GC
java_command: org.apache.catalina.startup.Bootstrap start
java_class_path (initial): ...
Launcher Type: SUN_STANDARD
~~~

This is **simulated output** for explanation, not real system output.

Value of this command:

1. Confirms what Java process is actually running.
2. Shows JVM arguments passed in as reported by HotSpot.
3. Cross-checks intent in `setenv.sh`, service units, or manifests.
4. Spots missing or duplicated options.

**Limitation:** command-line output does not replace checking **effective VM flags**. Some values are derived ergonomically from CPU/memory/container limits, modified by environment variables/wrappers, and outputs can hold sensitive data. Always inspect `VM.flags` and runtime memory metrics too.

## 7. Core Tool: `jcmd VM.flags`

To inspect a set of currently active flags:

~~~bash
jcmd 12345 VM.flags
~~~

For fuller details where supported by HotSpot/JDK version:

~~~bash
jcmd 12345 VM.flags -all
~~~

Key flags to compare:

| Group | Typical flags/values to inspect |
|---|---|
| Heap | `InitialHeapSize`, `MaxHeapSize`, `MinHeapSize` (if present) |
| Auto heap sizing | `InitialRAMPercentage`, `MaxRAMPercentage` |
| Container awareness | `UseContainerSupport` on supporting builds |
| GC | `UseG1GC`, `UseZGC`, `UseParallelGC`, `UseSerialGC`, or active collector |
| Metaspace | `MaxMetaspaceSize`, `MetaspaceSize` |
| Direct buffers | `MaxDirectMemorySize` when supported by JVM |
| Thread stack | `ThreadStackSize` and `-Xss` mapping |
| Diagnostics | `NativeMemoryTracking` when enabled |
| JIT/code cache | `ReservedCodeCacheSize` and related flags |

`VM.flags -all` on many HotSpot releases displays values plus origin markers (`command line`, `default`, `ergonomic`). Format and flag names vary across JDKs; verify real output before writing parsers.

Key tip: `-Xmx2048m` usually appears in effective flags as `MaxHeapSize` in **bytes**, not literally `-Xmx2048m`. Never grep solely for `-Xmx` and assume it's missing when `MaxHeapSize` is right.

## 8. Distinguishing "Input Arguments" from "Effective Values"

Not every JVM setting is passed explicitly. Without `-Xmx`, the JVM may compute max heap from available memory, container support, and `MaxRAMPercentage`.

~~~text
Requested:
  -XX:MaxRAMPercentage=50

Observed effective:
  MaxHeapSize = 1610612736 bytes  (e.g. 1.5 GiB)

Container memory:
  3 GiB
~~~

Here `MaxHeapSize` sits near 50% of the 3 GiB cap. However, real results are subject to alignment rules, min/max bounds, and version differences; never rely on naive multiplication as sole proof.

If both appear together:

~~~text
-Xmx2g
-XX:MaxRAMPercentage=50
~~~

On standard HotSpot, `-Xmx` sets an explicit heap limit, so the percentage flag **does not determine `MaxHeapSize`**. Seeing `MaxRAMPercentage=50` in output does not mean heap equals 50% of container RAM.

Check the effective `MaxHeapSize` and compare against `-Xmx`, container memory limits, and live memory usage.

## 9. Measuring Current Heap Instead of Reading `-Xmx` Alone

On supporting HotSpot JVMs:

~~~bash
jcmd 12345 GC.heap_info
~~~

This reports heap/GC info per active collector and JDK. Formatting differs across G1, ZGC, and versions.

Separate:

- **Heap used:** Java object data currently occupying the heap at measurement time.
- **Heap committed:** heap space committed/managed by the JVM per collector semantics.
- **Heap max:** maximum heap expansion allowed by config/JVM.
- **Process RSS:** resident memory of the whole process (heap plus native regions).
- **Container memory usage:** memory charged to the cgroup, potentially spanning caches/buffers and co-located processes.

A JVM with `MaxHeapSize=2 GiB` and `heap used=600 MiB` does not mean "exactly 1.4 GiB of Pod memory remains." Off-heap areas—metaspace, code cache, direct buffers, thread stacks, GC structures—need budgets too.

Never equate `heap committed` with `RSS`; especially with modern collectors and memory mappings, they can diverge sharply.

## 10. Verifying via the Java Management API

Within an authorized internal component needing runtime checks inside the JVM, you can use the Management API:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.lang.management.RuntimeMXBean;

public final class JvmRuntimeCheck {
    public static void main(String[] args) {
        RuntimeMXBean runtime = ManagementFactory.getRuntimeMXBean();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();
        MemoryUsage heap = memory.getHeapMemoryUsage();

        System.out.println("JVM name: " + runtime.getVmName());
        System.out.println("JVM version: " + runtime.getVmVersion());
        System.out.println("Heap init bytes: " + heap.getInit());
        System.out.println("Heap used bytes: " + heap.getUsed());
        System.out.println("Heap committed bytes: " + heap.getCommitted());
        System.out.println("Heap max bytes: " + heap.getMax());

        // runtime.getInputArguments() can be useful
        // yet NEVER print blindly as it may contain secrets.
    }
}
~~~

This standalone Java class illustrates API usage, not a requirement to bundle extra classes into production WARs. Code inspecting Tomcat must execute **inside the Tomcat process** (such as a secured internal diagnostic bean); launching `java JvmRuntimeCheck` from a shell creates a **brand-new JVM** unrelated to Tomcat.

`RuntimeMXBean.getInputArguments()` returns some JVM input args without defaults/ergonomics. It can also expose sensitive `-D...` flags; never dump it directly into HTTP responses or logs.

## 11. Flag Origins: Why Can the Same Flag Come from Different Sources?

`VM.flags -all` and HotSpot diagnostics may print origin tags:

- **Default:** built-in JVM default.
- **Command line/VM creation:** passed at JVM launch.
- **Environment:** sourced from environment variables.
- **Ergonomic:** chosen by JVM based on CPU, memory, and collector.
- **Management:** modified dynamically via management APIs for writable flags.
- **Config file/other:** dependent on JVM/version and launcher.

Not every JDK displays origins identically, and origins indicate **source tier**, not exact filenames. A flag marked `command line` may still have been assembled by a wrapper from `setenv.sh` or a systemd environment file.

To prove the full chain, cross-check:

1. Current manifests/service definitions.
2. Controlled process command lines and environments.
3. Live JVM effective VM flags.
4. Runtime memory/GC metrics.

If sources conflict, trust **the live process** to know current reality; then align desired configuration and perform a safe rollout so both match.

## 12. Converting Bytes/MiB/GiB Before Comparing

JVM outputs typically print **bytes**, while `-Xmx2g` uses size suffixes:

~~~text
1 KiB = 1024 bytes
1 MiB = 1024 KiB
1 GiB = 1024 MiB
2 GiB = 2147483648 bytes
~~~

Suppose `jcmd VM.flags` prints:

~~~text
-XX:MaxHeapSize=2147483648
~~~

That equals **2 GiB**, matching `-Xmx2g` in binary JVM sizing. Never compare decimal `2,000,000,000` bytes against 2 GiB and falsely flag config drift.

When automating checks, parse raw bytes, normalize units explicitly, and allow small rounding tolerances for VM heap alignment. For container limits, distinguish decimal `MB` from binary `MiB` rather than comparing raw digits.

## 13. Do Not Use `java -XX:+PrintFlagsFinal` to Prove Live Tomcat Settings

A commonly seen command is:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

This **launches a new JVM** inside your current shell. Output reflects that fresh JVM under your shell's environment and resource limits. It is great for exploring JDK defaults yet **does not** prove what a running Tomcat uses.

Classic mistake:

~~~text
Terminal java -version: JDK 21
Terminal PrintFlagsFinal: MaxHeapSize 4 GiB

Live Tomcat process: JDK 17
Live Tomcat VM.flags: MaxHeapSize 2 GiB
~~~

Hosts often hold multiple JDKs; systemd, Docker images, and Windows services may invoke a different binary than your interactive `PATH`.

**Right approach:** verify the live PID/Java binary, inspect `jcmd PID VM.command_line` and `jcmd PID VM.flags`, then check heap usage/limits. Use `PrintFlagsFinal` on a test JVM solely as a **control reference**, never the primary source of truth.

## 14. systemd: Desired Unit File and Running Process May Diverge

On Linux, Tomcat often runs under a systemd unit calling `catalina.sh run` or launching the JVM directly.

**Illustrative** unit calling Tomcat's script:

~~~ini
[Unit]
Description=Tomcat orders instance
After=network.target

[Service]
Type=simple
User=tomcat-orders
Environment=CATALINA_HOME=/opt/tomcat
Environment=CATALINA_BASE=/srv/tomcat-orders
EnvironmentFile=-/etc/tomcat/orders.env
ExecStart=/opt/tomcat/bin/catalina.sh run
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

`orders.env` can define `CATALINA_OPTS`; lock down file permissions and manage credentials carefully. The leading hyphen on `EnvironmentFile` allows startup if the file is missing without failing systemd; for critical JVM options, evaluate whether ignoring a missing file is desirable.

Authorized inspection commands:

~~~bash
systemctl status tomcat-orders
systemctl show tomcat-orders -p MainPID -p ExecStart
systemctl cat tomcat-orders
~~~

Notes:

- `systemctl cat` shows on-disk unit/drop-ins; it **does not prove** the service restarted to load them.
- `systemctl daemon-reload` reloads unit definitions into systemd; it **never restarts the JVM**.
- `systemctl show -p MainPID` helps only if the unit tracks the Java PID accurately (daemonizing scripts require matching PID configuration).
- `ExecStart` and environment files can expose sensitive data; redact before sharing.
- A missing `EnvironmentFile` or alternative wrapper script can prevent flags from applying.

After changing unit configs and rolling out, always re-read `jcmd` on the **new PID**. Never treat editing a unit file as proof the JVM changed heap.

## 15. Docker: `ENTRYPOINT`, `CMD`, and Environment Overrides

In containers, a `Dockerfile` might launch Tomcat via script:

~~~dockerfile
FROM tomcat:10.1-jdk17-temurin

COPY orders.war /usr/local/tomcat/webapps/orders.war
COPY setenv.sh /usr/local/tomcat/bin/setenv.sh

CMD ["catalina.sh", "run"]
~~~

This is strictly an **academic example of `ENTRYPOINT`/`CMD`**, not a hardened production image. Pin image tags/digests per organizational policy.

If the container properly executes `catalina.sh run`, `setenv.sh` applies. Yet overriding deployment `command`/`args` to run `java` directly bypasses `setenv.sh`.

Another pattern:

~~~dockerfile
FROM eclipse-temurin:21-jre

# Custom entrypoint might bypass catalina.sh.
ENTRYPOINT ["java", "-Xmx1024m",
            "-cp", "/opt/tomcat/bin/bootstrap.jar",
            "org.apache.catalina.startup.Bootstrap", "start"]
~~~

This fragment is **not a complete Tomcat packaging guide**: required classpath entries and Tomcat system properties are omitted. It simply shows a direct `java` entrypoint ignores `CATALINA_OPTS`.

When inspecting real containers, inspect image/entrypoint/command/environment per permissions, then inspect the JVM inside the container. `docker inspect` may print secrets in environment variables: avoid dumping it to logs. Checking the live process/PID remains decisive.

## 16. Kubernetes: Desired Manifests Differ from Running Pods

In Kubernetes, verify at least three layers:

1. What does the managed **Deployment/StatefulSet template** desire?
2. Does the live **ReplicaSet/Pod spec** have the right revision and environment?
3. Which flags did the **Java process** inside the actual Pod load?

Illustrative fragment:

~~~yaml
spec:
  containers:
    - name: tomcat
      image: registry.example.com/orders-tomcat:approved
      env:
        - name: CATALINA_OPTS
          value: "-Xms512m -Xmx1536m -XX:+UseG1GC"
      resources:
        requests:
          memory: "1Gi"
          cpu: "500m"
        limits:
          memory: "3Gi"
          cpu: "2"
~~~

This is only a **Pod/Deployment fragment**, not a complete manifest. It sets `CATALINA_OPTS` and memory limits, yet **does not prove the entrypoint reads the variable**.

Authorized team verification commands:

~~~bash
kubectl get pod -n staging
kubectl describe pod -n staging orders-example-pod
kubectl exec -n staging orders-example-pod -c tomcat -- jcmd 1 VM.flags
~~~

`orders-example-pod` and PID `1` are examples. Java is often PID `1` in containers, though not always (`tini`, shell wrappers, or sidecars alter PIDs—find the real Java PID). Minimal JRE images may omit `jcmd`; never hot-patch production images casually just to add diagnostics.

Pod specs can reveal sensitive inline environment values. Never paste full `kubectl describe`/`get -o yaml` outputs into unauthorized channels.

After updating a Deployment template, old Pods can linger if rollout stalled or readiness failed. Mark PASS only once **all traffic-serving target Pods** report the right effective flags.

## 17. Windows Tomcat Services Have a Separate Config Path

On Windows, Tomcat runs either via `catalina.bat` or as a Windows Service through Apache Commons Daemon **procrun**.

Under `catalina.bat`, `setenv.bat` supplies options. Under a Windows Service, Java Options, Java Home, and initial/max memory live in the **service wrapper** config.

Typical GUI configuration command matching the service install:

~~~text
tomcat10w.exe //ES//Tomcat10
~~~

This references a service named `Tomcat10`; match executable and service names to your actual installation. Inside the procrun GUI, inspect JVM path, Java options, and memory limits. Never assume `setenv.bat` controls the service.

Workflow:

1. Identify the service name and real Java PID.
2. Inspect procrun config/Windows service arguments with authorized admin tools.
3. Inspect the running JVM via JMX/diagnostics compatible with how procrun launches it.
4. Cross-check actual heap/GC after a controlled service restart.

Certain procrun modes load the JVM in-process inside the wrapper binary, differing from standalone `java.exe` attach/process names. Do not conclude no JVM is running merely because `tasklist` lacks `java.exe`.

## 18. Container Memory Limits Are Not Max Java Heap

Inside a Pod, real memory includes Java heap plus multiple native areas:

~~~text
Pod memory limit = 3 GiB
       |
       +-- Java heap used / committed
       +-- Metaspace / class metadata
       +-- Code cache / JIT compiled code
       +-- Direct / NIO buffers
       +-- Java and native thread stacks
       +-- GC data structures
       +-- JNI / native libraries / malloc
       +-- Memory-mapped files and other allocations
       +-- Other processes in container if present
~~~

`-Xmx` limits **Java heap**, not total RSS/process memory. With a 3 GiB container limit and `-Xmx3g`, native regions can push the Pod over limit even before heap reaches `-Xmx`.

Illustrative budget:

| Region | Example budget |
|---|---:|
| Heap max | 1.75 GiB |
| Metaspace and code cache | 0.30 GiB |
| Direct/native buffers | 0.30 GiB |
| Thread stacks, GC/JNI/native | 0.35 GiB |
| Headroom | 0.30 GiB |
| **Total planned** | **3.00 GiB** |

These numbers are **not a baseline**. Native memory varies by JDK, GC, threads, TLS/NIO/JDBC, workload, and libraries. Measure **peak RSS/cgroup usage** and maintain headroom rather than slicing 3 GiB by fixed ratios.

A WebSocket app or reverse-proxy backend heavy on NIO/direct buffers has a very different profile from a heap-heavy batch app.

## 19. Is the JVM Detecting Cgroup Limits?

Modern HotSpot JDKs feature container-aware ergonomics tied to `UseContainerSupport`. Support levels depend on **JDK distribution and update version**—especially Java 8 with varying backports; never assume "all Java 8 builds are container-aware."

Inspect the live container process:

~~~bash
jcmd 1 VM.flags -all
jcmd 1 GC.heap_info
~~~

Check the effective value of `UseContainerSupport` if present. On supporting JDKs, container info also appears in:

~~~bash
jcmd 1 VM.info
~~~

Exact output and container details vary by JDK; never expect identical fields across every version.

On Linux cgroups, where authorized and accessible:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
~~~

These two files correspond to **cgroup v2**; cgroup v1 uses different paths/names (e.g., `memory.limit_in_bytes`). `max` in `memory.max` means no hard cap at that cgroup level; v1 environments often use a huge sentinel integer for unlimited.

Never size against host RAM if the JVM runs under a cgroup limit. Equally, never assume `-XX:+UseContainerSupport` read the quota properly on older JDKs or unusual setups; verify effective flags and memory behavior.

## 20. `Xmx`, `Xms`, `MaxRAMPercentage`, and `MemoryLimit`: Deduction Order

Evidence-based verification steps:

1. Check on the live JVM whether `-Xmx` was supplied explicitly.
2. Read effective `MaxHeapSize`.
3. Read `InitialHeapSize` or initial heap info.
4. If heap is auto-sized, inspect `MaxRAMPercentage`/`InitialRAMPercentage` and `UseContainerSupport` if present.
5. Verify container memory limits and active processor count.
6. Measure RSS/container working set under real workload.

Example:

~~~text
Kubernetes memory limit: 4096 MiB

Desired:
  -XX:MaxRAMPercentage=50
  (no explicit -Xmx)

Observed:
  MaxHeapSize roughly 2 GiB
~~~

If instead you see:

~~~text
Desired:
  -XX:MaxRAMPercentage=50
  -Xmx3072m

Observed:
  MaxHeapSize roughly 3 GiB
~~~

That is not a bug: explicit `-Xmx` governed the heap cap. Seeing a percentage flag on the command line does not prove it actually computed the heap size.

Tune heap ratios around native memory, workload, and SLOs; never assign 100% of Pod memory to Java heap. With container support, CPU limits and `ActiveProcessorCount` also influence GC/compiler thread counts, so inspect CPU and memory together when resizing Pods.

## 21. Metaspace and Classloaders in WAR Deployments

Tomcat manages multiple classloaders:

~~~text
Common classloader
       |
Tomcat container classes
       |
Webapp classloader: orders v1
       |
  classes, JSP, libraries

Redeploy:
Webapp classloader: orders v2
~~~

Metaspace holds class metadata. On WAR redeploy, the old classloader becomes eligible for GC once unreferenced. Unstopped threads, static registries, JDBC drivers, `ThreadLocal`s, timers, or listeners can pin old classloaders, causing Metaspace to climb.

Relevant flags:

- `MetaspaceSize`: threshold triggering certain metadata GC cycles, **not a hard Metaspace ceiling**.
- `MaxMetaspaceSize`: hard upper limit on Metaspace when configured.
- `CompressedClassSpaceSize`: limit/region for compressed class pointers metadata when enabled.

Setting `MaxMetaspaceSize` too low triggers `OutOfMemoryError: Metaspace` despite free heap. Leaving it unset still leaves Metaspace bound by process/container memory.

To diagnose, check classloader metrics, loaded/unloaded class counts, Metaspace usage, Tomcat logs, and NMT (if enabled at startup). Never blindly raise `-Xmx` to cure a classloader/Metaspace leak.

## 22. Direct Buffers and NIO/TLS Native Memory

Tomcat uses NIO Connectors that may allocate direct buffers and native socket/TLS/transport structures. JDBC drivers, HTTP clients, and external libraries also allocate outside the Java heap.

Some JVMs accept `MaxDirectMemorySize`, though defaults and enforcement vary by JDK/implementation. Never assume a fixed direct memory budget solely from `-Xmx`.

Signals to watch:

- RSS or cgroup memory grows while heap used stays flat.
- NIO/direct buffer metrics rise with connections/throughput.
- WebSocket/keep-alive/TLS connections increase.
- Native allocations climb or direct buffer OOMs occur.
- Large worker thread counts and stacks.
- Unexpected JVM/GC/native structures.

If RSS climbs while heap metrics stay normal, never call it a "heap leak." Investigate native allocations, direct buffers, file mappings, and scope-accurate memory accounting.

NMT illuminates part of JVM native memory, yet cannot explain **every byte of RSS or every allocation from external native libraries**.

## 23. Thread Stacks and `-Xss`: More Threads Cost RAM

Every Java platform thread consumes a native stack and metadata. Raising `maxThreads` from 200 to 800 raises memory footprint even with unchanged max heap.

`-Xss` configures stack size per JVM mechanics:

~~~text
-Xss1m
~~~

Illustrative only. Ideal stack size depends on JDK, OS, call depth, libraries, and thread type. Too small triggers `StackOverflowError`; too large inflates native memory pressure at high thread counts.

Account for:

- Tomcat Connector/Executor worker threads.
- JDBC/HTTP client/background workers.
- Scheduler threads.
- GC/JIT/compiler threads.
- Library-created native threads.
- Virtual threads if supported by app/JDK: stack/cost model differs from platform threads, yet concurrency limits still apply.

Do not treat `number_of_threads × Xss` as a complete RSS formula, yet use it as a reminder that thread counts are never free in native memory.

## 24. Verifying the Active GC Collector

A configuration might request:

~~~text
-XX:+UseG1GC
~~~

or another JDK-supported collector. Instead of reading only desired flags, inspect:

~~~bash
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 GC.heap_info
~~~

Flags like `UseG1GC`, `UseZGC`, `UseParallelGC`, `UseSerialGC`, or version-specific collector flags confirm what is active. Older collectors have been removed or renamed across JDK releases.

Notes:

- Without an explicit collector flag, HotSpot picks ergonomically.
- `PrintFlagsFinal` on a fresh JVM may differ from Tomcat's live collector.
- A JVM failing startup due to an unsupported GC flag leaves no live process to inspect.
- Verify the active collector alongside GC logs, pauses, and live metrics; flag presence alone does not guarantee good GC tuning.
- Changing Pod CPU quotas or heap sizes can alter ergonomic GC threads/behavior.

Never switch `UseG1GC` to `UseZGC` solely from reading about a newer collector; benchmark latency, throughput, native memory, and compatibility on your real workload.

## 25. GC Logging: Proving the JVM Writes Data as Configured

On JDK 9+ with Unified Logging, an example:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m
~~~

This illustrates syntax for HotSpot supporting Unified Logging; verify version, directory permissions, and rotation policies.

Post-rollout checks:

1. Verify PID and effective JVM command line confirm `-Xlog` is loaded.
2. Confirm log files appear under the intended `CATALINA_BASE`/volume, not elsewhere.
3. Verify fresh timestamps and new GC entries appear rather than stale logs from an old PID.
4. Monitor GC pauses, heap occupancy, allocations, and any Full GCs.
5. Protect logs, disk quotas, and rotation; GC logs expose topology/memory behavior.

Java 8 uses `-XX:+PrintGC...` flags and separate rotation flags; never copy Java 17 `-Xlog` syntax onto Java 8.

Never let multiple Tomcat instances share the same GC log file path, as one instance will truncate/overwrite another's data. Give each service/instance its own path/filename.

## 26. Native Memory Tracking: Must Be Enabled at Startup

HotSpot **Native Memory Tracking (NMT)** categorizes JVM-managed native memory. NMT normally requires a startup flag:

~~~text
-XX:NativeMemoryTracking=summary
~~~

or detailed mode when justified after weighing overhead:

~~~text
-XX:NativeMemoryTracking=detail
~~~

Once running with NMT:

~~~bash
jcmd 12345 VM.native_memory summary scale=MB
~~~

Set a baseline and track deltas within the same process:

~~~bash
jcmd 12345 VM.native_memory baseline
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

**Core rule:** do not expect a single `jcmd` call to enable NMT on a JVM started with NMT off and recover full allocation history. Plan a restart/rollout with the startup flag per policy.

NMT carries tracking overhead and scope limits; avoid leaving `detail` enabled everywhere without measuring overhead. External native libraries are not always fully tracked; NMT committed/reserved also cannot be equated directly to RSS.

If NMT looks normal while containers still OOM, inspect cgroup accounting, RSS, page cache, memory-mapped files, and co-located processes sharing the limit.

## 27. JVM `OutOfMemoryError` vs Kernel OOM Kill

Distinguish two failure classes often lumped as "Tomcat ran out of RAM":

| Situation | Where detected | Symptoms |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | JVM | Cannot allocate Java objects on heap |
| `OutOfMemoryError: Metaspace` | JVM | Cannot allocate class metadata within cap |
| `OutOfMemoryError: Direct buffer memory` | Java/NIO | Direct buffer request exceeds cap/mechanism |
| `unable to create native thread` | JVM/OS | Cannot create native thread due to memory, process/thread limits, or resources |
| Container `OOMKilled` | Kernel/cgroup/orchestrator | Process killed for exceeding OS-enforced memory limit |
| Host OOM killer | Kernel | OS kills a process to free host-wide memory |

In Kubernetes, inspect container state after termination:

~~~bash
kubectl describe pod -n staging orders-example-pod
kubectl get pod -n staging orders-example-pod
~~~

`Last State` may report `OOMKilled` with exit code `137`, yet **exit code 137 is not sole proof**: SIGKILL comes from multiple sources. Check reasons, events, cgroup/host logs, and timelines.

Conversely, a JVM throwing `OutOfMemoryError` **does not necessarily** get kernel OOM killed immediately. The app may stay degraded, or exit per JVM flags and exception handling.

Never raise `-Xmx` blindly for `OOMKilled` if heap already eats nearly the entire container limit; starving native headroom can trigger kills even earlier.

## 28. Heap Dumps on OOM: Useful Yet Sensitive

Common HotSpot diagnostic flags:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/tomcat/diagnostics
~~~

Heap dumps help identify memory hogs, reference chains, and leak patterns. However:

- Dumps can be huge, requiring adequate disk/PVC space and strict file permissions.
- Dumps often hold objects/sessions/tokens/PII/credentials. **Treat them as highly sensitive artifacts.**
- The JVM may lack time or resources to write a dump during a **kernel OOM kill**.
- Off-heap or Metaspace OOMEs may not be fully explained by a heap dump.
- Flags take effect only if loaded into the right JVM prior to the incident.

Never set dump paths inside Tomcat `webapps`, expose them on public URLs, or attach them to unauthorized tickets. Enforce retention, redaction, encryption, and access controls.

Commands like `jcmd PID GC.heap_dump` cause pauses/I/O pressure and sensitive data risks. Run only under approved incident procedures after risk assessment, never as a periodic health check.

## 29. Confirming Diagnostic Flags Are Truly Active

Intended configuration:

~~~text
-Xms512m
-Xmx2048m
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/lib/tomcat/diagnostics
-XX:NativeMemoryTracking=summary
-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags
~~~

First check Java version: `-Xlog` applies to JDKs with Unified Logging; never copy it onto JDK 8.

Verify:

~~~bash
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 12345 VM.flags -all
jcmd 12345 VM.native_memory summary scale=MB
~~~

Then verify **observable side effects**:

- GC log contains fresh timestamps from the right instance.
- NMT returns real data rather than reporting tracking disabled.
- Heap dump path exists, is writable, and sits outside public paths.
- MBean/JMX max heap matches `MaxHeapSize`.
- PID runs the approved JDK/Tomcat version.

Never induce a real OOM in production just to test heap-dump flags. Test inside resource-capped labs with dummy data, then verify runbook readiness.

## 30. System Properties (`-D`) vs OS Env Vars vs Tomcat Context Params

A Java system property:

~~~text
-Dapp.environment=production
-Dfile.encoding=UTF-8
~~~

differs from an OS environment variable:

~~~text
APP_ENVIRONMENT=production
~~~

and differs from a Context parameter:

~~~xml
<Context>
    <Parameter name="application.mode"
               value="production"
               override="false" />
</Context>
~~~

Each source has its own lookup API and lifecycle. System properties use `System.getProperty(...)`; env vars use `System.getenv(...)`; Context parameters use Servlet/Context APIs.

To inspect live system properties:

~~~bash
jcmd 12345 VM.system_properties
~~~

**Warning:** this can print credentials, truststore passwords, API keys, or internal paths. Never paste raw output into logs/tickets/public chats. If verifying one non-sensitive property, filter through secure internal channels or an authorized diagnostic endpoint returning only approved values.

Never assume changing an environment variable in your shell **after the process started** alters `System.getProperty` or the environment captured by the JVM at launch.

## 31. Dynamic Flags: Some Can Change Live, Most Cannot

A few HotSpot VM options are marked manageable/writable in diagnostic tools. However:

- Core settings like `-Xmx`, `-Xms`, collector choice, and `NativeMemoryTracking` mode are normally **startup-time configurations**.
- Editing `setenv.sh` does not change a running JVM's heap.
- Writable flags can be toggled via `HotSpotDiagnosticMXBean`, subject to version support and permissions.
- Live runtime tweaks never update desired persistent config; restarts revert them.

When spotting config drift, the reliable fix is updating the authoritative config source, rolling out via canary/rolling restart, verifying the new PID, and recording results.

Never experiment with modifying flags live on production via `jcmd` just to test syntax. Stick to **read-only diagnostic commands** in verification workflows.

## 32. When `jcmd` Fails to Attach

Common errors:

| Symptom | Possible causes | Remediation |
|---|---|---|
| `jcmd: command not found` | Image contains only JRE or lacks JDK tools | Use approved debug image/tooling per policy |
| PID not visible | Different namespace, user, or listing unsupported | Verify real PID and attach permissions |
| Attach permission denied | Different user or hardening restriction | Use matching UID and authorized permissions; don't broaden privileges casually |
| Attach disabled | JVM runs `-XX:+DisableAttachMechanism` or hardening | Rely on prepared JMX/MXBeans/metrics; plan diagnostics in rollout |
| Right PID yet `VM.command_line` fails | JDK/tool mismatch or broken attach socket | Check JDK compatibility, `/tmp`/filesystem, security context |
| Process restarted mid-check | Old PID gone, metrics reset | Grab new PID and align with deploy timestamps |

Some hardened JVMs set `-XX:+DisableAttachMechanism`. Never strip hardening in production merely to run `jcmd`. Pre-build secured internal monitoring endpoints or JMX/MXBean pipelines up front.

If policy prohibits attach, report **`jcmd` live verification blocked** and use approved alternatives; never mark PASS from desired config files alone.

## 33. Common Mismatch Between Shell `JAVA_HOME` and Service Java

Example:

~~~text
Interactive shell:
  JAVA_HOME=/opt/jdk-21
  java -version -> 21

Systemd Tomcat service:
  ExecStart uses /opt/jdk-17/bin/java
  Live JVM -> 17
~~~

This impacts:

- Default/supported GC collectors and flags.
- Container-aware ergonomics and memory-limit detection.
- Metaspace/NMT/GC logging syntax.
- TLS/ALPN and native libraries.
- Servlet framework/library compatibility.
- JIT performance, GC pauses, and footprint.

Never compare `PrintFlagsFinal` from terminal JDK 21 against Java 17 Tomcat and claim the JVM ignored flags. Trace the exact binary from the live PID and read `RuntimeMXBean`/`VM.command_line`.

When upgrading Tomcat or Java, verify the **effective runtime version** on every node, not just Dockerfiles or Git manifests.

## 34. Detecting Config Drift Across Tomcat Replicas

A cluster sharing one image tag can still run mismatched revisions or resource limits:

| Node | Desired heap | Effective heap | JDK | Status |
|---|---|---|---|---|
| A | 2 GiB | 2 GiB | 17 | Match |
| B | 2 GiB | 1 GiB | 17 | Drift |
| C | 2 GiB | 2 GiB | 21 | JDK mismatch |
| D | 2 GiB | 2 GiB | 17 | Match |

Simulated table. One drifted node suffers frequent GCs, high p99 latency, or OOMs while siblings stay healthy. Load balancers might even route skewed traffic onto the misconfigured node.

Safely collect metadata:

- Service/instance ID and deployment revision.
- Java vendor/version; Tomcat version.
- `MaxHeapSize`, `InitialHeapSize`, effective collector.
- Container memory/CPU limits.
- Process start time and PID.
- Essential NMT/GC logging presence; omit full JVM args if secrets exist.

Keep labels low-cardinality/controlled. Automate drift checks during rollout rather than discovering them post-incident.

## 35. Layered Post-Deploy Verification Workflow

~~~text
1. Desired config approved
       |
2. Deployment/Service starts new process
       |
3. Confirm exact Pod/instance and PID
       |
4. Confirm Java executable/version
       |
5. Read live VM.command_line / effective VM.flags
       |
6. Measure heap/GC/native/container metrics
       |
7. Verify readiness and workload smoke tests
       |
8. Compare against policy and record PASS/FAIL
~~~

Verification questions:

1. Which PID serves traffic from the backend pool?
2. When did that process start and from which revision?
3. Were the desired flags passed in?
4. Do `MaxHeapSize`/`InitialHeapSize`/collector match expectations?
5. Are container memory/CPU limits appropriate?
6. Is native memory/headroom sufficient for peak workload?
7. Are GC logs, NMT, or diagnostics actually active if required?
8. Do **all traffic-serving replicas** match?

If any step FAILS, record the mismatch and fix it at the config source. Never declare a rollout successful solely because an HTTP health endpoint returns 200.

## 36. Before/After Checklist Template for JVM Flag Changes

| Item | Desired | Observed live | Result |
|---|---|---|---|
| Instance/PID | Orders staging | Actual PID and startup time | PASS/FAIL |
| Java version | Approved JDK | VM name/version + binary | PASS/FAIL |
| `Xms` | 512 MiB | `InitialHeapSize`/heap init | PASS/FAIL |
| `Xmx` | 2048 MiB | `MaxHeapSize` (bytes) | PASS/FAIL |
| Collector | G1 | Effective GC flag / heap info | PASS/FAIL |
| Container memory limit | 3 GiB | Cgroup/Pod limit | PASS/FAIL |
| GC log | Enabled, dedicated path | File exists with fresh entries | PASS/FAIL |
| NMT | `summary` | `VM.native_memory` returns data | PASS/FAIL |
| `MaxMetaspaceSize` | Per policy | `VM.flags -all` where present | PASS/FAIL |
| RSS/headroom | Under peak budget | Process/cgroup metrics | PASS/FAIL |
| Readiness & smoke test | Meets minimum SLO | Probes and business requests | PASS/FAIL |

Never mark PASS just because a filename looks right. Tie evidence to the **live process** post-restart/rollout. If permissions block verification, record `UNKNOWN` or `BLOCKED` rather than guessing.

## 37. Lab Exercise 1: Two Instances with Different `-Xmx`

**Goal:** observe `CATALINA_BASE`, startup mechanisms, and effective JVM flags clearly.

### Setup

1. Provision two staging/lab Tomcat instances under your admin control.
2. Give each instance its own `CATALINA_BASE` and Connector port.
3. Use the same Java version, setting `-Xmx768m` on instance A and `-Xmx1536m` on instance B.
4. Confirm both start via `catalina.sh run` or a known wrapper.
5. Skip heavy load benchmarks; inspect configuration only.

### Verification

~~~bash
jcmd -l
jcmd 12345 VM.command_line
jcmd 12345 VM.flags
jcmd 23456 VM.command_line
jcmd 23456 VM.flags
~~~

Replace `12345`/`23456` with verified PIDs. Record:

- Which instance shows `MaxHeapSize` near 768 MiB vs 1536 MiB?
- Does each JVM startup command contain the expected flags?
- What does `jcmd GC.heap_info` show for used/committed/max?
- Is process start time newer than the edit time of `setenv.sh`?
- How does `java -XX:+PrintFlagsFinal -version` in the terminal differ from the two Tomcats?

Never let two instances share logs/work/temp directories or Connector ports. Keep production secrets out of the lab.

## 38. Lab Exercise 2: Container-Aware Heap Sizing

**Goal:** distinguish percentage sizing from explicit `-Xmx` in a staging Pod.

Two hypothetical configs:

~~~text
Case A:
  Pod memory limit = 3 GiB
  -XX:MaxRAMPercentage=50
  no explicit -Xmx

Case B:
  Pod memory limit = 3 GiB
  -XX:MaxRAMPercentage=50
  -Xmx2560m
~~~

For each Pod:

1. Verify JDK distribution/version and container awareness.
2. Verify process PID and effective flags.
3. Read cgroup memory limit and heap info.
4. Compare `MaxHeapSize` between A and B.
5. Run a **bounded, safe workload** in staging measuring heap used, committed, RSS/cgroup usage, and GC pauses.
6. Confirm native memory headroom remains while active.

Never intentionally `OOMKill` a shared Pod belonging to another team. Never rely solely on simple 50% arithmetic if JVM alignment or resource limits yield a different figure.

## 39. Lab Exercise 3: Editing a Unit Yet Forgetting to Restart

**Hypothetical scenario:**

~~~text
09:00 Tomcat starts with -Xmx1024m
10:00 Ops edits setenv.sh to -Xmx2048m
10:01 Ops runs systemctl daemon-reload
10:02 Dashboard still reports max heap near 1 GiB
~~~

Question: why?

**Analysis:** `daemon-reload` only reloads systemd unit definitions; it does not restart the running JVM. Editing `setenv.sh` has no retroactive effect. The old PID retains the old max heap.

Verification steps:

1. Check PID and start time.
2. Read live `VM.flags` and `GC.heap_info`.
3. Confirm the service launches via a script reading `setenv.sh`.
4. Schedule a rolling restart per policy to apply the new heap.
5. Post-restart, verify the new PID and `MaxHeapSize`.
6. Monitor p95/p99, GC, and RSS; never treat larger max heap as success if Pods get `OOMKilled`.

If 1 GiB persists even after restart, trace the real startup path, environment overrides, service wrapper, and container limits.

## 40. Symptom-Based Troubleshooting

| Symptom | Possible causes | Verification |
|---|---|---|
| `setenv.sh` has new `Xmx` yet JVM keeps old `Xmx` | Missing restart or bypassed `catalina.sh` | PID/start time, unit `ExecStart`, `VM.flags` |
| `java -version` shows 21, Tomcat runs 17 | Shell `JAVA_HOME`/`PATH` differs from service | `/proc/PID/exe`, `RuntimeMXBean` |
| Same image yet node B has smaller heap | Different Pod revision/env/entrypoint | Pod spec, per-node `VM.flags` |
| `MaxRAMPercentage` set yet heap doesn't match % | Explicit `Xmx` or differing limits | `VM.command_line`, `MaxHeapSize`, cgroup |
| Container `OOMKilled` while heap not full | Native memory, RSS/cgroup budget | NMT, direct buffers, OS/cgroup metrics |
| `OutOfMemoryError: Metaspace` | Classloader leak or metaspace cap | Classloaders/Metaspace, Tomcat logs |
| Direct buffer OOM | NIO/client buffers or direct memory limits | Buffer metrics, NMT, network workload |
| `unable to create native thread` | Native memory, PID/thread limit | Thread count, OS/cgroup limits |
| GC pauses stay long despite G1 enabled | Heap pressure, allocations, or CPU throttling | GC logs, JFR, workload |
| NMT reports disabled | `NativeMemoryTracking` not set at startup | Startup args and NMT flag |
| No heap dump after `OOMKilled` | Kernel kill skipped JVM OOM handler | Pod `Last State`, events, disk/logs |
| JMX max heap differs from expectation | Inspecting wrong JVM or flag overridden | PID, process name, `VM.flags` |
| `jcmd` cannot find process | Namespace/UID/JDK tool/attach disabled | Pod/user/PID, security policy |
| Java options right yet app fails startup | Unsupported option for version or non-VM bug | Catalina logs, Java version, stack trace |
| Same `Xmx` yet different memory footprint | GC, direct buffers, metaspace, threads | RSS/NMT/FD/GC metrics |
| Changed `-Xlog` yet no file appears | Missing restart, wrong JDK, permissions/path | PID/flags, GC log path |
| Unit YAML changed yet Pod unchanged | Rollout incomplete or old replica lingers | Pod revision, creation timestamp |

Follow the sequence: **right instance → right Java binary → right startup path → JVM arguments → effective flags → heap/native/container metrics → GC/logs → application/dependencies**. Never start by raising `-Xmx` or restarting the whole cluster blindly.

## 41. Security During JVM Configuration Verification

Diagnostic tools are powerful yet can expose sensitive details:

- Command lines may hold `-Ddb.password`, `-Djavax.net.ssl.trustStorePassword`, or tokens.
- `VM.system_properties` dumps all system properties, including secrets.
- Environment dumps expose API keys and secret references.
- Thread dumps expose endpoint names, queries, or request details.
- Heap dumps hold entire session objects and sensitive in-memory data.
- Remote JMX may grant write/invoke operations, not just read access.
- Metric labels can leak hostnames, environments, or user identifiers if poorly bounded.

Policies to enforce:

1. Use internal admin channels and least-privilege accounts; never expose attach/JMX/diagnostics publicly.
2. Collect only needed flags/values and mask/redact secrets.
3. Never paste raw command lines, properties, or heap dumps into public tickets.
4. Encrypt, permission-restrict, retain-bound, and audit diagnostic artifacts.
5. Separate routine monitoring (heap metrics, GC pauses) from deep diagnostics (heap dumps/NMT detail).
6. Fix config drift via approved release workflows with rollback.
7. Never build public endpoints executing `jcmd` or user-supplied commands.

Perfect JVM settings paired with an exposed diagnostic channel create a worse security incident than the original performance issue.

## 42. Operational Checklist Before Marking Settings Applied

**Identity and Startup Source**

- Confirm service, instance, Host/Pod, PID, and process start time.
- Confirm Java executable, vendor/version, and Tomcat version.
- Confirm whether `catalina.sh`, systemd, procrun, Docker entrypoint, or Kubernetes command launched it.
- Confirm exact `CATALINA_BASE` and `setenv.sh`/environment source.
- Never treat repository files as proof of the live process.

**JVM Effective Configuration**

- Read `VM.command_line` on the target JVM where permitted.
- Read `VM.flags`/`VM.flags -all` to confirm `MaxHeapSize`, `InitialHeapSize`, GC collector, metaspace, and required flags.
- Distinguish explicit `Xmx` from `MaxRAMPercentage` and JVM ergonomic defaults.
- Verify container awareness, CPU/memory limits, and version support.
- Normalize byte/MiB/GiB units when comparing.
- Cross-check JMX/`MemoryMXBean` max heap for independent confirmation.

**Memory and Stability**

- Monitor heap used/committed/max, process RSS, and cgroup memory usage.
- Inspect metaspace/classloaders, direct buffers, thread counts, and GC.
- Verify GC logging, NMT, and heap dump paths if required by policy.
- Distinguish JVM `OutOfMemoryError` from kernel `OOMKilled`.
- Verify native memory headroom and node capacity during peaks/rolling updates.
- Never treat `Xmx` as a process RSS cap.

**Rollout and Security**

- Perform canary/rolling restarts per policy; never edit JVM flags and skip restarting.
- Verify **every traffic-serving replica**, not just one Pod.
- Log desired vs effective vs observed alongside deployment revision.
- Keep rollback ready for Java options and Pod/container limits.
- Never store raw JVM args, properties, environments, or heap dumps in unauthorized locations.
- Alert on config drift, GC pauses, RSS/headroom, and JVM startup failures.

## 43. Conclusion

**JVM settings are truly applied only when the live Java process serving Tomcat has received and activated them.** A `-Xmx` line in `setenv.sh`, a field in a Kubernetes manifest, or `-XX:+UseG1GC` in a Dockerfile expresses **intent**, not runtime proof.

A reliable workflow verifies the **exact PID and Java binary**, traces the startup path, inspects `jcmd VM.command_line` and `VM.flags` where authorized, cross-checks `MaxHeapSize`/GC with JMX, and evaluates **heap, native memory, thread stacks, container limits, and GC behavior** together. Finally, after canary/rolling restarts, re-verify across all traffic-serving replicas, protect diagnostic outputs, and preserve rollback. That way operations teams don't just know "we edited the config"—they can **prove Tomcat is running with the intended JVM limits and enough headroom for stable production operation**.
